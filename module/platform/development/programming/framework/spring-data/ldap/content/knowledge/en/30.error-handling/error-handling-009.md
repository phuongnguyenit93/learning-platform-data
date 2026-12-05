# Retries by Error Type and Operation Idempotency

## Learning Objectives

When a **SPRING_DATA_LDAP** application calls an LDAP server, errors can arise from flaky networks, overloaded servers, invalid credentials, invalid schemas, ACL denials, or concurrent data changes. Retrying helps overcome certain transient failures, yet retrying every exception can amplify load, lock out accounts, create duplicates, or corrupt data after a write succeeded on the server while its response was lost.

This lesson belongs to the **Error Handling** chapter and focuses on two questions before any retry:

1. **Is this error likely to resolve on its own?**
2. **If the operation already succeeded while the client missed the response, will running it again cause side effects?**

You will classify Spring LDAP exceptions, select operations safe to retry, design backoff and deadlines, handle indeterminate write outcomes, and configure selective retries with Spring Retry.

After this lesson, you will be able to:

- Distinguish transient, permanent, and ambiguous-outcome failures.
- Recognize common Spring LDAP exceptions.
- Decide which operations can be retried directly and which must be reconciled first.
- Explain why a timeout after Add/Modify/Delete/Rename does not prove the server did not write data.
- Apply bounded retries, exponential backoff, jitter, and deadlines.
- Configure `RetryTemplate` to retry only allowlisted exceptions.
- Design idempotency keys, read-after-write verification, and conflict handling.
- Prevent retry storms, circuit-breaker loops, and nested retries.
- Test retries with fault injection and verify LDAP state after each scenario.

## 1. Retries Are Not the Fix for Every Error

A user search request may fail because the LDAP server is temporarily unavailable. Retrying after a brief pause may succeed. However, if a request is rejected due to a malformed filter or invalid bind password, resending the identical request will not make the error go away.

For write operations, the problem is even harder. For example:

1. The application sends an AddRequest to create uid=an.
2. The LDAP server creates the entry successfully.
3. The network drops before the response reaches the application.
4. The application sees a timeout and does not know whether the entry was created.
5. If it resends the AddRequest, the server returns entryAlreadyExists.

A timeout only indicates that **the client did not receive the result on time**. It does not prove the server did not execute the operation.

~~~mermaid
sequenceDiagram
    participant App as Spring application
    participant LDAP as LDAP server
    App->>LDAP: Add uid=an
    LDAP->>LDAP: Persist entry
    LDAP--xApp: Response lost due to network
    App->>App: Timeout, outcome unknown
    App->>LDAP: Retry Add uid=an
    LDAP-->>App: entryAlreadyExists
    Note over App,LDAP: Must reconcile state before concluding failure
~~~

**Principle:** retrying is safe only when the error is likely transient and either the operation is safe to repeat or the application has a mechanism to verify and resolve an indeterminate state.

## 2. Three Outcome Categories to Distinguish

| Category | Meaning | Examples | Action |
| --- | --- | --- | --- |
| **Transient failure** | Likely to resolve after a short interval | Connection reset, service unavailable, temporary resource exhaustion | Bounded retry if the operation is safe |
| **Permanent failure** | Requires fixing input, permissions, or configuration | Invalid filter, invalid DN, invalid credentials, schema violation, access denied | Do not retry; return business or operational error |
| **Ambiguous outcome** | Unknown whether the server committed the operation | Timeout/connection loss after sending Modify/Add/Delete/Rename | Re-read state, reconcile, and only then decide |

An exception class alone does not always reveal commit state. For example, `CommunicationException` can occur before the request reaches the server or after the server has performed the write. Therefore, combine **operation type**, **failure timing**, **cause**, **server result code**, and **read-after-write checks**.

### 2.1. Transient Does Not Automatically Mean Safe to Retry

`ServiceUnavailableException` usually indicates the server/service is temporarily unavailable. `CommunicationException` can indicate a communication failure. However:

- Search can be re-run because it does not modify the directory.
- Add may have created the entry before the response was lost.
- Modify may have added or removed values before the response was lost.
- Delete may have deleted the entry before the response was lost.
- Rename may have changed the DN before the response was lost.

Thus, transient classification is a necessary condition, yet write operations also require evaluating idempotency.

### 2.2. Permanent Errors Must Not Be Masked by Retries

Errors such as invalid search filter, invalid DN, schema violation, or insufficient access rights generally require fixing code, data, or ACLs. Retrying the same input merely repeats the failure and adds load.

Do not configure retries on all `RuntimeException`, `NamingException`, or every LDAP error hoping the policy will figure it out on its own.

## 3. Spring LDAP's Exception Hierarchy

Spring LDAP provides an unchecked exception hierarchy in package `org.springframework.ldap`, mirroring many JNDI exception types. These exceptions inherit from Spring LDAP's `org.springframework.ldap.NamingException`; do not confuse them with `javax.naming.NamingException`.

Common types:

| Spring LDAP exception | Typical Meaning | Initial Retry Policy |
| --- | --- | --- |
| **CommunicationException** | Connection loss, network or communication provider error | Can retry safe operations; writes need reconciliation |
| **ServiceUnavailableException** | Directory service unavailable | Can perform bounded retry |
| **InsufficientResourcesException** | Server/provider out of resources | Can retry with backoff if server recovers |
| **TimeLimitExceededException** | Search exceeded time limit | Usually optimize query/limits first; do not retry continuously |
| **SizeLimitExceededException** | Results exceeded size limit | Do not retry identical query; paginate or narrow scope |
| **AuthenticationException** | Bind/authentication failed | Do not retry same credentials |
| **AuthenticationNotSupportedException** | Server does not support authentication mechanism | Do not retry; fix configuration |
| **NoPermissionException** | Operation denied due to permissions | Do not retry; check ACLs |
| **InvalidSearchFilterException** | Malformed filter syntax | Do not retry; fix filter |
| **InvalidNameException** | Invalid DN/name | Do not retry; fix DN |
| **SchemaViolationException** | Entry/attribute violates schema | Do not retry; fix data/schema |
| **NameAlreadyBoundException** | DN already exists on bind/add | Reconcile entry; do not blindly retry add |
| **NameNotFoundException** | DN/base does not exist | Usually business error or stale reference |
| **NoSuchAttributeException** | Attribute/value absent during operation | Reconcile if caused by retry; do not retry blindly |
| **AttributeInUseException** | Attribute already in use or conflicting | Analyze result code/operation; do not retry by default |
| **PartialResultException** | Partial results returned, often referral-related | Handle referrals/server specifics; do not treat as full success |
| **ReferralException / LdapReferralException** | Server returned a referral | Configure referral strategy or handle referral; do not retry infinitely |
| **UncategorizedLdapException** | Could not classify into a specific exception | Inspect cause/result code; do not retry by default |

This is a baseline policy, not an absolute mapping table. Providers and servers may return different exceptions for the same scenario. Record the actual exception type, root cause, and normalized LDAP result codes observed in your environment.

### 3.1. Spring LDAP NamingException Differs from Spring DAO DataAccessException

`org.springframework.ldap.NamingException` is Spring LDAP's own unchecked exception hierarchy. It extends `NestedRuntimeException`; not every `LdapTemplate` error automatically becomes an `org.springframework.dao.DataAccessException`.

Therefore, when configuring retries or exception handlers, use the exact classes in `org.springframework.ldap`. If the application layer wants to normalize errors into domain exceptions, translate them at the adapter/service boundary while preserving the cause for internal diagnostics.

### 3.2. Do Not Classify Solely by Message Text

Avoid:

~~~java
if (ex.getMessage().contains("timeout")) {
    retry();
}
~~~

Messages can vary across JDKs, providers, servers, locales, or library versions. Classify by exception type and cause chain; if LDAP result codes are needed, map codes to an application-controlled enum.

### 3.3. Common LDAP Result Codes

| Result code | Name | Meaning | Handling Direction |
| ---: | --- | --- | --- |
| 3 | timeLimitExceeded | Search exceeded time limit | Narrow query/adjust limits; do not retry repeatedly |
| 4 | sizeLimitExceeded | Search exceeded size limit | Paginate or narrow scope |
| 16 | noSuchAttribute | Attribute/value does not exist | Check schema/state before deciding |
| 19 | constraintViolation | Violates constraint/schema | Do not retry with same data |
| 20 | attributeOrValueExists | Attribute/value already exists | Reconcile; prior write may have succeeded |
| 21 | invalidAttributeSyntax | Value has invalid syntax | Fix data/converter |
| 32 | noSuchObject | DN/base does not exist | Check DN/stale reference; after delete this may be desired state |
| 49 | invalidCredentials | Invalid credentials | Do not retry same credentials; avoid account lockout |
| 50 | insufficientAccessRights | Insufficient permissions | Check ACLs/identity; do not retry |
| 51 | busy | Server busy | Can retry safe operations with backoff if policy permits |
| 52 | unavailable | Server unavailable | Can perform bounded retry of safe operations |
| 53 | unwillingToPerform | Server refuses execution | Verify policy/constraints; do not retry by default |
| 68 | entryAlreadyExists | DN already exists | Reconcile entry; do not overwrite |

Result codes may translate into different exceptions depending on the JNDI provider. Do not write policy depending solely on numeric codes if the application only receives exception type/cause. Document actual mappings on supported servers.

### 3.4. Be Careful with Partial Results

Some LDAP servers, especially with referrals or result limits, may return a partial result set and then raise **PartialResultException** or **SizeLimitExceededException**. `LdapTemplate` has ignore-exception options to accommodate certain server configurations:

- **ignorePartialResultException**: if enabled, `PartialResultException` may be ignored and the search returns the entries collected so far.
- **ignoreSizeLimitExceededException**: if enabled, `SizeLimitExceededException` may be ignored to return the partial results received. Current Spring LDAP API documentation notes this option defaults to `true` since version 2.0.

`ignorePartialResultException` defaults to `false` in current configurations. Explicitly check the setters/configuration on `LdapTemplate` rather than relying on defaults from other versions.

This is neither a retry nor a sign of complete results. For authorization, membership, or data-sync use cases, partial results can cause the application to wrongly conclude a user is not in a group or data was deleted. Only ignore the exception when the business case tolerates incomplete results and responses/telemetry explicitly surface the partial status.

## 4. Retry Matrix by Operation

| Operation | Safe to Retry Directly? | Conditions |
| --- | --- | --- |
| Search | Usually yes | Read-only query, stable scope/limits, sufficient deadline remaining |
| Lookup | Usually yes | Read-only; result may still change due to concurrent updates |
| Service account bind | Conditionally | Retry transient transport/service errors only; never retry invalid credentials |
| User bind for authentication | Very cautiously | Do not repeat wrong passwords; respect lockout/rate limits |
| Add entry | Do not retry blindly | Re-read DN; if entry exists, compare state/identity before treating as success |
| Add attribute value | Do not retry blindly | Re-read attribute; duplicate may mean prior operation succeeded |
| Remove attribute value | Do not retry blindly | Re-read attribute; absent value may mean prior delete succeeded |
| Replace attribute | Only when semantics are clear | May overwrite newer updates from another request; need version/assertion or reconciliation |
| Delete entry | Do not retry blindly | Check whether DN still exists and matches the target |
| Rename/move DN | Do not retry blindly | Inspect both old and new DNs, then reconcile references |
| Modify group membership | Do not retry blindly | Re-read the exact member value and handle duplicate/missing cases |

### 4.1. Read Operations

Search and lookup do not modify the directory and can usually be retried on transient transport/service failures. Still, retries do not guarantee identical results: data can change between reads. If you need a consistent snapshot, standard LDAP searches do not provide tree-wide transactional snapshots.

### 4.2. Write Operations

A write may have been executed by the server even when the client receives a timeout. For writes, distinguish:

- **Request not yet sent:** usually safe to retry if the transport error occurred before transmission.
- **Sent but no response received:** outcome unknown; re-read state first.
- **LDAP result code received:** server returned an outcome; act on the result code rather than retrying every error.

An LDAP client can rarely prove whether a request reached the server when a connection drops. Without proof, treat a write timeout as an **unknown outcome**.

## 5. Idempotency and Repeatability

An operation is idempotent when executing it once or multiple times with the same intent leaves the system in the same desired state.

Examples of business intent:

- "Ensure user An is a member of group Developers."
- "Ensure the entry's description equals value X."
- "Ensure no entry exists at this DN."

These intents can be implemented idempotently with proper state reads and conflict handling. However, raw LDAP operations are not always idempotent.

### 5.1. Evaluation Table

| LDAP Operation | Raw Retry | Why |
| --- | --- | --- |
| Search | Yes | Does not modify directory |
| Add entry | No | First attempt may have created entry; retry gets already exists |
| Modify ADD value | Not by default | First attempt may have added it; retry gets duplicate value |
| Modify REMOVE value | Not by default | First attempt may have removed it; retry gets no such attribute/value |
| Modify REPLACE value | Conditionally | May overwrite newer updates from another request |
| Delete entry | Not by default | First attempt may have deleted it; retry gets no such object |
| Modify DN/Rename | No | Old DN may be gone; new DN may already exist |

### 5.2. Ensure State Instead of Blindly Repeating Operations

For adding a member, write logic around desired state:

1. Resolve the group and user within permitted scope.
2. Read the current `member` attribute.
3. If the member is already present, return already-present or success per contract.
4. If absent, send Modify ADD for that single value.
5. On response timeout/connection loss, re-read the group.
6. If the value is now present, consider the desired state achieved.
7. If absent, you may retry within the remaining retry budget.
8. If unverifiable, return an unknown-outcome status so the workflow can reconcile later.

Read-before-write does not eliminate race conditions. Two concurrent requests can both read "absent" and both send ADD. Handle the duplicate result code as a reconcilable conflict rather than turning it into an unclassified system error.

### 5.3. Idempotency Keys at the Application Layer

The LDAP protocol has no universal idempotency key for Add/Modify. When requests arrive from an API or message queue, the application can persist an operation record:

~~~text
operationId: opaque UUID
operationType: ADD_GROUP_MEMBER
groupRef: group-opaque-17
memberRef: user-opaque-42
requestedAt: 2026-11-26T10:00:00Z
state: PENDING | APPLIED | FAILED | UNKNOWN
~~~

Store the operation record in storage suited to your architecture with a unique constraint on `operationId`. When the same `operationId` arrives again:

- APPLIED: return the stored result.
- PENDING: continue or lock execution per workflow rules.
- FAILED: allow retry only if the error is classified as retryable.
- UNKNOWN: reconcile LDAP state before sending another write.

Operation records require appropriate retention and access controls. Never use raw DNs, passwords, or member lists as idempotency keys.

## 6. Backoff, Jitter, Deadlines, and Retry Budgets

Immediate consecutive retries can overwhelm an already overloaded server. Use **exponential backoff** to space out retries and **jitter** to prevent multiple instances from retrying in lockstep.

Example base delay formula:

\[
d_n = \min(d_0 \times m^n,\ d_{\max})
\]

Where:

- \(d_0\): initial wait interval.
- \(m\): multiplier, typically greater than 1.
- \(n\): number of retries already performed.
- \(d_{\max}\): maximum wait interval.

Jitter picks a random duration around the base delay to spread retry requests across instances.

### 6.1. Example Retry Schedule

With initial delay 200 ms, multiplier 2, and max delay 2 seconds:

| Wait | Base Delay |
| --- | ---: |
| Retry 1 | 200 ms |
| Retry 2 | 400 ms |
| Retry 3 | 800 ms |
| Retry 4 | 1,600 ms |
| Subsequent retries | Up to 2,000 ms |

This is the base schedule before jitter. Actual retry counts must be bounded by the request's deadline.

### 6.2. Bounding Total Time

If an HTTP request has a 3-second deadline, you cannot configure a retry backoff totaling 10 seconds and expect the caller to wait. Total budget calculation:

**Total time = connection timeout + operation timeout + backoff delays + processing margin.**

Example:

- Connect timeout: 300 ms.
- Each LDAP operation timeout: 700 ms.
- Max 3 attempts.
- Backoff: 100 ms then 200 ms.
- Processing margin: 200 ms.

Estimated worst-case total: **3 × 700 + 300 + 100 + 200 + 200 = 2,900 ms**.

This illustrates budgeting; pool wait, DNS, TLS handshake, and provider timeouts may need separate accounting.

### 6.3. Retry Budgets Across Multiple Layers

If an API gateway retries 3 times, a service retries 3 times, and a message consumer retries 5 times, a single request can trigger up to 45 LDAP attempts (or more with extra layers). Only one layer should be the primary retry owner for an operation; other layers should cap or disable overlapping retries.

## 7. Configuring Selective Retries with Spring Retry

Spring Retry provides `RetryTemplate` to wrap operations and configure retry policies/backoff. Add dependencies compatible with your application's Spring Boot BOM/version:

~~~groovy
dependencies {
    implementation("org.springframework.ldap:spring-ldap-core")
    implementation("org.springframework.retry:spring-retry")
}
~~~

In Spring Boot projects already using the LDAP starter, `spring-ldap-core` may already be included transitively. Manage versions via proper dependency management rather than pinning arbitrary versions.

### 7.1. Retry Only Transient Transport/Service Errors

Example configuration:

~~~java
package org.example.directory.config;

import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.InsufficientResourcesException;
import org.springframework.ldap.ServiceUnavailableException;
import org.springframework.retry.support.RetryTemplate;

@Configuration
public class DirectoryRetryConfiguration {

    @Bean
    RetryTemplate ldapReadRetryTemplate() {
        return RetryTemplate.builder()
                .maxAttempts(3)
                .exponentialBackoff(200, 2.0, 2000, true)
                .retryOn(List.of(
                        CommunicationException.class,
                        ServiceUnavailableException.class,
                        InsufficientResourcesException.class))
                .build();
    }
}
~~~

In Spring Retry, **maxAttempts(3)** means at most three total executions, including the initial attempt. Exponential backoff includes randomization to spread out retry timing. The policy lists only three selected exceptions; other exceptions are not retried automatically.

This template is for read operations or operations with reconciliation. Do not apply this bean indiscriminately to all write operations.

### 7.2. Wrapping a Read-Only Search

~~~java
package org.example.directory.service;

import java.util.List;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.retry.support.RetryTemplate;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class DirectoryLookupService {
    private final LdapTemplate ldapTemplate;
    private final RetryTemplate ldapReadRetryTemplate;

    public DirectoryLookupService(
            LdapTemplate ldapTemplate,
            RetryTemplate ldapReadRetryTemplate) {
        this.ldapTemplate = ldapTemplate;
        this.ldapReadRetryTemplate = ldapReadRetryTemplate;
    }

    public List<PersonSummary> search(String uid) {
        LdapQuery ldapQuery = query()
                .base("ou=people")
                .where("uid").is(uid);

        return ldapReadRetryTemplate.execute(context ->
                ldapTemplate.search(
                        ldapQuery,
                        (ContextMapper<PersonSummary>) raw -> {
                            DirContextOperations entry =
                                    (DirContextOperations) raw;
                            return new PersonSummary(
                                    entry.getStringAttribute("uid"),
                                    entry.getStringAttribute("cn"));
                        }));
    }

    public record PersonSummary(String uid, String commonName) {}
}
~~~

The query must be built with validated base/scope/filter values. The retry callback must perform only reads; never trigger side effects inside the callback—such as sending emails, emitting events, or writing to a database—unless those side effects are independently idempotent.

### 7.3. Do Not Use Default Retry-All Behavior

Avoid configuring without a retry classifier:

~~~java
RetryTemplate.builder()
        .maxAttempts(5)
        .build();
~~~

If the default policy retries every `Exception`, errors like invalid filters, invalid credentials, schema violations, or access denials may be sent repeatedly. An explicit allowlist makes the retry policy reviewable and testable.

### 7.4. Retrying with Cause Chains

Intermediate layers may wrap exceptions. If a policy needs to inspect nested exceptions, Spring Retry's builder offers **traversingCauses()**. Enable it only after verifying the actual wrappers; never use a broad predicate such as all `IOException` or `RuntimeException` if doing so retries permanent errors.

## 8. Reconciling Writes After a Timeout

For write operations, build a dedicated flow instead of wrapping `modifyAttributes` directly in `RetryTemplate`.

### 8.1. Example: Ensuring a Member Exists

The following example illustrates **groupOfNames** with a `member` attribute holding DNs. The code uses `LdapTemplate` to read state and then adds a single value:

~~~java
package org.example.directory.service;

import java.util.ArrayList;
import java.util.List;
import javax.naming.Name;
import javax.naming.NamingEnumeration;
import javax.naming.directory.Attribute;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import javax.naming.ldap.LdapName;

import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.ServiceUnavailableException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.retry.support.RetryTemplate;
import org.springframework.stereotype.Service;

@Service
public class GroupMembershipService {
    private final LdapTemplate ldapTemplate;
    private final RetryTemplate ldapReadRetryTemplate;

    public GroupMembershipService(
            LdapTemplate ldapTemplate,
            RetryTemplate ldapReadRetryTemplate) {
        this.ldapTemplate = ldapTemplate;
        this.ldapReadRetryTemplate = ldapReadRetryTemplate;
    }

    public void ensureMember(Name groupDn, Name userDn) {
        if (containsMember(groupDn, userDn)) {
            return;
        }

        try {
            ldapTemplate.modifyAttributes(
                    groupDn,
                    new ModificationItem[] {
                        new ModificationItem(
                            DirContext.ADD_ATTRIBUTE,
                            new BasicAttribute("member", userDn.toString()))
                    });
        } catch (CommunicationException | ServiceUnavailableException ex) {
            // Write may have succeeded despite lost response.
            if (containsMember(groupDn, userDn)) {
                return;
            }
            throw ex;
        } catch (org.springframework.ldap.AttributeInUseException ex) {
            // Duplicate value: verify actual state.
            if (containsMember(groupDn, userDn)) {
                return;
            }
            throw ex;
        }
    }

    private boolean containsMember(Name groupDn, Name userDn) {
        List<String> members = ldapReadRetryTemplate.execute(context ->
                ldapTemplate.lookup(
                        groupDn,
                        new String[] {"member"},
                        (AttributesMapper<List<String>>) attrs -> {
                            List<String> values = new ArrayList<>();
                            Attribute member = attrs.get("member");
                            if (member == null) {
                                throw new IllegalStateException(
                                        "Unable to verify group member attribute");
                            }
                            NamingEnumeration<?> all = member.getAll();
                            try {
                                while (all.hasMore()) {
                                    values.add(String.valueOf(all.next()));
                                }
                            } finally {
                                all.close();
                            }
                            return values;
                        }));

        return members.stream().anyMatch(value -> sameDn(value, userDn));
    }

    private boolean sameDn(String value, Name expected) {
        try {
            return new LdapName(value)
                    .equals(new LdapName(expected.toString()));
        } catch (javax.naming.InvalidNameException ex) {
            return false;
        }
    }
}
~~~

This example illustrates the reconciliation flow. For other schemas, substitute the corresponding attribute and representation (`uniqueMember` or `memberUid`). Do not reuse the exact same code blindly across all servers. In production applications, handle missing groups, ACL errors during re-reads, and indeterminate verification results explicitly.

The example performs a single ADD and a read-back on failure. If read-back confirms the member is still absent, the method rethrows the original exception; a coordinator may decide on another attempt if the error is retryable and budget remains. Never wrap the entire method in a broad retry policy, as that repeats the write step without state checks.

### 8.2. Re-Reading Must Verify the Exact State

Seeing that the group exists is not enough. Verify:

- The exact group DN and naming context.
- The exact member DN/uid.
- The exact attribute holding membership.
- No duplicates or encoding mismatches.
- The caller/service still has read permissions to verify.

The service identity must have read permission on the membership attribute. If the attribute is absent from the response, do not treat it as an empty list: it could be due to ACLs, projections, or a schema-invalid entry. The example above fails closed when the `member` attribute is missing. If read-back times out or is denied by ACLs, the outcome remains UNKNOWN. Never treat a verification failure as proof that the write failed.

### 8.3. Handling Add Entry

When an Add entry times out:

1. Look up the target DN.
2. If absent, retry Add when budget remains and the original error was transient.
3. If present, compare `objectClass` and the operation's attributes.
4. If the entry matches the desired state, return success/already applied.
5. If the entry differs, return conflict; do not overwrite existing entries.

Never use `rebind` as a way to retry Add if there is any risk of overwriting data or `objectClass` values outside the request's scope.

### 8.4. Handling Delete and Rename

**Delete:** after timeout, look up the DN. If the entry is gone, the desired state may be considered reached; if still present, verify it is the intended target before retrying. If ACLs block lookup, the outcome is unknown.

**Rename:** after timeout, inspect both the old DN and new DN:

- Old DN exists, new DN absent: operation likely did not run; consider retrying.
- Old DN absent, new DN exists with matching entry identity: rename likely succeeded.
- Both exist or both absent: conflict/unknown; requires investigation.

Do not retry rename merely upon receiving `CommunicationException`; doing so can cause rename conflicts or act on the wrong entry.

### 8.5. Conditional Updates with LDAP Assertion Control

If the server supports **LDAP Assertion Control (RFC 4528)**, you can attach a precondition to Modify/Delete so the operation succeeds only when the entry is still in the expected state—for example, checking an attribute or version marker before modifying.

Assertion control detects concurrent updates and reduces read-to-write races. It is not an idempotency key and does not resolve lost responses after commit. On retry, the application must still re-read state or use an operation record to determine whether the prior write applied.

Control support and permissions depend on the LDAP server; test against the target provider/version before relying on it as a primary safeguard.

## 9. Timeouts, Retries, and LDAP Resource Limits

A retry policy does not replace timeouts on individual LDAP operations. If the first operation hangs too long, retries cannot start until that attempt finishes or is aborted.

Configure separately:

- **Connection timeout:** wait time to establish the TCP/TLS connection.
- **Read/response timeout:** wait time for an LDAP response when supported by the provider.
- **Search time limit:** server-side search processing limit.
- **Search count limit:** limit on returned entries.
- **Pool wait timeout:** wait time to acquire a connection when pooling.
- **Application deadline:** total time permitted by the caller.

Exact properties depend on `ContextSource`/provider and JDK/Spring LDAP versions. Verify actual configuration and test timeouts in a test environment; do not assume a search's `timeLimit` automatically bounds all LDAP operations.

### 9.1. Deadlines Must Propagate Across Layers

A retry attempt should not start if the remaining request time is insufficient for connect + operation + response processing. When the caller cancels the request, do not keep retrying in the background unless the operation has been handed off to a durable job with its own deadline.

When operations run through a message consumer, align the deadline with message processing time and visibility/ack timeouts. If the deadline expires, persist the outcome for reconciliation instead of blocking threads indefinitely.

## 10. Circuit Breakers and Retry Storms

Retries handle short-lived failures; circuit breakers prevent the application from repeatedly calling a dependency experiencing a sustained outage.

~~~mermaid
flowchart TD
    A["LDAP request"] --> B{"Circuit open?"}
    B -->|Yes| C["Fail fast / fallback"]
    B -->|No| D["Execute attempt"]
    D --> E{"Success?"}
    E -->|Yes| F["Return result"]
    E -->|No| G{"Retryable + budget left?"}
    G -->|Yes| H["Backoff + jitter"]
    H --> D
    G -->|No| I["Record failure"]
    I --> J{"Failure threshold reached?"}
    J -->|Yes| K["Open circuit"]
    J -->|No| L["Return classified error"]
~~~

Guidelines:

- Place the circuit breaker around an appropriate operation boundary, not opening/closing separately on isolated one-off exceptions.
- Run retries only when the circuit permits requests.
- Do not let a retry callback invoke another service that also retries independently without accounting for total attempts.
- Use bulkheads/concurrency limits to avoid spawning too many simultaneous LDAP connections or requests.
- Half-open probes should be lightweight and bounded.
- Never fall back by granting broader permissions or skipping membership checks when LDAP is unavailable.

### 10.1. Choosing the Right Failure Signal

Do not count invalid credentials, invalid filters, or schema violations as evidence that the LDAP server is unavailable. If every error increments the failure rate, the circuit breaker can trip even while the directory is healthy. Count only dependency availability/latency failures per tested policy.

## 11. Observing Retries in Production

Each logical operation should emit its own telemetry:

| Field | Example | Purpose |
| --- | --- | --- |
| operation | search, add-member, rename | Identifies operation type |
| directoryAlias | people-primary | Distinguishes configured endpoint |
| attempt | 1, 2, 3 | Tracks retry attempt count |
| outcome | success, failure, unknown | Final outcome |
| errorCategory | communication, unavailable, schema | Classifies failure |
| delayMs | 200, 400 | Evaluates backoff |
| durationMs | 350 | Measures latency |
| correlationId | opaque UUID | Correlates logs across one operation |

Metrics should use low-cardinality tags such as operation, directory alias, outcome, and error category. Never use DNs, UIDs, usernames, raw filters, or operationIds as metric tags.

Retry logs must indicate **which attempt number** ran, why it retried, how long it delayed, and how the overall operation ended. Never log bind passwords, tokens, or raw LDAP payloads.

### 11.1. Metrics Worth Monitoring

- `ldap.operation.attempts`: attempts per operation.
- `ldap.operation.retries`: retry count.
- `ldap.operation.exhausted`: operations that exhausted retry budget.
- `ldap.operation.unknown`: writes with indeterminate outcomes.
- `ldap.operation.duration`: total and per-attempt latency.
- `ldap.connection.failures`: failures opening or reconnecting connections.
- `ldap.circuit.state`: circuit breaker state.

Exact metric names follow your Micrometer/registry conventions; the key is separating logical operations from individual attempts.

## 12. Testing Retries and Idempotency

Do not test only that `RetryTemplate` invokes the callback three times. Verify the **final LDAP state** and external side effects.

### 12.1. Testing Read Retries When the Server Is Temporarily Unavailable

Using a mock or fault-injection server:

1. First call throws `ServiceUnavailableException`.
2. Second call throws `CommunicationException`.
3. Third call returns results.
4. Assert attempt count equals 3 and result matches expectations.
5. Assert backoff/deadline stayed within test budget.

### 12.2. Testing That Permanent Failures Do Not Retry

For `InvalidSearchFilterException` or `AuthenticationException`:

- Callback runs only once.
- No further delay or retry occurs.
- Exception maps to the expected error.
- No secrets or raw filters are logged.

### 12.3. Testing a Write That Succeeded While the Response Was Lost

Fault injection should simulate:

1. Server executes Add/Modify.
2. Test proxy drops the response.
3. Client receives `CommunicationException`/timeout.
4. Service performs read-after-write.
5. Service detects the desired state is already present.
6. No duplicate write is sent.

### 12.4. Test Matrix

| Case | Fault | Behavior to Verify |
| --- | --- | --- |
| Transient search | `ServiceUnavailable` before results | Retries within budget, returns results |
| Permanent search | `InvalidSearchFilter` | One attempt, returns error |
| Bind invalid password | `AuthenticationException` | No retry |
| Add timeout after commit | Response dropped after Add | Look up DN, no duplicate write |
| Modify ADD timeout after commit | Response dropped after Modify | Read member, confirm already present |
| Modify ADD duplicate | Value already exists | Reconcile and return appropriate status |
| Modify REMOVE timeout after commit | Response dropped | Read member, confirm absent |
| Delete timeout after commit | Response dropped | Look up DN, desired state absent |
| Rename timeout after commit | Response dropped | Inspect old/new DN and identity |
| ACL denied | Insufficient access | No retry |
| Schema violation | Invalid attribute | No retry |
| Retries exhausted | Server unavailable on all attempts | Returns final error, exhausted metric increments |
| Deadline exhausted | Total time exceeds request budget | Stops retrying |
| Concurrent add | Two requests add same member concurrently | Neither lost; duplicate reconciled |
| Nested retries | Both gateway and service retry | Total attempts bounded by policy |
| Circuit open | LDAP persistently unavailable | Fails fast, prevents retry storm |

### 12.5. Avoid Real Sleeps in Unit Tests

When unit-testing backoff, use a controllable clock/sleeper or mock policy so tests stay fast and deterministic. Reserve real timeout/network verification for integration tests; do not verify retry behavior by waiting through long real sleeps in every test.

## 13. Common Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| LDAP overloaded during outage | Retries without backoff or retrying all exceptions | Allowlist exceptions, exponential backoff, jitter, circuit breaker |
| Invalid credentials sent repeatedly | `AuthenticationException` treated as transient | Never retry credential failures; check secret and lockout policy |
| Add retry reports already exists | First attempt committed while response was lost | Look up DN, compare state, and reconcile |
| Modify retry reports duplicate value | ADD succeeded on prior attempt | Re-read attribute before sending write |
| Delete retry reports no such object | Prior Delete succeeded | Confirm DN absent and return success per desired-state contract |
| Rename retry fails | DN already moved on prior attempt | Check old/new DNs before retrying |
| Retries still time out | Per-attempt timeout too long or server overloaded | Cap operation timeout and total deadline |
| Layered retries multiply calls | Nested retries across gateway/service/consumer | Designate one retry owner and budget total attempts |
| Circuit breaker stays open | Threshold too low or unsuitable probes | Tune to traffic, failure rate, and recovery window |
| Retries mask schema bugs | Retry policy catches all `RuntimeException`s | Use an explicit exception allowlist |
| Search returns incomplete results | `PartialResult`/referrals ignored or size limit hit | Handle referrals/paging explicitly; do not treat partial as full success |

## 14. Retry Design Checklist for LDAP

- [ ] Classify transient, permanent, and ambiguous failures.
- [ ] Use Spring LDAP exception types/causes instead of string matching on messages.
- [ ] Never retry invalid credentials, invalid filters, invalid DNs, ACLs, or schema violations.
- [ ] Retry directly only for read-only operations on transient errors.
- [ ] Enforce read-after-write/reconciliation after write timeouts.
- [ ] Define idempotency semantics for Add/Modify/Delete/Rename.
- [ ] Cap max attempts and use exponential backoff.
- [ ] Enable jitter to spread out retries.
- [ ] Keep total retry time within the application deadline.
- [ ] Budget retries across gateway, service, job, and message consumer layers.
- [ ] Add circuit breakers/bulkheads where load and availability require them.
- [ ] Never fall back by bypassing authorization.
- [ ] Log attempts, error categories, and outcomes safely.
- [ ] Include integration tests simulating response loss after commit.
- [ ] Track unknown outcomes and run a reconciliation workflow.

## 15. Practice Exercises

1. Classify `CommunicationException`, `ServiceUnavailableException`, `AuthenticationException`, and `SchemaViolationException` as transient/permanent/ambiguous for each operation.
2. Why can Search usually be retried directly while Add entry cannot?
3. Describe a scenario where the server succeeded in executing Modify yet the client received a timeout.
4. Write a `RetryTemplate` retrying only `CommunicationException` and `ServiceUnavailableException`, with at most three attempts, exponential backoff, and jitter.
5. Design `ensureMember` for `groupOfNames`; handle duplicate adds and post-commit timeouts.
6. How do you distinguish a Delete that never ran from a Delete that ran while its response was lost?
7. Why should you not retry a user bind with an incorrect password?
8. Calculate total attempts when a gateway retries 3 times and a service retries 4 times. Propose a single retry owner.
9. Design a deadline budget when connect timeout is 300 ms, operation timeout is 500 ms, and max attempts is three.
10. Write a fault-injection test that drops the response after the LDAP server commits a Modify.
11. Why might read-after-write still fail to verify if ACLs forbid reading?
12. Design retry metrics and logs without recording raw DNs, usernames, or filters.

## 16. Summary

Proper retries begin with **classifying errors and determining operation state**, not wrapping every LDAP call in a loop. Transient transport/service failures can be retried when the operation is safe and retry budget remains. Credential, filter, DN, ACL, or schema errors require fixing the root cause and should not be retried.

Searches and lookups can usually be retried directly. Add, Modify, Delete, and Rename may have been committed by the server even when the client sees a timeout; treat that as an **ambiguous outcome**, re-read state, and reconcile before sending another write. Idempotency must be designed at the application layer through desired-state operations, operation IDs, conflict handling, and recovery workflows.

Use an exception allowlist with Spring Retry, exponential backoff, jitter, timeouts, and deadlines. Pair this with circuit breakers when needed to protect the system from retry storms. Finally, test not just attempt counts, but also the directory's final state after failures and lost responses.

### References

- [Spring LDAP — Exception API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/package-summary.html) — exception hierarchy and `NamingException` types.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html) — LDAP operations, exception handling, and search behavior.
- [Spring Retry — RetryTemplate API](https://docs.spring.io/spring-retry/docs/2.0.12/apidocs/org/springframework/retry/support/RetryTemplate.html) — programmatic retries.
- [Spring Retry — RetryTemplateBuilder API](https://docs.spring.io/spring-retry/docs/2.0.12/apidocs/org/springframework/retry/support/RetryTemplateBuilder.html) — `maxAttempts`, `retryOn`, `exponentialBackoff`, jitter, and cause traversal.
- [Spring Framework — Resilience Features](https://docs.spring.io/spring-framework/reference/core/resilience.html) — `RetryTemplate` and retry policies in Spring Framework.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511) — Add, Modify, Delete, Modify DN, and LDAP result codes.
- [RFC 4528 — LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528) — assertion control for conditional updates when supported by the server.
