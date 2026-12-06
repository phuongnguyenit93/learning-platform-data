# VaultEndpoint and VaultEndpointProvider

In Spring Vault, a Java application needs to know **where to send requests to Vault** before it can read KV secrets, invoke Transit encryption, issue PKI certificates, or manage tokens and leases. Two components solve the connection-address problem: `VaultEndpoint` and `VaultEndpointProvider`. They belong to the **client architecture**, sitting beneath `VaultTemplate` and separated from secret contents, workload identity, and authorization policies.

`VaultEndpoint` represents **a single Vault address**. `VaultEndpointProvider` represents **how a Vault address is supplied to the client**; the address source may be static or re-selected according to an application policy. Understanding this distinction helps you avoid manual URL concatenation, misconfigured TLS, and failover designs that introduce subtle failures.

Lesson objectives:

- Identify the responsibilities of `VaultEndpoint`, `VaultEndpointProvider`, and `VaultTemplate` within a synchronous request.
- Configure a fixed endpoint for a Java application and explain when to use a stable service address.
- Understand how a provider can supply endpoints dynamically, along with the limits of switching addresses when Vault runs in HA mode.
- Distinguish server address, API path, KV mount, Vault namespace, and authentication credentials.
- Diagnose common connection/TLS/HTTP errors and design tests that do not leak tokens or secrets.

## 1. VaultEndpoint: describing Vault's address

The `org.springframework.vault.client.VaultEndpoint` class is the address configuration object that Spring Vault uses as the base for HTTP requests. Typical endpoint components include:

| Component | Example | Meaning |
|---|---|---|
| Scheme | `https` | Connection protocol to Vault; production environments require TLS |
| Host | `vault.service.internal` | DNS name or address reaching the Vault service |
| Port | `8200` | HTTP API port exposed by Vault or a proxy |
| Base path if required by deployment architecture | A prefix dictated by a reverse proxy | Configure only if the library version and infrastructure support that deployment model |

Example base address:

```text
https://vault.service.internal:8200
  ├─ scheme : https
  ├─ host   : vault.service.internal
  └─ port   : 8200
```

An endpoint is **not** a path to a specific secret. If KV v2 is mounted at `secret` and the logical secret is `payments/db`, a read request might target:

```text
https://vault.service.internal:8200/v1/secret/data/payments/db
└───────────── Vault address ────────────────┘└─ Vault API path ─────────┘
```

Where:

- `https://vault.service.internal:8200` comes from the endpoint.
- `/v1/` is the Vault API prefix managed by the client.
- `secret` is the KV engine **mount path**; `data` is the KV v2 API segment.
- `payments/db` is the logical secret name inside the engine.

`VaultTemplate` and the corresponding operation group are responsible for constructing requests. When using `opsForKeyValue("secret", KV_2)`, you pass `payments/db`; the KV v2 group handles the `data/` part. When using low-level `read(...)`, you must supply the exact API path such as `secret/data/payments/db`.

**Never put tokens, passwords, or secrets into URLs.** The endpoint address is routing information, while tokens are supplied via the authentication/session mechanism and sent to Vault in the appropriate header.

## 2. VaultEndpointProvider: contract for supplying endpoints

`org.springframework.vault.client.VaultEndpointProvider` is an interface that lets the client **obtain a `VaultEndpoint` when needed**. Key differences:

| Criterion | `VaultEndpoint` | `VaultEndpointProvider` |
|---|---|---|
| Nature | Address object | Interface for supplying an address |
| Question answered | “Where is Vault?” | “Which endpoint should the client use at request time?” |
| Typical use case | A fixed DNS/URL | An endpoint selection layer or addresses updated via a controlled mechanism |
| Contains token? | No | No |
| Executes HTTP requests? | No | No |
| Checks HA or retries automatically? | No | No; depends on implementation and additional configuration |

A provider can simply return a known endpoint. It can also reference an address updated by a trusted discovery/health-checking component. A provider's ability to supply a new address **does not mean** it probes node health, handles leader transitions, or automatically resends failed requests.

```mermaid
flowchart TB
    APP["Java application"] --> OPS["VaultOperations / VaultTemplate"]
    OPS --> EPSEL["VaultEndpointProvider"]
    EPSEL --> EP["VaultEndpoint"]
    OPS --> AUTH["SessionManager: token"]
    EP --> HTTP["HTTP client + TLS"]
    AUTH --> HTTP
    HTTP --> VAULT["Vault API + policy + secrets engine"]
```

A provider interface is useful because the routing strategy can change while `read`/`write`/`encrypt` code above it stays unchanged. Still, when the endpoint is resolved and whether updates take effect in practice must be verified against **the HTTP client configuration and Spring Vault version in use**. Do not assume that mutating a reference immediately switches existing open connections to another server.

## 3. Configuring a fixed VaultEndpoint with VaultTemplate

Most applications should start with a stable service URL, such as internal DNS or a managed load balancer. The client keeps its endpoint pointed at that address while HA and node selection remain in the infrastructure layer.

Pure Spring Vault example configuring an HTTPS endpoint and reading a token from an environment variable in a lab:

```java
import java.util.Objects;

import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTemplate;

public final class VaultClientConfig {

    public static VaultOperations createClient() {
        VaultEndpoint endpoint =
            VaultEndpoint.create("vault.service.internal", 8200);
        endpoint.setScheme("https");

        String token = Objects.requireNonNull(
            System.getenv("VAULT_TOKEN"),
            "VAULT_TOKEN is not set"
        );

        ClientAuthentication authentication =
            new TokenAuthentication(token);

        return new VaultTemplate(endpoint, authentication);
    }
}
```

Explanation:

1. `VaultEndpoint.create(host, port)` creates the address object; `setScheme("https")` makes the TLS requirement explicit.
2. `TokenAuthentication` in this example is only suitable for labs or scenarios with external token management. For workloads on Kubernetes, AppRole, or cloud platforms, production applications should pick an appropriate authentication mechanism and manage token lifecycles via configuration.
3. `VaultTemplate` is a synchronous client; every call can wait for an HTTP response, time out, or throw an exception.
4. Instantiating the client does not verify policies, Vault health, or TLS certificate validity; those are verified when connecting and sending requests.

Example reading a KV v2 secret using a configured `VaultOperations` bean:

```java
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

public final class PaymentConfigReader {
    private final VaultKeyValueOperations kv;

    public PaymentConfigReader(VaultOperations operations) {
        this.kv = operations.opsForKeyValue(
            "secret", KeyValueBackend.KV_2);
    }

    public VaultResponse readConfig() {
        return kv.get("payments/db");
    }
}
```

`PaymentConfigReader` does not need to know the host, port, or TLS settings. This layering lets you test secret-access logic independently of network configuration. Business code should also avoid mutating `VaultEndpoint` once the client is active.

When using **Spring Cloud Vault** and its auto-configuration, prefer configuring the URL and authentication via project properties and injecting the provided client. Manually constructing an extra `VaultTemplate` can accidentally create a separate auth/token flow outside central configuration.

## 4. Building an updatable VaultEndpointProvider

Suppose an administrative component has verified two endpoints belonging to **the same Vault HA cluster** and has a mechanism for selecting the serving address. The selected endpoint can be exposed through a provider. The following code illustrates updating the selected address; it **does not detect failed nodes itself**.

```java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.client.VaultEndpointProvider;

public final class SwitchingEndpointProvider
        implements VaultEndpointProvider {

    private final AtomicReference<VaultEndpoint> selected =
        new AtomicReference<>(
            VaultEndpoint.create("vault-a.internal.example", 8200)
        );

    @Override
    public VaultEndpoint getVaultEndpoint() {
        return selected.get();
    }

    public void useEndpoint(VaultEndpoint next) {
        selected.set(Objects.requireNonNull(next));
    }
}
```

Passing the provider to the client, using the constructor overload that accepts `VaultEndpointProvider` in your Spring Vault version:

```java
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

SwitchingEndpointProvider provider = new SwitchingEndpointProvider();
ClientAuthentication authentication =
    new TokenAuthentication(System.getenv("VAULT_TOKEN"));

VaultTemplate vault = new VaultTemplate(provider, authentication);

// Only a trusted discovery/health-checking component
// should decide to switch the endpoint:
provider.useEndpoint(
    VaultEndpoint.create("vault-b.internal.example", 8200)
);
```

In this example, `AtomicReference` swaps **the entire endpoint object** safely across threads. Never mutate individual host/port/scheme fields on an object that other requests may be reading concurrently. The `vault-a`/`vault-b` hosts are illustrative; real applications must ensure both belong to an authorized cluster, present valid TLS certificates for those names, and share the same token/identity system.

If the active address fails, **the provider does not automatically retry failed requests**. You need failure detection, endpoint selection, and a clear policy on which operations are safe to retry. Provider management must also align with HTTP client behavior: connection pools, DNS caching, and request creation timing can affect when an endpoint change takes effect.

## 5. Choosing between a fixed endpoint and a dynamic provider

Choose based on **Vault deployment topology**, not the number of visible nodes.

| Architecture | Usually appropriate approach | Reason |
|---|---|---|
| Single-node Vault for dev/test | Fixed `VaultEndpoint` | Simple, minimal configuration |
| HA Vault behind stable DNS/LB | Endpoint pointing to DNS/LB | Infrastructure handles node discovery and routing |
| Internal discovery controlling an endpoint list | `VaultEndpointProvider` paired with a verified selector | Allows adjusting the target address |
| Multiple independent Vault clusters | Separate client/identity configs and data boundaries | Cannot arbitrarily swap hosts across clusters like HA nodes |
| Vault behind a service mesh/reverse proxy | Endpoint pointing to the service name with matching TLS/proxy config | Avoids embedding node IP lists in services |

A single DNS/LB service can still front **multiple Vault nodes**. Thus, the application may configure only one endpoint even when backed by an HA cluster.

### Forwarding and standby behavior in Vault HA

Depending on topology and operating mode, requests to a standby node may be forwarded or redirected to the active node. Exact behavior depends on the Vault version, request type, and how proxies/HTTP clients handle them. Never treat sending requests randomly across nodes as equivalent to a complete HA strategy.

Evaluate:

- **Redirects carrying tokens:** do the client and proxy properly handle HTTPS redirects, target hosts, authentication headers, and HTTP semantics?
- **Failover:** does the old address still accept traffic during leadership changes, and how are transient errors surfaced?
- **Operations with side effects:** if a write/issue request reached Vault before the client timed out, retrying against another node may create duplicate results.
- **Consistency:** if the application performs a read immediately after a write in a topology with replication or multi-node routing, consistency guarantees must be verified against the real topology.

**Safety note:** never switch to a different Vault cluster just because hostnames look similar or return HTTP responses. Tokens may be invalid on another cluster, and policies, Transit keys, PKI CAs, and KV data may also differ.

## 6. Endpoint, namespace, mount, auth, and TLS are separate layers

A common configuration mistake is cramming everything into a single URL or assuming changing the endpoint will fix authentication errors. Keep these layers distinct:

```mermaid
flowchart TB
    C["Vault client"]
    E["Endpoint: https://vault.service.internal:8200"]
    N["Namespace / access scope if using Vault Enterprise"]
    A["Authentication + SessionManager: token"]
    P["API path: secret/data/payments/db"]
    T["TLS: server certificate + trust configuration"]
    C --> E
    C --> N
    C --> A
    C --> P
    C --> T
    E --> R["HTTP request to Vault"]
    N --> R
    A --> R
    P --> R
    T --> R
```

| Concept | Where it is configured | When misconfigured |
|---|---|---|
| Endpoint | `VaultEndpoint` or provider | Server unreachable, wrong DNS/port/route, connection failures |
| TLS trust/hostname verification | HTTP client and TLS context | TLS handshake or certificate verification failure |
| Authentication/session | `ClientAuthentication`, `SessionManager` | Login errors, expired tokens, or rejected requests |
| Vault Enterprise namespace | Corresponding client/request config, usually namespace headers | Request hits the wrong scope/path even with the right host |
| Mount + secrets engine path | `opsFor...` or `read/write` API path | `404` or hitting the wrong KV v1/v2 endpoint |
| Vault policy | Vault server attached to token/identity | `403` even when TCP/TLS and endpoint are correct |

**DNS names and TLS certificates:** if the client connects to `vault.service.internal`, the server certificate must be valid for the name the client uses. Never resolve hostname errors by disabling TLS verification. When connecting via IP, proxy, or load balancer, configure server names and trust stores to match the topology.

**Token lifecycle:** `VaultEndpointProvider` does not issue tokens, renew tokens, or manage leases. That belongs to the appropriate authentication/session and lease lifecycle components. For instance, dynamic database credentials with TTL and `lease_id` still require tracking even when the HA endpoint is chosen properly.

**Engine-specific APIs:** KV, Transit, and PKI operations share the same transport. Switching endpoints does not change Transit keys, PKI roles, policies, or the response shapes services expect.

## 7. Synchronous contract and recovery strategy when endpoints fail

Because `VaultTemplate` executes synchronously, connection attempts and response wait times consume the calling Java thread. When an endpoint becomes unavailable, a safe strategy includes:

1. **Bounded timeouts:** set connect and read/response timeouts on the HTTP client used by Spring Vault. If a request exceeds the allowed duration, release resources and surface an appropriate error.
2. **Concurrency limits:** prevent a Vault slowdown from exhausting all application threads.
3. **Retry classification:** apply bounded retries only for transient errors and appropriate operations. Use backoff/jitter where needed to avoid thundering herds onto a new node.
4. **Preserve root errors:** record status codes, operation names, latency, and correlation/request IDs when available; never log tokens or secret data.
5. **No arbitrary cluster switching:** switch endpoints only within a verified set sharing the same trust boundary and required data.

| Scenario | Possible cause | Appropriate response |
|---|---|---|
| DNS resolution failure or connection refused | Wrong host/port, network or proxy failure | Check endpoint/DNS/route; apply explicit timeouts |
| TLS handshake/hostname verification failed | CA trust or hostname mismatch | Fix certificates/trust and proxy config; keep TLS checks enabled |
| HTTP `403` | Wrong token/policy/namespace | Inspect identity, policy, and path; switching endpoints usually will not help |
| HTTP `404` | Wrong mount/path/API version | Check KV v1/v2, `data/` prefix, and namespace |
| HTTP `429`, `5xx`, or timeout | Overload, failover, transient outage | Controlled retry if semantics allow; monitor frequency |
| Write request timed out after sending | Outcome on Vault is indeterminate | Verify state / design idempotency before replaying |
| Standby node/redirect | Route/LB/HA topology mismatch | Verify HA mode and how the HTTP client follows redirects |

### Why retries must respect engine semantics

Reading a KV secret can usually be retried when a transient connection failure occurs. However, **PKI certificate issuance**, **token creation**, **dynamic credential issuance**, or other operations with side effects may already have succeeded on the server even though the client never received the response. Blindly retrying against another endpoint can create extra certificates, tokens, or leases. For KV v2 writes that must guard against concurrent updates, consider **CAS/versioning** rather than relying on a seemingly atomic `read → write` sequence.

## 8. Configuration in Spring Boot applications

With Spring Cloud Vault auto-configuration, applications typically configure Vault's address via properties rather than instantiating `VaultTemplate` manually. Example routing through a stable DNS name:

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.service.internal:8200
```

This covers only **the address portion**. Authentication, trust store/certificates, namespace (if applicable), timeouts, and secrets backend settings still need to be configured for your Spring Cloud Vault version and deployment environment. Never place real tokens into configuration files committed to git.

When using standalone Spring Vault, register a `VaultOperations` bean built from `VaultEndpoint`/`VaultEndpointProvider` and your chosen authentication mechanism, and let business adapters inject the interface. When auto-configuration is enabled, avoid creating competing beans unintentionally.

Example layer structure:

```text
Application services
    ├── PaymentSecrets       → VaultKeyValueOperations
    ├── PersonalDataCipher   → VaultTransitOperations
    └── CertificateIssuer    → VaultPkiOperations
                 │
           VaultOperations
                 │
           VaultTemplate
       ┌─────────┴──────────┐
       │                    │
VaultEndpointProvider   SessionManager
       │                    │
  VaultEndpoint          Vault token
       └─────────┬──────────┘
               HTTP / TLS
                   │
             HashiCorp Vault
```

A custom `VaultEndpointProvider` does not need to exist in application code if DNS/LB already resolves Vault nodes cleanly. Keeping topology simple avoids building a redundant failover layer alongside infrastructure.

## 9. Testing VaultEndpoint and VaultEndpointProvider

Testing aims beyond checking that `getVaultEndpoint()` returns the expected host. You need to prove that **the client routes properly, enforces TLS, and preserves error boundaries**.

### 9.1. Unit testing the provider

For `SwitchingEndpointProvider` above, verify the initial value and an update:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.vault.client.VaultEndpoint;

class SwitchingEndpointProviderTest {

    @Test
    void returnsCurrentEndpoint() {
        SwitchingEndpointProvider provider =
            new SwitchingEndpointProvider();

        assertEquals("vault-a.internal.example",
            provider.getVaultEndpoint().getHost());

        VaultEndpoint next =
            VaultEndpoint.create("vault-b.internal.example", 8200);
        provider.useEndpoint(next);

        assertEquals("vault-b.internal.example",
            provider.getVaultEndpoint().getHost());
    }
}
```

This test verifies that the provider returns and updates the selected address without needing a real Vault instance. It does **not** prove that the HTTP client retries automatically or that the new node is ready to serve traffic.

### 9.2. Integration and failure-mode testing

Using a dev/test Vault or proxy test harness, walk through this sequence:

1. **Successful connection:** point the endpoint at test Vault with valid TLS/auth; read a non-sensitive KV v2 secret.
2. **Invalid DNS/port:** confirm connection errors return within configured timeouts rather than hanging indefinitely.
3. **Invalid CA/hostname:** confirm the client rejects TLS; do not disable certificate checks to force the test to pass.
4. **Valid endpoint with wrong policy:** a token missing `read` permission yields an access error; business code must not turn it into “secret does not exist”.
5. **Wrong mount path:** same valid endpoint, reading `secret/data/...` with the wrong mount/engine; verify how `404` or missing data is detected.
6. **Endpoint switch:** update the provider to another endpoint in the same test environment and confirm new requests target the updated destination per how the HTTP client uses the provider.
7. **Failover mid-write:** induce a timeout during a write step and verify the application does not retry infinitely and handles the indeterminate state.

For every scenario, record latency, root error, retry count, and recovery behavior. Log only the operation, allowed routing info, and correlation IDs; never log `X-Vault-Token`, passwords, Transit plaintext, or PKI private keys.

## 10. Practice exercise: choosing an endpoint for a workload

**Scenario:** a Java order-processing service runs in Kubernetes. HA Vault is exposed via DNS `vault.service.internal:8200`. The service needs to read KV v2 `secret/data/orders/db`, encrypt fields via Transit, and obtain PKI certificates for internal connections.

**Step 1 — Decide the routing approach.** When managed DNS fronts HA Vault, use a single HTTPS endpoint pointing to that DNS name. Do not write a provider that flips between two IPs just because Vault has two nodes.

**Step 2 — Authentication and permissions.** Use Kubernetes-appropriate workload authentication; verify policies allow only required paths, such as `read` on `secret/data/orders/db`, `update` on `transit/encrypt/order-fields`, and `update` on the PKI issue role. The endpoint does not govern these permissions.

**Step 3 — Select APIs.** Inject `VaultOperations` into three adapters: `OrdersSecretRepository` using `opsForKeyValue("secret", KV_2)`, `OrderEncryptor` using `opsForTransit()`, and a certificate adapter using `opsForPki(...)` for the mount. Keep host and port out of individual adapters.

**Step 4 — Test failures.** Simulate unresolvable Vault DNS, an invalid TLS certificate, and an under-privileged token. Confirm each scenario produces a distinct error category and logs contain no sensitive data.

**Step 5 — If a dynamic provider is truly needed.** Add `VaultEndpointProvider` only with a trusted discovery source restricted to the same cluster and after verifying HTTP client behavior. Define retry rules, failure observability, and test endpoint switching before production rollout.

### Self-check questions

1. How do `VaultEndpoint` and `VaultEndpointProvider` differ if both ultimately yield a URL?
2. Why does changing the Vault host not fix a `403` error or an incorrect KV v2 path?
3. When a PKI issue call times out right as Vault switches active nodes, what is the risk of immediately retrying on the new endpoint?
4. Why is a stable DNS/LB setup often simpler and safer than a custom provider picking among nodes?
5. If using Vault Enterprise namespaces, what must you inspect beyond scheme/host/port?

**Key takeaway:** `VaultEndpoint` defines *the address*, `VaultEndpointProvider` defines *how the address is obtained*, and `VaultTemplate` combines the endpoint with authentication and an HTTP client to call Vault. Together with policies, TLS, token/lease lifecycles, and engine semantics, these three pieces form a reliable Spring Vault client.
