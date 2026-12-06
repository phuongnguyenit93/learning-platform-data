# Handling Already-Unwrapped, Expired, or Wrong-Origin Tokens

## 1. Context and Objectives

In microservice architectures, a deployment pipeline often has to deliver sensitive credentials to a Java application: an AppRole SecretID, temporary login credentials, service credentials, or a Vault response payload. Sending these values directly in CI logs, email, long-lived environment variables, or intermediary brokers raises the risk of leakage.

**HashiCorp Vault response wrapping** lets the issuer send a **short-lived wrapping token** in place of the sensitive payload. The wrapped value sits in the **Cubbyhole** storage area attached to that token; the recipient exchanges the token for the real value via *unwrap*. Wrapping tokens are normally **single-use**: after a successful unwrap, the token cannot be reused to read the wrapped payload again.

This creates three common operational failure modes:

1. **Token already unwrapped:** the system receives the same token again, another consumer processed it first, or an unauthorized party consumed it.
2. **Token expired:** the token's lifetime (TTL) ended before the consumer received or processed it.
3. **Token from the wrong origin:** the token is valid yet points to a response/endpoint other than the expected data type, or does not match the verified request/recipient.

This lesson belongs to the **Cubbyhole and wrapping** chapter of **Spring Vault (SPRING_VAULT)**, focusing on verifying token origin, handling lifecycles, and managing errors when Java calls HashiCorp Vault via `VaultTemplate`/`VaultOperations`. Workload authentication, policies, logging, monitoring, and integration testing are presented within a realistic secret-receiving workflow.

After this lesson, you will be able to distinguish a wrapping token from a Vault login token, use `sys/wrapping/lookup` and `sys/wrapping/unwrap`, handle failure states safely, and avoid the "blind retry" pitfall on a single-use token.

## 2. Cubbyhole, Response Wrapping, and Three Distinct Lifetimes

### 2.1. What Does Cubbyhole Hold?

Cubbyhole is a secrets engine with a **private data area per Vault token**. Access to that area is tied to the corresponding token. Response wrapping builds on this: Vault stores the response contents inside a new wrapping token's Cubbyhole, while the issuer receives **wrapper info** to hand off to the consumer.

Example of a system issuing an AppRole SecretID from Vault:

~~~text
Vault PKI/KV/AppRole endpoint
             |
             | Request response wrapping with short TTL
             v
Vault stores original response in wrapping token's cubbyhole
             |
             v
Producer receives wrap_info.token and delivers it to Consumer
             |
             v
Consumer checks provenance, then calls unwrap
             |
             v
Vault consumes wrapping token, returns original response once
~~~

Typically `wrap_info` metadata contains fields like:

~~~json
{
  "wrap_info": {
    "token": "<WRAPPING_TOKEN>",
    "accessor": "<WRAPPING_ACCESSOR>",
    "ttl": 300,
    "creation_time": "2026-11-25T14:00:00Z",
    "creation_path": "auth/approle/role/orders-api/secret-id"
  }
}
~~~

This illustrates response shape, not an actual issued token. `token` is a **secret exchangeable for the payload**, so never log it. `accessor` is used for correlation/observation per operational policy; it **does not** substitute for the token and cannot unwrap by itself. `creation_path` identifies the endpoint where the response was produced; this is valuable metadata for verifying the flow, though **it does not by itself prove which human or system delivered the token**.

### 2.2. Distinguishing Token Types and TTLs

| Value | What is it for? | What does expiration or revocation affect? |
| --- | --- | --- |
| **Vault authentication token** | Workload logs in and calls Vault per policy | Loses permission to call Vault when expired/revoked; may require re-login |
| **Wrapping token** | Capability to retrieve the wrapped response via unwrap, normally single-use | Can no longer unwrap once consumed or expired |
| **Secret inside the wrapper** | E.g., AppRole SecretID or issued credential | Has its own lifecycle, TTL, usage count, and revocation rules per secret type |
| **Dynamic secret lease** | Governs usage window/renew/revoke of a dynamic secret | Independent of whether the wrapping token has been consumed |

**The wrapper's TTL is not the wrapped secret's TTL.** A SecretID can remain valid after the wrapping token expires, or conversely a SecretID can expire even while the wrapper remains un-unwrapped. Track the lifetimes of the credential, lease, and login token independently.

Once unwrap succeeds, the wrapping token is consumed; the program cannot "unwrap again to verify". If data needs to be redistributed, the issuer must execute an **authorized new issuance/wrapping workflow** rather than attempting to restore a consumed token.

## 3. Safe Handling Flow Before and After Unwrap

~~~mermaid
flowchart TD
    A[Consumer receives wrapping token] --> B{Request valid and authorized?}
    B -- No --> X[Reject and audit]
    B -- Yes --> C[Check correlation ID and expected metadata]
    C --> D[Call sys/wrapping/lookup]
    D --> E{Lookup valid?}
    E -- No --> F[Keep FAILED or UNKNOWN state and reconcile]
    E -- Yes --> G{creation_path and accessor match expectations?}
    G -- No --> X
    G -- Yes --> H[Lock single-time processing by request ID]
    H --> I[Call sys/wrapping/unwrap once]
    I --> J{Valid response received?}
    J -- Yes --> K[Validate secret schema and use in memory]
    J -- No/timeout --> L[UNKNOWN: do not retry blindly, reconcile]
    K --> M[Record successful consumption, protect secret]
~~~

The **lookup** and **unwrap** steps do not form an atomic transaction. Between the two calls, the token can expire or be consumed by another consumer. Therefore lookup is only a preliminary check; **a successful unwrap response and payload validation** confirm the application actually received the data.

### 3.1. When Should You Look Up First?

When receiving a wrapping token from a delivery channel, the consumer usually already holds expectations from the issuing system: secret type, issuing endpoint, request ID, maximum TTL, and possibly the wrapping accessor sent over a **separate trusted channel**.

`sys/wrapping/lookup` inspects wrapping token metadata **without consuming the wrapped payload**. At minimum, compare `creation_path` against the permitted endpoint and verify `wrapping_accessor` if the system has a previously trusted accessor value.

Metadata returned by the token itself does not prove "the token was sent by the intended producer": any party holding the token can also call lookup. To guarantee provenance, enforce **delivery-channel binding**, workload identity, message/request IDs, and business-layer verification.

## 4. Case 1: Wrapping Token Already Unwrapped

### 4.1. Symptoms and Causes

After a successful unwrap, Vault does not allow reusing the same wrapping token to retrieve the same response. A subsequent lookup or unwrap typically returns an error indicating the wrapping token **does not exist / is invalid**. However, **from that error alone you cannot conclude with certainty that the token was unwrapped**: it may have expired, been revoked, been mangled in transit, or belong to another Vault cluster/mount.

Situations producing this symptom:

- The producer sent duplicate messages to two concurrently running consumers.
- The consumer received the same event again after succeeding due to a message broker's **at-least-once delivery**.
- The consumer unwrapped successfully, then lost database connectivity while recording completion state.
- Another actor holding the wrapping token unwrapped it before the legitimate consumer.
- Token revocation or expiration produces a similar error.

### 4.2. Handling Rules

**Never retry unwrap repeatedly.** It is a single-use operation; retrying after the token has been consumed cannot recover the response. Often you cannot distinguish "stolen by someone else" from "processed by an earlier consumer" from the error code alone.

A useful business state machine:

| State | Meaning | Action |
| --- | --- | --- |
| `RECEIVED` | Wrapper received, unwrap not started | Authenticate request, keep token confidential, run lookup |
| `IN_PROGRESS` | One worker is currently processing the token | Block other consumers from duplicate processing |
| `CONSUMED` | Unwrap response received and verified; required business state saved | Handle duplicate messages using recorded outcome; do not call Vault again |
| `UNCERTAIN` | Timeout or error before confirming unwrap outcome | Investigate and reconcile; never auto-retry indefinitely |
| `REJECTED` | Wrong origin, invalid schema, or business policy violation | Reject, alert, and request a new token via trusted workflow |

If your system has a reliable `CONSUMED` record and the same request ID was already processed, duplicate deliveries can return the **recorded business result** without exposing the secret. If **no evidence** of legitimate consumption exists, flag an anomaly, inspect audit logs, and request a fresh wrapper/credential from the producer per workflow.

### 4.3. Avoiding Races Across Multiple Instances

A local `synchronized` block does not protect across multiple Pods/instances. When consumers run multiple replicas, use properly partitioned queues, idempotency keys, distributed locks/leases with TTL, or database compare-and-set state updates.

Conceptual SQL example:

~~~sql
-- Only one worker can claim a request currently in RECEIVED.
UPDATE secret_deliveries
SET state = 'IN_PROGRESS'
WHERE request_id = :request_id
  AND state = 'RECEIVED';

-- Proceed to unwrap only when updated row count = 1.
~~~

If a worker crashes after Vault consumed the wrapper but before marking `CONSUMED`, the record must not auto-promote to success: transition to `UNCERTAIN` and reconcile. This marks the **at-most-once boundary for the wrapper**; you cannot build an atomic transaction spanning Vault and your database.

## 5. Case 2: Wrapping Token Expired

### 5.1. How Does the TTL Work?

When Vault issues a wrapping token with a TTL, the countdown starts **when the token is created**, not when the consumer receives it. Queueing, message retries, system clock skew, and deployment wait times all eat into this validity window.

Example:

~~~text
14:00:00  Vault creates wrapper with TTL = 5 minutes
14:03:30  Message arrives in consumer queue
14:05:10  Consumer begins checking -> wrapper may already be expired
~~~

Timestamps and TTLs returned by lookup are advisory for validation; **Vault is the final authority** on whether a token remains usable. Avoid relying solely on the application host's clock to declare a token valid. Network latency and races can cause the token to expire right after lookup.

### 5.2. Handling an Expired Token

1. Do not try to reuse the token or override the old token's TTL.
2. Record state `EXPIRED_OR_INVALID` when Vault reports the token is unusable; do not assume 100% expiration if the error does not distinguish causes.
3. Ask the issuing system to **re-run the secret/wrapper creation workflow** with proper authorization and a new correlation ID.
4. If the inner secret still exists, consider revoking or cleaning it up under its own lifecycle; an expired wrapping token **does not guarantee** the underlying credential is dead.
5. Tune operations: reduce message dispatch latency, alert on queue backlogs, and pick a TTL long enough for normal flow without staying open indefinitely.

Never try to "renew" or "rewrap" an already-expired wrapper. `sys/wrapping/rewrap` can create a new wrapper from a **still-valid wrapper** in approved flows; it does not resurrect an invalid token, and is not a default remedy when the consumer does not know who used the payload.

### 5.3. Choosing a Realistic TTL

| Delivery environment | Risk | Design suggestion |
| --- | --- | --- |
| Direct producer/consumer call, low latency | Token exposed in transit | Short TTL, TLS, never log tokens, verify provenance |
| Handoff via queue or pipeline | Queue backlog expires TTL before processing | Measure p95/p99 wait times; tune TTL and alert on backlog |
| Consumed after deploy/restart | Pod not ready or consumer paused | Align issuance timing closely with consumption timing |
| Prolonged incident recovery | Old token revoked or no longer usable | Create a new issuance request via verified identity |

There is no single safe TTL for all systems. Choose limits based on measured distribution latency and the blast radius if a token leaks.

## 6. Case 3: Token from Wrong Origin or Wrong Payload

**A still-valid wrapping token can still be the wrong token.** It might come from a different endpoint, a different environment, a different request, or be misrouted to the wrong consumer. A valid token proves only that Vault holds matching data; it **does not** prove the data is the expected secret type or belongs to the intended recipient.

### 6.1. Checking `creation_path`

Example of a consumer expecting a SecretID for AppRole `orders-api`:

~~~text
Expected creation_path:
auth/approle/role/orders-api/secret-id

Received creation_path from wrapping lookup:
auth/approle/role/payments-api/secret-id

=> REJECT: valid wrapping token format, but wrong expected origin
~~~

Another API such as `sys/wrapping/wrap` can wrap arbitrary data and return a `creation_path` distinct from the dedicated secret endpoint. Thus, when requiring data from an AppRole endpoint, compare the **full path**, not merely whether it starts with `auth/approle`.

In multi-namespace Vault Enterprise or multi-cluster deployments, `creation_path` values can collide across environments. Verify both **cluster/namespace identity and a trusted connection channel**, never treating `creation_path` alone as unique producer identification.

### 6.2. Cross-Checking Accessor and Correlation ID

If the producer sends `wrapping_accessor` and a request ID over an **authenticated channel independent of the received token itself**, the consumer can compare the accessor from lookup before unwrapping. This helps catch tokens swapped in transit.

If the token, accessor, and request ID all arrive in **the exact same unauthenticated message**, comparing those values does not prove a trustworthy sender. Use TLS/mTLS, workload-authorized queues, message signatures, or an authenticated channel to establish binding.

### 6.3. Validating Schema After Unwrap

Suppose the consumer expects `data.secret_id` from the AppRole endpoint. Even after a successful unwrap, it must still validate data structure, types, and required constraints before use. **Never trust a JSON payload merely because it came from a valid wrapping token**; an upstream caller allowed to wrap arbitrary data could still send non-conforming contents.

The tricky part is that the schema is known **only after the token is consumed**. If the payload is wrong, you cannot revert and unwrap the same token again. Report a contract violation, quarantine the input, and request proper re-issuance; never use a wrong secret or fall back to defaults.

## 7. Vault CLI and HTTP API Operations

The examples below assume an `orders-api` AppRole was preconfigured by an admin. Snippets use placeholders so real tokens are never printed in documentation.

### 7.1. Producer Requests a Wrapped Response

~~~bash
# Demo environment with a Vault session logged in under an appropriate policy.
# Depending on Vault CLI version, -wrap-ttl is the flag to request response wrapping.
vault write -wrap-ttl=5m -f \
  auth/approle/role/orders-api/secret-id
~~~

Vault returns the `wrapping token` and metadata; the original response containing `secret_id` is not output directly at the producer. **Never capture stdout containing a wrapping token in CI logs.** When automating, capture the token and deliver it over a protected secret channel, tracking TTL from Vault's creation timestamp.

### 7.2. Look Up Token Before Consumption

~~~http
POST /v1/sys/wrapping/lookup
Content-Type: application/json
X-Vault-Token: <AUTHORIZED_CLIENT_TOKEN>

{
  "token": "<WRAPPING_TOKEN>"
}
~~~

Example response payload (abbreviated):

~~~json
{
  "data": {
    "creation_path": "auth/approle/role/orders-api/secret-id",
    "creation_time": "2026-11-25T14:00:00Z",
    "creation_ttl": 300,
    "wrapping_accessor": "<WRAPPING_ACCESSOR>"
  }
}
~~~

Lookup supplies wrapper metadata without decrypting or returning the SecretID. Returned metadata fields and authentication requirements may vary depending on how the client passes the token and the Vault version; follow the contract of your deployed endpoint. Never treat lookup as a guarantee that unwrapping will succeed later.

### 7.3. Unwrap After Provenance Verification

~~~http
POST /v1/sys/wrapping/unwrap
Content-Type: application/json
X-Vault-Token: <AUTHORIZED_CLIENT_TOKEN>

{
  "token": "<WRAPPING_TOKEN>"
}
~~~

For the AppRole SecretID example, a successful unwrap response contains data like:

~~~json
{
  "data": {
    "secret_id": "<APPROLE_SECRET_ID>",
    "secret_id_accessor": "<SECRET_ID_ACCESSOR>"
  }
}
~~~

**Do not confuse `secret_id_accessor` with `wrapping_accessor`**: one identifies the AppRole credential while the other identifies the wrapper. Both the wrapping token and the SecretID must be protected and never logged.

Vault also supports passing the wrapping token in the header in corresponding call forms. This example chooses the **body `token`** to illustrate when Spring Vault already uses another session authentication token; avoid overwriting the whole client's login token just to unwrap one value.

## 8. Implementing Verification and Unwrap with Spring Vault

`VaultTemplate` implements the `VaultOperations` interface, which can invoke `sys/wrapping/lookup` and `sys/wrapping/unwrap` over the HTTP API. In `write(...)`, pass the path **without a `/v1/` prefix**.

The example below handles only a **wrapped AppRole SecretID** for a known role. Production applications must provide `VaultOperations` configured with HTTPS, TLS trust, and workload `ClientAuthentication` (Kubernetes auth, suitable AppRole bootstrap, JWT/OIDC, etc.). The code contains no hardcoded tokens or passwords.

~~~java
package com.example.security;

import java.util.Map;
import java.util.Objects;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public final class WrappedSecretIdReceiver {

    private static final String EXPECTED_PATH =
            "auth/approle/role/orders-api/secret-id";

    private final VaultOperations vault;

    public WrappedSecretIdReceiver(VaultOperations vault) {
        this.vault = vault;
    }

    /**
     * Call only after verifying sender identity, correlation ID,
     * and claiming single-time processing rights in the database.
     * expectedAccessor must come from a trusted channel separate from the token.
     */
    public String unwrapSecretId(String wrappingToken,
                                 String expectedAccessor) {
        requireNonBlank(wrappingToken, "wrappingToken");
        requireNonBlank(expectedAccessor, "expectedAccessor");

        VaultResponse lookup = vault.write(
                "sys/wrapping/lookup",
                Map.of("token", wrappingToken));

        Map<String, Object> metadata = requireData(lookup);
        if (!EXPECTED_PATH.equals(metadata.get("creation_path"))) {
            throw new SecurityException("Unexpected wrapping creation_path");
        }

        if (!expectedAccessor.equals(metadata.get("wrapping_accessor"))) {
            throw new SecurityException("Wrapping accessor mismatch");
        }

        // Single unwrap. On timeout, state is UNKNOWN;
        // NEVER auto-retry as if the request were idempotent.
        VaultResponse unwrapped = vault.write(
                "sys/wrapping/unwrap",
                Map.of("token", wrappingToken));

        Map<String, Object> data = requireData(unwrapped);
        Object secret = data.get("secret_id");
        if (!(secret instanceof String secretId) || secretId.isBlank()) {
            throw new SecurityException("Unexpected unwrap payload");
        }

        return secretId; // Use in a protected flow; never log.
    }

    private static Map<String, Object> requireData(VaultResponse response) {
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Missing Vault response data");
        }
        return response.getData();
    }

    private static void requireNonBlank(String value, String field) {
        if (Objects.isNull(value) || value.isBlank()) {
            throw new IllegalArgumentException(field + " is required");
        }
    }
}
~~~

This example uses Java 17+ (pattern matching for `instanceof`). Using `String` merely illustrates the API: a string SecretID lingers on the Java heap and cannot be deterministically zeroed; in strict environments, minimize data lifetime, avoid storing it in long-lived objects, and keep it out of logs/traces.

**Explicit boundaries of this example:**

- `expectedAccessor` must originate from a **separate trusted source**, never read out of the same `lookup` call and compared against itself.
- The client must be properly configured and Vault policy must permit the chosen wrapping endpoint calling convention.
- The Java method only validates data and calls Vault. **DB state claiming, caller authorization, auditing, retry policies, and reconciliation** belong in the orchestration layer.
- For original responses carrying `auth` instead of `data`, deserialize according to that specific response shape; this code applies only to SecretIDs containing `data.secret_id`.
- After receiving the secret, the caller must use it strictly for the approved AppRole/environment, never forwarding it to untrusted APIs or peripherals.

### 8.1. Do Not Collapse Every Error into "Expired"

One error-classification pattern in the orchestration layer:

~~~java
// Pseudocode: repository/audit/exception mapper belong to the application.
try {
    String secretId = receiver.unwrapSecretId(token, trustedAccessor);
    useSecretIdForApprovedLogin(secretId);
    deliveryRepository.markConsumed(deliveryId);
} catch (SecurityException e) {
    deliveryRepository.markRejected(deliveryId);
    alertSecurityTeam(deliveryId, "provenance-or-payload-mismatch");
} catch (Exception e) {
    // On network/timeout/indeterminate HTTP status, do not
    // assume Vault has not consumed the token.
    deliveryRepository.markUncertain(deliveryId);
    scheduleManualOrControlledReconciliation(deliveryId);
}
~~~

This is only a sketch. Production code must cleanly separate pre-request input validation errors, lookup errors, unwrap errors, downstream errors, and DB write disconnects. Furthermore, if using the SecretID **succeeded** yet DB persistence failed, reconcile business side effects so you do not accidentally log in or issue credentials repeatedly.

## 9. Decision Table for Common Failures

| Observed symptom | What can be concluded | Recommended action |
| --- | --- | --- |
| Lookup returns invalid token error | Wrapper is unusable at lookup time; uncertain whether unwrapped or TTL expired | Check delivery journal, audit logs, and receipt time; alert if no valid consumption proof exists |
| `CONSUMED` already recorded for same request ID | Application previously recorded successful processing | Do not call unwrap again; return recorded business outcome |
| Expected TTL has elapsed | Token likely expired, though not guaranteed as sole cause | Ask producer to reissue via verified flow; do not try extending old token |
| Wrong `creation_path` | Token does not point to expected issuing endpoint | Reject before unwrapping; record provenance mismatch event |
| `wrapping_accessor` differs from trusted accessor | Token may have been swapped or message misrouted | Quarantine delivery, alert security, do not unwrap |
| Lookup succeeds but unwrap fails | Token may have expired/been consumed between steps, or Vault/network fault | Record `UNCERTAIN` and reconcile; do not assume success |
| Unwrap succeeds yet `secret_id` is absent | Payload does not match AppRole flow schema | Reject payload, report contract error, request new issuance |
| HTTP `403` from Vault client | Auth token/policy or auth context issue | Inspect workload auth, policy, and path; never swap in a root token "to make it work" |
| HTTP `429`/`5xx`/timeout | Transient fault or indeterminate request state | Check failure stage and possible prior consumption; retry only after authorized reconciliation |

HTTP status codes and error message strings **depend on Vault version, policies, and how requests are sent**. Never hardcode a single error string to diagnose "already unwrapped" vs. "expired".

## 10. Protecting Tokens and Investigating Origins

A wrapping token is a **bearer credential**: anyone capturing it before unwrapping has a chance to retrieve the wrapped data. Delivery security hinges on protecting the token throughout its valid window.

Recommendations:

1. **Never log tokens:** keep `X-Vault-Token`, `wrap_info.token`, body `token` fields, HTTP traces, and secret-bearing exceptions out of logs.
2. **Protect transport:** use TLS, and mTLS where appropriate; lock queue/secret-store access to specific workload identities and separate environments.
3. **Identify requests:** assign dedicated delivery IDs, store expected issuer/endpoint, issuance timestamp, and accessor for reconciliation. Avoid using the wrapping token itself as an audit or idempotency key.
4. **Minimize access surface:** allow producers to issue only the needed secret type; allow consumers to lookup/unwrap only for their assigned workflow; scope internal access by tenant/owner.
5. **Alert on anomalies:** multiple tokens for one request, provenance mismatches, spikes in unwrap failures, TTL expiring prior to handling, or sudden queue backlog growth.

If token leakage is suspected, stop forwarding the token, isolate the request, and revoke the wrapper/credential where still feasible. **Revoking a wrapping token does not automatically invalidate the underlying secret**, especially if already unwrapped or held in another system; evaluate revoking the AppRole SecretID, database credential, or lease depending on secret type.

### 10.1. What Vault Audit Logs and Application Logs Can Tell You

Vault audit logs (when enabled) and application logs help correlate lookup/unwrap timestamps, response statuses, token accessors, or request IDs without exposing raw tokens. Understand how Vault audit hashes/redacts fields, and restrict audit log read access and retention.

**Do not expect audit logs alone to prove who received the plaintext**: a request may have succeeded while the caller lost connection, logs might be incomplete, or data may have been consumed outside the application. Evaluate events across producer, broker, Vault, consumer, and downstream systems together.

## 11. Integration Testing and Fault Injection

For realistic validation, use an isolated test Vault with dedicated policies. Run Vault in a test environment with a clear lifecycle, create a test AppRole, and issue response-wrapped SecretIDs. Never put production tokens or SecretIDs into test fixtures, samples, or logs.

| Scenario | How to execute | Expectation |
| --- | --- | --- |
| Valid | Create wrapper with proper TTL, look up exact path/accessor, unwrap | Receives `data.secret_id`, marks `CONSUMED` |
| Second unwrap | Reuse consumed token | Vault rejects; consumer does not succeed a second time |
| Expired TTL | Create wrapper with very short TTL, wait past deadline in test | Lookup/unwrap can no longer fetch payload; request new issuance |
| Wrong origin | Create wrapper from another role or endpoint | Blocked before unwrap when comparing `creation_path` |
| Swapped accessor | Replace expected accessor with valid accessor from another request | Rejected before unwrap |
| Wrong payload schema | Wrap differently structured payload where only SecretID is accepted | Payload error raised; never logs in with bad data |
| Two concurrent consumers | Both claim the same delivery | Only one worker is allowed to invoke unwrap |
| Timeout after request | Drop connection or inject failure right after sending unwrap | State becomes `UNCERTAIN`; no blind retry |
| Auth token expired | Invalidate session token under test auth method | Raises auth error and triggers re-login; not confused with wrapper TTL |

**Test scaffold example (JUnit 5/AssertJ):**

~~~java
@Test
void rejectsWrapperFromUnexpectedCreationPath() {
    // Fixture issues another role's wrapper in an isolated test Vault.
    String otherRoleToken = testVault.wrapSecretId("payments-api");
    String trustedAccessor = testVault.accessorFor(otherRoleToken);

    assertThatThrownBy(() ->
            receiver.unwrapSecretId(otherRoleToken, trustedAccessor))
            .isInstanceOf(SecurityException.class)
            .hasMessageContaining("creation_path");

    // Verify in test assertions that unwrap was never invoked.
}
~~~

`testVault` is a placeholder test fixture you build in your project. This snippet illustrates the business condition, not a standalone runnable test. Real integration tests must run against a real Vault in a test environment, verify workload token permissions, and assert the wrapper **was not consumed** on origin mismatches.

For TTL tests, use bounded waits so tests never hang or depend on fragile fixed sleeps. For fault injection, observe whether Vault consumed the token via API behavior/audit logs rather than inferring it solely from a network exception.

## 12. Lab Exercise: Receiving an AppRole SecretID Safely

**Scenario:** a deployment pipeline generates a SecretID for `orders-api` and sends the wrapping token via a dedicated queue. A Spring Boot consumer receives the token, unwraps it, and uses the SecretID for AppRole login before accessing KV/Transit/PKI according to granted policies.

Lab steps:

1. Configure a test Vault with AppRole `orders-api`, another AppRole `payments-api` to test wrong origin, SecretID issuance policies, and consumer policies.
2. Issue a short-TTL wrapping token from `auth/approle/role/orders-api/secret-id`, storing verification metadata in a trusted delivery record.
3. Use `sys/wrapping/lookup` to confirm expected `creation_path` and `wrapping_accessor`; then invoke unwrap once.
4. Resend the same token, let a token exceed its TTL, swap in a token from another role, and swap the accessor; observe the distinct internal states.
5. Spawn two competing consumers on the same request, using compare-and-set so only one consumer invokes unwrap.
6. Simulate a timeout right after sending unwrap, transition the request to `UNCERTAIN`, and rehearse reconciliation plus re-issuance.
7. Inspect dashboards: success rate, mismatch count, auth errors, queue latency, and token age upon consumer arrival; confirm no secrets or tokens appear in logs.

**Self-check questions:**

1. Why can a "wrapping token invalid" error not be treated as certain proof that "the token was already unwrapped"?
2. What does `creation_path` prove, and what does it fail to prove about the sender?
3. Why is comparing an accessor extracted from the same unauthenticated message insufficient?
4. When lookup succeeds yet unwrap times out, why can immediate retrying mask the fact that the token was already consumed?
5. How does a wrapping token's TTL differ from an AppRole SecretID's TTL and a dynamic secret's lease?
6. Why does the database need an `UNCERTAIN` state instead of only success/failure states?

## 13. Summary

In **Vault Cubbyhole and response wrapping**, a wrapping token represents a **short-lived, single-use right to read a wrapped secret response**. When a token has already been unwrapped, expired, or comes from an unexpected origin, the system must act on verified state rather than guessing one cause from a generic error code. Verifying `creation_path`/accessor, binding workload identity and request ID, locking out duplicate execution, auditing, and reconciling timeouts are essential.

With **Spring Vault**, `VaultOperations` can call `sys/wrapping/lookup` to inspect metadata before calling `sys/wrapping/unwrap`. Unwrapped results should be used solely within approved workflows and protected in memory. This design enables Java applications to handle consumed, expired, and wrong-origin scenarios while upholding HashiCorp Vault's secrecy, least-privilege, and integration-testing principles.
