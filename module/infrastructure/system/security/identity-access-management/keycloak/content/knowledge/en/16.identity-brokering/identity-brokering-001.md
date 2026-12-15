# Keycloak as a Bridge to External Identity Providers

An enterprise has an HR portal, a learning management system, and partner applications. Employees already have accounts in the enterprise identity provider, while partners use their own identity systems. If each application integrates directly with every provider, the number of connections, permission mapping rules, and error-handling workflows increases rapidly.

Identity brokering places Keycloak in the middle. Applications integrate with Keycloak, and Keycloak establishes trust relationships with external identity providers. Users can authenticate where their identities are managed, while internal systems receive login results and permissions according to the contract issued by Keycloak.

This lesson belongs to the Identity Brokering chapter of the centralized identity management platform Keycloak. The goal is to understand the participating parties, login lifecycle, linked accounts, and security decisions required before introducing an external IdP into the system. These concepts apply generally to OIDC, SAML, and applications built in different languages or frameworks.

## 1. Where Does the Bridge Sit in the Architecture?

```mermaid
flowchart LR
    A[HR Portal] --> K[Keycloak realm]
    B[Learning System] --> K
    C[Partner Application] --> K
    K --> I1[Enterprise IdP]
    K --> I2[Partner IdP]
    K --> I3[Social Login Provider]
```

The arrows represent integration relationships, not that all packets travel directly between two servers. The browser usually participates in redirects, while some token exchange steps occur between servers.

In this context:

| Term | Meaning |
|---|---|
| Identity provider, or IdP | A system that provides authentication results and identity information |
| Identity broker | An intermediary component that accepts identities from other IdPs and serves its own applications |
| Upstream IdP | An external IdP that Keycloak uses to authenticate users |
| Downstream client | An application that trusts Keycloak for login |
| Realm | The configuration scope for users, clients, IdPs, permissions, and policies in Keycloak |
| Federated identity link | A link between a Keycloak account and an identity at a specific IdP |
| Claim/attribute | Information provided in an authentication result or identity profile |

One Keycloak instance can simultaneously provide identities to applications and use another Keycloak instance as an upstream IdP. Roles must be interpreted per integration relationship, not solely by product name.

The broker model and general login sequence are described by Keycloak in the [Server Administration Guide: Integrating identity providers](https://www.keycloak.org/docs/latest/server_admin/#_identity_broker).

### Value and Cost of the Intermediary Layer

Brokering centralizes login contracts, mapping rules, and access policies. A new application can continue using Keycloak instead of integrating individually with every partner.

In return, Keycloak becomes a critical component of the login path. Misconfigured mappings can affect multiple applications; outages at Keycloak or an external IdP can prevent creating new sessions. High availability design, monitoring, and administrative permissions are therefore part of the broker architecture.

## 2. Two Sides Have Distinct Protocol Roles

| Relationship | What Role Does Keycloak Play? | The Other Party |
|---|---|---|
| OIDC Application → Keycloak | OpenID Provider | Application is OIDC client/relying party |
| Keycloak → External OIDC IdP | OIDC client/relying party | External IdP is OpenID Provider |
| SAML Application → Keycloak | SAML Identity Provider | Application is SAML Service Provider |
| Keycloak → External SAML IdP | SAML Service Provider | External IdP is SAML Identity Provider |

Because the two relationships are configured separately, an application can use OIDC with Keycloak while Keycloak uses SAML with an external IdP. That does not mean all attributes or authentication assurance levels translate equivalently between the two protocols.

A common configuration mistake is confusing the **application client in Keycloak** with the **client representing Keycloak at the upstream IdP**. They have separate client IDs, redirect URIs, credentials, and permissions.

For example:

```text
Application-side relationship:
  Client in Keycloak: learning-web
  Application callback: https://learn.example.org/oidc/callback

External-provider-side relationship:
  Client at upstream IdP: keycloak-workforce-broker
  Callback: Broker URI displayed by Keycloak for the corresponding IdP
```

Do not register the application callback in place of the broker callback at the external IdP. Do not reuse a single client secret across both relationships just because they participate in the same login flow.

### How Does Brokering Differ from Other Mechanisms?

| Mechanism | Primary Problem Solved |
|---|---|
| Identity brokering | Accepts authentication results from external IdPs and links them into Keycloak's identity domain |
| User federation with LDAP | Connects user/credential stores under a supported federation model |
| Protocol mapper | Determines what data is included in tokens or assertions sent to clients |
| Token exchange | Exchanges tokens within a specific authorization relationship and policy |
| Reverse proxy | Forwards network/HTTP traffic according to configuration |

Brokering does not mean copying passwords from an external IdP into Keycloak. In a standard redirect-based authentication flow, the user presents credentials to the external IdP, and internal applications receive results issued by Keycloak.

## 3. OIDC Login Flow Through the Broker

The following diagram illustrates the case where both sides use the Authorization Code Flow:

```mermaid
sequenceDiagram
    participant U as Browser
    participant A as Application
    participant K as Keycloak
    participant I as Upstream IdP
    U->>A: Open resource requiring login
    A-->>U: Redirect to Keycloak authorization endpoint
    U->>K: Authorization request for application client
    K-->>U: Select or route to external IdP
    U->>I: Authorization request for broker client
    I-->>U: Authenticate and consent per IdP policy
    U->>K: Broker callback containing upstream authorization code
    K->>I: Exchange upstream code and validate result
    K->>K: Resolve account, apply flow and mappers
    K-->>U: Redirect back to application with Keycloak code
    U->>A: Application callback
    A->>K: Exchange Keycloak code
    K-->>A: Tokens issued by Keycloak
```

The two authorization codes in the diagram are different. The upstream code is for the external IdP–Keycloak relationship; the code returned to the application is for the Keycloak–application relationship. Never pass the upstream code to the application and expect the application to exchange it at Keycloak.

Correlation parameters such as `state`, and other protocol checks, also belong to their respective contexts. The application must still protect its own login flow with appropriate mechanisms such as PKCE and response validation; having a broker does not eliminate those responsibilities.

After external authentication succeeds, Keycloak must still decide:

1. Is the external identity already linked to a user in the realm?
2. If not, is creating a new user or linking an existing account permitted?
3. What data is imported or updated?
4. Are there additional authentication steps, profile completion, consent, or required actions that must be finished?
5. What permissions and data are issued to the requesting client?

Therefore, **successful upstream login** does not automatically mean **guaranteed successful application login**.

### Applications Start via Standard Protocols

Applications must initiate OIDC/SAML through supported protocol endpoints. Do not create direct links to internal URLs under the broker or login-actions paths as a substitute for an authorization request. Shortcuts risk losing client context, authentication state, and checks provided by the standard flow.

If hinting an IdP is needed, Keycloak supports `kc_idp_hint` in appropriate login requests. This is a routing hint based on a configured alias, not proof that the user belongs to an organization or holds permissions.

## 4. Local Accounts and External Identities

A conceptual model might look like:

```text
User in realm workforce:
  Keycloak user: U-1001
  username: linh
  email: linh@example.org

Linked identity:
  IdP alias: corporate-oidc
  External subject: EMP-84217

Second identity, if policy allows:
  IdP alias: partner-saml
  External identifier: PARTNER-229
```

This is an explanatory model, not an import schema or mandatory API field name. A Keycloak user can have multiple links to different providers, but each link must be established through a trustworthy process.

### Identifiers Are Not Email Addresses

In OIDC, the issuer and subject pair is the stable identification basis within the issuer's context; email and display name do not carry equivalent guarantees. See [OpenID Connect Core: Claim Stability and Uniqueness](https://openid.net/specs/openid-connect-core-1_0-errata2.html#ClaimStability).

For example:

```text
IdP A: iss=https://idp-a.example.org, sub=12345
IdP B: iss=https://idp-b.example.org, sub=12345
```

Two identical `sub` strings do not make two users the same identity. Similarly, two IdPs returning the same email is insufficient to automatically merge accounts.

For SAML, an appropriate external identifier must be agreed upon that is stable according to the contract with the IdP. A value that changes on every login or an attribute freely editable by users is not a good choice for maintaining long-term links.

### The Identity That Applications See

OIDC applications use the identity issued to them by Keycloak, such as Keycloak's `iss` and `sub` pair. Do not assume this `sub` equals the upstream `sub`. If client-specific or pairwise subjects are configured, do not assume every client receives the same `sub` string either.

Replacing an IdP can preserve the Keycloak account if links are migrated safely. Conversely, deleting and recreating users can cause applications to see a new identity, affecting business data tied to the old account. A migration plan is required rather than treating this as merely changing a login URL.

## 5. First Login Flow and Post Login Flow

### First Login Flow: Handling Unlinked Identities

When Keycloak receives an external identity without an existing link, the first broker login flow determines how to resolve it. The flow may require reviewing the profile, creating a new account under certain conditions, or proving control over an existing account before linking.

Keycloak documentation warns that automatically linking accounts based on external data can introduce vulnerabilities. See [First login flow](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/first-login-flow.adoc).

A scenario to consider:

```text
Keycloak already has an admin account using email admin@example.org.
An external IdP returns a profile with the same email.
The system auto-links without proper verification.
Result: a user logging in from the external IdP can take over that admin account.
```

The issue is not whether the two email strings match. The issue is what the external IdP is permitted to assert, who can create or change emails there, and what evidence confirms control over the target account.

Also do not treat disabling self-registration on the login page as proof that creating users via the broker is disabled. You must inspect the first broker login flow policy and the conditions for accepting external users.

### Post Login Flow: Additional Requirements After External Authentication

Additional checks may be needed after logging in through an IdP, such as stronger authentication or a verification step aligned with the system's trust domain. The post login flow is the place to consider for requirements applied after authenticating via that provider.

Distinguish two purposes:

| Need | Flow to Evaluate |
|---|---|
| Establishing initial link, handling duplicate accounts | First Login Flow |
| Performing additional checks after login via a provider | Post Login Flow |
| Forcing a user to complete an account action | Appropriate Required Action |

Do not place a step only in first login and expect it to be re-checked on every login. Furthermore, if a user already has a Keycloak SSO session and accesses another application, there might not be a new redirect to the IdP; re-authentication requirements must be designed at the corresponding flow and session level.

## 6. Mapping Data Across Two Boundaries

Two mappings must be distinguished:

```text
Claim/attribute from external IdP
        ↓ Identity provider mapper
Attributes, roles, or user info in Keycloak
        ↓ Protocol mapper and appropriate client scopes
Claims in tokens or attributes in assertions for applications
```

An attribute imported onto a user does not mean every client automatically receives it. Nor is a claim in an application token necessarily copied verbatim from the external IdP.

Example data contract designed by an organization:

| External Data | Proposed Internal Rule | Data for Application |
|---|---|---|
| `department=learning` from trusted HR IdP | Store department from the designated HR source | Only issue department claim to clients that need it |
| Partner group `partner-reader` | Map to a role scoped within the partner boundary | Application client receives appropriate read permission |
| `email` | Update per source policy and verification | Email used for display or contact, not as identity key |
| External string `admin=true` | Do not auto-grant admin privileges solely for this value | Do not issue as privileged permission without an approved rule |

Each attribute needs a data owner: the external IdP, a Keycloak administrator, or the user. If multiple sources are allowed to write, a login may overwrite an edit just made in Keycloak.

Keycloak supports configuring mappers and sync modes such as importing data initially or updating on subsequent logins depending on mapper capabilities. See [Mapping claims and assertions](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/mappers.adoc).

Sync on login is not continuous synchronization. If someone is removed from a group upstream but has not logged in again, do not assume Keycloak's data and already-issued tokens have updated immediately.

### Authorization Principles

Authentication answers who verified the user. Authorization answers what that user may do in this system. Only map permissions from sources authorized to assert those permissions, restrict to necessary roles/groups, and test revocation as well.

A partner IdP may be trusted to verify partner users yet not trusted to grant realm admin roles. Trust is not an all-or-nothing toggle across all data.

## 7. Establishing Trust Relationships by Protocol

### Upstream OIDC

Key inputs typically include the trusted issuer or discovery metadata, authorization/token endpoints, broker client authentication credentials, redirect URI, and verification key source. Signatures, issuer, audience, and corresponding protocol conditions must be validated.

Details on configuring OIDC providers are in [OpenID Connect identity providers](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/oidc.adoc).

Do not disable signature or issuer checks to bypass integration errors. You must find the root cause in metadata, client config, keys, clock skew, or requests. Also distinguish HTTPS certificates from token signing keys: they protect two different layers.

### Upstream SAML

Both sides must agree on entity IDs, SSO endpoints, response endpoints, signing keys/certificates, user identifiers, and requirements related to bindings or signatures. Metadata assists configuration exchange but must still come from a trusted source.

Refer to [SAML identity providers](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/saml.adoc) to verify fields and behavior for the version in use.

Do not take a certificate appearing inside an arbitrary response and treat it as a trusted key. The trust relationship must be established beforehand, and login responses must be verified against that relationship.

### Email and Authentication Assurance Levels

The Trust Email setting, `email_verified` information, and sync mode can affect email verification status in Keycloak. Enable this trust only when you understand the provider's verification process and who is allowed to modify the data. General provider options are described in [General IdP configuration](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/configuration.adoc).

Do not infer that a verified email means the user used MFA. Likewise, an IdP's claim that it supports MFA does not guarantee every session meets the assurance level required by the application.

If there are requirements for MFA, authentication time, or method strength, a signal contract must be established between both parties, checking supported claims/contexts and how Keycloak issues results to clients. Copying an `acr` or `amr` string into a token does not by itself prove an authentication policy was enforced.

## 8. Process for Configuring a First Integration

Example using test realm `workforce-lab`, application client `learning-web`, and provider alias `corporate-oidc`.

1. **Define the contract.** Document allowed user groups, stable external identifier, required attributes, linking rules, and where credentials are managed.
2. **Prepare the application side in Keycloak.** Configure the client with appropriate OIDC/SAML settings, exact redirect URIs or application endpoints, and needed permissions.
3. **Create the provider in the right realm.** Under Identity Providers, select the appropriate provider type, enter configuration from a trusted source, and choose a deliberate alias.
4. **Register the relationship upstream.** Use the exact broker URI displayed by Keycloak for the provider, along with corresponding endpoints/metadata. Do not guess the callback from memory if the environment has proxies or context paths.
5. **Configure trust validation.** Verify issuer/entity ID, signing keys, HTTPS endpoints, client credentials, and key rotation procedures.
6. **Select flows and mappers.** Start with least-privilege permissions, verified linking rules, and clear data sync policies.
7. **Test new and existing users.** Verify accounts are created/linked properly without unintended duplicates or takeovers of existing accounts.
8. **Inspect results at the application.** Verify the issuer, audience, subject, and permissions the application actually receives—do not just look at a login success page.
9. **Test failures and operations.** Include wrong callbacks, expired sessions, denied logins, missing claims, key rotation, unreachable upstream, and logout.

Keep the alias stable throughout the integration lifecycle. Changing the alias can affect URIs, routing config, and existing links; it is a change requiring testing and a migration plan.

If the goal is solely login, do not enable storing upstream tokens by default out of habit. Storing or allowing reads of external tokens requires a separate requirement, permission review, and retention limit. Upstream tokens are not something applications automatically need to prove they logged in via Keycloak.

## 9. Multi-Layer Sessions, Logout, and Revocation

After a login, the following may exist:

```text
Application session
Keycloak SSO session
Session at upstream IdP
Tokens issued by Keycloak
Upstream tokens if used or stored per configuration
```

Logging out of an application may not end the Keycloak session. Ending the Keycloak session may not end the upstream session if protocols or configurations do not support full logout coordination. If the upstream session remains alive, the next login may proceed quickly without prompting for credentials again.

A table of expected behaviors should be established for each direction:

| Event | Question That Must Be Answered by Testing |
|---|---|
| User clicks logout in application | Which sessions are terminated? |
| Administrator revokes Keycloak session | When do applications and APIs recognize it? |
| User is disabled upstream | How long do existing Keycloak sessions or tokens remain usable? |
| Provider is disabled or link is removed | How do new login paths and old sessions change? |
| Permissions change upstream | When does the change reach Keycloak data and application tokens? |

Do not assume every Keycloak token refresh forces a re-check with upstream. Session, sync, and revocation policies must define acceptable latency, especially for privileged accounts or departing personnel.

### High Availability Does Not Eliminate Upstream Dependencies

Multiple Keycloak nodes reduce certain broker infrastructure risks, but new logins can still depend on DNS, TLS, IdP endpoints, and network connectivity. When upstream is unavailable, do not automatically fall back to weaker passwords or create new accounts to bypass the failure.

Emergency access paths for administrators, if needed, must be designed separately, privilege-scoped, monitored, and tested. Never turn them into a public bypass for all accounts.

## 10. Multi-Tenancy and Provider Selection

A single realm can configure multiple IdPs, but configuring multiple providers does not automatically create authorization boundaries between tenants. You must define which users may use which providers and which tenant resources they can access.

An example:

```text
Provider partner-a successfully authenticates a user.
The user receives an account in the shared realm.
Applications must verify permission to access tenant A.
Do not grant access to tenant B merely because both tenants share a realm.
```

Email domains can assist routing hints, but a user entering `@partner-a.example` does not prove membership in partner A. Permissions must rely on verified data and organizational policy.

Hiding a provider from the login page is a UI change. Do not treat hiding a button as a prohibition policy if paths to request the provider still exist. Routing hints must be checked alongside identity acceptance conditions and resource permissions.

Choosing one realm per tenant versus multiple tenants in one realm also depends on isolation, governance, and operational requirements. Regardless of the model chosen, explicitly map out the tenant–provider–client–role relationships rather than inferring them from display names.

## 11. Diagnosing Errors by Boundary

| Symptom | Boundary to Inspect |
|---|---|
| Upstream reports invalid redirect URI | Broker client registration, hostname, and actual callback URI |
| Upstream authenticates successfully but Keycloak rejects | Signatures, issuer/entity ID, audience, clock skew, and flow state |
| Keycloak prompts for account linking | Unlinked external identity going through first login flow |
| Duplicate new users created | External identifier, alias, linking rules, and change history |
| Application receives missing claims | IdP mappers, user data, client scopes, and protocol mappers |
| Login succeeds but lacks permissions | Role/group mappings and application authorization checks |
| Upstream permission change not taking effect | Sync mode, login timing, sessions, and already-issued tokens |
| Immediate re-login after logout | Existing Keycloak/upstream sessions or designed SSO behavior |
| Error occurs on only one node | Deployment configuration, network connectivity, clock, and cluster state |

Collect the realm, provider alias, client, timestamp, correlation ID, and error type from protected sources. Do not place authorization codes, tokens, full SAML assertions, or client secrets into public tickets.

Decoding a token only helps inspect its contents; it does not replace signature verification and protocol checks. During testing, use only permitted data and tools—never upload real tokens to public decoding websites.

## 12. Design Exercise and Completion Criteria

Design an integration for a learning system serving employees and partners:

- Employees use the enterprise IdP; partners use their own IdP.
- Both groups use the OIDC application `learning-web`.
- Course administration permissions come only from an approved internal process.
- Accounts with the same email from two IdPs must not auto-merge solely due to matching emails.
- Users no longer belonging to the organization must lose access within a defined timeframe.

The design document must answer:

1. What role does Keycloak play on each connection, and which issuer does the application trust?
2. How does the application callback differ from the broker callback?
3. What identifier maintains the link with each IdP?
4. What are the conditions for creating a new account or linking an existing account?
5. Which source is allowed to write each attribute and assign each role?
6. Where is MFA or re-authentication enforced, and with what evidence?
7. How quickly do logout, user disablement, and permission changes take effect?
8. What happens when an upstream fails or rotates signing keys?

Test at least new users, linked users, duplicate emails, missing attributes, disabled users, group changes, cross-tenant access attempts, and multi-layer logout. Testing only that a login button succeeds is insufficient to confirm a secure broker integration.

When reading a brokering flow, track three separate threads of information: who authenticated the user, which Keycloak account that identity attaches to, and what permissions are issued to the application. These three decisions work together, yet each must have its own basis and policy.
