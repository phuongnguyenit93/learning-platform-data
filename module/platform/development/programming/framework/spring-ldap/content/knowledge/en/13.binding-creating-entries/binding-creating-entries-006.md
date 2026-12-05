# Existing Entries and NameAlreadyBoundException in Spring LDAP

An employee creation operation in LDAP can fail even when the URL, service account password, `objectClass` set, and attributes are all valid. For example, a user clicks **Create Account** twice, or two processes simultaneously try to add `uid=an,ou=people,dc=example,dc=org`. The first may succeed; the other hits an **entry already exists** error. At the JNDI layer, this error is typically represented by `NameAlreadyBoundException`, corresponding to LDAP result code **`entryAlreadyExists (68)`**.

This lesson belongs to the **Binding and Creating Entries** chapter of **SPRING_LDAP**. We will understand why a DN cannot be created twice, how to detect and handle this error when calling `LdapTemplate.bind(...)`, its relationship to LDAP authentication Bind, the difference between checking existence and guaranteeing unique creation, and how to return clear results from a business API. The lesson also places this operation in the context of `ContextSource`, schemas, ACLs, TLS, testing, and migrating to `LdapClient` or ODM.

## 1. Two "bind" Concepts You Must Never Confuse

The name `bind` in Spring LDAP/JNDI can mislead newcomers:

| Concept | Purpose | Example |
| --- | --- | --- |
| **LDAP protocol Bind** | Authenticating an identity on an LDAP connection | Account `cn=app-writer,...` uses DN and password when acquiring a context |
| **`LdapTemplate.bind(...)`** | **Creating an entry** at a DN in the directory | Adding `uid=an,ou=people` |
| **`LdapTemplate.rebind(...)`** | Replacing a binding/data under the JNDI model | Requires strict control when replacement is intended |
| **`LdapTemplate.modifyAttributes(...)`** | Modifying attributes of an existing entry | Changing only `mail` |
| **`LdapTemplate.unbind(...)`** | Deleting an entry by DN | Deleting a permitted entry |

In this lesson, **`NameAlreadyBoundException` relates to trying to add a duplicate-named entry**, not an invalid bind password on the service account.

If the `app-writer` account fails to authenticate, the application may encounter an error such as `invalidCredentials (49)` **before** the entry creation operation executes. If authentication succeeds yet the account lacks permission to add entries, the server may return `insufficientAccessRights (50)`. These three scenarios must be handled differently.

## 2. Why Cannot a DN Be Created Twice?

LDAP organizes entries into a naming tree (*Directory Information Tree*, DIT). Suppose:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=an
│   └── uid=binh
├── ou=groups
│   └── cn=engineering
└── ou=services
    └── cn=app-writer
~~~

An's entry already exists on the server:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: Nguyen Van An
sn: Nguyen
mail: an@example.org
~~~

Now the application sends another **Add** request also targeting:

~~~text
uid=an,ou=people,dc=example,dc=org
~~~

Within the same namespace of a directory, the server **cannot hold two distinct entries with the same DN**. LDAP Add is not an "overwrite if already exists" command. When the target DN is already occupied, a protocol-compliant server normally returns `entryAlreadyExists (68)`.

Key points to keep in mind:

- **The DN**, not just the `uid` value, is what identifies an entry. `uid=an,ou=people,...` and `uid=an,ou=contractors,ou=people,...` are **two different DNs**.
- Two entries sharing the same `uid` value under two different OUs can coexist if schema, directory policy, and the application allow it.
- If business rules require `uid` to be unique across the **entire organization**, non-duplicate DNs are **not enough**. You must add data policies, server uniqueness mechanisms, or an appropriate identifier-allocation strategy.
- DNs written as different strings may still refer to the same entry under the LDAP server's matching rules; never rely on Java `String.equals` between two DNs to definitively check for duplicates.

### Full DN vs. Relative DN

Suppose `LdapContextSource` has:

~~~text
ContextSource base = dc=example,dc=org
~~~

When calling `LdapTemplate`, the application typically passes a DN **relative to the base**:

| DN passed to Spring LDAP | Target DN on server |
| --- | --- |
| `uid=an,ou=people` | `uid=an,ou=people,dc=example,dc=org` |
| `uid=binh,ou=people` | `uid=binh,ou=people,dc=example,dc=org` |
| `ou=people` | `ou=people,dc=example,dc=org` |

If you pass a full DN again when an API expects a relative name, the suffix may be appended twice. Such a DN error usually produces `noSuchObject (32)` rather than the expected duplicate-entry error. Therefore, before classifying an error, determine the **effective base**.

## 3. What Happens When Calling `LdapTemplate.bind(...)`?

An entry-creation flow can be visualized as follows:

~~~mermaid
sequenceDiagram
    participant U as API / Service
    participant T as LdapTemplate
    participant C as ContextSource + JNDI
    participant D as LDAP server
    U->>T: bind(entry at uid=an,ou=people)
    T->>C: Acquire context with service identity
    C->>D: Connect/bind authenticate when needed
    D-->>C: Authentication accepted
    C->>D: LDAP AddRequest(DN, attributes)
    alt DN does not exist yet and constraints are valid
        D-->>C: success (0)
        C-->>T: Complete
        T-->>U: Entry created successfully
    else DN already exists
        D-->>C: entryAlreadyExists (68)
        C-->>T: JNDI NamingException
        T-->>U: Spring LDAP NameAlreadyBoundException
    end
~~~

This is the **logical** flow. Connection opening frequency, timing of authentication binds, and context reuse depend on the JNDI provider, `ContextSource` configuration, and pooling. Still, the semantics of Add remain: the server receives the DN and attribute set, then decides whether to create or reject.

Other error branches can occur before or instead of `68`: missing parent DN, schema violation, insufficient permissions, or connection failure. Never catch every exception and label it "already exists".

## 4. `NameAlreadyBoundException` in JNDI and Spring LDAP

When working directly with JNDI, the exception type is:

~~~java
javax.naming.NameAlreadyBoundException
~~~

It belongs to the `javax.naming.NamingException` hierarchy. During an LDAP Add operation, the JNDI provider may translate result `entryAlreadyExists (68)` into this exception.

When going through Spring LDAP, `LdapTemplate` translates JNDI exceptions into Spring LDAP's own exception hierarchy. In this scenario, the type typically caught at the service layer is:

~~~java
org.springframework.ldap.NameAlreadyBoundException
~~~

The two classes share the same simple name yet **reside in different packages**:

| Source | Common class | Who handles it? |
| --- | --- | --- |
| Direct JNDI | `javax.naming.NameAlreadyBoundException` | Raw JNDI code catches and closes context |
| Spring LDAP `LdapTemplate` | `org.springframework.ldap.NameAlreadyBoundException` | Service/exception handler per Spring LDAP API |
| LDAP protocol | Result code `68 — entryAlreadyExists` | LDAP server |

Exact exception mapping can depend on the provider and library version. In real applications, verify the actual exception thrown along your call path, especially when using connection wrappers or custom providers. **Do not mistakenly catch the JNDI exception inside a service that receives translated Spring exceptions.**

### Why Should You Catch Specific Error Types?

A flawed approach:

~~~java
try {
    ldapTemplate.bind(entry);
} catch (Exception e) {
    return "User already exists"; // WRONG: hides all LDAP errors.
}
~~~

This snippet hides server outages, invalid credentials, missing permissions, schema errors, and programming bugs.

A better approach: map only **confirmed duplicate-DN errors** to a business "conflict" result; let other errors flow through their own dedicated error-handling mechanisms.

## 5. Creating a Schema-Valid Entry with `DirContextAdapter`

To illustrate, create entry `uid=lan` under `ou=people` using `LdapTemplate`.

~~~java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class PersonCreator {

    private final LdapTemplate ldapTemplate;

    public PersonCreator(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void create(String uid, String commonName, String surname) {
        if (uid == null || uid.isBlank() || uid.length() > 64) {
            throw new IllegalArgumentException("Invalid uid");
        }
        if (commonName == null || commonName.isBlank()
                || surname == null || surname.isBlank()) {
            throw new IllegalArgumentException("cn and sn are required");
        }

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        DirContextAdapter entry = new DirContextAdapter(dn);
        entry.setAttributeValues("objectClass", new String[]{
                "top", "person", "organizationalPerson", "inetOrgPerson"
        });
        entry.setAttributeValue("uid", uid);
        entry.setAttributeValue("cn", commonName);
        entry.setAttributeValue("sn", surname);

        ldapTemplate.bind(entry);
    }
}
~~~

Explanation:

1. `LdapNameBuilder` ensures the `uid` value is formatted as a proper RDN instead of concatenating `"uid=" + uid + ",ou=people"` with unchecked input.
2. `DirContextAdapter` carries the DN and attributes used to **create a new** entry.
3. `objectClass` declares the entry structure. In the standard class chain above, `person` requires `cn` and `sn`; `uid` is set to match the RDN.
4. `ldapTemplate.bind(entry)` is an entry-creation operation, not user authentication.
5. Parent `ou=people,dc=example,dc=org` must exist and the account must have add permissions.
6. If the target DN already exists, the Add request will not overwrite the old entry.

This example is intended only for a **lab directory** with a matching schema. In production, validate identifiers against enterprise policies, enforce request limits, check caller authorization, audit actions, and sanitize attribute contents before writing.

### Duplicate Creation Does Not Depend on Whether Attribute Values Match

Suppose `uid=lan,ou=people` already exists with `cn: Le Thi Lan`. A new request sending the same DN but `cn: Lan Le` is still a **duplicate DN creation**, not a "modify CN" request:

~~~text
Old entry:
dn: uid=lan,ou=people,dc=example,dc=org
cn: Le Thi Lan

New Add request:
dn: uid=lan,ou=people,dc=example,dc=org
cn: Lan Le

Typical result: entryAlreadyExists (68)
~~~

To edit `cn`, go through an **update workflow**, check permissions, and use APIs like `modifyAttributes(...)` rather than relying on duplicate additions to overwrite.

## 6. Translating Duplicate-Entry Errors into Business Errors

A service should maintain a clear contract: **create-only**, meaning either create a new entry or report a conflict—never secretly modify existing data.

Example:

~~~java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class PersonProvisioningService {

    private final LdapTemplate ldapTemplate;

    public PersonProvisioningService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void createPerson(String uid, String cn, String sn) {
        validate(uid, cn, sn);

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        DirContextAdapter entry = new DirContextAdapter(dn);
        entry.setAttributeValues("objectClass", new String[]{
                "top", "person", "organizationalPerson", "inetOrgPerson"
        });
        entry.setAttributeValue("uid", uid);
        entry.setAttributeValue("cn", cn);
        entry.setAttributeValue("sn", sn);

        try {
            ldapTemplate.bind(entry);
        } catch (org.springframework.ldap.NameAlreadyBoundException ex) {
            throw new PersonAlreadyExistsException(
                    "Person identifier is already in use", ex);
        }
    }

    private static void validate(String uid, String cn, String sn) {
        if (uid == null || uid.isBlank() || uid.length() > 64) {
            throw new IllegalArgumentException("Invalid uid");
        }
        if (cn == null || cn.isBlank()
                || sn == null || sn.isBlank()) {
            throw new IllegalArgumentException("cn and sn are required");
        }
    }

    public static class PersonAlreadyExistsException
            extends RuntimeException {
        public PersonAlreadyExistsException(
                String message, Throwable cause) {
            super(message, cause);
        }
    }
}
~~~

What is worth noting?

- Only **`NameAlreadyBoundException`** is translated into `PersonAlreadyExistsException`.
- Schema, LDAP ACL, TLS, and timeout errors are **not** turned into conflicts.
- Business messages do not include passwords, internal entry data, or raw LDAP responses.
- An API layer can map `PersonAlreadyExistsException` to HTTP **409 Conflict**, though not every LDAP application is an HTTP service; a CLI or message consumer may use a more appropriate outcome.
- The example nests the exception inside the service to remain self-contained; in a real project, use shared domain exceptions/results.

### HTTP 409 Differs from HTTP 500 or 503

If the system exposes a REST API for creating employees, scenarios should be clearly distinguished:

| Scenario | Suggested API response | Reason |
| --- | --- | --- |
| New entry created successfully | `201 Created` | New resource created |
| DN/identifier already exists | `409 Conflict` | Conflict with existing resource |
| Invalid input | `400 Bad Request` or `422 Unprocessable Content` per contract | Not a duplicate-entry error |
| Caller lacks permission | `403 Forbidden` or information-hiding policy | Not permitted to create entry |
| LDAP temporarily unavailable | `503 Service Unavailable` per policy | Not an "already exists" error |
| Unknown backend error | Appropriate `5xx` with internal monitoring | Do not guess it is a conflict |

These are **API contract** recommendations, not automatic mappings by Spring LDAP. Also decide whether revealing that a specific UID already exists is permitted: for sensitive endpoints, messages may need to be generic enough to prevent *user enumeration*.

## 7. "Check Before Creating" Does Not Eliminate Conflicts

A seemingly safe approach:

~~~text
If uid=an is not found
    call bind() to create uid=an
~~~

This can improve UX, yet **does not guarantee uniqueness** when multiple users or instances operate concurrently.

Two concurrent requests:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant D as LDAP server
    A->>D: Search uid=an
    B->>D: Search uid=an
    D-->>A: Not found
    D-->>B: Not found
    A->>D: Add uid=an,ou=people
    D-->>A: success
    B->>D: Add uid=an,ou=people
    D-->>B: entryAlreadyExists (68)
~~~

This is a *time-of-check to time-of-use* (TOCTOU) bug. Between the search and Add, another request may have already created the entry.

**Rule:** if business logic requires *create-only*, let the LDAP server enforce uniqueness on Add by DN. The application must still **catch duplicate errors** even after performing a pre-check. Pre-checks are useful for providing feedback before submitting a form, but must never be treated as a synchronization lock or security control.

Furthermore, a pre-search might return 0 entries due to ACLs, scope, or replication lag even when the entry already exists at the Add target. Thus, **search returning nothing** does not necessarily mean **the DN is free**.

## 8. DN Uniqueness Differs from Business Attribute Uniqueness

An application may have two OUs:

~~~text
uid=an,ou=employees,dc=example,dc=org
uid=an,ou=contractors,dc=example,dc=org
~~~

The two DNs **differ**, so LDAP does not automatically prevent both from coexisting just because they share `uid=an`.

If business logic uses UID as a system-wide login name, choose one of the explicitly designed approaches:

- Provision all accounts in a single unique-DN region, with RDNs based on normalized UIDs per policy.
- Enable and configure a server-supported **unique attribute** policy over the appropriate scope.
- Use a centralized identity provisioning service with synchronization/locking and race protection.
- Design another business key, such as an immutable internal ID; never assume values like `cn` or `mail` are inherently unique.

Even with a server-side uniqueness extension, **error codes and error-reporting policies may differ** from duplicate-DN errors. Do not assume every uniqueness violation returns `entryAlreadyExists (68)` or maps to `NameAlreadyBoundException`.

### Do Not Compare DNs as Unnormalized Strings

DNs have escape syntax, multiple RDN types, and LDAP name-matching rules. Special characters like commas must be properly encoded. Use `LdapNameBuilder` or `Name/LdapName` types instead of concatenating or splitting DNs with `split(",")`.

Even when using `LdapName.equals(...)` to check certain cases on the client, **the server remains the ultimate authority on entry name collisions** according to its schema and semantics.

## 9. Why Should You Not Immediately Switch from `bind(...)` to `rebind(...)`?

When hitting `NameAlreadyBoundException`, a seemingly easy fix is replacing:

~~~java
ldapTemplate.bind(entry);
~~~

with:

~~~java
ldapTemplate.rebind(entry);
~~~

However, this **changes the business contract**: from "create only if absent" to a JNDI operation meaning **replace the binding at that name**. It is not a safe universal fix for duplicate-DN errors.

Suppose an entry already exists:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: an
cn: Nguyen Van An
sn: Nguyen
mail: an@example.org
telephoneNumber: +84 28 1111
description: Managed by HR
~~~

A duplicate creation request carries only `uid`, `cn`, and `sn`. If `rebind` is applied carelessly, the recreated attribute set may lack `mail`, `telephoneNumber`, or `description`. Depending on the provider and operation mechanics, replacing the entry can wipe out data managed by other systems.

| Goal | API to consider | Meaning |
| --- | --- | --- |
| Only create new entry, do not touch existing one | **`bind(...)`** | Receives conflict error when DN already exists |
| Only edit `mail` of existing entry | **`modifyAttributes(...)`** | Selective attribute modification |
| Deliberately replace binding with complete dataset | **`rebind(...)`**, after verifying semantics | Risks affecting existing attributes |
| Change RDN or move OU | **`rename(...)` / Modify DN** | Renaming/moving, not duplicate creation |
| Delete existing entry | **`unbind(...)`** | Deletes specific DN, usually requires entry to be a leaf |

**Never use `rebind` as "try to create, and if present, update" merely to avoid catching exceptions.** Explicitly decide between create, update, replace, and rename; each operation has its own authorization, auditing, and concurrency semantics.

### If Business Logic Truly Requires Upsert

"Upsert" can mean different things:

1. If entry does not exist → create; if already exists → **do nothing**.
2. If entry does not exist → create; if already exists → **update specific attributes**.
3. If entry does not exist → create; if already exists → **replace all application-owned data**.

These three contracts differ. Define the exact requirement before coding, especially regarding cases where the existing entry belongs to **a different subject**. Resolving conflicts may require reading back the entry with appropriate permissions, checking an immutable identifier, and only then applying permitted changes.

When multiple writers exist, a "search then bind or modify" sequence is not inherently an atomic transaction across two LDAP requests. To prevent overwrites under contention, design around mechanisms supported by the LDAP server.

## 10. Retrying on Network Errors: A State Very Easily Confused with Duplicate DN

Suppose the service sends an Add request for UID Lan, the server creates the entry successfully, and the network drops before the client receives the response:

~~~text
Client                          LDAP server
  | --- Add(uid=lan) ----------> |
  |                              | Entry created successfully
  | <---- response lost --------X |
  | Timeout                      |
~~~

From the application's perspective, the first request reports a **timeout** even though the entry may have been created. If the client immediately resends the same Add, the server returns `entryAlreadyExists (68)`.

In this situation, the duplicate error on retry **does not prove the original request failed**. It is an *ambiguous outcome*: the server may have saved the data, or another actor may have created the entry in the meantime.

### Safe Recovery Workflow

1. Classify the initial failure: **was result 68 clearly received**, or was it a **timeout/connection error with uncertain outcome**?
2. If the outcome is uncertain, once connectivity recovers, **read back the target DN** using an appropriately privileged account.
3. Compare attributes used to identify records **created by the application's request**, such as a pre-designed immutable ID / operation ID if allowed by the schema.
4. If the existing entry truly matches the completed request, you can return an idempotent outcome per the API contract.
5. If an entry shares the DN yet cannot be verified as the same request/subject, report a conflict or escalate to reconciliation; **do not overwrite**.
6. Never retry indefinitely. Enforce retry caps, backoff, and connection-error monitoring.

In sensitive systems, an **idempotency key** can be managed at the application's API/database layer. However, a key sitting solely in an HTTP header does not automatically tell LDAP a duplicate request is valid; the system must design how to reconcile write results.

### Should Every `NameAlreadyBoundException` Be Treated as Success?

**No.** There are at least two very different causes:

- The client is retrying the exact request that previously succeeded.
- Another subject's account/entry already occupies the DN, or a genuine conflict occurred.

Only when the application has **strong evidence** of identity and resource contents may it return "already processed" under idempotency semantics. Never automatically read and return existing entry data to an unauthorized caller.

## 11. Distinguishing Entry-Already-Exists from Other Creation Errors

The LDAP server also enforces DIT structure, schemas, ACLs, and authentication policies. A diagnostic table helps avoid mishandling:

| Situation | Common LDAP code | What to check |
| --- | --- | --- |
| Target DN already has an entry | **`entryAlreadyExists (68)`** | Effective DN, duplicate creation request, race/retry state |
| Parent DN does not exist | `noSuchObject (32)` | Parent OU, `ContextSource` base, relative DN |
| Lacks permission to add entry | `insufficientAccessRights (50)` | Service account ACLs and target branch |
| Missing MUST attribute / wrong object class | `objectClassViolation (65)` | `cn`, `sn`, object class chain, schema |
| Attribute value violates syntax | `invalidAttributeSyntax (21)` | Attribute type syntax, input data |
| Other constraint violation | `constraintViolation (19)` | SINGLE-VALUE, server policies, limits |
| Invalid DN name | `invalidDNSyntax (34)` | RDN escaping, DN structure, unvalidated input |
| Invalid connection bind DN or password | `invalidCredentials (49)` | Secret, bind identity, and auth mechanism |
| Server requires stronger auth protection | `strongerAuthRequired (8)` | TLS/SASL and server policy |
| Connection/TLS failure | Timeout, handshake, or communication error | Hostname, CA, network, pooling, timeout |
| Naming scope or permissions hide info | May produce other errors or empty results | Referrals, ACLs, server policies |

These are **typical** results, not a guarantee that every server picks the exact same code when multiple conditions fail simultaneously. For instance, a server may check permissions before disclosing whether an entry exists.

**How to investigate:** record the operation type, target DN per data-protection policies, result code/exception type, service bind identity, and correlation ID. Never print passwords, credentials, full entries, or sensitive data into logs.

## 12. Accounts, TLS, and Permissions When Creating Entries

An LDAP access configuration may look like:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=app-writer,ou=services,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

These illustrative values are environment-supplied. Passwords must be injected via a secret manager or managed secret configuration; **never store real passwords in Git**.

For entry-creation operations, consider all of the following together:

- **TLS:** simple bind sends credentials over the wire; use LDAPS or StartTLS with verified certificates, hostnames, and CAs.
- **Base DN:** choose the right suffix, avoiding duplicating `dc=example,dc=org` when building relative DNs.
- **ACLs:** grant add permission only inside the business OU; avoid using a directory administrator account for every endpoint.
- **Schema:** RDN attributes and `objectClass` must be valid; the server is the final verifier.
- **Input:** restrict UIDs, reject policy-violating values, and construct RDNs with a builder rather than string concatenation.
- **Access to existing data:** when reporting a conflict, do not arbitrarily return the existing entry's name, email, or DN to the client.
- **Auditing:** log operations and appropriate outcomes without leaking passwords or unauthorized data.
- **Resource limits:** verify timeouts, retries, and pooling; pay special attention to the lifecycle of pooled connections bound with old credentials after secret rotation.

A narrow `ContextSource.base` **does not replace ACLs**: a client can configure names inside one OU, yet actual permissions remain enforced by the LDAP server. Likewise, syntactically escaped DNs **do not grant business authorization** for a user to register an arbitrary UID.

## 13. Testing "Create New" Logic Before Connecting to a Server

There are two levels to verify:

1. **Unit tests:** verify the service builds the DN, attaches required attributes, and invokes `LdapTemplate.bind(...)` per the create-only contract.
2. **Integration tests:** verify the real LDAP server returns duplicate errors, Spring LDAP translates them as expected, and existing entries remain untouched.

### Unit Test: Building the Right DN and Attributes

Example using Mockito and JUnit 5 with `PersonProvisioningService` from section 6:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;

class PersonProvisioningServiceTest {

    @Test
    void bindsExpectedDnAndAttributes() {
        LdapTemplate template = mock(LdapTemplate.class);
        PersonProvisioningService service =
                new PersonProvisioningService(template);

        service.createPerson("lan", "Le Thi Lan", "Le");

        ArgumentCaptor<DirContextOperations> captured =
                ArgumentCaptor.forClass(DirContextOperations.class);
        verify(template).bind(captured.capture());
        verifyNoMoreInteractions(template);

        DirContextOperations entry = captured.getValue();
        assertEquals("uid=lan,ou=people", entry.getDn().toString());
        assertEquals("lan", entry.getStringAttribute("uid"));
        assertEquals("Le Thi Lan", entry.getStringAttribute("cn"));
        assertEquals("Le", entry.getStringAttribute("sn"));
    }
}
~~~

This test verifies data **prepared for creation** without a real LDAP server. It does not prove schemas, ACLs, DN uniqueness, or how Spring translates JNDI exceptions. Integration tests are required for those.

### Testing That Invalid Input Does Not Create an Entry

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.LdapTemplate;

class PersonProvisioningValidationTest {

    @Test
    void blankUidDoesNotCallLdap() {
        LdapTemplate template = mock(LdapTemplate.class);
        PersonProvisioningService service =
                new PersonProvisioningService(template);

        assertThrows(IllegalArgumentException.class,
                () -> service.createPerson(" ", "Lan", "Le"));

        verifyNoInteractions(template);
    }
}
~~~

In a real project, validation should additionally verify UID format/length/allowlist, canonicalization per policy, and caller authorization. The unit test ensures invalid input is rejected **before** issuing an LDAP request.

## 14. Integration Testing: Creating the Same DN Twice

To reproduce duplicate errors accurately, use a lab LDAP server with controlled schema and data—for example, a test LDAP container. Parent `ou=people` must exist, and the test account must have add/delete permissions in the designated OU.

Steps:

1. Generate a UID with a test prefix and random suffix to avoid colliding with existing data.
2. Call `createPerson(uid, ...)` once and verify the entry was created.
3. Call **the same method with the same UID** a second time.
4. Verify the service throws the domain error `PersonAlreadyExistsException` (or chosen error adapter).
5. Read back the entry to prove the second attempt **did not overwrite** `cn`, `sn`, or `mail`.
6. Delete **only the entry created by the test**, ensuring controlled cleanup.
7. Test with two concurrent tasks to verify one request succeeds while the other hits a conflict.

JUnit skeleton example (run only against a lab directory with an authorized account):

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.UUID;
import javax.naming.Name;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

class DuplicateEntryIntegrationTest {

    private PersonProvisioningService service;
    private LdapTemplate ldapTemplate;

    @Test
    void secondAddFailsWithoutReplacingFirstEntry() {
        String uid = "lab-" + UUID.randomUUID().toString().replace("-", "");
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        boolean created = false;
        try {
            service.createPerson(uid, "First Name", "First");
            created = true;

            assertThrows(
                    PersonProvisioningService.PersonAlreadyExistsException.class,
                    () -> service.createPerson(uid, "Changed Name", "Changed"));

            // Add lookup/assertion reading back entry's cn/sn:
            // must still be First Name / First.
        } finally {
            if (created) {
                ldapTemplate.unbind(dn);  // Only clean up the created test entry.
            }
        }
    }
}
~~~

This is an **illustrative skeleton**: `service` and `ldapTemplate` must be injected from integration test configuration. It does not spin up a server or OU automatically, and cleanup must follow test environment policies. In practice, read back attributes before cleanup to explicitly verify non-overwrite behavior.

### Additional Cases to Include

| Scenario | What to verify |
| --- | --- |
| Create nonexistent UID | Entry added cleanly with proper DN and schema |
| Re-create same DN, different attributes | Conflict, old data not overwritten |
| Same UID under two different OUs | Understand uniqueness scope; do not confuse with duplicate DN |
| Parent OU missing | Distinguish `noSuchObject` from `NameAlreadyBoundException` |
| Account lacks add permission | Distinguish ACL error from conflict error |
| Wrong service password | Auth error not translated into "already exists" |
| Search pre-check, two concurrent threads | Must still handle Add race error |
| Lost response after Add | Verify state before deciding to retry |
| DN with special characters | Builder escapes properly; cannot inject extra RDNs via UID |
| Replicated environment | Do not treat empty replica search as proof name is free on writer |

**Never run create/delete tests on production.** Mocking `LdapTemplate` cannot verify result code 68 or server policies; integration tests are essential for real behavior.

## 15. Practical Exercise: Handling Four Entry Creation Outcomes

Given `ContextSource.base = dc=lab,dc=example,dc=org` and branch:

~~~text
ou=people,dc=lab,dc=example,dc=org
├── uid=an
└── uid=binh
~~~

The application needs to create new entries using `LdapTemplate.bind(...)`. Assume the test account has add permissions under the OU and the LDAPS connection is verified.

### Tasks

1. A user submits `uid=chi` (not yet present). Predict the outcome if parent DN, schema, and ACLs are all valid.
2. A user submits `uid=an`, which already exists. Give the common LDAP result code and exception names in JNDI/Spring LDAP.
3. A client sends `uid=an` with a different `cn` from the old data. Should you use `rebind(...)` to "fix" `NameAlreadyBoundException`? Why or why not?
4. Two instances both check that `uid=lan` does not exist and then both send Add. Why can both pre-checks pass while only one Add succeeds?
5. One request creating Lan times out, and a retry reports a duplicate DN. Can you conclude the first attempt failed?
6. Two DNs exist: `uid=an,ou=people,...` and `uid=an,ou=contractors,...`. Are both always forbidden by LDAP?
7. In an HTTP API, why must duplicate-DN errors be distinguished from insufficient permissions and TLS errors?
8. When business code catches the exception, should it use `javax.naming.NameAlreadyBoundException` or `org.springframework.ldap.NameAlreadyBoundException`?

### Answers with Explanations

| Question | Answer |
| --- | --- |
| 1 | LDAP Add can succeed and create `uid=chi,ou=people,...` |
| 2 | Typically result code **`68 — entryAlreadyExists`**; JNDI throws `javax.naming.NameAlreadyBoundException`, and Spring LDAP typically translates it to `org.springframework.ldap.NameAlreadyBoundException` |
| 3 | Not automatically. `rebind` has binding-replacement semantics, risking impact to existing attributes; use a dedicated update/replace workflow |
| 4 | Because pre-check and Add are two separate operations; the other request may add the entry in between |
| 5 | No. The response may have been lost after the server wrote the entry; verify state and entry origin first |
| 6 | Not by default. The two DNs are different; organization-wide uniqueness is an extra policy |
| 7 | Conflict is an existing-data error; missing permission relates to ACLs; TLS/network errors may be transient outages or uncertain outcomes |
| 8 | With raw JNDI use `javax.naming`; with a service using `LdapTemplate`, catch the exception translated by Spring LDAP, checking version/provider |

### API Design Exercise

An employee profile creation endpoint accepts only `uid`, `cn`, and `sn`. Build a response table covering three main states:

| Backend outcome | Business state | Suggested response |
| --- | --- | --- |
| `bind(...)` completes and server confirms success | Newly created | `201 Created` |
| Confirmed `NameAlreadyBoundException` | Duplicate identifier | `409 Conflict` or generic message if anti-enumeration is required |
| Timeout after sending Add, unclear whether server processed it | Uncertain outcome | Do not blindly return "already exists"; track state and reconcile before retrying |

**Extension:** propose an idempotency strategy that proves "the existing entry is the exact one created by this request" without reading/exposing unauthorized data. You can store an idempotency key at the application layer, paired with authorization and write-result verification, instead of treating every duplicate DN as success.

## 16. Checklist and Key Takeaways

- [ ] `ContextSource.base` is accurate; target DN is built relatively with `LdapNameBuilder`, without duplicating suffixes.
- [ ] Parent OU exists, and object classes and MUST attributes match the schema.
- [ ] Creation uses **`LdapTemplate.bind(...)`**, not LDAP Bind authentication.
- [ ] Service handles **`NameAlreadyBoundException`** explicitly without swallowing other errors.
- [ ] Do not treat search pre-checks as race-prevention locks; LDAP Add is the final arbiter of whether a DN already exists.
- [ ] Do not replace every `bind` call with `rebind` to avoid duplicate errors.
- [ ] Enforce uniqueness at the right business scope: **DN** differs from **organization-wide UID**.
- [ ] On timeout after a write, verify state before retrying; do not over-infer from result 68 on the subsequent attempt.
- [ ] Service account has least-privilege ACLs, connections use certificate-verified LDAPS/StartTLS, and secrets are protected.
- [ ] API does not leak existing account details outside authorized scope.
- [ ] Unit test DN/attribute construction and business mapping; integration test duplicate creation on a lab LDAP server.

**Core takeaway:** `NameAlreadyBoundException` in an entry-creation context signals that **Add cannot create another entry at an already-existing DN**. Turn it into an intentional business outcome rather than treating it as an excuse to accidentally overwrite data, escalate permissions, or retry uncontrollably.

### References

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [Java SE 17 — JNDI NameAlreadyBoundException](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/NameAlreadyBoundException.html)
- [RFC 4511 — Lightweight Directory Access Protocol, Add operation and result codes](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512)
- [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514)
