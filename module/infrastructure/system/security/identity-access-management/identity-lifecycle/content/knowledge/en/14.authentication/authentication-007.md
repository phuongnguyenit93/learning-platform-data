# Authentication Failure: Classifying, Investigating, and Handling Authentication Failures in the IAM Lifecycle

**Authentication failure** (an error or unsuccessful authentication outcome) occurs when an authentication request fails to produce valid login evidence, or a system rejects the authentication evidence presented. In IAM, this topic relates equally to **login experience**, **attack detection capability**, **service availability**, and **identity lifecycle status**.

For example: a user mistypes a password; a new hire has not completed MFA enrollment; an app rejects a SAML assertion due to misconfiguration; an account was disabled upon termination; or the Identity Provider (IdP) temporarily fails to respond. Each of these can prevent a user from logging in, yet their **root causes, risk levels, and remediation paths differ completely**.

This lesson sits in the **Authentication** chapter of the **Joiner–Mover–Leaver (JML)** identity lifecycle module. Content connects authentication with IdP, SSO, OIDC/SAML, MFA, SCIM provisioning, RBAC/ABAC, service accounts, auditing, and reducing residual access. The goal is knowing how to **identify the exact failure layer, protect the system during failures, investigate with evidence, and restore legitimate access without opening control bypasses**.

## 1. What is Authentication Failure?

**Authentication (AuthN)** answers: *"Did the subject requesting access prove their identity or possession of an accepted authentication factor?"* **Authorization (AuthZ)** answers the next question: *"Is the identified subject permitted to perform this action on this resource?"*

A failed login request can fail at multiple layers:

| Layer | Example | Is It an Authentication Failure? |
| --- | --- | --- |
| **Identity/account lookup** | No account record matches the identifier entered by the user. | Can be an unsuccessful AuthN cause; avoid revealing whether the account exists. |
| **Credential verification** | Wrong password, invalid passkey assertion, untrusted certificate. | Yes. |
| **MFA check** | Second factor incomplete or missing policy-required factor. | Yes, or an incomplete AuthN step. |
| **Identity status check** | Account disabled, locked, or prior to activation date. | Authentication blocked by policy; may be **correct and expected behavior**. |
| **Federation/SSO** | SAML assertion has wrong audience or OIDC callback has mismatched state. | Authentication/federation flow error, not necessarily user input error. |
| **Token/session validation** | Expired access token or invalid token signature. | Token validation failure on a request; not necessarily a failure of the initial login. |
| **App authorization** | Logged in, yet lacks role to view report. | Primarily an **AuthZ failure**, not AuthN. |
| **App technical failure** | Application database is down even though IdP authenticated successfully. | Application availability/provisioning error, not wrong login credentials. |

**Key distinction:** saying "cannot get into the app" only describes a **symptom**. You cannot conclude "wrong password" or "IdP is broken" without knowing which step stopped the request. In SSO flows, IdP authentication can **succeed**, yet the app still denies access due to missing account linking or insufficient permissions.

### 1.1. Expected failures vs. anomalous failures

In IAM, not every AuthN failure is an incident to "fix so login succeeds":

- **Policy-compliant failures:** departed employees denied login; expired tokens rejected; overly weak MFA methods refused.
- **User-caused failures:** mistyped credentials, lost MFA factor, or using the wrong account. Requires verified recovery support.
- **Configuration/system failures:** expired SAML certificate, wrong redirect URI, excessive clock skew, IdP connectivity drop, or unprovisioned account.
- **Suspicious failures:** high volume of invalid logins, attempts across multiple accounts, or anomalous behavior potentially indicating password spraying, credential stuffing, or account takeover.

**IAM's goal is not driving the authentication failure rate to zero.** A secure system must deny invalid requests. What matters is tracking *which failures must stay blocked, which need fixing, and which need security investigation*.

## 2. Where Can Login Fail?

The diagram below illustrates a login flow across an IdP and application, not mandatory details of every product:

~~~mermaid
flowchart TD
    A["User opens application"] --> B["App redirects to IdP or AuthN flow"]
    B --> C{"Account & status valid?"}
    C -->|No| D["DENY: unknown / disabled / locked"]
    C -->|Yes| E{"Primary AuthN factor valid?"}
    E -->|No| F["DENY: credential failure"]
    E -->|Yes| G{"MFA/conditional access met?"}
    G -->|No| H["DENY or require additional step"]
    G -->|Yes| I["IdP issues authentication result"]
    I --> J{"App validates federation/token?"}
    J -->|No| K["ERROR: protocol / trust / session"]
    J -->|Yes| L{"Maps to right app account?"}
    L -->|No| M["ERROR: provisioning / account linking"]
    L -->|Yes| N{"Authorized to perform action?"}
    N -->|No| O["DENY: authorization"]
    N -->|Yes| P["Access permitted resource"]
~~~

**How to read:** branches D, F, H typically fall under AuthN/authentication policy decisions; K is a connectivity or federation validation failure; M relates to account provisioning; O is AuthZ. Users may see one generic "Sign-in failed" message for all of them, yet operations teams must retain **internal error codes and correlation IDs** to tell them apart.

### 2.1. Verifying username is not proving identity

Systems may accept an identifier (username, email, phone number...) to **look up an account** before checking credentials. If no account is found, user-facing messages should generally avoid confirming account existence. Never use an employee identifier as an **authentication secret**: employee IDs can be known or guessed and are merely HR data keys.

If username/email changes during Mover or a name change, systems need stable identity–account bindings. Failing to find an account by an old username may be an **account lookup** issue, not proof the person vanished from the HRIS.

### 2.2. Invalid credentials

Credentials may be passwords, passkey cryptographic keys, certificates, device evidence, or other factors depending on architecture. Failures may happen because:

1. Supplied credential mismatches or was revoked.
2. A factor is no longer valid or fails the required authentication type.
3. User acted on the wrong account/device or did not complete the protocol ceremony.
4. Credential verification system is misconfigured, lacks trust, or cannot reach the authentication component.

Never resolve this by **skipping validation checks** or lowering security bars. Remediation must identify whether the credential is wrong, lost, expired, or the verification system is broken.

## 3. Classification of Common Root Causes

| Root Cause Group | Internal Signals or Data | Safe Inspection Direction |
| --- | --- | --- |
| **Unknown/mismatched account** | Account lookup miss, missing identity–account link. | Check HR/IdP source, username aliases, and account mapping; do not expose lookup results to unauthorized parties. |
| **Incorrect credential** | Credential verification failed. | Inspect auth path, failure count, and support reset/recovery via strong identity verification. |
| **Disabled/inactive account** | Account disabled, effective date not reached, invalid employment status. | Cross-check JML events and effective timestamps; never re-enable if the person left the org. |
| **Lockout/rate limiting** | Account locked, requests throttled due to anomalous activity. | Determine whether this is protective defense or suspicious attack; handle without causing account enumeration. |
| **MFA not completed** | MFA prompt incomplete, lost factor, or incompatible device. | Check enrollment/recovery, required factor type, and risk signals; do not disable MFA for speed. |
| **Conditional access denied** | Policy requires compliant device, network zone, risk level, or different method. | Check policy/version, context attributes, and risk assessment; do not treat every denial as a bug. |
| **Federation mismatch** | Wrong SAML issuer/audience/recipient; invalid OIDC state, nonce, code, or redirect URI. | Check metadata, trust, callback config, session, and config changes; never drop signature/state checks. |
| **Token/session invalid** | Token expired, revoked, issuer/audience mismatch, or invalid session. | Distinguish token validation failure from login failure; check lifetimes and safe refresh mechanisms. |
| **Provisioning incomplete** | IdP authenticated successfully yet app lacks account or mapping. | Check SCIM/API, account binding, entitlements, and reconciliation results. |
| **Dependency/availability failure** | Timeout, IdP unavailable, network/DNS/TLS/certificate error. | Check health/dependencies and change history; separate transient outages from policy denials. |

Someone can hit **multiple causes at once**: account activated yet MFA unenrolled; or IdP succeeds yet the app has not received the SCIM user. Investigation must rely on chronological events rather than guessing a single cause from UI text.

## 4. Authentication Failure in Passwords, Passkeys, and MFA

### 4.1. Passwords and anti-guessing policies

Incorrect password attempts can stem from simple typos, password manager autofill mismatches, stale cached device entries, or attacks. Systems should:

- Return a consistent **deny** result when credentials are invalid; avoid revealing account existence.
- Enforce **rate limiting**, abuse detection, and risk-appropriate defenses against large-scale password guessing.
- Avoid overly sensitive lockout policies easily triggered by attackers to block legitimate users from logging in.
- Provide **verified** credential change/reset flows, limiting social engineering at the helpdesk.
- When credential compromise is suspected, prioritize account containment, investigation, recovery, and session/token revocation per policy.

**Generic user messages** should explain next steps (retry, check method, contact support) rather than leaking "this email has an account" or "password right, MFA wrong" to unauthenticated callers. Internally, distinct error codes remain needed for investigation.

### 4.2. Passkeys/WebAuthn

In WebAuthn/FIDO2 authentication, a device or authenticator uses cryptographic keys to prove credential possession per ceremony. Failures can arise from picking the wrong account, unsupported browser/device, deleted credential, user canceling the prompt, or the server rejecting an invalid assertion.

Do not label every WebAuthn error "wrong password," because the flow may **not use passwords at all**. Logs should record the method type and **detailed reason codes for operations**, avoiding secrets or sensitive auth data. For device transitions, maintain controlled **backup credential enrollment and recovery**, avoiding bypass paths weaker than policy.

### 4.3. OTP, push, and MFA step-up

MFA failures take several forms:

| Scenario | Possible Meaning | Response |
| --- | --- | --- |
| **TOTP mismatch** | Wrong code entered, client clock skew, wrong method, or spoofed request. | Verify selected method and system health; never accept invalid codes. |
| **Push rejected** | User declined operation or prompt was not user-initiated. | Show appropriate warning and analyze anomalies; never pressure users to approve. |
| **Rapid repeated pushes** | Possible MFA fatigue attack or client replay bug. | Rate-limit requests, alert, review account and approval policies. |
| **Lost MFA device** | Unable to complete an enrolled factor. | Recovery flow with sufficiently strong verification, auditing, and anti-social-engineering controls. |
| **Missing strong factor** | Policy requires phishing-resistant MFA yet account only has weaker methods. | Guide enrollment of compliant factor; never downgrade policy for sensitive access. |
| **Incomplete step-up** | Baseline login succeeded yet high-risk action needs strong reauthentication. | Distinguish baseline session from permission to perform privileged actions. |

**A failed MFA challenge does not necessarily destroy an existing prior session.** Consequences depend on IdP and app policies. Determine which privilege requires step-up, whether step-up outcome is properly recorded in session/token, and whether the app enforces it at the protected resource.

### 4.4. Account recovery is also an authentication flow

Forgotten passwords, phone replacements, or lost passkeys must never be resolved by "temporarily turning off MFA" without proper approvals and safeguards. Attackers exploit helpdesks or reset features to hijack accounts. Recovery flows should:

1. Verify the requester using methods matching account sensitivity.
2. Check anomaly indicators and recent changes (phone change, device swap, consecutive resets).
3. Record approver/method, executor, and timestamp.
4. Revoke or re-evaluate old credentials/sessions when policy requires.
5. Notify the subject via trusted channels and track completion of re-enrollment.

## 5. Failures at IdP, SSO, OIDC, and SAML

### 5.1. Separating IdP authentication errors from application federation errors

In SSO, the IdP may authenticate an employee successfully, after which the application (relying party/service provider) must **verify the authentication result and map the account**. If the second step fails, the user still sees "login failed," yet it does not mean they entered wrong credentials.

Useful questions:

- Did the IdP log **authentication success** for the matching request/correlation ID?
- Did the app receive the response/callback from the right IdP, right tenant, and right endpoint?
- Were signature, issuer, audience, expiration, and replay checks validated?
- Did Subject/NameID in the assertion or token map to the **right application account**?
- Does the app hold an active account, or is SCIM provisioning incomplete?
- If the app identified the user, was rejection due to **AuthZ** or another technical error?

### 5.2. OIDC: protocol errors that are not password errors

**OpenID Connect (OIDC)** provides an identity layer on OAuth 2.0. In an appropriate Authorization Code flow, apps use parameters such as **state**, **nonce** where applicable, **redirect URI**, and typically **PKCE** to protect code exchange.

| Error/Check Point | Example Meaning | What Not To Do |
| --- | --- | --- |
| **`state` mismatch** | Callback does not belong to a valid pending request or session was lost. | Do not skip the state check "to make login work." |
| **`nonce` mismatch (when used)** | ID token fails binding to the authentication request. | Do not skip validation or arbitrarily reuse responses. |
| **Wrong redirect URI** | App/client config mismatches IdP-allowed values. | Do not open arbitrary wildcard redirects to bypass errors. |
| **Invalid/used authorization code** | Code expired, reused, or client/redirect/PKCE binding failed. | Do not fix by disabling PKCE or extending code lifetime indefinitely. |
| **ID token validation failed** | Invalid issuer, audience, signature, or timestamps. | Do not disable signature checks or accept wrong-audience tokens. |
| **Client secret/cert error** | App failed client authentication at the token endpoint per config. | Do not print secrets into logs or public code for quick debugging. |

An **Access token** is OAuth resource-access authorization evidence; an **ID token** is an OIDC identity result intended for the client. The two token types have different purposes and audiences. Never use an ID token as an access token to call APIs, and never assume every post-login API 401 is a new AuthN failure.

### 5.3. SAML: trust and assertion validation

With **SAML 2.0**, apps must verify assertions/responses per trust configuration, including profile-compliant signatures, issuer, recipient/destination, audience, validity timestamps, and request correlation where needed.

Common scenarios:
- **Signing certificate rotated yet SP did not update metadata**: signature rejected.
- **Issuer or audience mismatch**: assertion was not meant for the current SP.
- **Excessive clock skew or expired assertion**: response rejected.
- **NameID/attribute mapping failed to match account**: IdP authenticated yet SP cannot find user.
- **Wrong ACS endpoint/tenant config**: response sent to an unintended endpoint.

To remediate, inspect IdP/SP metadata, config change history, and time synchronization. **Never disable signature, audience, recipient, or time checks** to bypass errors. Diagnostic artifacts must avoid logging or distributing assertions holding sensitive identity data.

### 5.4. Clocks and time

Time affects TOTP, token expiration, SAML assertions, and certain sessions. Significant clock skew can cause valid credentials to fail. Synchronizing clocks across IdPs, apps, and devices is critical; any skew tolerance exceptions must be evaluated against security policy, never widened arbitrarily.

When logging, use timezone-aware or UTC timestamps per convention, recording both IdP/app times and linking correlation IDs so event order across distributed systems is not misread.

## 6. HTTP 401, 403, Tokens, and Sessions: Avoiding Misdiagnosis

In HTTP APIs, common meanings are:

| Signal | Initial Interpretation | Notes |
| --- | --- | --- |
| **401 Unauthorized** | Request lacks or presents invalid authentication/credentials for the resource. | HTTP's name "Unauthorized" can mislead; this is usually a credential/token issue, often with WWW-Authenticate. |
| **403 Forbidden** | Server understood the request yet refuses to execute, typically due to missing permissions. | May relate to other policies; never jump to "wrong password." |
| **429 Too Many Requests** | Request volume limit reached, possibly rate limiting. | Not automatically an AuthN failure or proof of attack. |
| **5xx/timeout** | Service/dependency error. | Investigate availability; do not display as credential mismatch before checking. |

These codes are **hints**, insufficient for definitive conclusions across every product. Apps may emit custom error codes or merge errors for privacy. Investigation should correlate **IdP, resource server, reverse proxy, and application** logs via shared correlation IDs.

### 6.1. Expired token vs. revoked token

If an access token expires, the client may obtain a fresh one via permitted mechanisms or prompt reauthentication. If a refresh token was revoked during Leaver or a security incident, never attempt to "recover" it by issuing new secrets outside procedure.

Distinguish:

- **Expired:** passed published validity lifetime.
- **Revoked:** invalidated via system-supported mechanisms.
- **Invalid signature/issuer/audience:** token failed trust validation.
- **Insufficient scope:** token may be valid yet lacks permission for the action.
- **Session expired:** app session is no longer valid, requiring re-login.

A cryptographically valid token **does not prove** the account remains permitted if the system enforces dynamic account status or permission checks. When revoking sensitive access, understand how resource servers validate already-issued tokens.

## 7. Authentication Failure Across the Joiner–Mover–Leaver Lifecycle

### 7.1. Joiner: account not ready

A new hire has an HRIS record and IAM identity, yet the app may lack a provisioned account, activation, or MFA enrollment. Scenarios:

| Symptom | Possible Cause | Reasonable Action |
| --- | --- | --- |
| Before start date, account disabled. | Pre-start policy working correctly. | Do not activate early without authorization. |
| Start date arrived yet IdP lacks account. | Provisioning job delayed/failed; identity correlation incomplete. | Check HR event, IAM task, account mapping, and connector. |
| IdP login succeeds yet app says "user not found." | SCIM/API/JIT provisioning didn't run or SSO mapping wrong. | Read back user at app, check target account ID and claim mapping. |
| Account exists yet MFA unenrolled. | Authentication onboarding incomplete. | Guide controlled enrollment or recovery; no arbitrary exceptions. |
| User created in wrong tenant/domain. | Mapping or provisioning targeted wrong environment. | Verify source/tenant, fix link, and check duplicate accounts. |

**Never use HRIS data merely to force logins through while bypassing provisioning policies.** Having an account and authenticating successfully is only part of the flow; entitlements must be properly approved per role and authoritative source.

### 7.2. Mover: role changes while identity typically stays the same

An employee moving from Operations to Finance normally keeps the same identity and IdP account, while roles, groups, and access conditions change. Authentication failures may appear because:

- New **conditional access** policies require stronger MFA or compliant devices.
- Old app assignment groups were properly removed so the user no longer sees the app in the portal.
- New HR/IdP attributes updated yet the app uses stale claims or wrong account mapping.
- New Finance privileges await approval/provisioning; IdP login succeeds yet app returns **403**.
- Old local account/role persists, causing **residual access** rather than an authentication failure.

**Proper handling:** if the user already authenticated at the IdP, do not "reset password" to fix missing permissions. Check **desired access** for the new role, provisioning outcomes, and application authorization. Simultaneously ensure old privileges no longer work, including via old sessions or tokens when policy requires.

### 7.3. Leaver: failed login may be the expected outcome

When the HRIS confirms termination and the access cutoff arrives, an AuthN failure due to **account disabled** at the IdP can be **evidence of a working control**. Never "fix" it by re-enabling the account based on an unverified support request.

However, IdP disabled **does not automatically prove all access paths are blocked**:
- Does the app have an independent **local password**?
- Do existing logged-in sessions still work?
- Are access tokens, personal access tokens, or API keys still valid?
- Were secondary accounts for the same person (privileged/local) found via IAM account bindings?
- Did SCIM/API deprovisioning at target apps report errors?

For Leavers, the goal is **invalid logins denied across all mandatory access paths**, while recording timestamped evidence of disabling, credential/session revocation as required, and target-system states.

### 7.4. Rehire and identifier changes

Rehires may receive a new or recycled employee identifier depending on HRIS policy. If IAM creates a new identity/account without person linking checks, the user may log into the wrong account; conversely, **blindly reopening the old account** can restore stale privileges.

Rehire flows must verify the right person/relationship, recalculate permissions from the current role, activate accounts per effective conditions, and avoid inheriting sensitive entitlements solely from history. Login failures during rehire must be handled alongside **identity correlation** and account provisioning, never a blanket password reset.

## 8. Authentication Failures in Service Accounts and Workloads

**Non-human identities** such as service accounts, servers, jobs, and workloads may authenticate using certificates, managed identities, workload federation, or other credentials. These principals do not interactively type passwords/MFA, yet still experience authentication failures.

| Scenario | Possible Cause | Control |
| --- | --- | --- |
| Job reports token request failed. | Credential expired/revoked, wrong federation trust, or identity service unavailable. | Check credential lifecycle, identity provider, and correlated logs. |
| mTLS certificate expired. | Missing expiration alerts or timely rotation. | Certificate inventory, owner, pre-expiry alerts, and verified rotation. |
| Workload moved environment/namespace. | Trust binding or audience mismatch. | Check workload identity binding and policy scope; never broaden global trust. |
| Human owner left org. | Secret not handed over or workflow relied on personal account. | Transfer owner, review secret access, rotate if needed; do not conflate service lifecycle with HR JML. |
| API returns 403 after valid token. | Workload lacks permission or scope. | Investigate AuthZ; avoid blaming the credential. |

**Service accounts must have dedicated owners, purpose, entitlement sets, and rotation/deprovisioning workflows.** When a service shuts down, revoke credentials and permissions promptly; when a service owner changes roles, assess potential secret exposure and hand over ownership. Never drop sensitive credentials into tickets or logs for "quick testing."

## 9. Designing Safe Error Messages

### 9.1. User messages and internal error codes serve two goals

User-facing messages should **clarify next steps without leaking secrets or account state**. Operations needs internal reason codes granular enough to avoid forcing users into blind retries.

| Context | Reference User Message | Internal Data to Retain |
| --- | --- | --- |
| Invalid identifier/credential | "Unable to sign in with the provided credentials. Please verify or use the recovery workflow." | Controlled reason code, method, correlation ID. |
| MFA incomplete | "Additional verification is required to continue." | MFA method, challenge state, applied policy. |
| Blocked by policy | "Sign-in request does not meet security policy. Contact support through official channels." | Policy ID/version, deny reason, appropriate risk assessment data. |
| Temporary IdP outage | "Sign-in service is currently unavailable. Please try again later or contact support." | Dependency health, timeout, error category, correlation ID. |
| IdP succeeded, app lacks account | "Application account is not ready yet. Please contact support." | Target account mapping/provisioning outcome. |

**Never display** "username exists but password is wrong" or details enabling account enumeration to unauthenticated callers. Internal error details may contain identifying data and must be protected, accessible only to authorized investigators.

### 9.2. UIs should not encourage risky behavior

- Never instruct users to disable MFA, ignore certificate warnings, or borrow someone else's account.
- Never encourage sending passwords, OTPs, recovery codes, or secrets via email/chat.
- Avoid generic endless errors causing infinite retries; provide a correlation ID and support path.
- For anomalous login prompts, provide a reporting channel and protective actions without exposing detailed detection logic.
- When blocked by **AuthZ** (missing permissions), indicate insufficient resource access rather than leading users to believe their account is locked.

## 10. Audit Logs: Recording Enough to Investigate Without Exposing Secrets

A sound authentication system needs structured logs capable of linking events across IdP, applications, and gateways. Useful fields include:

| Group | Illustrative Fields | Purpose |
| --- | --- | --- |
| Event ID | eventId, correlationId, requestId, timestamp | Link steps belonging to the same login flow. |
| Scope | application/clientId, IdP/issuer, tenant, environment | Identify which app and trust domain failed. |
| Subject | identityId/accountId when known, protected identifier when needed | Trace the right account while limiting identity exposure. |
| Outcome | outcome, reasonCode, category, stage | Separate credential, MFA, policy, protocol, and dependency failures. |
| Method | authMethod, mfaMethod, assurance context | Know which authentication step was requested/completed. |
| Policy | policyId/version, decision result | Explain why a request was denied. |
| Context | suitably minimized device/network/risk signals | Support abuse detection and privacy-bounded investigation. |
| Follow-up | incident/ticketId, remediationOwner, resolvedAt | Connect failures to remediation workflows. |

Illustrative **internal JSON event** example, not a standard IdP schema:

~~~json
{
  "eventId": "auth-event-7102",
  "correlationId": "login-flow-83419",
  "timestamp": "2026-11-23T08:15:30+07:00",
  "application": "internal-portal",
  "issuer": "corporate-idp",
  "subject": {
    "accountRef": "idp-user-581",
    "identityRef": "person-2048"
  },
  "authentication": {
    "method": "password-and-totp",
    "stage": "MFA_VERIFICATION",
    "outcome": "FAILURE",
    "reasonCode": "SECOND_FACTOR_NOT_VERIFIED"
  },
  "policy": {
    "policyRef": "workforce-authn-policy-v6",
    "decision": "DENY"
  },
  "operational": {
    "incidentRef": null,
    "responseCategory": "USER_ACTION_OR_RECOVERY_REQUIRED"
  }
}
~~~

**Never log** passwords, OTPs, recovery codes, private keys, full access/refresh tokens, or entire SAML assertions/HTTP headers holding secrets. When session/token correlation is needed for investigations, use identifiers or fingerprints compliant with organizational security standards. Location, device, and network address data also require collection/access limits and retention policies.

### 10.1. Why correlation IDs matter

An SSO request may travel browser → reverse proxy → application → IdP → MFA service → application. Reading only an app log saying "login failed" won't tell whether the IdP denied it or the callback arrived malformed. **Correlation IDs/request IDs** bridge hops, though not every system shares a single ID automatically. When needed, operations correlates events via controlled timestamps, client IDs, and subject IDs.

### 10.2. Distinguishing policy denials from technical incidents

For example, systems may log:

~~~text
AUTHN_DENIED_INVALID_CREDENTIAL
AUTHN_DENIED_ACCOUNT_DISABLED
AUTHN_DENIED_MFA_POLICY
AUTHN_DENIED_RISK_POLICY
FEDERATION_VALIDATION_FAILED
TOKEN_VALIDATION_FAILED
ACCOUNT_LINKING_NOT_FOUND
IDP_DEPENDENCY_UNAVAILABLE
~~~

These are **illustrative reason codes**, not mandatory standard names. They help categorize: **DENIED** outcomes may reflect working policy, whereas **UNAVAILABLE** typically requires availability investigation. Codes like "ACCOUNT_DISABLED" or "ACCOUNT_LINKING_NOT_FOUND" should be visible only to authorized systems/staff, never exposed directly in public responses.

## 11. Diagnostic Workflow When Users Report Login Failures

### Step 1 — Determine scope and severity

Gather/correlate non-sensitive context: which app, timestamp, device/browser type, displayed message, and correlation ID. Check whether this affects **one account**, a user group, one tenant, or **widespread systems**. If multiple apps fail together, prioritize checking the shared IdP/dependencies; if only one app fails, inspect federation and target account mapping.

Never ask users to send passwords, OTPs, passkey private keys, or full tokens. If signs of account compromise appear, trigger risk-appropriate security response before restoring access.

### Step 2 — Trace status inside the IdP

At the request timestamp, determine:
1. Does the account exist and link to the right identity and tenant?
2. Is the account active, disabled, locked, or awaiting enrollment per policy?
3. Did credential verification run? What was the result?
4. Which MFA/conditional access steps were required; was any step skipped or denied?
5. If IdP succeeded, was the authentication result properly issued to the app/client?

**Never infer** an account should be re-enabled simply because the caller claims it's theirs. Check the HRIS/contractor source and effective Joiner–Mover–Leaver events.

### Step 3 — If IdP succeeded, inspect the application

Check whether the app received a valid callback/assertion, mapped the right target account ID, and completed provisioning. If authentication and account linking succeeded yet the app blocks the action, inspect **authorization policies, roles, groups, entitlements, or resource data**, rather than resetting credentials.

### Step 4 — Check availability and configuration changes

Correlate failure onset with:
- IdP or MFA provider outages, DNS/TLS/network errors.
- Signing certificate/secret rotation, federation metadata, or trust config changes.
- Redirect URI, issuer, audience, or SAML ACS endpoint updates.
- Conditional access, MFA policy, or group/claim mapping edits.
- Clock skew across involved components.
- SCIM/API provisioning errors, sync delays, or corrupted identity data.

Prioritize **fixing the exact root cause** or performing a controlled rollback of a broken config per change management. Never turn off signature checks, MFA, or risk policies just to restore access quickly.

### Step 5 — Restore and verify

After remediation:
1. Test with a test account or authorized user per policy, never using someone else's account.
2. Verify primary login and MFA/conditional access behave as designed.
3. Verify the app identifies the right account without granting unapproved entitlements.
4. If the issue involved a Leaver, confirm **denied requests stay denied**; never treat login success as the universal pass criterion.
5. Record root cause, changes applied, evidence, and confirmation timestamp; evaluate updating monitors/runbooks.

### Short decision tree

~~~mermaid
flowchart TD
    A["User reports sign-in failed"] --> B{"Matching IdP log exists?"}
    B -->|No| C["Check routing, client, network, browser/session"]
    B -->|Yes| D{"IdP denied AuthN?"}
    D -->|Yes| E{"Correct per policy and lifecycle?"}
    E -->|Yes| F["Keep denial; explain/support per procedure"]
    E -->|No or unclear| G["Investigate account, credential, MFA, policy, availability"]
    D -->|No, IdP succeeded| H{"App validated federation?"}
    H -->|No| I["Check OIDC/SAML trust, state, audience, clock"]
    H -->|Yes| J{"App account exists and links right?"}
    J -->|No| K["Check provisioning/SCIM/account mapping"]
    J -->|Yes| L["Investigate AuthZ, app, data, and session"]
~~~

This flowchart supports initial triage only: overlapping causes can share identical symptoms; verify with real event evidence before changing permissions or policies.

## 12. Security Response and AuthN Availability

### 12.1. Distinguishing attacks from operational errors

Some login failures are security signals, yet not every failure should be labeled an attack. Operations can analyze **frequency, account spread, device/network patterns, method, and behavioral shifts** per policy to classify events.

Helpful measures:
- Appropriate rate/retry limits to curb abuse while avoiding easily weaponized lockouts causing denial of service.
- Alerting on suspicious failure spikes and anomalous MFA push waves.
- Using phishing-resistant MFA and requiring step-up for sensitive actions where appropriate.
- Updating risk signals and investigating through authorized channels.
- Upon confirmed account compromise, execute containment, credential recovery, and session/token revocation per runbook.

Never surface exact abuse-detection internals on public UIs to the extent of leaking policies or enabling account enumeration.

### 12.2. Should you "fail open" if the IdP is unavailable?

**Failing open** (allowing access when verification fails) can put applications in a dangerous state. For sensitive privileges, never skip authentication or auto-grant access when the IdP fails to respond. Design must explicitly define **fail-safe behavior**, balancing risk and availability needs.

If emergency operations must continue, rely on a prepared **break-glass procedure**: protected credentials, narrow scope, essential permissions, monitoring, logging, accountable owner, and post-incident review. Break-glass never means letting arbitrary users skip MFA or accepting invalid-signature tokens.

Applications may allow certain valid sessions created prior to an outage to continue per session policy; that **differs** from permitting brand-new logins without verifying identity. Clearly assess cached-session risks and revocation limits when lifecycle state changes.

## 13. End-to-End Scenario: Three Different "Cannot Log In" Failures

**Context:** A company runs an HRIS, IAM/IGA, an SSO-capable IdP, and a Finance Portal receiving users via provisioning. On the same day, three "authentication failure" tickets arrive, yet their root causes differ.

| Person/Event | Symptom | Evidence | Classification | Handling |
| --- | --- | --- | --- | --- |
| **Lan — Joiner** | Logs into IdP fine, yet Finance Portal reports user not found. | IdP AuthN success; Portal provisioning connector failed, target account missing. | **Provisioning/account linking failure**, not bad credentials. | Fix connector, provision right account, read back, and verify approved roles. |
| **Minh — Mover** | Opens Finance Portal, yet cannot view old department's reports. | Login success; new RBAC/ABAC blocks old department data. | **Likely policy-correct AuthZ denial**. | Confirm new role and scope; do not restore old rights or reset MFA. |
| **Ha — Leaver** | Cannot log into IdP. | HRIS shows termination effective; IdP account disabled; policy requires deny. | **Expected authentication denial**. | Maintain denial; inspect remaining sessions/local tokens at target apps. |

### 13.1. Record and decision for Lan

~~~text
HRIS:           JOINER effective, identity active
IAM:            account target Finance Portal expected
IdP:            AuthN success, MFA completed
Provisioning:   SCIM/API task failed
Finance Portal: account not found
Decision:       fix provisioning, not reset password
Verification:   target account exists + approved role assigned
~~~

If support merely sees "sign-in failed" and resets Lan's password, they force unnecessary credential churn without fixing the root cause. Correlation across HRIS identity, IAM task, IdP event, and Portal account ID is essential.

### 13.2. Record and decision for Minh

~~~text
HRIS:         MOVER Operations -> Finance
IdP:          successful authentication
App account:  mapped correctly
Authorization:
  old department report -> DENY (not in approved scope)
  new department report -> ALLOW (approved)
Decision:     confirm role/ABAC policy and communicate access scope
Verification: old entitlement removed; new entitlement matches policy
~~~

If old access still worked due to stale app sessions/tokens/roles, that would be **residual access** needing investigation, even though the user experienced no authentication failure. Thus, AuthN success alone never guarantees lifecycle access correctness.

### 13.3. Record and decision for Ha

~~~text
HRIS:           LEAVER effective at defined cutoff
IAM:            disable and revoke workflow scheduled/executed
IdP:            account disabled -> AUTHN DENIED (expected)
App A:          local account also disabled -> VERIFIED
App B:          existing session still active -> REMEDIATION REQUIRED
Decision:       do not re-enable IdP; close App B access path
Verification:   all mandatory access paths blocked with evidence
~~~

Here, failed IdP login is a **positive signal**, yet insufficient to prove offboarding completed. Audits must track all mandatory access paths, including residual access inside target applications.

## 14. Operational Metrics and Quality Controls

| Metric | Reference Measurement | What to Avoid |
| --- | --- | --- |
| **Authentication attempt failure rate** | Failed AuthN attempts ÷ total attempts in defined scope/window. | Treating a high rate as always a product bug; automated/suspicious traffic skews the denominator. |
| **Unexpected legitimate-user failure rate** | Legitimate login flows failing unexpectedly ÷ observed legitimate flows. | Drawing firm conclusions without being able to separate real users from suspicious traffic. |
| **MFA completion rate** | Completed valid challenges ÷ required challenges in scope. | Lumping canceled or attack challenges into usability failures. |
| **Federation error rate** | SAML/OIDC validation or callback failures ÷ total federation flows in scope. | Mixing config bugs with user credential errors. |
| **IdP availability / latency** | Availability and latency of AuthN dependencies. | Overlooking per-tenant, per-region, or per-MFA-method outages. |
| **Provisioning-related sign-in incidents** | Login incidents caused by unprovisioned/mismapped accounts. | Resetting passwords to close tickets instead of fixing account mapping. |
| **Account recovery time** | Time from valid recovery request to secure verified restoration. | Optimizing speed by dropping identity proofing or MFA. |
| **Leaver access-block verification** | Share of mandatory access paths verified blocked on time. | Treating IdP AuthN failures as proof every app is blocked. |
| **Suspicious auth activity detection** | Suspicious events triaged and handled within risk SLAs. | Inferring attacks solely from raw failure counts. |

Metrics require explicit **event definitions, denominators, tenant/app scopes, and user/policy/dependency separation**. No single failure-rate threshold fits every environment; in particular, terminated users being denied is an intended outcome.

## 15. Common Design and Operational Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling every app entry failure "wrong password." | Wrong-layer investigation, ineffective fixes. | Separate AuthN, federation, provisioning, AuthZ, and availability. |
| Showing "this account exists" on failed login. | Creates enumeration risk. | Neutral responses to unauthenticated callers; keep internal reason codes. |
| Using employee number or email as an auth factor. | Guessable/public data treated as secret. | Use policy-compliant credentials and MFA; protect account mapping. |
| Suggesting turning off MFA to fix onboarding issues. | Opens account takeover paths. | Controlled and verified enrollment/recovery. |
| Dropping state/nonce/signature/audience checks to fix SSO. | Risks accepting forged/invalid responses/tokens. | Fix trust, redirect, clock, and validation configs. |
| Conflating token expired with permission denied. | Unnecessary login retries, wrong API handling. | Classify token validation vs. AuthZ per protocol/app. |
| Checking only IdP logs while ignoring app logs. | Misses account linking, local roles, or sessions. | Correlate IdP–app–connector via event/account IDs. |
| Resetting password when target user lacks SCIM provisioning. | Fails to fix "user not found" in app. | Read back target account and fix provisioning. |
| Reopening a Leaver account on unverified requests. | Violates revocation policy, creates residual access. | Verify status from authoritative source and rehire workflow. |
| Lockout too easily triggered by outsiders. | Legitimate users suffer DoS. | Design balanced rate limiting/risk controls and monitoring. |
| Logging full tokens, passwords, or OTPs in debug logs. | Credential exposure. | Use reason codes, correlation IDs, safe references, and retention. |
| Assuming IdP disabled ends all app sessions. | Old local accounts/sessions/tokens keep working. | Deprovision and verify access paths at targets. |
| Lacking owners for federation/SCIM failures. | Prolonged outages, users seek workarounds. | Assign owners, incidents/tickets, post-fix verification. |

## 16. Practice Checklist

### 16.1. Checklist when investigating an authentication failure

- [ ] Identify app, tenant, timestamp, and correlation ID; never collect secret credentials or tokens.
- [ ] Classify failure under **account lookup, credential, MFA, risk policy, federation, token, provisioning, AuthZ, or dependency**.
- [ ] Verify identity/account binding and HR status at authoritative sources, including JML effective dates.
- [ ] Distinguish **policy-compliant AuthN failure** from incidents blocking legitimate users.
- [ ] If SSO: inspect IdP events, metadata/trust, issuer, audience, redirect/callback, and time.
- [ ] If IdP succeeded: read back target app account, SCIM/API/JIT mapping, and RBAC/ABAC permissions.
- [ ] If MFA-related: check enrollment, method type, and ensure recovery does not weaken policy.
- [ ] If token/session-related: separate expired/revoked/invalid/insufficient scope and still-active permissions.
- [ ] If attack suspected: preserve evidence, classify risk, and contain per runbook.
- [ ] Fix exact root cause without disabling validation or MFA to bypass.
- [ ] Verify fix with legitimate flows; confirm Leavers or ineligible requests remain denied.
- [ ] Document owner, cause, actions, audit evidence, outcome, and needed improvements.

### 16.2. Scenario exercises

**Scenario A — OIDC callback failed:** IdP logs authentication success yet the app errors after redirect. List differences between credential errors and **state/nonce/redirect URI/token validation** errors, plus how to troubleshoot without disabling protections.

**Scenario B — Mover lacks permissions:** An employee transfers to a new department; IdP login still works yet the API returns 403. Identify roles of HRIS, IAM desired access, SCIM/account mapping, and application authorization; explain why resetting the password will not help.

**Scenario C — Suspicious MFA pushes:** A user receives multiple uninitiated authentication prompts. Propose how to deny, report, rate-limit abuse, inspect the account, and support safe recovery rather than accepting a push to silence notifications.

**Scenario D — Leaver still uses an API key:** The IdP account was disabled yet an app still accepts a personal access token. Classify outcomes at the IdP and API, identify residual access paths, and specify evidence required before closing offboarding.

**Scenario E — Widespread outage:** After rotating a SAML signing certificate, multiple apps report login failed while passwords and MFA still pass at the IdP. Identify symptoms isolating the issue, how to inspect SP trust/metadata, and what **must never be disabled** for a quick fix.

**Key takeaway:** **Authentication failure is an outcome that must be classified at the right layer**, not a single root cause. In the IAM lifecycle, access denial can represent **policy-compliant enforcement** (such as Leaver), **user or MFA errors**, **IdP/SSO incidents**, **missing post-provisioning accounts**, or **application authorization denials**. Correlate evidence across JML sources, IdP, applications, and provisioning systems; keep error messages safe, verify recovery, never skip security checks, and confirm **legitimate access is restored while ungrounded access remains blocked**.
