# Namespace Headers and Request Scoping

## 1. What Problem Do Namespaces Solve?

A Java application using **Spring Vault** can access HashiCorp Vault via `VaultTemplate` to perform workload login, read KV secrets, use Transit encryption, issue PKI certificates, or manage tokens and leases. In organizations with multiple teams, projects, or environments, a single Vault cluster may need isolated spaces for each group's configuration and secrets.

A **Vault namespace** is a multi-tenant isolation feature of **Vault Enterprise** and managed Vault offerings that support namespaces (such as HCP Vault Dedicated). Each namespace can have its own secrets engines, auth methods, policies, tokens, and identities. It is a **logical space inside Vault**, not an HTTP host or a directory on the machine running Java.

Example system with two namespaces:

```text
Vault cluster: https://vault.example.internal:8200
└── root namespace
    └── engineering/
        ├── payments/
        │   ├── auth/kubernetes/
        │   └── secret/             (KV v2 mount)
        └── catalog/
            ├── auth/kubernetes/
            └── secret/             (KV v2 mount)
```

Both applications can call the **same host and the same relative path** `secret/data/app/config`, yet the result depends on the **target namespace of the request**. Secrets inside `engineering/payments` do not automatically become secrets of `engineering/catalog`.

> **Feature scope:** Namespaces in this sense are not a standard Vault Community feature. If you are running Community Edition, do not add `X-Vault-Namespace` expecting Vault to create a new namespace or isolate tenants; check your edition and deployment model first.

## 2. What Is `X-Vault-Namespace`?

The Vault HTTP API allows specifying the target namespace via an HTTP request header:

```http
GET /v1/secret/data/app/config HTTP/1.1
Host: vault.example.internal:8200
X-Vault-Namespace: engineering/payments
X-Vault-Token: <valid-token>
```

This HTTP example illustrates the structure; it is **not** advice to place real tokens in documentation. The `X-Vault-Namespace` header selects the **routing scope** of the call; the `X-Vault-Token` header supplies the **credential** Vault evaluates against policies.

| Request Component | Example | Question Answered |
| --- | --- | --- |
| Scheme, host, port | `https://vault.example.internal:8200` | Which network endpoint does Java connect to, and which host is verified via TLS? |
| Namespace header | `X-Vault-Namespace: engineering/payments` | Inside which Vault logical space is the call interpreted? |
| API path | `/v1/secret/data/app/config` | Which action, mount, and path inside that namespace are targeted? |
| Token header | `X-Vault-Token: ...` | Which credential does the workload present for Vault policy checks? |

**Never** use `X-Vault-Namespace` in place of a token or policy. The header only changes the **request execution context**; it does not prove workload identity or grant permission to read secrets.

### 2.1. The Header Applies Per HTTP Request

Each request carries its own headers and path. Vault **does not remember the namespace of the previous request** and implicitly apply it to the next just because both requests reuse the same TCP/TLS connection.

```text
Reused HTTP connection
  ├── GET /v1/secret/data/app/config
  │     X-Vault-Namespace: engineering/payments
  │     └── processed in the payments namespace
  │
  └── GET /v1/secret/data/app/config
        X-Vault-Namespace: engineering/catalog
        └── processed in the catalog namespace
```

If an HTTP client configures a **default namespace**, the client attaches this header to requests within that configuration scope; that is **client-side behavior**, not a “logged into a namespace” state stored on the network connection.

## 3. How Does the Namespace Header Combine with the API Path?

Vault can resolve the namespace from the **header**, from the **prefix of the API path**, or by combining both according to namespace routing rules.

Suppose the `engineering/payments` namespace contains a KV v2 mount named `secret` and a key `app/config`. All of these representations target the same logical scope when authorized:

| Namespace Header | Path After `/v1/` | Interpretation |
| --- | --- | --- |
| `engineering/payments/` | `secret/data/app/config` | Header specifies the full namespace; path is relative inside it. |
| `engineering/` | `payments/secret/data/app/config` | Header locates the parent namespace; path continues into the child namespace. |
| Omitted | `engineering/payments/secret/data/app/config` | Path carries the full namespace prefix. |

In Spring Vault applications, **the clearest and least error-prone approach** is setting the full namespace via header and then using the relative path `secret/data/app/config` or corresponding operations APIs. Sending both the full header **and** repeating `engineering/payments` in the path can aim the call at the wrong path.

```text
Consistent, correct:
  header: engineering/payments
  path:   secret/data/app/config

Unintended, easily duplicated:
  header: engineering/payments
  path:   engineering/payments/secret/data/app/config
```

**Distinguish three kinds of “paths”:**

- `engineering/payments`: **namespace path**, selecting the tenant space.
- `secret`: **secrets engine mount** inside the namespace.
- `data/app/config`: **KV v2 API path** and key; KV v1 does not insert `data/` in this way.

Also, `/v1` is the **Vault HTTP API version prefix**, not a namespace. Never put `/v1` into `X-Vault-Namespace`.

### 3.1. Root Namespace and Relative Paths

Vault has a **root namespace** as its top-level space. On standard Vault endpoints without listener chrooting, requests **without a namespace** execute in the default routing context starting from root. **Do not** assume the string `root` is a valid child namespace to pass automatically in the header.

Some Enterprise deployments configure a **chroot namespace on a listener**, or managed services expose a tenant root namespace (such as `admin` in certain HCP environments). In those setups, client-visible namespace paths may be resolved relative to a different logical root. Verify your cluster's endpoint/namespace contract before copying examples written for self-managed Vault Enterprise.

## 4. Which Calls Are Affected by Namespaces?

Because `X-Vault-Namespace` applies **per HTTP request**, review every call path Spring Vault makes, not only KV reads.

| Call Group | Example Path (Relative to Namespace) | Points to Watch |
| --- | --- | --- |
| Kubernetes auth login | `POST /v1/auth/kubernetes/login` | The `kubernetes` auth mount must exist in the target namespace or be validly routed. |
| AppRole login | `POST /v1/auth/approle/login` | Role and mount path are evaluated in that namespace context. |
| KV v2 read | `GET /v1/secret/data/app/config` | `secret` mount and key belong to the selected namespace. |
| Transit encrypt | `POST /v1/transit/encrypt/app-key` | Transit mount and key are scoped to the namespace. |
| PKI issue | `POST /v1/pki/issue/app-role` | PKI mount and role must exist, and the token must have required capabilities. |
| Token lookup/renew | `/v1/auth/token/lookup-self`, `/v1/auth/token/renew-self` | Keep token, namespace, and the session-lifecycle HTTP client consistent. |
| Lease management | `/v1/sys/leases/renew`, `/v1/sys/leases/revoke` | Lease ID, permissions, and namespace must align. |
| System/admin | Certain `/v1/sys/...` endpoints | Some APIs are restricted to the root/admin namespace or require special capabilities; not every `sys` API works in every namespace. |

### 4.1. The Header Must Be Present at Login Time

This is a classic integration bug:

```text
1. Login missing namespace:
   POST /v1/auth/kubernetes/login
   X-Vault-Namespace: [absent]
   → searches for the auth mount in a different context

2. KV read includes namespace:
   GET /v1/secret/data/app/config
   X-Vault-Namespace: engineering/payments
   → cannot retroactively fix the wrong login in step 1
```

Therefore, do not attach the namespace header only to `VaultTemplate.read(...)` in business code while overlooking **the HTTP client used for authentication and session management**. In Spring Cloud Vault, use its supported namespace property so requests managed by that integration include the header consistently.

### 4.2. Policies and Tokens Remain Scoped

Inside each namespace, access relies on the **policies attached to the token**. For example, inside `engineering/payments`, a policy permitting a KV v2 read might contain:

```hcl
path "secret/data/app/config" {
  capabilities = ["read"]
}
```

This is a **relative path within a properly administered policy/namespace context**; do not blindly prefix `engineering/payments/` in every policy already created inside that namespace.

A token does not become an “all-powerful token in another namespace” merely because the client changes `X-Vault-Namespace`. Vault enforces rules around tokens, parent/child namespace permissions, and explicitly configured cross-namespace access mechanisms. **Do not assume** every token works interchangeably across namespaces, nor claim that namespaces alone replace policy checks.

## 5. Hands-On Verification with the Vault HTTP API

Suppose an administrator has created the `engineering/payments` namespace, enabled KV v2 at mount `secret`, and issued a token with **read permission** for `secret/data/app/config` within the right scope.

First, set the endpoint and CA for your test environment:

```bash
export VAULT_ADDR="https://vault.example.internal:8200"
export VAULT_CACERT="/etc/vault/tls/vault-ca.pem"
export VAULT_NAMESPACE="engineering/payments"
```

`VAULT_NAMESPACE` tells the Vault CLI its default namespace. **It does not configure the header for Java HTTP clients**; for Spring Cloud Vault use `spring.cloud.vault.namespace`, or configure the namespace on the transport/API client supported by Spring Vault.

### 5.1. Calling with `curl` and the Namespace Header

```bash
curl --fail-with-body --silent --show-error \
  --cacert "$VAULT_CACERT" \
  --header "X-Vault-Namespace: $VAULT_NAMESPACE" \
  --header "X-Vault-Token: $VAULT_TOKEN" \
  "$VAULT_ADDR/v1/secret/data/app/config"
```

This example expects `VAULT_TOKEN` to have been provisioned securely beforehand; **never place real tokens in shell history, lesson files, or source code**. `curl --fail-with-body` works on sufficiently recent curl versions; if unsupported, use `--include` to inspect the HTTP status instead.

If the endpoint returns HTTP `200`, the token and policy can reach that resource in the selected namespace. If `403` or `404` is returned, check the namespace, token, mount path, and KV version rather than assuming a network failure.

### 5.2. Reading with the Vault CLI

```bash
# VAULT_ADDR, VAULT_CACERT, and VAULT_NAMESPACE are already set
vault kv get -mount=secret app/config
```

The CLI can automatically attach the namespace from `VAULT_NAMESPACE`. To pass it explicitly via a flag, use `-namespace` according to your Vault CLI version's syntax. Crucially, **the CLI and the Java application are two different HTTP clients**: CLI success does not prove `VaultTemplate` sends the same header value.

### 5.3. Testing Two Namespaces to Observe Isolation

In an authorized test environment, run the same read of `secret/data/app/config` under `engineering/payments` and `engineering/catalog` using **credentials scoped to each namespace**. Even though the API path looks identical, secret values and permissions can differ—that is the purpose of namespace isolation.

Do not use a cluster-wide admin token as proof that namespaces fail to isolate: an overly privileged token can cross boundaries that real workload tokens are restricted from crossing.

## 6. Spring Cloud Vault: A Consistent Namespace for the Application

If the application uses **Spring Cloud Vault** to fetch configuration or for auto-configured Vault integration, the supported property is:

```yaml
spring:
  config:
    import: "vault://"
  cloud:
    vault:
      uri: "https://vault.example.internal:8200"
      namespace: "engineering/payments"
      authentication: TOKEN
      token: "${VAULT_TOKEN}"
      kv:
        enabled: true
        backend: secret
        backend-version: 2
```

This example **illustrates how namespace integrates with config loading**, using `TOKEN` to keep namespace and authentication concerns visibly separate. In production, choose **workload authentication** (Kubernetes/AppRole or another suitable method) and manage tokens/leases instead of long-lived static tokens. Roles, auth mounts, and policies must still be created in the right namespace.

`spring.cloud.vault.namespace` instructs Spring Cloud Vault to add the `X-Vault-Namespace` header to HTTP requests **managed by that integration infrastructure**, including the configuration-loading stage when supported by your version and initialization mode. Do not assume this property alters an unrelated custom `RestTemplate`, `WebClient`, or `VaultTemplate` using an independent HTTP client.

### 6.1. Bootstrap Timing Matters

When using `spring.config.import: "vault://"`, Spring Cloud Vault may need to call Vault **before the application initializes regular Spring beans**. The namespace for Config Data must come from configuration sources readable at that early phase (such as `application.yml`, environment variables, or a version-supported bootstrap source).

If a team attaches `X-Vault-Namespace` only via a bean interceptor created **after startup**, the Config Data import step may already have failed before that bean exists.

### 6.2. Do Not Confuse `namespace` with `kv.backend`

| Property | Example | Meaning |
| --- | --- | --- |
| `spring.cloud.vault.uri` | `https://vault.example.internal:8200` | HTTP(S) endpoint. |
| `spring.cloud.vault.namespace` | `engineering/payments` | Target namespace for requests. |
| `spring.cloud.vault.kv.backend` | `secret` | KV mount located **inside the namespace**. |
| `spring.cloud.vault.kv.backend-version` | `2` | KV version 2 access mode; does not alter namespace. |
| `spring.config.import` | `vault://` | Spring Config Data import syntax; not a TLS scheme or namespace header. |

Once the namespace is set via property, do not duplicate `engineering/payments` inside `kv.backend`. For KV v2, Spring Cloud Vault can also insert `data/` automatically as part of its KV support; verify the final URL path rather than adding namespace prefixes everywhere.

## 7. Direct Spring Vault: Configuring Namespace on the HTTP Client

When an application **instantiates `VaultTemplate` manually**, ensure the HTTP client attaches the namespace to requests. How this is configured depends on your **Spring Vault version**.

### 7.1. Spring Vault 4.1 and Later: `VaultClient.defaultNamespace`

This example uses the **Spring Vault 4.1.x** API. It builds a `VaultClient` with a default namespace, then creates `VaultTemplate` backed by that client:

```java
import java.util.Objects;

import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

VaultEndpoint endpoint = new VaultEndpoint();
endpoint.setScheme("https");
endpoint.setHost("vault.example.internal");
endpoint.setPort(8200);

VaultClient client = VaultClient.builder()
        .endpoint(endpoint)
        .defaultNamespace("engineering/payments")
        .build();

String token = Objects.requireNonNull(
        System.getenv("VAULT_TOKEN"), "Missing VAULT_TOKEN");
ClientAuthentication authentication = new TokenAuthentication(token);

VaultTemplate vaultTemplate = new VaultTemplate(client, authentication);

// Relative path within the configured namespace:
var result = vaultTemplate.read("secret/data/app/config");
```

**Scope of this example:** the token is read from an environment variable only for clarity; it must be issued for the right namespace and permissions. With Kubernetes/AppRole authentication, `ClientAuthentication` must be configured to **log in against the right namespace**, and any other HTTP clients used for login/renewal must receive matching namespace settings.

The benefit of `defaultNamespace` is avoiding manual concatenation of `engineering/payments` onto every API path. It is a client default: requests using that client carry that namespace unless a per-request API overrides it.

### 7.2. Overriding the Namespace for a Specific Request

In the newer `VaultClient` API, the request spec provides `.namespace(...)`. Example when performing an operation in another namespace using credentials **authorized for that namespace**:

```java
import org.springframework.vault.authentication.VaultToken;
import org.springframework.vault.client.VaultClient;

// 'client' is a VaultClient configured with an endpoint as shown above.
// 'tokenForCatalog' is securely provisioned for the catalog namespace.
String tokenForCatalog = java.util.Objects.requireNonNull(
        System.getenv("VAULT_CATALOG_TOKEN"), "Missing VAULT_CATALOG_TOKEN");
var response = client.get()
        .path("secret/data/app/config")
        .namespace("engineering/catalog")
        .token(VaultToken.of(tokenForCatalog))
        .retrieve()
        .requiredBody();
```

`.namespace(...)` on a request sets the header for **that request only**; it is not a global mutation switching namespaces for other threads sharing the client. Likewise, never casually pair a payments token with the catalog namespace expecting permissions to transfer automatically.

For predictable operations, **prefer configuring one client/session per tenant or per workload**. If a single process must serve multiple namespaces, isolate clients, credentials, and lifecycles or use controlled per-request calls rather than a global mutable `currentNamespace` variable.

### 7.3. Older Spring Vault Versions

Some Spring Vault versions prior to 4.1 use `RestTemplate` or the `VaultClients.createNamespaceInterceptor(...)` interceptor to set `X-Vault-Namespace`. That API is deprecated in Spring Vault 4.1, where `VaultClient.Builder.defaultNamespace` and per-request `.namespace(...)` are the recommended approach.

**Do not mix constructors and APIs across different major versions.** When a project uses Spring Vault core without Spring Cloud Vault, `spring.cloud.vault.namespace` does not automatically add headers to manually built clients.

## 8. Namespaces in Auth, Sessions, and Token/Lease Lifecycles

An application normally issues more Vault calls than a single `read`:

```text
Startup:
  POST /v1/auth/kubernetes/login  [namespace engineering/payments]
           │
           ▼
  obtain Vault token with appropriate policies
           │
           ▼
Runtime:
  GET  /v1/secret/data/app/config [same namespace context]
  POST /v1/transit/encrypt/key    [same namespace context]
           │
           ▼
Lifecycle:
  POST /v1/auth/token/renew-self [matching namespace/token]
  POST /v1/sys/leases/renew      [matching namespace/lease]
```

Your design must answer:

1. Does the **login client** attach the namespace matching the auth mount in Vault?
2. Does the **operations client** send the right header on every request?
3. Does the **session manager/lease manager** use the right HTTP client or namespace setting?
4. Which context does the **issued token** belong to, and does it carry policies for the intended mount/paths?
5. When switching tenants, are **credentials and lifecycles** properly isolated rather than accidentally reusing the previous tenant's token?

Never treat the header as a way to “change the identity” of an issued token. Vault evaluates authorization using the token's actual identity and policies, applying configured parent/child namespace relationship rules. Do not claim that every token is restricted to a single namespace or always has access in child namespaces; verify actual permissions on your target cluster.

## 9. Proxies, TLS, and Trust Boundaries for the Namespace Header

The namespace header is **HTTP** metadata, not a TLS parameter. Therefore:

- `https://vault.example.internal:8200` still requires proper **CA, truststore, and hostname verification** regardless of whether requests carry `X-Vault-Namespace`.
- Inside an uninspected HTTPS CONNECT tunnel, a forward proxy normally cannot inspect HTTP headers inside TLS.
- If an ingress/reverse proxy **terminates TLS**, it can inspect, forward, strip, or overwrite headers before requests reach Vault.
- A namespace name **does not replace** `Host`, SNI, certificate SANs, or the network address Java connects to.

If every request through an ingress unexpectedly lands in the default namespace, verify whether the proxy **forwards `X-Vault-Namespace` intact** to Vault. Do not rely on a direct `curl` test if the real application traverses a gateway.

### 9.1. Never Accept Arbitrary Namespace Values from External Callers

In multi-tenant APIs, taking a raw `namespace` string straight from a URL, user header, or request body and placing it into `X-Vault-Namespace` risks **tenant confusion** and privilege escalation if the application holds a broadly scoped credential.

A safer approach:

1. Authenticate the business request's tenant identity inside the application.
2. Map that identity to a namespace from a **system-managed allowlist**, never from arbitrary user input.
3. Use tokens/roles with **least privilege** and constraints bound to that tenant.
4. Separate clients/sessions across tenants where needed, preventing header or cache leaks across concurrent calls.
5. Record audit metadata using a safe tenant identifier, never logging tokens, secret values, or sensitive payloads.

Namespaces provide organizational data boundaries; **policies and credential design** still enforce real access isolation.

## 10. Diagnosing Namespace Misconfigurations

| Symptom | Possible Cause | Layer to Check |
| --- | --- | --- |
| Login to `auth/kubernetes/login` returns `404` | Mount does not exist in the namespace targeted by the request, or wrong auth path. | Check the namespace header on the **login request** and the actual mount path. |
| KV returns `404` even though CLI succeeds | CLI and Java target different namespaces; wrong v1/v2 mount/key; resource missing. | Compare `VAULT_NAMESPACE`, `spring.cloud.vault.namespace`, `X-Vault-Namespace`, and final path. |
| KV/Transit returns `403` | Token lacks capability on path, wrong role/policy, or namespace mismatch. | Check auth method, token, policy, and permissions in the target namespace. |
| Header added, yet app still hits root | HTTP client lacks interceptor/default namespace, or proxy strips header. | Safely inspect outgoing requests and configure the proper HTTP client. |
| Fails only during token renewal | Session manager uses another HTTP client or incompatible token/namespace. | Check renewal client, TTL, token, and renewal path. |
| Spring Cloud Vault fails immediately at startup | Config Data import runs before custom beans; namespace property unavailable early. | Check bootstrap/config sources and early client namespace config. |
| Right namespace, yet `sys/...` calls are denied | Admin API has root/admin restrictions or special capabilities. | Check endpoint requirements and admin permissions; never escalate workload tokens to root. |
| HTTP `502/504`, timeout, or TLS error | Network path/proxy/truststore. | Diagnose routing, TLS, and timeouts; a namespace header cannot fix transport failures. |

**Never assume HTTP `404` has a single cause.** Vault may not see the mount in that namespace, the key may genuinely not exist, or the request may use the wrong KV version. Some policies also mask resource existence. Correlate role, namespace, mount path, and response/lifecycle clues together.

### 10.1. Comparing a Request via `curl` and the Application

In an authorized test environment, send one request **with the header** and one **without the header** to observe the namespace effect:

```bash
# With namespace header:
curl --include --cacert "$VAULT_CACERT" \
  -H "X-Vault-Namespace: engineering/payments" \
  -H "X-Vault-Token: $VAULT_TOKEN" \
  "$VAULT_ADDR/v1/secret/data/app/config"

# Without specifying a namespace:
curl --include --cacert "$VAULT_CACERT" \
  -H "X-Vault-Token: $VAULT_TOKEN" \
  "$VAULT_ADDR/v1/secret/data/app/config"
```

The two results may differ in status or body depending on the token and namespace. **Never display or log secret responses in unauthorized locations**, and only test in a test environment with dummy data.

## 11. Per-Request Integration Testing in Spring Vault

Good tests verify the **actual HTTP headers sent**, rather than only asserting Java/YAML configuration values.

| Scenario | Expected Outcome |
| --- | --- |
| Spring Cloud Vault configured with valid namespace | Bootstrap, login, and KV requests from the integration carry the right namespace. |
| Spring Vault 4.1 `defaultNamespace` | Requests created by `VaultClient` include the default `X-Vault-Namespace`. |
| Calling `.namespace(...)` on a single request | That request's header is set accurately; other requests do not inherit a namespace switch. |
| Same path under payments/catalog namespaces | Routed to two separate scopes; token/policies govern access. |
| Login missing namespace | Test catches wrong mount/path immediately rather than only during later KV reads. |
| KV v2 with header and `secret/data/...` | Neither namespace prefix nor `data/` is duplicated; request targets the right mount. |
| Token/lease renewal | HTTP client uses the matching namespace/token without failing from missing headers. |
| Ingress/reverse proxy | Header is forwarded intact, neither stripped nor mis-injected; TLS still verifies properly. |
| User-supplied header not in allowlist | Application rejects request or uses a safely managed tenant mapping. |
| Vault Community Edition | Do not assume namespaces are supported; test against the real edition. |

You can use a mock HTTP server to capture method, path, and `X-Vault-Namespace` from the Java client, combined with real Vault Enterprise/HCP integration tests to verify **namespace routing and policies**. A mock server only proves the client sends the header; it does not verify Vault's namespace handling.

When emitting telemetry, record **operation type** (such as `kv_read`, `kubernetes_login`, `transit_encrypt`) and a normalized, low-cardinality namespace label. Never log `X-Vault-Token`, Kubernetes JWTs, AppRole secret IDs, request/response bodies containing secrets, or sensitive tenant names unnecessarily.

## 12. Self-Practice Scenarios

**Scenario A — Changing `spring.cloud.vault.kv.backend` to `engineering/payments/secret`:** requests can target the wrong mount if `spring.cloud.vault.namespace` is already configured. Keep `kv.backend: secret` and a separate namespace `engineering/payments`.

**Scenario B — CLI reads successfully, yet Spring Vault gets `404`:** the CLI has `VAULT_NAMESPACE=engineering/payments`, while the Java application only configured the endpoint and token without adding a namespace header. Inspect outgoing HTTP headers in Java; the CLI's `VAULT_NAMESPACE` does not apply automatically to Spring Vault.

**Scenario C — Added header for KV, yet Kubernetes login fails:** the `auth/kubernetes` mount lives inside the payments namespace, whereas the login client omits the namespace. Configure the namespace on **client authentication**, not only on `VaultTemplate.read`.

**Scenario D — Multi-tenant service accepts arbitrary namespaces from API callers:** if the workload holds a broad admin token, letting callers swap namespaces becomes dangerous. Bind tenants via identity, an allowlist, and least-privilege credentials; ideally isolate clients/sessions across independent security domains.

**Scenario E — Ingress preserves TLS yet drops the namespace header:** Java sends `X-Vault-Namespace` properly, but a gateway rule strips headers outside an allowlist. Vault processes the request in the default namespace or rejects it. Fix header forwarding at the gateway and test against Vault rather than duplicating the namespace in the API path.

### Key Takeaway

**`X-Vault-Namespace` selects the namespace for a Vault HTTP request**, while **`X-Vault-Token` and policies determine permissions**. Namespaces do not belong in the hostname, are not KV mounts, are not implicitly retained across a TCP connection, and do not replace login. With Spring Cloud Vault, use `spring.cloud.vault.namespace`; with direct Spring Vault, configure the namespace on **the actual Vault HTTP client in use**. Verify consistency across login, KV, Transit, PKI, token/lease lifecycles, header preservation through proxies, and parent/child namespace permissions according to your system's policies.

## Official Documentation for Version Cross-Checking

- [HashiCorp Vault — Namespaces](https://developer.hashicorp.com/vault/docs/enterprise/namespaces): namespace routing via headers/paths and tenant concepts.
- [HashiCorp Vault — Namespace and mount structure](https://developer.hashicorp.com/vault/docs/enterprise/namespaces/namespace-structure): namespace hierarchy, mount paths, and listener chrooting.
- [Spring Cloud Vault — Reference](https://docs.spring.io/spring-cloud-vault/reference/): `spring.cloud.vault.namespace` property and Config Data configuration.
- [Spring Vault — Vault Client Access](https://docs.spring.io/spring-vault/reference/vault/vault-client.html): `VaultClient`, `VaultTemplate`, and per-request namespaces.
