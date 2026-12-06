# Testing Authorization, TLS, and Connectivity Failures in Spring Vault

## 1. Testing Objectives

Java applications accessing **HashiCorp Vault** via **Spring Vault** and **VaultTemplate/VaultOperations** often depend on Vault from startup or during request handling. Reading KV secrets, acquiring dynamic credentials, calling Transit encryption, or requesting PKI certificates is only reliable when the application **can distinguish security failures from connectivity failures**.

A request can fail due to:

- **Authorization:** valid token lacking **read** permission on the specific path; Vault denies access.
- **Authentication:** missing, expired, or revoked token, or workload logged in under the wrong role.
- **TLS:** untrusted server certificate, hostname mismatch with SAN, expired certificate, or unmet mTLS requirements.
- **Connectivity:** DNS resolution failure, TCP socket connection refused, connection reset, or Vault failing to respond in time.
- **Service state:** Vault sealed, standby, under maintenance, rate-limited, or returning 5xx errors.

This **Testing** lesson focuses on **"Testing Authorization, TLS, and Connectivity Failures"**, aiming to:

1. Build tests reproducing **403 permission denied** with a real under-privileged token, rather than merely mocking an exception.
2. Verify the client **rejects untrusted TLS certificates** or **hostnames mismatching SANs**; never make tests pass by disabling TLS verification.
3. Reproduce **connection refused**, **read timeout**, and **connection reset** in isolation with bounded timeouts.
4. Inspect how Spring Vault surfaces errors to Java and how the application decides between **retry and fail-fast**.
5. Distinguish **unit tests**, **HTTP adapter tests**, and **integration tests with a real Vault**.
6. Keep tokens, private keys, secret contents, and audit data out of logs and test reports.

Examples use the **orders-api** service reading KV v2 at **kv-test/data/app/config**, authenticating with a least-privilege workload token.

## 2. Error Map: Tests Must Pinpoint the Exact Cause

~~~mermaid
flowchart TD
    A["orders-api calls VaultTemplate.read"] --> B{"TCP/TLS connection succeeded?"}
    B -->|"No"| C{"Which layer failed?"}
    C --> D["DNS / connect refused / timeout / reset"]
    C --> E["TLS trust / SAN / mTLS"]
    B -->|"Yes"| F{"Vault HTTP response?"}
    F -->|"403"| G["Check token, ACL, path, namespace"]
    F -->|"404"| H["Check KV path/version, missing secret"]
    F -->|"5xx"| I["Vault health, sealed, overload, server error"]
    F -->|"2xx"| J["Parse response and verify expected data"]
    D --> K["Handle connectivity, timeouts, bounded retries"]
    E --> L["Fix CA/hostname/cert; never bypass TLS"]
    G --> M["Stop; never self-escalate privileges"]
~~~

A thorough test does not merely check "whether an exception was thrown", because **HTTP 403**, **TLSHandshakeException**, and **ConnectException** can all arrive wrapped in a client exception. Writing only **assertThrows(Exception.class)** allows a test to "pass" even if a connection to Vault was never established.

| Error Group | Typical Symptoms | What to Verify | Retry? |
| --- | --- | --- | --- |
| Vault ACL denial | **HTTP 403**, permission denied message | Active token, effective policies, KV v2 path, namespace | Do not retry with same token |
| Invalid token | **401 or 403**, depending on endpoint and scenario | Workload auth, token TTL, revocation, session | Only re-authenticate per policy |
| Missing secret | **404** or **VaultOperations.read(...)** returns null | Path, mount, KV version, seeded data | Do not retry blindly |
| Untrusted TLS CA | **SSLHandshakeException/PKIX** | Truststore, issuer chain | No |
| Wrong TLS hostname | Certificate does not match DNS/IP in SAN | Target hostname, DNS SAN, or IP SAN | No |
| Missing mTLS client cert | Handshake rejected by server | Client keystore, certificate/key, server policy | No |
| Connection refused | **ConnectException** | Host/port/listener, network route | Bounded retry only if transient |
| Read timeout | **SocketTimeoutException/HttpTimeoutException** | Server/proxy failed to respond within budget | Conditional |
| Connection reset | **SocketException** or I/O error | Proxy, network, server closing socket | Conditional on operation |
| Vault sealed/standby | Health API special status | Vault state / HA routing | Situational; never retry endlessly |

**Note:** in Vault, health HTTP codes carry specific meanings: by default **429** for standby, **501** for uninitialized, and **503** for sealed. Do not treat every **429** as rate limiting or every **503** as retryable.

## 3. Choosing the Right Test Layer

| Layer | Suggested Tools | What It Proves | What It Does Not Prove |
| --- | --- | --- | --- |
| Unit tests | JUnit 5, Mockito | Exception classification rules, retry counts, error mapping | Real Vault ACLs or TLS |
| HTTP adapter tests | MockWebServer, WireMock, local HTTP server | Simulated 403/5xx, timeouts, slow responses, I/O failures | Identity/token authorized by a real Vault |
| TLS integration tests | HTTPS Vault lab, test CA, dedicated truststore | Trust chain, SANs, client certificates | KV access without a valid token |
| Vault integration tests | Vault dev/test instance or Testcontainers | Real policies, real tokens, KV v2 GET, 403 responses | Production network or production CA system |
| Fault-injection tests | Toxiproxy, test proxy, container networking | Reproducible resets/timeouts/disruptions | Every possible production outage |
| Staging smoke tests | Staging Vault with staging identity | Near-real connectivity, ACLs, and TLS | Does not replace proactive lab fault tests |

**Never deliberately seal Vault or disable auth methods in a shared environment** to test failures. Use a dedicated Vault lab and recoverable proxy/fault injection.

### Separating tests by safety level

- **Read-only:** test KV GETs and error states without altering real secrets.
- **Lab setup:** admin creates test mount, fake secret, policies, and short-TTL tokens; runs on test Vault.
- **Fault injection:** affects only the test client's connection path without disrupting the entire cluster.
- **Cleanup:** revoke test tokens, remove test data/mounts if the lab is dedicated and verified free of other teams' data.

Every test must verify its **environment** before running. If test Vault configuration variables are absent, **skip with a clear reason** or fail configuration; never silently default to a production Vault address.

## 4. Preparing a Vault Lab and Two Tokens with Different Permissions

Example **Vault CLI commands in Bash**. Requires an initialized/unsealed test Vault and an operator authorized to create test mounts/policies/tokens.

### 4.1 Creating KV v2 and a fake secret

~~~bash
# Run only on an isolated Vault lab; do not re-run if mount already exists.
vault secrets enable -path=kv-test -version=2 kv

vault kv put -mount=kv-test app/config \
  mode="integration-test" \
  feature="enabled"

vault kv get -mount=kv-test app/config
~~~

The **actual KV v2 GET API path** is **kv-test/data/app/config**, distinct from the Vault CLI logical path **app/config**. Omitting the **data/** prefix causes a path error rather than an ACL error.

### 4.2 Creating an allow policy and an intentionally denying policy

Example lab HCL files:

~~~hcl
# testing-allow.hcl
path "kv-test/data/app/config" {
  capabilities = ["read"]
}
~~~

~~~hcl
# testing-denied.hcl
path "kv-test/data/app/other" {
  capabilities = ["read"]
}
~~~

Policy **testing-denied** does not grant **read** on **app/config**. This distinction lets us test a 403 with a **valid yet under-privileged token**, rather than using a malformed token string.

~~~bash
vault policy write testing-allow testing-allow.hcl
vault policy write testing-denied testing-denied.hcl

# In the lab, store tokens in the test environment's secret store;
# never print or commit tokens to the repository.
TEST_VAULT_ALLOWED_TOKEN=$(
  vault token create -policy=testing-allow -ttl=20m \
    -format=json | jq -r '.auth.client_token'
)

TEST_VAULT_DENIED_TOKEN=$(
  vault token create -policy=testing-denied -ttl=20m \
    -format=json | jq -r '.auth.client_token'
)
~~~

Both tokens are issued via an appropriately authorized operator. They may still carry the **default** policy; ensure no extra policy grants read access to the secret under test.

**Never use the root token as the test subject for a denied case.** The root token holds broad permissions, invalidating authorization behavior checks.

### 4.3 Preflight with Vault CLI

~~~bash
# Run in the test runner shell holding the tokens above.
VAULT_TOKEN="$TEST_VAULT_ALLOWED_TOKEN" \
  vault token capabilities kv-test/data/app/config

VAULT_TOKEN="$TEST_VAULT_DENIED_TOKEN" \
  vault token capabilities kv-test/data/app/config
~~~

Expectation: the first token shows **read**, the second shows **deny**. Only run integration tests once the test Vault is ready and the mount and secret exist.

For clusters using namespaces, supply the exact same test namespace to both CLI and Java. **Right token with wrong namespace** can look identical to missing permissions.

## 5. Testing Real Authorization with VaultTemplate

The JUnit 5 example below does not depend on Spring Boot auto-configuration. It uses **VaultEndpoint**, **TokenAuthentication**, and **VaultTemplate** provided by Spring Vault.

**Required environment variables:** **TEST_VAULT_ADDR**, **TEST_VAULT_ALLOWED_TOKEN**, **TEST_VAULT_DENIED_TOKEN**; tokens injected from CI/test runner secret storage. Never embed tokens in annotations or source code.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.net.URI;

import org.junit.jupiter.api.Test;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

class VaultAuthorizationIT {

    private static final String KV_PATH = "kv-test/data/app/config";

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing test variable: " + name);
        }
        return value;
    }

    private static VaultOperations client(String token) {
        URI uri = URI.create(requiredEnv("TEST_VAULT_ADDR"));
        return new VaultTemplate(
                VaultEndpoint.from(uri),
                new TokenAuthentication(token));
    }

    @Test
    void validReadTokenCanReadExistingKvSecret() {
        VaultOperations allowed = client(
                requiredEnv("TEST_VAULT_ALLOWED_TOKEN"));

        VaultResponse response = allowed.read(KV_PATH);
        assertThat(response).isNotNull();
        assertThat(response.getData()).isNotNull();
    }

    @Test
    void validTokenWithoutReadPermissionIsRejected() {
        VaultOperations denied = client(
                requiredEnv("TEST_VAULT_DENIED_TOKEN"));

        assertThatThrownBy(() -> denied.read(KV_PATH))
                .as("Token lacking ACL must be rejected by Vault")
                .isInstanceOf(RuntimeException.class);
    }
}
~~~

The first test confirms **connectivity, mount, and secret are working**. The second confirms the Java client receives an error; however, **`RuntimeException` alone is not enough to prove HTTP 403**. Next, verify the HTTP status code of the request with the same identity to avoid false positives from timeouts or TLS errors.

### 5.1 Verifying HTTP status is 403

In a plain-HTTP or trusted-HTTPS test Vault, use **JDK HttpClient** to directly observe the endpoint's status code:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

import org.junit.jupiter.api.Test;

class VaultAuthorizationStatusIT {

    @Test
    void deniedWorkloadGetsHttp403() throws Exception {
        String address = System.getenv("TEST_VAULT_ADDR");
        String token = System.getenv("TEST_VAULT_DENIED_TOKEN");

        if (address == null || token == null) {
            throw new IllegalStateException("Missing test Vault environment");
        }

        URI target = URI.create(
                address.replaceAll("/+$", "")
                        + "/v1/kv-test/data/app/config");

        HttpRequest request = HttpRequest.newBuilder(target)
                .timeout(Duration.ofSeconds(3))
                .header("X-Vault-Token", token)
                .GET()
                .build();

        HttpClient http = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        HttpResponse<Void> response = http.send(
                request, HttpResponse.BodyHandlers.discarding());

        assertThat(response.statusCode()).isEqualTo(403);
    }
}
~~~

If using Enterprise namespaces, add **X-Vault-Namespace** with the test namespace as needed. JDK HttpClient in the example uses the default truststore; for a test Vault with an internal CA, configure the client's truststore beforehand. **Never use an HTTP client that skips TLS verification to observe status 403**, as doing so masks security errors that must be tested.

### 5.2 Separating bad token cases from missing permission cases

**Valid token lacking ACL** is the case proving **authorization 403**. **Expired/revoked token** is a distinct case—often reporting permission denied, though status codes can vary by endpoint/config/version. Test these separately:

| Case | Fixture | What to Assert |
| --- | --- | --- |
| Allowed | Token with read + existing secret | Reads successfully |
| ACL denied | Valid token authorized only for another path | **403**, secret not leaked |
| Revoked token | Test token was revoked | Cannot read; categorized as auth/token lifecycle failure |
| Secret does not exist | Valid token authorized on the requested path | Returns null/404 per API, never confused with ACL denial |
| Wrong namespace | Token/role belongs to another namespace | Rejected; verify namespace configuration |

Use an under-privileged token to prove ACL errors, not a bogus token string which primarily tests authentication.

## 6. Testing TLS: Rejecting Untrusted CAs

TLS involves two related yet distinct checks: verifying the **CA certificate chain** and verifying **hostname/IP in SAN**. A client can trust the CA and still must reject a certificate whose SAN does not match the connection address.

### 6.1 Preparing an independent HTTPS fixture

Create a **TLS-enabled test Vault** with a server certificate signed by a **test CA** absent from the test JVM's default truststore. For example:

~~~text
Test URL:     https://localhost:18200
Server cert:  SAN = DNS:localhost
Issuer:       Lab-CA (absent from client truststore)
Expected:     TLS handshake fails before HTTP/ACL evaluation
~~~

The test CA can be managed with OpenSSL, a PKI fixture, or Vault PKI in the lab. Never pull real system certificates to reproduce trust errors.

**Never set** options like **VAULT_SKIP_VERIFY=true**, an always-true hostname verifier, or a trust-all `X509TrustManager` to "fix" failing tests. Doing so disables the exact security invariant tests are meant to confirm.

### 6.2 JUnit test: untrusted CA

This tests the **JDK TLS layer** against the same endpoint Spring Vault accesses. It helps distinguish TLS failures from HTTP 403; when applying to `VaultTemplate`, also check the actual wrapper exception of your Spring Vault version.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.catchThrowable;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

import javax.net.ssl.SSLHandshakeException;

import org.junit.jupiter.api.Test;

class VaultTlsTrustIT {

    @Test
    void untrustedServerCertificateFailsBeforeHttp() {
        String url = System.getenv("TEST_VAULT_UNTRUSTED_TLS_URL");

        if (url == null || url.isBlank()) {
            throw new IllegalStateException("Missing TLS fixture URL");
        }

        HttpClient http = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        HttpRequest request = HttpRequest.newBuilder(URI.create(url))
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();

        Throwable failure = catchThrowable(() ->
                http.send(request, HttpResponse.BodyHandlers.discarding()));

        assertThat(failure).isNotNull();
        assertThat(hasCause(failure, SSLHandshakeException.class)).isTrue();
    }

    static boolean hasCause(Throwable error, Class<?> expected) {
        for (Throwable current = error;
             current != null;
             current = current.getCause()) {
            if (expected.isInstance(current)) {
                return true;
            }
        }
        return false;
    }
}
~~~

This test assumes the **fixture CA is intentionally untrusted**. If the CI environment already installed that CA into the system-wide truststore, the test no longer measures the right scenario; create an isolated test truststore separate from real configuration.

### 6.3 Checking hostname and SAN

To test hostname verification specifically, **trust the test CA** while connecting via a name absent from the SAN:

~~~text
Server cert SAN: DNS:vault.lab.internal
Client URL:      https://127.0.0.1:18200
Client trust:    Lab-CA trusted
Expected:        hostname/IP verification fails
~~~

A certificate containing only **DNS:vault.lab.internal** does not prove the server's identity for **127.0.0.1**; connecting by IP requires a matching **IP SAN**. Do not rely on a similar-looking Subject CN as sufficient for hostname verification.

Test three comparative cases:

1. **Trusted CA + matching hostname**: TLS handshake succeeds, then HTTP status and ACLs are evaluated.
2. **Untrusted CA + matching hostname**: handshake fails due to untrusted chain.
3. **Trusted CA + mismatched hostname**: handshake/hostname verification fails due to SAN mismatch.

For mTLS, add cases for **valid client certificate**, **missing client certificate**, and **untrusted client certificate**. mTLS failures generally occur before requests reach Vault endpoints; never infer them as ACL **403** errors.

## 7. Testing Connectivity Loss: Connection Refused

When a client connects to a port with no listener, the OS typically returns **connection refused**. This is a network error, distinct from HTTP 403 or 404.

JUnit example reserving an ephemeral port and closing the listener before calling `VaultTemplate`:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.catchThrowable;

import java.net.ConnectException;
import java.net.InetAddress;
import java.net.ServerSocket;

import org.junit.jupiter.api.Test;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

class VaultConnectionRefusedIT {

    @Test
    void unreachableTcpEndpointFailsWithoutHttpResponse()
            throws Exception {

        int port;
        try (ServerSocket reservation = new ServerSocket(
                0, 1, InetAddress.getByName("127.0.0.1"))) {
            port = reservation.getLocalPort();
        }

        String url = "http://127.0.0.1:" + port;

        VaultTemplate vault = new VaultTemplate(
                VaultEndpoint.from(url),
                new TokenAuthentication("non-secret-test-token"));

        Throwable failure = catchThrowable(
                () -> vault.read("kv-test/data/app/config"));

        assertThat(failure).isNotNull();
        assertThat(hasCause(failure, ConnectException.class)).isTrue();
    }

    private static boolean hasCause(Throwable error, Class<?> expected) {
        for (Throwable current = error;
             current != null;
             current = current.getCause()) {
            if (expected.isInstance(current)) {
                return true;
            }
        }
        return false;
    }
}
~~~

This test **needs no real Vault**, since failure happens before Vault can receive a request. Opening and closing an OS-assigned port carries a tiny race condition where another process could bind that port before the request. In CI needing strict determinism, prefer a proxy/network fixture controlling listeners and disconnect states explicitly.

**Never conclude "Vault returned 503" from connection refused.** Connection refused produces no HTTP response. Accurate classification separates network errors from Vault server errors.

## 8. Testing Read Timeouts with a Local HTTP Fixture

Timeouts differ from connection refused. On a read timeout, the TCP connection **succeeded** and the request may have reached the server, yet the client **did not receive a response within the deadline**.

JUnit 5 can use **JDK HttpServer** as a dummy server that deliberately withholds responses while the client waits. The code below needs no real Vault and writes no files to the repository.

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.concurrent.CountDownLatch;

import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.Test;

class HttpReadTimeoutTest {

    @Test
    void timesOutWhenServerAcceptsButDoesNotRespond()
            throws Exception {

        CountDownLatch release = new CountDownLatch(1);
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0),
                0);

        server.createContext("/v1/kv-test/data/app/config", exchange -> {
            try {
                release.await(); // Intentionally block response, test-only.
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            } finally {
                exchange.close();
            }
        });

        server.start();
        try {
            URI target = URI.create(
                    "http://127.0.0.1:" + server.getAddress().getPort()
                            + "/v1/kv-test/data/app/config");

            HttpClient http = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(1))
                    .build();

            HttpRequest request = HttpRequest.newBuilder(target)
                    .timeout(Duration.ofMillis(250))
                    .GET()
                    .build();

            assertThrows(HttpTimeoutException.class, () ->
                    http.send(
                            request,
                            HttpResponse.BodyHandlers.discarding()));
        } finally {
            release.countDown();
            server.stop(0);
        }
    }
}
~~~

**Explanation:** the server accepted the connection without sending HTTP headers; the JDK client exceeded its request timeout and threw **HttpTimeoutException**. With Spring Vault, the HTTP client may wrap **SocketTimeoutException/HttpTimeoutException** inside another exception; dedicated Spring Vault tests must therefore inspect the **cause chain** and timeout settings of the active HTTP adapter.

This test uses the JDK's **jdk.httpserver** module. If your build/test runtime does not enable that module by default, add it to the test JVM or use MockWebServer/WireMock.

### Connect timeouts and read timeouts are not the same

| Timeout | Phase Where It Occurs | Symptom |
| --- | --- | --- |
| **Connect timeout** | Fails to establish TCP connection within deadline | `ConnectTimeoutException` or equivalent I/O error |
| **TLS handshake timeout** | TCP connected but TLS handshake did not finish | TLS or network client exception |
| **Read/request timeout** | Request sent but response not received in time | `SocketTimeoutException`/`HttpTimeoutException` |
| **Overall deadline** | Total budget across queuing, retries, connect, and processing | Managed by business/caller layer |

Spring Cloud Vault connect/read timeout properties vary by version; consult documentation for your version and verify with tests instead of leaving defaults unbounded. A **retry policy** with three attempts each having its own timeout can blow past the caller's overall deadline if total budget is not accounted for.

## 9. Connection Reset: A Hard Idempotency Case

**Connection reset** can occur after Vault **received and processed** the request, before the response reached the client. The client sees only an abrupt socket closure without knowing whether the operation completed.

Proxy simulation example:

~~~text
orders-api → test proxy → Vault
             |
             +-- test proxy actively resets connection
                 after forwarding request to Vault
~~~

For a **KV v2 value GET**, retrying can be reasonable once confirmed to be a pure read with `maxAttempts`, timeout, and backoff. However, with **database/creds/role**, a read call can allocate a new dynamic credential. With **PKI issue**, Vault may have issued a certificate before the reset. With **unwrap**, the wrapping token may already be consumed.

| Operation | Retry After Reset? |
| --- | --- |
| KV v2 value GET | Conditional, with attempt cap and deadline |
| Side-effect-free metadata read | Conditional |
| Issue database credential | Do not retry blindly; may allocate extra lease |
| PKI issue | Do not retry blindly; may issue another certificate |
| Token creation | Do not retry blindly; may mint extra token |
| Response wrapping unwrap | Do not retry blindly; token is single-use |
| Lease renew/revoke | Custom policy based on semantics, audit, and idempotency |

**Never write a blanket rule "on connection loss, retry every `VaultOperations.read`".** The method name **read** does not guarantee the endpoint is side-effect-free.

Toxiproxy or an HTTP/TCP test proxy can simulate **resets, latency, packet cuts, and server unavailability**. Point the **test client** at the proxy address and restore proxy state during cleanup without altering production routes.

## 10. Classifying Errors in Java Without Swallowing Root Causes

Applications need centralized classification rather than catching every exception and returning "Vault unavailable". Logic should prioritize explicit TLS and HTTP failures first, then inspect network errors in the cause chain.

Illustrative classification enum:

~~~java
public enum VaultFailureKind {
    FORBIDDEN,
    NOT_FOUND,
    AUTHENTICATION,
    TLS,
    CONNECTIVITY,
    SERVER_UNAVAILABLE,
    OTHER
}
~~~

Application rules to enforce:

- On **403 from Vault**, inspect token, policies, namespace, and path. Never fall back to an admin token.
- On TLS certificate validation failures, **fail closed**; never auto-enable trust-all or fall back to plain HTTP.
- On transient connectivity failures during **KV GET**, bounded retries may apply per policy.
- When a secret does not exist, distinguish null/404 from 403 and never fabricate defaults with dummy credentials.
- If a request creates resources or consumes a single-use token, do not retry when the outcome is ambiguous.
- When exceptions are wrapped, preserve the **cause chain** for classification; never log raw responses containing secrets.

A simple helper to inspect the cause chain in tests:

~~~java
public static boolean hasCause(
        Throwable failure, Class<? extends Throwable> type) {

    for (Throwable current = failure;
         current != null;
         current = current.getCause()) {

        if (type.isInstance(current)) {
            return true;
        }
    }
    return false;
}
~~~

Different Spring Vault versions wrap HTTP exceptions differently. Do not parse exception messages looking for `"403"` as your sole stable contract. On Spring Vault versions exposing HTTP status exceptions directly, inspect the status; when proving ACLs in integration tests, verify HTTP status directly against the same fixture.

### Retry caps and backoff

Example policy **for KV GET only**:

~~~text
maxAttempts = 3       # Total: 1 initial attempt + up to 2 retries
connectTimeout = 1s
readTimeout = 2s
backoff = 150ms, 300ms (with jitter)
overallDeadline = scoped to business request budget

403/TLS failure/404: stop immediately
transient connect reset/timeout/5xx: bounded retry allowed
~~~

Do not stack retries across multiple layers accidentally multiplying to **3 × 3 × 3 = 27 requests**. Enforce concurrency limits and circuit breakers when Vault is genuinely unavailable.

## 11. Testing How the System Recovers

Detecting the right exception is only half the story. Post-failure behavior must fit the secret type and workload criticality.

### Startup dependent on KV configuration

If a secret is mandatory for startup, after exhausting attempts the app can **fail startup** and let orchestration handle restarts/readiness per policy. Never silently proceed with unsafe configuration or default tokens.

### Online requests using Transit

If Vault disconnects while encrypting data, return a controlled error or route work to a secure queue per design; never persist plaintext in place of ciphertext just to keep returning HTTP 200.

### Dynamic credentials and leases

If acquiring database credentials fails after a timeout, you cannot be sure Vault did not issue a lease. Track audit/lease lifecycles and dedicated re-issuance policies. Never extend an expired credential by refreshing a local cache.

### TLS

On trust or SAN failures, the application **must never downgrade from HTTPS to HTTP**, disable hostname verification, or blindly add arbitrary CAs to the truststore. Update the proper CA bundle, certificate, or endpoint address through trusted configuration management.

### Tokens/ACLs

If a workload token lacks permissions, fix the **Vault policy and auth role** via approved operations. Tests should confirm the application **does not self-escalate**, never grabs a root token, and does not retry 403s endlessly.

## 12. Complete Testing Matrix

| ID | Fixture | Action | Assertion Required |
| --- | --- | --- | --- |
| AUTH-01 | Token with read, secret exists | KV v2 GET | Succeeds, matches demo values |
| AUTH-02 | Valid token without read | KV v2 GET | HTTP 403, secret not returned |
| AUTH-03 | Revoked/expired token | KV v2 GET | Rejected; classified as auth/token failure |
| AUTH-04 | Missing secret path, authorized token | KV v2 GET | Null/404, not confused with 403 |
| AUTH-05 | Wrong namespace | KV v2 GET | Rejected or missing path; verify namespace |
| TLS-01 | Trusted CA, matching hostname | HTTPS to Vault | TLS OK, proceeds to HTTP checks |
| TLS-02 | Untrusted CA | HTTPS to Vault | `SSLHandshakeException`, no HTTP response |
| TLS-03 | Trusted CA, SAN mismatch | HTTPS to Vault | Hostname verification fails |
| TLS-04 | Server requires mTLS, no client cert | HTTPS to Vault | Handshake rejected |
| TLS-05 | Expired server certificate | HTTPS to Vault | Certificate validation fails |
| NET-01 | Port with no listener | `VaultTemplate.read` | Connection refused, no HTTP status |
| NET-02 | TCP accepted, no response | GET via slow fixture | Read/request timeout within budget |
| NET-03 | Proxy resets after forwarding request | GET via proxy | I/O error and semantic-aware retry |
| NET-04 | Non-existent DNS | Connect to test hostname | UnknownHost and config/network classification |
| NET-05 | Vault temporarily returns 503 | KV GET | Bounded retry when appropriate; never infinite |
| NET-06 | Proxy recovers after first failure | KV GET | Recovers within budget, exact attempt count |
| SAFE-01 | Any failure | Inspect logs/traces | Zero tokens, private keys, or plaintext secrets |
| SAFE-02 | 403 error | Check retries/ACL | No retry with same token, no higher-privilege fallback |
| SAFE-03 | Invalid TLS | Inspect client config | No trust-all or disabled hostname check |

### Avoiding false-positive failure tests

Every negative test needs a **passing control**:

- Before testing 403, use an authorized token to confirm server/secret work.
- Before testing an untrusted CA, use a client trusting the right CA to confirm the server completes TLS handshakes.
- Before testing hostname mismatch, ensure the CA is trusted and the server serves the expected certificate.
- Before testing timeouts, confirm the fake server is listening and the client connected.
- Before testing connection resets, confirm the proxy forwarded requests to the right endpoint.

Without controls, a wrong port can masquerade as a permission error; a trust error can masquerade as an unresponsive server.

## 13. Observability and Test Evidence

Recommended metrics and log fields:

| Field | Meaning |
| --- | --- |
| **operation** | KV read, Transit encrypt, PKI issue; avoid logging sensitive paths |
| **outcome** | success, forbidden, tls_error, connect_error, timeout, server_error |
| **http_status** | Present only when an HTTP response was actually received |
| **duration** | Per-attempt duration and overall logical duration |
| **attempt_count** | Actual invocation count, bounded by policy |
| **client_identity** | Logical workload/role name, never the token |
| **correlation_id** | Links requests, traces, and Vault audit events |
| **tls_peer_identity** | Configured hostname, never log private keys |
| **health_state** | initialized, sealed, standby per appropriate health source |

Example non-sensitive log lines:

~~~text
service=orders-api operation=kv-read result=forbidden status=403 attempts=1
service=orders-api operation=kv-read result=tls_error attempts=1
service=orders-api operation=kv-read result=connect_timeout attempts=3
~~~

Never put **X-Vault-Token**, SecretIDs, private keys, secret-bearing response JSON, or exception bodies holding sensitive values into logs. When debugging TLS, inspecting permitted certificate chains/test CAs is fine, but never expose CA or workload key material.

Check test Vault audit logs to verify whether a request **reached Vault**. On handshake failures or connection refused, HTTP requests never reach Vault's ACL layer, so zero audit entries is expected. Conversely, ACL 403s have passed TLS and entered Vault's authorization layer.

## 14. CI Test Execution Checklist

1. Use an **isolated test Vault**; never run fault injection against production or shared staging clusters.
2. Set up **KV v2**, fake secrets, read policy, and denied policy; issue short-TTL tokens through CI secret protection.
3. Run a **passing control** before each negative case; distinguish real 403s from TLS/timeouts.
4. Use a **dedicated test TLS CA** to create trust failures, hostname mismatches, expired certs, and mTLS failures.
5. Use a **local server or proxy** to reproduce connection refused, read timeouts, and resets without impacting real Vault.
6. Configure connect/read timeouts and overall deadlines; verify bounded retry counts.
7. Assert the **cause chain**, exact HTTP status when present, and business outcome—not merely `Exception.class`.
8. Restrict retry tests to safe operations; never blindly retry PKI issue, dynamic credential issuance, or unwrap.
9. Verify logs and metrics leak no secrets; clean up tokens/fixtures after tests.
10. Record Java, Spring Vault, Vault versions, and TLS setup to make failures reproducible.

**Core takeaway:** when testing **Spring Vault**, determine whether a request **was denied by Vault authorization**, **failed TLS**, or **could not reach Vault**. All three can surface similar-looking exceptions while demanding completely different fixes. Layered tests with passing controls and concrete outcome assertions help Java applications recover cleanly without weakening authentication, ACLs, or TLS.

## Official Documentation

- [Spring Vault — VaultTemplate API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTemplate.html).
- [Spring Vault — VaultEndpoint API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/VaultEndpoint.html).
- [Spring Vault — Authentication](https://docs.spring.io/spring-vault/reference/vault/authentication.html).
- [HashiCorp Vault — ACL Policies](https://developer.hashicorp.com/vault/docs/concepts/policies).
- [HashiCorp Vault — KV Secrets Engine HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2).
- [HashiCorp Vault — Health API](https://developer.hashicorp.com/vault/api-docs/system/health).
- [Java — HttpClient API](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html).
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/).
