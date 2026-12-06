# UserPasswordAuthentication with userpass in Spring Vault

## 1. Overview: userpass Accounts in Spring Vault

**Spring Vault** is a library that enables Java applications to call HashiCorp Vault via `VaultTemplate` to read KV secrets, use Transit encryption, PKI, and other secrets engines. Before calling those APIs, the application must authenticate and obtain a **Vault token** with a policy authorizing the corresponding operations.

In the **Certificates and Accounts** chapter, the topic **UserPasswordAuthentication with userpass** explains how to use a username/password to log in to Vault and how Spring Vault manages the token issued after login. `userpass` is a built-in Vault authentication method: usernames and passwords are managed **inside Vault itself**, unlike LDAP/SSO or certificate-based authentication.

> **Class name note:** The topic title says `UserPasswordAuthentication`. In the Spring Vault 3.2 and 4.x Javadocs, the actual importable Java class name is **`UsernamePasswordAuthentication`** and the options class is **`UsernamePasswordAuthenticationOptions`**. Spring Vault reference docs occasionally mention `UserPasswordAuthentication` in prose/examples; when writing code, follow the class name present in your actual version. The examples in this lesson use `UsernamePasswordAuthentication`.

Goals after this lesson:

- Understand the flow `username + password → Vault userpass login → Vault token → VaultTemplate`.
- Enable `userpass`, create an account, and grant a least-privilege policy to read KV v2.
- Configure `UsernamePasswordAuthenticationOptions` and `UsernamePasswordAuthentication` in a Java application.
- Distinguish passwords, tokens, TTL/renewal, and authorization errors.
- Handle password rotation, user lockout, 403 errors, and monitoring.
- Know when to move to Kubernetes/JWT, AppRole, or certificate authentication.

## 2. Distinguishing userpass, Vault Tokens, and Policies

```mermaid
sequenceDiagram
    participant J as Java Application
    participant A as Spring Vault ClientAuthentication
    participant V as Vault userpass auth
    participant T as Vault token/session
    participant K as KV v2 secrets engine
    J->>A: username + password
    A->>V: POST /v1/auth/userpass/login/{username}
    V->>V: Verify credentials and user policies
    V-->>A: auth.client_token + TTL + policies
    A->>T: Store token for session
    J->>K: VaultTemplate reads kv/team/demo
    T->>K: X-Vault-Token
    K-->>J: Secret when policy permits
```

| Component | Role | Example |
| --- | --- | --- |
| **Auth method** `userpass` | Verifies username/password and issues a Vault token | `auth/userpass` |
| Username | Account identifier in Vault userpass | `lab-reader` |
| Password | Credential used for login; must be protected | Test secret value |
| **Vault token** | Credential used for **post-login requests** | `auth.client_token` |
| Vault policy | Permissions attached to the token and checked on API calls | `read` on `kv/data/team/demo` |
| `VaultTemplate` | Java client interacting with KV, Transit, PKI using the obtained token | `opsForKeyValue("kv", KV_2)` |

A successful login only proves Vault accepted the credentials. It **does not mean** the token has permission to read every secret. If the policy does not grant `read` on the KV v2 path, KV requests still receive **403 permission denied** even though userpass login succeeded.

### Authentication Paths Differ from Secret Paths

Suppose:

- Auth mount: `userpass`.
- KV v2 secrets mount: `kv`.
- Relative secret path within KV: `team/demo`.

Then:

| Operation | Vault HTTP API Path |
| --- | --- |
| Userpass login | `POST /v1/auth/userpass/login/lab-reader` |
| Manage userpass user | `POST /v1/auth/userpass/users/lab-reader` |
| Read KV v2 secret | `GET /v1/kv/data/team/demo` |
| Read KV v2 metadata | `GET /v1/kv/metadata/team/demo` |

In `UsernamePasswordAuthenticationOptions.path("userpass")`, the argument is the **auth mount name**, not `auth/userpass/login` and not the `kv` mount. If an administrator enabled userpass at `auth/human-login`, the options must use `path("human-login")`.

## 3. Applicability and Choosing an Authentication Mechanism

`userpass` is a simple method suitable for **interactive users, lab environments, internal tools**, or systems with explicit password management workflows. It does not synchronize usernames/passwords from an external identity provider: accounts are managed through the `auth/userpass/users/` API.

| Scenario | Method to Consider | Reason |
| --- | --- | --- |
| Developer testing Vault login | `userpass` | Demonstrates login, token, policy, and TTL very clearly |
| User-facing tool managing accounts in Vault | `userpass` | Can fit if password controls and auditing are strong |
| Automated Java application running on Kubernetes | Kubernetes auth / JWT auth | Uses workload identity, avoiding static password distribution |
| Backend service on VMs/CI | AppRole or platform auth | Fits application identity, with dedicated secret delivery mechanisms |
| Organization with LDAP/SSO | LDAP, OIDC/JWT... | Uses centralized identity source |
| Workload with its own TLS certificate | Vault cert auth | Authenticates via certificate/private key, distinct from userpass |
| Issuing application certificates | PKI secrets engine | Manages certificate lifecycle, not userpass login |

For background production systems, you should generally prefer **workload authentication** mechanisms supported by your infrastructure. Using long-lived static passwords introduces operational overhead for provisioning, storing, rotating, and revoking credentials.

## 4. Hands-On: Setting Up a Vault Lab Environment

The following commands are strictly for a test Vault. You need the Vault CLI pointed at the right `VAULT_ADDR` and an admin identity allowed to enable auth methods, create policies, accounts, and secrets. Before acting, check whether mounts already exist to avoid conflicts.

### 4.1. Enable `userpass`

```bash
vault auth list

# Run only if this auth mount does not already exist.
vault auth enable userpass

vault auth list
```

The default mount is `auth/userpass`. Another mount can be created with:

```bash
# Reference syntax for a dedicated lab environment.
vault auth enable -path=human-login userpass
```

In the main exercises below, we continue using the **default mount** `userpass`. You do not need to enable two mounts to complete the lesson.

### 4.2. Create a KV v2 Secret with Dummy Data

```bash
# Skip if kv/ already exists as KV v2.
vault secrets enable -path=kv -version=2 kv

vault kv put -mount=kv team/demo greeting="hello-from-vault"
```

`vault kv put -mount=kv team/demo` writes data to Vault KV v2; the underlying API endpoint is `kv/data/team/demo`. The `greeting` value is illustrative dummy data, not a real API key or password.

### 4.3. Policy to Read Only One Secret

Create the policy file `lab-reader.hcl`:

```hcl
path "kv/data/team/demo" {
  capabilities = ["read"]
}
```

Apply it with the Vault CLI:

```bash
vault policy write lab-reader lab-reader.hcl
```

In KV v2, data read policies must point to `data/`. A path `kv/team/demo` missing `data/` will not match the actual read endpoint. The policy above does **not** grant permission to read other secrets, update, delete, or manage accounts.

### 4.4. Create a userpass Account

```bash
# LAB_PASSWORD must be a demo password supplied via a secure channel.
# Illustrative syntax; passing passwords via command arguments
# can expose them to process inspection/shell audit logs — avoid in production.
vault write auth/userpass/users/lab-reader \
  password="$LAB_PASSWORD" \
  token_policies="lab-reader" \
  token_ttl="15m" \
  token_max_ttl="1h"
```

Meaning:

- `password`: password for the account managed inside the userpass auth method.
- `token_policies`: list of policies attached to tokens issued at login.
- `token_ttl`: desired initial TTL of newly issued tokens.
- `token_max_ttl`: lifetime cap for standard tokens when considering renewal.

Vault may cap actual TTLs based on the auth mount and server configuration. Tokens created at login also have `renewable`/token type attributes and other limits. These parameters **do not** expire the password itself after 15 minutes.

Depending on the Vault API, you can supply a **bcrypt** password hash via `password_hash` instead of `password` when creating/updating a user; do not send both simultaneously. Userpass accounts do not automatically look up passwords from LDAP/AD.

### 4.5. Test Login

```bash
# The CLI prompts interactively for the password if password=... is omitted.
vault login -method=userpass username=lab-reader
```

A valid login returns a Vault token and displays token/session metadata. Never paste Vault tokens into docs, logs, or tickets. Note that `vault login` may write the token to the CLI's token helper; when testing permissions, ensure subsequent commands use the **`lab-reader` token** rather than an older admin token.

## 5. Illustrative HTTP API

### 5.1. Login with Username/Password

The Vault API path when the auth mount is at its default location:

```http
POST /v1/auth/userpass/login/lab-reader
Content-Type: application/json

{
  "password": "<PASSWORD_FROM_SECURE_SOURCE>"
}
```

The **login** endpoint does not require an existing `X-Vault-Token` header. Vault validates the submitted username and password and then issues a token for subsequent Vault requests.

Abbreviated response with the token redacted:

```json
{
  "auth": {
    "client_token": "<REDACTED>",
    "token_type": "service",
    "policies": ["default", "lab-reader"],
    "metadata": {
      "username": "lab-reader"
    },
    "lease_duration": 900,
    "renewable": true
  }
}
```

| Field | Meaning |
| --- | --- |
| `auth.client_token` | Issued Vault token; must be protected like a secret |
| `auth.policies` | Policies attached to the token |
| `auth.lease_duration` | Initial TTL of the **Vault token**, in seconds |
| `auth.renewable` | Whether renewal of the token can be requested if Vault allows |
| `auth.metadata.username` | Account associated with this authentication event |
| `auth.token_type` | Token type, affecting lifecycle operations |

Never store the full auth response in application logs. For real Vault instances, use HTTPS/TLS and verify the server certificate. Never send passwords over plaintext HTTP.

### 5.2. Account Management Endpoints

| Action | API | Who Needs Permission? |
| --- | --- | --- |
| Create/update user | `POST /v1/auth/userpass/users/{username}` | Admin identity authorized by policy |
| Change password | `POST /v1/auth/userpass/users/{username}/password` | Identity authorized to update that path |
| Change user policies | `POST /v1/auth/userpass/users/{username}/policies` | Identity authorized to administer users |
| Inspect user info | `GET /v1/auth/userpass/users/{username}` | Identity authorized to read configuration |
| Delete user | `DELETE /v1/auth/userpass/users/{username}` | Identity authorized to delete configuration |
| Log in | `POST /v1/auth/userpass/login/{username}` | Caller supplying valid credentials |

**Changing a password or deleting a user must not be treated as proof that all previously issued Vault tokens were immediately revoked.** During a credential incident, you must also address issued tokens in accordance with revocation permissions and audit findings.

Vault userpass normalizes account names to lowercase when processing; organizations should standardize on lowercase usernames to avoid ambiguity.

## 6. Spring Vault: `UsernamePasswordAuthentication`

### 6.1. Key Objects

`UsernamePasswordAuthentication` is an implementation of `ClientAuthentication`. It uses `UsernamePasswordAuthenticationOptions` together with a Vault client to invoke the login endpoint. The login result is managed by the session mechanism; `VaultTemplate` can then use that Vault token for KV, Transit, or PKI requests.

| Component | Responsibility |
| --- | --- |
| `ClientAuthentication` | Provides the login mechanism to obtain a Vault token |
| `UsernamePasswordAuthenticationOptions` | Configures mount path, username, and password |
| `UsernamePasswordAuthentication` | Invokes userpass login |
| `SessionManager` | Supplies an active valid token for requests |
| `LifecycleAwareSessionManager` | Can renew/re-login according to token lifecycle |
| `VaultTemplate` | Client API to use the token and interact with secrets engines |

### 6.2. Java Configuration Using the Actual API

The example below uses `AbstractVaultConfiguration`, `VaultClient`, and real Spring Vault classes. The password is read from an environment variable **purely to illustrate** externalizing configuration from source code; production deployments should consider safer secret files or credential providers.

```java
import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.UsernamePasswordAuthentication;
import org.springframework.vault.authentication.UsernamePasswordAuthenticationOptions;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class UserpassVaultConfig extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(
                URI.create(requiredEnv("VAULT_ADDR")));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        UsernamePasswordAuthenticationOptions options =
                UsernamePasswordAuthenticationOptions.builder()
                        .path("userpass")
                        .username(requiredEnv("VAULT_USERPASS_USERNAME"))
                        .password(requiredEnv("VAULT_USERPASS_PASSWORD"))
                        .build();

        return new UsernamePasswordAuthentication(options, vaultClient());
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing Vault config: " + key);
        }
        return value;
    }
}
```

Points to remember:

1. `path("userpass")` specifies the **auth mount**; do not pass `auth/userpass/login`.
2. `username` and `password` are only used at login; the session manager uses the **Vault token** afterward.
3. `vaultClient()` is provided by Spring Vault configuration; the constructor takes the form `UsernamePasswordAuthentication(options, vaultClient())` in newer APIs. Older versions have an overload accepting `RestOperations`, which is deprecated starting in Spring Vault 4.1.
4. `VaultEndpoint` must use a real URL with valid TLS/CA. Run demos only in lab network setups; never disable TLS verification to "fix" handshake errors.
5. If the password changes after the application creates its beans, `UsernamePasswordAuthenticationOptions` in this example still holds the **old password string**. You need a mechanism to refresh credentials/beans or perform a controlled restart before re-login.

A common mistake is using the class name `UserPasswordAuthentication` from the topic title in an `import` statement. When building with current Spring Vault versions, import `org.springframework.vault.authentication.UsernamePasswordAuthentication`. This is also why you should check the Javadoc matching your exact dependency version rather than copying code from blog posts.

### 6.3. Reading KV v2 with `VaultTemplate`

With the `lab-reader` policy from earlier, you can create a service:

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class LabSecretReader {

    private final VaultKeyValueOperations kv;

    public LabSecretReader(VaultTemplate vaultTemplate) {
        this.kv = vaultTemplate.opsForKeyValue("kv", KeyValueBackend.KV_2);
    }

    public String greeting() {
        VaultResponse result = kv.get("team/demo");

        if (result == null || result.getData() == null) {
            throw new IllegalStateException("Lab secret is unavailable");
        }

        Object greeting = result.getData().get("greeting");
        if (!(greeting instanceof String)) {
            throw new IllegalStateException("Invalid greeting field");
        }

        return (String) greeting;
    }
}
```

The KV reading code does not need to construct `/v1/kv/data/...` URLs manually or send username/password in requests. `opsForKeyValue("kv", KV_2)` builds the proper KV v2 path; the session manager supplies the token. Only read the harmless `greeting` string during practice—never return real passwords/API keys in HTTP responses or logs.

### 6.4. When Using Spring Cloud Vault

Applications using **Spring Cloud Vault** can let the framework configure userpass from properties, for example:

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.example.internal:8200
      authentication: USERPASS
      username: <username-from-secret-config>
      password: <password-from-secret-config>
```

This is illustrative configuration; Spring Cloud Vault requires dependencies and property names matching the application's release. Do not mix auto-configuration with a custom `ClientAuthentication` bean without clarifying which bean takes precedence. Never commit real usernames/passwords into `application.yml`; the snippet above shows property placement, not a secure secret storage mechanism.

## 7. Vault Token Lifecycle, TTL, and Password Rotation

A userpass password and a Vault token are two separate credentials:

- **Password**: used to authenticate on each login/re-login, persisting until changed or disabled.
- **Vault token**: issued after login; carries policies, TTL, token type, and renewability. While the token is valid, the application calls Vault with the token without resending the password on every secret read.

```mermaid
flowchart TD
    A["Valid username + password"] --> B["Userpass login"]
    B --> C["Vault token V1"]
    C --> D{"Is V1 still renewable?"}
    D -->|Yes| E["Renew V1 within Vault limits"]
    E --> D
    D -->|No| F["Re-login with current password"]
    F --> G["Vault token V2"]
    F --> H{"Is app's password stale?"}
    H -->|Yes| I["Login fails, credential update needed"]
```

Suppose `token_ttl=15m`, `token_max_ttl=1h` for a standard token without periodic token configuration:

- A new token is issued with TTL per the role/account and Vault limits.
- If `renewable=true` and within limits, the session manager can renew the token.
- When V1 can no longer be renewed or reaches max lifetime, the application must log in anew to get V2.
- **Renewal** of a Vault token normally does not require resending username/password; **re-login** requires a currently valid password.

`LifecycleAwareSessionManager` manages this lifecycle, but it cannot fix a password that was already changed in Vault. If an application reads credentials only once at startup, the next re-login after password rotation will fail until configuration is refreshed.

### When an Account or Password Is Compromised

A token issued by userpass has a lifetime **independent** of an administrator changing the password. Changing the password or deleting the user blocks new logins, but does not guarantee all previously issued tokens are revoked immediately. Incident response must:

1. Identify affected Vault tokens/accessors/sessions via audits and token management tools.
2. Revoke affected tokens according to authorized scope and operational procedures.
3. Rotate the password and update legitimate clients' configurations.
4. Audit which KV/Transit/PKI operations were performed by that token.
5. Tighten permissions and TTLs if credentials were used beyond intended scope.

Never assign a root token to Spring Vault just to avoid 403 errors; fix the policy following least privilege instead.

## 8. User Lockout, Login Errors, and Authorization Errors

Vault provides temporary user lockout after consecutive failed authentication attempts. According to HashiCorp documentation, user lockout is supported for `userpass` since Vault 1.13; default values are **5 failed attempts**, **15-minute lockout duration**, and **15-minute counter reset**, tunable per auth mount or version.

Accordingly, an application should never retry login with a wrong password in a fast, unbounded loop. On credential errors, apply proper backoff, flag a configuration error, and alert; avoid accidentally triggering lockout.

| Symptom | Possible Cause | Check / Remediation |
| --- | --- | --- |
| HTTP 403 directly at `/auth/userpass/login` | Wrong password, user does not exist, user locked out | Verify user, password, and audit logs; limit retries |
| Login 404/unsupported path | `userpass` not enabled or wrong `path` | Check `vault auth list` |
| Login succeeds, KV read returns 403 | Token lacks `read` on `kv/data/team/demo` | Inspect token policies and KV v2 HCL path |
| Login succeeds, KV read returns null/404 | Wrong secret path, secret does not exist | Use Vault CLI in lab to verify secret/path |
| Java SSL handshake fails | Vault certificate untrusted or hostname mismatch | Fix truststore/CA/endpoint; do not disable TLS verification |
| App runs fine for a while, then re-login fails | Password was rotated; bean still holds old password | Reload credentials and verify re-login |
| Token hits TTL or renewal fails | TTL/max TTL reached, token revoked, non-renewable token | Look up token, inspect policy/session/renewal |
| Compile error missing `UserPasswordAuthentication` | Used class name from title instead of Javadoc | Use `UsernamePasswordAuthentication` |
| Userpass login returns token but Transit/PKI fails | Token only has KV read policy | Grant exact policies for Transit/PKI endpoints if needed |

In Java, you can distinguish `VaultLoginException` during authentication from `VaultException`/HTTP errors when calling secrets engines. When logging, include status, sanitized endpoint, correlation ID, and error type; never log passwords, raw tokens, or secret contents.

### 403 Does Not Always Mean Wrong Password

A diagnostic breakdown:

- If **`POST /auth/userpass/login/...`** returns 403: focus on username, password, lockout, and auth method state.
- If login succeeded but **`GET /kv/data/...`** returns 403: focus on Vault token, policy, and secrets engine path.
- If a previously working token starts getting rejected: inspect TTL, revocation, rotation, and session manager state.
- If HTTPS handshake fails: check TLS independently of username/password.

Use a Vault audit device to help trace who logged in, when, and which request paths were called. Properly configured auditing provides visibility without sending passwords and tokens to application logs.

## 9. Integration Testing

Use a dev/test Vault isolated from production, a `kv/team/demo` secret with dummy data, and a `lab-reader` account granted only the `lab-reader` policy. Use an isolated environment for tests involving password rotation and lockout so they do not interfere with other tests.

| Test Case | Setup / Action | Expected Outcome |
| --- | --- | --- |
| Valid login | Correct username/password, correct auth mount | Obtains Vault token, reads `team/demo` successfully |
| Wrong password | Submit one incorrect password | No new token issued |
| Wrong user | Nonexistent username | Login fails |
| Wrong auth mount | `path("unknown")` | Vault reports no matching endpoint |
| Policy restriction | Token only has `read` on one path; try another path | Login succeeds; out-of-scope path returns 403 |
| Wrong KV backend | Choose KV v1 when engine is actually KV v2 | Request fails/wrong path; switch to `KeyValueBackend.KV_2` |
| Token TTL | Log in, inspect TTL/renewable | TTL reflects Vault config; not governed by Java password |
| Non-renewable token | Set low max TTL in lab | Client must re-login after limit |
| Password change | Rotate in Vault, update client | Login succeeds with new password, old password rejected |
| App keeps stale password | Vault rotated, Java has not reloaded credential | Subsequent re-login fails; clear alert emitted |
| SSL verification | Invalid truststore | Connection rejected; succeeds once truststore is fixed |
| Lockout control | Limited failed attempts in lab | No unbounded retry loop; clear alert emitted |

**Self-practice exercises:**

1. Enable `userpass` auth and create a `lab-reader` user in your lab Vault.
2. Write a policy granting read-only access to `kv/data/team/demo`; create a test secret under KV v2.
3. Configure `UsernamePasswordAuthenticationOptions.builder().path("userpass")` in Java.
4. Use `VaultTemplate` to read `greeting` and verify its value.
5. Intentionally attempt to read another path and explain why login succeeds while the KV request returns 403.
6. Rotate the password in the test environment and inspect login behavior once the old token is no longer usable.
7. Compare userpass against Kubernetes/JWT auth for a Java service running inside a Pod.

## 10. Key Takeaways

- `userpass` manages usernames/passwords inside Vault, using the `auth/userpass/login/{username}` endpoint to issue tokens.
- The exact Java class names in the Spring Vault Javadoc are **`UsernamePasswordAuthentication`** and **`UsernamePasswordAuthenticationOptions`**, even though the topic title uses `UserPasswordAuthentication`.
- `VaultTemplate` calls Vault with the Vault token supplied by the session manager. Username/password are not sent with every KV request.
- Auth mounts and secrets mounts are separate; reading KV v2 requires the exact `kv/data/...` policy path.
- Passwords do not have a `lease_duration` like Vault tokens; TTL, renewal, re-login, and password rotation are distinct lifecycles to track separately.
- Never retry logins in a tight loop on wrong passwords because Vault enforces user lockout.
- For automated workloads, evaluate Kubernetes/JWT, AppRole, or certificate auth before choosing static passwords.

## References

- [HashiCorp Vault — Userpass auth method](https://developer.hashicorp.com/vault/docs/auth/userpass)
- [HashiCorp Vault — Userpass HTTP API](https://developer.hashicorp.com/vault/api-docs/auth/userpass)
- [HashiCorp Vault — Authentication concepts](https://developer.hashicorp.com/vault/docs/concepts/auth)
- [HashiCorp Vault — Tokens](https://developer.hashicorp.com/vault/docs/concepts/tokens)
- [Spring Vault — Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault — UsernamePasswordAuthentication API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/UsernamePasswordAuthentication.html)
- [Spring Vault — UsernamePasswordAuthenticationOptions builder API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/UsernamePasswordAuthenticationOptions.UsernamePasswordAuthenticationBuilder.html)
- [Spring Vault — VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
