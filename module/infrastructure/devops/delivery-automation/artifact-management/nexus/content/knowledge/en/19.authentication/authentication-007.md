# Checking SAML or OIDC Support by Edition

## 1. Objectives and Scope

Sonatype Nexus Repository supports Single Sign-On (SSO) through external identity management systems. Two common protocols are **SAML 2.0** and **OpenID Connect (OIDC)**. However, just because an Identity Provider (IdP) supports a protocol does not mean every Nexus edition is entitled to integrate it.

This lesson belongs to the **Authentication** chapter and focuses on **verifying SAML or OIDC support by edition** before designing or modifying a system. Operators need to check edition/license, deployment model, Nexus version, protocol features, IdP configuration, claim/group-to-role mapping, and authentication methods for CLI/format clients.

After this lesson, you will be able to consult the edition matrix; distinguish the OIDC 3.86, custom SSL truststore 3.92, and OIDC Security Management API 3.93 milestones; understand SAML/OIDC browser flows; distinguish self-hosted from Cloud; verify HTTPS, callback/ACS, certificates, claims, and external role mapping; diagnose login/authorization issues; and plan testing, migration, and rollback.

> **Documentation reference date:** 30/11/2026. This lesson uses Sonatype's official edition matrix and SAML/OIDC documentation as of this date. Final availability depends on your subscription/entitlement, deployment, build, and specific tenant configuration. If an instance has a custom contract or feature flag, confirm with license administration/Sonatype before cutover.

## 2. SAML/OIDC Support Matrix by Edition

Per **Nexus Repository Editions and Feature Availability**, the **SAML 2.0 / OIDC and Single Sign-On** feature is included in Pro, Pro+, and Enterprise; Community is marked N/A.

| Current Edition | Self-hosted | Cloud/SaaS | SAML 2.0 SSO | OIDC SSO |
|---|---|---|---|---|
| **Community** | Yes | No | **No** per feature matrix | **No** per feature matrix |
| **Pro** | Yes | Yes | Yes | Yes; OIDC since 3.86+ |
| **Pro+** | Yes | Yes | Yes | Yes; OIDC since 3.86+ |
| **Enterprise** | Yes | Yes | Yes | Yes; check tier/tenant |

Source: [Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html).

### 2.1. How to Conclude for Each Environment

- **Community self-hosted:** do not design SAML/OIDC as a built-in feature. Evaluate upgrading entitlement to an eligible edition or use other supported authentication methods such as local authentication/LDAP per the version's capabilities.
- **Pro self-hosted:** SAML/OIDC can be configured when version and license qualify.
- **Pro+ or Enterprise:** the current matrix lists SAML/OIDC; still verify build features and how Identity Providers are managed for your deployment.
- **Cloud:** do not perform self-hosted Realm administration. Sonatype manages the service and tenants connect IdPs through the Cloud portal/process.

Do not infer edition solely from the Nexus UI or from the fact that accounts can log in with local passwords. Read the actual license/tenant subscription and confirm the deployment model.

### 2.2. Three Concepts Not to Conflate

| Concept | Example | Meaning |
|---|---|---|
| **Protocol support** | Nexus has a SAML/OIDC realm | Product understands the protocol authentication flow |
| **Edition entitlement** | Pro/Pro+/Enterprise | Subscription permits using the feature |
| **Version/build support** | OIDC new in 3.86 | Build contains the implementation and required fixes |

Having the right protocol on the wrong edition is still unsupported; having the right edition on too old a version still lacks newer features or APIs.

## 3. Version Milestones to Distinguish

| Nexus Milestone | Feature | How to Interpret |
|---|---|---|
| Prior to 3.86 | Lacks OIDC per new release feature | Check other SSO/realm methods licensed by your edition |
| **3.86.0** | **OIDC authentication** introduced | Documentation states Nexus Repository Cloud and Nexus Repository Pro 3.86 and newer |
| **3.92.0** | Custom certificates imported into SSL Certificates for Nexus outbound HTTPS calls to OpenID Provider via truststore | Available in Cloud and Pro; truststore option for self-hosted since 3.92 |
| **3.93.0** | OIDC Configuration REST API for self-hosted Nexus Pro | Milestone for GET/PUT/DELETE OAuth2 configuration API; **not** the start of OIDC login support |
| **3.89.0-09** | SAML login requires the SAML2_AUTH_REQUEST cookie | Reverse proxy/browser flows must preserve the cookie |

Sources: [OpenID Connect](https://help.sonatype.com/en/openid-connect.html), [SAML](https://help.sonatype.com/en/saml.html), [Security Management API](https://help.sonatype.com/en/security-management-api.html).

### 3.1. OIDC UI and OIDC API Have Different Milestones

OIDC was announced as **New in 3.86.0**. The Security Management API page lists OIDC endpoints for self-hosted as **New in 3.93.0**:

~~~text
GET    /service/rest/v1/security/oauth2   # read OIDC configuration
PUT    /service/rest/v1/security/oauth2   # create/update configuration
DELETE /service/rest/v1/security/oauth2   # delete configuration
~~~

Therefore, an instance with OIDC UI/realm may not yet have the exact REST management endpoints shown in newer API documentation. Open System → API on your instance to inspect the actual OpenAPI spec.

## 4. What Do SAML 2.0 and OIDC Solve?

| Attribute | SAML 2.0 | OpenID Connect |
|---|---|---|
| Foundation | XML-based federation protocol | Identity layer on top of OAuth 2.0 |
| Token/Assertion | SAML Assertion | ID Token (JWT), optionally accompanied by Access Token |
| Common purpose | Enterprise browser SSO | Web/mobile/API-oriented identity ecosystem, browser SSO |
| IdP component | SAML Identity Provider | OpenID Provider |
| Nexus-side component | Service Provider | Relying Party / OIDC client |
| Mapping data | SAML attributes/groups | ID Token claims, groups/roles |
| Client registry tooling | Does not use SAML browser SSO directly; needs User Token | Does not use OIDC browser SSO directly; needs compatible client credential/token |

Both protocols can provide SSO for the Nexus UI and bind identities/groups to internal roles. Protocol differences do not alter the **Authentication vs Authorization** rule: the IdP verifies identity; Nexus must still grant roles/privileges for users to access repositories.

## 5. SAML: Support Scope and Login Flow

Sonatype's SAML page notes the feature is available only in **licensed Nexus Repository entitlements**. The current feature matrix marks SAML SSO as N/A in Community and Available in Pro, Pro+, and Enterprise.

Nexus implements the **SAML 2.0 Web Browser SSO Profile**. Documentation notes:

- HTTP-POST is the default binding for sign-on.
- HTTP-Redirect is supported for requests to the IdP.
- HTTP-POST is supported for responses from the IdP.
- Basic Attribute Profile is used to retrieve subject/attributes information.

### 5.1. SAML Flow

~~~mermaid
sequenceDiagram
    participant U as User Browser
    participant N as Nexus (SP)
    participant I as SAML Identity Provider
    U->>N: Access Nexus UI
    N-->>U: Redirect to IdP
    U->>I: Submit login request
    I-->>U: Authentication / MFA page
    U->>I: Authenticate successfully
    I-->>U: SAML Response / Assertion
    U->>N: POST ACS response
    N->>N: Verify assertion and create session
    N-->>U: Nexus UI logged in
~~~

Nexus uses the assertion to identify the user and attribute data. Roles can be assigned by an administrator or mapped from groups per configuration. Successful SAML login does not automatically grant repository upload/delete permissions.

### 5.2. Edition and Pre-Configuration Prerequisites

1. Confirm your license belongs to an entitlement that includes SAML.
2. Confirm self-hosted/Cloud and the corresponding IdP administration workflow.
3. Read version/build and SAML release notes, especially for 3.89.0-09 and later.
4. Ensure Nexus is accessed via HTTPS with a stable public URL.
5. Obtain the IdP metadata/certificate/SSO URL.
6. Identify username, email, display name, and group attributes.
7. Prepare external role mappings and break-glass/admin accounts per runbook.

### 5.3. IdP/Nexus Configuration Values That Must Match

| Value | IdP Side | Nexus Side |
|---|---|---|
| Entity ID / Audience | Register SP entity ID provided by Nexus | Matching SP Entity ID |
| ACS URL | Address where IdP sends SAML response | Callback URL exposed by Nexus |
| IdP SSO URL | IdP login endpoint | IdP connection configuration |
| IdP signing certificate | Used to sign responses/assertions | Import/configure trusted certificate |
| NameID / username attribute | Uniquely identifies user | User identity mapping |
| Email/name/group attributes | Attributes sent by IdP | Attribute/role mapping |

Exact values depend on UI and version. Do not guess ACS URLs, Entity IDs, or attributes from another tenant's example; export metadata and take values from the exact instance.

### 5.4. SAML and Client Tooling

SAML provides login for the **Nexus UI**. Maven, Docker, and npm format clients do not perform browser SSO via SAML. Sonatype instructs using **User Tokens** for these clients to authenticate with Nexus.

Thus, passing SAML UI login does not prove Maven deploy will pass; Docker login does not use SAML browser cookies; user tokens require an eligible entitlement and must be configured separately in clients; and revoking IdP access does not automatically revoke tokens already created in Nexus.

### 5.5. SAML Cookie Since 3.89.0-09

Starting in **3.89.0-09**, SAML authentication requires the SAML2_AUTH_REQUEST cookie to complete the login flow. If a reverse proxy, WAF, or browser policy strips the cookie, login can fail after redirecting back from the IdP.

When debugging:

- Verify the cookie is sent back by the browser on the callback.
- Do not cache or strip cookies at the reverse proxy.
- Check SameSite/Secure/Path/Domain policies for HTTPS and public hosts.
- Cross-reference SAML request/response correlation in logs without logging sensitive assertions/tokens.

## 6. OIDC: Support Scope and Login Flow

OpenID Connect is an identity authentication layer on OAuth 2.0. Nexus acts as the **Relying Party (RP)**, while the organization's identity system (Okta, Keycloak, Microsoft Entra ID/Azure AD, or a compatible IdP) is the **OpenID Provider (OP)**.

Per Sonatype documentation:

- OIDC was introduced in Nexus Repository **3.86.0**.
- Supports **Nexus Repository Cloud** and **Nexus Repository Pro 3.86 and newer**.
- The current edition feature matrix marks SAML/OIDC as available in Pro, Pro+, and Enterprise; Community does not have it.
- Custom certificate import into SSL for Nexus outbound HTTPS calls to the OP is supported since **3.92**; the self-hosted truststore option is also since 3.92.

### 6.1. OIDC Flow

~~~mermaid
sequenceDiagram
    participant U as User Browser
    participant N as Nexus RP
    participant O as OpenID Provider
    U->>N: Access protected resource
    N-->>U: Redirect to authorization endpoint
    U->>O: Login / MFA / consent
    O-->>U: Authorization response
    U->>N: Redirect to callback with authorization code
    N->>O: Exchange code at token endpoint
    O-->>N: ID Token + Access Token
    N->>N: Verify token and map claims/groups
    N-->>U: Nexus session
~~~

Sonatype documentation describes Nexus verifying the token, provisioning local user records, and mapping groups/roles from the token to Nexus Repository roles.

### 6.2. Pre-Configuration Prerequisites

- Nexus Repository Cloud or self-hosted Nexus Repository Pro/eligible edition entitlement.
- Operational, OIDC-compliant OpenID Provider.
- Administrator access to both Nexus and the OP.
- Nexus accessed over HTTPS with a valid, trusted certificate.
- If the OP uses a private/self-signed CA, import the certificate into SSL Certificates when your build/deployment supports the truststore option (self-hosted since 3.92).
- For self-hosted Nexus Pro, configure OIDC properties per release documentation.

Example nexus.properties:

~~~properties
nexus.security.oauth2.enabled=true
nexus.jwt.enabled=true
~~~

Do not apply these properties to Community as a way to unlock edition-restricted features. JVM/property configurations require restarts per operational procedures and must be checked against release-specific docs.

### 6.3. Registering the Client at the OpenID Provider

Create a dedicated client application for Nexus in the IdP. Values to record:

| Field | Meaning |
|---|---|
| Client ID | Nexus client identifier at the OP |
| Client Secret | Secret between Nexus client and OP; protect in secret manager |
| Redirect URI | Nexus callback; docs state form https://<nexus-host>/oidc/callback |
| Grant Type | Authorization Code recommended; docs also note Implicit |
| Scopes | openid required; profile, email, groups commonly used for user/role mapping |
| Issuer URL | OpenID Provider base URL |
| Authorization/Token endpoints | Obtained from OIDC discovery document |
| JWKS URL | Public signing keys endpoint for JWT verification |

Many OPs expose a discovery document at /.well-known/openid-configuration. Use endpoints from the exact issuer, verify TLS, and never copy endpoints from another realm/tenant.

### 6.4. Configure Nexus

**Nexus One UI:** Settings → OAuth 2.0.

**Classic UI:** Settings → Security → OAuth 2.0.

Key fields:

- Client ID and Client Secret.
- Authorization URL, Token URL, Logout URL.
- JSON Web Key URL.
- Option to use Nexus Repository Truststore if the OP certificate has been imported.
- Claim Mappings: Username, First Name, Last Name, Email, and Groups claim.
- JWT Signature Algorithm, e.g., RS256 if the OP signs with RSA.

Next, add the **OAuth2 Realm** to Active Realms. Documentation guides placing the OAuth2 Realm above the Local Authenticating Realm so external authentication is tried first. Before saving, ensure a realm/admin path remains usable for recovery if the IdP fails.

## 7. External Role Mapping: SSO Does Not Auto-Generate Permissions

SAML assertions or OIDC ID Tokens can carry group/role claims. Nexus must map IdP group names to Nexus roles and privileges.

| IdP Claim/Group | Nexus Role | Example Privileges |
|---|---|---|
| nexus-readers | artifact-readers | Read/browse permitted Groups |
| nexus-maven-publishers | maven-publisher | Add/edit specific Maven Hosted |
| nexus-admins | repository-operators | Approved administrative permissions only |

Mapping names must match actual claims/groups, including case sensitivity if required by configuration. Do not assign an admin group by default to all authenticated users.

### 7.1. SAML Role Mapping

1. Identify the attribute containing groups from the SAML assertion.
2. Verify the values read by Nexus in user/identity details per release.
3. Create external role mappings or assign roles per configuration capabilities.
4. Attach minimal read/publish/admin privileges.
5. Test with a user in the group and a user outside the group.

### 7.2. OIDC External Role Mapping

Per OIDC documentation:

1. Open Settings → Roles.
2. Select Create Role.
3. Choose Type **External Role Mapping**.
4. Choose External Source **OAuth2**.
5. Fill in Mapped Role with the exact group claim name from the OP.
6. Select Role Name, Applied Privileges, and Applied Roles.
7. Save and repeat for each group needing permissions.

The OIDC Groups Claim must be mapped to the exact claim name the OP actually sends. If the token only has groups while Nexus is configured with claim roles, users can log in successfully yet lack permissions.

## 8. Self-Hosted and Cloud: Different Configuration Responsibilities

| Item | Self-hosted | Nexus Repository Cloud |
|---|---|---|
| Edition | License/entitlement installed on instance | Tenant subscription managed by Sonatype |
| Realms | Admin goes to Settings → Realms to activate/deactivate | Sonatype manages realms/service; tenant configures IdP via portal |
| OIDC configuration | UI or API on Pro per version | Configure IdP via my.sonatype.com per Cloud guides |
| SAML | Configure SP/IdP in Nexus per entitlement | Per Cloud Identity Provider configuration |
| SSL/truststore | Admin manages SSL Certificates and Nexus truststore per version | Managed per Cloud/portal capabilities |
| Upgrade/restart | Operated by customer | Sonatype operates service |
| Backup/rollback | Organization admins responsible | Per Cloud operational model |

Do not include self-hosted nexus.properties in Cloud runbooks. Do not ask Cloud users to manually activate Realms when Sonatype manages that layer.

## 9. OIDC Configuration REST API and Checking Editions

The Security Management API lists OIDC endpoints as **New in 3.93.0** for self-hosted Nexus Repository Pro:

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /service/rest/v1/security/oauth2 | Read OIDC configuration |
| PUT | /service/rest/v1/security/oauth2 | Create/update configuration |
| DELETE | /service/rest/v1/security/oauth2 | Delete configuration |

These endpoints carry security impact. Do not send PUT/DELETE in production using only sample payloads; check your instance's OpenAPI spec, protect client secrets, and obtain change approval.

### 9.1. Pre-Change Feature Verification

1. Record the **full Nexus version/build** from About/System Information.
2. Identify the edition/license: Community, Pro, Pro+, or Enterprise.
3. Identify the deployment: self-hosted, SAGE, or Cloud.
4. Cross-check against the edition matrix and required protocol.
5. For OIDC, confirm version at least 3.86; custom truststore option at least 3.92; OIDC management API at least 3.93.
6. Inspect the UI: do OIDC/OAuth 2.0 or SAML appear in the documented locations?
7. Inspect Active Realms/Cloud IdP configuration per deployment.
8. If edition/entitlement is unclear, confirm with your Sonatype account/contract owner.

A missing menu item can be caused by edition, admin permissions, version, or UI layout. Do not infer a single cause solely from a UI screenshot.

## 10. REST API and Managing Sensitive Information

APIs should only be called using an administrative account with the necessary scope. Example reading OIDC config if supported by the build:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_ADMIN_USER" \
  -H "Accept: application/json" \
  "https://nexus.example.internal/service/rest/v1/security/oauth2"
~~~

Depending on endpoint/version, responses may mask or omit secrets. Do not assume GET can retrieve the stored Client Secret. Save the initial secret in a secret manager; API output and audit logs must not expose it.

For SAML/OIDC:

- Never record SAML assertions, OIDC ID Tokens, Access Tokens, or Refresh Tokens in tickets/logs.
- Never paste Client Secrets into shell history or command lines.
- Protect metadata signing certificates/private keys and IdP application secrets.
- Use HTTPS and trusted certificate chains.
- Restrict redirect URIs strictly by host; do not use broad wildcards beyond documentation requirements.
- Separate dev/staging/production environments with distinct client registrations/secrets.

## 11. CLI and Format Clients: SSO Is for Browser Flows Only

SAML/OIDC solves interactive login for the Nexus UI. Format clients such as Maven, Docker, and npm do not use browser SSO flows to upload/download directly.

| Client | Authentication Method to Check |
|---|---|
| Maven/Gradle | User Token or compatible credential method in settings/build secrets |
| Docker | Docker Bearer Token flow / user token per Docker repository guide |
| npm | Registry auth token/user token per client/Nexus config |
| REST automation | User token or least-privilege service credential |
| Browser UI | SAML or OIDC SSO depending on edition/version |

A user logging into the UI via IdP while CI returns 401 is not proof that SAML/OIDC is broken. Check client-specific credentials, User Token entitlement, token realms, and roles/privileges.

## 12. SSO Does Not Solve the User Lifecycle by Itself

Sonatype currently notes that **SCIM is not directly supported** in Nexus Repository. SSO authenticates users, but provisioning/deprovisioning and group memberships from the IdP are not fully auto-synchronized into Nexus.

Consequences:

- An OIDC user record is created after the first successful authentication; identities may be created/linked per realm flow.
- Group claim mapping can drive roles, but group changes must be verified against new tokens/sessions.
- Disabling an account at the IdP does not guarantee revoking all already-issued Nexus User Tokens.
- External role mappings still need to be configured, maintained, and audited.
- User lifecycle requires manual management or governed custom API integration.

### 12.1. OIDC Does Not Use the LDAP-to-SAML Token Migration Task

Sonatype notes that existing LDAP user accounts do not automatically migrate into OIDC identities. OIDC user records are created after successful authentication via the OP. **The LDAP-to-SAML user token migration task/script does not support migrating User Tokens to OIDC.**

When migrating LDAP to OIDC:

1. Back up the database before changing authentication.
2. Configure OIDC while keeping LDAP active.
3. Add the OAuth2 Realm and set the exact order per documentation.
4. Test with a small group of users.
5. Create external role mappings for OIDC groups.
6. Verify user records, roles, and repository access.
7. Users needing tokens must log in via OIDC first, then generate new tokens or have an admin create them via the User Token API.
8. Remove the LDAP Realm only after authentication and authorization are verified.

Do not remove the LDAP Realm before a tested OIDC user/admin path and backup exist.

## 13. Troubleshooting

| Symptom | Possible Cause | Investigation Steps |
|---|---|---|
| SAML/OIDC option missing | Community edition, missing entitlement, admin permission, or version | Check license, edition matrix, version/build, and deployment |
| OIDC option present but login fails | Below 3.86, self-hosted properties disabled, or realm inactive | Check build, nexus.properties, OAuth2 Realm |
| SAML login redirect loop | ACS/Entity ID, metadata/certificate, cookie, or reverse proxy | Compare IdP metadata, callback URL, SAML2_AUTH_REQUEST cookie, and externally visible host |
| OIDC redirect URI mismatch | OP registered wrong callback URL | Check exact /oidc/callback, scheme/host/path |
| OIDC invalid token | Client Secret, issuer, JWKS URL, JWT algorithm, clock skew | Compare discovery document, signing keys, token claims, and clock |
| PKIX Path Building Failed | Nexus does not trust OP certificate | Import CA/cert into SSL Certificates; enable truststore option when supported |
| User logs in but lacks roles | Wrong group claim mapping/external role mapping | Check claim name/value, case, mapped role, and privileges |
| OIDC API returns 404 | Build before 3.93 or endpoint unavailable | Distinguish 3.86 OIDC UI capability from 3.93 management API |
| SAML login breaks after upgrade | Cookie required since 3.89.0-09 or reverse proxy strips cookies | Check SAML2_AUTH_REQUEST and browser callbacks |
| CLI still returns 401 after SSO | Client does not support SAML/OIDC browser SSO | Use User Token/format-compatible credential |
| IdP disabled user yet token still works | User Token exists independently of SSO session | Revoke/expire token in Nexus and rotate CI secret |
| Cloud lacks Realms/anonymous menus | Cloud operational model differs from self-hosted | Use IdP configuration via my.sonatype.com/support flow |
| SAML/OIDC works in staging but missing in production | Different edition/license or build | Compare full build, license, deployment, and feature matrix |

### 13.1. Categorizing Failures by Step

- **Edition/entitlement:** feature is not licensed.
- **Version:** build lacks OIDC or required API/SSL enhancements.
- **Network/TLS:** Nexus cannot reach OP or does not trust its certificate.
- **Protocol configuration:** metadata, callback, Entity ID, issuer, JWKS, signing algorithm.
- **Claim mapping:** username/email/groups do not match.
- **Authorization:** missing external role mapping or Nexus privileges.
- **Client credential:** Maven/Docker/npm not yet using compatible User Tokens/credentials.
- **Lifecycle:** user/token/group mapping not yet revoked/synced.

Never fix auth failures by granting nx-admin to all users or disabling TLS/signature verification.

## 14. Practice Lab: Choosing SAML or OIDC by Edition

**Context:** A company has two Nexus instances: Community 3.98 self-hosted for team testing and Pro 3.91 self-hosted for production. The IdP supports both SAML and OIDC. Security wants to use SSO and sync groups to Nexus.

### Task A — Assess Capabilities

1. Does Community 3.98 receive SAML/OIDC SSO under the feature matrix?
2. Does Pro 3.91 have OIDC?
3. Does Pro 3.91 have the custom certificate truststore option for outbound OP HTTPS?
4. Does Pro 3.91 have the OIDC Security Management API?
5. Can SAML be used with the Pro entitlement?

### Task B — Propose Implementation

1. Confirm production license/edition and Pro entitlement.
2. Choose SAML or OIDC based on IdP, claims/groups, and operational requirements.
3. If choosing OIDC, plan an upgrade to a version meeting requirements (OIDC since 3.86; custom truststore since 3.92 if needed).
4. Register the client/Service Provider at the IdP and protect secrets/certificates.
5. Configure Nexus and Active Realms per self-hosted procedures.
6. Map IdP groups to Nexus roles/privileges.
7. Test UI login, repository read/write, and CLI user tokens.
8. Keep a break-glass administrator path, backup, and rollback.

### Task C — Analyze Sample Outcomes

| Outcome | Interpretation |
|---|---|
| Community 3.98 lacks SAML/OIDC SSO | Matches current feature matrix: Community N/A |
| Pro 3.91 configures OIDC login via UI successfully | Matches OIDC support since 3.86 |
| Pro 3.91 needs custom private CA truststore | Custom cert option for outbound OP HTTPS is only since 3.92; upgrade required if needed |
| OIDC REST GET/PUT absent on Pro 3.91 | Config API starts in 3.93; does not contradict 3.86 OIDC UI support |
| User logs in but cannot see Maven Hosted | Check external role mapping/privileges |
| Maven CLI gets 401 despite UI SSO success | CLI requires a compatible User Token/credential |

### Guided Answers

- Community does not have SAML/OIDC SSO in the current feature matrix.
- Pro 3.91 can support OIDC because OIDC appeared in 3.86.
- The custom certificate truststore option for outbound connections to OP starts in 3.92, so 3.91 does not yet meet that requirement.
- The OIDC management REST API starts in 3.93; it is not a prerequisite for OIDC UI support to exist.
- SAML is provided in licensed Nexus Repository entitlements, and the current matrix marks Pro/Pro+/Enterprise.

**Pass criteria:** learner selects the right edition/build, distinguishes the three OIDC milestones, configures test SSO, maps groups to roles, verifies CLI tokens, and plans rollback without locking out administrators.

## 15. Checklist Before Enabling Production SAML/OIDC

- [ ] Edition/license includes SAML/OIDC entitlement per feature matrix.
- [ ] Full Nexus version/build and deployment model recorded.
- [ ] Distinguished OIDC login (3.86), custom truststore (3.92), and REST API (3.93).
- [ ] Identified IdP, owner, client/Service Provider registration, and callback.
- [ ] Nexus HTTPS certificate valid; Nexus trusts OP certificate.
- [ ] SAML Entity ID, ACS, metadata, signing certificate, and attributes match.
- [ ] OIDC issuer, authorization/token/JWKS endpoints, client ID/secret, and redirect URI match.
- [ ] Scopes/claims for username, email, and groups returned properly.
- [ ] External role mappings grant least-privilege roles.
- [ ] Active Realms intentionally ordered; admin break-glass preserved.
- [ ] Reverse proxy does not drop SAML/OIDC cookies or alter host/scheme.
- [ ] UI login and repository read/write permissions tested separately.
- [ ] Maven/Docker/npm/REST clients have appropriate credentials/tokens.
- [ ] Runbooks exist for user token lifecycle, offboarding, revocation, and SCIM limitations.
- [ ] LDAP-to-OIDC migration does not mistakenly use the LDAP-to-SAML token task.
- [ ] Database/config backup, staging test, rollback, and owner approval ready.
- [ ] Logs/tickets contain no SAML assertions, ID tokens, access tokens, client secrets, or private keys.

## 16. Official References

1. [Sonatype — Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html): SAML/OIDC matrix across Community, Pro, Pro+, and Enterprise.
2. [Sonatype — SAML](https://help.sonatype.com/en/saml.html): licensed entitlements, SAML 2.0 Web Browser SSO, bindings, 3.89.0-09 cookie, and user tokens for clients.
3. [Sonatype — OpenID Connect](https://help.sonatype.com/en/openid-connect.html): OIDC 3.86, editions/deployments, custom SSL truststore 3.92, prerequisites, claims, and realm configuration.
4. [Sonatype — Security Management API](https://help.sonatype.com/en/security-management-api.html): OIDC configuration REST API since 3.93 for self-hosted Pro.
5. [Sonatype — Authentication](https://help.sonatype.com/en/authentication.html): realms, authentication sources, and SCIM limitation.
6. [Sonatype — Configure Identity Provider](https://help.sonatype.com/en/configure-identity-provider-idp.html): IdP configuration for Cloud.
7. [Sonatype — Migrating from LDAP to OpenID Connect](https://help.sonatype.com/en/migrating-from-ldap-to-openid-connect.html): migrating user records, group mapping, and user-token migration limitations.
8. [Sonatype — 3.86.0–3.86.5 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-86-0-release-notes.html): OIDC introduced in 3.86.

**Takeaway:** The current matrix marks Community as **lacking** SAML/OIDC SSO; Pro, Pro+, and Enterprise **include** it. OIDC login starts in **3.86** for Cloud and Pro and above; custom truststore for private OP certificates starts in **3.92**; and the OIDC configuration REST API for self-hosted Pro starts in **3.93**. SAML is available only in licensed entitlements. Even after confirming edition/version, you must still verify HTTPS, callbacks/ACS, claims, external role mappings, repository permissions, and separate credentials for CLI clients.