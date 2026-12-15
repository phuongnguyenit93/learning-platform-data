# OIDC, SAML, and Social Login Providers

A learning platform can simultaneously serve employees logging in with corporate accounts, partners using SAML, and individual learners choosing social login accounts. If each application integrates individually with every identity source, the number of trust relationships, callbacks, and mapping rules grows rapidly.

In the **identity brokering** model, Keycloak sits between applications and external identity providers. Applications establish trust relationships with Keycloak; Keycloak establishes separate trust relationships with each identity source. This model centralizes login orchestration, yet still requires explicit decisions about which identities are trusted and what they are allowed to do.

This lesson belongs to the **Identity brokering** chapter of `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK`. The content focuses on protocols, configuration, and security boundaries shared across all application technologies, independent of Java or Spring.

## 1. Two Sides of an Identity Broker

Keycloak takes on different roles across the two legs:

| Relationship | Keycloak's Role | Party Trusting Results Issued or Verified by Keycloak |
|---|---|---|
| OIDC Application → Keycloak | OpenID Provider to the application | Application validates Keycloak's OIDC results |
| Keycloak → External OIDC IdP | OIDC client/Relying Party | Keycloak validates results from the external IdP |
| SAML Application → Keycloak | SAML Identity Provider to the application | Application validates Keycloak's assertions |
| Keycloak → External SAML IdP | SAML Service Provider | Keycloak validates assertions from the external IdP |

The two legs do not have to use the same protocol. An application using OIDC can receive users authenticated at a SAML IdP through Keycloak. Conversely, a SAML application can use an identity source that Keycloak connects to via OIDC.

```mermaid
flowchart LR
    A[OIDC Web Application] --> K[Keycloak realm learning]
    B[Legacy SAML Application] --> K
    K --> O[OIDC Enterprise IdP]
    K --> S[SAML Partner IdP]
    K --> G[Social Login Provider]
```

In a typical broker journey, Keycloak validates results from upstream and then issues its own results to the application. Do not treat upstream ID tokens, access tokens, or assertions as data forwarded verbatim down to every application. [Keycloak Identity Brokering Overview](https://www.keycloak.org/docs/latest/server_admin/#_identity_broker).

This establishes two independent contracts:

- **Identity source contract:** Which issuer, keys, identifiers, and attributes does Keycloak accept from upstream?
- **Application contract:** Which claims, roles, audiences, and authentication conditions does Keycloak issue to the client?

An upstream adding a new claim does not mean that claim should automatically appear in every client's token. Nor does an upstream group automatically become administrative permission inside the realm.

## 2. How Do OIDC, SAML, and Social Login Differ?

OIDC and SAML are protocols. **Social login** describes using an account from an external service to log in; it is not the name of a single protocol.

| Criterion | OIDC | SAML 2.0 | Social Login |
|---|---|---|---|
| Nature | Identity layer on top of OAuth 2.0 | Assertion exchange standard and related protocols | Provider-specific integration group |
| Common data | ID tokens, claims, JSON/HTTP endpoints | XML responses, assertions, attributes | Depends on the service's API and protocol |
| Trust setup | Issuer, client, endpoints, verification keys | Entity ID, metadata, endpoints, certificates | App registration and provider-specific configuration |
| Common context | Modern applications and identity platforms | Enterprise SSO, partner federation | Products serving individual or community users |
| Key checks | `sub` identifier, issuer, audience, and key lifecycle | NameID, signature, audience, binding, and timestamps | Missing/hidden email, scopes, app policies, and API changes |

There is no blanket conclusion that OIDC is always safer than SAML or that social login is sufficient for every feature. Security depends on the trust relationship, configuration, account policies, and how results are validated.

A platform might allow social accounts to read public courses while requiring a corporate identity source and higher assurance level to administer HR data. That decision must be enforced by access policies, not merely by login button placement.

## 3. Connecting an OIDC Provider

### 3.1. Components That Must Be Agreed Upon

For an OIDC upstream, Keycloak acts as a registered client at the provider. The core set of information includes:

- Accepted issuer.
- Authorization endpoint and token endpoint.
- Public keys or JWKS for token verification per configuration.
- Client ID and client authentication method supported by both sides.
- Broker redirect URI at Keycloak.
- Required scopes and claims.
- UserInfo endpoint if used by the integration.

OIDC Discovery allows fetching metadata from a standard location, including endpoints and key-related information. Returning valid JSON from discovery does not replace verifying the exact issuer and a trusted metadata source. [OpenID Connect Discovery](https://openid.net/specs/openid-connect-discovery-1_0.html).

The abbreviated metadata example below only illustrates concepts, not direct import configuration for Keycloak:

```json
{
  "issuer": "https://login.partner.example",
  "authorization_endpoint": "https://login.partner.example/authorize",
  "token_endpoint": "https://login.partner.example/token",
  "jwks_uri": "https://login.partner.example/keys"
}
```

Use only endpoints or discovery URLs configured by authorized administrators. If a product allows tenants to self-declare IdPs, control inputs and outbound connections; do not let an arbitrary URL become a way to reach internal services via the Keycloak server.

### 3.2. Stable Identifiers Matter More Than Email

In OIDC, a user identity is distinguished by the **issuer and subject** pair. `sub` is only meaningful within the scope of an issuer; email and display name are not immutable identifiers shared across all providers. [OpenID Connect Core on Claim Stability](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

For example:

```text
issuer: https://login.company-a.example
sub: 8741

issuer: https://login.company-b.example
sub: 8741
```

The two records above are not the same identity just because they share the same `sub` value. Similarly, two upstreams returning the same email does not prove the user is authorized to link into the same Keycloak account.

When an OIDC source uses per-client subjects, changing the app registration can alter the received identifier. Before changing clients or migrating providers, inspect the impact on existing links.

### 3.3. Basic Flow Path

An Authorization Code flow through an OIDC upstream can be understood as follows:

1. Keycloak creates a request bound to the broker transaction.
2. The browser is redirected to the upstream authorization endpoint.
3. Upstream authenticates the user or uses their session according to policy.
4. Upstream sends the authorization code back to Keycloak's callback.
5. Keycloak exchanges the code at the token endpoint and processes the result per the protocol.
6. After validating the result and completing account steps, Keycloak continues the application's login leg.

Validation must cover issuer, audience, expiration, and transaction protection appropriate to the flow—not merely decoding the token to read an email. Mechanisms like state, nonce, or PKCE must be evaluated per the protocol and capabilities of the integrated version, rather than substituted with a custom parameter.

### 3.4. Common Errors

| Error | Root Cause to Investigate |
|---|---|
| Invalid redirect URI | Registered the business application's callback instead of the broker callback |
| Issuer mismatch | Wrong tenant, environment, or issuer URL |
| Code exchange failure | Incorrect client credentials, authentication method, or endpoint |
| Unable to fetch verification keys | Network connectivity, JWKS URL, TLS, or key rotation |
| Missing email | Scopes, consent, profile policy, or provider does not supply it |
| Login succeeds but lacks permissions | Upstream mapping and client policies do not satisfy the contract |

Never fix signature verification errors by disabling verification. First verify the issuer, keys, and algorithm configuration agreed upon by both sides.

## 4. Connecting a SAML Provider

### 4.1. Entity IDs and Endpoints Have Different Roles

On this leg, Keycloak is the Service Provider and the external system is the Identity Provider. Components to align include:

| Component | Purpose |
|---|---|
| IdP Entity ID | Identifies the IdP issuing assertions |
| SP Entity ID | Identifies Keycloak in this SAML relationship |
| SSO endpoint and binding | Destination and method for sending login requests to the IdP |
| ACS endpoint | Endpoint where Keycloak receives authentication responses |
| Verification certificates/keys | Validates signed data from the trusted party |
| NameID and attributes | Identifies the subject and profile data |
| Logout endpoint/policy | Coordinates session termination if supported by both parties |

**An Entity ID is an identifier, not merely a reachable URL.** Both sides must agree on the exact value. Nor is the ACS an OIDC callback of the target application.

A SAML assertion can carry authentication statements, attributes, and applicable conditions. Proper handling requires inspecting subject, recipient, audience, timestamps, and request correlation per the profile in use. [OASIS SAML 2.0 Core](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf).

### 4.2. Metadata Assists Configuration Exchange, Not Automatic Trust

Metadata reduces errors when exchanging entity IDs, endpoints, and keys. However, a successfully imported XML file does not prove it belongs to the right partner. Authenticate the metadata source and cross-check values through an agreed administrative channel.

When configuring, answer:

- Is the exact issuer verified?
- Which elements must be signed, and with which key?
- Does Keycloak verify signatures using a trusted key source?
- Is AuthnRequest signing or assertion encryption required?
- Which bindings are supported by both sides?
- What clock skew is allowed?
- When the partner rotates certificates, how is the transition period handled?

Assertion encryption and assertion signing solve two different goals. Encryption protects content readability under the chosen mechanism; signatures support source verification and integrity. Do not infer from one mechanism that the other is guaranteed.

### 4.3. Choosing a Long-Lived Identifier

Do not use a session-scoped transient NameID as a persistent key to link the same user across logins. Agree on a NameID or identifier attribute with appropriate stability, scope, and reissue policy.

An email address can change when users change names, switch departments, or change domains. An employee ID can be recycled if the organization lacks a retention policy. Ask the IdP owner about semantics and lifecycle rather than looking only at a sample value in one assertion.

When a certificate expires or a signature is invalid, resolve trust configuration and key rotation. Do not open a path accepting unverified assertions just to keep login working temporarily.

## 5. Social Login Is Provider-Specific Integration

### 5.1. Do Not Assume Every Social Provider Is OIDC

One service may use standard OIDC, while another provides OAuth 2.0 and a custom profile API. OAuth 2.0 by itself does not fully specify a login protocol with ID tokens like OIDC does.

For example, GitHub documentation describes the web application flow to receive an authorization code, obtain an access token, and call user identity APIs. This is why a social adapter must understand provider characteristics instead of just swapping URLs in a generic OIDC configuration. [GitHub: Authorizing OAuth apps](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps).

In Keycloak, choose a built-in provider if it matches the service and version in use; if the service publishes standard OIDC, evaluate the generic OIDC provider. Do not choose based on logos or popularity while ignoring protocol capabilities.

### 5.2. General Setup Procedure

1. Create an app registration at the external service using an organizational admin account.
2. Select the environment scope and allowed user audience for the app.
3. Obtain the callback displayed by the provider configuration in Keycloak.
4. Register the exact callback at the external service.
5. Store the client ID and secret using a proper secret management workflow.
6. Request minimal scopes needed for login and profile needs.
7. Test new accounts, linked accounts, consent denial, and missing email.
8. Verify expansion from testing mode to the intended user audience.

Field names, app review requirements, and API permissions can vary by provider. During actual implementation, consult the provider's official documentation for the version and app type in use.

### 5.3. Email May Be Absent in the Response

A social account might not expose a public email, have multiple emails, use a relay address, or withhold email-sharing consent. Flow design should not assume every provider always returns a valid verified email.

Determine in advance:

- Is email mandatory for the product?
- If missing, where does the user supply and verify it?
- Do upstream email changes update the local profile?
- Who has authority to determine verified status?
- When email matches a local account, which step proves linking rights?

Do not request broad data-reading permissions just to make a login button work. Scopes granting read access to source repositories, contacts, or documents should not be added if the product only needs basic identity.

### 5.4. Availability and App Ownership

App registrations should not belong solely to an individual employee's personal account. There must be an owner, backup maintainers, a secret rotation procedure, and a destination for provider policy change notifications.

If the provider suffers an outage, users may be unable to perform new logins even if Keycloak is healthy. Having another login button does not automatically create a recovery path for the same account; users can only use that path if linking and policies were designed beforehand.

## 6. Three Easily Confused Types of URLs

Suppose the platform has:

```text
Application: https://learn.example.com
Keycloak: https://id.example.com
External IdP: https://login.partner.example
```

Addresses to distinguish:

| Address | Who Uses It? | Where Is It Registered or Configured? |
|---|---|---|
| Application callback | Keycloak returns results to the application | Client in Keycloak |
| Broker callback | External IdP returns results to Keycloak | App/SP registration at external IdP |
| IdP login endpoint | Keycloak sends users upstream | Provider in Keycloak |

An OIDC broker callback might look like:

```text
https://id.example.com/realms/learning/broker/corporate-oidc/endpoint
```

This is an example for a specific deployment. When configuring in practice, prioritize the value provided by Keycloak because hostnames, base paths, and aliases vary by environment.

The alias identifies the provider in the realm and participates in broker routing. Pick stable names like `corporate-oidc` or `partner-saml`; changing an alias after users exist must be treated as a change impacting callbacks and links, not just a UI label update.

Separate development, testing, and production configurations. Using the same app registration with multiple uncontrolled callbacks increases blast radius when one environment is misconfigured.

## 7. From Upstream Identity to Keycloak Account

### 7.1. First Login Requires an Account Decision

After validating the upstream result, Keycloak must still determine the corresponding local account. There might already be a link, no account yet, or an account matching an attribute such as email.

This is the responsibility of first broker login and account linking design. Do not automatically merge accounts solely on matching emails in environments where email sources or user registration are uncontrolled.

Disabling self-registration in the realm should also not be treated as disabling all user creation through the broker. Account creation policies from IdPs and the flow bound to each provider must be inspected separately. [Keycloak First Login Flow](https://www.keycloak.org/docs/latest/server_admin/#_first_login_flow).

A conceptual identification model is:

```text
realm + configured provider + stable external identifier
    → controlled link
    → internal Keycloak user ID
```

Applications can continue using the identity issued by Keycloak without manually reconciling users across each social provider.

### 7.2. Trusting Email Differs from Trusting Access Permissions

**Trust Email** configuration must rely on the semantics and trustworthiness of upstream data. Verify both the verification signal the provider actually returns and the sync policy. Do not treat an email-like string as proof of mailbox ownership.

Even if an email is verified, that does not prove the user is still an employee, belongs to a valid tenant, or is allowed to administer an application. Those conditions require separate sources and rules.

### 7.3. Decide Which Source Owns Each Attribute

Example data contract table:

| Data | Authoritative Source | Update Rule |
|---|---|---|
| External identifier | Trusted provider | Keep stable for linking |
| Display name | May be upstream or user | Define whether subsequent logins overwrite it |
| Work email | HR source / enterprise IdP per policy | Check changes and verification status |
| Allowed tenant | Tenant governance system | Do not infer from arbitrary email domains |
| Application admin rights | Approved authorization process | Do not import arbitrary upstream groups as privileged roles |

Profile syncing on login is not a complete workflow for provisioning and revoking permissions across the HR lifecycle. If a user does not log in again, an upstream change might not be reflected under the active sync mechanism.

## 8. Provider Routing Is Not Access Control

Applications can suggest a provider using mechanisms like `kc_idp_hint`, or a realm can be configured to redirect straight to a default IdP. This improves the login experience, but routing parameters are not proof of which organization a user belongs to.

Similarly, hiding a provider on the login page only changes button visibility. If the requirement is "the admin application only accepts corporate identities," policies must be enforced at appropriate points rather than merely hiding social login buttons.

In multi-tenant environments, an email domain can help find the right journey but should not decide membership. Tenant context must be verified and bound to the identity via a trustworthy process.

Avoid selecting providers by reflecting an arbitrary URL value into trust configurations. Applications may use an allowlist of aliases, while final access conditions must be verified via policies and valid authentication results.

## 9. MFA, Sessions, Logout, and Upstream Tokens

### 9.1. Does Upstream Authentication Satisfy Policy?

A login via an IdP does not automatically prove MFA was used. To rely on upstream authentication assurance, there must be a contract regarding semantics, transmission, and verification of that evidence. Identical claim names across two providers do not guarantee identical meanings.

If additional steps are needed in Keycloak after broker login, design an appropriate post-login flow. Do not assume steps placed after a redirect in the browser flow will always execute predictably across every broker journey. Test the effective path for the provider and version in use.

### 9.2. Independent Session Layers

Sessions can simultaneously exist at the application, Keycloak, and the IdP. Logging out of one layer does not guarantee all other layers have terminated. Coordination also depends on protocols, logout endpoints, provider capabilities, and client configuration.

Must test:

- Logging out from the application and logging back in.
- Logging out from Keycloak while upstream still holds an SSO session.
- Upstream account disabled while a Keycloak session still exists.
- Requiring re-authentication for sensitive actions.
- Switching accounts at upstream while an application session is active.

### 9.3. Store Upstream Tokens Only When Explicitly Needed

Logging in and calling a provider's API are two different requirements. An application might only need tokens issued by Keycloak to access internal services; it does not need to read upstream access tokens.

If the product must call external APIs on behalf of the user, separately design scopes, storage, expiration, refresh, revocation, and which parties may retrieve upstream tokens. Do not enable storing/reading tokens for many clients simply to get login working.

A revoked upstream token does not necessarily invalidate all local sessions immediately. Conversely, application logout does not guarantee external tokens are revoked. These behaviors must belong in the operational contract and test suite.

## 10. Example Selection for a Learning Platform

Suppose the platform has three user groups:

| Group | Login Source | Required Policy |
|---|---|---|
| Company A employees | Enterprise OIDC IdP | Correct issuer/tenant, stable identifier, permissions from governed source |
| Partner B employees | Existing SAML IdP | Approved metadata and keys, stable NameID, explicit attribute mapping |
| Individual learners | Suitable social provider | Minimal scopes, missing-email handling, safe linking and recovery |

The learning application can use OIDC with Keycloak for all three groups. The application team does not need to integrate individually with each upstream, yet still must validate tokens issued by Keycloak and enforce access permissions.

An unsatisfactory configuration assumes anyone who logs in successfully becomes a member of Company A. Another common error is importing a group named `admin` from every upstream as a realm admin role.

A solid design states explicitly: who may create accounts, who may link, which provider is trusted for which data, which source grants permissions, and which conditions allow access to each tenant. Protocol uniformity on the application side reduces integration count—it does not replace those decisions.

## 11. Pre-Production Verification for a Provider

| Scenario | Expected Observation |
|---|---|
| Valid new user | Created or linked strictly per policy |
| Already linked user | Resolves to the exact internal user ID |
| Two providers return the same email | Does not merge accounts erroneously |
| Missing or unverified email | Clear behavior while preserving security conditions |
| Email or name changes | Does not create an unintended new account merely because display attributes changed |
| User denies consent | Terminates safely without creating an erroneous session |
| Token/assertion with wrong issuer or expired | Rejected |
| Upstream keys/certificates rotate | Transition plan exists and verification succeeds |
| Provider or key endpoint unreachable | Controlled failure with operational trace |
| Callback mismatch | Misconfiguration detected accurately without arbitrarily loosening rules |
| Realm or tenant change | No cross-use of wrong config, mappings, or links |
| Logout and re-login | Behavior of each session layer is well understood |
| Upstream account revoked | Timing of access loss matches lifecycle design |
| Provider hidden or user alters hint | Access policy remains enforced |

Do not log authorization codes, tokens, full assertions, or secrets in routine logs. During investigations, use transaction IDs and necessary metadata while restricting access to sensitive data.

The exercise is to choose one OIDC upstream, one SAML upstream, and one social provider for a hypothetical system. For each choice, document the protocol, callback, stable identifier, key source, required data, linking policy, and permission revocation approach. The profile is complete only when it explains both successful logins and cases where users change emails, providers fail, or external accounts become invalid.
