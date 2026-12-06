# Wrapping Token TTL vs. Inner Data Expiration

## 1. Why Must We Distinguish the Two Lifetimes?

In HashiCorp Vault, **response wrapping** creates a **single-use wrapping token** to hand off a secret response between two components without sending the secret payload directly over the delivery channel. Vault temporarily stores the original response inside a **cubbyhole bound to the wrapping token**; the recipient uses that token to call **unwrap** and retrieve the response.

When using **Spring Vault** via **VaultTemplate/VaultOperations**, a Java application interacts with wrapping through **VaultWrappingOperations**. A common design mistake is assuming that the **60-second TTL of the wrapping token** is also the lifetime of the **credential, Vault token, or data** inside the response. Those two lifetimes are independent.

**Lesson objectives:**

- Understand that the wrapping token TTL governs how long **permission to open the wrapper remains**.
- Distinguish this TTL from a dynamic secret's **lease TTL**, a wrapped token's **token TTL**, a PKI certificate's validity window, and application-defined expiration timestamps.
- Analyze scenarios where the wrapping token is still alive while the inner data has expired, or where the inner data is still valid while the wrapping token can no longer be unwrapped.
- Use **opsForWrapping()**, **wrap**, **lookup**, **read/unwrap**, and **rewrap** in Java; inspect status via the Vault CLI and build integration tests.
- Design handoff timing, error handling, and secret re-issuance without leaking tokens or plaintext.

Context: a **Bootstrap Sender** service receives initial workload information and hands a wrapping token to a **Bootstrap Receiver**. The Receiver must unwrap promptly, verify the *actual lifetime of the data*, and use the data only if it is still valid.

## 2. How Does Response Wrapping Work?

~~~mermaid
sequenceDiagram
    participant Sender as Sender (Java)
    participant Vault as HashiCorp Vault
    participant Receiver as Receiver (Java)
    Sender->>Vault: Call API with X-Vault-Wrap-TTL: 60s
    Vault->>Vault: Create original response
    Vault->>Vault: Store response in wrapping token's cubbyhole
    Vault-->>Sender: wrap_info {token, ttl, creation_time, creation_path}
    Sender-->>Receiver: Securely hand off wrapping token
    Receiver->>Vault: sys/wrapping/lookup (optional)
    Vault-->>Receiver: Metadata; payload not exposed
    Receiver->>Vault: sys/wrapping/unwrap
    Vault-->>Receiver: Original response (once only)
    Note over Receiver,Vault: Wrapping token is invalidated after unwrap
    Receiver->>Receiver: Verify actual expiry of secret/lease/token
~~~

Key concepts:

1. **Wrapping token:** a random, short-lived, single-use token for retrieving *one wrapped response*. It acts as a bearer token: anyone holding a valid token can unwrap it within what Vault permits.
2. **Cubbyhole:** per-token private storage in Vault; wrapping uses cubbyhole internally to hold the response until the token is consumed or expires. Callers should access it through **sys/wrapping/unwrap**, not by reading **cubbyhole/response** directly.
3. **wrap_info:** wrapping token metadata, including **token**, **ttl**, **creation_time**, and **creation_path**; some cases also include **wrapped_accessor** when the original response contains a token.
4. **Inner payload:** can be a plain JSON object, KV data, dynamic database credentials, a Vault login token, or a PKI certificate. Each kind has its own expiration rules.

With the HTTP API, the sender requests response wrapping via the header:

~~~http
X-Vault-Wrap-TTL: 60s
~~~

The Vault CLI provides the **-wrap-ttl=60s** option. The actual TTL is further governed by configuration and policy constraints (if any), so inspect **wrap_info** to confirm. Enabling response wrapping on a request does not assign a new TTL to the original response's contents.

## 3. Two Independent Clocks

Let:

- **t0**: the time Vault creates the wrapping token.
- **W**: the wrapping token's TTL, e.g., 60 seconds.
- **t_secret**: the time the inner secret/token/certificate was issued.
- **S**: the initial lifetime of the inner data, if that data type has a TTL.
- **t_unwrap**: the time the receiver calls unwrap.

Assuming no early revocation, renewal, or special overrides:

The **unwrap deadline** is approximately **t0 + W**. Past this time, the wrapping token can no longer retrieve the payload; if unwrapped earlier, the token cannot be reused either.

The **payload's expiration** is determined by the inner object itself. For a dynamic secret with a lease issued at **t_secret**, the initial deadline is approximately **t_secret + S**. For X.509, it is **notAfter**; for a Vault token, it is the token's TTL and lifecycle; for static KV, KV itself does not inherently have a TTL to expire automatically.

Therefore, **a successful unwrap does not prove the payload is still usable**. Conversely, an expired wrapping token does not imply that all credentials created inside were automatically revoked at that moment. A credential's lifecycle still depends on its lease, issuing backend, parent token, and revoke operations.

### Comparison Table

| Component | Expiration rule | Reset on unwrap? | Where to inspect? |
| --- | --- | --- | --- |
| Wrapping token | TTL set at wrap time; expires or becomes invalid after one unwrap/rewrap | **No**; unwrap consumes the token | **wrap_info**, **sys/wrapping/lookup** |
| Wrapped Vault token | Token TTL from creation/renewal, bounded by max TTL and revocation | **No** | **auth/token/lookup**, token metadata after unwrap |
| Dynamic secret (e.g., DB credential) | Lease TTL, renewable/revocable depending on backend | **No** | **lease_id**, **lease_duration**, lease lookup/renew, and target system |
| PKI certificate | **notBefore/notAfter** on the certificate; can also be revoked | **No** | X.509 validation, CRL/OCSP where applicable |
| KV static secret | Does not expire automatically just from being wrapped | No default TTL tied to wrapping | Application rotation/deletion/versioning/business TTL rules |
| Custom business TTL | E.g., an **expires_at** field inside the payload | **No** | Inspect the data's own expiration field |

**Note:** **lease_duration** in a dynamic secret response describes the duration granted by Vault at issuance time, not a remaining-time counter that Vault recalculates whenever the wrapped JSON is passed around. If a payload is unwrapped late, do not take the full **lease_duration** and count forward from **t_unwrap**.

## 4. Two Opposing Scenarios with Timelines

### Scenario A — Wrapping Token Expires Before the Data

Suppose at **14:00:00**, Vault issues a credential with a **15-minute** lease, while wrapping the response with a **60-second** wrapping TTL.

~~~text
14:00:00  Credential issued (expected expiry 14:15:00)
          Wrapping token created, TTL = 60s
14:00:40  Receiver unwraps successfully.
          Credential has approximately 14 minutes 20 seconds left
14:01:00  Maximum unwrap deadline if not yet unwrapped
14:01:10  If unwrapped at this time: wrapping token has expired
14:15:00  Initial lease expiration (if not renewed/revoked early)
~~~

At **14:01:10**, failing to unwrap does not mean the credential was deleted or expired at the source. Handle it as a failed delivery and evaluate revoking/reissuing per the secrets engine's workflow rather than trying to extend the old token.

### Scenario B — Data Expires Before the Wrapping Token

Suppose at **09:00:00**, Vault issues a credential with only a **30-second** lease, yet wraps the response in a **5-minute** wrapping token.

~~~text
09:00:00  Credential issued, TTL = 30s
          Wrapping token created, TTL = 5m
09:00:30  Credential reaches expiration if not renewed
09:01:00  Receiver can still unwrap
          but the inner credential may already be expired
09:05:00  Wrapping token expires if unused
~~~

**Key takeaway:** **lookup/unwrap** confirms the state of the *wrapper*, not that the inner credential is still valid. The receiver must verify expiration/lease status or validity against the target system before using it.

### Timing Design Rule

If token transit plus receiver startup typically takes **D** with a buffer margin **M**, choose **W** large enough for **D + M** yet as short as practical given handoff risk. At the same time, ensure the inner secret has enough remaining lifetime to finish its work after unwrapping.

For example: if a receiver typically starts in **10 seconds** with a **20-second** buffer, you might consider a **45–60 second** wrapping TTL, while the credential's lease meets operational needs (e.g., 10–15 minutes). Concrete values depend on latency, Vault settings, and security requirements; there is no single optimal TTL for every workload.

## 5. Vault CLI Practice to Observe Wrapping TTL

The commands below use **illustrative payloads only** and a test Vault configured with proper authentication and permissions. Never use a root token in Java code and never put real tokens into logged commands or persisted pipelines.

### 5.1 Wrap a Lease-Free Payload

Call the helper endpoint **sys/wrapping/wrap** with a **45-second** TTL:

~~~bash
# Bash + jq; "demo" values are not real secrets.
WRAPPED_JSON=$(vault write -format=json -wrap-ttl=45s \
  sys/wrapping/wrap \
  message_id="job-42" \
  expires_at="2026-11-25T15:00:00Z")

# Inspect public metadata only; do not print the token.
printf '%s' "$WRAPPED_JSON" | jq '{
  has_wrapping_token: (.wrap_info.token != null),
  wrapping_ttl: .wrap_info.ttl,
  creation_time: .wrap_info.creation_time,
  creation_path: .wrap_info.creation_path
}'

# Keep the token only in a local variable of the test session.
WRAP_TOKEN=$(printf '%s' "$WRAPPED_JSON" | jq -r '.wrap_info.token')
~~~

Representative output:

~~~json
{
  "has_wrapping_token": true,
  "wrapping_ttl": 45,
  "creation_time": "<token creation timestamp>",
  "creation_path": "sys/wrapping/wrap"
}
~~~

**expires_at** in the payload here is a **custom business rule**, purely to illustrate the inner lifecycle. Vault does not read this field to expire the wrapping token or delete the payload. **WRAP_TOKEN** is a bearer secret capable of opening the payload, so restrict its transport scope and avoid displaying it.

### 5.2 Lookup Without Consuming the Token

~~~bash
# In a test environment; never write the wrapping token to logs.
vault write -format=json sys/wrapping/lookup \
  token="$WRAP_TOKEN" \
  | jq '.data | {
      creation_time,
      creation_path,
      creation_ttl,
      ttl
    }'
~~~

Lookup checks whether the token still exists and verifies its **creation_path** before opening. A metadata entry does not mean the payload is still valid for business use; how **ttl** and **creation_ttl** are formatted depends on the lookup payload returned by your Vault version. Never treat client-side metadata as a substitute for verifying directly against Vault.

### 5.3 Unwrap Once

~~~bash
# Run only with demo payloads, before the wrapping token expires.
vault unwrap -format=json "$WRAP_TOKEN" \
  | jq '.data | keys'
~~~

This command prints only **key names** to avoid exposing values. After a successful unwrap, the same wrapping token cannot be unwrapped a second time. In production code, never retry unwrap simply because of a request timeout: the first request may have already consumed the token, which must be verified through audits/error-handling flows.

### 5.4 Wrap an Actual Dynamic Secret

If the test Vault has the Database Secrets Engine and a **readonly** role configured:

~~~bash
vault read -format=json -wrap-ttl=60s database/creds/readonly \
  | jq '{
      has_wrap_info: (.wrap_info != null),
      wrapping_ttl: .wrap_info.ttl,
      data_visible_before_unwrap: (.data != null)
    }'
~~~

This request **issues a real dynamic credential in the test Vault**. After unwrapping, the original response may contain **lease_id**, **lease_duration**, **renewable**, and username/password fields. Calculate remaining validity from the lease lifecycle, not from the wrapping TTL or the unwrap timestamp.

## 6. Spring Vault: Using VaultWrappingOperations

With the **org.springframework.vault:spring-vault-core** dependency, Spring Vault provides:

~~~java
VaultWrappingOperations wrapping = vaultOperations.opsForWrapping();
~~~

Here **VaultOperations** is typically implemented by **VaultTemplate** and configured with the Vault endpoint, TLS, and appropriate session/authentication. Key methods:

| API | Meaning |
| --- | --- |
| **wrap(Object body, Duration ttl)** | Creates response wrapping for application-supplied data via the helper endpoint; returns **WrappedMetadata**. |
| **lookup(VaultToken token)** | Checks metadata without opening the payload; may return **null** if the token is no longer valid. |
| **read(VaultToken token)** | Unwraps and reads the response as a **VaultResponse**; this is a **token-consuming** operation. |
| **read(VaultToken token, Class<T> type)** | Unwraps and maps the response to a typed payload when compatible. |
| **rewrap(VaultToken token)** | Creates a new wrapping token holding the same response and invalidates the old token; **does not extend the inner secret**. |

**Never use a wrapping token as a long-lived application login token.** A wrapping token's sole purpose is handing off one response and being consumed at the destination.

### 6.1 Creating a Wrapping Token for an Illustrative Payload

This example contains no real credentials, focusing on the two separate clocks:

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultWrappingOperations;
import org.springframework.vault.support.WrappedMetadata;

@Service
public class WrappedHandoffSender {

    private final VaultWrappingOperations wrapping;

    public WrappedHandoffSender(VaultOperations operations) {
        this.wrapping = operations.opsForWrapping();
    }

    public WrappedMetadata wrapJob(String jobId) {
        // Payload expiry: BUSINESS rule, not a Vault lease.
        Instant payloadExpiresAt = Instant.now().plus(Duration.ofMinutes(10));

        Map<String, String> body = Map.of(
                "job_id", jobId,
                "expires_at", payloadExpiresAt.toString()
        );

        // Unwrap deadline: only 45 seconds, independent of expires_at.
        return wrapping.wrap(body, Duration.ofSeconds(45));
    }
}
~~~

On the sender side:

~~~java
WrappedMetadata metadata = sender.wrapJob("job-42");

// Metadata: metadata.getTtl(), metadata.getCreationTime(), metadata.getPath().
VaultToken wrappingToken = metadata.getToken();

// Deliver wrappingToken over a protected channel to the exact receiver.
// Never log it, put it in URLs, or commit it to Git.
~~~

**WrappedMetadata.getTtl()** describes the wrapping token's TTL; never use it as the payload's TTL. The recipient does not need to know the plaintext payload prior to unwrapping—only a secure transport mechanism delivering the token to the single authorized receiver.

### 6.2 Receiver Performs Lookup, Unwrap, Then Checks Inner Expiry

~~~java
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultWrappingOperations;
import org.springframework.vault.support.VaultResponse;
import org.springframework.vault.support.VaultToken;
import org.springframework.vault.support.WrappedMetadata;

@Service
public class WrappedHandoffReceiver {

    private final VaultWrappingOperations wrapping;

    public WrappedHandoffReceiver(VaultOperations operations) {
        this.wrapping = operations.opsForWrapping();
    }

    public Map<String, Object> receive(VaultToken token) {
        WrappedMetadata metadata = wrapping.lookup(token);

        if (metadata == null) {
            throw new IllegalStateException(
                    "Wrapping token is no longer valid or was already used");
        }

        // Accept only the expected wrapping source for the demo flow.
        if (!"sys/wrapping/wrap".equals(metadata.getPath())) {
            throw new IllegalStateException(
                    "Wrapping token has an unexpected origin");
        }

        // read() unwraps and renders the token unusable again.
        VaultResponse response = wrapping.read(token);

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Unable to retrieve payload");
        }

        Map<String, Object> data = response.getData();
        Object value = data.get("expires_at");

        if (!(value instanceof String)) {
            throw new IllegalStateException("Missing valid expires_at");
        }

        Instant payloadExpiresAt;
        try {
            payloadExpiresAt = Instant.parse((String) value);
        } catch (DateTimeParseException ex) {
            throw new IllegalStateException("Malformed expires_at", ex);
        }

        if (!Instant.now().isBefore(payloadExpiresAt)) {
            throw new IllegalStateException("Payload has exceeded business expiry");
        }

        return Map.copyOf(data);
    }
}
~~~

Example usage on the receiver:

~~~java
// Value received via a secure delivery channel; never hardcode in source.
VaultToken token = VaultToken.of(wrappingTokenFromProtectedChannel);
Map<String, Object> payload = receiver.receive(token);
~~~

**Clear distinction:** this Java example wraps a **Map** with an application-chosen **expires_at**. It **does not create a Vault lease** for that Map. With a credential generated by the Database Secrets Engine, the receiver must also handle Vault-issued lease metadata and must not reset the lifetime based on when **receive()** runs.

**Race condition:** a token can be unwrapped or expire *between lookup and read*. Lookup is a quick origin check—it does not lock the token and does not guarantee the subsequent unwrap call will succeed; handle the case where **read** returns **null** or throws an exception.

### 6.3 Rewrap Does Not Renew the Payload

~~~java
VaultWrappingOperations wrapping = vaultOperations.opsForWrapping();

WrappedMetadata refreshed = wrapping.rewrap(oldWrappingToken);
VaultToken newWrappingToken = refreshed.getToken();

// oldWrappingToken is now invalid.
// newWrappingToken gets a fresh wrapping TTL, but the payload is not reissued.
~~~

Rewrap **rotates the wrapping token** and grants a new unwrapping window per the wrapping mechanism; the old token is invalidated immediately. **Rewrap does not issue a new login token, does not renew a DB lease, and does not extend a PKI certificate's notAfter.**

If the payload itself is genuinely about to expire, the right fix is usually to **renew the lease/token where permitted** or **ask the secrets engine to issue a fresh credential**, then perform a new handoff. Do not repeatedly rewrap to fake the impression that a credential is still fresh.

## 7. Inner Data Types Requiring Special Handling

### 7.1 Wrapped Vault Token

Suppose an orchestrator creates a workload token and requests a **60-second** wrapping TTL, while the created token has a **10-minute** TTL.

After unwrapping at second 40, the inner token does not get 10 minutes added back; it has already burned part of its TTL. Read the token info from Vault to determine whether it is still alive, renewable, and constrained by a parent token. A **wrapped accessor**, if present in metadata, assists certain token-management actions without opening the token value, but does not replace checking actual token state.

Spring Vault offers authentication options such as **CubbyholeAuthentication** for bootstrapping a token via response wrapping; that class serves the authentication flow and has a different lifecycle from wrapping a **Map** with **VaultWrappingOperations**. Do not mistakenly reuse a wrapping token as `VaultTemplate`'s primary session token.

### 7.2 Dynamic Database Credential

A dynamic secret can carry **lease_id**, **lease_duration**, and **renewable**. Permission to use the credential depends on the lease in Vault and the state of the target DB system, including possible revocation before TTL.

Suppose the lease is 10 minutes and the receiver unwraps after 2 minutes: never assume the credential still has a full 10 minutes. Inspect the lease, record the issuance timestamp, and use it only if the remaining duration meets a safe threshold. If renewal is allowed, schedule renew/revoke against the secret's lease, not the wrapping token.

### 7.3 PKI Certificate

Certificates are issued with X.509 **notBefore/notAfter** timestamps. Late unwrapping does not shift these dates. After unwrapping, Java code should confirm the certificate is still valid with sufficient buffer to install into TLS; otherwise, request a fresh certificate through the PKI workflow. Never infer **notAfter** from the wrapping TTL.

### 7.4 KV Secrets and Custom Data

Standard KV stores static data; a string **ttl=10m** inside a KV entry is merely inert data unless your application enforces it. Response wrapping **does not automatically delete a KV version when the wrapping token expires**. For business-level expiration, use an **expires_at** field with enforcement at the consumer, or a storage mechanism with native expiration.

## 8. Safety Warnings and Error Handling

| Situation | What may happen | Recommended action |
| --- | --- | --- |
| Sender requests wrapping but receives no **wrap_info** | Wrapping was not applied as expected. | Halt handoff, check config/headers/policies, never fall back to sending plaintext over an unapproved channel. |
| **lookup** returns null or errors | Token expired, already used, revoked, or Vault unavailable. | Distinguish connectivity errors from invalid tokens and check audit logs; if early consumption is suspected, trigger incident handling. |
| **unwrap** succeeds but payload is expired | Wrapping TTL was long enough, but inner TTL was too short or revoked. | Reject the payload; reissue/renew via the proper secret workflow. |
| Second unwrap or retry after timeout | Single-use token was already consumed; may return invalid token error. | Do not retry blindly; check whether the first result was received/recorded and handle idempotency at the business layer. |
| **rewrap** succeeds | New token replaces old token; payload remains unchanged. | Invalidate old token distribution paths; verify inner TTL is still sufficient. |
| Confusing a wrapping token with a workload auth token | Single-use token cannot execute normal operational requests. | Unwrap to extract the wrapped secret/token; use the proper Vault login mechanism. |
| Wrapping token leaks | A third party can unwrap before the legitimate receiver. | Never log tokens, never put them in URLs/query strings, protect delivery channels, and rely on audits to investigate. |

**Permission policies:** the sender must hold permissions on the underlying endpoint it invokes; for example, the **sys/wrapping/wrap** helper requires matching capabilities. The lookup/unwrap APIs can use the wrapping token itself under Vault's rules; when another service token passes a wrapping token as a parameter, that service token's policy must also permit the operation. Do not grant broad system permissions to a workload merely to handle wrapping; verify least-privilege rights on a test Vault for your chosen login method and Spring Vault flow.

For HTTP **sys/wrapping/unwrap**, **never send the same wrapping token simultaneously in the X-Vault-Token header and the body's token field**, as Vault may consume the token improperly. Stick to the standard Spring Vault API or one of the two HTTP forms documented by Vault.

Log only diagnostic fields such as **operation**, unwrap status, request/correlation ID, wrap-to-unwrap elapsed time, and categorized error codes. Never log **wrapping tokens**, auth tokens, credentials, **VaultResponse** payloads, or errors containing secret data. Emit metrics for unwrap success/failure rates, handoff latency, and payloads found already expired upon unwrap; tune TTLs based on observed data.

## 9. Integration Testing: Two Real Lifecycles

Run tests against a test Vault configured with authentication and permissions for **sys/wrapping/wrap**, **lookup**, and **unwrap**. The JUnit 5 + AssertJ example below uses a **non-secret demo payload**, verifying that wrapping can be read exactly once:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.time.Instant;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultWrappingOperations;
import org.springframework.vault.support.VaultResponse;
import org.springframework.vault.support.VaultToken;
import org.springframework.vault.support.WrappedMetadata;

@SpringBootTest
class WrappingTtlIT {

    @Autowired
    VaultOperations vaultOperations;

    @Test
    void tokenCanBeUnwrappedOnceAndPayloadRetainsItsOwnExpiry() {
        VaultWrappingOperations wrapping = vaultOperations.opsForWrapping();
        String payloadExpiresAt =
                Instant.now().plus(Duration.ofMinutes(10)).toString();

        WrappedMetadata created = wrapping.wrap(
                Map.of("id", "job-test", "expires_at", payloadExpiresAt),
                Duration.ofSeconds(45));

        VaultToken token = created.getToken();

        assertThat(created.getTtl()).isEqualTo(Duration.ofSeconds(45));
        assertThat(wrapping.lookup(token)).isNotNull();

        VaultResponse unwrapped = wrapping.read(token);
        assertThat(unwrapped).isNotNull();
        assertThat(unwrapped.getData())
                .containsEntry("id", "job-test")
                .containsEntry("expires_at", payloadExpiresAt);

        // After unwrap, token is consumed; do not attempt to reopen the payload.
        assertThat(wrapping.lookup(token)).isNull();
    }
}
~~~

**Test limitations:** this tests the wrapping helper with a custom business expiry field; it does not test a real Database Secrets Engine lease. Testing dynamic secret integration requires adding a test DB role, recording credential issuance time, unwrapping after a controlled delay, and verifying the lease/credential at the target system. Avoid long **Thread.sleep** calls or generating batches of real credentials just to wait for TTLs to expire.

You can test the following scenarios in an isolated environment:

1. Short wrapping TTL: wait past the deadline and confirm **lookup/unwrap** no longer works.
2. Payload with a past **expires_at**: unwrap still succeeds while the wrapping token is alive, yet business logic rejects the payload.
3. Unwrap once and verify the token is invalidated; never log the token value on assertion failure.
4. Rewrap a token before expiration, verify the old token becomes invalid, and verify the inner data retains the original **expires_at**.
5. Dynamic credential with a lease shorter than the wrapping TTL: unwrap can still open the response, then verify the credential has expired or lacks the required remaining window.

## 10. TTL Selection and Operations Checklist

- Set **wrapping TTL** based on handoff latency and receiver startup time, keeping it short with a sensible buffer.
- Check the **inner content's TTL** according to its type: Vault token, dynamic secret lease, PKI certificate **notAfter**, or application-managed **expires_at**.
- Unwrap only when the receiver is ready to consume and handle the payload; keep unwrapped results protected in memory and never log tokens or secret contents.
- Use **lookup** to check token origin and validity before unwrapping, while still handling state changes between the two calls.
- If a wrapping token expires, is consumed early, or holds an expired payload, classify the cause, inspect audit logs, and reissue from the proper data source when needed.
- Remember that **rewrap only extends the opportunity to open the wrapper via a new token**—it does not renew the secret, credential, login token, or certificate inside.

Key takeaway for **SPRING_VAULT** integration: **the wrapping token TTL answers "can the delivery package still be opened?"; the inner data's expiration answers "once opened, is it still valid to use?"**. Java applications must check both according to their distinct responsibilities to avoid using expired credentials or keeping wrapping tokens circulating too long.

### References

- [HashiCorp Vault — Response Wrapping](https://developer.hashicorp.com/vault/docs/concepts/response-wrapping).
- [HashiCorp Vault — Lease, Renew, and Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease).
- [HashiCorp Vault — Wrapping Unwrap API](https://developer.hashicorp.com/vault/api-docs/system/wrapping-unwrap).
- [HashiCorp Vault — Wrapping Rewrap API](https://developer.hashicorp.com/vault/api-docs/system/wrapping-rewrap).
- [Spring Vault — VaultWrappingOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultWrappingOperations.html).
- [Spring Vault — WrappedMetadata API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/WrappedMetadata.html).
