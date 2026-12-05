# Testing Missing Permissions, Expired Tokens, and Invalid Certificates

## 1. Objectives and Context

In the **Automated Testing** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson builds tests for when a Spring application cannot reach the Kubernetes API due to missing permissions, expired tokens, or certificate errors. The goal is to prove the application identifies the root cause properly, preserves TLS protection, and recovers cleanly once the cause is fixed.

Consider `catalog-service` reading configuration from a ConfigMap, optionally reading Secrets, locating service Pods via DiscoveryClient, and selecting instances with Spring Cloud LoadBalancer. Configuration Watcher may be a separate workload watching configuration changes. These components do not necessarily share the same ServiceAccount, client, or network path.

After this lesson, you will be able to:

- Build minimal RBAC fixtures to trigger `403` errors intentionally.
- Test `401` with genuinely expired tokens rather than confusing them with bad-signature JWTs.
- Reproduce CA, SAN, and certificate-expiration errors in a test environment.
- Test startup, retries, readiness, and recovery of applications using Spring Cloud Kubernetes.
- Distinguish evidence from an independent HTTP client vs. evidence from the Spring application itself.

Examples use JUnit 5 and Java 17 or higher. They are reference code to bring into your test project; this lesson does not assume one specific Spring Boot, Spring Cloud, or Kubernetes client version. Lock down your project's compatible version set before running.

## 2. Three Failure Layers to Distinguish

An HTTPS request to the Kubernetes API passes through three main stages:

~~~mermaid
flowchart LR
    A["Spring application client"] --> B["TLS: CA, validity window, SAN"]
    B -->|Valid| C["Authentication: verify token"]
    C -->|Identified ServiceAccount| D["Authorization: check permissions"]
    D -->|Allowed| E["Read ConfigMap, Secret, or discovery"]
    B -->|Invalid| F["TLS error; no HTTP response"]
    C -->|Token rejected| G["HTTP 401"]
    D -->|Missing permissions| H["HTTP 403"]
~~~

The API server endpoint must be verified against the right CA and hostname. You cannot use an HTTP error code to describe the client rejecting the server certificate during the TLS handshake. These are distinct stages of [controlling access to the Kubernetes API](https://kubernetes.io/docs/concepts/security/controlling-access/).

| Scenario | Primary Failure Layer | Evidence to Collect |
| --- | --- | --- |
| Valid token, ServiceAccount cannot read ConfigMap | Authorization | HTTP `403`; denied resource, namespace, and verb |
| Expired token explicitly sent in Bearer header | Authentication | HTTP `401` from API server |
| Client does not trust the CA signing the server cert | TLS | Handshake/certificate validation failure; no HTTP response |
| Server cert lacks accessed hostname/IP in matching SAN | TLS | Hostname verification failure |
| Server certificate has expired | TLS | Certificate validity-window error |
| Wrong DNS, blocked connection, or server not listening | Connectivity | DNS error, connection refused, or timeout; insufficient to conclude TLS |

Sending no token differs from sending an expired token. If anonymous authentication is enabled, unauthenticated requests may become `system:anonymous` and receive `403` or even succeed on some endpoints. In expired-token tests, send the token explicitly and ensure no other credentials authenticate in its place. See [Kubernetes authentication rules](https://kubernetes.io/docs/reference/access-authn-authz/authentication/).

This lesson focuses mainly on **server certificates** verified by the client. If the application uses mTLS, invalid **client** certificates need separate test cases; rejection timing also depends on server-side TLS and authentication config. Never collapse both verification directions into a single expectation.

## 3. Define Behavioral Contracts Before Inducing Errors

A negative test is meaningful only when you know what the application must do. Set contracts per feature and distinguish required configuration from optional configuration.

| Component | On AuthN, AuthZ, or TLS Failure | Recovery Condition |
| --- | --- | --- |
| Required ConfigMap at startup | Startup fails within defined deadline; never serves traffic with unsafe defaults | Restart or bounded retry once credentials/permissions/CA are fixed |
| Required Secret | Never reports ready when lacking needed data; logs never leak Secret values | Loads valid Secret before satisfying readiness contract |
| DiscoveryClient | Surfaces error or stale-data state; never treats empty list as sole truth | Reads fresh list and picks right instances after recovery |
| Discovery-based Spring Cloud LoadBalancer | Stops sending requests to instances evicted from valid set per configured cache policy | Selects new instances once discovery updates |
| Configuration Watcher | Reports API access failure or dropped watch; never reports synced when changes cannot be read | Re-establishes connection and receives subsequent changes |
| Business API with approved fallback config | Continues in declared degraded mode with bounded data age and observability | Returns to normal state after successful sync |

These are **recommended test contracts**, not a guarantee that every starter automatically provides all of them. For instance, fail-fast on startup config loading does not automatically become a readiness check for a broken watch while the app is running.

For example, with `catalog-service`, the team may decide:

1. Never complete startup if required configuration cannot be read.
2. While running, allow using the last valid configuration for at most 120 seconds.
3. Beyond that limit, readiness flips to unready; liveness still reflects process health.
4. Once resynced, readiness returns to ready only after reading the expected config version.

If adopting this policy, the application must implement sync-timestamp tracking and a matching health contributor. Tests must not assume Kubernetes knows on its own that in-memory configuration is stale.

## 4. Splitting Tests into Three Layers

### 4.1. In-Process Logic Tests

Use fakes or mocks at the client boundary to test:

- Mapping `401`, `403`, and TLS errors into meaningful causes.
- Bounded retries, never looping endlessly with the same rejected token.
- Logs masking Bearer tokens, Secrets, and sensitive data.
- Active configuration is not overwritten with empty data after a failed fetch.
- Readiness changes match application policy.

A mock returning `401` only proves `401`-handling logic. It does not prove the API server verified JWT signatures or expiration.

### 4.2. Protocol Tests Against a Real Kubernetes API

Use a dedicated test cluster with RBAC enabled, separate ServiceAccounts, and an isolated namespace per run. This layer verifies fixtures actually produce `200`, `401`, or `403` as expected.

CI's bootstrap identity must only create resources and provision fixtures. The client under test must use the target ServiceAccount's Bearer token, never accidentally reading an admin kubeconfig.

### 4.3. Integration Tests Using the Spring Application

Run the application's actual starter and backend client: Fabric8, Kubernetes Java Client, or HTTP discovery if the project uses that architecture. Different DiscoveryClient types use different access paths; see [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Document explicitly in the test report:

| Attribute | Example Information to Record |
| --- | --- |
| Version set | Spring Boot, Spring Cloud release train, Spring Cloud Kubernetes, Kubernetes client |
| Enabled features | ConfigMap API, Secret API, discovery, watcher, cache |
| Access path | App → API server; or App → DiscoveryServer → API server |
| Identities | ServiceAccount and namespace of each workload |
| Config loading method | Direct API, file mount, or other mechanism |
| Service access method | Kubernetes DNS/Service or DiscoveryClient + LoadBalancer |
| Time budget | Per-request timeout, total retries, maximum recovery duration |

If an app only calls services via DNS and reads config from mounted files, it may not need to call the Kubernetes API at all. In that case, test its real dependency path; do not enable discovery or grant Secret permissions just to fill out a test checklist.

## 5. Building Repeatable RBAC Fixtures

### 5.1. Execution Prerequisites

The commands below are **Bash** for a Linux runner or equivalent Bash environment. Target only an explicitly selected test cluster.

- `TEST_CONTEXT` points to the test cluster.
- Bootstrap identity can create namespaces, ConfigMaps, ServiceAccounts, Roles, RoleBindings, and call TokenRequest.
- Cluster enforces RBAC and grants no broad permissions to all ServiceAccounts in the test namespace.
- Runner can reach the API server directly over HTTPS.

Create an isolated fixture directory and restrict permissions because JWT files are credentials:

~~~bash
set -euo pipefail
: "$TEST_CONTEXT"

k() {
  kubectl --context "$TEST_CONTEXT" "$@"
}

NS="sck-auth-$(date +%s)-$RANDOM"
umask 077
FIXTURES="$(mktemp -d)"

k create namespace "$NS"

k -n "$NS" apply -f - <<'YAML'
apiVersion: v1
kind: ServiceAccount
metadata:
  name: sck-reader
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: sck-no-access
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-service
data:
  lesson.marker: baseline-v1
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-reader
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-reader
subjects:
  - kind: ServiceAccount
    name: sck-reader
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: config-reader
YAML

k -n "$NS" create token sck-reader --duration=20m \
  > "$FIXTURES/reader.jwt"

k -n "$NS" create token sck-no-access --duration=20m \
  > "$FIXTURES/no-access.jwt"

export TEST_NAMESPACE="$NS"
export READER_TOKEN_FILE="$FIXTURES/reader.jwt"
export NO_ACCESS_TOKEN_FILE="$FIXTURES/no-access.jwt"
~~~

The fixture intentionally grants no Secret read access. Only add synthetic Secrets with non-real data if a test case requires them.

RBAC is additive across bindings; there is no “deny” rule to override permissions granted elsewhere. Thus, a ServiceAccount with no dedicated RoleBinding might still inherit broad rights from another binding. Negative tests must verify actual state before concluding the fixture is valid. See [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

### 5.2. Selecting the Right Endpoint and CA

Set `KUBE_API_URL` to the HTTPS endpoint the runner actually reaches. Set `KUBE_CA_FILE` to a PEM file holding the matching CA/bundle for that endpoint, sourced from the test cluster's trust config.

In standard clusters, the `kube-root-ca.crt` ConfigMap in the namespace holds the CA for verifying the API server. However, endpoints fronted by an external TLS proxy may present a different certificate chain. Do not pick a CA merely because the filename looks plausible. After creating a namespace, you may need to wait for the controller to publish the CA ConfigMap.

Environment variable contract for the test suite:

| Variable | Meaning |
| --- | --- |
| `KUBE_API_URL` | e.g., `https://api.test.example:6443`, without path |
| `KUBE_CA_FILE` | Trusted CA PEM file for the endpoint |
| `TEST_NAMESPACE` | Newly created namespace |
| `READER_TOKEN_FILE` | Unexpired token for `sck-reader` |
| `NO_ACCESS_TOKEN_FILE` | Unexpired token for `sck-no-access` |
| `EXPIRED_TOKEN_FILE` | Confirmed-expired token; required only for expiration case |

Before every negative case, run a positive case: same endpoint and CA, unexpired reader token reads ConfigMap `catalog-service`, gets `200` and value `lesson.marker=baseline-v1`. If the positive case fails, report a fixture error; never count the negative case as passing.

### 5.3. Checking RBAC via Impersonation Is Only a Helper Step

~~~bash
k auth can-i get configmaps \
  --namespace "$NS" \
  --as "system:serviceaccount:$NS:sck-reader"

k auth can-i get configmaps \
  --namespace "$NS" \
  --as "system:serviceaccount:$NS:sck-no-access"
~~~

The bootstrap identity needs `impersonate` permissions to run these two commands. Their output checks authorization policy, but does not verify signatures, audiences, token expiration, or TLS used by the app client. Primary cases must still send real tokens from a client without admin credentials.

## 6. Independent Test Client to Verify 200 and 403

The example below uses JDK `HttpClient` and JUnit 5. It configures only trust material—no client certificates, no kubeconfig, and no automatic token discovery. Thus, the test case's Bearer token is the sole credential transmitted.

~~~java
import org.junit.jupiter.api.Test;

import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.cert.Certificate;
import java.security.cert.CertificateFactory;
import java.time.Duration;
import java.util.Collection;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class KubernetesAccessIT {

    static String env(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing test input: " + name);
        }
        return value;
    }

    static HttpClient client(Path caFile) throws Exception {
        CertificateFactory factory = CertificateFactory.getInstance("X.509");
        Collection<? extends Certificate> certificates;
        try (InputStream in = Files.newInputStream(caFile)) {
            certificates = factory.generateCertificates(in);
        }
        if (certificates.isEmpty()) {
            throw new IllegalArgumentException("CA bundle is empty");
        }

        KeyStore trustStore = KeyStore.getInstance(KeyStore.getDefaultType());
        trustStore.load(null, null);
        int index = 0;
        for (Certificate certificate : certificates) {
            trustStore.setCertificateEntry("ca-" + index++, certificate);
        }

        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(trustStore);

        SSLContext tls = SSLContext.getInstance("TLS");
        tls.init(null, tmf.getTrustManagers(), null);

        return HttpClient.newBuilder()
                .sslContext(tls)
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }

    static URI configMapUri() {
        String base = env("KUBE_API_URL").replaceAll("/+$", "");
        URI endpoint = URI.create(base);
        if (!"https".equalsIgnoreCase(endpoint.getScheme())) {
            throw new IllegalArgumentException("KUBE_API_URL must use HTTPS");
        }
        String namespace = env("TEST_NAMESPACE");
        if (!namespace.matches("[a-z0-9]([-a-z0-9]*[a-z0-9])?")) {
            throw new IllegalArgumentException("Invalid namespace fixture");
        }
        return URI.create(base + "/api/v1/namespaces/" + namespace
                + "/configmaps/catalog-service");
    }

    static HttpResponse<Void> getWithToken(
            HttpClient client, String token) throws Exception {
        HttpRequest request = HttpRequest.newBuilder(configMapUri())
                .header("Authorization", "Bearer " + token)
                .header("Accept", "application/json")
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();
        return client.send(request, HttpResponse.BodyHandlers.discarding());
    }

    static String token(String variable) throws Exception {
        String value = Files.readString(Path.of(env(variable))).strip();
        if (value.isBlank()) {
            throw new IllegalArgumentException("Empty token fixture: " + variable);
        }
        return value;
    }

    @Test
    void validReaderCanReadConfigMap() throws Exception {
        HttpResponse<Void> response = getWithToken(
                client(Path.of(env("KUBE_CA_FILE"))),
                token("READER_TOKEN_FILE"));
        assertEquals(200, response.statusCode());
    }

    @Test
    void validIdentityWithoutPermissionGets403() throws Exception {
        HttpClient client = client(Path.of(env("KUBE_CA_FILE")));

        // Positive control in the same test to avoid misinterpreting fixture failures.
        assertEquals(200, getWithToken(
                client, token("READER_TOKEN_FILE")).statusCode());

        HttpResponse<Void> response = getWithToken(
                client, token("NO_ACCESS_TOKEN_FILE"));
        assertEquals(403, response.statusCode());
        assertTrue(response.headers()
                .firstValue("content-type")
                .orElse("")
                .contains("json"));
    }
}
~~~

The code uses `BodyHandlers.discarding()` to avoid accidentally putting config data into error reports. The test checking marker `baseline-v1` should parse the body with a JSON parser in a separate positive test without printing the entire body.

The custom `SSLContext` only pins the trusted CA; never replace it with a trust-all manager. Hostname verification must stay active. Builder timeout and TLS options are described in [JDK HttpClient.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.Builder.html).

This is a protocol probe; it does not yet test Spring starter token selection, config loading, or credential refresh. Application-level tests are required in section 10.

## 7. Testing Individual Missing Permissions Instead of Only Removing the Whole Role

After the “no read access” fixture, build per-case Role variants:

| Variant | Intentional Call | Expectation |
| --- | --- | --- |
| Grant only `get` ConfigMap | GET ConfigMap by name | Succeeds |
| Grant only `get` ConfigMap | GET list of ConfigMaps | `403` |
| Grant `get,list` without `watch` | Open a new watch request | `403` when opening watch |
| Full permissions in namespace A | Read same resource kind in namespace B | `403` unless otherwise permitted |
| Can read ConfigMap, cannot read Secret | GET test Secret by name | `403` |
| Can read Service, cannot read EndpointSlice | Discovery configured for EndpointSlice | Catches endpoint-source error and degraded behavior |

An HTTP `GET` on a single object and an HTTP `GET` on a collection correspond to different RBAC verbs: `get` and `list`. Never assume “can read one ConfigMap” means application startup will succeed.

Depending on version and read mode, Spring Cloud Kubernetes may list and filter or query by name. Discovery can also use Endpoints or EndpointSlice. Tests must lock down your project's choice, inspect actual requests, and craft matching Roles; never treat one permission manifest as universal for every backend.

Tests revoking `watch` must close old watches and open a new connection. Do not assume an already-established watch stream is severed immediately when editing a RoleBinding. Use isolated namespaces/Roles per case so parallel tests do not mutate each other's permissions.

## 8. Testing Genuinely Expired Tokens

### 8.1. Creating Fixtures with Clear Provenance

ServiceAccount tokens issued via TokenRequest have an expiration. With `kubectl create token`, `--duration` is a requested lifetime; the API server may issue a different lifetime. Always read the actual `exp` claim rather than assuming the token expires in the exact minutes requested. See [kubectl create token](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_token/).

A reliable expiration test workflow:

1. Issue a token for `sck-reader` via TokenRequest on the test cluster.
2. Immediately upon receipt, send a request and confirm `200`.
3. Save the token to a dedicated fixture file, recording issuance time, `exp`, cluster, and ServiceAccount. Never log the raw JWT.
4. Keep the API server, ServiceAccount, and related resources intact throughout the case.
5. Wait past the actual `exp` plus chosen skew margin; then reuse **the exact old token** to call again.
6. Confirm the old token receives `401` while a fresh token for the same ServiceAccount still receives `200`.

Example requesting a short-lived token for a dedicated test run:

~~~bash
k -n "$NS" create token sck-reader --duration=10m \
  > "$FIXTURES/expiring.jwt"

export EXPIRED_TOKEN_FILE="$FIXTURES/expiring.jwt"
~~~

Naming the variable `EXPIRED_TOKEN_FILE` does not make the file immediately expired. Right after the command above, the fixture is only **a token that will expire**. The orchestrator must run the baseline check and wait past the `exp` claim before executing the test below.

If waiting exceeds pull-request budgets, split real expiration tests into a longer test job. Keep mock `401` tests in the fast pipeline. Never treat mock tests alone as proof that token lifecycles were tested on a real cluster.

### 8.2. Reading `exp` as a Precondition Check

This example adds Jackson Databind to the test classpath to parse JSON; both test classes sit in the same package to reuse `KubernetesAccessIT`.

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import java.net.http.HttpClient;
import java.nio.file.Path;
import java.time.Instant;
import java.util.Base64;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ExpiredServiceAccountTokenIT {

    static long expiration(String jwt) throws Exception {
        String[] parts = jwt.split("\\.");
        if (parts.length != 3) {
            throw new IllegalArgumentException("Expected a JWT fixture");
        }

        byte[] payload = Base64.getUrlDecoder().decode(parts[1]);
        JsonNode claims = new ObjectMapper().readTree(payload);
        JsonNode exp = claims.get("exp");
        if (exp == null || !exp.isIntegralNumber() || !exp.canConvertToLong()) {
            throw new IllegalArgumentException("Fixture must contain numeric exp");
        }
        return exp.longValue();
    }

    @Test
    void expiredTokenIsRejectedWhileFreshTokenWorks() throws Exception {
        String oldToken = KubernetesAccessIT.token("EXPIRED_TOKEN_FILE");
        long exp = expiration(oldToken);

        // Runner and API server clocks must stay synchronized within the declared skew.
        assertTrue(Instant.now().getEpochSecond() >= exp + 30,
                "Fixture has not passed its expiration boundary");

        HttpClient client = KubernetesAccessIT.client(
                Path.of(KubernetesAccessIT.env("KUBE_CA_FILE")));

        // READER_TOKEN_FILE must be freshly re-issued before this stage.
        assertEquals(200, KubernetesAccessIT.getWithToken(
                client,
                KubernetesAccessIT.token("READER_TOKEN_FILE")).statusCode());

        assertEquals(401, KubernetesAccessIT.getWithToken(
                client, oldToken).statusCode());
    }
}
~~~

Before the final stage, re-issue the reader token so the positive control does not use an already-expired token:

~~~bash
k -n "$NS" create token sck-reader --duration=20m \
  > "$FIXTURES/reader.jwt"
~~~

Decoding the payload does not verify the JWT signature. Fixture provenance rests on the token having been issued by the test cluster and **that exact token string** having been accepted by the API server prior to expiration. The orchestrator can compare file checksums to detect overwrites between stages.

The 30-second margin in the example is a test assumption, not a universal clock-skew rule for every API server. Synchronize runner and cluster clocks; if an environment has different skew tolerances, document and adjust the margin accordingly.

### 8.3. Invalid Ways to Simulate Expired Tokens

- Editing `exp` in the payload without re-signing: the signature is invalid; this tests a tampered JWT.
- Sending the literal string `expired-token`: this is malformed credentials, proving nothing about expiration.
- Deleting the ServiceAccount or bound object and getting `401`: that tests token revocation/invalidation, not natural expiration.
- Using a token with the wrong audience: that tests audience mismatch.
- Shifting `Clock` in the test JVM before calling the cluster: the API server still uses its own clock.
- Using `kubectl --as` instead of a Bearer token: impersonation does not test token validation.
- Letting the client auto-fetch a fresh token during an “old token rejected” test: subsequent success does not reflect the old token.

Bad-signature, wrong-audience, and missing-token cases are still useful, but they need distinct names and preconditions.

### 8.4. Testing Token Rotation Is a Separate Case

With projected ServiceAccount tokens, kubelet rotates the token inside the volume before expiration. The application must pick up new credentials per its chosen client mechanism; see [Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/).

A recovery test should keep **a single application process** and perform:

1. Start the Pod with a properly permitted ServiceAccount using projected tokens per the real deployment path.
2. Confirm the application reads marker `baseline-v1`.
3. Wait for the volume token to rotate on its actual schedule; do not deduce expiration strictly from requested `expirationSeconds`.
4. After the old token's expiration passes, force the application to issue new requests; for watches, close the test connection and trigger reconnect.
5. Update the ConfigMap to `after-rotation-v2` and confirm the app reads the new value.
6. Confirm no sustained `401` loop, no restart required, and no unbounded request spike.

Do not observe only “the token file changed”: that does not prove the client stopped using the old token. Conversely, a long-lived open watch staying alive does not prove new authenticated requests succeed.

If the application reads the token file directly, it must reopen the path when fetching fresh credentials to see post-rotation content rather than caching initial bytes or holding an old file descriptor. Never mount tokens with `subPath` when rotation updates are needed. With library clients, verify the exact version's refresh mechanism and active configuration path.

## 9. Testing Invalid Server Certificates

### 9.1. Change Only One Condition per Case

To isolate causes, run a local HTTPS server or dedicated test API endpoint with controlled certificates. Never swap certificates on a control plane serving other work.

| TLS Case | CA in Client | Server Certificate | Client Target Address | Expectation |
| --- | --- | --- | --- | --- |
| Positive | CA A | Valid, signed by CA A, SAN `localhost` | `https://localhost:<port>` | Handshake and HTTP succeed |
| Wrong CA | CA B only | Same cert as positive case | Same | Trust-chain verification fails |
| Wrong SAN | CA A | Valid, signed by CA A, SAN `wrong.test` only | `https://localhost:<port>` | Hostname verification fails |
| Expired | CA A | Signed by CA A, SAN `localhost`, `notAfter` in the past | Same | Validity-window check fails |
| Not yet valid | CA A | Signed by CA A, SAN `localhost`, `notBefore` in the future | Same | Validity-window check fails |

Fixtures must generate independent CA A and CA B; valid CAs; server certificates with `serverAuth` purpose and algorithms accepted by the project's JDK. If the JDK blocks an algorithm, the test fails on algorithm policy rather than the condition under test.

For the wrong-SAN case, do not just point the URL at a non-existent hostname: when DNS fails, TLS never happens. Use `localhost` and a certificate with an intentionally mismatched SAN so the connection reaches the right server and fails specifically at name verification.

CA certificates, validity periods, and endpoint identities are PKI concerns that must be configured carefully; see [PKI certificates and requirements](https://kubernetes.io/docs/setup/best-practices/certificates/).

### 9.2. Quickly Generating CA and Certificate Pairs for the Positive Case

This Bash/OpenSSL example uses [openssl req](https://docs.openssl.org/3.5/man1/openssl-req/) and [openssl x509](https://docs.openssl.org/3.5/man1/openssl-x509/) to create **test-only** material in an isolated directory. Private keys must never be committed to repositories or public artifacts.

~~~bash
umask 077
TLS_FIXTURES="$(mktemp -d)"

openssl req -x509 -newkey rsa:2048 -nodes \
  -keyout "$TLS_FIXTURES/ca-a.key" \
  -out "$TLS_FIXTURES/ca-a.crt" \
  -days 2 -sha256 \
  -subj "/CN=SCK Test CA A" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"

openssl req -newkey rsa:2048 -nodes \
  -keyout "$TLS_FIXTURES/server.key" \
  -out "$TLS_FIXTURES/server.csr" \
  -subj "/CN=localhost"

cat > "$TLS_FIXTURES/server.ext" <<'EXT'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:localhost
EXT

openssl x509 -req \
  -in "$TLS_FIXTURES/server.csr" \
  -CA "$TLS_FIXTURES/ca-a.crt" \
  -CAkey "$TLS_FIXTURES/ca-a.key" \
  -CAcreateserial \
  -out "$TLS_FIXTURES/server.crt" \
  -days 1 -sha256 \
  -extfile "$TLS_FIXTURES/server.ext"

openssl pkcs12 -export \
  -inkey "$TLS_FIXTURES/server.key" \
  -in "$TLS_FIXTURES/server.crt" \
  -certfile "$TLS_FIXTURES/ca-a.crt" \
  -out "$TLS_FIXTURES/server.p12" \
  -passout pass:changeit

openssl req -x509 -newkey rsa:2048 -nodes \
  -keyout "$TLS_FIXTURES/ca-b.key" \
  -out "$TLS_FIXTURES/ca-b.crt" \
  -days 2 -sha256 \
  -subj "/CN=SCK Test CA B" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"
~~~

The `changeit` password here is only for a disposable test keystore. Generate fresh fixtures per job so the positive case does not expire unexpectedly.

For the wrong-SAN case, issue another certificate with `subjectAltName=DNS:wrong.test` while keeping CA A and valid dates. For expired/not-yet-valid cases, use a certificate-issuing tool that lets you set `notBefore/notAfter` explicitly, such as `openssl ca` mode or a certificate library in the test harness. Inspect those fields before running; `-days 1` above does not produce an expired certificate.

### 9.3. Running the Wrong-CA Test Against a Real HTTPS Server

The example below starts a local HTTPS server using [JDK HttpsServer](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpsServer.html), loads the keystore created above, and counts HTTP requests reaching the handler. The client trusting CA B must fail before the handler sees a request.

Setup:

- `TLS_SERVER_P12` points to `server.p12`.
- `TLS_GOOD_CA_FILE` points to `ca-a.crt`.
- `TLS_BAD_CA_FILE` points to `ca-b.crt`.
- Server key files are used exclusively by this test class.

~~~java
import com.sun.net.httpserver.HttpsConfigurator;
import com.sun.net.httpserver.HttpsServer;
import org.junit.jupiter.api.Test;

import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLHandshakeException;
import java.io.InputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class KubernetesTlsIT {

    @Test
    void unknownCaIsRejectedBeforeHttpHandler() throws Exception {
        char[] password = "changeit".toCharArray();
        KeyStore keys = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(
                Path.of(KubernetesAccessIT.env("TLS_SERVER_P12")))) {
            keys.load(in, password);
        }

        KeyManagerFactory kmf = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        kmf.init(keys, password);
        SSLContext serverTls = SSLContext.getInstance("TLS");
        serverTls.init(kmf.getKeyManagers(), null, null);

        AtomicInteger handled = new AtomicInteger();
        HttpsServer server = HttpsServer.create(
                new InetSocketAddress("localhost", 0), 0);
        server.setHttpsConfigurator(new HttpsConfigurator(serverTls));
        server.createContext("/probe", exchange -> {
            handled.incrementAndGet();
            try {
                exchange.sendResponseHeaders(200, -1);
            } finally {
                exchange.close();
            }
        });

        server.start();
        try {
            URI uri = URI.create("https://localhost:"
                    + server.getAddress().getPort() + "/probe");
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(5))
                    .GET()
                    .build();

            HttpClient good = KubernetesAccessIT.client(
                    Path.of(KubernetesAccessIT.env("TLS_GOOD_CA_FILE")));
            assertEquals(200, good.send(
                    request, HttpResponse.BodyHandlers.discarding()).statusCode());
            assertEquals(1, handled.get());

            HttpClient bad = KubernetesAccessIT.client(
                    Path.of(KubernetesAccessIT.env("TLS_BAD_CA_FILE")));
            assertThrows(SSLHandshakeException.class, () ->
                    bad.send(request, HttpResponse.BodyHandlers.discarding()));

            // Only the positive-case request was handled.
            assertEquals(1, handled.get());
        } finally {
            server.stop(0);
        }
    }
}
~~~

For projects using Java modules, the test needs read access to `jdk.httpserver`. Feed expired and wrong-SAN fixtures into the same harness by swapping the server keystore while keeping the matching trusted CA.

In the direct JDK client test above, `SSLHandshakeException` is a specific expectation. When running via Fabric8, Kubernetes Java Client, or Spring, the exception may be wrapped; inspect the cause chain and classify it as a TLS error. Never write `assertThrows(Exception.class, ...)`, as that also passes on missing fixture files, wrong keystore passwords, or DNS failures. Exception semantics are described in [JDK SSLHandshakeException](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/SSLHandshakeException.html).

The handler not receiving a request does not mean zero network traffic occurred: the TLS handshake still exchanges messages. This assertion only proves no HTTP request reached the handler after the rejected TLS connection.

### 9.4. Forbid Shortcuts That Defeat the Test

Never use `curl -k`, `insecure-skip-tls-verify`, a trust-all `X509TrustManager`, or disabled hostname verification in the client configuration under test.

Never fall back to HTTP when HTTPS fails. Never swap in the good CA to “fix” the wrong-CA test before verifying the rejection condition. Run the recovery case with the valid CA/certificate afterward and confirm requests succeed.

A TLS-terminating fault-injection proxy can be useful, yet in that setup the client verifies the proxy's certificate. Report evidence strictly for that connection segment; never claim you verified the API server's certificate directly.

## 10. Connecting Fixtures to the Spring Cloud Kubernetes Application

### 10.1. Testing Required ConfigMap at Startup

Illustrative configuration for the integration profile:

~~~yaml
spring:
  application:
    name: catalog-service
  cloud:
    kubernetes:
      config:
        enabled: true
        name: catalog-service
        namespace: sck-auth-it
        fail-fast: true
        retry:
          enabled: false
~~~

Replace `namespace` with the run's dynamic namespace via your test config mechanism. This snippet only illustrates the failure policy for ConfigMap loading; your project must still activate Kubernetes Config Data or bootstrap matching your selected version.

`spring.cloud.kubernetes.config.fail-fast=true` requires startup to fail when loading the ConfigMap via the API fails. Disabling retry on startup cases clarifies timing and attempt counts. When testing retry, explicitly enable the mechanism and version-appropriate dependencies, then assert total attempts and time budget. See [Using a ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

Perform three independent runs:

1. **Positive case:** Pod uses `sck-reader` and valid CA; app starts and reads `baseline-v1`.
2. **Missing-permission case:** same image and config sources, Pod uses `sck-no-access`; app fails to reach serving state within deadline with a `403` root cause.
3. **Expired-token or wrong-CA case:** configure the right client to use the explicit fixture; app fails with the corresponding `401` or TLS cause.

How token/CA fixtures are passed to the client depends on the backend. Use configuration APIs or injection hooks supported by that exact client while disabling fallback credential sources in tests. Do not assume one token property works identically across every starter.

Never turn on `optional` for a required config source just to get the context to start. Never accept “Spring context started” as the sole result: the positive case must prove the marker came **from Kubernetes**, not from `application-test.yml` or a same-named environment variable.

### 10.2. Testing Discovery, LoadBalancer, and Watch While Running

Prepare two ConfigMap versions, `baseline-v1` and `after-recovery-v2`, plus a test service with known instances. After baseline:

1. Induce the failure on the workload that actually calls the Kubernetes API.
2. Force a fresh read or reopen the watch; avoid results served purely from cache.
3. Observe the exact error, sync state, and business request behavior.
4. Restore the exact cause: missing permissions, fresh credentials, or valid CA/cert.
5. Update test data and confirm the app receives **the new value**, rather than continuing to return a cached value.
6. With LoadBalancer, verify both the selected instance and actual requests reaching that backend.

If the app uses discovery via DiscoveryServer, RBAC errors usually need to target DiscoveryServer's ServiceAccount. If using a standalone Configuration Watcher, modify the watcher's RBAC and observe the entire watcher → app path; changing the app's ServiceAccount may not affect watch at all.

If an old connection stays open or cache TTL remains valid, you cannot yet conclude new permissions took effect. Allow bounded convergence time and trigger fresh requests to verify. For watch events, distinguish opening the watch failing with `403` from in-stream errors or connections closing after opening successfully.

### 10.3. Readiness and Liveness

Losing Kubernetes API read access does not automatically mean the process is hung. Under the application's contract:

- **Startup:** app finishes initialization only when required config is loaded.
- **Readiness:** reflects ability to serve safely with existing data within the set data-age limit.
- **Liveness:** reflects process liveliness per design; do not tie every external dependency failure to liveness and trigger crash loops.
- **Recovery:** once the error is fixed, confirm data and readiness return to healthy state without widening permissions.

For startup fail-fast cases, Kubernetes may restart the Pod. Assertions need an overall deadline and should capture exit reasons/scrubbed logs rather than waiting for a huge rollout timeout to discover the test failed.

## 11. Retries, Logs, and Test Evidence

### 11.1. Verifying Retry Behavior by Cause

| Cause | What to Confirm |
| --- | --- |
| `403` from missing RBAC | Does not spin up a tight request loop; bad permissions are never “fixed” by escalating to `cluster-admin` |
| `401` from stale token | Does not retry endlessly with the exact same token; continues only via supported, bounded refresh |
| Bad CA/SAN/expired cert | Never falls back to disabling TLS verification |
| Transient network error | Retries/backoffs per policy, still bounded by per-attempt timeout and total deadline |

If maximum attempts is `N`, per-request timeout is `T`, and wait intervals are `b1 ... b(N-1)`, the baseline budget to account for is:

~~~text
N × T + sum of wait intervals + startup/scheduling overhead
~~~

Never set a test deadline equal to a single request timeout when the client performs multiple retries. Count requests at the mock server or via test-environment observability; never infer retry counts solely from log lines.

### 11.2. Data Permitted in Test Output

Useful output includes case name, test namespace, ServiceAccount, resource kind, verb, failure layer, attempt count, elapsed time, and recovery status. For HTTP errors, log filtered status codes and reasons.

Never log:

- `Authorization` headers, raw JWTs, or kubeconfig contents.
- Secret values, private keys, or full response bodies containing config.
- Full client config objects if `toString()` can expose tokens or passwords.

In tests, inspect captured log/trace output itself to catch leaked tokens or sample Secret values. Metric labels should have low cardinality, such as `authn`, `authz`, `tls`, `network`; avoid using JWTs, dynamic URIs, or full exception messages as labels.

API audit logs are only supplementary evidence if the test cluster permits access. Client-rejected TLS cases may never produce an HTTP request to the API server, so do not require resource audit events for every TLS error.

## 12. Pipeline Organization and Resource Cleanup

| Group | Suitable Execution Place | Primary Evidence |
| --- | --- | --- |
| Error classification, retry, log masking | On every code change | Bounded application logic with zero credential leaks |
| RBAC `403` and positive `200` | Integration job with test cluster | Real permissions and target credentials |
| Wrong CA, wrong SAN, expired cert | Integration job with HTTPS harness | TLS genuinely rejects invalid conditions |
| Real-time JWT expiration | Long job keeping same cluster throughout | Previously valid token rejected after `exp` |
| Projected token rotation and reconnect | Dedicated lifecycle job | Long-lived process continues operating with new token |
| Discovery/watcher/LoadBalancer recovery | Application integration job | New data reaches business behavior |

Each job gets its own namespace, fixture directory, and HTTPS port. Never share one RoleBinding and let parallel tests revoke each other's permissions. When upgrading Kubernetes client versions or changing config loading paths, re-run credential, watch, and TLS suites.

`finally` blocks or CI cleanup steps must delete only the run's created namespace, token fixtures, keystores, and private keys in temp directories. Verify namespace name, run-id labels, and fixture paths belong to the run before deleting; never run cluster-wide deletes or ambiguous wildcards.

If setup fails because bootstrap lacked permission to create RoleBindings, CA is missing, or the HTTPS server failed to start, mark it an **infrastructure/fixture failure**, never a passing negative test. Any case skipped due to unmet preconditions must appear clearly in the report.

## 13. Exercise and Completion Criteria

Execute in order so every negative case has a control:

1. Create a namespace and two ServiceAccounts; confirm reader reads the marker while no-access receives `403`.
2. Restrict a dedicated fixture Role to `get` only, then verify list requests are denied.
3. Issue a short-lived token, record the `200` baseline, wait past `exp`, and confirm `401`; a new token for the same ServiceAccount must receive `200`.
4. Run the HTTPS harness with the valid CA and wrong CA; the handler receives only the positive-case request.
5. Add wrong-SAN and expired-certificate cases; confirm each case mutates only one condition.
6. Run the real Spring application with a required ConfigMap and fail-fast; inspect the root cause when startup fails.
7. Induce failure while watcher or discovery is running; recover and confirm the new config/instance version is actually used.
8. Collect scrubbed logs and clean up all resources from the run.

The exercise passes when conclusions rest on separate evidence: **missing permissions are denied properly**, **genuinely expired tokens are rejected**, **TLS still verifies certificates**, and **the application recovers per contract**. Widening permissions or disabling certificate verification just to turn all tests green means the test suite has lost its purpose.
