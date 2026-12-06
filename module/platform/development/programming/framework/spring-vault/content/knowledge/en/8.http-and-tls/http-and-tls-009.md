# Controlling Paths and Absolute URLs Passed to the Client

## 1. Why Must Vault Paths Be Controlled?

Java applications use **Spring Vault** to access **HashiCorp Vault** through `VaultTemplate`: workload authentication, reading/writing KV secrets, managing tokens and leases, encrypting with Transit, or issuing certificates from PKI. These operations often combine a fixed path prefix with a portion selected from business context.

For example, a service reading configuration for the `payments` application:

```text
Vault endpoint:  https://vault.example.internal:8200
Namespace:       engineering/payments      (if supported by deployment)
KV v2 mount:     secret
Vault API path:  /v1/secret/data/apps/payments/config
```

If an application author confuses a **logical path inside Vault** with an **absolute URL**, or concatenates raw user input directly into a path, the consequences can include:

- Reading the wrong key/mount/namespace, including secrets of higher sensitivity.
- Hitting an unintended API, such as a write, token management, or PKI endpoint.
- Triggering `403`, `404`, KV v1/v2 confusion, or broken path prefixes through a gateway.
- With low-level HTTP clients accepting absolute URLs: introducing **server-side request forgery (SSRF)** to another host.
- Worse yet, **leaking the Vault token** if the HTTP client still attaches authentication headers when calling an untrusted origin.

The goal is to **lock the Vault address to trusted configuration**, allow only structured business paths, and let properly configured Spring Vault or HTTP clients build the requests.

## 2. Separating Four Concepts: Endpoint, Namespace, API Path, and Secret Key

A request can be represented as:

```http
GET /v1/secret/data/apps/payments/config HTTP/1.1
Host: vault.example.internal:8200
X-Vault-Namespace: engineering/payments
X-Vault-Token: <workload-token>
```

This is an illustrative HTTP request; **never put real tokens into documentation, logs, or source code**.

| Component | Example | Role |
| --- | --- | --- |
| **Vault endpoint** | `https://vault.example.internal:8200` | Scheme, hostname, port; the network target and hostname for TLS certificate verification. |
| **Namespace** | `engineering/payments` | Vault Enterprise/HCP tenant scope when supported; typically sent via `X-Vault-Namespace`. |
| **Vault API path** | `/v1/secret/data/apps/payments/config` | Selects the HTTP API, secrets engine mount, and target key. |
| **Logical secret path** | `apps/payments/config` | Key path inside the KV mount; KV v2 API adds `data/`. |

Do not treat `engineering/payments` as a hostname or always prepend it to the KV path. Once the namespace is selected via header, the API path is normally **relative to that namespace**.

**The `/v1` prefix** belongs to the Vault HTTP API. With `VaultTemplate.read(String path)`, `path` is usually the Vault API path **without a leading `/v1`**, such as `secret/data/apps/payments/config`; the template constructs the full URL from the endpoint. Do not manually prepend `/v1` at every layer and cause it to duplicate.

## 3. How Does a Logical Path Differ from an Absolute URL?

### 3.1. Path Format Applications Should Pass to Vault Operations

When using Spring Vault in business logic:

```java
// VaultTemplate is already configured with VaultEndpoint and authentication.
var response = vaultTemplate.read("secret/data/apps/payments/config");
```

In this example, `secret/data/apps/payments/config` is a **relative API path**, containing none of:

- `https://` or `http://`
- hostname and port
- duplicate leading `/v1`
- arbitrary query strings
- embedded URL username/password or tokens

With Spring Vault KV abstractions, you can avoid managing KV v2's `data/` segment manually:

```java
import org.springframework.vault.core.VaultKeyValueBackend;

var kv = vaultTemplate.opsForKeyValue(
        "secret", VaultKeyValueBackend.KV_2);
var response = kv.get("apps/payments/config");
```

In this second example, `secret` is the **KV mount**, and `apps/payments/config` is the key inside that mount. Pick **one consistent API abstraction** so you do not accidentally duplicate `secret/data`.

### 3.2. Absolute URL Format

An absolute URL includes scheme and authority:

```text
https://vault.example.internal:8200/v1/secret/data/apps/payments/config
```

Absolute URLs are useful for **configuring endpoints or testing HTTP directly with `curl`**, not as arbitrary input passed to `VaultTemplate` methods expecting a Vault logical path.

General-purpose HTTP clients (`RestTemplate`, `WebClient`, Apache HttpClient) expose APIs accepting **absolute URLs** and will connect to whatever host is in that URL. If an application forwards a raw user-supplied URL to such an API, **a `VaultEndpoint` configured elsewhere does not automatically protect that low-level request**.

> Do not assume `VaultTemplate.read("https://...")` is allowed or rewrites an absolute URL back to the Vault host. That is not a recommended way to pass API paths; exact behavior varies by method, client, and version. Treat full URLs as **controlled configuration**, and business inputs as **validated paths or keys**.

## 4. `URI.resolve` and Inputs That Shift the Target

In Java, `URI.resolve(...)` can alter either the host or path depending on the reference type:

```java
import java.net.URI;

URI base = URI.create("https://vault.example.internal:8200/v1/");

System.out.println(base.resolve("secret/data/apps/payments/config"));
// https://vault.example.internal:8200/v1/secret/data/apps/payments/config

System.out.println(base.resolve("../sys/health"));
// https://vault.example.internal:8200/sys/health

System.out.println(base.resolve("//other.example.net/v1/"));
// https://other.example.net/v1/

System.out.println(base.resolve("https://other.example.net/v1/"));
// https://other.example.net/v1/
```

Notice carefully:

- `../` can climb out of the intended path subtree.
- `//other.example.net/...` is a **network-path reference**: it keeps the scheme but **changes the host**.
- `https://other.example.net/...` is an **absolute URI**: it replaces the base URI entirely.
- Strings starting with `/` can replace the base URI's root path.

If an HTTP client configured with `X-Vault-Token` sends a request to `other.example.net` due to uncontrolled URL resolution, the token risks being leaked to an untrusted destination.

**Never use `URI.resolve(untrustedInput)` as a security control.** Validate input before building the request and ensure the final HTTP client still targets the intended origin, even after redirects.

## 5. Attack Patterns to Prevent

### 5.1. Path Traversal and Jumping to Another Mount

If an API accepts `appId` and constructs:

```text
secret/data/apps/{appId}/config
```

A malicious value such as `../admin` or `payments/../../admin` can alter the intended path **if any URI or proxy layer normalizes or decodes unexpectedly**. Never assume every component preserves `..` verbatim or decodes characters identically.

### 5.2. Encoded Slashes, Percent-Encoding, and Double Decoding

Inputs such as:

```text
payments%2Fadmin
%2e%2e
%252e%252e
payments%5Cadmin
```

can be interpreted differently by a Java URI builder, reverse proxy, and Vault API when decode/normalization steps disagree across layers. That is why you should **accept only the exact character set required** for a segment like `appId`, instead of trying to blacklist every conceivable traversal string.

**Never call `URLDecoder.decode` repeatedly**, never encode/decode multiple times, and never validate a pre-normalized string only to send a differently normalized variant downstream.

### 5.3. SSRF and Accessing Internal Endpoints

If an application reads `vaultUrl` from a user request and calls:

```text
GET https://attacker.example/v1/...
GET http://127.0.0.1:...
GET http://169.254.169.254/...
```

the HTTP client can be tricked into reaching other services instead of Vault. Those addresses are **risk examples**, not valid endpoints for Spring Vault. Restricting to `https` alone is insufficient; **hostname, port, redirects, and egress paths** must all be controlled.

### 5.4. URL Prefix Looks Right, Host Is Wrong

String checks such as:

```java
if (url.startsWith("https://vault.example.internal")) {
    // NOT sufficient to prove the URL is safe.
}
```

can accept unintended authorities such as `https://vault.example.internal.attacker.example/...`. Even URIs with userinfo or alternative authority syntax can fool prefix checks. When you **must** accept a full URL from a trusted configuration source, parse it with `URI` and check **scheme, host, effective port, userinfo, path, query, and fragment** against an explicit allowlist.

## 6. Safer Pattern: Accept Identifiers, Not Vault URLs

A normal business service does not need callers to choose Vault URLs or mounts. Let callers supply only an **application identifier**, while namespace, endpoint, secrets engine, and path structure remain server-configured.

Example Spring service reading an app's config, restricting app IDs to lowercase letters, digits, `_`, and `-`:

```java
import java.util.regex.Pattern;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class AppSecretReader {
    private static final Pattern APP_ID =
            Pattern.compile("[a-z0-9][a-z0-9_-]{0,63}");

    private final VaultOperations vault;

    public AppSecretReader(VaultOperations vault) {
        this.vault = vault;
    }

    public VaultResponse readAppConfig(String appId) {
        if (appId == null || !APP_ID.matcher(appId).matches()) {
            throw new IllegalArgumentException("Invalid appId");
        }

        String path = "secret/data/apps/" + appId + "/config";
        return vault.read(path);
    }
}
```

Benefits of this approach:

1. `appId` is **a single segment**, forbidden from containing `/`, `\`, `.`, `%`, `?`, `#`, `:`, or control characters. Thus it cannot turn into a full URL or inject extra path segments.
2. The Vault endpoint and namespace come from Spring Vault configuration, **not from API callers**.
3. The `secret` mount, KV v2 `data/` API segment, and `config` suffix stay fixed.
4. Validation runs **before** calling `VaultOperations`.

This is **an example-specific validation rule**, not a general claim that Vault restricts all secret keys to those characters. If a domain requires multi-level paths, represent them as a **list of individually validated segments** or map identifiers to approved internal paths rather than accepting an arbitrary path string.

**Security note:** Validation only constrains path syntax. The application must still verify **the user is authorized to access that `appId`**, and the Vault token must have a **least-privilege policy**. A syntactically valid `appId` does not mean the caller is allowed to read that application's secrets.

### 6.1. When Using the KV v2 Abstraction

In a dedicated KV handler, you can use:

```java
import org.springframework.vault.core.VaultKeyValueBackend;

// appId has already been validated and authorized per the rules above.
var kv = vaultTemplate.opsForKeyValue(
        "secret", VaultKeyValueBackend.KV_2);
var value = kv.get("apps/" + appId + "/config");
```

Here, Spring Vault handles the KV v2 API path; business code supplies only the relative key. Do not also pass `secret/data/apps/...` into `kv.get(...)`, which would duplicate the mount and `data`.

## 7. Controlling Absolute URLs When a Low-Level HTTP Client Is Truly Required

Certain operational or specialized integrations need HTTP endpoints without a dedicated abstraction. In those cases, an application may use `RestOperations`, `RestTemplate`, or `VaultClient` with specific paths and methods.

**First-choice rule:** instead of accepting a full URL from a caller, use a **fixed endpoint** and a set of **fixed routes** defined in code:

```text
Trusted endpoint: https://vault.example.internal:8200
Allowed route:    /v1/sys/health
Allowed route:    /v1/auth/token/lookup-self
Rejected input:   https://other.example.net/v1/...
```

Example building a URI strictly for an allowed management endpoint:

```java
import java.net.URI;
import org.springframework.web.client.RestTemplate;

URI healthUri = URI.create(
        "https://vault.example.internal:8200/v1/sys/health");

RestTemplate publicHealthClient = new RestTemplate();
String body = publicHealthClient.getForObject(healthUri, String.class);
```

This snippet illustrates only a **fixed URI**, not a recommendation to instantiate a new `RestTemplate` on every request. `/sys/health` can return statuses other than `200` depending on Vault state; do not infer from its response that the workload is authorized to read KV. Production applications should share clients configured with proper timeouts and TLS.

### 7.1. When Input Comes from Administrative Endpoint Configuration

If you genuinely must accept a **full URL from administrative config** (never from API callers):

- Parse with `java.net.URI`; reject relative URIs, `userInfo`, unexpected query/fragment parts, and schemes other than `https`.
- Check the **parsed hostname** against an explicit allowlist and valid port; avoid string `startsWith` checks.
- Check the path against an **allowlist of permitted operations**, not merely `/v1/`, since `/v1/` covers many sensitive APIs.
- Enforce DNS/egress/firewall policies to restrict reachable hosts; a hostname allowlist does not replace network controls.
- Restrict or disable redirects outside approved origins; never trust `Location` blindly.
- Never attach `X-Vault-Token`, `Authorization`, or cookies to a general-purpose HTTP client that can call non-Vault URLs.

If there is only one Vault endpoint, **configuring a single trusted URI in application configuration** and injecting it via DI is usually simpler and safer than writing a general-purpose URL validator.

### 7.2. Redirects in Vault HA and Reverse Proxies

Vault HA can advertise an `api_addr` for redirect/routing scenarios. When a client receives a redirect, the target may be another Vault node or a URL through a gateway.

Valid cases must be designed up front: the `Location` host must have **DNS, network routing, and TLS SAN/CA** trusted by the client and permitted by egress policies. When an HTTP client carries tokens, verify whether it follows redirects and **how sensitive headers are handled across origin changes**; never assume every library strips tokens automatically or handles them identically.

For side-effecting APIs (PKI issue, dynamic credentials, KV writes), an improper redirect/retry can resubmit requests unexpectedly. Distinguish HTTP redirects, network errors, idempotency, and retry policies.

## 8. Controlling Mount Paths, KV Versions, and Vault Operations

A syntactically valid `path` string can still target the **wrong operation**:

| Goal | Example Vault Logical API Path | Notes |
| --- | --- | --- |
| KV v1 read | `secret/app/config` | Valid only when mount `secret` is KV v1. |
| KV v2 read | `secret/data/app/config` | `data/` is part of the KV v2 API. |
| KV v2 metadata | `secret/metadata/app/config` | Does not read secret values; uses different permissions and APIs. |
| Transit encrypt | `transit/encrypt/app-key` | Usually a `POST` operation, not a KV read. |
| PKI issue | `pki/issue/app-role` | Can generate certificates; side-effecting operation. |
| Kubernetes login | `auth/kubernetes/login` | Auth mount must be configured properly. |
| Token renewal | `auth/token/renew-self` | Used in lifecycle management, not a secret key. |

**Never let external clients pick the mount or operation** via an unconstrained `path` string. An endpoint like `GET /config/{appId}` should map to one fixed operation (reading an app's KV config), not act as an open HTTP proxy to all of Vault.

Vault authorization is an independent defense layer. For example, a policy for a business token allowing reads only on a specific KV branch:

```hcl
path "secret/data/apps/payments/config" {
  capabilities = ["read"]
}
```

If a workload serves multiple apps, design policies around real access boundaries rather than granting `sudo` or broad write/admin privileges just so the app can read config. Enforce controls in **both Java (validation + business authorization)** and **Vault (policies)**.

## 9. Namespaces, Proxies, and Path Prefixes Can Complicate URL Assembly

### 9.1. Namespace Headers Are Not Vault Endpoint Prefixes

In a Vault Enterprise deployment with namespace `engineering/payments`:

```text
Endpoint:     https://vault.example.internal:8200
Namespace:    engineering/payments
API path:     /v1/secret/data/app/config
```

With Spring Cloud Vault:

```yaml
spring:
  cloud:
    vault:
      uri: "https://vault.example.internal:8200"
      namespace: "engineering/payments"
      kv:
        backend: secret
        backend-version: 2
```

When the namespace is sent via `X-Vault-Namespace`, do not also duplicate `engineering/payments` in `kv.backend` or `VaultTemplate.read`. The namespace selects the logical space, while `secret/data/...` is the path inside that space.

### 9.2. Forward Proxies and Reverse Proxies

A **forward proxy** (egress) determines the network path the HTTP client takes to reach Vault. It is not the Vault API base URL. Never let users supply a `proxyUrl` to override the Vault endpoint host.

A **reverse proxy/ingress** might expose `https://gateway.example.com/vault` and rewrite `/vault/v1/...` to `/v1/...`. If a path prefix is required by design, configure and test **how the client builds its base URI** on your running Spring Vault version. Do not assume appending `/vault` to `spring.cloud.vault.uri` suffices everywhere, because clients may compose or normalize paths differently.

A common mistake:

```text
Intended:
  Client → /vault/v1/secret/data/app/config
  Proxy  → /v1/secret/data/app/config

Broken:
  Client → /vault/v1/secret/data/app/config
  Proxy  → /vault/v1/secret/data/app/config
  Vault  → 404
```

When debugging, verify the **final request path arriving at Vault**, not just a logged “Vault URL” in the controller layer.

## 10. Testing Validation and Actual HTTP Requests

### 10.1. Unit-Testing Invalid `appId` Values Before Calling Vault

Using JUnit 5 and Mockito for the service example in section 6:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.vault.core.VaultOperations;

class AppSecretReaderTest {
    @ParameterizedTest
    @ValueSource(strings = {
        "../admin", "payments/other", "https://evil.example",
        "payments%2Fadmin", "payments?list=true", "payments#x",
        "payments\\admin", ".", ".."
    })
    void rejectsUnsafeAppId(String candidate) {
        VaultOperations vault = mock(VaultOperations.class);
        AppSecretReader reader = new AppSecretReader(vault);

        assertThrows(IllegalArgumentException.class,
                () -> reader.readAppConfig(candidate));
        verifyNoInteractions(vault);
    }
}
```

This is a **unit test** for the input boundary. For complete coverage, also test valid `appId` path generation and user/tenant **business authorization** checks.

### 10.2. Integration Testing with a Mock HTTP Server

A mock HTTP server can record the **HTTP method, Host, path, query, and headers** actually emitted by the client. Valuable assertions include:

1. The client always connects to the **configured Vault endpoint**, never to a caller-controlled URL.
2. `readAppConfig("payments")` produces `GET /v1/secret/data/apps/payments/config`.
3. Inputs containing `../`, `%2F`, `?`, `#`, or absolute URLs are rejected **before any HTTP request is sent**.
4. When namespaces are used, requests include the right `X-Vault-Namespace` without duplicating the namespace in the path.
5. When using the KV v2 abstraction, `data/` and the mount name are neither duplicated nor omitted.
6. Gateway path-prefix additions/removals are tested through the actual deployment route.
7. Redirects outside the allowlist never send requests or Vault tokens to another host.
8. Token/session managers and token/lease renewal flows use the configured endpoint, namespace, and transport.

A mock server proves **requests are constructed properly**; it does not replace testing policies, namespaces, and KV/Transit/PKI semantics against a real test Vault instance.

## 11. Diagnosing URL or Path Failures

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| `UnknownHostException` | Wrong hostname in absolute URL; DNS fails to resolve. | Vault endpoint, proxy route, and post-redirect host. |
| TLS hostname/SAN error | Client connected to a different host than the certificate was issued for. | Final URI, SNI, SANs, and truststore. |
| HTTP `404` on KV v2 | KV v1 path used, duplicated `data/`, wrong mount/namespace, or proxy rewrite issue. | Final HTTP path, KV engine version, and namespace header. |
| HTTP `403` | Token/policy lacks permission on requested path, or wrong namespace. | Vault auth, policy, path, and token lifecycle. |
| HTTP `405` | Wrong HTTP method on API endpoint. | GET/POST/LIST method and Vault API contract. |
| HTTP `502/504` via gateway | Upstream path/route, timeout, or unhealthy backend. | Ingress, proxy, Vault listener, and upstream logs. |
| Secret for another app returned | Wrong tenant/appId mapping or overly broad token. | Application authorization, path mapping, and Vault policy. |
| Token appears in unfamiliar logs/hosts | General-purpose HTTP client followed an uncontrolled URL or redirect. | All outbound HTTP calls, header injection, egress, and secret masking. |

When troubleshooting, distinguish **application-rejected path validation** from **Vault-returned HTTP statuses** and **transport failures**. Never “fix” a `403` by disabling TLS, widening policies to `*`, or letting callers pass arbitrary URLs to retry.

## 12. Self-Practice Scenarios

**Scenario A — Confusing an absolute URL with a logical path:** a developer calls `vaultTemplate.read("https://vault.example.internal:8200/v1/secret/data/app/config")`. The right approach is keeping the Vault endpoint in configuration and calling `vaultTemplate.read("secret/data/app/config")` or KV v2 operations. Do not rely on the template stripping a full URL automatically.

**Scenario B — Client accepts `redirectUrl` from a user request:** a low-level HTTP layer resolves the URL and attaches default tokens. That creates an SSRF and token-leak risk. Redesign so requests select only valid operations/paths on a fixed Vault host; when Vault HA redirects are needed, use an origin allowlist and check header handling.

**Scenario C — KV v2 returns 404 after switching to `opsForKeyValue`:** old code passed `secret/data/apps/payments/config` to `VaultTemplate.read`; new code passes that same string to `kv.get(...)`. The KV abstraction expects the **key inside the mount**, such as `apps/payments/config`, not the full API path.

**Scenario D — One tenant requests another tenant's secret:** the `appId` contains only letters and digits, passing syntax validation. However, the user is not authorized to access that app. Authenticate and authorize the tenant → `appId` mapping alongside scoped tokens/policies rather than treating regex validation as sufficient.

**Scenario E — Gateway changes path prefix and auth login fails:** business KV reads appear correct, yet the auth client sends `/v1/auth/kubernetes/login` through an un-rewritten gateway. Test every request type (login, KV, Transit, PKI, token/lease), not just one successful read path.

### Key Takeaway

**The Vault endpoint is trusted configuration; Vault operations paths are part of the API; business inputs should be validated identifiers, not full URLs.** For Spring Vault, prefer `VaultTemplate` or dedicated operations, lock mounts and API routes to business intent, keep namespaces separate from paths, and control redirects and every HTTP client carrying tokens. Combine **validation, business authorization, least-privilege Vault policies, TLS, and egress controls** to avoid both calling the wrong API and leaking secrets to unintended hosts.
