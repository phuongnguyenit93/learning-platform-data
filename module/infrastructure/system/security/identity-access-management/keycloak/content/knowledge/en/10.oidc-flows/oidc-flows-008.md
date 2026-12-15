# Direct Access Grants and the Risks When Applications Collect Passwords

Direct Access Grants in Keycloak allow a client to use user credentials directly to request tokens under the corresponding flow. This pattern may appear in legacy integrations, but it expands password exposure from the identity provider to the application itself and its infrastructure.

For new designs, choose an appropriate flow where users authenticate at Keycloak or a linked identity provider rather than having every application collect passwords itself. If legacy dependencies remain, understand the risks, limit scope, and have a concrete migration plan.

## 1. Lesson Objectives

After this lesson, you will be able to:

- Explain the Direct Access Grants flow and distinguish it from Authorization Code or client credentials.
- Identify components that may be exposed to passwords when an application collects credentials.
- Understand the flow's limitations for interactive authentication, MFA, required actions, and external IdP login.
- Properly evaluate the effect of client authentication, TLS, and refresh tokens.
- Select replacement approaches by application type.
- Design interim controls and migrate legacy integrations without corrupting identity or permissions.

The content applies to Keycloak as a general identity management platform, independent of application language or framework. Setting names and customization options must be verified on the deployed version.

## 2. How Does This Flow Work?

A client receives a username and password and sends them to the token endpoint. In common OAuth integrations, the request uses `grant_type=password`.

```text
User
  -> enters credentials into application
  -> application sends credentials to Keycloak token endpoint
  -> Keycloak verifies per applied Direct Grant flow
  -> issues tokens if all conditions are satisfied
  -> application uses tokens per API contract
```

Illustrative request:

```http
POST /realms/company/protocol/openid-connect/token
Content-Type: application/x-www-form-urlencoded
Authorization: <client-auth-if-required>

grant_type=password&client_id=legacy-app&username=<form-encoded-username>&password=<form-encoded-password>
```

This message explains the protocol; it is not guidance to put real passwords into source code or logs. Confidential clients must authenticate per their registered mechanism; public clients follow a different model and are not protected by a supposedly hidden embedded secret.

The response may contain an access token and other tokens per scope and policy. Receiving a token successfully does not automatically grant all permissions and does not replace audience, role, or resource checks at the API.

## 3. Fundamental Differences from Authorization Code

### Properly designed Authorization Code with PKCE

```text
Application -> browser to Keycloak
User authenticates at Keycloak or linked IdP
Keycloak -> callback returns code
Client -> exchanges code and verifies result
```

The application processes the protocol result without needing to receive the user's password.

### Direct Access Grants

```text
User -> application receives password
Application -> sends password to Keycloak
```

The application becomes a place where credentials can be observed, mishandled, or leaked. Passing the password over HTTPS only protects transit; it does not stop the application from reading the password it just received.

| Criterion | Proper Authorization Code | Direct Access Grants |
|---|---|---|
| Application receives user password | Not needed | Yes in this model |
| Centralized interactive authentication | Yes via IdP UI and flows | Not an equivalent browser redirect flow |
| Changing authentication experience | Can be centralized more at the IdP | Client may need changes to handle extra credentials or conditions |
| Callback and browser binding | Has corresponding transaction mechanisms | Lacks the same callback structure |
| Scope where user credentials must be protected | Focused on auth system and proper channels | Expands to the application and its infrastructure |

Do not use "fewer HTTP steps" as the decision criterion if the trade-off is spreading passwords across many applications.

## 4. Where Does the Password Travel?

When an application hosts a password form, data can pass through:

```text
Browser or user client
  -> UI code and dependencies
  -> reverse proxy, WAF, or gateway
  -> application backend
  -> APM, tracing, or logs if misconfigured
  -> HTTP libraries
  -> token endpoint
```

Not every component necessarily stores the password, yet every extra touchpoint must be configured and controlled.

### Common ways leaks happen

- Logging full request bodies to diagnose errors.
- Storing credentials in configuration, shared environment variables, or scripts.
- Sending passwords via query string, putting them into URLs and logs.
- Error tracking tools capturing form inputs or local variables.
- Compromised frontend or backend dependencies.
- Application forwarding passwords to the wrong endpoint due to untrusted source config.
- Retry mechanisms or queues persisting requests that contain credentials.

Do not store passwords to auto-relogin later. If a system needs long-running operation, it needs a properly designed session, refresh, or service-identity model—not an employee password vault.

## 5. What Do TLS and a Client Secret Actually Solve?

### TLS

TLS protects transit between trusted connection endpoints. Verify certificates and hostnames; do not disable TLS verification to connect to the token endpoint.

However, once TLS terminates at a component, data can still be read by that component. TLS does not prevent the application itself or its logs from leaking the password.

### Client authentication

Client authentication lets the client prove its identity at the endpoint per configured mechanism. This is distinct from proving user identity.

A compromised confidential client may expose both client credentials and passing user passwords. A client secret does not make passwords collected by the app invisible.

A public client cannot safely keep a shared secret distributed in code. Do not embed a secret and assume Direct Access Grants has become appropriate for every mobile or browser app.

### Limits of data masking

Log masking and memory protection are necessary controls while still handling credentials, but they do not change the fact that the application receives passwords. The long-term goal should be removing that need from integrations that have suitable alternatives.

## 6. Centralizing Identity Yet Distributing Password Forms

One benefit of Keycloak is that applications can offload user authentication to a centrally managed place. Direct Access Grants erodes that benefit at the credential-entry surface.

If many applications ask users to enter the same organizational password:

- Users struggle to tell legitimate screens from spoofed ones.
- The organization must protect many password-collection points.
- One insecure application can compromise credentials used across other apps.
- Changing authentication methods can require modifying many clients.

A password-collection page can use internal logos and domains and still be an independent risk surface. Do not treat a UI styled like Keycloak's login page as proof of security.

## 7. MFA: Do Not Oversimplify as Simply Supported or Unsupported

The Direct Grant flow can be configured to check additional credentials supported by the deployment. Some configurations can accept an OTP via the corresponding mechanism.

Therefore, saying "Direct Access Grants can never have any MFA" is too broad. Yet accepting an extra OTP code does not mean the flow supports every interactive authentication method.

Methods and experiences such as passkeys, WebAuthn, external IdP redirects, credential enrollment, or custom interactive steps must be evaluated against actual capabilities. Do not assume one password request can replace the entire Browser flow.

### Browser flow and Direct Grant flow must be audited separately

If the Browser flow requires MFA while the Direct Grant flow is configured more weakly, a client with Direct Access Grants enabled can open an authentication path that fails to meet the intended policy.

When assessing, determine:

```text
Which user groups require which authentication level?
How does each enabled path enforce that condition?
Is any path requiring only a password when policy requires stronger auth?
```

Do not disable or skip MFA just so a legacy integration can receive tokens. Choose a flow that meets policy or plan the migration of that integration.

## 8. Required Actions and Incomplete Accounts

Users may need to verify email, change a temporary password, update profile fields, or enroll an authentication method.

Direct Access Grants does not provide an equivalent browser experience to walk users through every required action. An incomplete account may simply be rejected rather than receiving tokens and continuing seamlessly inside a password call.

### Proper handling

- Let users complete required steps via a supported flow.
- Use Authorization Code or a suitable mechanism so Keycloak drives the interactive experience.
- Preserve the meaning of verification status and onboarding conditions.

### Risk-creating workarounds

- Bulk-setting `emailVerified=true` to avoid errors.
- Clearing required actions across all users of a legacy client.
- Making temporary passwords permanent without checking handoff procedures.
- Removing MFA or validation just because the token endpoint returned errors.

A protocol error may be evidence that a policy is working as intended. Do not treat every error as a reason to lower account protections.

## 9. Brokering and User Federation Do Not Behave the Same

Someone logging in through an external identity provider may have no local password in Keycloak. Direct Access Grants does not turn a password-carrying request into an interactive redirect chain to that IdP.

If the organization shifts toward partner SSO, passkeys, or non-local-password methods, password grant integrations can become a blocker.

User federation with a directory capable of verifying passwords is a different model. A properly configured source may participate in credential verification per provider capabilities.

Do not assume:

```text
Browser login works -> password grant definitely works
```

or:

```text
User exists in Keycloak -> always has a password the app can collect
```

Identify the actual credential management source and authentication method for each user group.

## 10. Tokens and Sessions Are Not Browser SSO Cookies

Direct Access Grants can create tokens and corresponding session context per Keycloak mechanics. You should not conclude the flow is completely sessionless just because no browser opened.

However, receiving tokens does not automatically create a Keycloak SSO cookie in another browser or automatically build a properly protected web application session.

Distinguish:

```text
Session or token-related state at Keycloak
Application-managed session
SSO cookie in the browser
Access tokens accepted by APIs
```

An application moving tokens into cookies or local storage still has to solve CSRF, XSS, session lifecycle, and token storage per architecture. Password grant does not make those problems disappear.

### Refresh tokens do not erase the initial exposure

If a refresh token is issued, the app can refresh per policy without collecting the password every time. Yet the password still passed through the app on the first call and may have been leaked or misstored.

Refresh tokens are also sensitive credentials needing protection. Do not treat having refresh as a reason to keep collecting and storing user passwords long-term.

## 11. Automating with Employee Accounts Is a Red Flag

A sync script is often quickly written by sending an employee's username/password to the token endpoint. That ties machine work to that person's lifecycle and permissions.

Problems may include:

- The script breaks when the password changes or the account is deactivated.
- MFA exceptions must be carved out for the account so the script can run.
- Script privileges grow with whatever roles that person later receives.
- Hard to distinguish human actions from automated tasks.
- The password sits where multiple operators can read it.

If the work truly operates under a service identity, consider client credentials and a least-privilege service account. Service credentials still need protection and rotation, but have an owner and lifecycle independent of a single employee.

If the work must act on a user's behalf, design a supported delegation mechanism. Do not replace all delegation needs with a shared password.

## 12. Choosing Alternatives by Context

| Context | Direction to consider |
|---|---|
| Web app with backend | Authorization Code, suitable client auth, and PKCE per policy |
| Browser-only SPA | Authorization Code with PKCE, public client, and proper token management |
| Native application | Authorization Code with PKCE and platform callbacks |
| CLI able to use browser | Code flow suited to native apps or library-supported approach |
| Interaction-constrained device/CLI | Device Authorization Grant if appropriate and supported by deployment |
| Background task under machine identity | Client credentials, service account, and narrow permissions |
| Acting on behalf of a user | Explicitly designed delegation or token exchange per system capabilities |

There is no single replacement flow for every client. What decides is the subject, where credentials live, the authentication experience, and the API scope to be called.

### Keep the authentication experience centralized

If you want consistent branding, evaluate customizing the experience at the authentication point rather than distributing password-collection forms to many applications.

If you want fewer login steps, leverage SSO sessions per policy. Do not trade away protocol bindings and authentication assurance just to avoid one redirect.

## 13. If Legacy Integrations Remain, Control Them Within Specific Bounds

A system may need a transition period. During that window, permission to use Direct Access Grants must have clear ownership and limits.

Define:

1. Which client uses it and which application owns it.
2. Which account groups are permitted under enforceable policy.
3. The actual authentication methods of the Direct Grant flow.
4. Minimum token scopes, roles, and audiences.
5. Where credentials travel and what data gets logged.
6. How rate limiting and abuse detection work.
7. Deadline, migration plan, and shutoff criteria.

Do not assume being on an internal network is enough. Internal networks still have dependencies, workstations, pipelines, and components that can be compromised.

### Enable only on clients that need it

Direct Access Grants is a per-client capability. Do not enable it on every client in the realm just because one legacy integration needs it.

If using templates or provisioning, check that templates do not enable this capability by default for new apps. Actual client values must be verified, not inferred from names or creation history.

## 14. Reducing Password Collection and Brute-Force Risks

While a direct credential-collection path still exists, check:

- HTTPS and certificate verification on all required hops.
- Never put credentials in URLs.
- Disable or mask credential data in logs, tracing, APM, and error reports.
- Do not retain passwords in caches, queues, or memory longer than platform-necessary.
- Limit and detect login attempts via appropriate mechanisms.
- Configure proxies so source info is not lost or all callers collapsed unexpectedly into one source.
- Error messages do not over-disclose account status.

### Rate limiting does not replace flow policy

Rate limits reduce certain abuse; they do not make distributing passwords across multiple apps harmless.

Also watch for account lockout risks caused by others guessing passwords. Brute-force protections must balance security with availability and have operational handling, not be disabled wholesale so scripts avoid errors.

Do not log requests containing passwords to investigate rate-limit errors; collect correlation IDs and minimized outcomes.

## 15. Checking Token Permissions and Scope

Receiving a valid password only solves part of authentication. APIs still need properly scoped tokens.

```text
Trusted issuer
AND valid token still meeting usage conditions
AND audience matching the API
AND required roles/scopes/permissions
AND subject authorized for tenant and resource
```

Direct Access Grants does not automatically grant admin capabilities and must not be used to elevate privileges out of band. Requested scopes also do not automatically assign roles.

If an integration reports a token missing roles, check permission sources, Full Scope Allowed, role scope mappings, and mappers. Do not fix it by enabling more grants or granting broad admin roles.

If a user's permissions were just revoked, old tokens may still hold prior claims depending on how the API verifies and token lifetimes. This must be handled via revocation architecture, not password grant alone.

## 16. Migration Roadmap for a Legacy Integration

### Step 1: Inventory actual usage

Identify clients, applications, subject types, token flows, scopes, and target APIs. Use operational data without raw passwords or tokens.

Look for scripts, support tools, batch jobs, and test suites that may use password grant outside the main UI.

### Step 2: Select flows by need

Separate user login from background tasks. One application may need multiple clients to keep credential and permission boundaries clear.

### Step 3: Prepare callbacks and policies

For code flow, configure exact redirect URIs, PKCE, transaction binding, and appropriate client auth. For device flow, implement confirmation and polling. For service accounts, assign dedicated machine permissions.

Do not merely change `grant_type` in one request and consider migration complete.

### Step 4: Verify identity and permissions are not mislinked

Check how the app links accounts via issuer and subject per actual configuration, including possible differing subject formats or mappers across clients.

Do not create duplicate accounts or merge old data solely because emails match. Do not transfer a user's permissions to a service account without re-evaluating business scope.

### Step 5: Test representative user groups

Test users with MFA, required actions, brokered login, federated sources, and multiple tenants. Ensure the new flow satisfies policy rather than working only for a simple password account.

### Step 6: Disable the old path and verify it is blocked

Once the application has no remaining dependency, disable Direct Access Grants on that client or retire the old client per plan. Send a test password grant request to confirm tokens are no longer issued outside contract.

### Step 7: Clean up remaining data and credentials

Remove improperly stored passwords from configs, unneeded secret stores, scripts, and operational procedures per policy. If there is evidence credentials were exposed, rotate or remediate accordingly.

## 17. Disabling the Grant Does Not Invalidate All Existing Tokens

The Direct Access Grants switch restricts one token-issuance path. Previously created tokens, refresh tokens, or sessions must be evaluated separately.

Confirm:

- Until when old access tokens will still be accepted by APIs.
- How refresh behaves after the change per configuration and session state.
- Whether offline access was granted.
- Whether application sessions still allow access.
- How old client credentials need to be revoked or rotated.

Do not assume disabling the grant immediately ends all existing access. If rapid revocation is required, coordinate sessions, tokens, and enforcement points per plan.

Conversely, you do not need to delete all users just to turn off a capability on one client. Impact should stay scoped to the relevant integration and credentials.

## 18. Verification Matrix

| Case | What to verify |
|---|---|
| Client without Direct Access Grants enabled | Does not receive tokens via password grant |
| Confidential client with wrong credential | Fails to authenticate client identity |
| User with wrong password | Rejected and logged safely |
| Disabled user | Cannot authenticate anew via this path |
| User requiring MFA | All permitted paths satisfy corresponding policy |
| User with required actions | Conditions are not bypassed just to issue tokens |
| Broker-only user | Do not assume a local password exists |
| Federated source | Verify actual authentication support and provider policy |
| Valid token missing role/audience | API still rejects per contract |
| Bulk password guessing attempt | Rate limiting and detection work properly without logging passwords |
| Replacement flow | Valid users complete policy, including MFA and onboarding steps |
| After disabling grant | No new issuance via old path; check existing access separately |

Use test accounts and test data. Do not put real production user passwords into test tools or shared scripts.

Check observability systems too to confirm request bodies, Authorization headers, and tokens are not inadvertently stored.

## 19. Observability and Incident Handling

Useful operational data includes client, failure stage, correlation ID, timestamp, policy-permitted source info, and authentication outcome. You do not need the password to know a client is using a disallowed grant or hitting repeated errors.

Signals to watch for:

- Password grant appearing on clients with no known need.
- Login failures spiking from a source or showing anomalous patterns.
- Scripts continuing to use employee accounts whose status changed.
- Frequent required-action errors after a policy change.
- Tokens issued with out-of-contract scopes or audiences.
- Logs or error reports accidentally containing credentials.

If password exposure is discovered, disabling the grant alone may not suffice because the password may still work on other login paths. Handle user credentials, sessions, and access scope based on actual evidence.

If a client credential is leaked, assess all capabilities enabled on that client separately. Do not treat rotating user passwords as resolving a client credential leak or vice versa.

## 20. Common Mistakes

| Mistake | Correction |
|---|---|
| Using HTTPS means the app cannot leak passwords | Reduce credential-entry surfaces and protect all remaining components |
| Having a client secret fully protects users | Separate client identity from user credentials |
| Direct grants can never support any OTP | Evaluate real configuration while not assuming support for all MFA |
| Browser flow has MFA so every grant has the same assurance | Check every enabled path individually |
| Skipping required actions so API login works | Choose a flow that completes policy |
| Broker accounts always have a Keycloak password | Identify the actual credential management source |
| A script using an employee account is a machine identity | Choose a service account or proper delegation |
| Refresh tokens make initial password collection safe | Address both passing passwords and refresh credentials |
| Enabling password grant on all clients for testing | Enable only within an owned scope and migration plan |
| Disabling the grant revokes all tokens | Check existing tokens, sessions, and credentials separately |

## 21. Self-Assessment Questions

1. When an application collects passwords, how does the trust boundary change compared to code flow?
2. Which components can accidentally store credentials even when the connection uses HTTPS?
3. What problem does client authentication solve differently from user authentication?
4. Why should you neither claim Direct Access Grants never has OTP nor treat it as equivalent to the Browser flow?
5. How should accounts with required actions be handled instead of dropping conditions?
6. How do brokering and federation differ when an application tries to send username/password directly?
7. When should a background task have its own service account?
8. Migrating from password grant to code flow requires changing what besides request parameters?
9. After disabling Direct Access Grants, which forms of access still need checking?
10. If a password was written to logs, why is turning off the capability alone insufficient to resolve the incident?

Direct Access Grants turns the application into a password-collection point and pulls credential-protection responsibility into every integration. For new needs, choose a flow where users authenticate at a centrally managed place or choose a dedicated machine identity. For legacy dependencies, restrict clients and permissions, preserve authentication policies, and run a verified migration to a model where applications do not collect user passwords.