# Integrating External Libraries That Require API Keys or Certificates

## 1. Why Does External SDK Integration Need Spring Vault?

Spring Boot applications routinely call payment, email, storage, identity, or internal services through HTTP clients or SDKs. Those libraries often require an **API key**, access token, or **client certificate + private key** pair for mutual TLS (mTLS). Storing those credentials in source code, config files packaged inside JARs, or container images increases leak risk and forces full application redeployments during rotation.

In the **SPRING_VAULT** module, `VaultTemplate`/`VaultOperations` lets Java talk to HashiCorp Vault once the workload authenticates via Kubernetes auth, AppRole, or another method and receives permissions via ACL policies. The KV secrets engine can store third-party API keys; the PKI secrets engine can issue client certificates when the recipient trusts your organization's CA. Tokens/leases, Transit encryption, wrapping, observability, and integration testing all shape credential operations.

A practical design must answer four questions: **where do credentials come from**, **who may read or issue them**, **how does the external library consume them**, and **when credentials rotate, does the running client actually use the new value**.

After this lesson, you will be able to:

- Choose KV v2, PKI, or vendor token flows suited to the authentication protocol.
- Read API keys from Vault with Spring Vault and attach them to `WebClient` or an SDK.
- Build an `SSLContext` so an HTTP client presents a client certificate for mTLS.
- Distinguish keystores/truststores and Vault-signed certificates vs. vendor-accepted certificates.
- Design rotation/refresh, authorization, error handling, and integration tests.

Examples use `api.vendor.example` and `client.orders.example.test` as illustrative domain names. Real header names and authentication protocols must follow your vendor's documentation.

## 2. Choosing the Right Credential Source

| Credential type | Source | What the recipient expects | Lifecycle management |
| --- | --- | --- | --- |
| Static vendor-issued API key | Vault KV v2 | API key string placed in header or SDK config. | Rotate key at vendor, write new version to KV, reload client. |
| Short-lived OAuth access token | Vendor token endpoint/SDK, optionally bootstrapped via Vault credential | Access token and expiration timestamp. | Refresh per vendor protocol; do not treat KV as an automatic token issuer. |
| Dynamic credential for a Vault-supported system | Matching secrets engine (e.g., Database/cloud credentials) | Credential and lease metadata. | Track TTL, renew/revoke, and update connections/clients. |
| Client certificate issued by org CA | Vault PKI `pki_int/issue/vendor-client` or CSR signing | X.509 certificate, chain, private key or key handle. | Reissue before expiry and update TLS client. |
| Vendor-issued client certificate | Keystore/HSM or controlled secret store | Keypair/cert accepted by vendor. | Follow vendor's CA/workflow; optionally store PEM/PKCS#12 in KV if policy allows. |
| CA certificate to trust external server | Truststore from authenticated, trusted CA distribution | Root/intermediate CA to verify TLS server. | Track CA changes and hostnames; never disable TLS validation. |

**Key condition:** Vault PKI does not force an arbitrary vendor to trust certificates Vault signs. If a vendor requires certificates from their own CA or a registered public CA, you must supply a certificate chain they accept. Choose Vault PKI for client certificates only when mutual trust with Vault's CA has been established.

Credentials used to **log into Vault** are also distinct from credentials used to **call a vendor**. Tokens obtained from workload authentication are for Vault, not substitutes for vendor API keys unless the vendor explicitly supports that protocol.

## 3. Integration Flow from Vault to the Library

~~~mermaid
flowchart LR
 A["Java workload identity"] --> B["Vault auth/session"]
 B --> C["VaultOperations"]
 C --> D["KV v2 API key"]
 C --> E["PKI client certificate"]
 D --> F["Credential provider/cache"]
 E --> G["KeyStore + SSLContext"]
 F --> H["HTTP client / Vendor SDK"]
 G --> H
 H --> I["Third-party API"]
 J["Rotation coordinator"] --> C
 J --> F
 J --> G
~~~

These roles can live in a small set of classes as long as responsibilities stay separated:

1. **Vault credential source** only reads secrets or requests certificates on authorized mounts/roles.
2. **Provider/cache** holds current credentials in memory and enforces cache age and readiness state.
3. **SDK adapter/HTTP client** injects the key into outbound requests or supplies the SSL context for TLS.
4. **Rotation coordinator** installs new credentials into the adapter, verifies connectivity, and retires old ones.
5. **Monitoring** records health, version, and expiration—never plaintext keys or private keys.

Many SDKs copy an API key or `SSLContext` once at construction time. Therefore, **reading a new secret from Vault does not automatically mean the SDK is using it**. Your rotation workflow must verify that switchover.

## 4. Scenario A: API Keys in KV v2

Assume operations enabled KV version 2 at mount `secret/` and stored the secret at logical path `integrations/vendor-a`:

~~~json
{
  "api_key": "<TEST_OR_PLACEHOLDER_ONLY>",
  "account": "orders-staging"
}
~~~

This is an illustrative schema; never place real keys in docs, Git, or shell commands saved in history. The KV v2 HTTP API reads via `GET /v1/secret/data/integrations/vendor-a`, while Spring Vault's `VaultKeyValueOperations` takes the relative path `integrations/vendor-a` and adds the KV v2 prefix automatically.

### 4.1. Least-Privilege Policy and Workload Permissions

The service token needs permission to read only this single secret:

~~~hcl
# orders-vendor-a.hcl — policy provisioned by operations
path "secret/data/integrations/vendor-a" {
  capabilities = ["read"]
}
~~~

For KV v2, the ACL path must include `data/`. Do not grant `list` across the whole mount, write/delete on API keys, or read access to other vendors' keys unless genuinely needed. The admin role updating keys uses a separate token and policy. The workload authenticates to Vault via an organization-approved auth method—never embed a root token in code.

**KV v2 versions data, but does not rotate keys at the vendor.** When updating a value in Vault, any SDK built with the old key still requires a refresh mechanism. Static KV keys do not automatically carry dynamic leases that Spring Vault renews like database credentials.

### 4.2. Reading and Caching Keys with Spring Vault

The Java example below uses Spring Vault and Spring Scheduling with a `VaultOperations` bean already configured with Vault URL, TLS, and workload authentication. Specify `KV_2` explicitly to avoid mount-version mismatches.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.beans.factory.InitializingBean;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Component
public final class VendorApiKeyProvider implements InitializingBean {

    private static final Duration MAX_CACHE_AGE = Duration.ofMinutes(10);

    private final VaultKeyValueOperations kv;
    private final AtomicReference<Snapshot> current = new AtomicReference<>();

    private record Snapshot(String key, Instant loadedAt) {}

    public VendorApiKeyProvider(VaultOperations vaultOperations) {
        this.kv = vaultOperations.opsForKeyValue(
                "secret", KeyValueBackend.KV_2);
    }

    @Override
    public void afterPropertiesSet() {
        reload(); // Fail fast if required key is unavailable at startup.
    }

    // Requires @EnableScheduling on the Spring application.
    @Scheduled(fixedDelayString =
            "${app.vendor.key-refresh-ms:300000}")
    public void reload() {
        VaultResponse response = kv.get("integrations/vendor-a");
        Map<String, Object> data =
                response == null ? null : response.getData();

        if (data == null
                || !(data.get("api_key") instanceof String key)
                || key.isBlank()) {
            throw new IllegalStateException(
                    "API key is missing or KV schema is invalid");
        }

        current.set(new Snapshot(key, Instant.now()));
    }

    public String currentKey() {
        Snapshot state = current.get();
        if (state == null
                || state.loadedAt().isBefore(
                        Instant.now().minus(MAX_CACHE_AGE))) {
            throw new IllegalStateException(
                    "API key is not ready or cache has expired");
        }
        return state.key();
    }
}
~~~

The code intentionally avoids logging the key. Spring Vault `kv.get` is **blocking**, executed during initialization/scheduling; `currentKey()` only reads memory on request threads. The 5-minute and 10-minute intervals are illustrative cache policies, not the vendor key's TTL. If Vault fails during a refresh, the previous snapshot remains usable within the allowed window before failing to avoid caching stale secrets indefinitely.

To activate scheduling, place `@EnableScheduling` on a Spring configuration class. `InitializingBean.afterPropertiesSet` causes startup to fail if the key cannot be read—appropriate for applications that cannot operate without credentials. If the service must start during brief Vault interruptions, replace that with an explicit readiness gate and retry/circuit-breaker policy rather than silently running with an empty key.

## 5. Passing API Keys into WebClient or External SDKs

### 5.1. Attaching a Header per Request

Suppose the vendor requires an `X-API-Key` header. Spring WebFlux `WebClient` example:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Service
public final class VendorProfileClient {

    private final WebClient client;
    private final VendorApiKeyProvider keyProvider;

    public VendorProfileClient(
            WebClient.Builder builder,
            VendorApiKeyProvider keyProvider) {
        this.client = builder
                .baseUrl("https://api.vendor.example")
                .build();
        this.keyProvider = keyProvider;
    }

    public Mono<String> fetchProfile() {
        return client.get()
                .uri("/v1/profile")
                .headers(headers ->
                        headers.set("X-API-Key", keyProvider.currentKey()))
                .retrieve()
                .bodyToMono(String.class);
    }
}
~~~

The header is set per request; once the provider switches to key B, subsequent requests receive B. Never perform blocking Vault calls on the WebFlux event loop, and never log request headers into logs or traces. If a vendor uses `Authorization: Bearer ...` or HMAC signing, implement the SDK's actual contract rather than assuming the header name above.

**Restrict target destinations:** control the vendor base URL; never attach credentials to requests with arbitrary absolute URLs or redirects to untrusted origins. Some clients forward headers across redirects—verify client behavior, block untrusted redirects, and keep TLS hostname verification enabled.

### 5.2. SDKs That Accept Keys via Constructors

Some SDKs read credentials once when constructing a client object and never re-read them on later calls. Pseudocode:

~~~text
keyB = credentialProvider.currentKey()
candidate = VendorSdkBuilder.apiKey(keyB).build()
candidate.safeValidationCall()
activeClientReference.set(candidate)
retireOldClientAfterInFlightRequests()
~~~

`VendorSdkBuilder` is a placeholder name, not a real library class. Production adapters must use the APIs provided by the actual vendor SDK. For SDKs supporting credential callbacks/interceptors, you can read the current snapshot per request. For immutable SDKs, build a new client, validate it first, and swap the reference atomically—never assume editing `@ConfigurationProperties` updates an already-constructed client object.

### 5.3. Handling Error Responses

- Vault `403` when reading KV: inspect role/token/namespace and `secret/data/...` policy before assuming the vendor API key is wrong.
- Vendor `401` or `403`: key/token revoked, wrong scope/tenant/IP allowlist; optionally trigger a rate-limited refresh once, then fail if still invalid.
- Vendor `429`: quota/rate limit; back off per vendor guidance rather than rotating keys needlessly.
- Vendor `5xx`/timeout: bounded retries with appropriate idempotency; payment creation requests may already have completed on the vendor side even if the client timed out.

Never retry non-idempotent requests endlessly just to "try a new key"; classify which system raised the failure first before choosing recovery logic.

## 6. Scenario B: Libraries Using mTLS Client Certificates

mTLS requires the client to hold a **client certificate + private key** and trust the vendor's server certificate. Two independent trust relationships exist:

| TLS material | Purpose | Managed by |
| --- | --- | --- |
| Client leaf certificate | Presents the Java client's identity to the vendor. | Vault PKI or vendor-approved certificate. |
| Client private key | Proves ownership of the certificate. | KeyStore/HSM/agent protected by the app. |
| Client CA chain | Allows the vendor to build a trust chain to an accepted CA. | From issuer/PKI and distributed per protocol. |
| Vendor server CA / trust anchors | Java verifies the TLS server's certificate + hostname. | Independent verification truststore, never mixed arbitrarily with client keys. |

If a vendor trusts only their own CA, a certificate issued by Vault's CA will not work even if Java builds an `SSLContext` cleanly. Only use Vault PKI to issue client certificates when the vendor trusts the corresponding CA or issuer. If the vendor issues their own keypair, store and load the keypair/keystore securely per vendor instructions; Vault PKI cannot replace that issuer.

### 6.1. PKI Permissions for Client Certificates

Assume Vault PKI mount `pki_int/` and role `vendor-client` issue certificates with common name `client.orders.example.test`, 6-hour lifetime, and Extended Key Usage for client authentication. Administrators must configure the role to constrain DNS/SANs, TTL, algorithms, and key types appropriately.

Runtime policy:

~~~hcl
path "pki_int/issue/vendor-client" {
  capabilities = ["update"]
}
~~~

`update` permits calling only this role's issue endpoint—not modifying roles, CAs, issuers, or minting certificates for arbitrary domains. If the workload generates its private key inside an HSM and submits a CSR, use `pki_int/sign/vendor-client` and a policy covering that sign endpoint.

### 6.2. Issuing a CertificateBundle with Spring Vault

~~~java
import java.time.Duration;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultPkiOperations;
import org.springframework.vault.support.CertificateBundle;
import org.springframework.vault.support.VaultCertificateRequest;

@Service
public final class VendorCertificateSource {

    private final VaultPkiOperations pki;

    public VendorCertificateSource(VaultOperations vaultOperations) {
        this.pki = vaultOperations.opsForPki("pki_int");
    }

    public CertificateBundle issueCertificate() {
        VaultCertificateRequest request =
                VaultCertificateRequest.builder()
                        .commonName("client.orders.example.test")
                        .ttl(Duration.ofHours(6))
                        .build();

        return pki.issueCertificate("vendor-client", request)
                .getRequiredData();
    }
}
~~~

`opsForPki("pki_int")` selects the **mount path**; `issueCertificate("vendor-client", request)` selects the **PKI role**. Vault returns the certificate, chain, and newly generated private key when using `issue`. This bundle is extremely sensitive: never serialize it into HTTP responses, never log it, and minimize its lifetime in memory or files.

If the private key must never leave an HSM/workload, generate the keypair and CSR locally and submit via `signCertificateRequest`; Vault returns the signed certificate without generating or returning the leaf private key. Roles and ACLs still govern which identities may sign.

### 6.3. Converting CertificateBundle to SSLContext

Many HTTP clients/SDKs accept a Java `SSLContext` or keystore/truststore. This example takes a `vendorTrustStore` supplied from **the vendor server's trusted CA** over a secure channel:

~~~java
import java.security.GeneralSecurityException;
import java.security.KeyStore;
import java.security.SecureRandom;

import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

import org.springframework.vault.support.CertificateBundle;

public final class VendorSslContextFactory {

    private VendorSslContextFactory() {}

    public static SSLContext create(
            CertificateBundle clientCertificate,
            char[] keyPassword,
            KeyStore vendorTrustStore) throws GeneralSecurityException {

        KeyStore keyStore =
                clientCertificate.createKeyStore("vendor-client", keyPassword);

        KeyManagerFactory keyManagers = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        keyManagers.init(keyStore, keyPassword);

        TrustManagerFactory trustManagers = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        trustManagers.init(vendorTrustStore);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(keyManagers.getKeyManagers(),
                trustManagers.getTrustManagers(), new SecureRandom());

        return context;
    }
}
~~~

`KeyManagerFactory` selects the private key and client certificate when the server requests mTLS. `TrustManagerFactory` verifies the server certificate against the truststore. Never put client certificates into the truststore as a shortcut to bypass server CA verification. Never use `trustAll` or disable hostname verification to work around handshake errors.

If the vendor server presents a standard public certificate chain and your application uses a controlled default JVM truststore, you can rely on default trust material instead of building a custom truststore. Still, blindly trusting an arbitrary unverified vendor CA is unsafe.

Using it with Java 11+ `HttpClient`:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import javax.net.ssl.SSLContext;

SSLContext tls = VendorSslContextFactory.create(
        certificateBundle, keyPassword, vendorTrustStore);

HttpClient client = HttpClient.newBuilder()
        .sslContext(tls)
        .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.vendor.example/v1/status"))
        .GET()
        .build();

HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());
~~~

This uses the standard Java HTTP client. If an external library uses Reactor Netty, OkHttp, Apache HttpClient, or a custom TLS transport, wire the `SSLContext`/key material into **that exact client instance**. Merely creating an `SSLContext` in the JVM does not make every SDK use it automatically.

### 6.4. Spring Boot SSL Bundles as an Integration Option

Spring Boot supports `SslBundle` for JKS/PEM, providing key/trust configuration that SDK code can consume. For example, if Vault Agent/sidecar writes PEM files to a permission-restricted filesystem path:

~~~yaml
spring:
  ssl:
    bundle:
      pem:
        vendor-client:
          keystore:
            certificate: "file:/run/secrets/vendor-client-chain.pem"
            private-key: "file:/run/secrets/vendor-client-key.pem"
          truststore:
            certificate: "file:/run/secrets/vendor-server-ca.pem"
~~~

In Java, the `SslBundles` bean provides the bundle:

~~~java
import javax.net.ssl.SSLContext;
import org.springframework.boot.ssl.SslBundle;
import org.springframework.boot.ssl.SslBundles;

// sslBundles is injected by Spring into the appropriate service.
SslBundle bundle = sslBundles.getBundle("vendor-client");
SSLContext sslContext = bundle.createSslContext();
~~~

**Reload note:** Some Spring Boot versions support `spring.ssl.bundle.pem.<name>.reload-on-update=true` when the consuming component supports reloading. Specific transports such as Tomcat/Netty web servers have built-in reload support; an SDK client constructed from `SSLContext` usually does not re-read PEM files automatically when new files appear. Verify reload capability on the actual consumer or rebuild the client.

Never place private keys in Git, JARs, or container images. When writing files, enforce ownership, filesystem permissions, atomic certificate/key pair replacement (avoiding partial writes), and cleanup.

## 7. API Key Rotation: Coordinating Two Systems

Vault KV can store a new version, yet **the vendor decides which API keys are active**. Rotation flow when the vendor supports two active keys simultaneously:

~~~mermaid
sequenceDiagram
    participant Admin as Rotation job
    participant Vendor as Vendor API
    participant Vault as Vault KV v2
    participant App as Java adapter
    Admin->>Vendor: Create key B with right scope
    Vendor-->>Admin: Key B
    Admin->>Vault: Write new KV version with key B
    App->>Vault: Refresh KV key B
    App->>Vendor: Safe test call with B
    Vendor-->>App: Success
    Admin->>Vendor: Revoke key A after cutover
    App->>App: Retire old SDK instance/secret A
~~~

Never log key B in CI artifacts or command lines. If the vendor allows only one active key at a time, schedule maintenance/cutover per vendor guidance rather than assuming overlap. With multiple replicas, confirm every replica has switched to B before revoking A. Use KV version/modified-time metadata to track rollout progress **without including the key value**.

Immutable SDKs must build a new client, validate connectivity, and swap atomically. In-flight requests on the old client must finish within defined timeouts/draining windows; never close connections before critical transactions finish.

**Caching and Vault outages:** when refresh fails while the old key is still accepted by the vendor, policy may allow retaining the cache briefly up to a maximum age. If a credential was revoked due to compromise, policy must invalidate it sooner; cache age is never permission to keep using a revoked key.

## 8. mTLS Certificate Rotation

X.509 certificates have `NotBefore` and `NotAfter` timestamps. Renewing a Vault token or lease **does not extend the expiration date of an already-issued certificate**.

Workflow:

1. Monitor `NotAfter` and the serial number of the certificate **currently used by the SDK**, not only Vault issuance logs.
2. Issue or sign a new certificate well before expiration; verify SANs, `clientAuth` EKU, issuer, and vendor-trusted chain.
3. Build a new keystore/`SSLContext` or atomically write new PEM files.
4. Test an mTLS handshake against an appropriate sandbox/health endpoint and confirm the server receives the new client certificate.
5. Shift traffic to the new client or reload a TLS component verified to support hot reload.
6. Retire the old client and revoke the old serial if required; check vendor CRL/OCSP and caching behavior.
7. Monitor handshake errors, certificate expiration, and status across all replicas.

If the certificate is replaced while the old mismatched private key remains, TLS fails. Keep the keypair and certificate chain consistent—replace them as a unit. When rotating an issuer CA, confirm the vendor has installed the new trust chain prior to cutover.

## 9. Spring Cloud Vault and Statically Configured SDKs

There are three ways to feed credentials:

| Approach | How it works | Impact on rotation |
| --- | --- | --- |
| Spring Cloud Vault injects secrets into environment/properties | `@ConfigurationProperties` or SDK builders read values at startup. | Requires verifying refresh/rebind support; old SDK objects usually need recreation. |
| Spring Vault reads at runtime via `VaultOperations` | Credential provider caches/refreshes; adapter reads snapshots or rebuilds SDK. | Can rotate keys without restart if code and SDK support it. |
| Vault Agent/CSI writes credential files | SDK reads PEM/keystore or secret files. | Requires atomic file rotation and confirmed file-watching/reload support. |

Never assume a new KV version automatically updates already-initialized Spring beans. Likewise, never assume writing a new file updates an `SSLContext` created earlier. Define how credentials are delivered and reloaded to match the SDK's lifecycle upfront.

For workloads with strong identities like Kubernetes auth or cloud workload identity, letting Spring Vault call Vault directly avoids injecting static Vault tokens into the app. When an orchestrator delivers an AppRole SecretID, response wrapping can protect handoff; the wrapped token is still a bearer credential and must be protected and unwrapped once.

## 10. Common Errors and How to Handle Them

| Symptom | Possible cause | What to verify |
| --- | --- | --- |
| Vault `403 permission denied` on KV | Workload token lacks `read` on `secret/data/integrations/vendor-a` or wrong namespace. | Policy/auth role and actual KV v2 path. |
| Vault `404` or null secret | Wrong mount, KV v1/v2 mismatch, secret missing, or deleted version. | Mount/version, logical path, secret metadata. |
| Vault timeout or TLS handshake failure | Vault endpoint/network, CA trust, token/session failure. | TLS to Vault, auth, timeouts, renewal, and safe logs. |
| Vendor HTTP `401/403` | Invalid/revoked API key, wrong scope/tenant/IP allowlist. | Key version being sent and vendor authentication settings. |
| Vendor HTTP `429` | Quota/rate limit. | `Retry-After`, backoff, and rate limiter; do not spam key rotation. |
| Java `PKIX path building failed` | Client truststore missing server CA or incomplete chain. | Server TLS chain and SDK truststore. |
| TLS `bad_certificate` / `certificate_required` | Client sent no cert, vendor doesn't trust CA, wrong EKU/chain. | Keystore, `SSLContext`, vendor-trusted issuer, SAN/EKU. |
| Hostname verification failure | URL/SNI does not match vendor server SAN. | URL, DNS, SAN; never disable hostname verification. |
| Vault issued new certificate but client sends old one | SDK cached old `SSLContext`/connection pool; reload not active. | Client certificate serial on new handshakes. |
| Some replicas still fail after rotation | Cache unrefreshed / SDK not rebuilt, or key A revoked too early. | Credential version per replica and old client state. |

Avoid logging credentials when analyzing exceptions. For payment APIs or side-effecting calls, retry only using idempotency keys per vendor docs; a client timeout does not prove the vendor didn't process the transaction.

## 11. Security and Observability

Operational principles:

- Authenticate to Vault with workload identities and scope policies to exact secret paths/PKI roles; never use root tokens at runtime.
- Separate KV read permissions from KV write permissions, and certificate issuance permissions from PKI issuer/role admin permissions.
- Protect TLS to **both Vault and the vendor** with hostname verification, CA validation, and safe redirect handling; never use `trustAll`.
- Keep API keys out of URLs, logs, APM traces, actuator/config dumps, test artifacts, stdout, and container images.
- Never write certificate bundles containing private keys, Vault tokens, wrapped SecretIDs, PKCS#12 passwords, or PEM private keys into exceptions or logs.
- Monitor credential fetch success rate, cache age, rotation counts, vendor 401/403/429 rates, TLS errors, and time remaining until `NotAfter`.
- Keep staging/production parity for Vault mounts, KV versions, PKI roles, vendor truststores, and SDK versions.

Secrets read from Vault may persist in Java memory as `String` or SDK objects. The JVM does not guarantee rapid clearing of immutable `String` values; minimize copies, heap dumps, reflection-based logging, and secret retention lifecycles. Use HSM-backed key handles when stronger private-key protection is required.

## 12. Meaningful Integration Testing

Unit tests with mocked `VaultOperations` verify mapping logic, but **do not verify Vault ACLs, KV versions, SSL handshakes, or whether the SDK actually picks up rotated credentials**.

### 12.1. API Key Tests

1. Start a test Vault with KV v2, key A, and a workload token holding read access only to the target path.
2. Verify `kv.get("integrations/vendor-a")` returns data, wrong mount/key fails cleanly, and an unauthorized token is rejected.
3. Use MockWebServer/WireMock or a vendor sandbox to verify the `X-API-Key` header, hostname/path, and TLS server verification; never log real header values.
4. Update key B in Vault, trigger refresh, and verify new requests send B; confirm immutable SDKs rebuild when required.
5. Simulate vendor 401/403/429 and timeouts; ensure retries are bounded and non-idempotent transactions are not duplicated.
6. Attempt redirecting a request to a different origin in the sandbox and verify the key is never forwarded outside the allowlist.
7. Test temporary Vault unavailability alongside expired cache to confirm readiness/fail-closed behavior per design.

### 12.2. mTLS Client Certificate Tests

1. Use a test CA/issuer and PKI role for client TLS with an `issue` policy on the workload token.
2. Issue a certificate via Spring Vault; verify SANs, `clientAuth` EKU, chain, matching private key, and validity period.
3. Build an `SSLContext` and connect to a TLS test server requiring certificates signed by the approved CA; confirm handshake success.
4. Swap in a wrong truststore CA or mismatched server hostname against SAN; connection must be rejected.
5. Issue a new certificate and swap the client/`SSLContext`; verify the client certificate serial observed on new handshakes changed.
6. Revoke `issue` permission and try issuing again; confirm 403 is handled safely without leaking private keys.
7. Check file permissions, logs/traces, and cleanup of all key material in the test environment.

To test TTL/rotation, prefer injecting a mock `Clock` for cache logic and issuing replacement certificates rather than sleeping for hours. Lab tests must never use production admin tokens, production vendor accounts, or production CAs.

## 13. Capstone Exercise

The `orders-service` application needs to call two vendors:

- **Vendor A:** requires an API key header and supports two active keys during rotation.
- **Vendor B:** requires an mTLS client certificate signed by the organization's CA, trusted by Vendor B.

Minimal workload policy design:

~~~hcl
path "secret/data/integrations/vendor-a" {
  capabilities = ["read"]
}

path "pki_int/issue/vendor-client" {
  capabilities = ["update"]
}
~~~

First, the app reads key A from KV v2 and sends HTTP requests with the expected header. Simultaneously, it uses `VaultPkiOperations` to issue a certificate from role `vendor-client`, builds a `KeyStore`/`SSLContext`, and wires it into Vendor B's client. When operations writes key B into Vault, the credential provider refreshes and new requests send B; only once all replicas use B is key A revoked at the vendor. For mTLS, issue a fresh certificate before expiry, apply it to the TLS client, and check the actual serial presented on new connections.

Acceptance checklist:

| Requirement | Evidence |
| --- | --- |
| Least-privilege ACLs | Workload only has `read` on the exact KV key and `update` on the exact PKI issue role. |
| Valid headers | Mock vendor receives headers from the currently active key. |
| Zero credential leaks | No keys, tokens, or private keys appear in logs, traces, artifacts, or actuator endpoints. |
| Mutual TLS | Java verifies server CA/hostname; vendor trusts client certificate chain. |
| API key rotation | New requests use B; old SDK instances/replicas drain before revoking A. |
| mTLS rotation | New connections present the updated certificate serial accepted by the vendor. |
| Controlled failures | Vault timeouts/expired caches, vendor 401/429, and TLS errors are properly classified. |
| Safe lab practice | Uses only test Vault, test CA, vendor sandbox, and dummy data. |

## 14. Self-Assessment Questions

1. Why can an already-initialized SDK keep sending an old API key even after Vault KV updates to a new secret version?
2. With KV v2 mount `secret/`, what segment must the ACL path include, and what path does `kv.get` accept?
3. Why shouldn't you make blocking Spring Vault calls directly on the WebFlux event loop for every HTTP request?
4. How do a Vault token and a vendor API key serve two distinct authentication systems?
5. If a vendor does not trust Vault's CA, can a Vault PKI-issued certificate be used for mTLS with that vendor?
6. How do `KeyStore` and `TrustStore` differ, and which party's key/certificate does each verify?
7. Why does creating a new `SSLContext` not automatically mean an SDK has switched to using it?
8. When a vendor returns HTTP 429, does rotating the API key solve the real problem?
9. Describe the key rotation sequence when a vendor allows keys A and B simultaneously vs. when only one key is allowed at a time.
10. What checks confirm that a new client certificate is actually being presented by the TLS client?

## References

- [Spring Vault — Secrets engines and KV operations](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html)
- [Spring Vault — VaultOperations Java API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html)
- [Spring Vault — VaultKeyValueOperations Java API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultKeyValueOperations.html)
- [Spring Vault — VaultPkiOperations Java API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultPkiOperations.html)
- [Spring Vault — CertificateBundle Java API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/CertificateBundle.html)
- [Spring Cloud Vault — Reference](https://docs.spring.io/spring-cloud-vault/reference/)
- [Spring Boot — SSL bundles and reload](https://docs.spring.io/spring-boot/reference/features/ssl.html)
- [HashiCorp Vault — KV v2 secrets engine](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2)
- [HashiCorp Vault — PKI secrets engine](https://developer.hashicorp.com/vault/docs/secrets/pki)
- [HashiCorp Vault — ACL policies](https://developer.hashicorp.com/vault/docs/concepts/policies)
