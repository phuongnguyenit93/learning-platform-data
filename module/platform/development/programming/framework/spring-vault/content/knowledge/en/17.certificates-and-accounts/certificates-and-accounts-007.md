# GitHubAuthentication and Tokens Used to Prove Identity

## 1. Problem: A Java Application Proving Its Identity to Vault with GitHub

In **Spring Vault**, the `GitHubAuthentication` class supports logging in to **HashiCorp Vault** using a **GitHub personal access token (PAT)**. Vault queries GitHub to verify who owns the token and whether that person belongs to the configured GitHub organization. After successful authentication, Vault issues a **Vault client token** so `VaultTemplate` can access secrets engines according to granted policies.

This is one way to implement **authentication** and **authorization** based on a GitHub account. In the **Certificates and Accounts** chapter of the **SPRING_VAULT** module, this lesson focuses on **accounts and identity tokens**. The GitHub auth method **does not use X.509 certificates** like Vault TLS certificate auth; managing certificates for the HTTPS connection to Vault is a separate security requirement.

After this lesson, you will:

- Distinguish **GitHub PATs**, **Vault tokens**, and secrets engine tokens/leases.
- Understand the `auth/github/login` flow, organization membership verification, and team/user policy mappings.
- Configure Vault GitHub auth and `GitHubAuthenticationOptions` in a Java application using Spring Vault.
- Know the risks when a PAT is exposed, expired, or missing `read:org` / SSO authorization.
- Practice reading KV v2, handling token renewal, GitHub errors, and integration testing.

> **Scope note:** GitHub auth was designed by HashiCorp primarily for **operators and developers** logging in to Vault. For long-running automated Java workloads, evaluate Kubernetes auth, AppRole, JWT/OIDC, cloud identity, or Vault Agent instead. Placing a personal PAT on a server introduces governance and revocation risks.

## 2. Two Token Layers and Two Authorization Systems

A **GitHub PAT** is a credential proving a GitHub account; a **Vault token** is a credential for accessing Vault resources. They have different issuers, permission scopes, and lifecycles.

| Criterion | GitHub personal access token (PAT) | Vault client token |
| --- | --- | --- |
| Created by | GitHub, tied to a human GitHub account | HashiCorp Vault after successful login |
| Sent to | Vault GitHub auth endpoint receives the PAT, then Vault calls the GitHub API | Vault API via the `X-Vault-Token` header (managed by Spring Vault) |
| Purpose | Proves GitHub username and organization/team membership | Enforces permissions on KV, Transit, PKI, and other Vault paths |
| Authorization | GitHub token scopes/permissions and org rules | Vault ACL policies, token TTL, and token limits |
| Expiration/revocation | Per GitHub policy or token owner | Per Vault token lease/TTL, revocation, and Vault policy |
| If leaked | Can be abused to access GitHub and also used to obtain Vault tokens | Can directly access Vault within policy and TTL limits |

**Never pass a Vault token into the `token` field of a GitHub login.** That field only accepts a **GitHub access token**. After login, do not keep sending the GitHub PAT to read secrets; Spring Vault uses the Vault token returned by the auth method.

Additionally, **dynamic secret leases** (such as database credentials or PKI certificates) have their own lifecycles; renewing a Vault token does not automatically extend every lease the application has acquired.

### 2.1. Authentication Does Not Imply Permission to Read Secrets

A valid PAT from an organization member may log in successfully yet receive only the **default policy** if no mapping or additional permissions exist. Permission to read secrets must be granted via **Vault policies**. Having GitHub repo read access, team membership, or GitHub admin privileges **does not translate into root permissions in Vault**.

### 2.2. Tokens Are Not Certificates

GitHub auth is a user-token authentication method, not mTLS certificate authentication. The application still requires **HTTPS and proper CA trust** to communicate with Vault; an encrypted connection only protects the PAT in transit and does not replace secure token storage and rotation.

## 3. Login Flow from Java to GitHub and Vault

```mermaid
sequenceDiagram
    participant App as Java / Spring Vault
    participant Vault as Vault GitHub auth
    participant GH as GitHub API
    participant KV as Vault KV v2
    App->>App: Retrieve GitHub PAT from secret source
    App->>Vault: POST /v1/auth/github/login {"token":"PAT"}
    Vault->>GH: Verify PAT and owner identity
    GH-->>Vault: GitHub user / org / team memberships
    Vault->>Vault: Verify organization and map policies
    Vault-->>App: client_token, policies, lease_duration
    App->>KV: GET /v1/secret/data/apps/demo (Vault token)
    KV-->>App: Secret data if policy permits
```

Step-by-step walkthrough:

1. Java obtains the **GitHub PAT** from a protected configuration source, potentially via an application-managed token provider; never hardcode the PAT in source code.
2. `GitHubAuthentication` POSTs to Vault's auth mount—defaulting to `/v1/auth/github/login`—with a payload containing the `token` field.
3. Vault calls the GitHub API to verify the token and retrieve user details and organization/team memberships.
4. Vault matches the **organization** configured on the auth method, then applies team and user mappings to assign policies.
5. Vault returns a **Vault token** (with `client_token`, `policies`, `lease_duration`, and `renewable` depending on configuration).
6. `VaultOperations` uses the Vault token to call KV v2 or other secrets engines as allowed by policy.

**Vault does not run an OAuth flow to mint GitHub tokens for users.** Users must possess a valid GitHub PAT created/authorized outside Vault. If GitHub is unreachable or rejects the token, Vault cannot complete authentication.

## 4. GitHub Token Types, Scopes, and Membership

### 4.1. Classic PAT and the `read:org` Scope

Per the Vault GitHub auth documentation, the standard setup uses a **GitHub personal access token (classic)** with the **`read:org`** scope. This scope allows Vault to inspect organization and team membership without granting read access to repository contents.

Ensure the following:

1. The GitHub account is actually a member of the **organization** configured in Vault, such as `example-engineering`.
2. The PAT is valid and permitted by GitHub for use within the organization.
3. For a classic PAT, grant `read:org`; do not add `repo`, `admin:org`, or unnecessary write permissions.
4. If GitHub Enterprise Cloud enables **SAML SSO**, the classic PAT must be **authorized for SSO** to access organization info.
5. Organization policies may restrict or prohibit classic PATs; in that case, evaluate alternative authentication approaches or verify exact support per token type.

**Fine-grained PATs:** GitHub recommends fine-grained tokens in many scenarios because of their narrow scoping. However, Vault GitHub auth documentation does not clearly guarantee official compatibility across all fine-grained PAT setups and required permissions. Do not assume any fine-grained PAT can drop-in replace a classic `read:org` PAT; test against your actual org, **Organization → Members** permissions, SSO, and Vault version while checking vendor support documentation.

### 4.2. Commonly Confused Tokens

| Token | Usable for Vault GitHub Auth Login? | Explanation |
| --- | --- | --- |
| Classic PAT with `read:org`, valid for org | **Yes**, when all membership and SSO policies are satisfied | Matches Vault's official guidance. |
| Classic PAT without `read:org` | **Does not meet typical configuration** | GitHub API does not provide sufficient organization/team data. |
| Fine-grained PAT | **Must verify compatibility** | Organization permissions and API behavior vary by configuration/version. |
| Vault token | **No** | This is Vault's authentication output, not a GitHub credential. |
| GitHub Actions auto-issued `GITHUB_TOKEN` | **Typically no** | Lacks `read:org` needed by Vault GitHub auth; prefer OIDC/JWT workflows to log in to Vault. |
| GitHub deploy key / SSH key | **No** | Used for Git SSH/repository access, not a PAT proving org membership. |

### 4.3. Specific Risks of GitHub Auth

A **`read:org` PAT stolen from a third-party service** can be used to log in to Vault under its owner's identity if the attacker can reach Vault. Therefore, do not treat a PAT as a Vault-dedicated factor. Protect credentials at the source, set reasonably short Vault TTLs, restrict network access to Vault, enable audit logging, and maintain revocation procedures for both **GitHub PATs and Vault tokens**.

For a 24/7 backend service, using a personal account as the service identity creates fragility when an employee leaves, an account is locked, or a PAT expires. Prefer a dedicated workload identity method whenever possible.

## 5. Administrator Setup of the Vault GitHub Auth Method

The following examples use the **`example-engineering`** organization, **`platform-developers`** team, and **`secret/`** KV v2 mount as illustrative data. Vault administrative privileges are required; assume `VAULT_ADDR`, TLS trust, and an admin session are already configured.

### 5.1. Enable and Bind the Organization

```bash
# Enable the auth method at the default mount auth/github/.
vault auth enable github

# Bind the GitHub organization and limit Vault token lifetimes.
vault write auth/github/config \
  organization=example-engineering \
  token_ttl=30m \
  token_max_ttl=2h

# Inspect configuration details (admin privileges).
vault read auth/github/config
```

`organization` is required. For GitHub Enterprise Server, also configure `base_url` pointing to the proper GitHub API and `organization_id` per Vault documentation; do not assume the display org name alone suffices for all Enterprise endpoints.

Vault allows mounting auth at a custom path, e.g., `vault auth enable -path=developer-github github`. The endpoint then becomes `auth/developer-github/login`, and Spring Vault must use `.path("developer-github")`.

### 5.2. Create a Secret-Scoped Vault Policy

```bash
# KV v2 read policy for the demo application.
vault policy write developer-kv - <<'HCL'
path "secret/data/apps/demo/*" {
  capabilities = ["read"]
}
HCL
```

In KV v2, policies must match the real API path containing `data/`. A policy granting read on `secret/apps/demo/*` (missing `data/`) does not allow reading KV v2 payloads.

You can grant additional `read` / `list` permissions on `secret/metadata/apps/demo/*` for admin tooling that needs to list keys or inspect versions, but **do not expand metadata permissions for an app that only reads a specific secret**.

### 5.3. Map Teams and Users to Vault Policies

```bash
# GitHub team slug, not the team's display name.
vault write auth/github/map/teams/platform-developers value=developer-kv

# Optional per-user mapping when needed.
# Illustrative only if account "alice-dev" actually belongs to the organization.
vault write auth/github/map/users/alice-dev value=developer-kv

# Verify mappings.
vault read auth/github/map/teams/platform-developers
vault read auth/github/map/users/alice-dev
```

A user belonging to multiple teams receives policies from all matching mappings; user mappings can grant additional policies beyond team mappings. **There is no per-login role** as in AppRole or some cloud auth methods: permissions are derived from the organization and **user/team mappings**.

The team name in `map/teams/<slug>` must be the **GitHub team slug** (lowercase, path-safe), not a display name containing spaces. If a GitHub user can log in yet lacks permission to read secrets, check mappings before blaming the PAT.

### 5.4. Authorization Principles

| Layer | Condition | Where Is Access Decided? |
| --- | --- | --- |
| GitHub | Valid PAT, org/SSO allowed, sufficient scope | GitHub |
| Vault auth | Organization matches and user/teams resolved | `auth/github/config` with GitHub API |
| Vault policies | Team/user mappings and configured token policies | `auth/github/map/teams/*`, `map/users/*`, `token_policies` |
| Secrets engine | `read` / `update` / `list` granted on each path | Token's Vault ACL policies |
| Java app | Calls right mount, path, and handles errors | Spring Vault / application code |

Never grant the `root` policy to a developer team. For a demo application that only needs to read KV, use a `read` policy scoped to the exact namespace/app path.

## 6. Testing Login with Vault CLI and HTTP API

### 6.1. How the CLI Avoids Exposing the PAT via Command-Line Arguments

After creating a classic PAT with `read:org` scope and authorizing SSO if needed, run:

```bash
# CLI prompts and hides the PAT input; never pass the PAT on the command line.
vault login -method=github

# After login, inspect policies of the current Vault token.
vault token lookup

# With KV v2 mounted at secret/ and demo data populated:
vault kv get -mount=secret apps/demo/config
```

When prompted, enter the **GitHub PAT**. The Vault CLI stores the **new Vault token** in the environment's token helper. Note that a pre-set `VAULT_TOKEN` environment variable causes the CLI to prefer that env token for subsequent commands, creating the illusion of testing the new token while actually using another identity.

Never screenshot, share, or save output showing Vault tokens or PATs. If automated CI verification is required, use mock fixtures or a test Vault with protected credentials.

### 6.2. HTTP Payload and Response

The default endpoint for the auth method is:

```http
POST /v1/auth/github/login
Content-Type: application/json

{
  "token": "<GITHUB_PAT_FROM_SECURE_PROVIDER>"
}
```

Abbreviated example response **with credentials redacted**:

```json
{
  "auth": {
    "client_token": "<REDACTED_VAULT_TOKEN>",
    "policies": ["default", "developer-kv"],
    "metadata": {
      "username": "alice-dev",
      "org": "example-engineering"
    },
    "lease_duration": 1800,
    "renewable": true
  }
}
```

`client_token` is the **Vault** credential used for subsequent requests. `lease_duration` is the TTL granted at login, not the remaining lifetime of the GitHub PAT. `renewable` varies by configuration; never hardcode an assumption that every GitHub auth token is renewable.

## 7. Integrating `GitHubAuthentication` with Spring Vault

### 7.1. Java Configuration with `GitHubAuthenticationOptions`

Spring Vault 3.2+ provides `org.springframework.vault.authentication.GitHubAuthentication` and `GitHubAuthenticationOptions`. This example targets the **Spring Vault 4.1.x** API: the recommended constructor is `GitHubAuthentication(GitHubAuthenticationOptions, VaultClient)`.

**Use the right builder:** use `GitHubAuthenticationOptions.builder()`, then pass the options into `GitHubAuthentication`'s constructor. Do not call `GitHubAuthentication.builder()`.

```java
import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.GitHubAuthentication;
import org.springframework.vault.authentication.GitHubAuthenticationOptions;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class GithubVaultConfiguration extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        // Replace with actual Vault endpoint and trust store/TLS config.
        return VaultEndpoint.from(
            URI.create("https://vault.internal.example:8200"));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        GitHubAuthenticationOptions options =
            GitHubAuthenticationOptions.builder()
                .path("github") // Auth mount at auth/github/
                .tokenSupplier(() -> {
                    // Minimal example: env var supplied by secret manager.
                    // Never hardcode PATs or write tokens to logs.
                    String pat = System.getenv("VAULT_GITHUB_PAT");
                    if (pat == null || pat.isBlank()) {
                        throw new IllegalStateException(
                            "Missing GitHub PAT for Vault login");
                    }
                    return pat;
                })
                .build();

        return new GitHubAuthentication(options, vaultClient());
    }
}
```

Notes:

- `.token(String)` suits a token that stays constant for the application's lifetime; `.tokenSupplier(Supplier<String>)` allows fetching the token fresh whenever login is needed. The token supplier **does not automatically renew the PAT**: the backing source must handle rotation, expiration checks, and supplying a valid value.
- The example uses an environment variable for ease of execution. In production systems, environment variables also risk exposure to privileged processes; prefer secure secret injection from your deployment platform. Never print PATs in exceptions, metrics, traces, or startup logs.
- `vaultClient()` is supplied by `AbstractVaultConfiguration` and uses the HTTP/TLS client configured for Vault. Always verify Vault's certificate; never disable TLS validation to work around 403/SSL errors.
- Choose one authentication configuration mechanism for the application. If the project already uses Spring Cloud Vault auto-configuration, prefer configuring properties in `application.yml` rather than creating a competing `ClientAuthentication` bean.

### 7.2. Spring Cloud Vault Option

When using a **Spring Cloud Vault** version supporting GitHub auth, you can declare:

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.internal.example:8200
      authentication: GITHUB
      github:
        token: ${VAULT_GITHUB_PAT}
        allow-cli-token: false
```

`allow-cli-token: false` prevents unexpectedly reading a PAT from `gh auth token` on a developer workstation when configuration lacks a token. In Spring Cloud Vault versions supporting this option, CLI fallback only activates when `allow-cli-token=true` is explicitly enabled. When using property placeholders as above, provide `VAULT_GITHUB_PAT` from a protected source at deployment time and never commit real values to the repository.

**Do not confuse a GitHub PAT with GitHub Actions' `GITHUB_TOKEN`.** The automatic Actions token lacks the `read:org` scope required for Vault GitHub auth; workflows should prefer logging in to Vault via GitHub Actions OIDC/JWT rather than a personal PAT.

### 7.3. Reading KV v2 After Receiving the Vault Token

`GitHubAuthentication` is only responsible for logging in. From that point on, all secret reads use the obtained Vault token through `VaultOperations` (typically implemented by `VaultTemplate`).

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

@Service
public class DemoSecretReader {

    private final VaultKeyValueOperations kv;

    public DemoSecretReader(VaultOperations vaultOperations) {
        this.kv = vaultOperations.opsForKeyValue(
            "secret", KeyValueBackend.KV_2);
    }

    public String serviceEndpoint() {
        VaultResponse response = kv.get("apps/demo/config");
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Secret is unavailable");
        }

        Object value = response.getData().get("endpoint");
        if (!(value instanceof String endpoint) || endpoint.isBlank()) {
            throw new IllegalStateException(
                "Field 'endpoint' is missing or invalid");
        }

        return endpoint;
    }
}
```

When using `opsForKeyValue("secret", KV_2)`, do not include `data/` in the logical path; Spring Vault automatically calls HTTP `secret/data/apps/demo/config`. If Java receives `403` here while GitHub login succeeded, inspect **Vault policy mappings** rather than assuming the PAT is wrong.

## 8. Token Lifecycle, Membership Changes, and Revocation

At least three independent changes must be managed separately:

1. **GitHub PAT rotated, expired, or revoked:** subsequent new logins may fail. Update the PAT source/supplier before re-authenticating; previously issued Vault tokens do not automatically adopt the new PAT.
2. **Vault client token TTL expires or is revoked:** Vault rejects new requests using that token. Spring Vault's `LifecycleAwareSessionManager` can manage renewal and re-login according to token properties.
3. **User leaves organization or team, or policy mapping changes:** new authentications evaluate current membership; effects on already-issued Vault tokens depend on TTL, policies, and renew/revoke mechanisms. Do not treat removing a user from GitHub as an instant revocation of all previously issued Vault tokens.

### 8.1. Why Are Short TTLs and Deliberate Revocation Necessary?

If a PAT is leaked, an attacker can request new Vault tokens with the user's permissions. Handle both the **GitHub PAT** and related **Vault tokens**:

- Revoke or replace the PAT in GitHub, inspect audits, and trace the leak source.
- Track down and revoke potentially abused Vault tokens—for instance via token accessors or admin-approved revocation paths.
- Configure `token_ttl`, `token_max_ttl`, and network access restrictions; consider `token_bound_cidrs` if infrastructure allows.
- If you only alter GitHub policy mappings without revoking old tokens, do not assume every issued token immediately loses its previous permissions. Verify via requests and incident response procedures.

TTL parameters configured at `auth/github/config` (or tuned on the auth mount) must align with your token architecture. Never issue perpetual tokens for individual workflows just to avoid implementing refresh handling.

### 8.2. Token Management in Java

| Issue | Handling |
| --- | --- |
| PAT expired | PAT source needs rotation; supplier can read the fresh value at re-login. |
| Vault token renewable | Use a session manager supporting renewal within allowed TTLs. |
| Vault token non-renewable / hits max TTL | Re-login, requiring a still-valid PAT. |
| GitHub API experiencing outage | New logins fail; apply bounded retries/backoff for transient errors. |
| Token discovered to be leaked | Revoke both PAT and related Vault tokens; audit logins/secret reads. |
| User changes teams | Immediately review granted Vault policies, current TTLs, and revocation needs. |

**Warning:** renewal for external auth methods may require Vault to re-query the identity provider and deny renewal if membership is no longer valid; exact behavior depends on version and configuration. For safety, always maintain a procedure to **revoke** issued Vault tokens when organizational permissions change urgently.

## 9. Common Issues and Diagnostics

| Symptom | Likely Cause | Identification and Resolution |
| --- | --- | --- |
| GitHub login rejected | PAT expired, revoked, mistyped, or blocked by org policy | Verify PAT status via GitHub API in a secure environment; regenerate or re-authorize. |
| User is in org, but login behaves unexpectedly | PAT lacks `read:org`, private membership, missing SSO authorization, or insufficient API permission | Check scopes and org permissions per PAT type; authorize SSO for classic PATs. |
| Login succeeds, but only gets `default` policy | Team not mapped, wrong team slug, user not in team, or SSO hides team from Vault | Inspect `map/teams`, `map/users`, membership, and org settings. |
| Vault returns error authenticating via GitHub | GitHub API timeout, rate limit, or TLS/proxy issue | Check connectivity from **Vault server → GitHub API**, latency, and credential-redacted logs/audits. |
| GitHub Enterprise does not work | Wrong `base_url` / `organization_id` | Verify actual API URL and organization ID. |
| Login succeeds, but KV returns `403` | Vault policy lacks permission on `secret/data/...` | Check token policies and exact KV v2 path; fix mapping/policy. |
| Java reports missing token | `VAULT_GITHUB_PAT` unset, blank, or supplier cannot read secret source | Verify secret injection; never print tokens to logs. |
| Running in GitHub Actions and login fails | Used default `GITHUB_TOKEN` instead of an org-scoped PAT | Consider OIDC/JWT auth; do not attempt unsupported privilege expansion on `GITHUB_TOKEN`. |
| Active token expires | Vault token TTL/max TTL, renewal unavailable, or GitHub PAT expired when re-login is needed | Inspect `LifecycleAwareSessionManager`, auth mount TTLs, and PAT source. |
| Java cannot connect to Vault | Vault endpoint, TLS trust, DNS, firewall, or proxy | Check HTTPS connectivity and certificates; never disable TLS verification. |

When inspecting responses, distinguish **authentication failures** (no token issued) from **authorization failures** (Vault token issued, secret access denied). Never `catch (Exception)` and return "secret not found": that masks `403`, `5xx`, and timeout errors.

### GitHub API and Observability

Vault must call the GitHub API. If network glitches, GitHub rate limits, or SSO issues occur, Java code may only observe a login failure. Combine Vault audit records, Vault server logs, and GitHub organization audit logs under proper access controls; avoid putting GitHub PATs, `auth/github/login` request bodies, or Vault client tokens into logs.

## 10. Practice Scenarios and Integration Testing

Use a **test** Vault and GitHub organization; create KV v2 with dummy data, read-only policies, short-lived PATs, and a demo team. Never commit PATs or paste credentials into issues/CI logs. Every scenario must verify **login outcome** and **secret read authorization** separately.

| Case | Condition / Action | Expected Result |
| --- | --- | --- |
| A — Valid member | Classic PAT `read:org`, user in org + mapped team | Login succeeds; Vault token carries `developer-kv`. |
| B — Non-member | Use PAT from a GitHub user outside the org | Vault refuses to issue a Vault token. |
| C — Missing `read:org` | Use PAT lacking scope to inspect membership | Login/membership lookup lacks permissions; expected policy not granted. |
| D — Wrong team slug | Map display name instead of actual slug | Mapping does not apply; Vault token lacks team policy. |
| E — Unauthorized SSO | Create classic PAT without authorizing org SAML SSO | GitHub API cannot read org as required; login or mapping fails. |
| F — Valid token, wrong policy | Login succeeds, no `read` on KV v2 path | KV GET returns `403`, authorization error. |
| G — GitHub API unreachable | Simulate timeout from Vault → GitHub | New logins fail; app does not bypass authentication. |
| H — GitHub PAT expired | Revoke PAT then attempt re-login | New login fails; update token source before retrying. |
| I — Vault token expired | Lower TTL in test environment | Renews or re-logs in per config; valid PAT required for re-login. |
| J — Lost membership | Remove user from org/team; evaluate old and new tokens | New logins and policies reflect removal; proactively revoke old tokens when immediate cutoff is required. |
| K — Spring Cloud Vault | Provide `VAULT_GITHUB_PAT` and configure `authentication: GITHUB` | Application obtains Vault token and reads KV within policy. |
| L — GitHub Actions | Use default `GITHUB_TOKEN` | Do not treat it as a `read:org` PAT; use appropriate OIDC/JWT flow. |

**Java unit tests:** mock `ClientAuthentication` or HTTP requests to Vault to test login payloads, missing PAT handling, error responses, KV reading logic, and ensuring tokens are never logged. You cannot prove membership with a mock Vault returning an arbitrary token.

**Integration tests:** use a real Vault and a test GitHub organization/team (or a compatible service replicating auth policies). Verify mappings, SSO if enabled, networking, TTLs, logout/revocation, and retries. If running Vault in Testcontainers, test in an isolated environment while still requiring a **real GitHub API or properly integrated mock** to verify the path from Vault to GitHub.

## 11. When to Choose GitHub Authentication vs Another Mechanism?

| Scenario | Recommendation and Rationale |
| --- | --- |
| Developers using Vault CLI to read dev secrets | GitHub auth is convenient when org/teams already reflect user roles and Vault policies are scoped tightly. |
| Internal tool running under an operator's account | `GitHubAuthentication` can work if PATs, scopes, lifecycles, and network controls are properly managed. |
| Long-running Java backend on Kubernetes | Prefer Kubernetes auth or appropriate workload identity; reduce dependence on personal PATs. |
| Java on EC2/Azure/GCP | Consider workload-bound cloud auth methods (AWS IAM, Azure, GCP). |
| GitHub Actions workflow | Prefer JWT/OIDC auth with GitHub Actions OIDC, restricting claims/audience and Vault policies. |
| Service with managed client certificates | Vault cert auth may fit; requires managing keys/certs, CAs, and rotation. |
| Machine without cloud identity needing machine auth | Consider AppRole with secure SecretID delivery and rotation. |

Select the mechanism based on **who is proving identity**: a GitHub user, a Kubernetes/cloud workload, or a client holding a certificate's private key. Do not use a GitHub PAT merely because your source code is hosted in a GitHub repository.

## 12. Self-Check Questions

1. Why must `GitHubAuthentication` receive a GitHub PAT rather than a Vault token?
2. Why is a user with admin permissions in a GitHub organization still not guaranteed to read `secret/data/apps/demo/config`?
3. What is the purpose of `read:org`? Is `repo` permission required for Vault to verify membership?
4. Team `Platform Developers` has slug `platform-developers`: which value must be used to map the team?
5. A PAT is valid and the user belongs to the org, yet Java gets `403` reading KV v2: which layers should you inspect?
6. When a user is removed from a GitHub team, why should you consider revoking already-issued Vault tokens?
7. Why is the default `GITHUB_TOKEN` in GitHub Actions different from a PAT used for Vault GitHub auth?
8. If a Java backend runs 24/7, why are Kubernetes/cloud/JWT auth methods generally preferred over personal PATs?

**Key takeaway:** `GitHubAuthentication` uses a **GitHub PAT to prove identity to Vault**; Vault checks organization membership, assigns policies based on team/user mappings, and issues a **Vault token**. Subsequent KV, Transit, or PKI requests use the **Vault token**; actual authorization is enforced by Vault ACL policies. Controlling PATs, TTLs, SSO, membership, networking, and token revocation are mandatory parts of a secure design.

## 13. References

- HashiCorp Vault, [GitHub auth method](https://developer.hashicorp.com/vault/docs/auth/github): authentication via PAT, `read:org`, organization/team mapping, SSO, and user-focused recommendations.
- HashiCorp Vault, [GitHub auth HTTP API](https://developer.hashicorp.com/vault/api-docs/auth/github): `config`, `map/teams`, `map/users`, and `login`.
- Spring Vault, [Authentication Methods — GitHub Authentication](https://docs.spring.io/spring-vault/reference/vault/authentication.html): `GitHubAuthentication` in Java configuration.
- Spring Vault Javadoc, [GitHubAuthentication](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/GitHubAuthentication.html) and [GitHubAuthenticationOptions builder](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/GitHubAuthenticationOptions.GithubAuthenticationOptionsBuilder.html).
- Spring Cloud Vault, [Authentication methods — GitHub](https://docs.spring.io/spring-cloud-vault/reference/authentication.html): `authentication: GITHUB`, token, and `allow-cli-token`.
- GitHub Docs, [Managing your personal access tokens](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens): creating PATs, expiration, and permissions.
- GitHub Docs, [Authorizing a personal access token for use with SSO](https://docs.github.com/en/enterprise-cloud@latest/authentication/authenticating-with-single-sign-on/authorizing-a-personal-access-token-for-use-with-single-sign-on): SAML SSO and classic PATs.
- HashiCorp Vault, [Authentication concepts](https://developer.hashicorp.com/vault/docs/concepts/auth): Vault tokens, lifecycle, and the authentication/authorization relationship.
