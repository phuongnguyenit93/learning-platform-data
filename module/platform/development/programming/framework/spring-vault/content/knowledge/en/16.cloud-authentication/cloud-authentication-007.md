# GCP GCE and Proving Identity from Metadata in Spring Vault

A Java application running on **Google Compute Engine (GCE)** needs to read KV secrets, use Transit encryption, or issue PKI certificates from **HashiCorp Vault** via **Spring Vault** (e.g., `VaultTemplate`). Instead of embedding a static Vault token or a service account JSON key into the application, you can use **Vault GCP authentication of type GCE**: the application fetches a **Google-signed identity JWT** from the VM's metadata server, sends that JWT to Vault to prove its identity, and receives a **Vault client token** carrying Vault-assigned policies and TTL.

This lesson belongs to the **Cloud Authentication** chapter and explains the GCE identity mechanism, authentication constraints, sample configurations and test commands, Spring Cloud Vault/Spring Vault integration, troubleshooting, monitoring, and integration testing. The focus is on **GCE identity from metadata**; Vault IAM auth, Kubernetes auth, and Google OAuth access tokens are separate mechanisms that must be distinguished.

## 1. Which Identity Is Used to Log In?

| Credential Type | Issuer | Purpose | Key Notes |
| --- | --- | --- | --- |
| **GCE instance identity JWT** | Google, via the GCE metadata server | Proves the GCE instance/workload to Vault GCP GCE auth. | Carries a Google signature, `aud`, `exp`, and instance-identifying claims. |
| **Google OAuth access token** | Google | Authorizes calls to Google Cloud APIs per service account permissions. | Cannot substitute for the identity JWT required by GCE auth. |
| **Vault client token** | Vault after successful login | Calls KV, Transit, PKI, etc. APIs per Vault policy. | Has its own TTL and renew/revoke lifecycle; not a Google token. |

These concepts form three separate layers:

1. **Google proves who the VM is** via an identity JWT issued at the metadata server.
2. **Vault decides whether that VM belongs to an admitted role**, based on signature, audience, expiration, project/zone, and other bindings.
3. **Vault policies govern business permissions** on secrets engines once the Vault token has been issued.

A JWT with a valid signature does not mean the VM can log in to every Vault role. A successful login also does not mean it can read every secret.

## 2. Authentication Flow from GCE Metadata to VaultTemplate

~~~mermaid
sequenceDiagram
    autonumber
    participant App as Java / Spring Vault on GCE
    participant Meta as GCE Metadata Server
    participant Auth as Vault GCP Auth
    participant Engine as KV / Transit / PKI
    App->>Meta: GET .../identity?audience=vault/orders-gce&format=full
    Note over App,Meta: Metadata-Flavor: Google
    Meta-->>App: Google-signed identity JWT
    App->>Auth: POST /v1/auth/gcp/login (role, jwt)
    Auth->>Auth: Verify signature, exp, aud, GCE claims, and role
    Auth-->>App: Vault token, policies, TTL, renewable
    App->>Engine: Call API with Vault token
    Engine-->>App: Secret / result / permission denied
~~~

**Detailed steps:**

1. The application on GCE calls the instance metadata endpoint with the `Metadata-Flavor: Google` header.
2. Google returns a signed identity JWT with a specific `audience`, typically `vault/<role-name>` for GCE auth.
3. Spring Vault sends `role` and `jwt` over HTTPS to `/v1/auth/gcp/login` or a custom configured auth mount.
4. Vault verifies JWT validity and role bindings such as project/zone, then issues a Vault token.
5. The client uses the Vault token to call secrets engine APIs. When the token expires, an appropriate session manager can renew it or re-authenticate with a new JWT.

**Security boundary:** the metadata server only serves within a valid GCE environment; HTTP to metadata is a platform-provided internal access path. Traffic from the application to Vault must use HTTPS with TLS certificate verification. Never print identity JWTs or Vault tokens to logs, consoles, traces, or monitoring systems.

### Audience and Proving the Right Target

For Vault role `orders-gce`, the identity token request typically uses:

~~~text
audience=vault/orders-gce
~~~

The `aud` claim binds the token to its intended recipient. A JWT issued for `vault/another-role` should not work to log in to role `orders-gce`. The `exp` claim imposes a short lifetime on the identity proof; the client must fetch a fresh JWT if it needs to re-login after the prior JWT expires.

## 3. Prerequisites

Assume:

- A GCE VM runs `orders-api` in project `prod-orders-123` in zone `asia-southeast1-b`.
- The Vault API is reachable at `https://vault.internal.example:8200`, with valid DNS and a TLS certificate trusted by the JVM.
- The GCP authentication backend in Vault is mounted at `auth/gcp`.
- The application only needs to read KV v2 secret `secret/orders/config`.

On GCE, the VM needs an appropriately attached service account and reachability to the metadata server. Do not place a service account JSON private key file into the app to simulate GCE auth. For non-GCE environments (developer laptops, Cloud Run, or GKE Pods), metadata mechanisms and identity proofs can differ; never assume GCE auth works identically there.

On Vault, operators need permissions to configure auth methods, roles, and policies; calls to Google APIs may require permissions and verification settings suited to your deployment version. Before running commands in production, confirm parameter names against your actual Vault/plugin version.

### GCE Auth vs. IAM Auth

The same Vault GCP authentication method supports both **GCE** and **IAM** types, yet their proofs differ: GCE relies on an identity JWT carrying instance metadata; IAM relies on a signing/verification flow bound to an IAM identity. If an application runs on a GCE VM and needs project, zone, or instance constraints, GCE type usually fits. If running in Kubernetes, evaluate Kubernetes auth or the matching workload identity rather than assuming a Pod has its own GCE identity.

## 4. Configuring the GCP Auth Role and Vault Policy

### 4.1. Enable the Auth Method

The Vault administrator runs:

~~~bash
export VAULT_ADDR="https://vault.internal.example:8200"

# Enable only if the gcp auth mount does not yet exist.
vault auth enable -path=gcp gcp
vault auth list
~~~

The auth method can reside at a different mount path, such as `auth/gce-prod`. The login endpoint must then be adjusted accordingly; role name and mount path are independent.

### 4.2. Set Least-Privilege Permissions on KV v2

Policy file `orders-read.hcl`:

~~~hcl
path "secret/data/orders/config" {
  capabilities = ["read"]
}
~~~

Load the policy:

~~~bash
vault policy write orders-read orders-read.hcl
~~~

**Why `data`?** When KV version 2 is mounted at `secret/`, the API endpoint for reading secret `orders/config` is `secret/data/orders/config`; the policy must match that exact API path. If only `read` is needed, do not add `list`, `create`, `update`, or permissions on `transit/*` or `pki/*`.

### 4.3. Create a GCE Role Bound to Project and Zone

~~~bash
vault write auth/gcp/role/orders-gce \
  type="gce" \
  policies="orders-read" \
  bound_projects="prod-orders-123" \
  bound_zones="asia-southeast1-b"
~~~

This example defines a role accepting only VMs from the specified project/zone and issuing tokens with policy `orders-read`. If multiple VMs or applications run in the same project/zone, add tighter constraints supported by the plugin and separate roles per environment/workload. A broad project alone does not provide app-level isolation.

Read back the role:

~~~bash
vault read auth/gcp/role/orders-gce
vault policy read orders-read
~~~

When verifying, inspect the actual policies assigned by the role; do not rely solely on the name `orders-read`.

## 5. Fetching the GCE Identity JWT from the Metadata Server

The GCE metadata server has the hostname:

~~~text
metadata.google.internal
~~~

Endpoint returning the identity token for the default service account attached to the VM:

~~~http
GET /computeMetadata/v1/instance/service-accounts/default/identity?audience=vault/orders-gce&format=full
Host: metadata.google.internal
Metadata-Flavor: Google
~~~

- `Metadata-Flavor: Google` is a required metadata server header indicating an intentional metadata query.
- `default` is the service account alias in VM metadata, not the Vault role name.
- `audience=vault/orders-gce` must align with the role used during Vault login.
- `format=full` requests extended GCE instance-identifying claims, such as project, zone, or instance ID, for GCE-type verification.

From the VM itself, test:

~~~bash
export VAULT_ROLE="orders-gce"

GCE_ID_TOKEN="$(
  curl -fsS --get \
    -H 'Metadata-Flavor: Google' \
    --data-urlencode "audience=vault/$VAULT_ROLE" \
    --data-urlencode 'format=full' \
    'http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/identity'
)"

test -n "$GCE_ID_TOKEN" && echo "Received identity JWT"
~~~

Never run `echo "$GCE_ID_TOKEN"`, write the token to log files, or paste it into external JWT decoder websites. If you need to inspect `aud`, `exp`, `iss`, `google.compute_engine.project_id`, `zone`, or `instance_id` claims, do so in a controlled internal tool and scrub sensitive values before logging. **Base64-decoding the payload does not verify the signature**; Vault must verify the token through its own trust chain.

### If Metadata Does Not Respond

Check whether the app is actually running on a GCE VM, DNS/routing to `metadata.google.internal`, required headers, the VM's attached service account, and the identity endpoint. Unreachable metadata can stem from running outside GCE, network policies, wrong endpoints, or unsupported runtime environments; it is not yet related to Vault policies. Never use a self-signed JWT to "trick" validation, because it does not prove real GCE identity.

## 6. Exchanging the Identity JWT for a Vault Token

Default login endpoint:

~~~http
POST /v1/auth/gcp/login
Content-Type: application/json

{
  "role": "orders-gce",
  "jwt": "<identity JWT from metadata server>"
}
~~~

A successful response contains an `auth` object with `client_token`, `policies`, `lease_duration`, and `renewable` depending on configuration. This Vault token is used for business requests; the GCE JWT is solely authentication proof.

CLI example testing login **without printing the bearer token**:

~~~bash
export VAULT_ADDR="https://vault.internal.example:8200"
export VAULT_CA="/etc/vault/ca.pem"

jq -n \
  --arg role "$VAULT_ROLE" \
  --arg jwt "$GCE_ID_TOKEN" \
  '{role: $role, jwt: $jwt}' |
curl -fsS \
  --cacert "$VAULT_CA" \
  -H 'Content-Type: application/json' \
  --request POST \
  --data-binary @- \
  "$VAULT_ADDR/v1/auth/gcp/login" |
jq '{
  has_token: (.auth.client_token != null),
  policies: .auth.policies,
  ttl_seconds: .auth.lease_duration,
  renewable: .auth.renewable
}'

unset GCE_ID_TOKEN
~~~

Using `jq --arg` builds properly escaped JSON without passing the JWT directly in HTTP client command-line arguments. Never use `curl -v`, enable wire logs, or save the full login response: the request contains the identity JWT and the response contains the Vault token. In applications, let `ClientAuthentication` and `SessionManager` manage the credential lifecycle.

**If the auth mount differs from default**, such as `auth/gce-prod`, the endpoint must be `/v1/auth/gce-prod/login`. A 404 during login may simply be a wrong route/mount path.

## 7. Integrating Spring Cloud Vault and VaultTemplate

### 7.1. Configuring GCE Authentication for Spring Boot

For applications using **Spring Cloud Vault** with GCE auth support:

~~~yaml
spring:
  application:
    name: orders-api
  config:
    import: vault://
  cloud:
    vault:
      uri: https://vault.internal.example:8200
      authentication: GCP_GCE
      gcp-gce:
        role: orders-gce
      kv:
        enabled: true
        backend: secret
~~~

`spring.config.import: vault://` is the Config Data mechanism in corresponding Spring Boot/Spring Cloud Vault versions; older versions may use bootstrap. Check `GCP_GCE` and mount path property support in the exact version you use. The JVM needs a truststore trusting the Vault endpoint's CA (configurable via Spring Cloud Vault SSL settings or the underlying HTTP client).

The configuration above is a Spring Cloud Vault example. If constructing `VaultTemplate` manually with `spring-vault-core`, supply the proper `ClientAuthentication`, `RestOperations`/HTTP client, and `SessionManager`. Do not assume `spring.cloud.vault.*` properties automatically reconfigure a manually constructed `VaultTemplate`.

### 7.2. Java Reading KV v2 with VaultTemplate

After authentication, a service can use:

~~~java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrdersConfigurationReader {

    private final VaultTemplate vaultTemplate;

    public OrdersConfigurationReader(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public Map<String, Object> readConfiguration() {
        VaultResponse response = vaultTemplate
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("orders/config");

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Secret orders/config not found");
        }

        return response.getData();
    }
}
~~~

With `KV_2`, Spring Vault handles the KV v2 API format; Vault's policy must still grant `read` on `secret/data/orders/config`. If the app only needs Transit encryption, grant `update` on `transit/encrypt/<key-name>`, not decrypt unless needed. Likewise, PKI requires scoping issue permissions and TTLs per issuing role.

**Important:** the Java example does not manually fetch the JWT from metadata. Spring Vault/Spring Cloud Vault's authentication component handles that. Never store tokens in static fields, return secrets from public endpoints, or print Vault responses to logs.

## 8. Tokens, Leases, and VM Lifecycle Changes

The GCE identity JWT, Vault token, KV/dynamic secret leases, and PKI certificates each have separate lifetimes and renewal rules:

| Component | What Happens on Expiration? | Proper Handling |
| --- | --- | --- |
| GCE identity JWT | An expired JWT cannot be used for a new login. | Fetch a fresh identity JWT from metadata. |
| Vault client token | Calls to Vault are rejected once the token becomes invalid. | Renew if permitted or re-login with a fresh identity JWT. |
| Dynamic secrets lease | Dynamic credentials reach expiration or are revoked. | Renew/revoke/re-issue according to the engine. |
| PKI certificate | Certificates past `notAfter` are no longer valid. | Re-issue/rotate certificates per PKI policy. |

An active Vault token does not necessarily expire at the same time as the JWT used to create it. Conversely, a valid JWT does not guarantee a Vault token will be issued: the instance must match the role and active Vault policies.

In managed instance groups, replacement VMs may have a new `instance_id` and `instance_creation_timestamp`. If the role binds too tightly to old instance attributes, new VMs may be rejected. Design bindings compatible with rollout procedures while ensuring old Vault tokens/authorizations can be revoked when a workload is decommissioned.

## 9. Layer-by-Layer Error Diagnosis

| Symptom | Layer | What to Check |
| --- | --- | --- |
| `UnknownHostException: metadata.google.internal` | Metadata/DNS | Is the app running on GCE, and are metadata DNS/routes intact? |
| Metadata 403/404 or parameter error | Metadata | Endpoint, `Metadata-Flavor`, service account, audience, and environment. |
| Identity JWT received, login says invalid JWT/audience | Vault GCP auth | `aud=vault/<role>`, expiration, issuer, signature, clock skew, and exact role. |
| Login rejected due to bound constraints | Vault role | Project, zone, instance/service account, and configured role values. |
| `404 no handler for route` on login | Vault routing | Is GCP auth enabled, and is the mount path right? |
| `Connection refused`, timeout | DNS/TCP/network | Vault API hostname/port, routing, firewall, listener, and backend. |
| `SSLHandshakeException`, `PKIX path building failed` | TLS/JVM | CA in truststore, hostname SAN, Java HTTP client TLS config. |
| `/auth/gcp/login` succeeds, `KV read` returns 403 | Vault policy | Vault token's policies, KV v1/v2, `data` path segment, and capabilities. |
| 403 / token expired appears after running for a while | Session/token | TTL, renewal/reauth, SessionManager, VM replacement, and current permissions. |

**Do not conflate causes:** metadata errors occur *before login*; TLS errors occur *before Vault HTTP login*; GCP auth rejections occur *before receiving a Vault token*; KV 403s occur *after login*. Each category requires a different fix.

### Diagnostic Commands from Inside the GCE VM

~~~bash
# Metadata server: test reachability only, do not print the identity token.
curl -fsS -H 'Metadata-Flavor: Google' \
  'http://metadata.google.internal/computeMetadata/v1/instance/id' \
  -o /dev/null && echo "metadata reachable"

# Vault: test DNS, TCP, and TLS/HTTP in sequence.
getent ahosts vault.internal.example
nc -vz -w 3 vault.internal.example 8200

curl -sS --cacert /etc/vault/ca.pem \
  -o /dev/null \
  -w 'http_status=%{http_code}\n' \
  'https://vault.internal.example:8200/v1/sys/health'
~~~

`/v1/sys/health` can return non-200 codes when Vault is standby, sealed, or uninitialized; that already proves HTTP connectivity, so inspect Vault's status and load balancer path. If the JVM client still fails while `curl` works, compare the truststore, proxy settings, and actual HTTP client used by Java.

When logging errors, record only error type, non-sensitive API path, timestamp, and correlation ID. Avoid logging bearer tokens, login request bodies, response tokens, secret values, or private keys.

## 10. Practice Scenarios

### Scenario A: Spring Vault GCP_GCE Running on a Laptop

The app is configured for `GCP_GCE`, yet local development cannot reach `metadata.google.internal`. The issue is simply that the local environment lacks GCE identity. Unit tests should mock `ClientAuthentication` or the metadata adapter; real integration tests must run on staging GCE with a staging role. Never place production tokens into local config files.

### Scenario B: Valid JWT, Wrong VM Zone

Vault role `orders-gce` allows only `asia-southeast1-b`, whereas a new VM launches in `asia-southeast1-a`. Metadata still issues a valid JWT, yet the role rightly rejects it. Inspect the GCE claims from the verified JWT and compare with the role. Fix deployment/role configuration per approved policy rather than removing all constraints just to clear the error.

### Scenario C: Vault Login Works, Reading KV v2 Fails

The role attaches policy `orders-read`, but the policy mistakenly specifies `secret/orders/config`. The KV v2 API actually reads `secret/data/orders/config`, so Vault returns 403. Fix the exact path and re-test permissions instead of opening up all of `secret/*`.

### Scenario D: VM Replaced, Token Errors Appear Minutes Later

A new JWT can be fetched from metadata, yet the old Vault token has its own TTL and renewal schedule—or client re-authentication fails because the new instance no longer matches the role. Separate token renewal errors from GCE JWT retrieval and login errors; inspect `SessionManager`/TTL and sanitized logs, then run a rollout test.

## 11. Integration Testing and Safe Operations

Design tests in layers:

| Test Level | Implementation | What It Proves |
| --- | --- | --- |
| Unit | Mock metadata/auth adapter or `ClientAuthentication` and `VaultTemplate`. | Java request logic, mapping, timeouts, and error handling. |
| Vault integration | Test Vault instance with KV v2/policies and a controlled auth mechanism. | Secret engine paths, APIs, permissions, and Spring Vault mappings. |
| GCE end-to-end | Real staging GCE VM, real metadata, staging Vault GCP auth role. | Google-signed JWT is accepted by Vault, bindings match, and app receives permissions. |
| Negative tests | Wrong project/zone, wrong audience, expired JWT, wrong CA, policy missing read. | Each layer rejects properly without accidentally granting access. |
| Resilience | Token expiration, Vault failover, certificate rotation, VM replacement. | Renewal/reauth, timeouts, bounded retries, and error observability. |

**Never use a self-signed JWT to claim GCE auth integration has been tested.** Mocks validate application behavior, while verifying Google signatures and instance bindings requires real GCE/Vault or properly configured equivalent infrastructure.

Production operations require:

- **Protecting metadata:** restrict execution privileges on the VM, prevent SSRF, and control which workloads can reach the identity endpoint. No service account JSON key is needed when GCE metadata identity meets requirements.
- **Separating permissions:** Google IAM permissions on the service account and Vault policies are two separate authorization systems; apply least privilege to both.
- **Monitoring errors:** metadata failures, GCP login denials, token renew/reauth events, Vault 403s, and latency; strip tokens, JWTs, and secrets from logs/metrics/traces.
- **Protecting Vault TLS:** trust the right CA, verify hostnames/SANs, test cert rotation; never disable TLS validation to work around GCE auth issues.
- **Bounding retries:** metadata or networks can fail transiently, whereas `invalid JWT`, binding mismatches, and permission denied require config diagnosis—never infinite retries.

## 12. Self-Check Questions

1. What does the identity JWT from metadata prove? Can it replace a Vault token when calling `/v1/secret/data/orders/config`?
2. Why must `audience=vault/orders-gce` match the Vault role at login time?
3. If the VM logged in to Vault successfully but `VaultTemplate` gets 403 reading KV v2, which policy path format should you check?
4. Why can changing a VM's zone cause GCE auth to fail even though Google still issues a valid JWT?
5. Does an expired GCE JWT immediately expire an active Vault token that still has remaining TTL? When is a new JWT needed?
6. When migrating a workload from a GCE VM to a GKE Pod, what must be re-evaluated about cloud identity proof?

**Remember:** GCE metadata supplies **VM identity proof**, Vault GCP/GCE auth validates it against **role constraints**, Vault issues a **client token**, and **policies** govern reading KV, using Transit, or issuing PKI. Keeping these four steps distinct is foundational for implementing Spring Vault safely and troubleshooting accurately.
