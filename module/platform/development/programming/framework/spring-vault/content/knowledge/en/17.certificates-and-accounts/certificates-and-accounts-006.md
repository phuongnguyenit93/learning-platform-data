# Using the Appropriate Mechanism for LDAP, Okta, and RADIUS in Spring Vault

## 1. Three Identity Systems, Three Vault Authentication Methods

A Java application using **Spring Vault** to access HashiCorp Vault via `VaultTemplate` must prove its identity before reading secrets, invoking Transit encryption, or using PKI. When an enterprise already manages **human accounts** in LDAP, Okta, or RADIUS, Vault provides corresponding **auth methods** to authenticate users against the external system and issue a **Vault token** carrying appropriate permissions.

This lesson belongs to the **Certificates and Accounts** chapter. Its main goal is to select the right mechanism for the identity source, configure connectivity, map accounts or groups to Vault policies, integrate with Spring Vault, and verify authorization outcomes. These mechanisms are primarily intended for **user account logins**; automated server applications should generally use workload identities such as Kubernetes auth, JWT/OIDC for supported workloads, or AppRole depending on the deployment model. Never embed employee LDAP/Okta/RADIUS passwords in background services.

### Quick Comparison

| Criterion | LDAP | Okta auth | RADIUS |
| --- | --- | --- | --- |
| Authentication source | LDAP server or Active Directory | Okta organization and Okta Authentication API | RADIUS server supporting **PAP** |
| Default auth mount | `auth/ldap/` | `auth/okta/` | `auth/radius/` |
| Login credentials | Username/password | Username/password; optionally TOTP/Okta Verify per configuration | Username/password verified by RADIUS |
| Common permission mapping | LDAP group or user → Vault policy | Okta group or user → Vault policy | Registered username → Vault policy |
| Key configuration | URL, DN, user/group filters, TLS, optional bind account | Domain/organization, API token, groups, MFA | Host, UDP port, shared secret, user mapping |
| Things to watch out for | Wrong DN and group filter, untrusted TLS, nested groups | API token/groups, interactive MFA, Okta policies | PAP, UDP connectivity, shared secret, and unregistered user permissions |

**LDAP auth, Okta auth, and RADIUS auth are not secrets engines.** They verify identity and issue tokens. After login, Vault continues enforcing ACLs on secrets engine paths; a user's `read` permission cannot be inferred merely from a valid password.

General flow:

~~~mermaid
flowchart LR
    U["User / CLI / Java client"] -->|"username + password"| V["Vault auth mount"]
    V -->|"Verify"| I{"LDAP, Okta, or RADIUS"}
    I -->|"Accept"| P["Map user / group to policy"]
    I -->|"Reject"| X["Do not issue Vault token"]
    P --> T["Vault token with TTL and policies"]
    T -->|"API call from VaultTemplate"| A{"Vault ACL"}
    A -->|"Allow"| S["KV v2 / Transit / PKI"]
    A -->|"Deny"| D["403 permission denied"]
~~~

A successful login proves **authentication** passed, whereas reading a specific secret proves **authorization** on that secret. Both conditions must be verified independently.

## 2. Lab Preparation: Shared Policies and Test Data

The examples use a test Vault over HTTPS, a KV v2 mount at `secret/`, two dummy secrets, and two policies:

| Data | Logical CLI Path | API Path Used in Vault ACL |
| --- | --- | --- |
| Reporting Dev | `secret/dev/reporting` | `secret/data/dev/reporting` |
| Reporting Prod | `secret/prod/reporting` | `secret/data/prod/reporting` |

Set this up with a Vault admin or an identity scoped only for lab setup; never run admin commands with a Vault token issued to regular users:

~~~bash
# Only run enable if the secret/ mount does not already exist.
vault secrets enable -path=secret -version=2 kv

vault kv put -mount=secret dev/reporting username=report-dev-sample
vault kv put -mount=secret prod/reporting username=report-prod-sample
~~~

Create `reporting-dev-read.hcl`:

~~~hcl
path "secret/data/dev/reporting" {
  capabilities = ["read"]
}
~~~

And `reporting-prod-read.hcl`:

~~~hcl
path "secret/data/prod/reporting" {
  capabilities = ["read"]
}
~~~

Load the policies into Vault:

~~~bash
vault policy write reporting-dev-read reporting-dev-read.hcl
vault policy write reporting-prod-read reporting-prod-read.hcl
~~~

All three login methods will be configured so the test account receives `reporting-dev-read`. The key verification test is: **Dev read succeeds, Prod read is denied**. Note: Vault CLI `vault kv get -mount=secret dev/reporting` handles the KV v2 `data/` segment automatically; in ACLs you must write `secret/data/dev/reporting` explicitly.

All usernames, hosts, and secret values in this lesson are illustrative only. When using real LDAP, Okta, or RADIUS systems, you need an authorized test environment, dedicated accounts, and proper network connectivity.

## 3. LDAP Auth: Using Directories and LDAP Groups to Grant Vault Policies

### 3.1. When to Choose LDAP?

Choose **LDAP auth** if your organization already runs OpenLDAP or Active Directory and wants users to authenticate with directory accounts. Vault connects to the LDAP server to check login credentials, can look up users and groups by DN/filter, and maps them to policies. LDAP does not require duplicating user passwords inside Vault.

Example directory entries:

~~~text
ou=People,dc=example,dc=org
  uid=alice,ou=People,dc=example,dc=org

ou=Groups,dc=example,dc=org
  cn=vault-reporting-dev,ou=Groups,dc=example,dc=org
~~~

Suppose group `vault-reporting-dev` contains `alice`. For Vault to find members accurately, match the **LDAP server's schema**: `groupOfNames` commonly uses the `member` attribute, whereas some directory configurations use `memberUid` or `memberOf`. Do not copy `groupfilter` blindly between OpenLDAP and Active Directory if their group schemas differ.

### 3.2. Configuring LDAP over TLS

~~~bash
# Enable only if auth/ldap is not already mounted.
vault auth enable -path=ldap ldap

# Environment variable loaded securely by the admin session.
vault write auth/ldap/config \
  url="ldaps://ldap.example.org:636" \
  userdn="ou=People,dc=example,dc=org" \
  userattr="uid" \
  groupdn="ou=Groups,dc=example,dc=org" \
  groupfilter="(&(objectClass=groupOfNames)(member={{.UserDN}}))" \
  groupattr="cn" \
  binddn="cn=vault-reader,ou=ServiceAccounts,dc=example,dc=org" \
  bindpass="$LDAP_BIND_PASSWORD" \
  certificate=@ldap-ca.pem \
  insecure_tls=false
~~~

In this example:

- `url` uses LDAPS; `certificate` is the CA PEM helping Vault verify the LDAP server certificate. If the server uses LDAP on port 389 with StartTLS, use `starttls=true` and configure the URL accordingly. Never disable TLS checks to work around CA errors in production.
- `userdn` and `userattr` control user lookup; `groupdn`, `groupfilter`, and `groupattr` control group queries.
- `binddn`/`bindpass` uses an account permitted to **search** users and groups; it is not the account granted policies by Vault when `alice` logs in. The bind account should have minimal read-only directory privileges.
- `{{.UserDN}}` is a template variable substituted by **Vault LDAP auth** with the resolved DN; the double braces are part of the filter, not shell syntax.

Never put `LDAP_BIND_PASSWORD` in source code or logs. Even when read from an environment variable, passing a password as a CLI argument can expose it in process listings or shell audit logs on some systems; production setups should use secret deployment tools and secure input mechanisms managed by the organization.

### 3.3. Mapping Groups and Users to Policies

~~~bash
# LDAP group vault-reporting-dev is granted read access to Reporting Dev.
vault write auth/ldap/groups/vault-reporting-dev \
  policies=reporting-dev-read

# Inspect mapping using an admin identity.
vault read auth/ldap/groups/vault-reporting-dev
~~~

If individual permissions are needed in a lab, the `auth/ldap/users/<username>` endpoint allows mapping policies directly. In operations, prefer group-based mappings where possible so personnel changes are governed in the directory, while verifying that Vault actually resolves group membership.

A user tests logging in via the CLI:

~~~bash
vault login -method=ldap username=alice
# The CLI prompts for the password without echoing characters.
~~~

After login, Vault returns a token and a list of policies. If the password is correct but the group is not mapped, the user can still log in successfully without receiving `reporting-dev-read`. That is why you must verify **actual policies and permissions**, not merely login success.

Test wrong passwords, unmapped groups, CA errors, and membership changes. When a member's access is revoked, consider **revoking already-issued Vault tokens**: updating an LDAP group does not automatically alter policies on still-valid tokens.

## 4. Okta Auth: Centralized Identity Authentication and MFA Checks

### 4.1. Choosing the Right Okta Integration Type

Vault **Okta auth** uses username/password login via the Okta Authentication API; depending on organizational settings, users may need Okta Verify Push or a TOTP code. This differs from **Vault JWT/OIDC auth**: browser redirect login and ID token/OIDC flows should be designed separately with the `jwt/` auth method if that is the requirement. Do not equate "we use Okta" with "we must use Okta auth"; the choice depends on the interaction model and IdP policy.

Okta auth fits when an organization uses Okta for employees, wants authentication from the Vault CLI or an application with an **interactive user login session**, and maps Okta groups to Vault policies. Never use an individual's password and MFA codes as long-lived credentials for a background daemon.

### 4.2. Configuring an Okta Organization

~~~bash
vault auth enable -path=okta okta

vault write auth/okta/config \
  base_url="okta.com" \
  org_name="dev-example" \
  api_token="$OKTA_API_TOKEN"
~~~

Replace `dev-example` with your actual organization name. The host may differ from `okta.com` when an organization uses another supported domain; confirm with your Okta administrator before configuring.

`api_token` allows Vault to call the Okta API, including querying group membership. Without an API token, do not expect Vault to fetch groups from Okta automatically; relying solely on local group mappings without an API token has deprecation/support caveats in Vault documentation. This token needs minimal Okta API privileges and must be stored, rotated, and revoked under enterprise policy.

### 4.3. Mapping Okta Groups and Testing MFA

Suppose user `bob` belongs to Okta group `vault-reporting-dev`. In Vault:

~~~bash
vault write auth/okta/groups/vault-reporting-dev \
  policies=reporting-dev-read

vault read auth/okta/groups/vault-reporting-dev
~~~

Even though group names in LDAP and Okta may be identical, `auth/ldap/groups/...` and `auth/okta/groups/...` belong to **two independent auth mounts**. A mapping in LDAP does not automatically create a corresponding mapping in Okta.

Interactive login:

~~~bash
vault login -method=okta username=bob
~~~

With a supported MFA factor, the Vault CLI can handle Okta Verify Push steps or accept TOTP:

~~~bash
# The user enters the actual TOTP value from their device.
vault login -method=okta username=bob totp=123456 provider=OKTA
~~~

The code `123456` is only a placeholder illustrating command syntax, not a usable code. Passing an OTP directly on the command line can leave traces in shell history or process listings; prefer organization-approved interactive login flows. When multiple TOTP providers exist, `provider` identifies the code source; specific MFA capabilities depend on Okta policies and the Vault version.

**Warning:** do not enable `bypass_okta_mfa` to avoid interactive login failures; that can weaken security or skip important account-state checks. If Vault-level MFA policies are needed, evaluate Vault's own MFA capabilities and IdP rules.

Test denied MFA, users outside mapped groups, and Okta API tokens lacking group-query permissions. Because MFA may require a physical device, separate interactive tests from CI unit tests and never hardcode personal OTPs in code.

## 5. RADIUS Auth: Authenticating via RADIUS Server and Managing User Mappings

### 5.1. Characteristics and Limitations

Vault **RADIUS auth** communicates with a RADIUS server accepting the **PAP** (Password Authentication Protocol) mechanism. Vault sends authentication requests to RADIUS using the configured host, port, and **shared secret**. When RADIUS accepts, Vault can map a registered username to Vault policies.

RADIUS often appears in legacy centralized authentication infrastructure, with important caveats:

- Traditional RADIUS typically uses **UDP port 1812** and a shared secret between both sides. Do not treat this as equivalent to an end-to-end HTTPS channel; protect traffic between Vault and RADIUS via network segmentation, tunnels, or controls matching organizational policy.
- **PAP** requires the server to support that authentication method; do not assume every RADIUS server configured solely for EAP/CHAP is compatible.
- Vault **does not automatically derive Vault policies from arbitrary RADIUS groups** the way LDAP/Okta query groups. The common pattern is mapping specific usernames or assigning a general policy for unregistered users.

### 5.2. Connecting a RADIUS Server

~~~bash
vault auth enable -path=radius radius

vault write auth/radius/config \
  host="radius.example.org" \
  port=1812 \
  secret="$RADIUS_SHARED_SECRET" \
  unregistered_user_policies="" \
  token_ttl=15m
~~~

`RADIUS_SHARED_SECRET` must come from a secure secret delivery mechanism, never committed to repos or printed to logs. Setting `unregistered_user_policies=""` intentionally prevents granting an application policy to every account authenticated by RADIUS that lacks a Vault user mapping. Never add `reporting-dev-read` to this value if only a specific subset of users should read the secret.

Map user `carol`:

~~~bash
vault write auth/radius/users/carol \
  policies=reporting-dev-read

vault read auth/radius/users/carol
~~~

Log in:

~~~bash
vault login -method=radius username=carol
~~~

The user enters the corresponding password when prompted by the Vault CLI. For a RADIUS user who authenticates successfully without a mapping in `auth/radius/users/`, Vault may still issue a token with the default policy; it does **not automatically** receive the Dev policy when `unregistered_user_policies` is empty. Therefore, test KV access to verify denial.

When testing RADIUS, test wrong passwords, unmapped users, shared secret/UDP failures, and reading keys outside policy. If complex group-based permissions are required, define how user mappings are synchronized or consider an auth mechanism with native group mapping.

## 6. Calling from Java with Spring Vault

Spring Vault supports username/password login methods for `userpass`, **LDAP**, **Okta**, and **RADIUS**. In modern versions, `UsernamePasswordAuthenticationOptions` lets you choose the **auth mount path** via `.path(...)`; `UsernamePasswordAuthentication` uses that information to obtain a Vault token. Reading secrets after authentication still uses `VaultTemplate`, regardless of which identity source authenticated the user.

### 6.1. Configuring `ClientAuthentication` by Mount

This is an example for an **interactive application authorized to use test accounts**, configured to connect to Vault over HTTPS:

~~~java
import java.net.URI;
import java.util.Set;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.UsernamePasswordAuthentication;
import org.springframework.vault.authentication.UsernamePasswordAuthenticationOptions;
import org.springframework.vault.config.AbstractVaultConfiguration;
import org.springframework.vault.client.VaultEndpoint;

@Configuration
public class HumanVaultAuthenticationConfig extends AbstractVaultConfiguration {

    @Value("${example.vault.uri}")
    private URI vaultUri;

    @Value("${example.vault.auth-mount}")
    private String authMount;

    @Value("${example.vault.username}")
    private String username;

    @Value("${example.vault.password}")
    private String password;

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(vaultUri);
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        if (!Set.of("ldap", "okta", "radius").contains(authMount)) {
            throw new IllegalArgumentException("Unsupported Vault auth mount");
        }

        UsernamePasswordAuthenticationOptions options =
            UsernamePasswordAuthenticationOptions.builder()
                .path(authMount)
                .username(username)
                .password(password)
                .build();

        return new UsernamePasswordAuthentication(options, vaultClient());
    }
}
~~~

`@Value` properties use Spring's `${...}` syntax; this is wiring illustration only. Load passwords from a protected credential source and never commit them to Git or logs.

Example properties:

~~~properties
example.vault.uri=https://vault.example.org:8200
example.vault.auth-mount=ldap
example.vault.username=alice
# Password supplied via a secure secret source, never committed.
~~~

Change `example.vault.auth-mount` to `okta` or `radius` to select another method; each mount must be preconfigured by an admin. **Do not default** to `userpass`: omitting `.path("ldap")` can cause login to hit the wrong backend. In environments with custom mounts like `corp-ldap/`, update the allowlist and path to match the actual auth mount exactly.

**Regarding Okta MFA:** `UsernamePasswordAuthenticationOptions` also offers `.totp(...)` in supported versions. Use it only if the code is collected from the user during an interactive login session and refreshed each time; the static password wiring above does not cover Okta Push/number-challenge flows. Design an interactive login app or OIDC for those flows.

**Regarding password lifecycle:** the `@Value` example only illustrates configuration; production environments require secure credential sources, clearing from memory where feasible, trusted TLS, and rotation handling when passwords expire. Configuration APIs may vary across Spring Vault versions; consult documentation for your project's exact version.

### 6.2. Reading KV v2 After Authentication

~~~java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.Versioned;

@Service
public class ReportingSettingsService {

    private final VaultTemplate vaultTemplate;

    public ReportingSettingsService(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public String readDevUsername() {
        Versioned<Map<String, Object>> response =
            vaultTemplate.opsForVersionedKeyValue("secret")
                .get("dev/reporting");

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Reporting Dev secret missing");
        }

        Object value = response.getData().get("username");
        if (!(value instanceof String)) {
            throw new IllegalStateException("Unexpected secret format");
        }
        return (String) value;
    }
}
~~~

Whether `VaultTemplate` can read `dev/reporting` depends on the Vault token's policy. If you switch the path to `prod/reporting` while the token only carries `reporting-dev-read`, Vault must reject the request. For KV v2, `opsForVersionedKeyValue("secret")` takes the **mount path** and `.get("dev/reporting")` takes the **key path**; do not add `data/` here.

Spring Vault provides `SessionManager` to manage the authentication token, including renewal or re-authentication when configured appropriately. Tokens from LDAP/Okta/RADIUS do not live forever; handle `403` responses, token expiration, and permission changes according to backend policies and user sessions. Never log passwords, tokens, or secret contents from exceptions or HTTP bodies.

### 6.3. Distinguishing Interactive Users from Background Servers

| Scenario | Appropriate Approach |
| --- | --- |
| Employee using Vault CLI with an LDAP account | LDAP auth + LDAP groups mapped to policies. |
| Employee using Okta and required to pass MFA | Interactive Okta auth or OIDC auth per login requirements. |
| Enterprise with RADIUS/PAP and test accounts | RADIUS auth + dedicated user mappings. |
| Java backend running without a logged-in user | Workload authentication (Kubernetes/JWT/AppRole...) and a dedicated service policy. |
| UI has LDAP/Okta users while backend needs service secrets | Separate application user identity from backend service identity; avoid reusing user passwords as long-lived credentials. |

In a multi-user web application, a singleton `VaultTemplate` backed by a shared `SessionManager` normally holds **one Vault identity**. Do not use it implicitly to represent all employee accounts simultaneously; if per-user Vault authorization is needed, design separate per-identity sessions and tokens, manage revocation, and prevent token leakage across requests.

## 7. Testing Logins and Access Policies

All three auth methods share similar login APIs. When mounted at their default paths, the user submits a password and Vault returns a token in `auth.client_token` on success:

| Method | Login API Path |
| --- | --- |
| LDAP | `POST /v1/auth/ldap/login/:username` |
| Okta | `POST /v1/auth/okta/login/:username` |
| RADIUS | `POST /v1/auth/radius/login/:username` |

Basic request body:

~~~json
{
  "password": "PASSWORD_FOR_TEST_ONLY"
}
~~~

If Okta requires TOTP, additional `totp` and `provider` fields may be included. Never send passwords over plain HTTP, never send JSON containing passwords to logs/traces, and never place them into automated tests running in unsecured environments.

### 7.1. Minimum Test Matrix

| Case | Identity | Login Result | KV v2 Result |
| --- | --- | --- | --- |
| LDAP-01 | LDAP `alice`, group `vault-reporting-dev` | PASS | Dev read PASS; Prod DENY. |
| LDAP-02 | Another LDAP user, wrong password | DENY | No Vault token issued. |
| LDAP-03 | Valid LDAP user with no mapped policy | May PASS | Dev DENY. |
| OKTA-01 | Okta `bob`, matching group, MFA completed | PASS | Dev read PASS; Prod DENY. |
| OKTA-02 | Okta `bob`, MFA denied | DENY | No Vault token issued. |
| OKTA-03 | Okta user not in mapped group | May PASS | Dev DENY. |
| RADIUS-01 | RADIUS `carol`, with user mapping | PASS | Dev read PASS; Prod DENY. |
| RADIUS-02 | RADIUS user rejected | DENY | No Vault token issued. |
| RADIUS-03 | Valid RADIUS user, unregistered | May PASS | Dev DENY when `unregistered_user_policies` grants no access. |
| TTL-01 | Vault token expired or revoked | No login at this step | Requests with old token DENY; re-authentication required. |

To check actual capabilities for a token **already issued to the target user**, run:

~~~bash
vault token capabilities secret/data/dev/reporting
vault token capabilities secret/data/prod/reporting
~~~

With policy `reporting-dev-read`, the Dev key must show `read` and the Prod key must lack `read` (usually displaying `deny`). Confirm further with real requests:

~~~bash
vault kv get -mount=secret dev/reporting
vault kv get -mount=secret prod/reporting
~~~

The second command must return an authorization error. If you hit `404` because the key is missing, `503` because Vault is unavailable, or DNS/TLS errors, do **not** mark the "Prod DENY" case as PASS: confirm an actual permission error (typically `403 permission denied`).

Never run permission tests with a root token: a root token bypasses normal ACLs, making results unrepresentative of real users. Keep login test outcomes and KV access test outcomes separate.

## 8. Common Errors and Fault Isolation

| Symptom | Where to Investigate | Troubleshooting Hint |
| --- | --- | --- |
| LDAP login fails despite right password | LDAP connection, TLS/CA, `userdn`, `userattr`, `binddn`/`bindpass` | Check network, CA, search permissions, and actual DNs. |
| LDAP login PASSES but policy is missing | `groupdn`, `groupfilter`, `groupattr`, group mapping | Inspect group mappings and membership results; check directory schema. |
| Okta login fails after password | Okta status/MFA, host, organization, Okta API auth | Check user status, MFA, and Okta config; do not disable MFA to bypass errors. |
| Okta login PASSES but groups are not mapped | Okta API token, group membership, `auth/okta/groups/` | Verify API token permissions, group names, and mappings. |
| RADIUS login times out | Host/UDP 1812, firewall, shared secret, RADIUS backend | Inspect Vault and RADIUS logs; verify secure network path. |
| RADIUS login PASSES but Dev is DENIED | User mapping or `unregistered_user_policies` grants no access | Check `auth/radius/users/:username`, verify expected policy. |
| Login PASSES but KV returns `403` | Vault ACL and KV v2 API path | Check `secret/data/...` and token/policy list. |
| Group changed but old token still reads | Policies are attached when the token is issued | Revoke tokens as needed, shorten TTLs, re-establish user sessions. |
| Java logs into wrong backend | Misconfigured mount path or missing `.path(...)` | Compare `vault auth list`, fix mount name in `UsernamePasswordAuthenticationOptions`. |
| Java intermittently fails to read secrets | Token TTL/renewal, no credential refresh, network errors | Track token lifecycle, check `SessionManager`, avoid infinite login retries on wrong password. |

If Vault has an audit device enabled, inspect records at `auth/ldap/login`, `auth/okta/login`, `auth/radius/login`, and `secret/data/...` to determine whether an error occurred at **login** or **secret access**. Never emit passwords, shared secrets, API tokens, OTPs, or Vault tokens into application logs. Audit logs must also have controlled read permissions and retention periods.

In production systems, monitor login failures by auth mount, `403` rates on secrets engines, token revocation/expiration, IdP latency, and LDAP/Okta/RADIUS connectivity issues. Configure bounded retries and appropriate alerts to avoid triggering login storms during external identity outages.

## 9. Applying Security Policies and Account Lifecycles

### Least Privilege

1. **TLS/transport:** Vault must be accessed over HTTPS with verified certificates; LDAP should use LDAPS/StartTLS; RADIUS PAP traffic must be protected by appropriate network infrastructure.
2. **Admin secrets:** LDAP bind passwords, Okta API tokens, and RADIUS shared secrets must carry least privilege, be stored securely, and be rotated periodically.
3. **Vault policies:** Grant `read` on specific keys; never grant `root`, `sudo`, `secret/*`, or modify/delete capabilities to read-only users.
4. **Token lifecycle:** Set appropriate TTL/max TTL; verify revocation when employees leave or change roles. Vault tokens have lifecycles separate from dynamic secret leases and PKI certificate lifetimes.
5. **Auth method isolation:** Just because LDAP, Okta, and RADIUS share a policy name does not mean all identities share identical rights. Every mapping must be managed and verified independently.
6. **MFA:** Preserve IdP MFA per policy; TOTP is a one-time factor, not a static setting in a Spring service.

**When the scope changes:** logging in with X.509 certificates uses Vault **cert auth** with mTLS. Dynamic database credentials require database secrets engine policies and separate lease handling; Transit and PKI also require ACLs on their respective endpoints. Applications without interactive users should use workload authentication.

## 10. Comprehensive Hands-On Lab

On a test Vault connected to all three test IdPs, execute in order:

1. As Vault admin, create the KV v2 mount and two dummy secrets; load `reporting-dev-read` and `reporting-prod-read` policies.
2. Configure LDAP and map group `vault-reporting-dev` → `reporting-dev-read`. Log in as `alice`; verify Dev is readable and Prod is denied.
3. Configure Okta and the corresponding Okta group mapping. Log in as `bob` with required MFA; verify policies and KV permissions.
4. Configure the RADIUS shared secret and `carol`'s user mapping; test both a registered user and a valid but unregistered RADIUS user.
5. Use `UsernamePasswordAuthenticationOptions.path(...)` in a Java test environment to select a mount, obtain a token, and read `dev/reporting` via `VaultTemplate`.
6. Critical step: change user/group mappings in the IdP, test the old token and a fresh login token, and verify TTL and revocation behavior. Record findings without saving secrets or tokens in submission files.

Sample test report template:

| Field | Example Value |
| --- | --- |
| `test_id` | `OKTA-01` |
| `auth_mount` | `okta` |
| `identity` | `bob` (do not record password) |
| `login_result` | `PASS` |
| `expected_policy` | `reporting-dev-read` |
| `dev_read` | `PASS` |
| `prod_read` | `DENY_403` |
| `audit_request_id` | Appropriate request ID from the test environment |

### Self-Check Questions

1. Do an LDAP group and an Okta group with the same name automatically share a policy mapping in Vault? Why or why not?
2. If a RADIUS user authenticates successfully but has no user mapping, what determines permissions on `secret/data/dev/reporting`?
3. If LDAP login returns a token yet the user cannot read the secret, which details in LDAP and Vault should you inspect?
4. Why should you not set `unregistered_user_policies=reporting-dev-read` in a system with many different RADIUS users?
5. When changing a password or removing an Okta/LDAP group membership, why might an already-issued Vault token remain valid for a while?
6. In Spring Vault, what does `.path("ldap")` mean? What happens if the backend is mounted at a different path?
7. When should you choose JWT/OIDC or Kubernetes/AppRole over LDAP, Okta auth, or RADIUS for a Java application?

## References

- [HashiCorp Vault: LDAP auth method](https://developer.hashicorp.com/vault/docs/auth/ldap)
- [HashiCorp Vault: Okta auth method](https://developer.hashicorp.com/vault/docs/auth/okta)
- [HashiCorp Vault: RADIUS auth method](https://developer.hashicorp.com/vault/docs/auth/radius)
- [HashiCorp Vault: RADIUS auth API](https://developer.hashicorp.com/vault/api-docs/auth/radius)
- [Spring Vault: Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html)

Key takeaway: **LDAP authenticates against directories and groups; Okta authenticates against an IdP org, groups, and MFA; RADIUS authenticates via RADIUS/PAP with user mappings. All three only produce a Vault token; access to KV, Transit, or PKI is governed by Vault policies.**
