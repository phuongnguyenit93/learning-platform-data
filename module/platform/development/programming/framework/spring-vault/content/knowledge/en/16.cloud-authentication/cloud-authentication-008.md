# GCP IAM Credentials API and JWT Signing for Service Accounts

In a Java application using **Spring Vault**, a workload running on Google Cloud can authenticate to HashiCorp Vault using a **Google Cloud IAM service account** identity. The workload calls the **IAM Service Account Credentials API** so Google signs a short-lived JSON Web Token (JWT), then sends that JWT to Vault. If the signature and Vault role constraints pass, Vault issues a **Vault client token** for the application to use via `VaultTemplate`.

This lesson belongs to the **Cloud Authentication** chapter of the **SPRING_VAULT** module. It focuses on calling `projects.serviceAccounts.signJwt`, designing the `sub`, `aud`, and `exp` claims, separating permissions between Google IAM and Vault, integrating `GcpIamCredentialsAuthentication` with Spring Vault, plus troubleshooting and safe practices.

> **Distinction:** The Google-signed JWT is identity proof to **log in to Vault**. The Vault client token issued by Vault **after authentication** is the credential used to read KV secrets, call Transit, PKI, or access other engines. Both token types have independent TTLs and permissions.

## 1. Why Use the IAM Credentials API Instead of a Private Key?

A service account represents a workload on Google Cloud. A traditional way to sign a JWT is downloading a JSON file containing the service account's private key and signing locally with a library. That creates a long-lived secret that must be stored, distributed, monitored, and rotated. If the private key leaks, anyone can impersonate the identity until the key is revoked.

With the **Service Account Credentials API**:

1. The workload obtains a Google OAuth access token via **Application Default Credentials (ADC)** or an equivalent Google authentication mechanism.
2. The caller has the `iam.serviceAccounts.signJwt` permission on the target service account.
3. Google signs the JWT with a **Google-managed key** and returns `signedJwt` and `keyId`; the application never needs to download a private key.
4. The application sends the JWT to Vault's `POST /v1/auth/gcp/login` endpoint along with the role name.
5. Vault verifies the JWT, service account, and role binding; only then does Vault issue a token with Vault ACL policies.

| Role | Function | Permission Source |
| --- | --- | --- |
| Calling principal | Asks Google to sign a JWT for a specific service account. | Google IAM permission `iam.serviceAccounts.signJwt` on the **target service account**. |
| Target service account | Identity proven by the JWT; may be the caller itself or an account permitted to be impersonated. | Service account IAM policy and Vault role constraints. |
| IAM Credentials API | Produces signatures using Google-managed keys. | Google Cloud service `iamcredentials.googleapis.com`. |
| Vault GCP auth method | Verifies service account, signature, claims, and role binding. | Vault role `type=iam`, `bound_service_accounts`. |
| Vault client token | Authorizes calls to secrets APIs. | Vault ACL policies attached to the token. |

If a caller signs on behalf of another service account, that is **impersonation** and must be tightly authorized. Google's `roles/iam.serviceAccountTokenCreator` role includes JWT signing and other credential-minting permissions. Bind the role only on the specific target service account rather than project-wide unless there is a special reason.

### 1.1. Connection Flow Between Java, Google, and Vault

```mermaid
sequenceDiagram
    participant App as Java Application
    participant GoogleAuth as ADC / Google OAuth
    participant IAM as IAM Credentials API
    participant Vault as Vault GCP auth
    participant Secret as KV / Transit / PKI
    App->>GoogleAuth: Obtain Google access token
    GoogleAuth-->>App: Google OAuth credential
    App->>IAM: signJwt(service account, payload)
    IAM-->>App: signedJwt, keyId
    App->>Vault: POST auth/gcp/login {role, jwt}
    Vault->>IAM: Verify service account / public keys
    IAM-->>Vault: Verification details
    Vault-->>App: auth.client_token and token TTL
    App->>Secret: VaultTemplate calls API with Vault token
    Secret-->>App: Result per ACL policy
```

Google verifies **signing authority** and JWT origin; Vault decides whether the identity may **log in to the role** and which secrets the post-login token can **read/write**. These are two separate permission boundaries.

## 2. Google APIs Commonly Confused with `signJwt`

| API / JWT Source | Output | When to Use |
| --- | --- | --- |
| `projects.serviceAccounts.signJwt` | Self-declared claims JWT signed by Google and returned in `signedJwt`. | **Vault GCP IAM role** `type=iam`. |
| `projects.serviceAccounts.generateAccessToken` | Google OAuth 2.0 access token. | Calling Google Cloud APIs, **not** the JWT expected by Vault IAM auth. |
| `projects.serviceAccounts.generateIdToken` | Google OIDC ID token for a specified audience. | Services authenticating with Google ID tokens; does not automatically replace `signJwt` in Vault IAM. |
| GCE metadata `.../identity` | Instance identity JWT. | **Vault GCP GCE role** `type=gce`, not the IAM role flow in this lesson. |
| JSON service account private key | Key material for app-side JWT signing. | Requires long-lived key management; prefer the managed signing API whenever possible. |

Vault GCP auth supports both `type=iam` and `type=gce`. The two role types verify different identity data: **IAM** proves a service account via `signJwt`; **GCE** uses a JWT fetched from instance metadata identity. Likewise, never take a GCE audience and apply it to IAM.

## 3. Calling `projects.serviceAccounts.signJwt` in the Right Format

### 3.1. Endpoint and Access Permissions

The current REST endpoint is:

```http
POST https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/payments-runtime@demo-project.iam.gserviceaccount.com:signJwt
Authorization: Bearer <GOOGLE_OAUTH_ACCESS_TOKEN>
Content-Type: application/json
```

In this URL:

- `projects/-/serviceAccounts/{ACCOUNT_EMAIL_OR_UNIQUE_ID}` identifies the **service account being signed for**, not necessarily the caller.
- The **`-` character is required** in `projects/-/` for the **IAM Service Account Credentials API**. Do not replace it with a project ID.
- The Google access token requires IAM permission `iam.serviceAccounts.signJwt` on the **target service account**. This permission is included in `roles/iam.serviceAccountTokenCreator`; tighter custom roles may be used if aligned with organizational policy.
- Supported OAuth scopes include `https://www.googleapis.com/auth/cloud-platform` or `https://www.googleapis.com/auth/iam`.
- The IAM Service Account Credentials API must be enabled in the relevant project, and the workload needs HTTPS connectivity to `iamcredentials.googleapis.com`.

This `Authorization` header carries the **Google OAuth access token** to call the Google API. After signing, **`signedJwt`** is what gets sent to Vault. Never use the OAuth access token in place of `jwt` in a Vault request.

### 3.2. JWT Claims for Vault GCP IAM

Suppose a Vault role named `payments-gcp-iam` is bound to service account `payments-runtime@demo-project.iam.gserviceaccount.com`. Minimum claims:

```json
{
  "sub": "payments-runtime@demo-project.iam.gserviceaccount.com",
  "aud": "vault/payments-gcp-iam",
  "exp": 1795600000
}
```

The `exp` value merely illustrates Unix timestamp format and **must not be reused**. On every signing call, the application must compute `exp` from the current time, such as `now + 600` seconds.

| Claim | Purpose | Rules |
| --- | --- | --- |
| `sub` | Email or ID of the service account named in the JWT. | Must match an account verified by Vault and bound to the role. |
| `aud` | Intended recipient per Vault GCP IAM convention. | **`vault/<VAULT_ROLE>`**, e.g., `vault/payments-gcp-iam`. |
| `exp` | JWT expiration time as NumericDate. | **Integer Unix timestamp in seconds**, greater than now and within the Vault role's limit. |
| `iat` | Issued-at timestamp, if included. | Helps record issuance time; does not replace `exp`. |

Per HashiCorp Vault documentation, the three claims **`sub`, `aud`, and `exp`** are the minimum required for the IAM method. With the **newer IAM Credentials API**, Google **does not automatically add `exp`** to the payload. If omitted, Google may still sign the payload, yet Vault will reject the login for missing an expiration time.

A Vault role has `max_jwt_exp`, **defaulting to 15 minutes with a maximum of 1 hour**. The IAM Credentials API allows `exp` up to 12 hours ahead, but that is the **Google API's** limit, not Vault's login limit. The JWT lifetime accepted by Vault must obey the **Vault role's** limit, typically **5–10 minutes** for logins.

**Common mistake:** using an `aud` like `http://vault/<role>` copied from GCE examples; with `type=iam` here, it must be exact `vault/<role>`.

### 3.3. The `payload` Field Must Be a JSON String

Request body sent to Google:

```json
{
  "payload": "{\"sub\":\"payments-runtime@demo-project.iam.gserviceaccount.com\",\"aud\":\"vault/payments-gcp-iam\",\"exp\":1795600000}"
}
```

**`payload` is a string containing serialized JSON**, not a directly nested JSON object. The following body is **invalid** for `signJwt`:

```json
{
  "payload": {
    "sub": "payments-runtime@demo-project.iam.gserviceaccount.com",
    "aud": "vault/payments-gcp-iam",
    "exp": 1795600000
  }
}
```

When coding in Java with Jackson, use two steps: serialize the claims object into a `String`, then place that string into the `payload` field of the Google request.

Google returns a success response:

```json
{
  "keyId": "GOOGLE_MANAGED_SIGNING_KEY_ID",
  "signedJwt": "<HEADER.PAYLOAD.SIGNATURE>"
}
```

`signedJwt` consists of three Base64URL-encoded JWT parts: header, payload, and signature. The header includes `kid` identifying the signing key. Google holds the private key; verifiers look up the corresponding public key. **Base64URL encoding is not confidentiality encryption**, so never log or distribute `signedJwt`.

## 4. Preparing Google Cloud and Vault

### 4.1. Granting Signing Permissions on Google Cloud

Assume a test environment:

```text
Google project:  demo-project
Service account: payments-runtime@demo-project.iam.gserviceaccount.com
Workload:        payments-api
Vault auth path: auth/gcp
Vault IAM role:  payments-gcp-iam
```

General setup steps:

1. Enable the **IAM Service Account Credentials API** in the target project.
2. Attach a valid identity to the workload via an attached service account, Workload Identity Federation, or an appropriate Google mechanism.
3. Identify the **actual caller** selected by ADC and grant `iam.serviceAccounts.signJwt` on `payments-runtime@demo-project.iam.gserviceaccount.com`.
4. Scope signing permission to the exact target service account; if using `roles/iam.serviceAccountTokenCreator`, avoid granting it unnecessarily at the project level.
5. Verify OAuth scopes, organizational policies, and reachability to Google APIs.

In GKE, a Kubernetes service account and a Google IAM service account can be linked via Workload Identity; the actual caller can sometimes differ from the identity in `sub`. Therefore, evaluate IAM permissions on the caller identity ADC actually uses, rather than guessing solely from pod names or intended service accounts.

### 4.2. Enabling GCP Auth Method and Creating an IAM Role in Vault

The example below is for administrators of an **isolated lab Vault**:

```bash
# Needs to be enabled only once per mount.
vault auth enable gcp

# Policy allowing reads of only one KV v2 secret.
vault policy write payments-read - <<'HCL'
path "secret/data/payments/config" {
  capabilities = ["read"]
}
HCL

# Configure the Vault IAM role.
vault write auth/gcp/role/payments-gcp-iam \
  type="iam" \
  policies="payments-read" \
  bound_service_accounts="payments-runtime@demo-project.iam.gserviceaccount.com" \
  max_jwt_exp=900
```

In this role:

- `type=iam` tells Vault to accept service account identities proven by JWTs signed via the IAM Credentials API.
- `bound_service_accounts` lists the accounts allowed to log in to this role. A JWT with a valid Google signature whose `sub` is outside this list will still be denied a token by Vault.
- `policies=payments-read` attaches the **Vault ACL policy** to the post-login token; this is not a Google IAM policy.
- `max_jwt_exp=900` caps the validity lifetime of login JWTs at 900 seconds.
- Path `secret/data/payments/config` is the KV **v2** ACL path; do not use `secret/payments/config` when the secrets engine is KV v2.

The Vault server/plugin also needs permissions to query Google Cloud to verify service accounts and public keys, such as `iam.serviceAccounts.get` and `iam.serviceAccountKeys.get` depending on configuration. Distinguish between the **principal requesting JWT signing** and the **identity the Vault server uses to verify the JWT**; the two sides have different permission requirements. If Vault uses Workload Identity Federation for the plugin, configure the plugin's trust relationship separately.

Never set `bound_service_accounts="*"` just for convenience in an exercise when the specific service account is known; overly broad bindings make the role easy to misuse.

## 5. REST Walkthrough: From Google `signJwt` to Vault Login

Bash example using `gcloud`, `curl`, `jq`, and an appropriately privileged Google identity. Addresses and emails below are fictional. Avoid enabling `set -x` since the shell could print bearer tokens and sensitive requests.

### 5.1. Create a Short-TTL JWT Signed by Google

```bash
ROLE="payments-gcp-iam"
SERVICE_ACCOUNT="payments-runtime@demo-project.iam.gserviceaccount.com"
VAULT_ADDR="https://vault.example.internal:8200"

# Set exp to Unix UTC now + 10 minutes.
NOW="$(date -u +%s)"
EXP="$((NOW + 600))"

# Claims payload is a JSON string.
CLAIMS="$(jq -nc \
  --arg sub "$SERVICE_ACCOUNT" \
  --arg aud "vault/$ROLE" \
  --argjson exp "$EXP" \
  '{sub:$sub, aud:$aud, exp:$exp}')"

# Google API body holds payload as a STRING.
SIGN_REQUEST="$(jq -nc --arg payload "$CLAIMS" '{payload:$payload}')"

# Caller is logged in to Google CLI and has signJwt permission on target SA.
GOOGLE_ACCESS_TOKEN="$(gcloud auth print-access-token)"

# Extract only signedJwt; do not print credentials to terminal.
SIGNED_JWT="$(curl --fail --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $GOOGLE_ACCESS_TOKEN" \
  --header "Content-Type: application/json" \
  --data "$SIGN_REQUEST" \
  "https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/$SERVICE_ACCOUNT:signJwt" \
  | jq -er '.signedJwt')"
```

You can use the official Google Cloud library in Java instead of the CLI, yet the request rules stay the same: `exp` is computed fresh each time, `aud` matches the role, `payload` is a JSON string, and the result extracted is `signedJwt`.

### 5.2. Send the Signed JWT to Vault

```bash
LOGIN_BODY="$(jq -nc \
  --arg role "$ROLE" \
  --arg jwt "$SIGNED_JWT" \
  '{role:$role, jwt:$jwt}')"

# Extract the Vault token into a temporary variable without echoing.
VAULT_TOKEN="$(curl --fail --silent --show-error \
  --request POST \
  --header "Content-Type: application/json" \
  --data "$LOGIN_BODY" \
  "$VAULT_ADDR/v1/auth/gcp/login" \
  | jq -er '.auth.client_token')"
```

Equivalent HTTP request:

```http
POST /v1/auth/gcp/login
Content-Type: application/json

{
  "role": "payments-gcp-iam",
  "jwt": "<GOOGLE_SIGNED_JWT>"
}
```

When valid, Vault may return:

```json
{
  "data": null,
  "auth": {
    "client_token": "<VAULT_TOKEN_REDACTED>",
    "policies": ["default", "payments-read"],
    "lease_duration": 1800,
    "renewable": true,
    "token_type": "service"
  }
}
```

This is the **Vault token**. `auth.lease_duration` is the Vault token's TTL at issuance time, not the Google JWT's `exp`. When the JWT expires after 10 minutes while the Vault token remains valid, the app can keep using the Vault token until its own lifecycle ends. When re-login is needed, sign a new JWT with a new `exp`.

## 6. Integrating Spring Vault with `GcpIamCredentialsAuthentication`

Spring Vault provides `GcpIamCredentialsAuthenticationOptions` and `GcpIamCredentialsAuthentication`. This implementation calls the **IAM Service Account Credentials API** to sign a JWT for the service account, logs in to Vault, and allows `SessionManager` to supply the Vault token for `VaultTemplate` calls.

### 6.1. Dependencies and Current API Choice

Example Gradle declarations with versions managed via an appropriate project BOM:

```groovy
dependencies {
    implementation("org.springframework.vault:spring-vault-core")
    implementation("com.google.cloud:google-cloud-iamcredentials")
}
```

The current `GcpIamCredentialsAuthentication` class uses the corresponding Google Cloud IAM Credentials library. The older `GcpIamAuthentication` previously used Google's **IAM API** at `iam.googleapis.com`; that legacy `signJwt` API has been marked **deprecated** by Google. For new code, prefer `iamcredentials.googleapis.com` and `GcpIamCredentialsAuthentication` compatible with your Spring Vault version.

### 6.2. Configuring `ClientAuthentication` with ADC

In a class extending `AbstractVaultConfiguration` where `vaultEndpoint()`, TLS, and Vault connectivity are already configured, override:

```java
import java.io.IOException;

import com.google.auth.oauth2.GoogleCredentials;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.GcpIamCredentialsAuthentication;
import org.springframework.vault.authentication.GcpIamCredentialsAuthenticationOptions;

// Snippet inside a class extending AbstractVaultConfiguration.
@Override
public ClientAuthentication clientAuthentication() {
    try {
        GoogleCredentials adc = GoogleCredentials.getApplicationDefault();

        GcpIamCredentialsAuthenticationOptions options =
                GcpIamCredentialsAuthenticationOptions.builder()
                        .role("payments-gcp-iam")
                        .credential(adc)
                        .build();

        return new GcpIamCredentialsAuthentication(options, vaultClient());
    } catch (IOException exception) {
        throw new IllegalStateException(
                "Unable to obtain Google Application Default Credentials", exception);
    }
}
```

How it works:

1. ADC picks up the environment's Google credentials, whether an attached service account or a Workload Identity Federation identity. No private key needs to be placed in source code.
2. `role("payments-gcp-iam")` selects the matching Vault IAM role; the helper builds a JWT with an audience targeting that role.
3. `GcpIamCredentialsAuthentication` handles calling Google to sign the JWT and then logging in to Vault.
4. Spring Vault uses `SessionManager` and `VaultTemplate` to send the Vault token on subsequent API calls; business code does not pass the Google JWT on every KV read.

Ensure the credential chosen by ADC contains or identifies the target service account and has signing permission on that service account. If the environment's ADC returns a credential type lacking full service account identification, you may need to configure additional service account/project options per Spring Vault settings and your actual impersonation setup.

**Compatibility note:** the code above uses the Spring Vault API style for versions supporting `GcpIamCredentialsAuthentication`. If the application uses **Spring Cloud Vault**, you can configure `spring.cloud.vault.authentication=GCP_IAM` and `spring.cloud.vault.gcp-iam.*` properties per your exact version rather than defining a custom authentication class as above.

`GcpIamCredentialsAuthentication` uses synchronous Google APIs and does not provide `AuthenticationSteps` for reactive authentication per Spring Vault documentation. When using a reactive stack, check which authentication mechanisms your deployed version supports.

### 6.3. Reading KV v2 with `VaultTemplate` After Login

```java
import java.util.Map;

import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

public class PaymentsSecretReader {
    private final VaultTemplate vaultTemplate;

    public PaymentsSecretReader(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public String loadEndpoint() {
        VaultKeyValueOperations kv = vaultTemplate.opsForKeyValue(
                "secret", KeyValueBackend.KV_2);

        VaultResponse response = kv.get("payments/config");
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("payments/config not found");
        }

        Map<String, Object> data = response.getData();
        Object endpoint = data.get("endpoint");
        if (!(endpoint instanceof String) || ((String) endpoint).isBlank()) {
            throw new IllegalStateException("Missing valid endpoint");
        }

        return (String) endpoint;
    }
}
```

This read succeeds once the app has logged in with the proper Vault role and the Vault token holds the `read` capability on API path `secret/data/payments/config`. **A valid JWT does not automatically grant read access to every secret**; Vault ACL policies govern the token's permissions.

If Transit encryption or PKI certificate issuance is needed, the Vault token must hold the corresponding capabilities, such as `update` on `transit/encrypt/<key>` or `pki/issue/<role>`; Google JWT signing permission does not create those permissions.

## 7. Distinguishing Expiration Times and Token Lifecycles

| Item | Who Issues It? | Limits / Lifecycle | What Is It Used For? |
| --- | --- | --- | --- |
| Google OAuth access token | Google OAuth/ADC | Per credential/scope; typically refreshed by Google's library. | Calling `signJwt` on the Google API. |
| JWT `signedJwt` | Signed by Google on caller request. | Claims `exp` and Vault IAM role's `max_jwt_exp`. | Logging in for one Vault session. |
| Vault token `auth.client_token` | Vault after GCP IAM verification. | `auth.lease_duration`, `renewable`, Vault token limits. | Calling KV, Transit, PKI, database secrets, etc. |
| Dynamic secret lease | Vault secrets engine. | Separate `lease_id`, `lease_duration`, `renewable`. | Using dynamic credentials issued by Vault. |

Example: the login JWT expires in **10 minutes**, the Vault token has a **30-minute** TTL, and a dynamic database credential has a **15-minute** lease. Never treat one TTL as covering the others. Renewing the Vault token does not extend the signed Google JWT; if a dynamic database credential lease expires, an active Vault token does not keep the old DB credential alive.

In a Spring Vault application, use an appropriate `SessionManager` to manage the Vault token lifecycle; when re-authentication is needed, the helper mints a new Google JWT. Never cache `signedJwt` long-term, and never attempt to renew a Google JWT via a Vault endpoint, because a Google JWT is not a Vault token.

## 8. Common Errors and Remedies

| Symptom | Common Cause | Suggested Resolution |
| --- | --- | --- |
| Google returns `403 PERMISSION_DENIED` on `signJwt` | Calling principal lacks `iam.serviceAccounts.signJwt` on the target service account. | Check which principal ADC uses and inspect IAM bindings on the **exact target service account**. |
| Google reports API disabled or wrong scope | IAM Credentials API not enabled or credential lacks required scope/permissions. | Enable the API and verify OAuth scopes and org policies. |
| Google reports resource name error | Wrong email/ID or replaced `-` with project ID in the current API. | Use path `projects/-/serviceAccounts/{EMAIL_OR_ID}:signJwt`. |
| Google rejects request format | `payload` is a JSON object instead of a JSON string, or claims serialized improperly. | Serialize claims first, then put the string in `payload`. |
| Vault rejects missing `exp` | Newer IAM Credentials API does not automatically add `exp`. | Generate `exp` as an integer epoch second at login time. |
| Vault reports JWT exceeds `max_jwt_exp` | `exp` is too far in the future. | Reduce JWT lifetime below role limits, accounting for clock skew. |
| Vault rejects due to `aud` or role | JWT declares wrong audience or differs from the role sent to Vault. | For IAM roles, use exact `aud="vault/<role>"`. |
| Google signs JWT successfully, yet Vault login is rejected | `sub` not bound, signature/key cannot be verified, or Vault GCP config lacks permissions. | Check `bound_service_accounts`, role, Vault server lookup permissions, and JWT lifetime. |
| Vault login succeeds, yet KV read returns `403` | Vault token lacks ACL `read` on the actual API path. | Check `secret/data/...` and policies attached to the role. |
| Works on dev machine, fails on GKE/Cloud Run | ADC resolves different principals in each environment. | Verify the attached service account/Workload Identity and the actual caller's signing rights. |
| Legacy Java examples call Google IAM API | Using deprecated `GcpIamAuthentication` / `iam.googleapis.com` endpoint. | Migrate to `GcpIamCredentialsAuthentication` and the version-matched IAM Credentials API. |

**Observability guidance:** monitor `signJwt` success rate and latency, Vault logins, re-authentication counts, `403`/`429`/`5xx` counts, Vault `request_id` (if available), and token TTLs. Never log full HTTP bodies or `Authorization` headers.

**Data never to log:** Google access tokens, `signedJwt` JWTs, `auth.client_token`, service account keys, Workload Identity assertions, AppRole/SecretID (if other workloads exist), or KV/Transit/PKI secret values. Always enforce valid TLS for connections to Google and Vault.

## 9. Integration Testing Lab

To verify the authentication flow, use a **test** project and test Vault with tightly scoped service accounts and roles:

1. Configure a principal allowed to call `signJwt` only for one test service account.
2. Create a Vault GCP IAM role binding that service account and attaching a policy with `read` only on a single KV v2 secret.
3. Mint a JWT with valid `sub`, `aud`, and `exp`; log in to Vault and read a value via `VaultTemplate`.
4. Change `aud` to another role and confirm Vault rejects it.
5. Set `exp` too far ahead (e.g., 1 hour when the role has `max_jwt_exp=900`) and confirm Vault rejects it.
6. Use a service account outside `bound_service_accounts` and confirm even a validly signed JWT cannot log in.
7. Remove the `read` capability from the Vault policy and confirm login may succeed while secret reading is denied.
8. Restart the application or let the test session expire, verify fresh JWT creation and proper re-authentication; afterward, revoke tokens and clean up test resources.

### 9.1. Practice Scenarios and Answers

**Scenario A:** A workload holds `roles/iam.serviceAccountTokenCreator` on a test service account and calls `signJwt` successfully, yet `auth/gcp/login` fails due to a role mismatch. Are the Google IAM permissions wrong?

**Answer:** Not necessarily. Google permissions already allowed signing; Vault also checks `aud`, `sub`, signature, `exp` bounds, and role bindings. Fix Vault configuration or claims to match the role.

**Scenario B:** A JWT has `exp = now + 3600`, while the Vault role sets `max_jwt_exp=900`. Google validly signs the JWT; will Vault accept it?

**Answer:** No. The Vault role's limit is stricter than the Google API's signing cap. Issue a shorter-lived JWT (e.g., `now + 600`).

**Scenario C:** The JWT expires after 5 minutes while the post-login Vault token remains valid for 30 minutes. At minute 6, must the app re-login immediately?

**Answer:** No, as long as the Vault token remains valid. The JWT is used only at login; the Vault token has its own TTL and lifecycle. When a re-login is needed later, a new signed JWT must be minted.

**Scenario D:** Having `signJwt` permission and logging in to Vault succeeds; can the app automatically call Transit encryption, issue PKI certificates, and read all KV secrets?

**Answer:** No. Vault ACL policies determine access per API path. IAM `signJwt` only enables generating Google-side identity proof; it does not replace Vault ACLs.

**Scenario E:** In Java, a developer sends `"payload": {"sub": "...", "aud": "...", "exp": 1795600000}` to the Google API. Why does it fail?

**Answer:** `signJwt`'s `payload` must be a **JSON string** after serializing the claims, not a nested JSON object.

## 10. Takeaways and References

- **JWT signing:** Google IAM Service Account Credentials API `projects.serviceAccounts.signJwt` takes `payload` as a **JSON string** and returns `signedJwt` and `keyId`.
- **Claims for Vault IAM:** `sub` identifies the service account, `aud` has the form `vault/<role>`, and `exp` is in epoch seconds. The JWT must be unexpired and within the Vault role's `max_jwt_exp`.
- **Two permission layers:** Google IAM `iam.serviceAccounts.signJwt` on the target service account allows signing; Vault role `type=iam` and `bound_service_accounts` control login; Vault ACL policies govern token usage.
- **Spring Vault:** `GcpIamCredentialsAuthentication` integrates with the IAM Credentials API; `SessionManager` maintains the Vault token; `VaultTemplate` reads KV, Transit, or PKI where authorized.
- **Security:** prefer ADC/Workload Identity and Google-managed keys; avoid long-lived private keys, scope permissions/TTLs tightly, and keep JWTs and bearer tokens out of logs.

Official references to verify details when upgrading or changing configuration:

1. [HashiCorp Vault – Google Cloud auth method](https://developer.hashicorp.com/vault/docs/auth/gcp): IAM flow, claims, role bindings.
2. [HashiCorp Vault – GCP auth HTTP API](https://developer.hashicorp.com/vault/api-docs/auth/gcp): auth method and role configuration.
3. [Google Cloud – IAM Service Account Credentials signJwt](https://docs.cloud.google.com/iam/docs/reference/credentials/rest/v1/projects.serviceAccounts/signJwt): endpoint, permissions, request/response format.
4. [Google Cloud – Migration to Service Account Credentials API](https://docs.cloud.google.com/iam/docs/migrating-to-credentials-api): replacing the deprecated IAM signJwt API.
5. [Spring Vault – Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html): GCP IAM, `GcpIamCredentialsAuthentication`, and Java integration.
