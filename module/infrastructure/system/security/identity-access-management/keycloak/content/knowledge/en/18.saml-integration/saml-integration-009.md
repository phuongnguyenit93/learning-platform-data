# SP-Initiated and IdP-Initiated Login

In SAML, SP-initiated and IdP-initiated describe which party initiates the login transaction, not merely whose screen the user clicks on. The most important distinction is whether the SP creates an `AuthnRequest` and stores a pending transaction before receiving the result.

Keycloak can support both models when acting as an Identity Provider for SAML applications. When brokering to an external IdP, each hop must be analyzed separately because the application side and the login source side may initiate transactions differently.

This lesson helps choose the right model, configure launch paths, understand the roles of `InResponseTo` and `RelayState`, and identify security checks that must be retained in each flow.

## 1. Distinguishing by the first message

| Criterion | SP-initiated | IdP-initiated |
|---|---|---|
| Party creating initial SAML transaction | SP | IdP |
| SP sends AuthnRequest before receiving Response | Yes | No corresponding request in unsolicited flows |
| SP has pending login transaction to match against | Yes | Not via standard request correlation |
| InResponseTo | References the SP's request per profile | Do not fabricate a fake request to populate response |
| Common entry point | Application's login page or protected resource | Application portal or launch URL at IdP |
| Support required at SP | Handle responses to sent requests | Actively support and permit unsolicited responses |
| Prominent security constraint | Request–response correlation | Unsolicited intake policy and strict context controls |

An `unsolicited response` is a response an SP receives without a corresponding pending `AuthnRequest`. This is a protocol characteristic requiring explicit support, not an error the SP should bypass by turning off checks across the entire integration.

### Button placement does not determine flow type

An application portal can display a link to:

```text
https://reports.example.org/login
```

The application receives the visit and creates an `AuthnRequest`. Even though the user clicked a link inside the IdP's portal, this is still SP-initiated.

Conversely, if the portal instructs the IdP to directly issue a response to the application without an `AuthnRequest`, that is IdP-initiated.

To identify accurately, observe the message sequence rather than guessing from logos or where the "Login" button sits.

## 2. SP-initiated: the application requests login

Suppose the reporting application uses Keycloak as IdP:

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as SP Application
    participant K as Keycloak IdP
    B->>S: Open report requiring authentication
    S->>S: Create request ID and login state
    S-->>B: Redirect with AuthnRequest
    B->>K: Send AuthnRequest
    K->>K: Check SP, ACS, and request policy
    K->>B: Authenticate or use appropriate SSO session
    K-->>B: Response correlated to request
    B->>S: Send Response to ACS
    S->>S: Verify signature, conditions, and InResponseTo
    S->>S: Consume transaction, create session
    S-->>B: Return to authorized report
```

### 2.1. What must the SP store?

The SP typically stores transaction state such as:

- Request ID.
- Creation timestamp and expiration.
- Selected IdP or trust configuration.
- Browser/login session context per design.
- Internal target destination after successful login.

A response must not be considered valid merely because `InResponseTo` is present. The SP must locate that request in an appropriate pending state, verify constraints, and consume the transaction per rules to prevent reuse.

### 2.2. Request–response correlation

Conceptual example:

```text
SP creates:
  AuthnRequest.ID = _request_6271

IdP returns:
  Response.InResponseTo = _request_6271
  SubjectConfirmationData.InResponseTo = _request_6271

SP verifies:
  _request_6271 is still a valid pending transaction
  response arrived at the right endpoint and context
  upon success, transaction is consumed
```

This correlation is a vital additional constraint alongside the signature. A signature proves origin and integrity within the signed scope; it does not by itself prove the SP is expecting this result in the current browser session.

### 2.3. Routing back to the initial resource

If a user opens a specific report, the SP can remember that target in server-side state or use `RelayState` per design.

The post-login target must fall within the permitted scope. Never store or arbitrarily redirect to a URL from an unvalidated parameter.

SP-initiated is usually well suited for deep links to resources because the application knows exactly what the user wanted to open before starting login.

## 3. IdP-initiated: the IdP directly issues results to the SP

In this model, the user selects an application from the IdP portal or opens a launch URL provided by the IdP. The IdP identifies the target SP, authenticates the user if needed, and sends a response to the registered ACS.

```mermaid
sequenceDiagram
    participant B as Browser
    participant K as Keycloak IdP
    participant S as SP Application
    B->>K: Open application launch link
    K->>K: Identify allowed SAML client
    K->>B: Authenticate or use appropriate SSO session
    K-->>B: Response for SP, with no SP request
    B->>S: Send Response to ACS
    S->>S: Apply unsolicited response policy
    S->>S: Check trust, conditions, replay protection
    S->>S: Create or handle session per policy
    S-->>B: Open permitted landing page
```

IdP-initiated does not mean the user skips authentication. If no valid session exists yet, Keycloak still runs the authentication flow and realm/client policies per configuration.

### 3.1. No request to reference

The response must not stuff an arbitrary ID into `InResponseTo` and pretend correlation exists. In a supported unsolicited flow, request-bound fields must be handled according to the SP's profile and policy.

Conceptual example:

```text
IdP knows target SP from launch configuration.
SP has no pending AuthnRequest for this login.

Response/Assertion must still enforce:
  trusted issuer
  audience is the exact SP
  destination/recipient is permitted ACS
  valid time window
  signature meeting contract
  replay protection per policy
```

Do not disable `InResponseTo` checks for all responses just to make an IdP-initiated flow work. If the application supports both, distinguish the exact policy for each case.

### 3.2. An SP may reject this flow outright

An SP that only supports responses answering pending requests may reject IdP-initiated login with a "request not found" or similar error. This may be a limitation or security stance of the SP, not proof that Keycloak's signature is wrong.

If the SP does not support unsolicited responses, the usual solution is placing a link to the application's login-initiation page to preserve SP-initiated login, rather than relaxing SP-side checks.

## 4. Configuring the IdP-initiated launch point in Keycloak

When Keycloak acts as IdP, a SAML client can configure a URL name for IdP-initiated login. The common label is **IDP Initiated SSO URL Name**.

Example:

```text
Realm: workforce
SAML Client ID / SP Entity ID:
  https://reports.example.org/saml/metadata

IDP Initiated SSO URL Name:
  reports
```

The corresponding launch path typically looks like:

```text
https://sso.example.org/realms/workforce/protocol/saml/clients/reports
```

Use the URL generated or confirmed for the actual deployment if the system has a custom root path or hostname.

These values serve distinct roles:

| Value | Function |
|---|---|
| Client ID/SP Entity ID | Identifies the SP in the SAML contract |
| IdP-initiated URL name | Selects the client via Keycloak's launch path |
| ACS URL | Where the application receives responses |
| Default RelayState, if configured | State/target interpreted by the SP per contract |

The launch URL name does not replace the entity ID and is not an authentication secret. Knowing that path must not grant permission to use the application.

### 4.1. Configuration steps

1. Create the SAML client with the exact SP Entity ID and endpoint details.
2. Restrict ACS and related URLs per the application contract.
3. Configure signatures, NameID, and attributes as for a complete SAML integration.
4. Confirm the SP supports and permits IdP-initiated login.
5. Choose a stable launch URL name for the client.
6. If using a default `RelayState`, agree on values and validation rules at the SP.
7. Test without a Keycloak session, with an existing session, and with an existing application session.

Do not use wide wildcards for ACS in place of specifying the exact assertion-receiving endpoint.

## 5. RelayState: preserves state, does not create authentication

`RelayState` is data outside the SAML XML payload in supported bindings. It can be a state reference token or a value the SP uses to pick a post-login page.

### In SP-initiated

The SP can generate a random token pointing to server-side state:

```text
RelayState = opaque-state-93af

At SP:
  opaque-state-93af → login transaction and target /reports/monthly
```

The SP must validate it per its implemented mechanism. `RelayState` does not replace checking request ID, signatures, or assertion conditions.

### In IdP-initiated

Pre-existing SP-created state may not exist. The SP may use a default `RelayState` agreed with the IdP, yet semantics and accepted scope must be clearly defined.

Example of a narrowly scoped contract:

```text
Value received from IdP: monthly-report
SP interprets as: /reports/monthly
SP does not treat this value as an arbitrary URL for redirection.
```

### What not to do

- Use `RelayState` as proof that the user was authenticated.
- Pick a tenant or account solely from a `RelayState` string unbound to trust configuration.
- Allow an arbitrary external URL to become the post-login destination.
- Assume `RelayState` is always protected by the assertion's XML signature.

The protection scope of `RelayState` depends on binding and implementation details. Verify it separately instead of inferring from the fact that the assertion is signed.

## 6. Inherent risks of IdP-initiated flows

### 6.1. Lack of correlation with an SP-side action

The SP has no pre-created login request to bind the result to the current browser's intent in the SP-initiated manner. This makes login CSRF or account-context confusion scenarios require careful evaluation.

A validly signed assertion might still not be a result the person operating the browser expected to receive. Signature and audience checks are necessary yet do not restore request correlation that never existed.

### 6.2. Overwriting an active session

Suppose the browser is already logged into the application as account A, and then receives an IdP-initiated response for account B. The application needs an explicit policy:

- Reject automatic account switching.
- Require confirmation or start a dedicated account-switch flow.
- Or handle per another assessed and published workflow.

Never silently merge accounts merely because emails match. Use identifiers and issuers per the identity-linking contract.

### 6.3. Result replay

Because the response is not tied to a pending request, replay protection and validity windows must be verified against SP policy. Even so, replay protection does not replace all login-context or user-intent controls.

### 6.4. Multiple IdPs or multiple tenants

If an SP accepts responses from multiple IdPs, tie the issuer to the right trust configuration and tenant scope. Never choose keys or tenants purely from unverified data and grant permissions from that result.

An entity ID, alias, or application name in a URL only routes configuration; it does not by itself prove which organization the user belongs to.

## 7. Checks that must remain in both models

| Check group | General requirement |
|---|---|
| Issuer | Accept only registered sources on the right connection |
| Signature | Verify the right data portion using a trusted key |
| Audience | Assertion is intended for the right SP |
| Destination and Recipient | Message arrived at the right endpoint per profile |
| Timing | `NotBefore`/`NotOnOrAfter` and bounded clock skew |
| Subject confirmation | Meets assertion usage conditions |
| Replay | Do not reuse messages outside policy |
| NameID and attributes | Right format, semantics, and data source |
| Authorization | Grant permissions strictly per application policy |

The main difference lies in how request correlation and unsolicited response intake context are validated. IdP-initiated is not a "skip verification steps" edition of SAML.

## 8. Application portals can still preserve SP-initiated

The need for "users clicking applications from a shared portal" does not mandate IdP-initiated login.

Two implementation approaches:

| Link placement | Actual flow | Characteristics |
|---|---|---|
| Portal → app login URL → AuthnRequest → Keycloak | SP-initiated | SP has a pending transaction and manages targets itself |
| Portal → IdP launch URL → Response to app | IdP-initiated | SP must support unsolicited responses |

If the user already has a Keycloak session, SP-initiated can still complete quickly without prompting for a password again, depending on policy. Having an `AuthnRequest` does not mean the user must see an extra login screen.

This is often how to deliver a portal experience while retaining SP-side correlation mechanisms.

## 9. Choosing a model by scenario

### 9.1. New internal application with integration control

Prefer SP-initiated if it satisfies requirements. The application stores its own state, supports deep links, and validates request–response pairs clearly.

If an entry in an SSO portal is needed, link to the application's initiation endpoint.

### 9.2. SaaS application prescribing an IdP-portal flow

Check the product's documentation and actual capabilities. If IdP-initiated is required, explicitly agree on metadata, ACS, NameID, signatures, `RelayState`, and behavior when another app session exists.

Do not assume every service tier or every configuration of the same product behaves identically.

### 9.3. High-privilege applications or sensitive actions

Closely scrutinize accepting unsolicited responses and account context. Policy may demand SP-initiated login, fresh authentication, or separate confirmation steps for sensitive actions.

Do not treat a user opening a launch URL as proof of MFA or consent to perform a business transaction.

### 9.4. Needing to open a specific resource

SP-initiated usually manages target state more cleanly because the application receives the initial resource request. With IdP-initiated, a narrowly scoped navigation contract is required instead of passing arbitrary URLs through `RelayState`.

## 10. Keycloak as broker: hop-by-hop analysis

Suppose a SAML application uses Keycloak, and Keycloak uses an enterprise IdP:

```text
Application hop:
  Application SP ⇄ Keycloak IdP

External source hop:
  Keycloak SP ⇄ Enterprise IdP
```

A single login can start SP-initiated at the application, and then Keycloak creates its own `AuthnRequest` to the enterprise IdP. There are two transactions with separate request IDs and trust entities.

If the enterprise IdP proactively sends an unsolicited response to Keycloak, Keycloak must be configured for and support that exact initiation style. You must also determine which client receives the result and over which protocol.

Do not assume enabling IdP-initiated on one SAML client automatically makes every broker source accept unsolicited responses. Also do not manually piece together broker URLs or use arbitrary `RelayState` to pick downstream clients. Use capabilities and metadata/launch paths supported in the deployed version.

If the downstream application uses OIDC, it must still complete a valid OIDC transaction per design. The external SAML assertion must not be used directly as an application access token.

## 11. MFA, fresh authentication, and existing sessions

SP-initiated or IdP-initiated does not by itself decide whether users must enter a password or perform MFA.

Behavior depends on:

- Whether the current SSO session satisfies policy.
- Realm authentication flows and client requirements.
- SAML requests such as `ForceAuthn` or `RequestedAuthnContext` in request-based flows.
- External source policies if Keycloak acts as broker.
- Both parties' ability to interpret and enforce authentication context.

Test with both users lacking a session and users with an existing session. A single test using an already logged-in browser window does not prove the entire authentication policy.

Logout is also a separate concern: logging out of the application does not automatically clear the Keycloak session or the external IdP session. A user may log back in immediately because an SSO session remains valid; that must be an intentional, defined behavior rather than an assumption based on initiation type.

## 12. Verification matrix

The table below is a test plan, not executed test results:

| Scenario | Outcome to verify |
|---|---|
| SP-initiated, no existing session | Proper auth flow, response matches request |
| SP-initiated, existing Keycloak session | Session reuse or fresh-auth policy matches requirements |
| SP-initiated, wrong InResponseTo | No valid session created |
| Response returns after request expired | Rejected or handled per clear transaction policy |
| IdP-initiated permitted by SP | Right client, right subject, right landing page |
| IdP-initiated sent to unsupported SP | Clearly rejected, checks not disabled to hide error |
| IdP-initiated in browser logged in as another account | Does not silently merge or switch accounts against policy |
| RelayState contains out-of-scope target | No arbitrary redirect |
| Assertion with wrong audience/recipient | Rejected in both models |
| Response signed with untrusted key | Rejected in both models |
| Reusing already processed response | No access granted outside policy |
| Request/response across multiple SP nodes | Correlation state and replay protection remain consistent |
| Login via broker | Each hop has proper roles and separate transactions |

Observe both SAML state and application outcome. The ACS returning HTTP success does not prove the application created the right session or assigned the right permissions.

## 13. Diagnosing common errors

| Symptom | What to inspect |
|---|---|
| Fails when clicked from IdP portal, works from app | Does the SP accept unsolicited responses; do both links initiate the same flow type? |
| "Request not found" | Is this IdP-initiated, or did the SP request expire/lose state? |
| Request ID matches yet still rejected | Session context, browser cookies, multi-node state, and transaction lifetime |
| Launch URL fails to identify client | IdP-initiated URL name, realm, hostname, and deployment path |
| Lands on wrong page after login | RelayState, SP-side state, and target interpretation |
| Switches to unintended account | Keycloak/IdP session, SP session, and account-switching policy |
| Valid assertion yet missing permissions | Attribute/role mappers and SP-side authorization decisions |
| Logs out then logs right back in automatically | SSO session at Keycloak or external IdP is still valid |

Do not resolve correlation errors by accepting every response. First distinguish a permitted unsolicited flow from a lost or stateful-mismatched SP-initiated response.

## 14. What should the integration contract document?

A concise description can look like:

```text
Application: reports
SP Entity ID: https://reports.example.org/saml/metadata
IdP: Keycloak realm workforce
Primary flow: SP-initiated
Link from portal: https://reports.example.org/login
IdP-initiated: disabled
ACS and binding: per verified SP metadata
Request correlation: mandatory for primary flow
Post-login target: stored in SP state, restricted to internal paths
Session/account policy: no automatic merging of different accounts
```

If IdP-initiated is used, add the launch URL name, scope for accepting unsolicited responses, permitted `RelayState`, policy when another session exists, and test evidence covering login-context risks.

A good choice is one that can be explained clearly from messages to user experience: who initiates the transaction, what the receiver correlates the result against, and what the application does when a result falls outside expected context. SP-initiated provides explicit request correlation; IdP-initiated requires active support and a dedicated intake policy for the absence of that request.