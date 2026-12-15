# Single Logout and Interoperability Limits

Single Logout, abbreviated SLO, is a mechanism for coordinating the termination of related sessions across a federated login system. With Keycloak acting as Identity Provider, abbreviated IdP, and multiple applications acting as Service Providers, abbreviated SPs, SLO propagates logout intent from one party to appropriate participants.

SLO is not a single cookie-deletion operation. Each SP has its own session, Keycloak has an SSO session, and some systems also have an upstream IdP or use multiple protocols. The ability to terminate sessions across the entire chain depends on configuration, transport paths, browser state, and how each application executes logout.

This lesson explains how to scope SLO in Keycloak, design an interoperability contract, and test practical limits independently of application language or framework.

## 1. A user can hold many distinct sessions

After logging in through Keycloak, state can exist in multiple places:

```mermaid
flowchart TD
    B[User browser] --> K[SSO session at Keycloak]
    B --> A[Local session at SP A]
    B --> C[Local session at SP B]
    B --> D[Local session at SP C]
    K -.-> U[Session at upstream IdP if brokering]
```

Keycloak cookies and SP cookies live in separate origins or scopes. SP A cannot simply delete SP B's cookie via a command from its own page. Each application needs a way to receive the logout signal and terminate the session it manages.

Distinguish three goals:

| Goal | Scope |
|---|---|
| Local logout | Terminates a single application's session |
| Terminating the related SSO session | User cannot continue reusing that Keycloak session per policy |
| Federated logout | Coordinates terminating SP sessions and related components within the defined scope |

A "Log out" button may perform only the first goal. If the Keycloak session remains valid, the next visit to an SP may log back in without prompting for credentials.

### 1.1. Session scope does not mean all devices

A person can be logged in on a desktop, phone, and separate browsers. Logging out from one session does not automatically equal revoking every session of that user across every device.

If a product offers a "log out all devices" feature, design and test that scope separately using supported administrative or session-revocation capabilities. Do not infer account-wide scope merely from the name Single Logout.

## 2. Core SAML SLO messages

SAML uses specialized messages to coordinate logout:

| Message or data | Role |
|---|---|
| `LogoutRequest` | Requests a party to terminate sessions matching the indicated identity and scope |
| `LogoutResponse` | Returns processing status of the logout request |
| `NameID` | Identifies the subject within the relationship between parties |
| `SessionIndex` | References the SAML session known in the integration relationship when used |
| ID and `InResponseTo` | Correlates responses with pending requests |
| `RelayState` | Carries application state per relevant binding and policy |

`SessionIndex` is not the SP's internal session cookie. The SP must store and map SAML details received at login to the session it creates.

### 2.1. NameID and SessionIndex must remain consistent

When a login assertion contains `NameID` and `SessionIndex`, the SP must retain the data needed to process SLO in the proper scope. If the SP stores only a display email and discards session-linking details, login may work while logout fails to handle scope properly.

Example relationship:

```text
Keycloak issues:
  NameID = p_7m9K2vQx
  SessionIndex = SAML_SESSION_EXAMPLE

SP stores mapping:
  (IdP, NameID, SessionIndex)
       → local session APP_SESSION_EXAMPLE
```

These values are illustrative only. Do not treat them as mandatory internal field names in Keycloak or a specific library.

Whether `SessionIndex` is present or absent in requests can affect processing scope per protocol and product capability. Both parties must align, test multiple sessions, and verify no wrong user is logged out or target session missed.

## 3. An SP-initiated logout flow

Suppose a user accessed SP A and SP B through the same Keycloak SSO session:

```mermaid
sequenceDiagram
    participant U as Browser
    participant A as SP A
    participant K as Keycloak
    participant B as SP B
    U->>A: Select federated logout
    A->>K: LogoutRequest per agreed binding
    Note over A,K: Exchange may pass through browser
    K->>B: Request termination of related session
    B-->>K: LogoutResponse or result per supported mechanism
    K-->>A: LogoutResponse for initial request
    A-->>U: Display appropriate result
```

This is a conceptual diagram. Exact session-destruction ordering and message transport depend on implementation; the path between Keycloak and an SP is not necessarily a direct server-to-server connection.

An implementation must accomplish:

1. Identifying the exact local session initiating logout.
2. Creating and protecting `LogoutRequest` per the SAML contract.
3. Keycloak verifying the request, determining session scope, and coordinating participating parties per configuration.
4. SPs receiving the message terminating the exact sessions they manage.
5. Responses being verified and properly correlated.
6. The UI concluding the workflow without accidentally triggering automatic re-login.

If one step fails, the system must accurately record the limitation instead of claiming every application was logged out.

## 4. Keycloak-initiated logout and local logout

Logout can start at Keycloak, such as through a supported account or administrative action. Keycloak then needs to contact participating clients per relevant capabilities and configuration.

Test separately:

- SP-initiated SLO.
- Keycloak-initiated logout for the session under consideration.
- Administrator terminating sessions per supported scope.
- User logging out locally at a single SP.

These paths do not necessarily share the same inbound messages, browser awareness, or page navigation behavior.

### 4.1. Local logout can still be the intended behavior

An application can offer two explicit choices:

```text
Log out of this application
Log out of linked applications within supported scope
```

Wording must match verified capability. Never write "log out of all systems" if some SP does not participate in SLO or an external IdP lacks logout integration.

After local logout, automatic SSO re-login can be expected behavior. If the product wants to force re-entering credentials, an appropriate re-authentication policy is needed; do not rely on SLO expectations in place of that design.

## 5. Bindings determine the transport path

SAML defines multiple bindings, and products do not necessarily support the same set. For logout, inspect both browser-mediated paths and server-side exchange mechanisms actually supported by both parties.

| Transport path | Characteristics | Limits to inspect |
|---|---|---|
| HTTP Redirect via browser | Carries message in URL per binding | Size, binding signature rules, and navigation behavior |
| HTTP POST via browser | Browser submits form to receiving endpoint | Cookies, state, browser policies, and user closing page |
| Compatible server-side mechanism | Does not rely entirely on browser navigation | Actual support, endpoints, connection auth, and network between parties |

Do not treat an SP supporting SOAP or a back-channel mechanism in another product as proof that Keycloak and that SP will interoperate over that mechanism. Also do not confuse SAML logout with OIDC Back-Channel Logout simply because both contain the word logout.

In Keycloak, check front-channel options, bindings, and logout URLs against the deployed version. Toggling an option does not create a missing endpoint or handler capability on the SP side.

### 5.1. SLO endpoint differs from ACS endpoint

The ACS receives login responses; the SLO endpoint receives logout messages per contract. An SP may have illustrative URLs like:

```text
ACS: https://app.corp.example/saml/acs
SLO: https://app.corp.example/saml/slo
```

These are examples, not mandatory paths. Never point `LogoutRequest` to the ACS just because that endpoint handles login successfully.

Metadata must accurately reflect `SingleLogoutService`, bindings, and endpoint locations if used. Successful metadata import does not replace testing a complete logout cycle.

## 6. Protecting logout messages

Logout alters session state, so it must not be treated as an unverified operation. Parties must verify the right partner and message per agreed bindings and policies.

Checks include:

- Issuer belongs to a registered partner.
- Message signature or binding signature satisfies contract.
- Destination and receiving endpoint match.
- Request ID, validity window, and replay protection per protocol and product capabilities.
- Response correlates properly with pending request when applicable.
- `NameID`, qualifiers, and `SessionIndex` are processed in the right IdP and SP context.

Never treat TLS as a replacement for all SAML signature checks. HTTPS protects the connection path; message signatures have a different scope and trust mechanism.

### 6.1. Do not use unverified data to pick who gets logged out

If an endpoint reads `NameID` from an unverified request and deletes the matching session, external actors can force others to log out. If it uses `NameID` while ignoring issuer or partner scope, two sources sharing a value could hit the wrong session.

Use a maintained SAML library to verify and process exact data. Never parse XML manually and trigger logout based on an arbitrary `NameID` element in the document.

### 6.2. RelayState and the final redirect page

`RelayState` does not by itself prove identity or authority to execute logout. If used to hold a return target, constrain values per application policy, such as registered destinations or system-generated correlation tokens.

Never allow an arbitrary URL to become the post-logout redirect target. Never place cookies, session IDs, or secrets into redirect URLs or `RelayState`.

## 7. Why front-channel logout may fail to complete

Browser-mediated flows are subject to user behavior and web policies:

- User closes the tab or navigates away mid-flow.
- One SP fails to respond or its logout endpoint errors.
- Cookies and correlation state are not sent as the application expected in cross-site contexts.
- Browser policies, sandboxing, or page-embedding mechanisms break a step.
- Proxies or web security components reject URLs, forms, or message sizes.
- A client lacks a compatible SLO endpoint.

There is no single `SameSite` setting that can be mechanically applied across all bindings and applications. Test across supported browsers using the actual Redirect or POST flow and the SP's session management.

### 7.1. A success response should not be over-interpreted

A successful `LogoutResponse` reflects the outcome of processing for which the responder is responsible under the protocol and implementation. Knowing whether SPs remain accessible still requires checking actual sessions at participating parties.

SAML includes a status related to partial logout, often referred to as `PartialLogout`. However, not every product surfaces this status cleanly to the UI or monitoring systems in the same way.

Know how Keycloak and SPs return, interpret, and display incomplete outcomes. Never infer that a "logout successful" page is independent proof about every session on every system.

## 8. Interoperability limits in mixed systems

### 8.1. Multiple SAML SPs with differing capabilities

A single realm may serve:

```text
SP A: full login and SLO
SP B: login works, lacks suitable SLO endpoint
SP C: only supports a binding different from current settings
```

Successful SSO across all three does not imply complete SLO across all three. Inventory each client's capabilities and choose how to handle SPs that cannot participate yet.

Options may include upgrading the SP, adding product-supported logout support, or shortening session lifetimes per assessed policy. Shortening lifetimes must never be described as having implemented full SLO.

### 8.2. SAML and OIDC in the same realm

Keycloak can serve clients using multiple protocols. Each client type has its own endpoints, configurations, and capabilities for receiving logout notifications.

Test specific chains—for example, how logging out from a SAML SP affects an OIDC client sharing the same session, and vice versa. Never send a SAML message directly to an OIDC endpoint or assume cross-protocol support merely because clients share a realm.

Even when a central session terminates, an API accepting a still-valid self-contained access token may still need its own mechanism to know access must be denied. An SP's SLO result does not rewrite already issued tokens.

### 8.3. Keycloak brokering with an upstream IdP

If users logged in via an external IdP, another logout relationship exists:

```mermaid
flowchart LR
    A[SP application] <-->|SAML logout per configuration| K[Keycloak]
    K <-->|Upstream logout protocol and capability| I[External IdP]
```

Logging out at Keycloak may leave the upstream IdP session intact if that relationship does not support or has not properly configured logout. When the user returns to log in, the external IdP may re-authenticate via the existing session without prompting for credentials.

Explicitly determine the goal: terminate the application and Keycloak sessions, or also propagate upstream to the external IdP. Some IdPs serve multiple independent systems; propagating logout there can affect a wider scope than the user intended.

## 9. SLO does not replace account-locking workflows

Logging out and disabling an identity serve different goals. A logged-out user can still log back in if their account and credentials remain valid.

When handling offboarding or a compromised account, evaluate:

1. Account status at the identity source and in Keycloak.
2. SSO sessions and application sessions within the revocation scope.
3. Refresh tokens, offline sessions, or other credentials if used.
4. APIs or systems enforcing permissions outside SAML session scope.
5. Propagation latency across caches and applications.

Never treat a successful SLO cycle as proof the user cannot regain access via credentials or another channel. SLO is one part of access lifecycle handling and must be coordinated with revocation policies.

## 10. Designing when partial logout is possible

A distributed system must not rely on assuming every SP always responds. Define clear operational behavior when one party fails to complete.

| Issue | Required decision |
|---|---|
| An SP does not respond | Timeout, logging, and status shown to user |
| Browser leaves mid-flow | Which sessions terminated; how to guide or recover flow |
| An SP lacks SLO support | Committed scope and compensating controls |
| LogoutResponse is lost | Correlation, pending-state expiration, and avoiding infinite loops |
| A message is replayed | Safe handling without redirect loops or touching wrong sessions |
| User visits immediately again | Experience with remaining sessions and re-login policy |

Never retry a browser-based logout chain endlessly. Never let one failing SP trap users in a continuous redirect loop.

### 10.1. Session time limits as an additional layer

An SP that missed logout may keep its session until it expires on its own. An absolute session timeout provides an upper bound by design; an idle timeout can keep extending if the user stays active, depending on policy.

For instance, "session expires after 30 minutes of inactivity" does not mean access lasts at most 30 minutes after SLO fails. Ongoing user requests can slide the idle deadline forward.

For sensitive operations, the application may need to check current status or permissions via a dedicated mechanism. Account for that mechanism's caches rather than merely lowering Keycloak's timeout.

## 11. Verifiable configuration workflow

### Step 1: Inventory participants

For each SP, record:

- Entity ID.
- SLO endpoint and bindings for receiving requests and responses.
- Certificates and signature policy.
- Usage of `NameID` and `SessionIndex`.
- How local sessions are terminated.
- Session lifetimes and partial-logout handling.

Include external IdPs or other-protocol clients if they fall within the committed scope.

### Step 2: Verify metadata and bidirectional settings

Both sides must know the exact endpoints and trusted keys. Keycloak sending a valid message is not enough if the SP lacks the matching signing key; an SP sending a valid `LogoutRequest` is not enough if the Keycloak client lacks the corresponding configuration.

After importing metadata, verify effective settings instead of assuming all options were enabled.

### Step 3: Log into multiple SPs in one scenario

Establish an SSO session and access at least two SPs. Record test sessions, `NameID`, and `SessionIndex` using secure internal observation tools.

Never store live cookies or active messages in shared reports. Retain only correlation IDs and evidence stripped of sensitive data.

### Step 4: Execute logout from each initiation point

Test from SP A, SP B, and Keycloak if supported. Use fresh state after each run so results from a previous test do not taint the next one.

### Step 5: Verify real access at every SP

Request a protected resource or call an API relying on the application session. Verify whether the old session is still accepted and whether returning to the login page automatically reuses the central session or upstream IdP.

Hitting Back or seeing cached browser content does not prove a session remains valid. Make a fresh request to a protected resource.

## 12. SLO test matrix

| Scenario | What to demonstrate |
|---|---|
| SP A initiates while A and B both hold sessions | Terminates exact sessions within committed scope |
| Keycloak initiates logout | Supported clients receive notification and handle properly |
| Local logout at A only | B and SSO behave according to published design |
| One person using two independent browsers | Do not extrapolate scope from one browser to all devices |
| One SP fails to respond | Flow finishes within controlled time and logs shortfall |
| Browser closed mid-flow | Identify completed portions vs. remaining ones |
| Request with invalid signature or wrong issuer | Data not used to alter sessions against policy |
| Response with wrong `InResponseTo` | Does not mistakenly close pending state |
| Replaying old message | Handled safely without loops or unintended impact |
| Matching NameID but different SessionIndex | Processing scope matches contract and implementation |
| Supported browsers with POST or Redirect | Cookies and correlation work properly |
| Upstream IdP present | Understand whether logout propagates and whether auto-SSO occurs |
| OIDC client sharing same session | Cross-protocol behavior confirmed separately |
| Signing certificate rotated | All parties still verify messages accurately during transition |

Also test with multiple SP nodes. One node may have destroyed a session while another retains state if distributed sessions or internal notifications are inconsistent.

## 13. Diagnosing by symptom

| Symptom | Possibilities to check |
|---|---|
| Logged out at SP then immediately back in | Only local session cleared; Keycloak or upstream IdP still holds session |
| Keycloak logged out yet SP remains accessible | SP session not destroyed or message never arrived |
| Repeating redirect loop | Request correlation, `RelayState`, endpoints, or auto-relogin logic |
| Logout works in only one browser | Cookies, cross-site navigation, binding, or browser policy |
| SP does not receive request | SLO URL, metadata, binding, network, or client configuration |
| Request arrives yet rejected | Signature, issuer, destination, `NameID`, `SessionIndex`, or timing |
| Only some SP nodes retain session | Session storage and cross-node invalidation mechanism |
| Success `LogoutResponse` yet app still works | App uses another session or did not execute required state teardown |
| Internal logout works yet broker auto-logs back in | Session at external IdP still exists |

Distinguish three kinds of evidence:

```text
Message was sent
Message was accepted by the receiver
Session meant to terminate is genuinely no longer usable
```

Only the last one proves the behavior users and systems actually need.

## 14. Observability and user messaging

Internal logs should include correlation IDs linking requests, responses, and involved clients; processing outcomes; timeouts; and error causes at an appropriate level. Never log full assertions, cookies, or session secrets.

A useful report might read:

```text
Initiated from SP A
In-scope Keycloak session terminated
SP A confirmed session destruction
SP B failed to respond before timeout
No evidence SP B terminated its session
```

User-facing UI must state only what the system actually knows. If part did not complete, guide appropriate actions per product policy rather than promising the user is logged out everywhere.

After logout, avoid redirecting automatically to a protected page that immediately triggers SSO and makes the user think logout failed. Landing pages and re-login buttons should have clear, predictable behavior.

## 15. Practical scenario

An enterprise runs Keycloak and three SPs. A user selects "log out everywhere" at the internal portal. The portal clears its own session and sends `LogoutRequest`; Keycloak terminates the relevant session and coordinates logout for appropriately configured clients.

The accounting SP processes the request and clears its session. The reporting SP lacks a compatible SLO endpoint and retains its local session. Additionally, Keycloak brokers through an external IdP without propagated logout configured.

When the user reopens the portal, they are logged in via the upstream IdP without entering a password; meanwhile, the reporting SP remains accessible with its old session. These are two distinct limitations: upstream IdP scope and session termination capability at one SP.

The deployment team re-inventories capabilities, updates UI text to reflect actual scope, and adds logout integration where products support it. They test real access via fresh requests at each SP, test closing the browser mid-flow, and log timeouts and partial logouts.

For emergency revocation, they use dedicated identity and session administration workflows alongside addressing access channels outside SAML SLO scope. As a result, routine logout and security revocation each have clear targets and clear evidence.

## 16. Completion criteria

A production-ready SLO design requires:

- Clearly published session scope and participating applications.
- Bidirectional compatibility of endpoints, bindings, trusted keys, and signature policies.
- `NameID` and `SessionIndex` stored and processed in the proper context.
- Evidence of actual session termination, not just success messages.
- Controlled behavior when an SP fails or the browser abandons the flow.
- Testing across supported browsers, multiple nodes, and in-scope protocols.
- Known limitations documented for upstream IdPs, application sessions, and other tokens.
- Dedicated procedures for account locking or emergency access revocation.

SLO is valuable when parties cooperate within an agreed scope and the system handles incomplete outcomes cleanly. Understanding interoperability limits helps Keycloak deliver a logout experience consistent with the real capabilities of the entire identity chain.