# Step-Up Time Limits and Reauthentication Requirements

An employee signs in with MFA at 08:00 and keeps a working session until 16:00. If at 15:58 they want to add a new passkey, change their recovery email, or export confidential data, should the system allow it immediately because "the account has used MFA"? **Not necessarily.** A still-valid login session only proves the system continues accepting an authenticated state; it does not automatically guarantee **the most recent strong authentication is fresh enough** for a high-risk action.

**Step-up authentication** is requiring stronger authentication evidence when an action, resource, or context needs a higher level of protection. **Reauthentication** is performing a fresh authentication ceremony instead of relying solely on an old session. The two mechanisms relate but are not identical: reauthentication can merely refresh evidence at the old level; step-up must satisfy the assurance level the action demands.

This lesson belongs to the **Authentication Sessions and Identity Federation** chapter of general **multi-factor authentication (MFA) security** knowledge. The focus is session lifetimes, MFA "freshness" windows, when fresh evidence must be required, and how applications verify this when logging in via federated identity (**federation/SSO**). Content is independent of programming languages, frameworks, and vendors.

> **Core Principle:** Decisions permitting sensitive operations must rest on **actually proven assurance level, corresponding authentication timestamp, current account/session, purpose, and action policy**. A live cookie, freshly refreshed token, or "Remember me" option does not substitute for just-performed MFA evidence.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **login session**, **idle timeout**, **absolute timeout**, **token lifetime**, **authentication age**, and **step-up freshness**.
- Identify operations requiring step-up, reauthentication, or outright blocking even if the user reauthenticates successfully.
- Design time policies based on **risk level and assurance level**, rather than using one uniform timeout for all actions.
- Explain why **refreshing an access token** or unlocking a screen does not inherently prove the user just performed MFA.
- Manage reauthentication evidence bound to **account, session, assurance, method, purpose, timestamp, and transaction**.
- Understand the roles of `auth_time`, `max_age`, `acr`, `amr` in OpenID Connect and `ForceAuthn`, `AuthnInstant`, `AuthnContext` in SAML.
- Recognize differences between **IdP sessions** and **Relying Party (RP/SP) sessions**, including logout, revocation, and timeouts.
- Test failures involving expired windows, stale MFA evidence, method downgrades, session mix-ups, and step-up bypasses.

## 2. Six Clocks That Must Not Be Confused

| Concept | What does it measure? | What happens on expiry? |
| --- | --- | --- |
| **Idle timeout** | Period the session has no activity counted as valid by the system | Session may be terminated or require reauthentication |
| **Absolute/overall session timeout** | Maximum time from policy-defined session creation/auth anchor, not extended indefinitely by activity | Must reauthenticate or initiate an appropriate new session |
| **Access token lifetime** | Duration an access token remains accepted by recipients | Token expires; may be exchanged using a refresh token if valid |
| **Refresh token lifetime** | Duration/conditions under which a token can request new access tokens | Requires new token issuance or authentication flow per policy |
| **Authentication age** | Elapsed time since a trusted **actual user authentication event** | May exceed threshold for actions requiring fresh authentication |
| **Step-up freshness** | Elapsed time since an **event meeting the exact assurance level/method** needed for the action | Must step-up again before the relevant action |

**Example:** an access token is issued at 15:55 from a refresh token, while the last time the user directly used their FIDO2 key was 08:00. The issuance time of the new token **does not make the FIDO2 authentication any fresher**.

Conversely, someone might just complete step-up at 15:58 inside a session created at 08:00. That may satisfy "recent MFA" for the permitted action, yet **must not automatically erase all absolute session limits**. How reauthentication interacts with session limits must follow applicable policies and standards.

## 3. Step-Up, Reauthentication, and Authorization Have Different Roles

| Mechanism | Question | Example |
| --- | --- | --- |
| **Authentication** | Which identity does the logged-in person prove control over? | Signing in with a passkey |
| **Reauthentication** | Was the identity just re-verified per requirements? | Requiring the user to perform a new WebAuthn assertion |
| **Step-up** | Does it meet the higher assurance level or mandatory method? | Moving from password session to FIDO2 with UV |
| **Transaction confirmation** | Did the user approve the **specific action details**? | Confirming recipient and amount of a transfer order |
| **Authorization** | Does the user have permission to perform that operation? | Checking role allowed to add administrators |

A user who just passed FIDO2 **still cannot** be granted admin rights if they lack permission under policy. At the same time, a valid admin session may still have to reauthenticate before changing MFA devices or retrieving secrets.

**Re-entering a password** can be reauthentication without being compliant step-up if policy requires **phishing-resistant MFA**. The system must check **method and assurance level**, not just a "just re-logged in" flag.

## 4. When Should Step-Up Authentication Be Required?

Events can be grouped by risk:

| Scenario | Typical decision | Reason |
| --- | --- | --- |
| Viewing normal content in a valid session | Accept current session if policy allows | Avoid prompting MFA excessively |
| Exporting large volumes of sensitive data | Strong and fresh enough step-up; check separate permissions | Reduce abuse of stale sessions |
| Adding/removing passkeys, changing recovery phone or email | Reauthentication/step-up before change | Protect factor lifecycle |
| Granting admin rights or changing auth policy | Phishing-resistant method, high freshness, extra approval if needed | Blast radius can be wide |
| High-value financial operations | Step-up and exact transaction content confirmation | Need not only the right person, but the right transaction |
| Session shows anomalous signals | Require reauthentication, reduce rights, or block per risk | Potential session hijacking |
| Account locked or privileges revoked | **Block** even if MFA is fresh | Authentication never replaces authorization |
| Recovery channel/authenticator suspected compromised | Restrict access and enter incident/recovery workflow | Untrusted evidence should not be relied upon |

**Risk signals** like IP, location, or device fingerprint are merely supporting data. They **are not themselves authentication factors** and can be spoofed or legitimately change.

## 5. Setting Time Limits by Policy, Not Intuition

A practical policy typically binds **action set → minimum assurance level → maximum age → session limits → expiry handling**.

### Illustrative Policy Table Example

| Action group | Required assurance level | Accepted freshness | When threshold exceeded |
| --- | --- | --- | --- |
| Reading non-sensitive data | Baseline session auth level | Per session limits | Sign in/reauthenticate if session expired |
| Viewing sensitive data | Policy-accepted MFA | E.g., within last **15 minutes** | Reauthentication or step-up |
| Adding/removing MFA factors | Designated strong method | E.g., within last **5 minutes** | Require new challenge |
| Changing admin permissions | Phishing-resistant method, proper role | E.g., within last **3 minutes** | Step-up and permission check/approval |
| Approving high-value transaction | Strong assurance, transaction-bound | Per **single short-lived request/transaction** | Cancel approval, create new request |

**The 15/5/3-minute numbers are purely design examples, not NIST mandates or universal rules.** Real systems must determine limits based on **threat model, business needs, usability, AAL/legal rules, and applicable standards**.

### Time Thresholds Must Be Clearly Defined

Suppose the rule is "MFA within the last 5 minutes":

- **Start anchor:** time the verifier/IdP accepted evidence meeting the right assurance level, not when a new token was issued.
- **Clock:** use trusted server-side time, handling bounded clock skew.
- **Boundary:** specify clearly `age ≤ 5 minutes` vs. `age < 5 minutes`; do not let services interpret differently.
- **Comparison moment:** before granting privilege for the **sensitive action**, and re-check at the execution gate if business logic requires.
- **Session/device:** define whether evidence may be reused within a specific session or must be completely fresh for each transaction.

**Freshness and session lifetime are two combined conditions.** Both "session is valid" **and** "step-up meets required level and is still fresh" must hold true.

## 6. Session Timeout: Idle and Absolute

A login session should have clear policies for **inactivity** and **overall duration**.

**Idle timeout** reduces risk from an unattended session on a device. **Absolute timeout** caps indefinite session extension even if the user clicks regularly or the app sends background requests.

Points to specify:

- Does "activity" mean **user interaction** or any request, including background polling/refresh?
- Background requests **must not extend sessions forever** when policy demands user inactivity limits.
- Expired sessions must be enforced on the **server**, not merely by switching to a login screen on the client.
- After reauthentication, should the session ID be rotated or session anchors updated?
- Can users log out of all devices and revoke existing sessions?
- Do application session limits align with IdP session limits?

### Interaction with AAL Standards

NIST SP 800-63B-4 sets requirements for **reauthentication and session management** by assurance level. When a system claims a specific AAL, it must comply with the **time limits, reauthentication conditions, and session attributes** of that exact standard version.

**Do not copy a "popular" pair of timeout numbers across every AAL, industry, or product.** Example tables in this lesson illustrate policy design rather than replacing normative thresholds.

## 7. What Must "Just Performed MFA" Evidence Contain?

Applications should not use a global `mfa_completed = true` flag without knowing **when, where, and by what method**.

Conceptual verifier-side record:

```yaml
subject_id: "account-42"
session_ref: "opaque-session-reference"
authentication_event_id: "auth-event-902"
authenticated_at: "2030-05-06T09:10:00Z"
assurance_level: "organization-defined-strong"
methods:
  - "webauthn"
user_verification: true
phishing_resistant: true
purpose: "CHANGE_RECOVERY_CONTACT"
valid_for_action_until: "2030-05-06T09:15:00Z"
status: "VALID"
```

*This is a data structure example, not a mandatory token or exchange standard.*

| Field | Why is it needed? |
| --- | --- |
| `subject_id` | Proves event belongs to the right identity |
| `session_ref` | Reduces risk of borrowing evidence from another session |
| `authentication_event_id` | Distinguishes auth attempts, aids audit, prevents reuse |
| `authenticated_at` | Calculates age of evidence |
| `assurance_level / methods` | Determines whether policy is satisfied |
| `user_verification` | Knows whether user verification occurred when required by method |
| `purpose` | Prevents using profile-edit auth to execute another operation |
| `valid_for_action_until` | Limits freshness for the allowed scope |
| `status` | Invalidates or consumes evidence when needed |

**Assurance level must not be determined by client-side naming.** For instance, a WebAuthn assertion with UP only and no UV cannot be treated as meeting UV requirements just because the app calls it a passkey.

A session can store multiple authentication events, yet action decisions must reference the **exact best-matching still-valid event**.

## 8. True Reauthentication Requires a New Authentication Event

To ensure "just reauthenticated," distinguish **user action** from **technical state updates**.

| Event | Proves reauthentication just occurred? |
| --- | --- |
| User completes a new WebAuthn assertion per policy | **Potentially**, if verifier validates properly and records time |
| User redoes MFA via IdP, RP receives fresh evidence | **Potentially**, if RP verifies timestamp and assurance level |
| Page is reloaded | **No** |
| Access token issued from refresh token | **Not automatically** |
| SSO session active and IdP issues new token silently | **Not automatically** |
| App remembers device and skips challenge | **Not inherently** |
| User unlocks phone screen | **Does not prove** RP was reauthenticated |
| User re-enters password when policy needs FIDO2 UV | Reauthentication at a **different level**, not necessarily sufficient |
| User just clicked "Confirm" on an unprotected dialog | **Insufficient** as strong auth evidence |

A workflow may **reuse fresh enough MFA results** per policy. Yet when a task **mandates a new authentication event**, the system must ensure the new event genuinely took place and **reject the IdP replaying an old session** as if new user interaction occurred.

## 9. Step-Up Request Lifecycle

```mermaid
flowchart TD
    A["Sensitive operation requested"] --> B{"Session still valid?"}
    B -->|"No"| C["Sign in / reauthenticate"]
    B -->|"Yes"| D{"Assurance level and freshness sufficient?"}
    C --> D
    D -->|"Sufficient"| E["Check permissions and transaction"]
    D -->|"Insufficient / stale"| F["Create dedicated step-up request"]
    F --> G["User authenticates with allowed method"]
    G --> H{"Evidence valid, fresh enough, matches request?"}
    H -->|"No"| I["Deny / bounded retry"]
    H -->|"Yes"| E
    E --> J{"Permissions and state still valid?"}
    J -->|"Yes"| K["Execute exact action"]
    J -->|"No"| I
```

### Mandatory Bindings

A new step-up request should be bound to:

- The **account** being authenticated.
- The **session/request** that initiated step-up.
- Permitted **assurance level and methods**.
- **Purpose**: changing MFA, accessing data, granting roles, or approving a transaction.
- A **fresh challenge**, expiration, and single-use state when required by protocol.
- **Transaction ID/version/snapshot** if confirming a specific transaction.

When a request **expires, is cancelled, permissions are revoked, or transaction data changes**, pending evidence must no longer be allowed to complete the old action.

**Reiterating the distinction:** A step-up verifies identity to continue a workflow; it **does not replace authorization checks or consent to the exact transaction contents**.

## 10. Step-Up Freshness in Multi-Session Systems

Someone may be logged in simultaneously on a laptop, phone, and two different tabs. If the account just completed MFA on the phone, should the laptop enjoy that result?

**There is no universal default for all systems.** Policy must state the usage scope explicitly:

- **Per request/transaction:** evidence only completes one specific request.
- **Per session:** allows a set of actions within the same session until expiry.
- **Per device:** evidence from a device may be considered if the system has trustworthy device binding.
- **Per account:** broader scope, prone to cross-session misuse bugs; consider only with clear design and controls.

For sensitive operations like adding passkeys or changing recovery channels, **prefer binding step-up to the current session and purpose**, rather than attaching an account-wide active MFA flag.

### What Bugs Can Two Tabs Cause?

1. Tab A prompts step-up to view confidential documents.
2. Tab B prepares to delete a FIDO2 key.
3. Tab A completes MFA.
4. If Tab B sees account-wide `mfa_ok=true` and completes deleting the key, the system suffered a **cross-purpose/cross-request** flaw.

Mitigation: separate requests, separate challenges, or tightly defined reuse scopes, verifying **freshness + assurance + exact purpose** on the server.

## 11. Identity Federation: IdP and App Have Two Different Sessions

In **single sign-on (SSO)** systems:

- **Identity Provider (IdP)** authenticates the user and may maintain its own SSO session.
- **Relying Party (RP)/Service Provider (SP)** trusts results from the IdP and **creates its own application session**.
- **Apps/APIs** may issue access tokens or session cookies distinct from the IdP session.
- **Federation mechanisms** convey necessary identity and authentication context claims, without ensuring all sessions expire together.

```mermaid
sequenceDiagram
    participant U as User
    participant APP as RP App
    participant IDP as IdP
    U->>APP: Request sensitive operation
    APP->>APP: RP session valid but step-up is stale
    APP->>IDP: Request fresh enough auth + assurance level
    IDP->>U: Prompt qualifying auth method
    U->>IDP: Complete authentication
    IDP-->>APP: Assertion / ID Token with auth context
    APP->>APP: Check signature, issuer, audience, time, assurance, request
    APP->>APP: Check permissions, purpose, and transaction state
    APP-->>U: Allow / deny operation
```

**Pitfall to avoid:** RP sends the user to the IdP and gets back a fresh token, yet the IdP merely reused an **old SSO session** without requesting fresh authentication. If the RP only checks **token issuance time**, it may believe MFA just happened when the real authentication is stale.

## 12. OpenID Connect: `auth_time` and `max_age`

**OpenID Connect (OIDC)** provides standard mechanisms for relying parties to request and read authentication timing info:

| Parameter/claim | Role |
| --- | --- |
| `max_age` | Maximum elapsed authentication age the RP is willing to accept in an auth request |
| `auth_time` | Time **the user was authenticated** asserted by the IdP, not token issuance time |
| `prompt=login` | Requests the IdP to prompt the user to reauthenticate; **does not itself mandate a specific MFA level** |
| `acr_values` | Authentication context values/levels RP wants IdP to satisfy; check IdP contract/support |
| `acr` | Authentication context/level the IdP asserts was met per corresponding value system |
| `amr` | Information on methods used if emitted by IdP; does not replace assurance policy |
| `iat` | ID Token issuance time; **differs** from user authentication time |
| `nonce` | Value binding the ID Token response to the request and mitigating replay per OIDC flow |

### Flow for Requesting Fresh Enough Authentication

1. RP determines the action requires a specific assurance level and maximum age.
2. RP creates a **new OIDC request** with `max_age` per policy, plus context parameters like `acr_values` if needed.
3. IdP checks session state and **must perform reauthentication if the prior auth timestamp exceeds `max_age`** per OIDC semantics.
4. RP receives the ID Token via a protected flow, checking signature, issuer, audience, expiry, nonce/state, and related controls.
5. RP checks `auth_time` is fresh enough for the request, along with `acr`/`amr` when present and trusted per contract.
6. RP records the result **for the exact session/purpose** before continuing authorization checks.

Per OIDC Core, when an RP uses `max_age`, the returned ID Token **must include `auth_time`** so the RP knows the IdP-asserted authentication timestamp. If mandatory claims are missing or the IdP fails to comply, the RP **must not default to granting sensitive privileges**.

### `max_age=0` and `prompt=login`

- `max_age=0` is typically used to require the IdP to perform **immediate authentication on this request**.
- `prompt=login` requests displaying a re-login flow, yet **does not inherently prove** the required MFA method/level was used.
- The RP must still **inspect actual context in the response** against its own policy; never treat sending parameters as sufficient proof.

**Important:** `auth_time` describes the authentication time published by the IdP; it **does not automatically mean the time of step-up reaching a specific MFA level**, especially when the IdP allows multiple authentication types. RPs need consistent contracts on `acr`, step-up events, and corresponding timestamp meanings.

Reference: [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html).

## 13. `acr` and `amr`: Do Not Trust Values Just Because They Sound Good

Suppose an app requires **phishing-resistant MFA with UV** before changing admin roles. The IdP returns:

```json
{
  "auth_time": 1904298000,
  "acr": "urn:example:assurance:strong",
  "amr": ["webauthn"]
}
```

This is purely an **illustrative example**, not a real token or mandatory naming scheme.

Questions the RP needs answered:

- How is `acr = strong` **precisely defined** at that specific IdP?
- Does it guarantee **phishing-resistant**, **UV**, MFA, or just a strong password?
- `amr = webauthn` may indicate WebAuthn, yet does it prove **UV was enforced**?
- Which authentication time is the IdP reporting? Is it the **latest step-up reaching the required level**?
- Which IdPs are trusted by the RP to emit this assurance level? Different IdPs can use the same string with different meanings.

**Do not convert `amr` or `acr` to AAL solely by name.** Organizations must define **assurance mappings** and RP–IdP trust contracts, alongside configuration change controls.

A validly signed ID Token only proves **the IdP stated it**—not that the claim's content satisfies policy if the RP has not evaluated trust and semantics.

## 14. SAML: `ForceAuthn`, `AuthnInstant`, and `AuthnContext`

For federated systems using **SAML 2.0**, corresponding concepts include:

| Attribute/mechanism | Role |
| --- | --- |
| `ForceAuthn="true"` in AuthnRequest | Requests IdP to **reauthenticate** the user rather than relying solely on a prior session per SAML semantics |
| `AuthnInstant` in AuthnStatement | Timestamp the IdP asserts for the user authentication event |
| `AuthnContext` / `AuthnContextClassRef` | Authentication context or class performed per profile/trust agreement |
| `InResponseTo` | Binds response to the SAML request issued by the SP |
| `NotBefore` / `NotOnOrAfter` | Validity bounds of the assertion per applicable element; **distinct** from authentication freshness |
| `SessionIndex` and logout mechanisms | Related to SAML sessions and logout workflows when implemented |

**`ForceAuthn=true` does not automatically compel the IdP to perform FIDO2/MFA**; it addresses requesting **reauthentication**, whereas assurance level must be determined from policy and verified `AuthnContext`.

The SP must check signature, issuer, audience, recipient/destination, time conditions, `InResponseTo` when applicable, and subject mapping before using `AuthnInstant` or `AuthnContext`.

**Never substitute assertion issuance time** for user authentication time. Generating a new SAML assertion from an old IdP session does not inherently refresh assurance level.

## 15. How Does SSO Make Lifetime Management Harder?

Three different cases:

### Case A – RP Session Expired, IdP Session Remains

The user returns to the app. The RP redirects to the IdP, and the IdP may issue a new assertion based on the SSO session. This may be a **new federated login**, yet **not necessarily a new MFA interaction**.

If the RP only needs basic authentication and policy allows, that may suffice. If the RP requires **just-performed** step-up, it must inspect the timestamp and assurance asserted by the IdP.

### Case B – RP Session Alive, IdP Logged Out

The RP still holds a valid app cookie. **Logging out of the IdP does not automatically terminate RP sessions** if the system lacks/disables logout or revocation propagation. The RP must have **its own session limits and revocation mechanisms**.

### Case C – One App Stepped Up, Another Did Not

App A requested passkey authentication; the IdP recorded completion. App B must not treat **all of its own actions** as approved merely because the IdP has a step-up event.

B must still verify assurance level, freshness, action policy, session, and B's **specific transaction**.

**Conclusion:** Federation shares **authentication outcomes**, without replacing **each RP's authorization and session management responsibilities**.

## 16. Refresh Tokens and "Remember This Device" Do Not Refresh MFA

Several mechanisms smooth user experience:

- **Refresh token:** requests new access tokens without prompting the user to re-enter factors.
- **Silent SSO:** IdP leverages an existing session to issue responses without displaying a challenge.
- **Remember device:** remembers a device per policy and may skip some prompts.
- **Persistent login:** maintains sessions across browser restarts.

These mechanisms are not inherently wrong; however, **true authentication time must never be altered merely because a new token appears**.

### Typical Mistake

```text
08:00  User performs MFA
11:00  Refresh token issues new access token
14:00  Refresh token issues new access token
15:00  App checks "token.iat > 14:55" => assumes MFA just happened
15:01  Allows changing recovery email without prompting factors again

=> Wrong: newly issued token does not prove reauthentication just occurred.
```

Proper checks must rely on the **authentication event timestamp**, trusted assurance data, and step-up policy.

**Trusted device** is device/risk assessment metadata, not an independently created second factor. An attacker hijacking a session on a trusted device can still cause harm if sensitive operations do not require appropriate reauthentication.

## 17. Step-Up Must Be Scoped by Purpose and Session

Even when a user just completed strong MFA, the application must constrain **what it permits**.

### A Sound Model

1. Create a specific step-up request bound to `subject_id`, `session_ref`, `purpose`, and required assurance level.
2. Issue a **fresh** challenge or federation request, time-limited.
3. Verifier/IdP authenticates the user per policy and returns verifiable results.
4. RP checks **exact account, exact session, assurance level, timestamp, purpose**.
5. Record a **step-up grant** with defined scope and lifetime.
6. Before executing the operation, re-verify the grant is **still valid** and user permissions have not been revoked.
7. Cancel the grant on session logout, policy change, suspected device compromise, or request expiration.

### Avoid Global Flags

Do not store a variable like:

```text
user.has_recent_mfa = true
```

and let every tab, every app, and every operation reuse it indefinitely. Instead, store evidence with a **clear scope** and only broaden reuse scope if policy explicitly allows.

**Example:** stepping up to view payroll is not approval to change admin permissions. Reauthenticating to add a passkey likewise does not confirm user consent to another financial transaction.

## 18. Sensitive Transactions: Time Limits Alone Are Not Enough

Suppose a user authenticates with FIDO2 at 10:00, then approves a transaction at 10:02. Regarding **freshness**, MFA may qualify. Yet if the amount or recipient changed, that evidence **does not prove approval of the new transaction**.

To protect operations requiring consent to content:

- Bind authentication/approval requests to **transaction ID, version, and critical data**.
- Display fields the user must inspect: recipient, amount, currency, granted privileges, consequences.
- If transaction data changes, **invalidate the old approval** and require re-confirmation.
- Check authorization and transaction state **right before execution**.
- Ensure the transaction executes only once even if the client retries after a timeout.

**WebAuthn authenticates a challenge for an RP**—it does not automatically prove the user saw and signed off on every UI transaction detail. When consent to transaction details is required, a **separate trustworthy transaction authorization mechanism** is needed.

## 19. Preventing Timing Bugs and Handling Race Conditions

Multi-server systems require consistency in **clocks and authentication state**.

### Common Bugs

- Two services use different timezones or skewed clocks, causing the same evidence to intermittently pass or fail.
- Evidence expires between check and execution (**TOCTOU**).
- Two concurrent requests consume a single-use grant.
- Reauthentication state updates at IdP, arrives late at RP, and gets applied to the wrong context.
- Session or authenticator revocation occurs **right as** the app prepares to execute.
- Client submits `authenticated_at` or `step_up_valid_until` and the server trusts it verbatim.

### Controls Needed

1. Use **server time** from a managed source, synchronize clocks, and define skew rules.
2. Store timestamps in a uniform format, e.g., UTC, applying display timezones only in the UI.
3. Distinguish **token issuance time** from **authentication factor completion time**.
4. If evidence is single-use, transition **pending → consumed** atomically.
5. For sensitive transactions, re-verify **freshness, session state, and transaction data** right at the execution gate.
6. Log revocation or policy change events; cancel relevant pending grants.
7. Never extend `valid_until` merely because the user refreshes the page or tokens rotate.

**A validly processed reauthentication must not be extended forever merely because other services keep issuing new tokens.**

## 20. Protecting Against Session Hijacking and Account State Changes

Step-up mitigates abuse of an old session, yet **does not cure all session hijacking problems**.

Additional controls:

- Session cookies/tokens protected in transit and at rest; appropriate cookie flags such as `Secure`, `HttpOnly`, and `SameSite`.
- XSS, CSRF, session fixation defenses and per-action authorization checks.
- **Log out all devices**, revoke refresh tokens and sessions upon suspected account compromise.
- When adding/removing factors, changing recovery email/phone, resetting MFA, or locking accounts, evaluate **invalidating old sessions/grants**.
- Alerts on reauthentication, authenticator addition, or unauthorized recovery changes.
- Anomaly detection not relying solely on IP geolocation or user agent.

If a device is controlled by malware, an attacker can abuse **a valid session or actions the user just authorized**. In high-risk systems, combine endpoint protection, transaction confirmation, privilege limits, and monitoring.

## 21. Account Recovery Must Not Become a Step-Up Bypass

**Scenario:** the add-passkey screen requires fresh MFA, yet the "Lost your device?" screen lets someone reset via email and then add a new key.

This is a flaw in the **recovery flow**, not proof that the main screen's step-up rule was properly enforced.

Principles:

- Recovery paths must be designed according to the **risk level of the privileges being recovered**.
- Support staff authorized to reset MFA must verify the right person, follow authorization rules, and log/approve per policy.
- Post-recovery, evaluate terminating existing sessions/tokens, suspicious factor changes, and notifying via trusted channels.
- Never downgrade step-up requirements to password-only or email **without a separate, valid security decision**.
- Provide fallback options and accessibility support for users unable to use biometrics or who lost devices.

**Step-up protection must be consistent across all paths modifying the same asset**, including web app, mobile, API, admin UI, and help desk.

## 22. Scenario A: Employee Changes MFA Method

An employee logs into an app at 08:15 using password and TOTP; at 15:20 they want to add a new passkey. The app requires **phishing-resistant step-up** to add a factor.

### Correct Flow

1. App verifies the session is still valid.
2. Determines `ADD_AUTHENTICATOR` requires **stronger assurance and recent authentication**.
3. Does not treat "used TOTP this morning" as sufficient.
4. If using an IdP, sends a new request demanding the appropriate method and freshness.
5. Verifies response for **exact subject, auth_time, context/assurance level, request/session**.
6. Runs a **separate WebAuthn registration challenge** for the new passkey, verifying RP and account binding.
7. Logs event, sends notification via pre-change channel, and updates the factor list.

### Wrong Conclusions to Avoid

- "App session hasn't expired so adding a passkey is allowed."
- "IdP just issued a token at 15:20 so MFA just happened."
- "Used TOTP earlier so phishing-resistant requirement is always met."
- "Just completed step-up so skip credential registration checks."

**Step-up proves authority to request; enrollment proves the new factor is properly bound.** Both steps require separate binding and validation.

## 23. Scenario B: Federated App and Stale SSO Session

An admin portal uses OIDC. The user logged into the IdP in the morning and still has an SSO session. In the afternoon, the portal requires reauthentication within a policy-allowed interval before granting new permissions.

**Flow checks needed:**

- Does the RP know whether the latest strong authentication is still fresh enough?
- If not, does the RP ask the IdP to perform reauthentication, e.g., using `max_age` and requesting the proper auth level?
- Did the IdP actually run the needed method or merely reuse the SSO session?
- Does the ID Token have reliable `auth_time` and assurance info?
- Does the RP verify the token and **avoid using `iat` instead of `auth_time`**?
- Are newly granted permissions checked separately and approved if policy requires?

### Expected Outcome

When the IdP merely returns an assertion from an old session **failing freshness or assurance**, the admin portal must **request proper reauthentication or deny the operation**, never silently proceed.

## 24. Table of Common Design Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Taking access token `iat` as MFA time | New token makes old evidence look fresh | Use trusted authentication event/`auth_time` |
| Single account-wide `mfa_ok` flag | Wrong session and purpose reuse | Bind account, session, purpose, assurance, and expiration |
| Sending `prompt=login` and assuming MFA met | May merely reauthenticate password | Check level/methods the IdP actually confirmed |
| Seeing `amr=webauthn` and assuming UV | Unknown whether UV was enforced | IdP/RP assurance contract and corresponding check |
| Failing to check `auth_time` | RP may accept stale SSO | Request/verify freshness per policy |
| Unintended different timeouts per service | Inconsistent access behavior | Unified policy and testing at each RP |
| Background polling keeps session alive forever | Idle timeout becomes meaningless | Separate user activity from background requests |
| Reauthentication only displays a dialog | No new authentication proof | Protocol ceremony with verifier-checked evidence |
| Using step-up grant after logout/revocation | Abuse of stale outcome | Invalidate grants by session/account state |
| Transaction changes content yet keeps approval | Approves wrong recipient/amount | Transaction binding and pre-execution verification |
| Treating freshly issued SAML assertion as fresh MFA | Confuses `IssueInstant` with `AuthnInstant` | Check authentication context and timestamp |
| IdP logout while RP keeps session | Access remains active | Clear cross-system logout/revocation policies |
| Recovery allowed to bypass step-up | Account takeover via side path | Commensurate recovery and help-desk controls |
| Forcing MFA on every minor action | Increases fatigue, users work around it | Risk tiering, reasonable freshness windows, usability |

## 25. Acceptance Testing: Lifetimes, Assurance, and Federation

Run in **authorized environments/accounts**; never test without authorization on others' accounts.

| Test case | Expected result |
| --- | --- |
| Session valid, step-up proof at right level and within window | Allowed **if authorized** |
| Session valid, MFA exceeds threshold for sensitive op | Requires new step-up |
| Absolute session expired, MFA appears fresh | Enforce session policy; do not bypass timeout |
| Refresh token issues new access token | Does not refresh `authenticated_at` |
| Silent SSO issues new ID Token with old `auth_time` | Not accepted as just-occurred reauthentication |
| OIDC requests `max_age`, response lacks `auth_time` | Reject or handle error per standard/policy |
| IdP reauthenticates with password when FIDO2 UV needed | Not accepted as meeting high level |
| RP sends `prompt=login` yet only inspects `iat` | Detected as missing check; access not granted |
| SAML `ForceAuthn` returns stale auth or unmet `AuthnContext` | Deny operation requiring assurance level |
| Federation response has wrong issuer/audience/signature | Rejected |
| Account A's step-up attached to Account B | Rejected |
| Session/tab A's step-up used for session/tab B when disallowed | Rejected |
| Step-up for viewing data used to delete passkey | Rejected for purpose mismatch |
| Step-up challenge already used or expired | Rejected |
| Credential revoked between starting and finishing step-up | Rejected |
| Request arrives right on threshold boundary | Behavior matches defined boundary rule |
| Client tampers with `authenticated_at` | No effect on server-side decision |
| Two concurrent requests consume single-use grant | Both cannot succeed |
| Transaction changes recipient/amount post-auth | Invalidate approval, require new one |
| IdP logs out while RP still holds cookie | Enforce RP policy, check logout propagation capability |
| Reset MFA/recovery through alternate interface | Cannot bypass corresponding protection requirements |
| User cancels or lacks qualifying method | Never silently downgrade assurance; provide safe support path |
| Evidence revoked while browser UI still shows "authenticated" | Server rejects operation |
| Multiple RPs share IdP with different assurance levels | Each RP enforces its own policy accurately |

**Test both start time and execution time.** A step-up valid when the user opened a form does not automatically remain valid hours later when they submit the action.

## 26. Scenario Exercises with Answers

### Exercise 1 – New Token, Old MFA

At 09:00 a user logged in with MFA; at 16:00 the access token was refreshed. The app checked `iat` within 5 minutes and allowed changing the recovery email.

**Answer:** Incorrect. `iat` only indicates token issuance time. Must rely on the **real authentication event** and assurance level, requiring reauthentication/step-up per policy.

### Exercise 2 – Session Alive Yet Freshness Lost

A session's overall lifetime is within policy and still valid. The latest WebAuthn UV exceeded the limit for granting admin permissions.

**Answer:** Keep the session for permitted baseline actions, yet **do not grant admin permissions** until the user reauthenticates at the right level.

### Exercise 3 – OIDC SSO Returns Without Prompting Password

An app requested `prompt=login`; the IdP returned a token with an `acr` failing requirements and an old `auth_time`.

**Answer:** Do not accept step-up. The app must check actual **assurance + freshness**, not merely that a redirect to the IdP occurred.

### Exercise 4 – Two Tabs with Different Purposes

Tab A stepped up to view HR data; Tab B on the same account deletes a FIDO key immediately afterward.

**Answer:** Do not use a global MFA flag. Must check **session/request/purpose and grant expiration**, plus dedicated policy for removing authenticators.

### Exercise 5 – SAML and Timestamps

An IdP issues a SAML assertion at 15:00 from an 08:00 authentication session.

**Answer:** `IssueInstant` (assertion time) differs from **`AuthnInstant`** (IdP-asserted authentication time). If the action requires recent authentication, the SP must inspect the right timestamp/context or require reauthentication per SAML.

### Exercise 6 – MFA Passed Yet Insufficient Permissions

A user just used a passkey with UV but lacks permission to export financial data.

**Answer:** Deny. **MFA only authenticates**; it grants no business permissions. Authorization must be checked separately.

### Exercise 7 – Account Takeover via Recovery

The add-passkey screen requires strong reauthentication, yet the help desk can reset factors using only date of birth.

**Answer:** Must fix the **recovery/reset** workflow, because it is a side path weakening step-up. Independent verification, authorization, auditing, and change notifications are required.

## 27. Design and Operations Checklist

- [ ] Distinguished **session lifetime, idle timeout, token lifetime, authentication age, and step-up freshness**.
- [ ] Every sensitive action has a **required assurance level and freshness limit**.
- [ ] Illustrative timeouts are not mistaken for normative thresholds; checked against applicable standards.
- [ ] Timestamps come from **trusted authentication events**, never using token `iat` to fake fresh MFA.
- [ ] Reauthentication truly requires an authentication ceremony when policy demands, not just reopening a page.
- [ ] Step-up verifies **method/assurance level**, not merely "user re-entered something."
- [ ] Evidence is bound to **subject, session, purpose, assurance, timestamp, and state**.
- [ ] Where needed, fresh challenges bind to the **specific request/transaction** and prevent replay.
- [ ] RP verifies **issuer, audience, signature, expiration, and request correlation** of assertions/tokens.
- [ ] With OIDC, uses `max_age`/`auth_time` per semantics and verifies `acr`/`amr` per IdP contract.
- [ ] With SAML, verifies `ForceAuthn`, `AuthnInstant`, and `AuthnContext` per requirements.
- [ ] Does not treat `prompt=login`, `ForceAuthn`, or sending a request as **proof** that MFA requirements were met.
- [ ] IdP and RP sessions have **separate timeout/logout/revocation policies and clear coordination**.
- [ ] Refresh tokens, remembered devices, and silent SSO do not auto-refresh user authentication evidence.
- [ ] When session/authenticator is revoked, related step-up grants are cancelled per policy.
- [ ] Only user activity counts as session-extending activity if policy requires so.
- [ ] Sensitive operations have **freshness and permissions checked on the server**, not reliant on UI.
- [ ] Transaction content changes invalidate approvals, with checks right before execution.
- [ ] Grant updates and anti-reuse checks are **atomic** in multi-node systems.
- [ ] Recovery/help-desk paths are controlled so they cannot bypass step-up.
- [ ] Valid fallback methods exist, limiting MFA fatigue and supporting accessibility.
- [ ] Logs record auth/step-up events without **exposing OTPs, private keys, or session tokens**.
- [ ] Tested **new token/old MFA, wrong AAL, cross-session, cross-purpose, timeout, revocation, federation, and TOCTOU** cases.

## Key Takeaways

- **A valid session does not mean MFA is still fresh enough** for every operation.
- **Reauthentication** creates/re-verifies evidence; **step-up** demands a stronger assurance level; **authorization** decides what can be done.
- **Token lifetime is not authentication lifetime.** A token just issued from a refresh token may rest on stale MFA.
- **Every sensitive action needs freshness, assurance, session, and purpose policies**, never a global MFA flag.
- In OIDC, **`auth_time` differs from `iat`**; `max_age` helps request freshness, yet RPs must still verify context and MFA level.
- In SAML, **`AuthnInstant` differs from assertion issuance time**; `ForceAuthn` requests reauthentication without mandating a specific MFA method.
- **IdP and RP have separate sessions**, and logout/revocation do not auto-propagate unless the system supports it.
- **Protecting transactions and the MFA lifecycle** also requires checking permissions, transaction contents, recovery, and sessions—not just one step-up.

### References

- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): assurance levels, reauthentication, session management, and authenticator lifecycle.
- [NIST SP 800-63B-4 – Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/): sessions, reauthentication, and limits by assurance level.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `max_age`, `auth_time`, `prompt`, `acr`, `amr`, ID Token validation.
- [OASIS – SAML 2.0 Standard](https://www.oasis-open.org/standard/saml/): AuthnRequest, `ForceAuthn`, `AuthnInstant`, `AuthnContext`, federated assertions.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): when to reauthenticate, strong auth mechanisms, and login protection.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): idle/absolute timeouts, session fixation, logout, and tokens.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA, changing factors, recovery, and assurance conditions.
- [OWASP – Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html): content-based transaction approval and preventing post-auth tampering.

**Scope Note:** Policy tables, timestamps, and record structures in this lesson are academic examples, not compliance declarations for any specific service. When applying them, check currently effective standard versions, legal requirements, IdP/RP capabilities, and test outcomes within authorized scope.
