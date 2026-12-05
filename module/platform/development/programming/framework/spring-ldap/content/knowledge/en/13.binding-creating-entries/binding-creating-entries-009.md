# Idempotent Creation and Retry Handling in Spring LDAP

When an application receives a request to create an LDAP user, the same request may be sent multiple times: the caller hits a timeout, a message queue redelivers the event, or two processes handle the same event concurrently. If each attempt creates a new entry with a different DN, the directory can accumulate duplicate data. If every error is treated as a failure and blindly re-created, the application can also overwrite or corrupt existing data.

**Idempotent creation** is a design approach where repeating *the same valid request* yields a stable final outcome. In Spring LDAP, it is typically implemented using **LdapTemplate.bind(...)** with a **deterministic DN**, followed by reading and verifying the existing entry if the server reports it already exists. Retrying is safe only when identity is preserved and the code can distinguish an equivalent entry from a conflicting one.

> In this lesson, "binding to create an entry" refers to adding an entry to the directory via Spring LDAP/JNDI. It differs from an **LDAP bind to authenticate** a connection account.

## 1. Define Exactly What Must Be Idempotent

Suppose Spring LDAP is configured with base DN **dc=example,dc=org**, and users are stored under **ou=people**. The system receives the command:

~~~text
CreatePerson(uid="an", cn="An Nguyen", sn="Nguyen")
Relative DN: uid=an,ou=people
Full DN:     uid=an,ou=people,dc=example,dc=org
~~~

Every execution of this command must use **the same DN** and the same agreed business data. Desired outcome set:

| Scenario | Right behavior |
| --- | --- |
| No entry exists at target DN | Create entry; return **CREATED**. |
| Entry already exists and matches request | Do not write again; return **ALREADY_PRESENT** (business success). |
| Entry already exists with incompatible data | Report **CONFLICT**; do not overwrite. |
| Timeout or connection loss, unclear if server succeeded | Record **UNKNOWN** state; re-check or retry in a controlled way using **that exact DN**. |
| Parent DN missing, invalid schema, or insufficient permissions | Return appropriate error; fix config/data before retrying. |

To achieve this property, identify a **stable identifying key** from business rules, such as an employee ID or immutable identifier. Never use timestamps, a newly generated UUID on *every attempt*, or random values to construct the DN; if a random ID is needed, generate it **once** when accepting the request and persist it so retries reuse it.

DN uniqueness is enforced by the LDAP server at that exact location. However, LDAP **does not guarantee uniqueness by default for attributes** such as **mail** or **uid** across the entire directory tree. If the same person could be created under two different OUs, enforce a consistent ID → DN mapping rule or a uniqueness constraint supported by your system/LDAP server.

## 2. Why Does "Search First, Then Create" Still Have a Race Condition?

An intuitive approach is searching for the DN, and calling **bind** if not found. Yet two processes can concurrently observe "not found" and then both attempt to create:

| Time | Worker A | Worker B |
| --- | --- | --- |
| T1 | Check: not found | |
| T2 | | Check: not found |
| T3 | LDAP Add: succeeded | |
| T4 | | LDAP Add: reports **entryAlreadyExists** |

Pre-checking does not eliminate write contention. A better approach is:

1. Construct a **stable DN**, validate input, and prepare attributes.
2. Call **LdapTemplate.bind(...)** to create the entry directly.
3. If creation succeeds, finish with **CREATED**.
4. If **NameAlreadyBoundException** occurs, **read the entry at that DN** and compare per business rules: matches → **ALREADY_PRESENT**; differs → **CONFLICT**.
5. If a connection/timeout error occurs, treat the outcome as **unknown**, then reconcile or perform bounded retries.

~~~mermaid
flowchart TD
    A[Receive entry creation command] --> B[Build stable DN and validate input]
    B --> C[LDAP Add via LdapTemplate.bind]
    C -->|Succeeded| D[CREATED]
    C -->|Entry already exists| E[Read back DN and compare]
    E --> F{Equivalent to request?}
    F -->|Yes| G[ALREADY_PRESENT]
    F -->|No| H[CONFLICT]
    C -->|Timeout or connection drop| I[Outcome UNKNOWN]
    I --> J{Retries left?}
    J -->|Yes| K[Backoff and reuse same DN]
    K --> C
    J -->|No| L[Send to reconciliation flow]
~~~

**LDAP Add** handles adding *one entry* at the target DN server-side; when two additions at the same DN race, only one can succeed. This does **not** mean a sequence of multiple LDAP operations—such as creating a user and adding them to several groups—automatically forms an atomic transaction.

## 3. Implementation Example with LdapTemplate

The following example uses Java 17+ and Spring LDAP, assuming the application provides an **LdapTemplate** bean connected to a directory with base DN **dc=example,dc=org**. Parent entry **ou=people** already exists, and the service account has permission to add/read entries there. The **inetOrgPerson** template requires attributes such as **cn** and **sn**.

~~~java
import java.util.Objects;
import javax.naming.Name;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

import org.springframework.ldap.NameAlreadyBoundException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class IdempotentPersonCreator {
    private final LdapTemplate ldapTemplate;

    public IdempotentPersonCreator(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public enum Outcome {
        CREATED, ALREADY_PRESENT
    }

    public record PersonSpec(String uid, String cn, String sn) { }
    public record Result(Outcome outcome, Name dn) { }

    public Result create(PersonSpec request) {
        validate(request);

        // DN relative to base DN in ContextSource.
        // uid has already been normalized by business logic.
        Name dn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("uid", request.uid())
                .build();

        Attributes attributes = new BasicAttributes(true);
        BasicAttribute objectClasses = new BasicAttribute("objectClass");
        objectClasses.add("top");
        objectClasses.add("person");
        objectClasses.add("organizationalPerson");
        objectClasses.add("inetOrgPerson");
        attributes.put(objectClasses);
        attributes.put("uid", request.uid());
        attributes.put("cn", request.cn());
        attributes.put("sn", request.sn());

        try {
            ldapTemplate.bind(dn, null, attributes);
            return new Result(Outcome.CREATED, dn);
        } catch (NameAlreadyBoundException alreadyExists) {
            // Only confirm success after reading and verifying.
            PersonSpec actual = ldapTemplate.lookup(
                    dn,
                    (AttributesMapper<PersonSpec>) attrs ->
                            new PersonSpec(
                                    getString(attrs, "uid"),
                                    getString(attrs, "cn"),
                                    getString(attrs, "sn"))
            );

            if (!request.equals(actual)) {
                throw new EntryConflictException(
                        "Entry already exists with different attributes at " + dn);
            }
            return new Result(Outcome.ALREADY_PRESENT, dn);
        }
    }

    private static void validate(PersonSpec request) {
        Objects.requireNonNull(request, "request");
        if (request.uid() == null
                || !request.uid().matches("[a-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid uid");
        }
        if (request.cn() == null || request.cn().isBlank()
                || request.sn() == null || request.sn().isBlank()) {
            throw new IllegalArgumentException("cn and sn must not be blank");
        }
    }

    private static String getString(Attributes attrs, String name)
            throws NamingException {
        Attribute attr = attrs.get(name);
        return attr == null ? null : String.valueOf(attr.get());
    }

    public static class EntryConflictException extends RuntimeException {
        public EntryConflictException(String message) {
            super(message);
        }
    }
}
~~~

Points to examine carefully in the example:

- **LdapNameBuilder** constructs the DN from structured RDNs, avoiding manual DN string concatenation with raw input. The **uid** regex illustrates this system's lowercase ID rule; real applications need appropriate normalization rules.
- **BasicAttributes(true)** enables case-insensitive attribute name lookup; the **objectClass** list and attributes must match the LDAP schema enforced by the server.
- **NameAlreadyBoundException** is a case that requires verification, **not** proof that the retried request succeeded. An entry at the same DN belonging to a different person or holding different required data must raise a conflict.
- **PersonSpec.equals(...)** here compares **uid**, **cn**, and **sn** strictly, fitting cases where all three are immutable for the create command. In real systems, display names may change, values may be server-normalized, and some attributes may be multi-valued. Define equivalence criteria based on **schema and business rules** (such as an immutable ID, request version, or required attributes) rather than mechanical string equality.
- If reading back also fails, the method rethrows the error. At that point, you **cannot** conclude the entry matches; the orchestration layer must treat the state as unknown.

The code above focuses on **idempotency for a single entry** and does not yet implement retries, logging, error classification, or reconciliation. Those concerns should live in the service layer calling **create** so retry policies remain consistent.

## 4. Retrying When the Entry Creation Outcome Is Uncertain

A particularly critical scenario:

~~~text
Client                     LDAP server
  | -- Add uid=an ----------> |
  |                           | Entry created successfully
  | <---- response lost ----- X
  | timeout                   |
  | -- Add same DN ---------> |
  | <--- entryAlreadyExists --|
  | -- Lookup same DN ------> |
  | <--- entry matches ------ |
  | Conclude ALREADY_PRESENT  |
~~~

At the moment of timeout, the application **does not know** whether the LDAP Add was committed. Therefore, do not label it "creation failed" and generate a new DN. Retrying with **the exact same DN and content** resolves both possibilities cleanly: if it was not created before → created now; if it was already created → existing entry is detected and verified.

Recommended retry policy:

1. **Classify errors before retrying.** Retry in a bounded way only when errors may be transient (connection loss, server temporarily unavailable, timeout). You can use **Spring Retry** or a consistent retry mechanism in the caller layer; configure it to retry only exceptions confirmed suitable for your server/provider.
2. **Keep the request unchanged.** Do not regenerate IDs, DNs, identifying attributes, or business data between attempts.
3. **Bound attempt count and duration.** For example, at most three retries after the initial attempt, with increasing delays around 200 ms, 400 ms, 800 ms plus jitter, depending on actual SLAs. Stop early if the server is overloaded or the time budget expires.
4. **Preserve UNKNOWN outcome when attempts are exhausted.** Store command ID, DN, status, and timestamp for reconciliation; once connectivity recovers, read back the entry. Never report definitively "not created" just because the client received no response.
5. **Watch out for replicas.** If writes go to one server yet existence checks hit an out-of-sync replica, reads might miss the newly created entry. When immediate confirmation is needed, prefer reading back from the same writable endpoint or use your system's consistency guarantees. Never infer "does not exist" solely from a lagging read result.

Pseudocode example for the orchestration layer:

~~~text
function provision(requestWithStableId):
    repeat at most MAX_ATTEMPTS:
        try:
            return idempotentPersonCreator.create(requestWithStableId)
        catch transientConnectionOrTimeout:
            if attempts left:
                backoffWithJitter()
                continue
            record UNKNOWN and schedule reconciliation
            return UNKNOWN

    // CREATED, ALREADY_PRESENT, CONFLICT, and business errors
    // are handled separately; do not retry all exceptions.
~~~

**Note:** If a timeout happens while **looking up to verify a duplicate entry**, the next retry must still reuse the exact same DN. Transient failures can occur during both the add and lookup steps, so the orchestration layer must handle outcomes across the *entire* idempotent creation operation.

## 5. Distinguishing Retryable Errors from Errors Requiring Intervention

| LDAP result / scenario | Recommended handling |
| --- | --- |
| **entryAlreadyExists** (result code 68) | Spring LDAP typically translates to **NameAlreadyBoundException**. Read that exact DN and compare; match → success, mismatch → conflict. |
| **noSuchObject** (32) on create | Usually missing parent/OU entry or wrong base DN; inspect structure and configuration. Do not retry continuously like a network error. |
| **invalidDNSyntax** (34), **objectClassViolation** (65), **constraintViolation** (19) | Fix data/schema or attribute construction; repeating the same payload will keep failing. |
| **insufficientAccessRights** (50), **invalidCredentials** (49) | Inspect ACLs, auth config, and service account permissions. |
| **CommunicationException**, server unavailable, timeout | Safe to retry with backoff, time budget, and a stable DN. If still unverified, record **UNKNOWN**. |
| **CONFLICT** due to data differing from existing entry | Return business error (such as HTTP 409 in an API) and escalate to conflict handling; never auto-overwrite. |

Exact LDAP codes and exception types depend on the server, JNDI provider, and Spring LDAP version. Observe real errors in your deployment environment to tune policies; **never** catch all **Exception**s and retry endlessly.

## 6. Boundaries Commonly Overlooked

### An API Idempotency Key Does Not Replace LDAP Keys

If an API accepts an **Idempotency-Key** header or event ID, you can store a mapping **(sender, request key) → business ID/DN/outcome** in a durable store with a uniqueness constraint. This detects duplicate requests even across multiple application instances. If two different payloads reuse the same key, return a conflict rather than silently returning the old result. Still, that mapping must lead to a stable DN in LDAP; you cannot rely solely on an expiring cache for long-term uniqueness.

### Create Is Not Upsert

The goal of idempotent create is **create if absent; confirm if already present and equivalent**. Editing **cn**, **sn**, renaming, moving DNs, or resetting passwords should go through dedicated update commands with appropriate concurrency rules. Never use duplicate errors as a reason to call **modifyAttributes(...)** and overwrite someone else's data.

For sensitive attributes like **userPassword**, applications are typically not allowed to read back plaintext values, and the server may hash or transform written values. Never use raw password comparison as an idempotency condition; design a dedicated password-setup/reset flow.

### Multi-Step Provisioning Needs Step-by-Step Reconciliation

For example, a workflow "create user → add to group → update external system" can stop after the first step. Safely retrying user creation **does not automatically ensure** the remaining steps run exactly once. Each step needs its own idempotency condition, progress tracking, and resume/reconcile mechanism. Never assume multiple LDAP operations form one end-to-end atomic transaction.

### Security and Operability

The account connecting via **ContextSource** should only hold the permissions required within the managed LDAP branch. Use **LDAPS or StartTLS** aligned with directory security policies. When logging, record the request ID, controlled DN, outcome type, retry count, and error code; avoid writing passwords, tokens, or sensitive attributes to logs. Useful metrics include **created**, **already_present**, **conflict**, **unknown**, retry counts, and timeout rates.

## 7. Required Test Scenarios

| Scenario | Expectation |
| --- | --- |
| Call create first time with valid DN | Exactly one entry exists; result **CREATED**. |
| Call again with same DN and same data | No extra entry created; **ALREADY_PRESENT**. |
| Call again with same DN but different required attributes | **CONFLICT**, existing data untouched. |
| Two concurrent requests for the same DN | Only one LDAP Add succeeds; the other verifies duplicate; one entry total. |
| Simulate server committed entry yet client lost response | Retry uses same DN, finds matching data, and returns business success. |
| Connection fails on both add and lookup until retries exhaust | Result **UNKNOWN**; record persisted for later inspection. |
| Missing parent DN or insufficient permissions | Error classified cleanly; no infinite retries. |

For integration testing, use a test LDAP server whose schema and behavior closely match the target environment (such as a test LDAP container). Verify **directory state after each case** rather than asserting only method return values. Lost-response-after-commit cases should be intentionally simulated: complete the add successfully and trigger a client-side failure; this proves retries do not produce duplicates.

## Key Takeaways

Idempotent entry creation in Spring LDAP relies on three coordinated conditions: **a stable DN and payload**, **binding first and verifying on duplicate**, and **bounded retries when the outcome is uncertain**. **ALREADY_PRESENT** counts as success only after confirming the actual entry matches the request. For workflows creating multiple entries or updating multiple systems, add progress tracking and reconciliation because a single **LdapTemplate.bind(...)** protects only the entry creation at its own DN.
