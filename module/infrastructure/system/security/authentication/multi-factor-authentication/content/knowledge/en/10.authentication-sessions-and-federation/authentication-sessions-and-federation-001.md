# Step-Up Authentication, Lifetimes, and Device Remembering

A user completes MFA at 08:00 to sign in. At 14:00, they are still using a valid session and want to change their recovery key. Should the service allow it immediately because they have "passed MFA," or require reauthentication? If the browser is marked **"Remember this device,"** can the system skip all future MFA prompts? And if the sign-in was performed at an Identity Provider (IdP), how does the relying application know when the most recent MFA event occurred?

These questions belong to **managing authentication level and freshness across the session lifecycle**. An active session does not mean its MFA evidence is fresh enough for every action. A recognized device likewise does not inherently prove that the current user is the account owner.

This lesson belongs to the **Authentication Sessions and Identity Federation** chapter of the `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` module, aimed at understanding the nature of multi-factor authentication and related factors. The content focuses on **general security**, independent of programming languages, frameworks, or vendors.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish between an **active session**, **recent authentication**, **step-up authentication**, and a **remembered device**.
2. Design reauthentication policies based on **assurance level, authentication time, action type, and risk signals**.
3. Explain and properly apply **idle timeout, absolute timeout, access-token lifetime, MFA freshness window, and remembered-device lifetime**.
4. Identify the responsibilities of an **IdP** and a **Relying Party (RP)** during federated login via OIDC/SSO.
5. Recognize the risks of remembering a browser or trusting a previously used device.
6. Build relying-side checks, revocation, testing, and incident response procedures for these policies.

## 1. Four Distinct States That Must Be Managed Separately

| State | Question it answers | What it does not automatically guarantee |
| --- | --- | --- |
| **Active login session** | Is the application currently accepting the issued session credential? | That MFA is still fresh enough or strong enough for the current action |
| **Authentication freshness** | How recently did an authentication meeting the required level occur? | That the user is authorized for the action or that the device is uncompromised |
| **Authentication assurance level** | Which methods/factors were actually verified, under which policy? | That the evidence can be used for all actions and resources |
| **Remembered device/browser** | Has the service recorded a client previously trusted under some rule? | That the user is definitely the account owner or that this is an independent possession authenticator |

For example: a browser holds a valid session cookie for 8 hours, while changing MFA requires **a sufficiently strong reauthentication that occurred recently**. After 6 hours, the user can still view the dashboard but cannot yet change security factors.

**Do not represent all states with a single `mfa_passed=true` flag lacking timestamp, method, scope, and trust source.** That flag cannot answer which authentication occurred, which action it applies to, or when re-verification is needed.

### Terminology

- **Reauthentication:** re-verifying authentication evidence while a session already exists, such as requiring the user to use their passkey again.
- **Step-up authentication:** elevating the assurance level of the session or of an access decision when the current action requires a stronger level than currently held.
- **Fresh authentication:** authentication that is sufficiently recent in time per policy, without necessarily changing the factor type.
- **Remembered device/browser:** a client-recognition state used to adjust user experience or risk; not equivalent to a new FIDO2 credential.

Step-up and reauthentication can happen at the same time, but they are **not synonyms**. For example, signing in with a single factor and then using a security key is *step-up*; having signed in with a security key but needing to use the key again hours later to change factors is *reauthentication* to satisfy freshness requirements.

## 2. Why MFA at Sign-In Is Not Enough for Every Operation

In a typical application:

1. The user authenticates successfully, possibly with multiple factors.
2. The application issues a session cookie/token.
3. Subsequent requests use the issued session without repeating MFA on every page.
4. When privileges or risk change, the service may require additional authentication.

```mermaid
flowchart TD
    A["User opens application"] --> B["Sign in and MFA per policy"]
    B --> C["Create app session, record auth level and time"]
    C --> D["Operation requested"]
    D --> E{"Session valid and authorized?"}
    E -->|No| F["Deny / require sign-in"]
    E -->|Yes| G{"Level + freshness sufficient for action?"}
    G -->|Yes| H["Allow after authorization check"]
    G -->|No| I["Step-up or reauthentication"]
    I --> J{"New evidence meets policy?"}
    J -->|No| K["Deny, keep prior privilege level if appropriate"]
    J -->|Yes| L["Update protected authentication context"]
    L --> G
```

Examples of actions that typically require reauthentication consideration:

- Changing password, recovery email, passkey, or MFA methods.
- Creating privileged tokens/API keys, changing permission groups, or elevating administrative roles.
- Exporting sensitive data, changing beneficiaries, or executing high-risk transactions.
- Disabling security alerts, changing account settings, or closing other sessions.

**Reauthentication does not replace authorization.** Someone who proves very strongly that they are the account owner is still not permitted to perform an action that the account has no permission for.

## 3. Designing Action-Based Step-Up Policies

A practical policy should define at least four decision elements:

| Component | Example question |
| --- | --- |
| **Resource/action** | Viewing a profile or creating an admin account? |
| **Assurance level** | Is standard MFA enough or is phishing-resistant required? |
| **Freshness** | How long ago was an authentication at this level performed? |
| **Risk context** | Unfamiliar device, suspicious session, recent privilege change, or recovery request? |

A policy might look like:

| Action | Illustrative requirement | When not met |
| --- | --- | --- |
| View regular page | Valid session, appropriate permissions | Require sign-in if session expired |
| View sensitive data | Session at sufficient level, authentication not too old | Require reauthentication |
| Add/remove MFA | Fresh enough and strong enough authentication; check permission to modify factors | Step-up, then re-verify the target being modified |
| Create privileged API key | Phishing-resistant method and appropriate admin permissions | Deny if no qualifying method is available |
| Approve money transfer | Fresh authentication, transaction check, and possibly confirmation of exact parameters | Do not reuse approval for another transaction |

This table is a **mental model**, not a universal standard applicable identically to every application. For systems governed by regulations or industry requirements, thresholds and methods must be checked against applicable standards in force.

### Freshness Must Be Tied to the Assurance Level

Someone who recently completed TOTP does not inherently meet a **phishing-resistant** requirement. A passkey used many hours ago may be sufficient in method but not fresh enough for the current operation.

Evaluation should follow this logic:

```text
Is the session valid?
    Is the user authorized for the action?
        Does the authentication level meet the requirement?
            Is the authentication at that level still fresh enough?
                Do risk conditions permit?
                    -> Accept
                Otherwise -> Additional check/deny
            Otherwise -> Reauthenticate at the required level
        Otherwise -> Step-up with a qualifying method
```

Do not mark a session as "strong MFA achieved" just because there is a new OTP response if the new authentication does not actually satisfy the properties the action demands.

## 4. Different Types of Lifetimes

An application can have **multiple security clocks**, each answering its own question.

| Lifetime | When does it start? | What happens on expiry? |
| --- | --- | --- |
| **Idle timeout** | Last server-accepted activity per policy | Session ends after prolonged inactivity |
| **Absolute session timeout** | Session creation/establishment time or policy-defined anchor | Session cannot be extended indefinitely solely by continuous requests |
| **Authentication freshness window** | Time of successful authentication at the **required level** | Sensitive operations require reauthentication even while the session remains valid |
| **Step-up challenge expiry** | Time a specific challenge was issued | Old challenges cannot be used to complete step-up |
| **Access-token lifetime** | Time the token was issued | Expired tokens must be rejected; there may be a flow to issue a new token |
| **Refresh-token/session lifetime** | Associated session or token family state | Cannot request further privileges once the token/session is revoked/expired |
| **Remembered-device lifetime** | Time the remembered state was established | No longer exempted from/reduced in challenges per policy |

**A cookie remaining in the browser does not mean the session is still valid on the server.** Similarly, a valid access token does not mean the user completed MFA recently enough. If a refresh token is used to issue a new access token, the access token's issuance time is **not** the time the user just reauthenticated.

### Timeline Example

```text
08:00  Sign in and complete MFA
09:30  View dashboard
13:00  Session still active per policy
13:01  Request to change recovery method
13:01  Check freshness for recovery change -> not fresh enough
13:02  Require reauthentication using a method meeting the required level
13:03  Reauthentication succeeds, update timestamp for reaching that level
13:04  Execute the exact approved change
```

This is a **relative timing example**, not a mandatory threshold. Organizations must decide lifetimes based on risk, usability, and applicable standards. Simply **clicking "Continue" or reloading a page must not refresh `auth_time`** without actual authentication.

### Idle Timeout vs. Absolute Timeout

With idle timeout, valid activity can update the last-activity timestamp. With absolute timeout, the session has a total duration limit even if the user continuously uses it. These two mechanisms complement each other:

- **Idle timeout** alone can allow a session to stay active for a very long time if requests are sent continuously.
- **Absolute timeout** alone can keep an abandoned session on a shared machine active for a long time until the absolute limit.
- A session cookie that only persists for the browser session does not replace verifier-side timeout enforcement.

**Avoid letting automated polling or background requests extend a session indefinitely by accident.** Clearly define which activities count as valid user interaction for the idle policy.

## 5. Session Lifecycle During Reauthentication

After a step-up succeeds, the application must decide **where the result applies**:

1. Allow only **one specific action**, then consume the result.
2. Elevate the trust level of the **current session** for a defined duration.
3. Create a **new session** or rotate the session identifier when authentication/privilege state changes.

| Application approach | Best suited for | Critical controls |
| --- | --- | --- |
| One-action approval | Removing MFA, changing recovery info, highly sensitive operations | Bind to action, target, and session; single-use consumption |
| Freshness window | A sequence of actions with the same risk level | Assurance level, timestamp, permission scope, and time limit |
| Session elevation | Dedicated admin area | Prevent session fixation, elevation time limit, audit, and de-elevation |

If only `step_up_ok=true` is stored without account, session, action, or timestamp, a valid response could be applied to **another request**. Step-up authentication must be bound to the exact original context.

### Trusted-Side Checks

- The original session belongs to the right account and has not been revoked.
- The step-up challenge belongs to the right session, purpose, target, and expiry window.
- The authenticator used is registered to the account, still active, and meets the required method.
- The evidence is valid and **consumed once** when required by policy/protocol.
- The authentication timestamp is recorded by a trusted component; never taken from the client.
- Permission to perform the action is checked **again after step-up**, because permissions can change while waiting.
- Tokens/sessions are issued or upgraded per policy; do not assume the result automatically propagates to all federated applications.

## 6. What Is a Remembered Device?

When a user selects **"Remember this device,"** the service may store a marker to recognize that a browser/client previously completed a trusted sign-in flow for a period of time. If policy permits, subsequent sign-ins may prompt for MFA less frequently.

**This is usually a decision to reduce challenge prompts based on client trust state, not inherently an independent possession factor.** A browser-remembering cookie does not inherently possess the properties of a FIDO2 security key.

### Distinguishing Easily Confused Terms

| Concept | What it actually is | What must not be inferred |
| --- | --- | --- |
| **Remember this browser/device** | A stored/checked trust marker with an expiration | That the account owner has been re-verified right now |
| **Managed/compliant device** | A device meeting organizational management policy | That all MFA factors have been executed |
| **Registered authenticator** | An authenticator with a credential bound to the account | That the current client is automatically safe or the account is uncompromised |
| **Passkey on device** | A cryptographic credential used by an authenticator | Identical to a freely copyable remembering cookie |
| **Browser session** | Granted application access state | Identical to the remembered-device lifetime |

### Should Remembering a Client Skip MFA Completely?

Not by default. Depending on policy, a remembered device can:

- Reduce MFA prompt frequency during ordinary low-risk sign-ins.
- Retain MFA requirements for privileged accounts or sensitive operations.
- Require step-up when anomalous signals appear or authentication freshness is insufficient.
- Be invalidated when the device is lost, account compromise is suspected, MFA factors change, or the remembering period expires.

For policies requiring **phishing-resistant authentication**, a remembered-browser cookie alone **does not prove** that a new phishing-resistant authentication occurred.

## 7. Designing a Safer Device-Remembering Mechanism

A remembering marker should have a **separate lifecycle** from the login session.

### Issuing a Remembering Marker

1. The user completes authentication strong enough for **registering a trusted client**.
2. The service checks whether remembering is permitted for the account, device type, and current risk.
3. The service generates an **unguessable random token** or equivalently protected evidence, linked to the account and client registration.
4. The token is stored appropriately for the platform; on the web, a cookie with `Secure`, `HttpOnly`, `SameSite`, and restricted host/path scope where appropriate.
5. The server keeps a record/securely derived identifier along with **expiration, revocation status, registration source, and purpose**.
6. Allow users to view and revoke remembered client registrations; notify on risky changes.

**Do not use IP address, User-Agent, or easily copied fingerprint attributes as sole proof of possession.** IPs change normally; User-Agents can be spoofed; fingerprinting also raises privacy concerns and does not qualify as a cryptographic authenticator.

### Illustrative Cookie Example

```http
Set-Cookie: __Host-remember_client=<unguessable-random-token>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=<policy-defined-seconds>
```

This is **illustrative syntax**—do not use the bracketed placeholder as a real token. The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` attribute on supporting browsers. `Max-Age` only restricts the client side; **the server must still enforce expiration and revocation**.

### Server-Side Record

```yaml
# Illustrative data contract, NOT a ready-to-deploy configuration
record_id: remembered-42
account_id: account-A
client_label: laptop-ca-nhan
credential_reference: opaque-token-verifier
created_after_authentication: validated-server-event
created_at: server-time
expires_at: policy-time
revoked_at: null
allowed_use: reduce_mfa_prompt_for_low_risk_login
privileged_step_up_exemption: false
```

The values are symbolic, not real tokens. **Do not store plaintext tokens in logs, and do not put tokens in URLs.** The server may store a securely derived value to verify the client token per architecture; guessing, replay, and data exposure must be prevented.

### When Must Remembered State Be Rejected?

- The record is expired, revoked, or no longer matches the account.
- The client fails to present valid remembering evidence.
- The account changed its password/factors, experienced an incident, or had a device reported lost per policy.
- The session or device exhibits high-risk signals exceeding the threshold allowed for challenge exemption.
- The current action requires an assurance level or freshness that device remembering **cannot substitute for**.
- The organization disables the remembering policy for specific account groups or applications.

**Client re-recognition is not sign-in.** Remembering evidence must only be used for its **designed purpose**; never turn it into an access token or evidence capable of changing MFA factors.

## 8. Threats of Over-Trusting Devices

| Scenario | Why is it dangerous? | Appropriate controls |
| --- | --- | --- |
| Remembered cookie is copied | A copy can let another client receive the same trust level if it is a bearer token | Protect cookies, limit lifetime, revoke, consider appropriate client-bound evidence |
| Remembered device is stolen | Anyone possessing the device can benefit from fewer MFA prompts | Lock device, revoke records and sessions, reauthenticate when risk rises |
| Shared computer is remembered | The next user may face reduced authentication requirements | Discourage on public devices, restrict per policy |
| Browser infected with malware/extension | Can abuse sessions, cookies, or the legitimate client itself | Endpoint protection, extension permissions, and revocation |
| Remembering has no expiration date | An old decision creates a permanent exemption | Server-side TTL, reauthentication reminders, and review |
| Relying on IP/UA as "the device" | Easily changed, shared, or spoofed; not cryptographic possession | Use only as risk signals, never as sole authenticator |
| Accepting remembering to remove MFA | Turns a convenience exception into a policy bypass | Check freshness, method, and separate purpose |
| Not bound to account | Account A's trust marker can affect account B | Explicit account/tenant binding |
| Not revoking after an incident | Previously trusted client keeps bypassing challenges | Manage records, devices, sessions, and recovery consistently per policy |

A system can use **sender-constrained tokens or hardware key protection** to strengthen client binding, though not all browsers/architectures support them equally. Even when keys cannot be extracted, malware running inside a legitimate client can still **perform actions through that client**. Therefore, device binding does not replace session management and anomaly detection.

## 9. Federated Login: IdP and Relying Application Have Separate Sessions

In **federation/SSO**, a user can authenticate at an **Identity Provider (IdP)** and then use a **Relying Party (RP)/application**. The two parties do not necessarily share a single session cookie or the same session lifetime.

```mermaid
sequenceDiagram
    participant U as User
    participant RP as Application (RP)
    participant IDP as Identity Provider
    U->>RP: Open application
    RP->>IDP: Request authentication (level/freshness when needed)
    IDP->>U: Sign-in/MFA per policy
    U->>IDP: Complete authentication
    IDP-->>RP: Protected federated result
    RP->>RP: Verify token/claims and create RP session
    U->>RP: View resources using app session
    U->>RP: Request sensitive operation
    RP->>RP: Check permissions, level, freshness, and state
    RP->>IDP: Request step-up/reauth if needed
    IDP-->>RP: Post-auth result meeting or not meeting policy
    RP->>RP: Re-verify before executing operation
```

**The IdP verifies authentication evidence; the RP must still decide authorization, freshness, target, and action scope.** An RP cannot conclude "the IdP still has a session, so MFA was just performed."

### Two Separate Lifecycles

| Part | Who manages it? | Notes |
| --- | --- | --- |
| Login session at IdP | IdP | Can enable SSO without asking for a password at every RP |
| RP application session | RP/application | Can continue after the IdP session changes if there is no logout sync mechanism |
| MFA event and assurance level | IdP or actual verifier; RP verifies the result | RP must understand and trust claim semantics |
| Remembered device at IdP | IdP | Does not inherently prove the RP received fresh enough MFA |
| Remembered browser at RP | RP | Does not inherently replace authentication that did or did not occur at the IdP |
| Revocation and federated logout | Coordinated IdP/RP mechanism per protocol | Must not assume logging out on one side instantly terminates all sessions on the other |

When designing reauthentication requirements, you must answer **which system can require the user to redo MFA**, who issues the result, and how the RP verifies success.

## 10. OIDC: `auth_time`, `acr`, `amr`, `max_age`, and `prompt`

In OpenID Connect, several parameters/claims commonly relate to authentication level and freshness:

| Field | Common role | Caution needed |
| --- | --- | --- |
| **`auth_time`** | Time the End-User was authenticated at the OP/IdP per OIDC | Not synonymous with when an access token was just issued; verify token and provider semantics |
| **`acr`** | Authentication Context Class Reference: authentication context/class | An ACR string only has meaning when IdP and RP agree on policy/assurance level |
| **`amr`** | Authentication Methods References: reported authentication methods | Does not inherently prove required level was met without agreement and verification |
| **`max_age`** | Maximum allowable time since authentication in an OIDC request | Must request and check `auth_time` per flow; do not assume "a redirect occurred means MFA just ran" |
| **`prompt=login`** | Requests the OP to force user reauthentication per OIDC semantics | Does not inherently mandate a phishing-resistant method |
| **`acr_values`** | ACR values the RP wants the OP to consider/apply per contract | Sending the parameter does not guarantee the required level was met; check result and IdP policy |

In OIDC, `max_age=0` is a way to request immediate user reauthentication per the parameter's semantics. However, **reauthentication is not necessarily stronger MFA**: if the RP needs a phishing-resistant level, it must request and confirm that level under its agreement with the IdP.

Conceptual request example:

```text
response_type=code
scope=openid
state=<random-transaction-state>
nonce=<nonce-when-applicable>
code_challenge=<pkce-challenge>
code_challenge_method=S256
max_age=<policy-freshness-seconds>
acr_values=<agreed-high-assurance-class>
```

This is an **illustrative list**, not a runnable URL/configuration. An actual authorization request needs client ID, redirect URI, PKCE rules, and remaining protocol fields. `state`, OIDC nonce, and PKCE solve **different** security properties—they are not three names for the same MFA mechanism.

### What Must the RP Do After the IdP Returns a Result?

1. Verify the federated flow (e.g., `state` of the exact transaction, PKCE, and applicable OIDC conditions).
2. Validate the ID token and required fields: signature/issuer, audience, expiration, nonce when applicable, and protocol conditions.
3. Match the actually authenticated subject/account with the pending session and action; never automatically grant access to a client-specified account.
4. Check the **actual `auth_time`** against the freshness requirement; do not substitute `iat` or the time the RP received the token.
5. Check `acr`/`amr` **per the IdP–RP contract**; do not arbitrarily assume a string equals FIDO2.
6. Proceed to check authorization and action requirements, then elevate the session state **with the proper scope**.

**Do not trust self-asserted JSON claims sent by the browser.** Authentication level and timestamp must come from a verified result issued by the responsible party.

### If the IdP Does Not Provide the Required Level/Freshness

The RP **must not declare step-up successful on its own**. Appropriate options include:

- Configuring the IdP integration to be able to request and report the right authentication level.
- Using an additional authentication process verified securely by the RP.
- Restricting operation permissions until requirements are met.
- If policy allows, handling through a time-bound, separately audited exception mechanism.

Do not infer freshness just because the user saw the IdP page: the IdP may have reused an existing session or the client may merely have performed a redirect.

## 11. Risk Context and Adaptive Authentication

A **risk-based/adaptive authentication** policy may require step-up when:

- A new, never-before-remembered device or browser appears.
- Anomalous login signals occur regarding location, device, or behavior.
- The user initiates a sensitive action or receives new privileges.
- There was a recent change to MFA methods, recovery email, or devices.
- A session or token shows signs of being copied/abused.

These signals help adjust **the decision of whether an extra challenge is needed**; they do not themselves prove a new authentication factor.

### Do Not Use IP and Fingerprint as Immutable Proof

IPs can change on mobile networks, VPNs, or NAT. User-Agent and many device attributes can collide or be spoofed. A rule saying "IP changed = attacker" causes false alarms; a rule saying "same IP = previous user" misses many risks.

A better approach is combining signals with policy, allowing risk-appropriate additional verification and accessible fallback methods.

## 12. Fresh Authentication and Approved Actions: Preventing Privilege Expansion

Suppose a user reauthenticates to **change recovery email from X to Y**. A step-up result that only records "MFA just succeeded" could be misused to **remove a security key** or change the email to **Z** if the backend does not verify purpose.

```mermaid
flowchart LR
    A["Sensitive action requested"] --> B["Server stores account, session, action, target, required level"]
    B --> C["Issue step-up challenge"]
    C --> D["User authenticates with proper method"]
    D --> E{"Proof + context + expiry valid?"}
    E -->|No| F["Deny"]
    E -->|Yes| G["Consume result per scope"]
    G --> H{"Authorization and action still match?"}
    H -->|Yes| I["Execute action once"]
    H -->|No| F
```

If authentication is **action-bound**, it must be tied to a specific target/action and protected against reuse. If policy accepts a **freshness window**, it must specify which actions are covered, for how long, and re-verify permissions on every use.

**Do not assume WebAuthn signed the exact transaction contents** merely because an assertion signed a challenge: if amount/recipient confirmation is required, the application must design **transaction data binding and trusted confirmation UI** using the corresponding mechanism.

## 13. Revocation and Events Requiring Trust Downgrade

A system must define when existing privileges must be reduced or removed:

| Event | What to consider |
| --- | --- |
| User logs out | End RP session; check whether IdP or other apps require logout per policy |
| Session hits idle/absolute TTL | Reject requests relying on the old session |
| Password or MFA factor changed | Consider invalidating/limiting remembered-device markers, sessions, refresh tokens, and step-up grants |
| Device reported lost | Revoke credentials/trust records and related sessions per risk |
| Token/session compromise detected | Revoke tokens/sessions; address leak source and monitor |
| Admin role revoked | Prevent an old step-up session from continuing to exercise removed privileges |
| MFA exception expired | Stop granting new privileges via the exception; handle tokens/sessions issued during the exception |
| Account offboarded/locked | Block access at RP/API, not just prevent new logins at the IdP |

**Revoking an authentication credential, revoking a remembered-device marker, and revoking a session/token are three distinct operations.** Clear handling scope is needed, because deleting an item in the UI does not inherently prove federated sessions are invalidated.

### Revocation in Distributed Systems

With multiple verification nodes, caches, SSO apps, or self-contained access tokens, a revocation event may **not be immediately visible everywhere** if the architecture lacks appropriate state checks. Testing should include:

- Are post-revocation requests still accepted due to stale cache?
- Do other RP applications with separate sessions still work?
- Can a revoked refresh token still be used to obtain new access tokens?
- Do issued access tokens remain valid until TTL expiry or is there an early revocation mechanism per policy?

Do not claim "logout all devices" is achieved if only cookies in one browser were cleared.

## 14. Comprehensive Policy Example

An organization might use a product-agnostic specification:

```yaml
# Illustrative policy, not a specific IdP configuration
session_and_authentication_policy:
  default_session:
    idle_timeout: organization_defined
    absolute_timeout: organization_defined
    server_side_enforcement: true

  sensitive_operations:
    - operation: change_mfa
      require_recent_authentication: true
      required_method: phishing_resistant
      approval_scope: one_action
    - operation: create_privileged_credential
      require_recent_authentication: true
      required_method: phishing_resistant
      approval_scope: one_action

  remember_client:
    opt_in: true
    allow_for_privileged_accounts: false
    expires_at: organization_defined
    revocable: true
    permitted_effect: reduce_low_risk_login_prompts
    never_satisfies_privileged_step_up: true

  federation:
    check_verified_auth_time: true
    require_agreed_acr_when_needed: true
    validate_oidc_transaction_and_tokens: true
    review_idp_and_rp_sessions_separately: true

  incidents:
    revoke_affected_sessions: true
    revoke_affected_remembered_clients: true
    review_factor_registrations: true
```

`organization_defined` means the organization must design and approve concrete thresholds. The template only shows **the decisions that must exist**—it does not prove they are enforced or meet any assurance standard.

### Translating the Template into Verification Requirements

```text
Upon receiving a request:
  1. Check session/token is valid and belongs to the right account.
  2. Check authorization for the resource/action.
  3. Determine the authentication level and freshness demanded by the action.
  4. Trust only authentication results from a verified verifier/IdP.
  5. If not met: require step-up or deny.
  6. If met: re-check scope, revocation status, action/target.
  7. Write minimal audit logs without logging OTP codes or raw tokens.
```

Checks must take place on the **backend/API protecting the resource**, not merely by hiding buttons in the UI. If the UI requires MFA but the API allows creating an API key with an old session, the policy has been bypassed.

## 15. Three Analysis Scenarios

### Scenario A — Morning Sign-In, Afternoon MFA Change

A user signed in with a passkey at 08:00. At 15:00, the session has not expired, and the user wants to add another security key.

**Proper handling:** check the **freshness requirement for registering a new factor**. If not met, require reauthentication using a qualifying method. Bind the result to the **exact account, session, and key-addition operation**. Do not let someone holding an old cookie register a new authenticator.

### Scenario B — Remembered Browser on a Shared Computer

A user checks "Remember this device" on a counter-desk computer. The next person opens the browser and sees the service does not prompt for MFA as usual.

**Risk:** the remembering token is **evidence that a client was previously trusted**, not proof that the person currently sitting at the machine is the account owner. On shared devices, remembering should be restricted/disallowed, appropriate login/reauth required, and viewing and revoking remembered clients provided.

### Scenario C — IdP Just Issued a Token, but MFA Is Old

An application requests step-up; the IdP uses an existing SSO session to issue a new token. The token's `iat` is current, but the authentication per `auth_time` happened hours earlier and fails the freshness threshold required by the RP.

**Conclusion:** a new token **does not inherently prove fresh authentication**. The RP must use verified claims and corresponding parameters (`max_age`, agreed `acr` where applicable), and deny the operation if unmet. Do not elevate privileges based solely on token issuance time.

## 16. Testing Timelines and Remembering

Tests should be run using **authorized test accounts and devices**, combined with controlled test clocks/conditions. There is no need to obtain real users' tokens for testing.

| Scenario | Expected result |
| --- | --- |
| Session alive but freshness expired | Only sensitive operations require reauthentication per policy |
| Session exceeds idle timeout | Requests using the old session are rejected |
| Session exceeds absolute timeout despite continuous activity | Cannot continue indefinitely |
| Refresh access token without reauthenticating | `auth_time`/MFA level is not falsely refreshed |
| Step-up with an insufficiently strong method | Does not pass the privileged action gate |
| One step-up proof used for two different actions | Cannot be expanded beyond designed scope |
| Browser marker expired | No longer exempts/reduces prompts per the old record |
| Account A's browser marker sent in account B's request | Trust state is not applied to B |
| Device reported lost | Related markers/credentials/sessions are handled per risk scope |
| RP logged out while IdP session remains | System behaves per SSO policy; does not claim ecosystem-wide logout |
| IdP logged out while RP has separate session | RP honors logout/revocation coordination requirements |
| OIDC `max_age` not met per `auth_time` | RP disallows actions requiring freshness |
| `acr`/`amr` missing or violates agreement | Does not automatically infer strong MFA |
| UI blocks action, but API is called directly | API still enforces authorization and step-up |
| Remembered-device record revoked | Subsequent logins receive no exemption from the revoked marker |
| Two concurrent step-up requests | Cannot reuse the same single-use approval/challenge beyond limits |
| MFA changed while another session is active | Sessions and trust markers are handled per factor-change policy |

### Two Frequently Missed Testing Pitfalls

**Background requests refreshing idle timeout.** An abandoned browser tab still polling can keep a session alive indefinitely. Tests must define which request types count as genuine activity.

**Revocation after a policy update.** If the remembered-device lifetime is shortened without enforcing it at the verifier, old tokens might remain accepted past the new limit. Test existing records, not just newly issued ones.

## 17. Monitoring and Incident Response

### Events to Log

- Timestamps and outcomes of initial authentication, step-up, and reauthentication.
- Verified assurance level/method, **without storing OTP codes, private keys, or raw tokens**.
- Reason step-up was required: sensitive action, insufficient level, expired freshness, or risk signal.
- Issuance, use, expiry, and revocation of remembered-client records.
- Events for MFA changes, recovery email changes, API key creation, or session removal.
- IdP/RP anomalies: missing `auth_time`, unmet ACR level, out-of-sync logout/revocation.

### If Remembered State or Session Compromise Is Suspected

1. Identify the account, related clients/sessions, and actions performed.
2. Revoke suspicious remembering markers **and** at-risk sessions/tokens; do not merely clear cookies on one browser.
3. Inspect newly added MFA methods, recently granted permissions, recovery settings, and API keys.
4. Investigate the exposure vector: compromised device, extension, XSS, cookies/tokens in logs, or inadequately controlled user support.
5. Require re-login with an adequately assured method **after** addressing the risk source.
6. Review step-up/freshness policies and active exceptions; verify auditing and notifications per procedure.

Do not simply change the password and conclude everything is safe if sessions, refresh tokens, or remembering records remain valid.

## 18. Common Misconceptions

| Incorrect or incomplete statement | Correct understanding |
| --- | --- |
| "An active session means MFA is still fresh enough" | Session lifetime and authentication freshness are distinct |
| "MFA is always required on every single request" | Secure sessions can be used, applying step-up when level/freshness is unmet |
| "Passing any MFA method is enough for administration" | Required level may demand phishing-resistant methods |
| "Remembering a device is an independent possession factor" | A trust marker does not inherently carry cryptographic authenticator assurances |
| "Remembering a device skips MFA forever" | It must have scope, expiration, revocation conditions, and risk policy |
| "Same IP and User-Agent means it is definitely the old device" | They are weak signals that can be spoofed or changed |
| "MFA used this morning lets you remove MFA tonight" | Factor-change operations may require fresher reauthentication |
| "A new OIDC token means the IdP just reauthenticated" | Token issue time differs from `auth_time` |
| "Having `amr` guarantees phishing-resistant" | Requires agreed semantics and verification of actual level/properties |
| "`prompt=login` automatically guarantees FIDO2" | It can request reauthentication but does not specify a phishing-resistant method |
| "RP and IdP share a single unified session" | Session lifecycles and logouts can be independent |
| "Changing password deletes all remembered devices" | Only true if the system is designed and executed to revoke them accordingly |
| "Enabling `HttpOnly` prevents all cookie reuse" | It restricts JavaScript from reading cookies, not endpoint compromise or session abuse |
| "Step-up succeeded means every action is approved" | Must be restricted by scope, action, target, and actual permissions |

## 19. Scenario Exercises

**Question 1 — Valid session.** A user passed MFA at 08:00; the session is still alive at 16:00, but changing MFA requires fresh enough evidence. Can the change be allowed immediately?

**Suggested answer:** Do not rely on the session alone. Check required freshness and method; if unmet, reauthenticate at the right level.

**Question 2 — New token.** The IdP returns a newly issued ID token with a current `iat` but an old `auth_time`. The RP requires authentication within a recent window. Which timestamp should be used?

**Suggested answer:** Use the verified `auth_time` per the OIDC contract; do not treat `iat` as a just-occurred MFA event.

**Question 3 — Remembered browser.** A browser was remembered several days ago, and the user wants to create a high-privilege API key. Does the remembering cookie satisfy step-up?

**Suggested answer:** Not automatically. Only use the marker within its permitted scope; privileged operations must meet required assurance/freshness and separate authorization.

**Question 4 — Public computer.** A user checks "remember" on a shared device. What should policy do?

**Suggested answer:** Restrict or disable remembering on public devices, clearly warn of risks, and let users revoke remembered clients.

**Question 5 — Idle vs. absolute.** A tab polls continuously so it never hits the idle timeout; the session lasts for days. Which control is missing?

**Suggested answer:** An absolute timeout is needed, along with defining which activities count as valid interaction; do not treat background polling as user presence by default.

**Question 6 — From TOTP to FIDO2.** A session authenticated with TOTP very recently; an admin operation demands phishing-resistant. Is the requirement met?

**Suggested answer:** Not yet. Step-up using a method with phishing-resistant properties per policy is required.

**Question 7 — SSO.** A user logs out at the IdP but can still open an application that issued its own cookie. Is this necessarily an MFA bug?

**Suggested answer:** Not necessarily; this is RP/IdP session management and single-logout policy. Check federation requirements and actual revocation.

**Question 8 — Another account's marker.** A browser holds a remembering cookie for account A, but the login request targets account B. Can MFA be reduced for B?

**Suggested answer:** No. Markers must be bound to the exact account/tenant and registration state.

**Question 9 — Changing factors.** A user loses their phone, revokes TOTP on the server, but does not revoke sessions on the lost device. What is the issue?

**Suggested answer:** Revoking a factor does not automatically revoke issued sessions. Cookies/refresh tokens, remembered markers, and existing access must be evaluated.

**Question 10 — Step-up purpose expansion.** A user reauthenticates to change email, but the system lets the same `recent_mfa` flag be used to create an admin credential.

**Suggested answer:** Check the scope of the freshness window; if policy requires action-bound approval, bind and consume the result for that exact operation without unbounded expansion.

**Question 11 — `acr_values`.** An application sends its desired ACR value in the request but does not check the actual ACR returned by the IdP. What is the mistake?

**Suggested answer:** Sending a request does not replace verifying the result; the RP must check `acr`/`amr` against the assurance agreement.

**Question 12 — Expired exception.** An account was granted a temporary MFA exemption, yet a token issued during the exemption still allows privileged operations after expiry. What needs fixing?

**Suggested answer:** Expiry must be enforced at the authorization point; check token level/freshness, handle issued sessions/tokens and exceptions within the defined scope.

## 20. Policy Evaluation Checklist

| Item | Mandatory question |
| --- | --- |
| **Assurance level** | Does each action specify clear method and property requirements? |
| **Freshness** | Which timestamp counts as the authentication event; is it verified? |
| **Idle timeout** | Is it server-enforced, controlling background requests and abandoned sessions? |
| **Absolute timeout** | Does the session have a total duration limit independent of activity? |
| **Step-up** | Is it bound to the right account, session, action, target, and permissions? |
| **Replay resistance** | Are challenges and approvals time-limited and single-use when needed? |
| **Remembered device** | Are opt-in/scope, TTL, account binding, and revocation in place? |
| **Device trust** | Does it avoid treating IP/UA/fingerprint as strong proof of possession? |
| **Session/token** | Are session, access token, refresh token, and credential lifetimes distinguished? |
| **Federation** | Does the RP verify IdP, tokens, `auth_time`, ACR/AMR, and request freshness when needed? |
| **SSO logout** | Are boundaries between IdP sessions and RP sessions verified? |
| **Privileged accounts** | Are weak trust markers prevented from replacing phishing-resistant step-up? |
| **Factor changes** | Are remembered clients and sessions handled on MFA change/compromise? |
| **Incident response** | Can the exact account, sessions, client markers, and credentials be revoked? |
| **Audit** | Are events sufficient for investigation without containing OTPs, tokens, or secrets? |
| **Testing** | Are timeouts, new tokens with old MFA, API bypass, logout, and revocation tested? |

## 21. Key Takeaways

1. **An active session does not mean MFA is fresh enough**; session lifetime and authentication time are two different clocks.
2. **Step-up increases assurance level; reauthentication refreshes evidence per policy.** Both may be needed before a sensitive operation.
3. **Level and freshness must be checked at the authorization point**, not just via a UI boolean.
4. **Device remembering is a scoped, time-limited trust state**, not inherently an MFA factor or proof of the current user.
5. **Idle, absolute, token, and remembered-device TTLs serve different purposes**; do not use a single lifetime to replace all controls.
6. **In OIDC, `auth_time` differs from token issuance time.** `acr`, `amr`, `max_age`, and `prompt` must be understood and verified per protocol/agreement.
7. **IdP and RP have separate session lifecycles**; logging out of one side does not inherently prove all sessions/tokens on the other are revoked.
8. **When changing MFA, losing a device, or handling an incident, evaluate both sessions and remembering records**, not just revoking a single credential.

### References

- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): sessions, reauthentication, and assurance levels per standard version.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `auth_time`, `acr`, `amr`, `max_age`, `prompt`, and token conditions.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): managing session IDs, timeouts, rotation, and logout.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication and sensitive actions.
- [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA methods, trusted devices, and recovery management.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): protecting federated flows and tokens.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): cryptographic authentication methods with phishing resistance.

Thresholds for freshness, session lifetimes, and client remembering **must be determined by risk policy and applicable standard versions**. There is no single number of minutes/hours or "Remember me" option suitable for all account types.
