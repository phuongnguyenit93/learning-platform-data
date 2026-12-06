# Testing Re-Login When Bootstrap Identity Changes in Spring Vault AppRole

## 1. Context and Objectives

In **Spring Vault**, a Java application typically uses `VaultTemplate` to access HashiCorp Vault, read KV secrets, or invoke engines such as Transit and PKI. Before performing those operations, the application must authenticate. With **AppRole authentication**, workload identity initialization normally relies on a **`role_id`** and **`secret_id`** pair.

This lesson in the **AppRole Authentication** chapter focuses on an important operational scenario: the AppRole credentials used for initial login **change** while the application is running or restarted. We must prove the application can log in with the new credentials, use the new token to call Vault, and never mistake renewing a cached token for switching to a new bootstrap identity.

After this lesson, you will be able to:

- Explain the relationship among `role_id`, `secret_id`, Vault tokens, and Spring Vault sessions.
- Distinguish rotating `secret_id`, rotating `role_id`, switching AppRoles, and revoking issued tokens.
- Design a test scenario: **initial login → change bootstrap identity → re-login → call KV v2**.
- Implement tests with `AppRoleAuthentication`, `SessionManager`, and `VaultTemplate`.
- Test invalid credentials, revoked old credentials, still-valid vs. expired tokens, changed ACL policies, and network failures.
- Observe results without exposing `secret_id`, tokens, or secret payloads.

## 2. Understanding "Bootstrap Identity" Accurately

Here, **bootstrap identity** is the set of AppRole credentials supplied to the workload to **perform its next login**. It may be distributed via the deployment platform, secret injection, or an organization's secure provisioning pipeline.

| Component | Meaning | Notes When Changed |
|---|---|---|
| `role_id` | AppRole identifier selected at login | Usually stable per role; can be rotated or the app can switch to another role |
| `secret_id` | Secret proof paired with `role_id` when the role requires SecretID | Has TTL, use limit, and revocation; must be protected like a credential |
| Vault client token | Result of a successful AppRole login | Has its own TTL, policies, and lifecycle; does not change automatically when `secret_id` changes |
| `SessionManager` | Component supplying tokens for Spring Vault requests | May keep returning a cached token until a fresh authentication is triggered |
| Vault Identity entity/alias | Vault-side identity linkage mechanism if configured | Must not be equated with the `role_id`/`secret_id` pair |

Vault authenticates AppRole via `POST /v1/auth/approle/login`, accepts `role_id` and `secret_id` (when required by the role), and returns `auth.client_token`. The application attaches this token to subsequent requests.

**A common misconception:** creating a new `secret_id` **does not automatically revoke** all older `secret_id` values and **does not revoke** previously issued tokens. Likewise, changing an environment variable on the host **does not automatically update** an `AppRoleAuthentication` or `SessionManager` instance already constructed in memory.

### 2.1. Types of Changes to Test

1. **Rotating SecretID within the same role:** `role_id` stays the same, while `secret_id` changes from A to B. This is the most common case.
2. **Switching to a different AppRole:** both `role_id` and `secret_id` change, typically when a workload receives a new role or moves environments.
3. **Rotating RoleID on an existing role:** operations re-issues the RoleID per procedure. Generate or fetch an appropriate SecretID and update both values in the workload.
4. **Initial credentials become invalid:** SecretID expires, exceeds uses, is revoked, or violates CIDR; a new login with the old credentials will fail.
5. **Current token becomes invalid:** the token expires or is revoked, requiring the system to hold current credentials before the next authentication attempt.

## 3. Authentication Lifecycle When Credentials Change

```mermaid
sequenceDiagram
    participant D as Credential distributor
    participant A as Java application
    participant S as Spring Vault SessionManager
    participant V as HashiCorp Vault
    D->>A: Supply role_id A + secret_id A
    A->>S: Initialize AppRoleAuthentication(A)
    S->>V: POST auth/approle/login (A)
    V-->>S: Token T1, TTL, and policies
    S-->>A: Provide T1 to VaultTemplate
    A->>V: Read KV using T1
    D->>A: Supply role_id B + secret_id B
    Note over A,S: New credentials do not yet replace cached token T1
    A->>S: Re-initialize auth/session with B
    S->>V: POST auth/approle/login (B)
    V-->>S: Token T2
    S-->>A: Provide T2 to new VaultTemplate
    A->>V: Read KV using T2
```

In this scenario:

- **Changing credentials** occurs in the layer distributing secrets to the workload.
- **Re-logging in** is a new `auth/approle/login` request actually executed with the current credential pair.
- **Switching sessions** ensures `VaultTemplate` uses the token returned by the new login.
- **Revoking the old token** is a separate token-lifecycle step requiring clear policy and authority.

If you only swap a file or environment variable while the application keeps using its old session, a successful KV read **does not prove** login occurred with the new identity. Therefore, tests must verify both the **login step** and the **post-login Vault call**.

## 4. Preparing an Isolated Test Environment

The commands below target a **dev/test** Vault and a test KV v2 mount named `kv-e2e/`. Only run `vault auth enable approle` and `vault secrets enable` if those mounts **do not already exist**. Never modify roles, delete SecretIDs, or revoke tokens serving live systems.

Assume the CLI already has `VAULT_ADDR` and a test-environment admin token configured (never place real tokens in source code).

### 4.1. Prepare a Test Secret and Read-Only Policy

```bash
# Run once on a dev/test Vault that does not yet have these mounts.
vault auth enable approle
vault secrets enable -path=kv-e2e -version=2 kv

vault kv put -mount=kv-e2e app/config mode=testing
```

Policy `e2e-kv-read.hcl` illustrates read access to **one key**:

```hcl
path "kv-e2e/data/app/config" {
  capabilities = ["read"]
}
```

```bash
vault policy write e2e-kv-read e2e-kv-read.hcl
```

The `data/` segment is part of the **KV v2** API; it does not appear in `vault kv get -mount=kv-e2e app/config`. A role logging in with this policy can read the test key, without needing permission to create mounts, edit roles, or issue SecretIDs.

### 4.2. Create Two Test AppRoles

Two roles cleanly test switching **bootstrap identity A → B**, avoiding ambiguity from an old session updating credentials in place.

```bash
vault write auth/approle/role/e2e-app-a \
  token_policies="e2e-kv-read" \
  bind_secret_id=true \
  secret_id_num_uses=1 \
  secret_id_ttl=30m \
  token_ttl=5m

vault write auth/approle/role/e2e-app-b \
  token_policies="e2e-kv-read" \
  bind_secret_id=true \
  secret_id_num_uses=1 \
  secret_id_ttl=30m \
  token_ttl=5m
```

You can retrieve the values from the CLI in a **secure test environment**:

```bash
vault read -field=role_id auth/approle/role/e2e-app-a/role-id
vault write -f -field=secret_id auth/approle/role/e2e-app-a/secret-id

vault read -field=role_id auth/approle/role/e2e-app-b/role-id
vault write -f -field=secret_id auth/approle/role/e2e-app-b/secret-id
```

The actual outputs are sensitive values: **never put SecretIDs in logs, CI artifacts, tickets, or chat history**. In CI, use a secure credential store or an ephemeral job-scoped fixture; never hard-code them in tests.

Because `secret_id_num_uses=1` is set, each SecretID in this example works for only **one successful login**. To run another scenario, issue another SecretID. This is also an important test: initializing a new session from an already-spent SecretID must fail even while the token from the earlier login remains valid.

## 5. Testing Login Directly via the Vault API

Use an HTTP request to confirm the new credentials are valid on their own **before** testing Spring Vault behavior. With `VAULT_ADDR` pointing to the test Vault:

```http
POST /v1/auth/approle/login
Content-Type: application/json

{
  "role_id": "<ROLE_ID_B>",
  "secret_id": "<SECRET_ID_B>"
}
```

A successful response normally includes an `auth` object with `client_token`, `accessor`, `policies`, `lease_duration`, and role metadata. Inspect only inside secure test tooling; avoid printing full responses containing tokens into logs.

Illustrative `curl` example using securely injected values:

```bash
curl --silent --show-error --fail \
  --request POST \
  --header "Content-Type: application/json" \
  --data '{"role_id":"<ROLE_ID_B>","secret_id":"<SECRET_ID_B>"}' \
  "$VAULT_ADDR/v1/auth/approle/login"
```

In this example, placeholders must be populated by the test harness at runtime; never save request bodies containing real SecretIDs as files in the repository. When using real shell tools, avoid passing credentials as command-line arguments if the host records process arguments.

To prove **re-login**, record *test assertions* without storing tokens: login A succeeds and token A reads KV; supply credentials B, perform **a fresh login** with B, and token B reads KV. Compare tokens only in test memory—never print tokens to logs.

## 6. Re-Logging In via Spring Vault: One Client per Credential Set

Spring Vault provides `AppRoleAuthentication`, `AppRoleAuthenticationOptions`, `SessionManager`, and `VaultTemplate`. The factory below creates a **new client/session** from a supplied AppRole credential pair, clearly demonstrating switching from credential A to B.

```java
import java.net.URI;

import org.springframework.http.client.ClientHttpRequestFactory;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.vault.authentication.AppRoleAuthentication;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions.RoleId;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions.SecretId;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.SimpleSessionManager;
import org.springframework.vault.client.VaultClients;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.web.client.RestOperations;

public final class AppRoleVaultClientFactory {

    private AppRoleVaultClientFactory() {
    }

    public static VaultTemplate create(
            URI vaultUri, String roleId, String secretId) {

        ClientHttpRequestFactory requestFactory =
                new SimpleClientHttpRequestFactory();

        VaultEndpoint endpoint = VaultEndpoint.from(vaultUri);
        RestOperations loginRestOperations =
                VaultClients.createRestTemplate(endpoint, requestFactory);

        AppRoleAuthenticationOptions options =
                AppRoleAuthenticationOptions.builder()
                        .roleId(RoleId.provided(roleId))
                        .secretId(SecretId.provided(secretId))
                        .build();

        ClientAuthentication authentication =
                new AppRoleAuthentication(options, loginRestOperations);

        return new VaultTemplate(
                endpoint,
                requestFactory,
                new SimpleSessionManager(authentication));
    }
}
```

The application calls `VaultTemplate.read("kv-e2e/data/app/config")` to read the KV v2 key using the token obtained via AppRole login. When changing the bootstrap identity in a test, construct a **new client object** with credentials B, perform a request with that client, and observe that a real login takes place.

`SimpleSessionManager` is used here to make each credential set's session boundary explicit. For long-running applications, choose a `SessionManager` matched to token lifecycles (renewal, re-authentication, revocation, and shutdown). Updating a config file or editing an environment variable **does not guarantee** an active `SessionManager` will automatically reload new credentials.

### 6.1. Using Spring in Production Applications

If an application configures AppRole through Spring Cloud Vault or its own bean definitions, token management and `VaultTemplate` construction timing may differ from the example above. Therefore, verify:

- Are credentials read once at **startup** or fetched fresh from a secret provider on each re-authentication?
- Which token does `SessionManager` hold; does it support renewal and re-login?
- When credentials rotate, does the application **restart**, safely rebuild authentication/sessions, or run a dedicated refresh mechanism?
- If swapping to a new client while serving live traffic, is replacement atomic without disrupting in-flight requests?

In testing workflows, the clearest proof is **starting a new session B** with credential set B and verifying with a real request. Never assume a bean initialized with `secret_id` A can log in with B merely because an external credential source changed.

## 7. JUnit 5 Integration Test Example

This example uses the real test Vault prepared in Section 4. `VAULT_E2E_ADDR`, `VAULT_E2E_ROLE_ID_A`, `VAULT_E2E_SECRET_ID_A`, `VAULT_E2E_ROLE_ID_B`, and `VAULT_E2E_SECRET_ID_B` are injected by the test environment; they **do not** appear in source code. Issue fresh SecretIDs before every run because the example enforces single use.

```java
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.net.URI;

import org.junit.jupiter.api.Test;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

class AppRoleBootstrapIdentityIT {

    private static final String KEY_PATH =
            "kv-e2e/data/app/config";

    @Test
    void logsInAgainWithChangedBootstrapIdentity() {
        URI endpoint = URI.create(requiredEnv("VAULT_E2E_ADDR"));

        VaultTemplate clientA = AppRoleVaultClientFactory.create(
                endpoint,
                requiredEnv("VAULT_E2E_ROLE_ID_A"),
                requiredEnv("VAULT_E2E_SECRET_ID_A"));

        VaultResponse firstRead = clientA.read(KEY_PATH);
        assertNotNull(firstRead,
                "Role A must log in and read the test KV secret");

        // Fixture B holds a different role_id/secret_id from A.
        // Create a new authentication/session to force login with B.
        VaultTemplate clientB = AppRoleVaultClientFactory.create(
                endpoint,
                requiredEnv("VAULT_E2E_ROLE_ID_B"),
                requiredEnv("VAULT_E2E_SECRET_ID_B"));

        VaultResponse secondRead = clientB.read(KEY_PATH);
        assertNotNull(secondRead,
                "Role B must log in and read with a new session");
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Missing integration-test variable: " + name);
        }
        return value;
    }
}
```

For this test to be valid, **each role must genuinely require a SecretID**, fixtures A and B must be independent, and neither client can hold a pre-existing token; `VaultTemplate.read(...)` is what triggers each session to log in. Because both roles have read permission on the key, the test demonstrates the **new authentication path works** rather than failing on ACLs.

To verify the active identity even more strictly, you can add a test probe calling `auth/approle/login` directly with a **dedicated probe SecretID**, inspect `auth.metadata.role_name` or related role traits in memory, and then revoke the probe's generated token. Never reuse the single-use SecretID reserved for the main test.

### 7.1. Do Not Confuse "KV Read Succeeded" with "Re-Logged In"

An existing `VaultTemplate` may still hold token A and continue reading successfully even after the credential distributor issued B. To conclude re-login actually occurred, a test needs at least one of these proofs:

1. Construct and use a new `SessionManager` from B, ensuring a fresh login is triggered as shown in the example.
2. In a test environment with controlled audit logs, confirm a new `auth/approle/login` entry aligns with the switchover timestamp without logging sensitive payloads.
3. With an instrumented client observing the login path, count login calls and confirm it reads B on new authentication; never infer this solely from KV read counts.

If the goal is **in-process re-login inside a long-lived JVM**, write a dedicated test exercising the refresh/session-replacement path of your **actual configuration**; a test constructing a new client B only proves session creation with B works.

## 8. Recommended Test Matrix

| ID | Initial State / Trigger | Expected Result |
|---|---|---|
| A1 | Valid Role A + SecretID A; create session A | Login succeeds; KV v2 read succeeds |
| A2 | Issue new Role B + SecretID B; create session B | New login succeeds; KV read succeeds with B's token |
| A3 | Change external credential source only, keep using client A | May keep using token A; **do not conclude login occurred with B** |
| B1 | Keep `role_id` A, issue new SecretID A2, and create a new session | Can log in with A2 if role/policy valid and SecretID unexpired |
| B2 | Reuse SecretID with `secret_id_num_uses=1` after a successful login | Subsequent login with the spent SecretID fails |
| B3 | Old SecretID revoked or TTL expired | New login with old SecretID fails; valid new SecretID still logs in |
| B4 | `role_id` and `secret_id` from different roles or invalid values | Vault rejects login |
| C1 | Token A still valid even after SecretID B is issued | Token A can keep reading per policy until expired/revoked |
| C2 | Revoke token A in test environment | New requests using token A fail; valid session B keeps working |
| C3 | Role B can log in, but policy lacks KV read permission | Login succeeds; KV read request is denied, typically 403 |
| C4 | Role has mismatched `secret_id_bound_cidrs` or `token_bound_cidrs` | Login or token request is rejected per matching constraint |
| D1 | Vault temporarily returns 5xx, times out, or has TLS mismatch | Classified as infrastructure error; bounded retry if appropriate, no credential logging |

Test these cases using keys, roles, and tokens **isolated per test**. Creating roles, revoking tokens, or deleting SecretIDs must be confined to each test's own fixtures.

## 9. How to Verify SecretID Rotation Within the Same Role

Switching from role A to role B tests changing the **entire identity**. For **rotating SecretID within the same role**, the steps differ slightly:

1. For role `e2e-app-a`, issue `secret_id` A1; log in and verify token T1 reads KV.
2. Issue new `secret_id` A2; confirm A2 still has valid TTL and uses.
3. Build a new authentication/session using **the same `role_id`** with **A2**; log in and verify token T2 has matching access.
4. Confirm issuing A2 **does not automatically revoke** T1. If policy requires, revoke T1 through a separate token-lifecycle mechanism.
5. If your rotation workflow requires A1 to no longer work, **destroy A1 via SecretID or accessor for that role** in the test environment and verify a new login with A1 is rejected. Never use token T1 as proof that A1 is still valid.

If the role uses `secret_id_num_uses=1`, A1 is already consumed on the first login; to test **explicit SecretID destruction itself**, create a separate test fixture with enough uses, securely retain `secret_id_accessor`, destroy that SecretID, and retry logging in. Never weaken production role security settings just to run tests.

## 10. Token Lifecycle, ACLs, and Workload Permissions

There are three distinct operational permission roles:

- **Fixture admin person or automation:** creates policies/roles, issues and revokes SecretIDs, writes test KV entries. High privilege—grant only to environment-setup tooling.
- **Workload A/B:** holds its respective `role_id` + `secret_id` for AppRole login; issued token receives policy `e2e-kv-read` and reads only the designated key.
- **Monitoring / test observer:** collects only login results, latency, error categories, and allowed metadata; needs neither raw credentials nor full secret payloads.

AppRole login is the authentication step; the issued token's policy governs subsequent KV/Transit/PKI commands. **Changing `secret_id` does not change the ACL of already-issued tokens**. If you need to test a policy change, use a role with a different policy and assert the expected outcome clearly: login may succeed while KV reads get 403.

Tokens also carry TTLs and optional usage limits; some tokens are renewable depending on configuration. A `LifecycleAwareSessionManager` or equivalent lifecycle manager assists with token renewal in long-running processes, but **the ability to reload new AppRole credentials and re-login with them depends on the specific auth setup**. Never assume automatic token renewal also rotates `secret_id`.

**Note:** Transit and PKI engines also rely on the workload's token and policy. A KV read test verifies authentication and one specific read privilege; it **does not automatically prove** the workload can call `transit/encrypt` or `pki/issue`. If business requirements involve those engines, add permission tests for those endpoints as well.

## 11. Observability, Error Handling, and Avoiding Secret Leakage

| Symptom | Common Likelihood | How to Investigate |
|---|---|---|
| New login fails immediately | Wrong `role_id`/`secret_id`, SecretID TTL/uses exhausted, revoked, or CIDR mismatch | Check role, SecretID issuance settings, expiration, exhaustion, and source network |
| Old client still reads KV successfully | Old token is still valid and cached by session | Inspect which session is being used; do not mistake this for re-login |
| Login B succeeds, KV read returns 403 | Token B lacks `read` capability on `kv-e2e/data/app/config` | Check policy attached to AppRole B and KV v2 ACL path |
| Credential file changed, yet no login B happens | App retains `ClientAuthentication`/`SessionManager` from startup | Inspect refresh/restart mechanism and when new sessions are constructed |
| First login succeeds, next login fails | SecretID configured with `secret_id_num_uses=1` | Each new login needs a fresh valid SecretID |
| Vault unavailable or TLS certificate mismatch | Network, service discovery, or TLS error—not credentials | Inspect timeouts, 5xx responses, endpoint, hostname, and trust store |
| Role switched, but results vary across instances | Replicas received new credentials at different times | Log **non-sensitive** credential rollout version and verify each instance |

In logs and metrics, record **login counts, success/failure outcomes, error categories, login duration, refresh counts, and process ID or deployment version**. Avoid logging tokens, SecretIDs, `auth/approle/login` request bodies, KV values, or authentication headers. When correlating events, use internal request/correlation IDs containing no secret data.

A 403 from `auth/approle/login` differs from a 403 on `kv-e2e/data/app/config`. One occurs **during authentication**, while the other occurs **post-authentication during data authorization**. Systems should classify and report them separately. Blindly retrying invalid credentials rarely helps; apply bounded retries with backoff only to recoverable network/service errors.

## 12. Acceptance Checklist and Self-Check Questions

After running the scenario against an isolated Vault, verify against this checklist:

- [ ] Role A, Role B, and test SecretIDs are issued separately without using production data.
- [ ] Session A logs in and reads the KV v2 key per policy.
- [ ] Credential B is issued and used to construct a **new** authentication/session.
- [ ] Evidence confirms a fresh `auth/approle/login` with B; session B reads KV successfully.
- [ ] Tests prove an old client can continue using an old token, so successful reads alone do not confirm rotation.
- [ ] Negative tests cover invalid/expired SecretIDs and roles lacking read permissions.
- [ ] Old tokens, old SecretIDs, and test fixtures are cleaned up per test lifecycle; zero sensitive values remain in logs or CI artifacts.
- [ ] Authentication errors, ACL errors, and connectivity errors are clearly separated.

**Question 1.** A workload updates `secret_id` in its provisioning system while keeping an existing `VaultTemplate` that holds token T1. Does a successful KV read prove the application logged in with the new SecretID?

**Answer:** No. T1 may still be valid and cached by the session. You must observe a fresh login actually using the new SecretID.

**Question 2.** SecretID A has `secret_id_num_uses=1`. After one successful login, the application creates another `SessionManager` and tries logging in with A again. What happens?

**Answer:** The new login is rejected because the SecretID is out of uses; the token from the earlier login retains its own lifecycle and is not revoked merely because the SecretID hit its use limit.

**Question 3.** The workload switches from role A to role B and logs in successfully, yet reading `kv-e2e/data/app/config` returns 403. What is the conclusion?

**Answer:** There is no basis to say identity B is invalid. A successful login shows authentication works; inspect token B's capabilities on the KV v2 path and token constraints.

**Key takeaway:** Testing **re-login when bootstrap identity changes** must actively trigger a fresh authentication with the current credentials and then verify the new token's behavior against Vault. This is distinct from whether an old session still works, an old SecretID was revoked, or an old token remains valid.
