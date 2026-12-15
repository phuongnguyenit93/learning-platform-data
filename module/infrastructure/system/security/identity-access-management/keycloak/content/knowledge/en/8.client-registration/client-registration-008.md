# Enabling Only the Capabilities and Flows the Application Needs

Each capability enabled for a client in Keycloak permits an additional way to participate in the protocol or obtain tokens. An application that only needs browser login should not simultaneously have direct password submission or a service identity just because those toggles exist.

Good design starts from the application type, the subject to authenticate, and where credentials can be kept. Only then should required flows be enabled, protection conditions configured, and out-of-contract flows verified to be rejected.

## 1. Lesson Objectives

After this lesson, you will be able to:

- Select client capabilities based on actual needs rather than enabling everything.
- Distinguish client authentication, user flows, and service account flows.
- Design configurations for web apps, SPAs, native apps, background services, and input-constrained devices.
- Identify risks of Implicit Flow and Direct Access Grants in new designs.
- Distinguish flow-enabling toggles from roles, scopes, audiences, and authentication conditions.
- Build test cases for allowed, blocked, and revoked flows when changing capabilities.

This lesson focuses on Keycloak OIDC clients. SAML integrations have their own protocol configuration set; do not mechanically apply OIDC grant toggles to a SAML SP. The content is independent of application language or framework.

## 2. Capability Is Not Business Permission

At least three questions must be separated:

```text
Which flows is the client allowed to use?
    -> capabilities and protocol policy

What permissions does the token subject hold?
    -> roles, groups, service account roles, and token scopes

Is a specific request permitted?
    -> API verifying tokens and checking resources
```

Enabling a service account does not automatically grant the application permission to read orders. Enabling Standard Flow does not automatically require MFA for all users. Disabling Direct Access Grants does not automatically revoke previously issued tokens.

Each change must be placed at the right layer to avoid a configuration that seems to work while opening more token issuance paths than designed.

## 3. Four Questions Before Creating a Client

### 3.1. Who Is the Subject of the Token?

There are two very different cases:

- A user interacting with the application.
- A service acting on its own identity.

A system may have both, but they should be identified as separate requirements. Do not use a shared service credential to replace individual user identities when the business requires auditing and per-user permission checks.

### 3.2. Can the Application Keep a Secret?

Organization-controlled backends can hold credentials in appropriate infrastructure. JavaScript code in the browser and apps distributed to user devices must not be treated as safe keepers of shared secrets.

A public client does not mean an unprotected app. It needs an appropriate flow, such as Authorization Code with PKCE, restricted callbacks, and proper session management.

### 3.3. Can a Browser Be Used for the User?

Web apps, SPAs, and native apps can generally direct users to the Keycloak UI. Devices inconvenient for text entry may need a different interactive flow, such as Device Authorization Grant if supported by the deployment.

Do not switch to accepting username/password directly simply to avoid opening a browser or to build a custom form looking like a login page.

### 3.4. Which APIs and Data Need Access?

List target APIs, audiences, action permissions, and tenant scopes. This prevents solving missing-permission errors by opening additional grants or enabling Full Scope Allowed.

## 4. Common OIDC Capabilities

Option names and positions may vary depending on Keycloak version, enabled features, and UI. The table below describes meanings to verify, not claiming every deployment has the exact same set of toggles.

| Capability | Primary Purpose | Question Before Enabling |
|---|---|---|
| Client authentication | Client proves identity via configured credential or mechanism | Does the app have a secure place to hold credentials? |
| Standard Flow | Enables Authorization Code Flow | Is there user login through an appropriate browser flow? |
| Implicit Flow | Enables implicit-flow response types as supported | Why not use Authorization Code with PKCE? |
| Direct Access Grants | Enables receiving user credentials directly via the corresponding mechanism | Does any legacy integration genuinely need it, and what is the replacement plan? |
| Service accounts | Enables machine identity and corresponding client credentials flow | Does the app have background work under its own identity? |
| Device Authorization Grant | Flow where the user confirms on another device | Is the device input-constrained and does it have an appropriate transaction-pairing experience? |
| CIBA | Authenticates user via a decoupled channel per supported capabilities | Does the system have all components, policies, and transaction-binding mechanisms? |
| Authorization Services | Manages resources, scopes, and policies under the configured model | Is this mechanism intentionally used, or do APIs just need to verify tokens themselves? |

Advanced features such as token exchange have separate support conditions, policies, and configurations. Do not assume enabling a standard capability automatically permits arbitrary token exchange or conversion.

## 5. Standard Flow for User-Facing Applications

Standard Flow corresponds to Authorization Code Flow. The app sends the user to Keycloak, receives a code at the callback, and exchanges the code for tokens per protocol conditions.

```text
Application
  -> browser to Keycloak
  -> user authenticates
  -> callback receives code
  -> token endpoint
  -> tokens and app session per configuration
```

This is an appropriate design direction for many web apps, SPAs, and native apps when configured with required safeguards.

### Enabling Standard Flow Is Not a Complete Configuration

You must also define:

- Exact callbacks and disallowed URIs.
- PKCE per client type and policy, typically S256 in supported designs.
- How the client authenticates if it is a confidential client.
- `state`, `nonce` where applicable, and transaction binding.
- Client scopes, role scope mappings, mappers, and audience.
- How the application holds session state and tokens.
- Realm authentication policies, MFA, and required actions.

Do not assume Standard Flow enables every safeguard automatically. Certain conditions must be configured via client settings, client policies, or suitable protocol libraries.

## 6. Client Authentication: Conditions on Client Identity

Client authentication differs from user authentication. It enables a client to prove its identity at required protocol steps using a secret, key, or mechanism supported and configured in the deployment.

### Web with Backend

The backend can hold credentials in secrets management. It makes protocol calls server-side per design and does not send secrets to the browser.

Standard Flow can be used with client authentication, alongside PKCE per policy. Holding a secret does not eliminate the need to check callbacks, state, or tokens.

### SPA and Native

A secret inside a JavaScript bundle or distributed app can be extracted. Do not configure them as confidential clients just so a secret field can be populated.

Design public clients with suitable flows, PKCE, and corresponding callbacks. If using an architecture where a backend holds tokens on behalf of the browser, evaluate the client by that backend's role rather than the external UI.

### Background Services

Services using client credentials need an appropriate client authentication mechanism and must manage credentials as operational secrets. Issuing credentials does not create business permissions; service account roles and token scopes must still be configured.

## 7. Implicit Flow: Do Not Enable Out of Habit

Implicit Flow delivers tokens through the browser channel per flow characteristics, rather than returning only a code for exchange at the token endpoint. It appears in many legacy integrations, but should not be chosen for new designs merely because an app runs in the browser.

Authorization Code with PKCE provides a better design direction for most modern apps, including public clients.

When encountering a legacy app using implicit:

1. Identify the actual library and response types.
2. Check feasibility of migrating to code with PKCE.
3. Plan transitions for callbacks, session state, and token handling.
4. Test before disabling the legacy capability.
5. Confirm the client no longer accepts out-of-contract flows.

Do not enable both implicit and code as a fallback if the application has no identified need. A fallback login path is still a path that must be protected and tested.

## 8. Direct Access Grants and Receiving Passwords Directly

Direct Access Grants allows an integration style where the client forwards user credentials directly to the corresponding endpoint, instead of users completing authentication through Keycloak's UI.

In new designs, do not choose this path simply to keep all login screens inside the application. Consequences include:

- The application handles user passwords directly.
- Authentication responsibility boundaries expand across many applications.
- Difficult or impossible to fulfill interactive steps like required actions and browser-based authentication methods.
- Authentication policy changes may require client-side changes.
- An extra credential-accepting path increases what must be protected and monitored.

If a legacy integration uses it, document the owner, required scope, and replacement plan. Do not open it on all clients for convenience when writing scripts or testing tokens.

### Do Not Use Grants as a Way to Bypass MFA

If a flow cannot satisfy policy-mandated authentication steps, the solution is choosing a flow that satisfies policy. Do not downgrade user authentication just so a simple token call works.

An administrative script or background job does not necessarily need to borrow an employee's username/password. If the job has its own identity, evaluate a service account with least privilege.

## 9. Service Accounts and Client Credentials

Service accounts fit when a service acts under its own identity, such as an inventory sync process or scheduled job.

```text
stock-sync-service
  -> authenticate client at token endpoint
  -> grant_type=client_credentials
  -> receive service identity access token
  -> call orders-api within granted scope
```

A conceptual request:

```http
POST /realms/company/protocol/openid-connect/token
Content-Type: application/x-www-form-urlencoded
Authorization: <configured-client-authentication-mechanism>

grant_type=client_credentials
```

This is an illustrative message, not a directly usable authorization header. Use appropriate libraries and credential management; do not write secrets into docs, repositories, or logs.

### Three Layers to Configure

| Layer | Content |
|---|---|
| Flow allowance | Service account/client credentials capability enabled per client conditions |
| Identity and permissions | Client credentials, service account roles, and role scope permitted in tokens |
| Target API | Audience, action permissions, tenant or data scope, and token verification |

Enabling a service account does not automatically grant `orders-api:order-editor`. Assigning a role without the right scope or mapper can also leave tokens missing claims required by the API.

### Do Not Impersonate Users Implicitly

Service tokens generally represent a service identity, not an employee present who just completed MFA.

If business logic requires acting on behalf of a user, explicitly design delegation, token exchange, or another model supported by the system. Do not add a service-chosen `userId` header and treat it as proof of user authentication.

### Separate Clients When Needs Have Different Boundaries

A web application having both users and background jobs can be designed with multiple clients: one for interactive login, one for background work. This separates credentials, roles, scopes, owners, and lifecycles.

Splitting is not mandatory in every system, but blast radius must be evaluated if shared. Exposing a background job credential should not open every access path of the application merely for convenience of managing one client.

## 10. Device Authorization Grant for Input-Constrained Devices

A device with a small screen or inconvenient credential entry can use a flow where the user confirms on another device.

```text
1. The device requests a login transaction.
2. The device displays a code and verification URL per protocol.
3. The user opens the URL on another device's browser.
4. The user logs in and confirms the matching transaction.
5. The device retrieves the result by polling per protocol conditions.
```

Enable only when the application genuinely implements this flow and the Keycloak deployment supports it.

Checks required:

- Lifetime of the transaction and verification code.
- Polling interval, limits, and corresponding throttling responses.
- How the user identifies the app or device being authorized.
- How to reduce confusion and tricking users into approving someone else's transaction.
- Scopes, audience, and token permissions after completion.

Do not treat the short code displayed on the device as a long-term password. The device must manage tokens and operational secrets under separate policies after login.

## 11. CIBA and Advanced Capabilities

CIBA targets decoupled authentication scenarios where the client does not simply redirect a browser to a callback in the normal code flow model.

This capability requires confirmation systems, subject-to-transaction binding policies, user experience, and corresponding operational mechanisms. Enabling one toggle does not create a complete out-of-band authentication solution on its own.

Similarly, token exchange or other advanced capabilities must be evaluated by:

- Deployed version and features.
- Client type and authentication mechanism.
- Input subject, recipient, and output token scope.
- Permissions allowed to convert or delegate.
- Token issuance paths that must be blocked.

If an app has no identified need, keep that capability out of the target configuration. Do not use advanced features to avoid explicitly describing who is permitted to act on behalf of whom.

## 12. Authorization Services Are Not Mandatory for Every API

Keycloak can manage resources, scopes, and authorization policies under the Authorization Services model when appropriately used. This is an architectural choice, not a toggle to enable on every client that has an API.

An API can verify access tokens, check roles, and enforce resource conditions with its own policies without using this full mechanism.

Before enabling, answer:

- Where are resources and scopes managed?
- Who makes decisions and who enforces them?
- Does the application integrate to query or apply those decisions?
- How are tenant policies, ownership, and dynamic data resolved?
- What is the behavior when the permission decision service is unavailable?

Enabling a capability the application does not use does not automatically protect the API. It can create extra configuration, endpoints, or identities to govern without delivering intended functionality.

## 13. Configuration Matrix by Application Type

The following table is a design starting point; version capabilities, libraries, and organizational policies still need verification.

| Application Type | Typically Suitable Target Flow | Capabilities to Evaluate Enabling | Capabilities Usually Unneeded |
|---|---|---|---|
| Web with backend holding credentials | Authorization Code, PKCE per policy | Standard Flow, client authentication | Implicit, Direct Access Grants, service account if no background jobs |
| Browser-only SPA | Authorization Code with PKCE | Standard Flow for public client | Shared secret, implicit out of habit, service account in browser |
| Native application | Authorization Code with PKCE | Standard Flow and platform-appropriate callbacks | Embedded secret, Direct Access Grants just to avoid browser |
| Background service | Client credentials | Client authentication, service account | Interactive login unless specifically needed |
| Input-constrained device | Device Authorization Grant when appropriate | Device capability and protocol conditions | Opening all grants to experiment |
| API only receiving tokens | Verify tokens from calling clients | Audience/role configuration if architecture requires | Opening login flows just because API checks JWTs |

Do not treat the table as rigid defaults. For example, an app with a backend-for-frontend must be evaluated by where tokens and credentials are actually processed, not by the label "SPA" on a UI design diagram.

## 14. Enabling the Right Flow Still Requires Configuring the Right Token

A client successfully receiving a token does not guarantee it received the right token for the API it needs to call.

Check:

- Issuer matches realm.
- Audience matches resource server.
- Scopes and client scopes applied as designed.
- Full Scope Allowed and role scope mappings do not over-privilege the token.
- Mappers emit the right claims and do not derive permissions from user-editable attributes.
- Subject is correctly user vs. service account.
- Lifetime, refresh, and offline access (if any) fit requirements.

Common error example:

```text
Client credentials works
  -> token issued
  -> API rejects due to missing invoice-reader
```

This may be a role assignment, scope, or mapper issue. Enabling Standard Flow or Direct Access Grants does not fix the root cause.

Conversely, a token with the role yet wrong audience must be rejected by the API. Enabling many capabilities does not replace validating token recipients.

## 15. Authentication Policy and Capability Are Two Layers

Standard Flow enables an interactive path. Factors like passwords, OTP, passkeys, IdP federation, and strong authentication requirements are governed by authentication policies and related flows.

If using a client authentication flow override, understand you are changing that path's authentication policy, not merely choosing a grant.

Check:

- Which users require MFA and at what time.
- Whether required actions are completed properly.
- Whether login via external IdPs meets required trust levels.
- Whether another enabled flow allows bypassing that condition.
- Whether re-authentication is required for sensitive operations.

Do not assume that because a user has an SSO session, all business actions are authenticated at a sufficiently strong level. Client capabilities, authentication levels, and business permissions must be connected through explicit policy.

## 16. Testing Flows That Must Be Blocked

A test suite covering only the happy path does not prove a minimal configuration.

Example contract for `employee-portal`:

```text
Allowed:
  Authorization Code with agreed PKCE and client authentication conditions.

Disallowed:
  Implicit flow.
  Direct password submission.
  Client credentials when the app has no background identity.
  Out-of-contract advanced grants.
```

Test matrix:

| Case | Result to Verify |
|---|---|
| Valid code flow | Login succeeds per policy |
| Missing or wrong PKCE when required | Transaction rejected at corresponding step |
| Wrong confidential client credentials | Cannot exchange code or obtain tokens under that client identity |
| Unlisted redirect URI | Result not sent to that destination |
| Requesting implicit response type when disabled | No result issued via banned flow |
| Requesting password grant when disabled | No token issued via that grant |
| Requesting client credentials when disallowed | No service token received |
| Service account has token but lacks role | API denies business action |
| Token has valid role but wrong audience | API denies per verification contract |
| User has role but different tenant | API denies out-of-scope resource |

Exact error names and HTTP statuses depend on the protocol step and configuration. The core criterion is zero out-of-contract tokens or access, while ensuring messages do not leak credentials or sensitive data.

## 17. Reducing Capabilities on a Live Client

Disabling a capability not used by the application can reduce attack surface, but dependencies must be identified before applying.

### Step 1: Inventory Actual Flows

Read application configs and appropriate operational data to identify grants, response types, subjects, and target APIs. Do not collect passwords or full tokens just to inventory flows.

### Step 2: Define Target Configuration

Document why each enabled capability is needed, who owns that need, and its protection conditions.

### Step 3: Migrate Legacy Integrations if Needed

For example, migrate implicit to code with PKCE or replace scripts using employee passwords with a narrowly scoped service account. Migration must verify identities and permissions, not just swap grant parameters.

### Step 4: Test Both Directions

Target flows must succeed; removed flows must fail. Test regular users, privileged groups, background services, and related client scopes.

### Step 5: Apply and Monitor

Monitor client authentication errors, unauthorized grants, API permission denials, and differences between users and service accounts. Do not re-enable all capabilities before identifying the root cause of errors.

### Step 6: Update Configuration Sources

Update templates, automated configs, imports, and operational docs so capabilities are not re-enabled on the next deployment.

## 18. Tokens, Sessions, and Credentials After Changes

Disabling a token issuance path does not mean previously created tokens or sessions have lost validity.

Inspect separately:

- Until when APIs accept old access tokens.
- How refresh tokens can still be used under current configuration and session state.
- Offline access if enabled in the deployment.
- Keycloak sessions and app-managed sessions.
- Whether client credentials need rotation or revocation.
- API keys or other secrets outside Keycloak.

If a capability is found to have been abused, the response plan must rely on actual access paths and evidence. Do not conclude completion simply because the toggle is currently off.

Conversely, there is no need to delete all user accounts just to remove an unneeded grant. Handle the specific affected clients, credentials, sessions, and permissions.

## 19. A Reviewable Capability Contract

Example for a web app with backend:

```text
Client: employee-portal
Realm: company
Subject: interactive user
Credential storage: backend and secrets management system

Allowed flows:
  Authorization Code
  PKCE per configured policy
  Client authentication per selected mechanism

Unused flows:
  Implicit
  Direct Access Grants
  Client credentials
  Device Grant and CIBA

Target API:
  profile-api

Token permissions:
  Only roles and claims needed for profile-api

Mandatory checks:
  Exact callbacks
  Transaction binding
  Token right issuer/audience
  MFA per policy
  Out-of-contract grants rejected
```

If background jobs are needed later, review that requirement as a new identity and permission change. Consider creating a separate client rather than expanding the initial contract without assessing credentials and blast radius.

## 20. Common Mistakes

| Mistake | Correction |
|---|---|
| Enabling all capabilities for easier integration | Select from app type and subject; test blocked flows |
| SPA has a secret so it's a confidential client | Assess real secret-keeping location; do not embed shared secrets |
| Having a backend means enabling service account | Enable only when a separate service identity is needed |
| Standard Flow guarantees MFA and PKCE | Configure and verify each protection condition |
| Using Direct Access Grants to avoid Keycloak UI | Choose a flow fitting policy and authentication capabilities |
| Client credentials representing an acting user | Separate service identity from user identity |
| API receiving JWTs must enable all flows on API client | Define API as resource server and actual audience/role model |
| Authorization Services protects all endpoints automatically | Needs clear policy model and enforcement integration |
| Enabling more grants to fix missing roles | Check role source, scopes, mappers, and audience |
| Disabling capability revokes all old tokens | Check tokens, sessions, refresh, and credentials separately |

## 21. Self-Assessment Questions

1. What information determines whether an application should be a public or confidential client?
2. Why are Standard Flow and client authentication two distinct configurations?
3. Does a web application without background jobs need a service account?
4. When must a token represent a user, and when should it represent a service?
5. Why should Direct Access Grants not be the solution when a flow requires MFA?
6. What mechanisms does Device Grant need besides a short code shown on screen?
7. If a client receives a token but the API reports missing permissions, what should be checked before changing capabilities?
8. Why must disabled grants be tested with requests?
9. After disabling a capability, what existing forms of access need separate review?
10. Which configuration sources must be updated so the next deployment does not reopen out-of-contract flows?

Good capability configuration clearly describes what a client can do, under which identity, and over which protocol paths. Enable little yet enough for identified needs, protect each flow, and test paths that must be blocked. Combined with proper roles, scopes, audiences, and resource policies, client configuration becomes an operable and auditable contract.