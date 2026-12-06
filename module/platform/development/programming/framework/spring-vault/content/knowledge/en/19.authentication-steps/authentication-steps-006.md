# Passing Data and Paths Between Steps

In Spring Vault, authentication does not end with sending a password or token to HashiCorp Vault. The application must obtain **workload identity evidence**, send the right data to **the auth method's login path**, receive a **Vault client token**, and then include that token in requests to read KV secrets, encrypt with Transit, or issue PKI certificates. These pieces of data and paths belong to different stages; confusing them is a common cause of `403`, `404`, or sending secrets to the wrong endpoint.

This lesson belongs to the **Authentication Steps** chapter in the `SPRING_VAULT` module. The goal is to trace accurately **which data flows through which step**, **which URL is called**, **how Spring Vault retains the token**, and how to distinguish authentication errors, authorization errors, and business data errors. The primary examples use Kubernetes workload identity and KV v2; AppRole, AWS, TLS certificates, Transit, and PKI are compared so paths are not misapplied.

## 1. Big Picture: From Workload Identity to Vault Resources

A typical flow has six stages:

```mermaid
sequenceDiagram
    participant Pod as Pod / workload
    participant Auth as Spring Vault ClientAuthentication
    participant Vault as Vault auth backend
    participant Session as SessionManager
    participant Data as Vault KV v2
    Pod->>Auth: ServiceAccount JWT (input)
    Auth->>Vault: POST /v1/auth/kubernetes/login (role, jwt)
    Vault-->>Auth: auth.client_token, lease_duration, renewable, policies
    Auth-->>Session: LoginToken / VaultToken
    Session->>Data: GET /v1/secret/data/payments + X-Vault-Token
    Data-->>Session: data.data.{username,password}
    Note over Session,Data: When token nears expiration, try renew or re-login
    Session->>Vault: POST /v1/auth/token/renew-self
    Vault-->>Session: Updated TTL or token error
```

The diagram depicts logical responsibilities; in a real application, `VaultTemplate` sends requests through an HTTP client attaching the token supplied by `SessionManager`. `SessionManager` is not an HTTP proxy sitting between Vault and the application.

| Step | Responsible Component | Input | Output Passed to Next Step |
| --- | --- | --- | --- |
| 1. Gather identity | Kubernetes, AWS SDK, AppRole secret source, TLS keystore… | Runtime config and workload identity | JWT, credentials, certificate, or signed payload |
| 2. Build login request | `ClientAuthentication` | Role, auth mount, and identity evidence | HTTP request to `auth/<mount>/login` |
| 3. Vault verifies | Vault auth backend | Login request + role config | `auth.client_token`, TTL, renewable, policies |
| 4. Maintain session | `SessionManager` | `LoginToken`/`VaultToken` | Active token for Vault calls |
| 5. Business calls | `VaultTemplate`, `VaultOperations` | Token + mount/path + request data | KV secret, Transit result, PKI certificate… |
| 6. Renew/re-login | Lifecycle manager and auth client | TTL status, token renewal, source credentials | Continued valid token or a new token |

**Two independent contracts** participate: Vault verifies *who the workload is* in steps 2–3; the token's policy governs *what the workload can do* in step 5. A successful login does not guarantee permission to read every secret.

## 2. Three Path Layers to Distinguish

Vault paths typically follow the HTTP form `/v1/<route>`. Within that:

1. **Server address**: e.g., `https://vault.example.internal:8200`, configured via `spring.cloud.vault.uri` or `VaultEndpoint`.
2. **Auth mount path**: the name bound to an authentication method, e.g., `kubernetes` or `approle-team`; the client assembles `/v1/auth/kubernetes/login` or `/v1/auth/approle-team/login`.
3. **Secrets engine mount path**: e.g., `secret`, `transit`, `pki_int`; the path after the mount depends on each engine's API.

| Scope | Example HTTP Path | Business Value | Meaning |
| --- | --- | --- | --- |
| Kubernetes auth login | `POST /v1/auth/kubernetes/login` | Role `payments-reader` | Log in using a ServiceAccount JWT |
| AppRole auth login | `POST /v1/auth/approle-team/login` | `role_id` and `secret_id` | Log in using AppRole |
| Cert auth login | `POST /v1/auth/cert/login` | Optional cert role name; certificate sent in TLS handshake | Vault verifies TLS client identity |
| Token renewal | `POST /v1/auth/token/renew-self` | Current Vault token | Request token extension if allowed |
| Token lookup | `GET /v1/auth/token/lookup-self` | Current Vault token | Inspect metadata of the current token |
| KV v2 read | `GET /v1/secret/data/payments` | Logical key name `payments` | Read secret under the `secret` mount |
| KV v2 metadata | `GET /v1/secret/metadata/payments` | Key name `payments` | View versions/metadata; requires separate policy |
| Transit encrypt | `POST /v1/transit/encrypt/orders` | Base64 plaintext in request | Receive ciphertext returned by Transit |
| PKI issue | `POST /v1/pki_int/issue/short-lived` | CN, SAN, or parameters allowed by role | Issue certificate under the PKI role |

The names `kubernetes`, `approle-team`, `secret`, `transit`, and `pki_int` in the table are **configurable mount names**. Vault does not force organizations to use default names. Meanwhile, `payments-reader`, `payments`, `orders`, and `short-lived` are different kinds of identifiers: **auth role**, **secret key**, **Transit key**, and **PKI role**. Never use them interchangeably.

For example, if an administrator mounts Kubernetes auth at `auth/k8s-prod`, the client must log in at `/v1/auth/k8s-prod/login`. The role name `payments-reader` goes inside the JSON body; it does **not** become `/v1/auth/k8s-prod/payments-reader/login`.

## 3. Step 1: Gathering Identity Evidence Without Leaking Secrets

An application running in Kubernetes typically has a ServiceAccount JWT mounted by the runtime at a path such as:

```text
/var/run/secrets/kubernetes.io/serviceaccount/token
```

This is a **file path inside the container**, not a Vault URL and not a secret path in KV. The client reads the JWT through Spring Vault's authentication mechanism. The actual JWT contains sensitive data and can expire or be rotated by kubelet; never put it in committed configuration or logs.

Different auth methods gather different material:

| Auth Method | Raw Data to Supply | Typical Source | Notes |
| --- | --- | --- | --- |
| Kubernetes | JWT, Vault auth role name | Projected ServiceAccount token + role config | Vault role binds ServiceAccount/namespace/audience |
| AppRole | `role_id`, `secret_id` | Secure secret provisioning | Secret ID has its own TTL and use count |
| AWS-IAM | STS `GetCallerIdentity` request with SigV4 signature | IAM credentials via AWS credential provider | Can use IMDS on EC2; never send raw access keys in login JSON |
| AWS-EC2 | EC2 PKCS#7 instance identity and nonce | EC2 metadata service | IMDSv2 requires a separate metadata session token, not a Vault token |
| Azure MSI / GCP | Managed identity token or identity JWT per provider protocol | Metadata endpoint or IAM credentials API | Paths and tokens differ from AWS or Kubernetes |
| TLS certificate | Client certificate and private key on the TLS client; optional cert role | Keystore/SSLContext | Private key is **not** placed in the login body |

Both the library and HTTP client must support the method in your dependency version. Never guess a Spring Cloud Vault property key from a Java builder API name: always verify against documentation for your exact dependency branch.

## 4. Step 2: Constructing the Exact Login Path and Body

For Kubernetes auth mounted at `kubernetes`, Spring Vault builds a request similar to:

```http
POST /v1/auth/kubernetes/login HTTP/1.1
Host: vault.example.internal:8200
Content-Type: application/json

{
  "role": "payments-reader",
  "jwt": "<SERVICE_ACCOUNT_JWT>"
}
```

The `jwt` value is the input identity evidence; `role` is the role name **on the Vault server**. Vault validates the JWT and role constraints. The login request usually **does not yet carry a Vault token** in `X-Vault-Token`, because its very purpose is to obtain the initial token.

In AppRole, the body changes completely:

```http
POST /v1/auth/approle-team/login HTTP/1.1
Host: vault.example.internal:8200
Content-Type: application/json

{
  "role_id": "<ROLE_ID>",
  "secret_id": "<SECRET_ID>"
}
```

The `<...>` strings are placeholders, not valid credentials. The same service can switch from Kubernetes to AppRole by swapping `ClientAuthentication` and role provisioning; business-layer `VaultTemplate` still operates on a **Vault token** after login. Never mix a Kubernetes JWT, `role_id`, and `secret_id` into one login body; each backend has its own contract.

The path for configuring a role differs from the login path:

```text
# Administrator configures the AppRole role:
auth/approle-team/role/orders

# Workload logs in via AppRole:
auth/approle-team/login

# Workload sends role_id / secret_id in the JSON body, not "orders" in the URL.
```

If Vault uses namespaces (Vault Enterprise/HCP Vault Dedicated in applicable setups), the client may need the `X-Vault-Namespace` header; a namespace is a **routing boundary** separate from the auth mount and should not be arbitrarily concatenated into role or secret paths.

## 5. Step 3: Reading the Login Response and Passing the Token to Session

When the credentials and role are valid, Vault may respond with JSON like:

```json
{
  "request_id": "request-id-for-test-only",
  "auth": {
    "client_token": "vault-token-for-test-only",
    "accessor": "accessor-for-test-only",
    "policies": ["default", "payments-read"],
    "token_policies": ["default", "payments-read"],
    "lease_duration": 1800,
    "renewable": true,
    "token_type": "service"
  }
}
```

`auth.client_token` is the token used for subsequent requests. `auth.accessor` is a token reference handle for administration/revocation when authorized; it **never** replaces `X-Vault-Token`. `lease_duration` under `auth` describes the login token's TTL; it differs from the `lease_duration` of dynamic secrets returned by secrets engines.

Spring Vault wraps the token via `ClientAuthentication` and `SessionManager`, typically using a `LoginToken` carrying TTL/renewability metadata. `LifecycleAwareSessionManager` can proactively renew or re-authenticate depending on token type, renewal conditions, and source credentials. At the application layer, you do not need to parse `auth.client_token` manually and attach it to a custom `RestTemplate` when using a configured `VaultTemplate`.

**Handoff order to remember:** source credentials → login request → `auth.client_token` → session manager → `X-Vault-Token` header on subsequent Vault requests. Roles, tokens, and secret payloads do not share the same confidentiality scope or lifetime.

## 6. Step 4: From Session Token to the KV v2 Path

Once you have a valid token, a request reading the `payments` secret under the KV v2 mount `secret` looks like:

```http
GET /v1/secret/data/payments HTTP/1.1
Host: vault.example.internal:8200
X-Vault-Token: vault-token-for-test-only
```

Minimal mock response:

```json
{
  "data": {
    "data": {
      "username": "demo_reader",
      "password": "fake-value-only"
    },
    "metadata": {
      "version": 4
    }
  }
}
```

Two `data` levels are characteristic of KV v2: `data.data` holds the secret contents, while `data.metadata` holds version metadata. In **Spring Vault Core**, use `VaultKeyValueOperations` to handle path construction:

```java
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponseSupport;

record PaymentSettings(String username, String password) {}

class PaymentSettingsService {
    private final VaultKeyValueOperations kv;

    PaymentSettingsService(VaultOperations vault) {
        this.kv = vault.opsForKeyValue("secret", KeyValueBackend.KV_2);
    }

    PaymentSettings load() {
        VaultResponseSupport<PaymentSettings> response =
                kv.get("payments", PaymentSettings.class);

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Payment secret is missing");
        }
        PaymentSettings settings = response.getData();
        if (settings.username() == null || settings.username().isBlank()
                || settings.password() == null || settings.password().isBlank()) {
            throw new IllegalArgumentException("Payment secret is incomplete");
        }
        return settings;
    }
}
```

This example requires Java 17+ and Jackson `record` mapping support. When using `opsForKeyValue("secret", KV_2)`, `get("payments")` corresponds to the `/v1/secret/data/payments` API; **do not** pass `"secret/data/payments"` as the key, which risks duplicating the mount and `data`. For KV v1, the endpoint and JSON envelope differ, so select `KeyValueBackend.KV_1` if the mount is actually v1.

In production, never log `password`, tokens, raw responses, or JWTs. If a secret does not exist, verify your Spring Vault version's null/404 behavior instead of turning every read failure into `null`.

## 7. Explicitly Configuring Auth Mount and KV Mount in Spring Cloud Vault

The example below is for a Spring Boot/Spring Cloud Vault application using Kubernetes auth and loading KV v2 configuration:

```yaml
spring:
  config:
    import: vault://
  cloud:
    vault:
      uri: https://vault.example.internal:8200
      authentication: KUBERNETES
      kubernetes:
        role: payments-reader
        kubernetes-path: k8s-prod
        service-account-token-file: /var/run/secrets/kubernetes.io/serviceaccount/token
      kv:
        enabled: true
        backend: secret
        backend-version: 2
        application-name: payments-service
```

Mapping meaning:

| Property | Effect on Data or Path |
| --- | --- |
| `uri` | Vault base URL for all requests |
| `authentication` | Selects `ClientAuthentication` logic; here Kubernetes |
| `kubernetes.role` | JSON `role` value in the login request |
| `kubernetes.kubernetes-path` | Auth mount, producing URL `/v1/auth/k8s-prod/login` |
| `kubernetes.service-account-token-file` | Where the client reads the JWT, **not** a Vault mount |
| `kv.backend` | Secrets engine mount `secret` |
| `kv.backend-version` | Indicates KV v2 so the client builds the `/data/` API path properly |
| `kv.application-name` | Configuration context name used when Spring Cloud Vault auto-creates property sources |

In Spring Cloud Vault Config Data, `spring.config.import: vault://` requests loading property sources from Vault as configured. Manually using `VaultTemplate` to read the `payments` key is a separate path: property sources for the application context may query paths based on application name, default context, and active profiles. **Do not assume** `kv.application-name: payments-service` automatically reads `secret/data/payments`; normally it relates to the `payments-service` context and profile variants. Verify the exact path accessed based on the API you are using.

If the actual auth mount is `kubernetes`, update `kubernetes-path` to match. If the secret mount is `finance`, change `kv.backend` or the `opsForKeyValue` argument accordingly. Changing the role name does **not** change the mount; changing the mount name does **not** grant policies.

For projects using only Spring Vault Core, the `ClientAuthentication`, `SessionManager`, and `VaultTemplate` beans must be configured with the exact endpoints/paths per the resolved library version's API. The properties above belong to **Spring Cloud Vault** and have no effect unless the application uses that integration.

## 8. How Does the Path Chain Change with Transit or PKI?

After login, the **`X-Vault-Token`** header remains the same; only the secrets engine path and payload change per engine.

### Transit Encryption

```http
POST /v1/transit/encrypt/orders HTTP/1.1
Host: vault.example.internal:8200
X-Vault-Token: vault-token-for-test-only
Content-Type: application/json

{"plaintext":"cGF5bG9hZC1mb3ItdGVzdA=="}
```

```json
{"data":{"ciphertext":"vault:v1:FAKE_CIPHERTEXT"}}
```

`orders` is the **Transit key name**, not an auth role, KV key, or AppRole. Plaintext sent to Transit encrypt is normally Base64-encoded per the API; the returned `ciphertext` is prefixed with `vault:v1:` per the key version. Transit does not "store ciphertext in KV" unless the application explicitly chooses to store it there.

### PKI Certificate Issuance

```http
POST /v1/pki_int/issue/short-lived HTTP/1.1
Host: vault.example.internal:8200
X-Vault-Token: vault-token-for-test-only
Content-Type: application/json

{"common_name":"payments.internal.example","ttl":"1h"}
```

The PKI response may contain `data.certificate`, `data.issuing_ca`, `data.ca_chain`, `data.serial_number`, and a private key if using an issue API that generates the key in Vault. This is **highly sensitive data**: never log the private key or full response. Policy configuration requires permission on `pki_int/issue/short-lived`; permission to log in at `auth/k8s-prod/login` does not automatically grant PKI issuance rights.

### Dynamic Secrets and Leases

The Database secrets engine can return `lease_id`, `lease_duration`, and `renewable` at the **outer level** of the response alongside the credentials inside `data`. A dynamic secret's lease and the Vault client token's TTL are two separate lifecycles. Successfully rotating the login token does **not** guarantee previously issued database credentials are renewed or remain valid.

## 9. What Passes Through Login vs. Session Manager?

A simple way to audit data flow is to classify it by stage:

| Stage | Data Present | Where Sent or Stored | Rule |
| --- | --- | --- | --- |
| Before login | JWT, role ID/Secret ID, IAM signed request, or client certificate | Auth client → auth endpoint or TLS handshake | Never print secrets; TLS required in production |
| During login | `role`, `jwt`, `role_id`, `secret_id`, etc., per auth method | JSON body or certificate at TLS layer | Each auth backend has its own schema |
| After login | `auth.client_token`, TTL, renewable, policies | `SessionManager` | Token should not be manually copied into static caches |
| During business requests | `X-Vault-Token`, engine-specific endpoint and payload | `VaultTemplate` → Vault | Policy governs path and capabilities |
| Renewal | Current token and TTL metadata | `auth/token/renew-self` | Succeeds only when token is eligible for renewal |
| Re-login | Still-valid source credentials | `auth/<mount>/login` | May mint a new token; do not use an old token as default credentials |

With `LifecycleAwareSessionManager`, a renewable token can be renewed on schedule. If the token is no longer usable and the auth method permits, the next token acquisition can perform a fresh login. **Do not assume every HTTP `403` from KV will automatically trigger re-login and retry**: it may simply be a missing policy permission, or a token revoked before the manager detected it via renewal.

On the other hand, a static token configured via `TokenAuthentication` has no credential source to mint another token: calling `login()` again still returns the same supplied token. True re-login requires a workload authentication method capable of requesting a new token.

## 10. Classifying Errors by Step and Path

Never read an HTTP status code while ignoring **which URL returned the error**:

| Where It Occurs | Common Symptom | How to Diagnose |
| --- | --- | --- |
| JWT/credential file | Unreadable file, expired credential, OS permission denied | Check volume mount, read permissions, rotation mechanism, and credential source |
| `/v1/auth/k8s-prod/login` | `400`/`403` | Role missing/mismatched with JWT, wrong auth mount, rejected by Vault auth plugin |
| `/v1/auth/k8s-prod/login` | `404` | Auth mount/path may be wrong or not enabled; inspect actual mount path |
| `/v1/secret/data/payments` | `404` | Key/version does not exist, wrong mount or KV v2 path |
| `/v1/secret/data/payments` | `403` | Token valid but lacks `read`, or token has expired; classify further |
| `/v1/auth/token/renew-self` | `403` | Token no longer eligible for renewal or was revoked |
| Any HTTPS endpoint | TLS certificate/hostname error | Inspect truststore, certificate chain, SANs, and endpoint URL |
| `/v1/transit/encrypt/orders` | `403`/`404` | Incorrect Transit policy, key name, or engine mount |
| `/v1/pki_int/issue/short-lived` | `403`/`400` | Policy permission or certificate attributes violate PKI role |

A classic mistake is writing a policy:

```hcl
path "secret/payments" {
  capabilities = ["read"]
}
```

while the actual request to KV v2 is:

```text
GET /v1/secret/data/payments
```

For KV v2, a data-read policy normally requires the path containing `data/`:

```hcl
path "secret/data/payments" {
  capabilities = ["read"]
}
```

Do not fix a `403` by giving the workload a broad `secret/*` policy or forcing repeated automatic re-logins. Pinpoint the exact endpoint, capability, and auth role being granted.

## 11. Testing the Data Flow with Minimal Responses

To run a Spring Vault **HTTP contract test**, you can set up a fake Vault server and verify requests in order. Example scenario:

```text
1. POST /v1/auth/k8s-prod/login
   request: {"role":"payments-reader","jwt":"fake-jwt-for-test"}
   response: 200 {"auth":{"client_token":"token-a","lease_duration":3600,"renewable":true}}

2. GET /v1/secret/data/payments
   header: X-Vault-Token: token-a
   response: 200 {"data":{"data":{"username":"demo","password":"fake-only"},"metadata":{"version":1}}}

3. POST /v1/auth/token/renew-self  [if the test scenario requires renewal]
   header: X-Vault-Token: token-a
   response: 200 {"auth":{"client_token":"token-a","lease_duration":3600,"renewable":true}}
```

In the test scenario, configure the metadata endpoint/JWT source using the mocking approach appropriate for your Spring Vault version; `fake-jwt-for-test` is not valid against a real auth backend. If using WireMock for Vault, **be sure to verify URL, HTTP method, JSON body, headers, and ordering**; merely mocking a service to return `VaultResponse` does not prove login sent the right role and path.

Test matrix:

| Case | Changed Input | What to Assert |
| --- | --- | --- |
| Successful Kubernetes login | Mock JWT + valid role | Client sends `POST /auth/k8s-prod/login`; token is passed to next request |
| Auth mount renamed | `k8s-prod` → `k8s-stage` | Login URL updates accordingly; role is not appended to URL |
| Role mismatch | `payments-reader` → rejected role | No KV request after failed login |
| Missing JWT or missing file | Wrong ServiceAccount path | Does not send request with empty JWT or log JWT |
| KV backend changed | `secret` → `finance` | KV URL updates accordingly; login mount remains unchanged |
| KV v1/v2 | Change backend-version | Client uses `/data/` properly for v2 and parses the right response envelope |
| Vault token invalidated | Stub renew failure then re-login | Subsequent request uses the new token once session manager re-authenticates |
| ACL lacks permission | KV returns `403` | Does not retry login infinitely; classified as policy/path error |
| Transit/PKI | Change endpoint and payload | Same token, but distinct permissions and data structures per engine |
| Concurrent requests | Multiple operations needing a session | Does not accidentally trigger multiple auth flows or leak tokens across separate caches |

For a true **integration test**, run a test Vault instance with Kubernetes auth properly configured or an equivalent test auth method, attach a least-privilege policy, create a KV mount, and verify the sequence login → read secret → renew/re-login → read again. HTTP mocks cannot prove that Vault accepts the JWT or actually enforces policies.

## 12. Diagnostic Hints While Protecting Secrets

When investigating why an authentication flow stopped, structured logs can record:

```text
auth_method=kubernetes
auth_mount=k8s-prod
auth_role=payments-reader
stage=auth.login
http_status=403
outcome=denied
correlation_id=<NON_SECRET_ID>
```

These fields are only illustrative; even roles or namespaces may be considered sensitive depending on organizational policy. **Never** log `jwt`, `secret_id`, IAM signed requests, `X-Vault-Token`, private keys, raw auth JSON, or secret values. For failed requests, use status codes, stage, sanitized paths, and timing to diagnose.

A good trace shows **credential load → login endpoint → token issuance → secret endpoint → renew/re-login**, without exposing credential values. In monitoring tools, never attach tokens or Secret IDs as metric labels, as doing so leaks data and causes severe metric cardinality explosion.

## 13. Hands-On Exercise

**Scenario:** Service `payments-service` runs on Kubernetes, Vault auth mount is `k8s-prod`, role is `payments-reader`, KV v2 mount is `secret`, key is `payments`; the service also needs Transit encryption with key `orders`.

1. Diagram the steps from the ServiceAccount JWT file to `VaultTemplate`; label each arrow with the data transferred and the component holding it.
2. Write the Kubernetes login body; explain why `role` belongs in the JSON while `k8s-prod` belongs in the URL.
3. Configure Spring Cloud Vault including `uri`, `authentication`, `kubernetes.role`, `kubernetes.kubernetes-path`, `kv.backend`, and `kv.backend-version`.
4. Using `VaultOperations.opsForKeyValue("secret", KV_2).get("payments")`, write the exact HTTP path and create a minimal `data.data` JSON response.
5. Add a Transit request `/v1/transit/encrypt/orders`; identify which data is reused from authentication and which data changes.
6. Test scenarios for login `403`, KV `403`, KV `404`, and token renewal `403`; identify the step and cause to inspect for each failure.
7. Simulate token A expiring, re-authenticating to obtain token B, and verify whether the next request uses token B while confirming no token/JWT is leaked in logs.

**Completion criteria:** learners distinguish file paths, auth mounts, secrets engine mounts, roles, and secret keys; state the exact request/response of each step; understand how `SessionManager` supplies tokens to `VaultTemplate`; and isolate authentication errors from policy or data errors.

## References

- [Spring Vault — Authentication](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault — VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
- [Spring Cloud Vault — Authentication](https://docs.spring.io/spring-cloud-vault/reference/authentication.html)
- [Spring Cloud Vault — KV Backend](https://docs.spring.io/spring-cloud-vault/reference/secret-backends.html)
- [HashiCorp Vault — Kubernetes Auth API](https://developer.hashicorp.com/vault/api-docs/auth/kubernetes)
- [HashiCorp Vault — AppRole Auth API](https://developer.hashicorp.com/vault/api-docs/auth/approle)
- [HashiCorp Vault — KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2)
- [HashiCorp Vault — Token Auth API](https://developer.hashicorp.com/vault/api-docs/auth/token)
