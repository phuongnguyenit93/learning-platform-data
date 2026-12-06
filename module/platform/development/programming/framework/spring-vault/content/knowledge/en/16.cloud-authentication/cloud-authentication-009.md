# GcpIamCredentialsAuthentication and Differences from the Legacy GCP API

## 1. Context and Objectives

In the **Cloud Authentication** chapter of **Spring Vault**, this lesson focuses on how a Java application uses `GcpIamCredentialsAuthentication` to log in to **HashiCorp Vault** with a **Google Cloud IAM service account** identity. This is the starting point for the application to use `VaultTemplate` / `VaultOperations` to read KV secrets, call Transit encryption, PKI, or manage leased secrets under Vault policies. The lesson also explains why `GcpIamAuthentication` and the legacy Google IAM API should be replaced by the **IAM Service Account Credentials API**.

By the end of this lesson, you will be able to:

- Explain the flow GCP IAM `signJwt` → Vault GCP auth → Vault token and distinguish the three credential types in that flow.
- Choose the right `GcpIamCredentialsAuthentication`, `GcpIamCredentialsAuthenticationOptions`, and dependencies matching your Spring Vault version.
- Configure Google ADC, JWT signing permissions, the Vault GCP role, and Vault policies following least privilege.
- Distinguish the new API, legacy API, and GCE authentication method, and plan a migration without interrupting secret access.
- Diagnose login errors, token lifecycles, reactive limitations, and design integration tests.

> **Scope:** This is **Vault GCP auth with a role of type `iam`**. Google Cloud IAM grants permission to call Google APIs, whereas **Vault policies** grant permission to read/write secrets in Vault. The two authorization systems are independent; successful authentication does not mean all secrets can be read.

## 2. How GCP IAM Authentication Works

A workload running on Google Cloud can obtain **Application Default Credentials (ADC)** from its runtime environment's identity. When logging in to Vault, the application does not send a Google OAuth access token directly to Vault. Instead, it uses Google credentials to ask the **IAM Service Account Credentials API** to sign a JWT for the service account, then submits that signed JWT to Vault.

```mermaid
sequenceDiagram
    participant App as Java / Spring Vault
    participant ADC as Google ADC
    participant IAM as IAM Credentials API
    participant Vault as Vault GCP auth
    participant KV as Vault KV v2

    App->>ADC: Obtain GoogleCredentials from workload
    ADC-->>App: Google credentials / OAuth2 access
    App->>IAM: signJwt(service account, claims)
    Note over IAM: Requires iam.serviceAccounts.signJwt
    IAM-->>App: signedJwt (signed JWT)
    App->>Vault: POST auth/gcp/login {role, jwt}
    Vault->>Vault: Verify signature, claims, and role binding
    Vault-->>App: Vault token + policies + TTL
    App->>KV: Read secret using Vault token
    KV-->>App: Secret if permitted by Vault policy
```

Credential layers appear at different stages:

| Component | What Is It Used For? | Who Verifies / Manages It? |
|---|---|---|
| Google ADC / OAuth 2 access token | Authenticates calls from the app to the IAM Credentials API | Google Cloud IAM; OAuth token lifetime must be managed |
| Signed JWT from `signJwt` | Proves a specific service account to Vault GCP auth | Vault verifies JWT, expiration, signing key, and role binding |
| Vault token received from `auth/gcp/login` | Attached to `VaultTemplate` requests to read or manipulate secrets | Vault and Spring Vault session manager; governed by Vault TTL, policies, revocation |

The Google-signed JWT is **login proof**, not a Vault token for calling `secret/data/...`. Conversely, a Vault token grants no permissions to call Google APIs.

### Claims and Validity Lifetime

For Vault role `orders-reader` and service account `orders-api@sample-project.iam.gserviceaccount.com`, the signed JWT has a minimal payload similar to:

```json
{
  "sub": "orders-api@sample-project.iam.gserviceaccount.com",
  "aud": "vault/orders-reader",
  "exp": 1793000000
}
```

The `exp` above is merely an illustrative timestamp and must **not** be used literally in practice. When sending a real request, `exp` must be computed as a future Unix time (seconds) within the Vault role's `max_jwt_exp` limit. The default is typically **15 minutes**; the maximum limit for an IAM JWT in this role is **1 hour**. Clock skew between the workload and servers can also cause JWT rejection.

`GcpIamCredentialsAuthentication` builds the JWT and calls the signing API; ordinary applications do not need to construct or store signed JWTs themselves. If manually calling `signJwt` to troubleshoot, never log the raw JWT or response.

## 3. How the New API Differs from the Legacy GCP API

There are two Spring Vault classes with similar names that call **two different Google APIs**.

| Aspect | Legacy Approach | Preferred New Approach |
|---|---|---|
| Spring Vault authentication | `GcpIamAuthentication` | `GcpIamCredentialsAuthentication` |
| Options configuration | `GcpIamAuthenticationOptions` | `GcpIamCredentialsAuthenticationOptions` |
| Google JWT-signing API | Legacy IAM API | IAM **Service Account Credentials** API |
| Typical HTTP URL | `iam.googleapis.com/v1/projects/-/serviceAccounts/...:signJwt` | `iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/...:signJwt` |
| Typical Java dependency | `com.google.apis:google-api-services-iam` with Google auth library | `com.google.cloud:google-cloud-iamcredentials` with compatible managed dependencies |
| Google credentials | Depends on legacy Google IAM API / `GoogleCredential` | `com.google.auth.oauth2.GoogleCredentials` |
| Status | Legacy Google IAM `signJwt` API and `GcpIamAuthentication` are deprecated | Spring Vault's replacement mechanism; uses the current JWT signing API |
| Vault side | `gcp` auth mount, `iam`-type role | **Still the same Vault GCP auth mount and `iam`-type role** |

**The main difference is which API the client calls to sign the JWT**, not switching to another Vault auth method. The Vault endpoint remains `auth/<mount>/login`, which is `auth/gcp/login` in this example. Both send `role` and `jwt`, and Vault continues to enforce policies.

An easily confused detail: the Google method name **`projects.serviceAccounts.signJwt`** appears in both the legacy and new APIs. To tell them apart, inspect the **service host and library**:

```text
Legacy API:
  POST https://iam.googleapis.com/v1/projects/-/serviceAccounts/SA_EMAIL:signJwt

New API:
  POST https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/SA_EMAIL:signJwt

Vault login (identical):
  POST https://vault.example.internal/v1/auth/gcp/login
```

When configuring `serviceAccountId`, pass the service account email matching `bound_service_accounts` in the Vault role; `projects/-/serviceAccounts/` is the resource path used by Google's API, not the Vault role name.

### Legacy API and `GcpComputeAuthentication` Are Two Different Things

`GcpComputeAuthentication` (GCP GCE auth) reads an **instance identity JWT** from a VM/instance's metadata service, corresponding to a Vault role of type `gce`. It is **not** the successor to `GcpIamAuthentication` and does not use IAM Credentials `signJwt`. If a system uses a `gce` role, do not switch to `GcpIamCredentialsAuthentication` just because you see the keyword "GCP"; re-evaluate identity bindings and role type first.

## 4. Preparing Google Cloud and Vault

### 4.1. Google Cloud Side

Example using workload `orders-api` and service account:

```text
Project:            sample-project
Service account:    orders-api@sample-project.iam.gserviceaccount.com
Vault auth mount:   gcp
Vault auth role:    orders-reader
Vault KV v2 mount:  secret
KV logical path:    orders/prod/partner-api
```

Ensure the following:

1. The workload obtains ADC for the **right service account**. On GCE, Cloud Run, GKE, or environments using Workload Identity Federation, ADC mechanisms differ; verify the actual identity rather than inferring from deployment names.
2. Enable the **IAM Service Account Credentials API** (`iamcredentials.googleapis.com`) for the relevant project; the base IAM API may also be needed depending on Vault configuration.
3. The principal signing the JWT holds **`iam.serviceAccounts.signJwt` on the target service account**. Built-in role `roles/iam.serviceAccountTokenCreator` includes this permission, though it is fairly broad. Grant it only on the specific service account (or use a custom role with exact permissions), and avoid granting it project-wide unnecessarily.
4. If ADC returns user credentials, impersonation, or Workload Identity, specify the target service account email explicitly. Having a valid OAuth access token **does not automatically** grant `signJwt`.
5. Avoid issuing static JSON service account keys when workloads can use environment-attached identities. Never commit JSON keys or base64-encoded keys to repositories; base64 is **not** encryption.

**Separating permissions on both sides:** the application's principal calling `signJwt` needs Google IAM permission. On the **Vault server** side, verifying identity requires appropriate Google Cloud permissions/credentials to inspect service accounts and public signing keys. For `iam` roles, Vault docs list related permissions such as `iam.serviceAccounts.get` and `iam.serviceAccountKeys.get`; there is no need to grant the Vault server permission to sign JWTs on the app's behalf.

### 4.2. Vault Side

The following commands are executed by a **Vault operator with admin privileges**, not inside the Java application:

```shell
# Only needs to be enabled once at the corresponding auth mount.
vault auth enable -path=gcp gcp

# Bind the exact service account; use a policy reading only one illustrative secret.
vault write auth/gcp/role/orders-reader \
  type=iam \
  bound_service_accounts=orders-api@sample-project.iam.gserviceaccount.com \
  token_policies=orders-partner-read \
  max_jwt_exp=10m \
  token_ttl=20m
```

If the auth method is already enabled, do not re-run `vault auth enable`. Vault's GCP auth configuration, Vault service identity, and permissions to read Google keys must be set up appropriately for the infrastructure.

Policy `orders-partner-read` (HCL):

```hcl
path "secret/data/orders/prod/partner-api" {
  capabilities = ["read"]
}
```

Example command to write the policy from an operator-prepared HCL file:

```shell
vault policy write orders-partner-read orders-partner-read.hcl
```

Because `secret` is KV v2, the Vault policy must point to `secret/data/...`. In `VaultTemplate` / `VaultOperations` code, when calling `opsForKeyValue("secret", KV_2)`, the logical path is simply `orders/prod/partner-api`.

Using `bound_service_accounts` enforces identity control. Never set `*` when the workload uses a specific service account. `token_policies` restricts Vault permissions and can pair with constraints like TTL; this is a Vault-side policy, **separate** from Google Cloud's `roles/iam.serviceAccountTokenCreator`.

## 5. Java Configuration with `GcpIamCredentialsAuthentication`

### 5.1. Dependencies

At minimum, you need Spring Vault and the Google Cloud IAM Credentials library compatible with your version. Maven example (versions managed via a project BOM or dependency management):

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.vault</groupId>
        <artifactId>spring-vault-core</artifactId>
    </dependency>
    <dependency>
        <groupId>com.google.cloud</groupId>
        <artifactId>google-cloud-iamcredentials</artifactId>
    </dependency>
</dependencies>
```

If no BOM manages these versions, select compatible versions explicitly. Do not swap the Spring Vault class while leaving the old `google-api-services-iam` dependency in place and expect the new API to work.

### 5.2. Spring Vault 4.1.x Example

The following example uses **Spring Vault 4.1.x**, featuring the newer `VaultClient`-based API. `AbstractVaultConfiguration` provides the `VaultTemplate` bean and session management; the app does not manually attach `X-Vault-Token` to every request.

```java
import java.io.IOException;
import java.net.URI;
import java.time.Duration;

import com.google.auth.oauth2.GoogleCredentials;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.GcpIamCredentialsAuthentication;
import org.springframework.vault.authentication.GcpIamCredentialsAuthenticationOptions;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class GcpVaultConfiguration extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        String vaultUri = getEnvironment()
                .getRequiredProperty("app.vault.uri");
        return VaultEndpoint.from(URI.create(vaultUri));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        try {
            GoogleCredentials adc =
                    GoogleCredentials.getApplicationDefault();

            var options =
                    GcpIamCredentialsAuthenticationOptions.builder()
                            .path("gcp")
                            .role("orders-reader")
                            .serviceAccountId(
                                "orders-api@sample-project.iam.gserviceaccount.com")
                            .credentials(adc)
                            .jwtValidity(Duration.ofMinutes(10))
                            .build();

            return new GcpIamCredentialsAuthentication(
                    options, vaultClient());
        } catch (IOException e) {
            throw new IllegalStateException(
                    "Unable to obtain Google Application Default Credentials",
                    e);
        }
    }
}
```

```yaml
app:
  vault:
    uri: https://vault.example.internal:8200
```

**Important points in this example:**

- `GoogleCredentials.getApplicationDefault()` obtains the Google identity via the runtime's **ADC chain**. On a developer machine it may resolve user credentials, differing from the production service account.
- `serviceAccountId(...)` pins the service account to sign for. This is especially useful when ADC is not a `ServiceAccountCredentials` instance capable of inferring the account ID automatically. The ADC principal must still hold signing permission on that target account.
- `path("gcp")` is **Vault's auth mount name**, not a secret path. If Vault mounts it at `gcp-prod`, configure the same value.
- `role("orders-reader")` is the **Vault auth role name**, not a Google IAM role.
- `jwtValidity(Duration.ofMinutes(10))` must not exceed the role's `max_jwt_exp=10m`. This is the JWT lifetime used for **login**, not the Vault token TTL (`token_ttl`).
- `vaultClient()` is the API provided by `AbstractVaultConfiguration` in Spring Vault 4.1.x. In older versions, constructors may take `RestOperations`/`restOperations()`; check version-matched Javadoc before copying.
- Configure TLS/CA trust and timeouts for Vault connections appropriately for your environment. Never disable TLS verification to work around certificate errors.

**Builder method name note:** the Javadoc for `GcpIamCredentialsAuthenticationOptionsBuilder` declares `credentials(GoogleCredentials)` (plural). Some prose examples may show `credential(...)`; when compiling, follow the actual API of your version. The example above uses `credentials(...)` matching the reference API.

### 5.3. Using `VaultTemplate` After Login

Business use cases do not need to know how the JWT was signed. Once Spring Vault obtains a Vault token, the app reads secrets normally:

```java
import java.util.Map;
import org.springframework.stereotype.Repository;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

@Repository
public class PartnerCredentialRepository {

    private final VaultOperations vault;

    public PartnerCredentialRepository(VaultOperations vault) {
        this.vault = vault;
    }

    public String readPartnerApiKey() {
        VaultResponse response = vault
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("orders/prod/partner-api");

        Map<String, Object> data =
                response == null ? null : response.getData();
        if (data == null || !(data.get("apiKey") instanceof String apiKey)
                || apiKey.isBlank()) {
            throw new IllegalStateException(
                    "Missing partner access key configuration");
        }
        return apiKey;
    }
}
```

`VaultOperations` is an interface; in the configuration above, Spring Vault creates `VaultTemplate`, a common implementation. The Java snippet uses pattern matching for `instanceof`; adjust syntax if your project runs an older Java version. Never log `apiKey`, signed JWTs, or Vault tokens.

## 6. When Using Spring Cloud Vault

Spring Cloud Vault lets you configure authentication via properties, for example:

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.example.internal:8200
      authentication: GCP_IAM
      gcp-iam:
        gcp-path: gcp
        role: orders-reader
        jwt-validity: 10m
        service-account-id: orders-api@sample-project.iam.gserviceaccount.com
```

This configuration selects **GCP IAM** at the Spring Cloud Vault level. However, **do not assume solely from `authentication: GCP_IAM` that a specific Spring Cloud Vault version uses the newer `GcpIamCredentialsAuthentication`**. Some Spring Cloud Vault documentation still refers to the legacy `google-api-services-iam` dependency and `GcpIamAuthentication`. When migrating to the new signing API, check the actual source/runtime and the deployed Spring Cloud Vault ↔ Spring Vault version pair. If supplying a custom `ClientAuthentication` bean, inspect auto-configuration to avoid two conflicting authentication/session flows.

Never configure `credentials.location: classpath:credentials.json` in production apps when the environment supports ADC via workload identity; baking JSON keys into artifacts widens exposure. For local runs, use scoped development credentials and never reuse production identities.

## 7. Login Lifecycle, Sessions, and Reactive Limitations

### Three Independent Lifetimes

| Lifetime | Meaning | How It Is Managed |
|---|---|---|
| Google OAuth 2 access token | Authorizes calling IAM Credentials `signJwt` | Google's credentials library refreshes it per ADC mechanism |
| JWT from `signJwt` | Vault login proof, bounded by `exp` / `max_jwt_exp` | Newly signed when login is needed; not used as a secret-access token |
| Vault token | Authorizes Vault operations per policy and TTL | Spring Vault `SessionManager`, e.g., `LifecycleAwareSessionManager` managing renew/re-login |

Do not assume **`jwtValidity=10m`** makes the Vault token expire after 10 minutes. For example, if the Vault role sets `token_ttl=20m`, the Vault token's TTL is governed by Vault and can be renewed depending on token/policy properties. When a token is revoked or hits max lifetime and can no longer be renewed, the app must re-login through the session manager.

Configure a session manager instead of calling `login()` manually per business request or caching a Vault token permanently. Monitor Google credential refresh events, JWT signing errors, Vault login errors, renewal failures, and secret access errors by **error code**, without collecting tokens or payloads.

### Synchronous API and Reactive Stacks

Per Spring Vault documentation, `GcpIamCredentialsAuthentication` calls Google IAM Credentials via a **synchronous API** and **does not support `AuthenticationSteps`**. This matters when using `ReactiveVaultTemplate` or non-blocking WebFlux pipelines: never assume you can drop this class transparently into a reactive authentication stack. If architecture requires end-to-end non-blocking behavior, choose an authentication method supported by the reactive stack or design a dedicated blocking boundary and load-test it; never execute synchronous Google calls directly on the event loop.

## 8. Migration Procedure from `GcpIamAuthentication`

For existing applications using legacy GCP IAM auth:

1. **Inventory:** Identify Spring Vault and Spring Cloud Vault versions, where `ClientAuthentication` is constructed, auth mount, Vault role/policies, service account name, and current Google API dependencies.
2. **Verify Google side:** Enable the IAM Credentials API, verify ADC per environment and `iam.serviceAccounts.signJwt` on the service account actually signing JWTs; distinguish caller permissions from Vault server verification permissions.
3. **Swap implementation:** Replace `GcpIamAuthentication` → `GcpIamCredentialsAuthentication` and its options class. Use `GoogleCredentials`, `com.google.cloud:google-cloud-iamcredentials`, the `credentials(...)` builder method, and the version-appropriate constructor.
4. **Keep Vault auth role unchanged where appropriate:** Since payloads still go to `auth/gcp/login` with an `iam`-type role, do not needlessly recreate mounts or broaden policies. Adjust only if the permitted login identity actually changes.
5. **Verify TTL/claims:** Align `jwtValidity` with `max_jwt_exp`; verify `sub`, `aud=vault/<role>`, and system clock synchronization.
6. **Staged rollout:** Test fresh login, reading an authorized secret, denial on an unauthorized secret, session refresh, and error telemetry; roll out gradually while watching metrics.
7. **Remove legacy artifacts:** Once all deployments confirm no dependency on the old API, remove legacy dependencies, code paths, and unneeded configurations/keys.

You do not need to rotate all KV secrets merely because the Google JWT-signing API changed: this change sits in the **authentication flow**. However, if migration changes the service account or Vault policies, re-evaluate permissions and existing sessions.

## 9. Common Errors and Troubleshooting

| Symptom | Possible Cause Group | How to Isolate |
|---|---|---|
| `GoogleCredentials.getApplicationDefault()` fails | Workload lacks ADC, or env var points to a nonexistent file | Check runtime identity source, file/metadata permissions; avoid printing keys |
| Google returns `403 PERMISSION_DENIED` on `signJwt` | Caller lacks `iam.serviceAccounts.signJwt` on target SA | Check ADC principal, target `serviceAccountId`, and IAM bindings on the **service account** |
| Google `404` / API disabled | Wrong service account ID, IAM Credentials API disabled, or wrong project | Check `projects/-/serviceAccounts/<email>` resource and API enablement |
| JWT signed, yet Vault `auth/gcp/login` rejects | Wrong `aud`/`sub`/`exp`, missing role, low `max_jwt_exp`, or Vault cannot verify key | Check `path`, `role`, bound SA, system clock, and Vault GCP auth config |
| Login succeeds, yet KV returns `403` | Vault token lacks policy for the exact secret path | Check `token_policies` and `secret/data/...` for KV v2 |
| `401/403` after running for some time | Vault token expired, revoked, or renew/re-login failed | Check session manager, TTL, authentication events, and networking |
| Frequent `429` or timeouts from Google | API quotas, thundering-herd restarts/retries, network issues | Bound retries with backoff/jitter, avoid logging in per request, monitor quotas |
| Java cannot find `credentials(...)` class/method | Mixed Spring Vault / Google dependency versions, or snippet copied from another version | Check version-matched Javadoc and dependency tree |
| Reactive flow blocks | GCP IAM Credentials implementation performs synchronous calls | Check `AuthenticationSteps` and appropriate scheduler/client architecture |

A helpful diagnostic sequence is **Google ADC → Google JWT signing → Vault login → Vault policy → Vault secrets engine**. Stop at the first failing stage rather than changing IAM bindings and Vault policies simultaneously. Tag sanitized metrics, logs, and traces with `auth_method=gcp_iam`, `stage=google_sign_jwt|vault_login|vault_access`, error codes, latencies, and login/renewal success rates. Never place signed JWTs, service-account keys, Google OAuth tokens, or Vault tokens into metric/trace labels.

## 10. Integration Testing and Practice Scenarios

Unit tests for business classes can mock `VaultOperations` without real Google Cloud access. For the login layer, mock the Google IAM Credentials transport or use a fake `ClientAuthentication` to test how higher layers handle Vault tokens; those tests **do not prove** real IAM bindings or Vault roles are correct.

Integration tests in an isolated environment should verify:

1. The test workload's ADC genuinely receives the expected identity and can sign a JWT with granted permissions, without using production keys.
2. The Vault auth method is enabled and role `orders-reader` binds the exact service account; the signed JWT has valid `aud`, `sub`, and `exp`.
3. With the returned token, `VaultOperations` reads `orders/prod/partner-api` (KV v2) successfully while reads on out-of-policy keys are denied.
4. Explicitly test two failure modes: remove `signJwt` permission in the test environment, and change `bound_service_accounts` to another account. Both must fail at **two distinct stages**.
5. Test clock skew / `jwtValidity` exceeding `max_jwt_exp`, IAM Credentials API outages, Vault timeouts, Vault token expiration/revocation, and recovery.
6. Confirm logs, traces, and metrics contain no Google access tokens, signed JWTs, Vault tokens, or plaintext secrets.

**Applied exercise:** A `billing-api` running on GKE uses `GcpIamAuthentication` and `google-api-services-iam`. After upgrading, `signJwt` returns `403`, while the service continues accessing other Google APIs normally. Explain why a valid OAuth access token does not prove `iam.serviceAccounts.signJwt` permission; identify the workload principal and target service account; propose a least-privilege IAM binding; and write a test case where Vault login succeeds while KV read is denied by Vault policy.

A complete answer clearly separates the **Google principal signing the JWT**, the **authenticated Google service account**, the **Vault GCP auth role**, and the **Vault token policy**. These four elements work together to grant secret access without over-privileging.

## 11. Official References

- [Spring Vault — Authentication Methods, GCP-IAM authentication](https://docs.spring.io/spring-vault/reference/vault/authentication.html): auth flow and distinguishing new/legacy implementations.
- [Spring Vault — GcpIamCredentialsAuthentication Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/GcpIamCredentialsAuthentication.html): constructors and synchronous behavior.
- [Spring Vault — GcpIamCredentialsAuthenticationOptionsBuilder Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/GcpIamCredentialsAuthenticationOptions.GcpIamCredentialsAuthenticationOptionsBuilder.html): `credentials`, `serviceAccountId`, `path`, `role`, `jwtValidity`.
- [HashiCorp Vault — Google Cloud auth method](https://developer.hashicorp.com/vault/docs/auth/gcp): JWT claims, verification, permissions, and roles.
- [HashiCorp Vault — Google Cloud auth HTTP API](https://developer.hashicorp.com/vault/api-docs/auth/gcp): `bound_service_accounts`, `token_policies`, `max_jwt_exp`.
- [Google — IAM Credentials API signJwt](https://cloud.google.com/iam/docs/reference/credentials/rest/v1/projects.serviceAccounts/signJwt): new JWT-signing API and `iam.serviceAccounts.signJwt` permission.
- [Google — Legacy IAM API signJwt (deprecated)](https://cloud.google.com/iam/docs/reference/rest/v1/projects.serviceAccounts/signJwt): legacy API to migrate away from.
- [Spring Cloud Vault — Authentication methods](https://docs.spring.io/spring-cloud-vault/reference/authentication.html): `GCP_IAM` properties; verify runtime/version when migrating.
