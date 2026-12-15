# Browser Remembering: Binding Conditions, Lifetimes, and Revocation

A user signs in with a password and security key, then checks **"Remember this browser."** Subsequent logins on the same browser may skip additional factor prompts for a while. Yet if the user logs out, changes their password, loses their laptop, or an attacker copies browser data, should that trust remain usable? If the account holds admin rights, is a remembering cookie enough to replace phishing-resistant authentication requirements?

To answer, you must understand that **browser remembering is a conditional trust decision with its own lifecycle**, not a new multi-factor authentication check. It should only reduce how often the user completes challenges in contexts allowed by policy. Designs lacking bindings, expiration, or revocation create a prolonged MFA bypass path.

This lesson belongs to the **Authentication Sessions and Identity Federation** chapter, module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, aimed at understanding the nature of multi-factor authentication and related factors. The content addresses **general security**, independent of programming languages, operating systems, or identity providers.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **browser-remembering cookies**, **login session cookies**, MFA credentials, and **managed device** status.
2. Identify the conditions needed to issue and reuse trust: right account, service, purpose, method, and risk context.
3. Design absolute lifetimes, inactivity lifetimes, renewal rules, and server-side revocation mechanisms.
4. Explain why copying a remembering cookie increases risk when passwords leak and why IP/User-Agent are not proof of device possession.
5. Combine browser remembering with **step-up authentication**, **IdP/RP** federated login, and session/token management.
6. Test, monitor, and respond when a remembered browser loses control.

## 1. What Does "Remember This Browser" Actually Remember?

When a user completes a sufficiently strong login and opts into remembering, the service can issue a **trust marker for a client** (*remembered-browser marker*). On subsequent logins, the service checks this marker and decides whether to skip prompting an additional factor.

This is usually a mechanism to **exempt or reduce MFA prompts per policy**, not proof that a person just re-verified right now.

| Entity | Purpose | Why it must not be equated? |
| --- | --- | --- |
| **Login session cookie** | Maintains an already-authorized access session | Sessions can expire or be revoked independently of the remembering marker |
| **Browser-remembering cookie/token** | Recognizes a previously accepted client to decide whether to reduce challenges | Does not grant resource access itself and does not prove current identity |
| **FIDO2/WebAuthn credential** | Provides cryptographic proof via private key bound to relying party | Has RP ID/origin binding and dedicated verification, unlike a simple marker cookie |
| **MDM-managed device** | Proves management/compliance status per org systems | MDM does not inherently verify the active user or current MFA event |
| **"Familiar device" signal** | Aids risk-based decisions via history and client traits | Not an independent possession factor; error-prone or spoofable |
| **"Remember me" keep-signed-in** | Maintains login state longer per policy | Fundamentally different from whether MFA is prompted on a fresh sign-in |

**Example:** A user chooses "Remember browser for a while" and then clicks Log out. The session cookie may be destroyed while the remembering cookie persists **if that is the service's transparent design**. On a fresh login, they still must complete remaining authentication steps; remembering is neither a password nor an access token.

Some products generically call this *trusted device*, *remembered device*, or *MFA remembered browser*. When evaluating, read closely **which data is issued, when it is checked, and which prompts are skipped**. A UI label does not prove hardware binding exists.

## 2. A Valid Browser-Remembering Flow

The basic flow has two moments: **issuing remembering state** and **reusing** that state.

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant V as Auth Service
    participant R as Remembering Store
    U->>B: New login
    B->>V: Primary login evidence
    V->>U: Prompt MFA per policy
    U->>V: Complete MFA
    V->>V: Verify sufficient method and context
    U->>B: Opt to remember browser
    B->>V: Request registering remembered client
    V->>R: Save account, scope, expiry, and state
    V-->>B: Protected remembering cookie
    Note over U,R: Next login
    B->>V: Primary login + remembering cookie
    V->>R: Lookup record, check scope/expiry/risk
    alt Meets prompt-reduction conditions
      V-->>B: Complete flow per permitted policy
    else Conditions unmet
      V-->>U: Prompt normal MFA or deny
    end
```

The crucial point is that the service must still **identify and verify the account via the required primary login step**. The remembering cookie is evaluated **after knowing which account is authenticating**; never let a client-sent cookie value switch to another account on its own.

### When May Remembering State Be Issued?

Conditions that should hold:

1. The user **completed authentication meeting policy**; never issue a marker after merely entering a username.
2. **Explicit intent** if the UI offers a remembering option, especially for personal devices vs. shared computers.
3. The account, method, and client type are **permitted by policy** to be remembered.
4. No severe signals exist, such as a suspicious session, recently revoked factor, or an incomplete recovery flow.
5. The marker is issued **solely to allow reducing future MFA prompts**, granting no higher privileges or exemption from reauthentication during sensitive operations.
6. The record has creation time, expiration, status, and revocation capability.

If a system issues the marker before MFA succeeds, an attacker holding only a password could establish a "trusted" state without passing the second factor.

## 3. Bindings: Account, Browser, Service, and Purpose

A remembering marker is safe only within its **approved scope**. Bindings that must be held on the trusted side:

| Binding | Example | Failure if unchecked |
| --- | --- | --- |
| **Account** | `account-A` | A's cookie used to skip MFA for account B |
| **Tenant/realm** | Org unit X | Trust marker reused across another organization |
| **Service/RP or IdP** | Identity login portal Z | One app claims authority to exempt MFA across every other app |
| **Browser/client registration** | Remembered client record with own ID | Cannot revoke one specific client precisely |
| **Purpose** | Reduce prompts on routine logins | Marker used in place of step-up when changing MFA or creating API keys |
| **Auth level prior to issuance** | Policy-verified MFA at enrollment time | Weak recovery flow creates marker trusted long-term by default |
| **Lifetime** | Creation time, absolute expiry, optional inactivity expiry | Infinite prompt exemption |
| **Status and security generation** | Active/revoked; account security policy version | Old marker stays accepted after MFA change or lost-laptop report |
| **Current risk signals** | Account shows takeover signs or suspicious environment | Blindly trusting marker during an incident |

You do not need to stuff all these fields into the cookie. A manageable architecture has the **cookie carry only an unguessable random token**, while actual bindings live in a server-side verifiable and revocable record.

### How Strong Is "Browser Binding"?

With ordinary cookies, a browser is recognized mainly because **it holds the cookie value**. If someone copies a still-valid cookie, the service may struggle to tell it apart from the original browser. This is **bearer token possession**, not non-transferable cryptographic binding.

Signals like IP, User-Agent, timezone, or screen size can help detect anomalies, yet:

- IPs legitimately change when switching networks, using VPNs, or on cellular.
- User-Agent and many browser properties can collide or be spoofed.
- Browser fingerprinting raises privacy concerns and misidentifies users.
- Hard-binding to those traits causes false lockouts while failing to stop attackers with high privileges on the device.

If the assurance level demands **cryptographic proof of device control**, evaluate appropriate key and evidence mechanisms supported in the architecture. **Ordinary remembering cookies do not turn into passkeys or sender-constrained credentials.**

## 4. Cookie and Server-Side Record Design

### 4.1. Illustrative Cookie

```http
Set-Cookie: __Host-remember_mfa=<opaque-random-token>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=<policy-seconds>
```

This is a **syntax template**, not a value usable verbatim. When applying the `__Host-` prefix, supporting browsers enforce `Secure`, `Path=/`, and **no `Domain` attribute**. Cookies must be issued over HTTPS. Attributes:

| Mechanism | Effect | Limitation |
| --- | --- | --- |
| `Secure` | Sent only over secure connections per browser behavior | Does not stop malware at the endpoint |
| `HttpOnly` | Ordinary web scripts cannot read cookie directly | XSS can still act in valid context; does not stop all extensions/malware |
| `SameSite=Lax` or `Strict` | Reduces some cross-site cookie sending scenarios | Does not replace all CSRF or anti-XSS controls |
| Host-only cookie, `__Host-` prefix | Limits scope and certain subdomain risks | Creates no physical binding to the laptop |
| `Max-Age`/`Expires` | Limits client holding/sending cookie | Server **must still** enforce expiration and revocation |

Never place markers in **URLs/query strings**, analytics, logs, or tickets; this value can weaken MFA prompts if leaked. Keep it unreadable by scripts unless strictly necessary.

### 4.2. Server-Side Record Template

```yaml
# Conceptual data model; NOT a specific product's configuration
record_id: remember-842
account_id: account-A
tenant_id: organization-X
issuer_scope: identity-service-Z
client_label: "Personal Laptop"
token_verifier: "<protected-token-verification-value>"
issued_after: "verified-mfa-event-id"
issued_at: "server-time"
last_valid_use_at: "server-time"
absolute_expires_at: "server-time"
idle_expires_at: "optional-server-time"
allowed_purpose: "low-risk-mfa-prompt-reduction"
account_security_version: "current-policy-generation"
revoked_at: null
revocation_reason: null
```

Field names are illustrative; never store the raw token in `token_verifier`. One option is issuing a **sufficiently high-entropy random token**, storing a protected hash/derived verifier server-side for comparison while keeping the raw value only in the cookie. Any secret key used for HMAC where applicable must also be protected. `client_label` is solely for user recognition, **not trusted device evidence**.

### 4.3. A Marker Differs from a Session ID

Do not use the **exact same secret** as both a session ID and a remembered-browser token. Both have different lifecycles and authorities:

- A session ID authorizes using the active session; theft can cause session hijacking.
- A remembered-browser marker is checked **only during authentication** to decide whether to prompt an extra factor.
- Logging out may destroy the session while **keeping the marker**, or destroy both if the user picks "Forget this device"—this must be clearly defined.

If a marker alone can open an account without other authentication evidence, it has effectively become a **login credential**, no longer a simple MFA prompt reducer. Its protection model and assessment must change accordingly.

## 5. Decision Flow on the Next Sign-In

Suppose the user signs into Account A using an allowed primary method, and the browser also sends a remembering cookie.

```text
1. Verify mandatory primary sign-in step and identify account A.
2. Read remembering cookie, look up server-side record.
3. Check marker is valid, unrevoked, matches account/tenant/RP.
4. Check absolute expiry, inactivity expiry, and security version.
5. Evaluate whether login action and current risk allow reducing MFA prompt.
6. If all conditions pass:
       apply ONLY the prompt reduction permitted by policy;
       accurately record the level/methods actually verified.
   Otherwise:
       require normal MFA or deny per risk.
7. Create session only when all authentication and authorization checks pass.
```

**Subtle point:** if a fresh login checked only a password and a marker allowed skipping an OTP prompt, never arbitrarily declare that the user just completed **a fresh MFA event equal in assurance to a FIDO2 key**. Assurance level, reauthentication checks, and claims sent to federated apps must reflect actual policy.

### Example Decision Matrix

| Condition at login time | Can reduce MFA prompt? | Notes |
| --- | --- | --- |
| Valid marker, matching account, low risk, policy permits | **Potentially** | Does not exempt checking password/primary proof |
| Account A's marker sent in Account B's flow | **No** | Mandatory account binding |
| Marker expired or revoked | **No** | Never "revive" record merely because client holds cookie |
| Unfamiliar browser without marker | **Not via remembering** | Perform MFA per standard policy |
| Change recovery email, remove passkey, create privileged API key | **Never replaces step-up** | Needs strong enough and fresh enough auth per action |
| Signs of account/device compromise | **No or extra checks needed** | May revoke markers and sessions |
| Account belongs to remembering-prohibited group (e.g., certain admin roles) | **No** | Even if a pre-existing cookie exists |
| IdP remembered browser while RP requires higher assurance | **Not automatically** | RP checks federated result and its own policy |

Never implement this logic using a `remembered=true` JSON flag asserted by the browser itself. State must be **verified from protected evidence and trusted records**.

## 6. Lifetimes: Three Clocks Must Stay Separate

For remembered browsers, separate at least:

| Clock | Starts | Question |
| --- | --- | --- |
| **Marker absolute lifetime** | From marker issuance | Past this anchor, can it still reduce MFA? |
| **Marker inactivity lifetime** (if used) | From valid policy-counted use | Does an unused marker expire early? |
| **Authentication freshness** | From actual auth meeting required level | Must user reauthenticate for the current action? |

On top of these are **idle timeout and absolute timeout of the login session**, which may differ completely from marker lifetimes.

### Timing Example

An experimental policy might pick a **14-day absolute limit** and **7-day inactivity limit** for regular accounts' markers; MFA changes still require reauthentication per policy. Both numbers are **illustrative only**, **not standard recommendations for every service**.

```text
Day 01   User completes MFA, opts into remembering.
Day 05   Logs in again; marker valid if other conditions pass.
Day 09   Marker may still be valid per absolute limit
         and recent activity anchor, depending on inactivity rules.
Day 15   Marker disallowed because absolute limit passed.
```

Even on **Day 05**, if the user wants to delete a passkey or alter admin rights, **step-up** may still be required. A 14-day marker limit does not mean Day 01 MFA stays fresh for every operation until Day 14.

### 6.1. No Infinite Renewal

If every time the service receives the cookie it sets `absolute_expires_at = now + 14 days`, a user or marker thief could perpetuate the exemption indefinitely. That is no longer an **absolute limit**.

Better rules:

- **Fixed absolute expiry** from issuance, never extended solely by routine use.
- If **idle expiry** is used, update only on defined activity types, not every background request.
- **Renewing or issuing a new marker** must rest on a policy-compliant reauthentication event and explicit consent/conditions.
- Shorter thresholds or **disallowing remembering** on high-risk accounts/actions.

No fixed day count guarantees safety for every system. Balance risk, usability, regulations, and mandatory auth levels/properties.

### 6.2. Server-Side Expiration Enforcement

Deleting a cookie when `Max-Age` expires stops a normal browser from sending it. Yet browser time cannot be trusted as the authoritative source. Upon receiving a token, the verifier must check the **server-stored expiration timestamp**, even if the token still arrives from a tampered browser.

Likewise, **deleting cookies on the user's machine does not revoke a stolen copy**. Server-side revocation status is required.

## 7. Revocation: Destroying Trust at the Verification Source

A remembering record needs lifecycle states such as:

```mermaid
stateDiagram-v2
    [*] --> Pending: Registration started
    Pending --> Active: Strong enough auth and consent
    Pending --> Cancelled: Cancelled or unmet
    Active --> Expired: Expired per server
    Active --> Revoked: User/policy/incident response
    Active --> Active: Valid use within scope
    Expired --> [*]
    Revoked --> [*]
    Cancelled --> [*]
```

**Revoked** or **Expired** are terminal states barring further use. To remember again, issue a **new record/token** via a qualifying flow; never flip an old suspected-exposed token back to `Active`.

### Events That Should Revoke or Evaluate Revocation

| Event | Corresponding action |
| --- | --- |
| User selects **"Forget this browser"** | Revoke matching record at verifier, clear client cookie if possible |
| User selects **"Forget all browsers"** | Revoke all remembered-browser records in account/tenant scope |
| Machine lost or stolen | Revoke related markers and assess sessions/credentials on the device |
| Signs marker cookie was exposed | Revoke suspected marker/token family; investigate leak vector |
| Password or MFA method changed | Per policy, revoke or require re-establishing markers, especially post-incident |
| User locked or offboarded | Block login, revoke markers/sessions/tokens in scope |
| Policy stops allowing remembering for privileged accounts | Reject old markers even if TTL has not elapsed |
| Anomalous marker usage detected | Tighten checks, temporarily block, or revoke per risk |
| Privileges revoked or tenant switched | Marker must not work outside valid account/tenant and policy version |

Not every password change requires identical revocation across every service; that must be **clearly specified**. Yet during an account takeover incident, changing only the password while leaving suspicious markers and sessions alive may fail to cut off access.

### Two Server-Side Revocation Approaches

**Per-record:** mark `revoked_at`, `status`, or delete token verification material. Lets users view a list of trusted browsers and revoke one specific entry.

**By account security generation:** bind markers to a `security_version` or major change milestone. To invalidate all old markers in bulk, increment the version and require matching on every use. Convenient for mass incident response, though it does not replace single-record revocation when needed.

Regardless of approach, **the decision point exempting MFA must check current state**, rather than merely verifying a signed cookie and skipping revocation lists.

### Note on Self-Contained Tokens

If a marker is a self-contained token verified solely by signature and `exp`, the service may **lack immediate single-marker revocation** without adding state checks or equivalent mechanisms. Therefore, for features requiring **immediate revocation**, opaque tokens backed by server records or stateful verification designs are often more practical.

When caches and multiple verifier nodes exist, define **acceptable revocation latency**, especially for privileged accounts. If the system claims "instant revocation," relevant APIs/verification points must demonstrate they do not keep accepting old markers from stale caches.

## 8. Browser Remembering, Logout, and Session Types

**Logging out** and **forgetting a browser** are two different actions:

```text
Logout:
  Ends the active application session.
  Remembering marker may remain per transparent policy.

Forget this browser:
  Revokes the remembered client's marker.
  May also end the current session if policy requires.

Report lost/stolen device:
  Revokes markers and evaluates all credentials, sessions, refresh tokens,
  and device-bound access per risk.
```

The system should clearly explain to users **whether "Log out" preserves remembering state** and provide a way to clear it. On shared computers, restrict or withhold the remembering option.

### Sessions and Tokens Do Not Auto-Expire When Markers Are Revoked

Suppose a user holds session cookie `S` and remembering marker `R`. Revoking `R` stops future logins from skipping MFA, yet does not automatically destroy `S`. If a laptop is lost or takeover is suspected, review:

- Live session cookies/IDs.
- Refresh tokens capable of minting new access tokens.
- Issued access tokens, their expirations, and revocation capabilities.
- Enrolled MFA authenticators and passkeys.
- Separate sessions at federated applications.

**Marker management, credential management, and session management are three distinct security ledgers.** Incident runbooks must specify clearly which ones get revoked.

## 9. In Federated Login: IdP Remembers Browser, What Does the RP Trust?

A user may log into App A via an **Identity Provider (IdP)**. The IdP saves a browser-remembering cookie to decide whether to prompt MFA on future logins; App A (**Relying Party — RP**) receives the federated authentication result.

```mermaid
flowchart LR
    B["Browser"] -->|"Log in"| IDP["IdP: authenticate and check remembered browser"]
    IDP -->|"Protected federated result"| RP1["App A / RP"]
    IDP -->|"Protected federated result"| RP2["App B / RP"]
    RP1 -->|"App A session"| B
    RP2 -->|"App B session"| B
```

Separate clearly:

1. **The IdP decides** whether client remembering reduces MFA prompts inside the IdP.
2. **The RP decides** whether to accept the authentication level, method, and freshness reported by the IdP for **its own resources**.
3. Each RP may retain its **own session**, which does not vanish when the IdP deletes a marker.

### OIDC: Avoid False Claims About Fresh MFA

In OpenID Connect, relevant claims/parameters include:

| Field | Intended usage |
| --- | --- |
| `auth_time` | Time the user authenticated at the OP per OIDC semantics |
| `acr` | Authentication context/class reported by OP per agreement |
| `amr` | Reported authentication methods, if present |
| `max_age` | Maximum acceptable authentication age requested by client/RP |
| `prompt=login` | Requests OP to reauthenticate per protocol semantics |

If the IdP merely used a marker to skip an MFA prompt, **it must not falsely claim a fresh MFA factor just executed** if none actually did. The RP must verify **validated claims and contractual meaning with the IdP**, especially for resources needing phishing-resistant MFA or very recent authentication.

Issuing a new ID token **does not make an old MFA timestamp fresh**. `iat` (token issuance time) cannot arbitrarily replace `auth_time`. Likewise, an RP sending desired `acr_values` does not prove that level was achieved; actual returned results must be verified.

### Does IdP Revoking a Marker Log Out RPs Automatically?

**Not by default.** The IdP forgetting a browser affects future authentication decisions at the IdP, while already-issued sessions at A/B may persist per RP policy. If immediate access cutoff is needed during an incident, use appropriate federated logout/revocation mechanisms or revoke RP sessions directly.

## 10. Step-Up and Special Privileges Cannot Be Substituted by Markers

An account might receive fewer MFA prompts during routine logins while still needing fresh evidence for sensitive actions.

### Tiered Policy Example

| Action | Can remembering state be used? | Mandatory checks |
| --- | --- | --- |
| Re-login at low risk | Potentially, if policy permits | Remaining auth steps, account/scope, expiry, status, and risk |
| View routine info | Not a permission criterion | Valid session and authorization |
| Change password or recovery email | Never replaces step-up | Fresh enough reauth, right level, and right account |
| Add/remove passkey or OTP | Never replaces step-up | Factor-enrollment controls, scope, and alerts |
| Create privileged API key | No if policy requires phishing-resistant | Auth proof meeting level/freshness and permission check |
| High-risk transaction | Never replaces transaction approval | Verify data and intent for that exact action |

A marker issued earlier after strong MFA **is not evidence that the user just tapped a security key or verified biometrics**. Never use `remember_mfa=true` to forge a new `auth_time` or elevate ACR without a real verification ceremony.

The system must enforce this on the **backend/API**, not merely by hiding buttons when the user has not stepped up.

## 11. Primary Attack Vectors

| Scenario | Consequence | Defense |
| --- | --- | --- |
| Password leaked and remembering cookie copied | Attacker may try bypassing MFA prompts per policy | Protect markers, monitor, revoke, re-prompt MFA as risk rises |
| Marker stolen via malware/extension or profile data | Another client may appear remembered | Endpoint control, expirations, risk checks; never treat cookies as strong device binding |
| XSS in the service | Can abuse sessions or permitted browser actions | Anti-XSS, proper `HttpOnly`, step-up for sensitive actions |
| CSRF on remember-enabling endpoint | Browser tricked into enabling unintended trust | Protect state-changing actions, check context, require fresh enough auth |
| Account A's marker used for B | Reduces MFA on wrong account | Bind account and tenant at verifier |
| Cookie lacks host/domain restriction | Subdomains widen cookie attack surface | Host-only, `__Host-` prefix where appropriate, HTTPS |
| Marker lives indefinitely due to sliding expiry | Bypass persists longer than expected | Fixed absolute TTL without auto-extension; re-enroll via fresh auth |
| Marker revoked yet cache is stale | MFA prompts keep getting skipped | Validity/revocation checks, consistent design, measure latency |
| Client spoofs old User-Agent/IP | Defeats weak identification checks | Do not rely solely on fingerprint/IP; require protected evidence |
| Lost laptop, only removed browser from UI | Sessions/refresh tokens may remain active | Revoke marker **and** handle related sessions/credentials |
| Weak recovery flow auto-enables remembering | Creates MFA-exempt state post-weak-recovery | Issue markers only after policy-compliant auth with risk checks |
| IdP reduces prompt while RP still needs high level | RP accepts insufficient assurance | Verify ACR/AMR/auth_time per contract, require step-up when needed |

**No single cookie flag blocks every session or device takeover method.** Cookie attributes, token structure, app protections, endpoints, and recovery workflows must reinforce each other.

## 12. Incident Revocation Workflow

Suppose a user reports losing a laptop that had been remembered:

1. **Identify exact account and client registration:** via record ID, creation time, description, and related signals; never ask users to email cookies/tokens.
2. **Verify requester authority via appropriate channel:** especially if the incident suggests account takeover.
3. **Revoke marker at verifier**; if tokens might be exposed, do not merely clear cookies on the old machine.
4. **Evaluate sessions, refresh tokens, and access tokens** for the device/apps per risk scope; revoke as needed.
5. **Audit registered authenticators:** passkeys, TOTP, push, synced devices, recovery codes, and any unauthorized changes.
6. **Remediate root cause:** lost device, malware, extension, XSS, logs, or data-leaking third-party services.
7. **Require secure reauthentication** after addressing risk; never auto-issue a new marker as part of weak recovery.
8. **Verify revocation effectiveness:** old tokens can no longer reduce MFA; terminated sessions are genuinely rejected.
9. **Log audit and notify** per policy, avoiding storing secrets or unnecessary device details.

### Revoking "One Browser" vs. "All Browsers"

Both actions have different impacts:

- **One browser:** less disruptive, suitable when the user identifies a specific entry without suspected full account compromise.
- **All browsers:** needed when it is unclear which marker leaked, when issuance infrastructure was compromised, or per severe security-change rules.

For privileged accounts, organizations can **disallow remembering altogether** to shrink the administrative surface and bypass risk.

## 13. Conceptual Policy Template

```yaml
# Product-agnostic policy example; NOT a drop-in configuration
remembered_browser_policy:
  default: disabled_for_privileged_accounts
  eligibility:
    require_successful_approved_mfa: true
    require_explicit_opt_in: true
    deny_when_account_risk_high: true
    avoid_shared_or_public_devices: true
  binding:
    require_account_and_tenant_match: true
    require_service_scope_match: true
    purpose: low_risk_login_prompt_reduction_only
    server_side_verification: true
  lifetime:
    absolute_limit_days: 14   # illustrative, not a normative threshold
    idle_limit_days: 7        # optional illustrative
    renew_only_after_fresh_approved_authentication: true
  revocation:
    allow_individual_and_all_clients: true
    revoke_on_confirmed_compromise: true
    reassess_on_password_or_mfa_change: true
    enforce_current_account_policy: true
  privilege:
    cannot_satisfy_sensitive_step_up: true
    never_grant_session_by_marker_alone: true
  audit:
    record_issue_use_expire_and_revoke: true
    never_log_raw_marker_or_session_tokens: true
```

Values `14` and `7` solely **illustrate separating lifetimes** and must not be treated as safe defaults for every app. Tune according to organizational policy, legal/standard requirements, and risk models.

### Decisions Must Be Enforced on the Trusted Side

```text
allow_prompt_reduction =
    marker_is_valid_and_not_revoked
    AND marker_matches_account_tenant_and_service
    AND marker_is_within_absolute_and_idle_limits
    AND account_security_version_is_current
    AND policy_allows_remembering_for_this_user_and_login
    AND current_risk_does_not_require_full_mfa

After checking:
    - If true: reduce prompt ONLY within policy-permitted scope.
    - If false: perform normal authentication or block per risk.
    - Always verify permissions and auth level for subsequent actions.
```

A YAML file or dashboard checkbox **does not prove** the verifier enforces these checks. Actual system responses must be tested.

## 14. Testing from a Defensive Perspective

Tests must use **authorized test accounts, browsers, and tokens**. Never copy real users' cookies for testing.

| Scenario | Expected result |
| --- | --- |
| Select remember before MFA finishes | No active marker issued |
| Complete MFA and valid opt-in | Issues marker with scope, expiry, status, and audit record |
| Next login with same browser, right account, low risk | Reduces prompts only within policy-permitted scope |
| Use A's marker for account B or another tenant | MFA is not reduced |
| Use marker outside issued service/IdP | Trust is not applied out of scope |
| Use marker past absolute expiry | Rejected even though client still holds cookie |
| Send continuous requests past absolute expiry | Cannot extend marker indefinitely |
| Marker unused beyond inactivity limit | Invalidated per published rules |
| User clicks "Forget browser" | Server rejects old marker; verified beyond UI deletion |
| Revoke all browsers | No old markers reduce MFA for the account |
| Change MFA when policy demands marker revocation | Old markers cannot continue working |
| Log out of current session | Destroys session properly; marker handled per option and transparent policy |
| Session/token revoked while marker remains | Marker does not auto-revive revoked session |
| Remembered browser tries changing password/removing FIDO2 | Still requires strong enough and fresh enough step-up |
| Privileged account holds pre-existing marker | Receives no exemption if new policy forbids remembering |
| Marker revoked while multiple servers process requests | Cannot remain usable beyond published consistency/revocation SLA |
| IdP returns new token without fresh MFA | RP does not treat `iat` as MFA time or over-infer assurance |
| Cookie/token appears in logs, telemetry, or support tickets | Tests detect and remediate leaks; no raw secrets stored |

### Concurrency and State-Synchronization Testing

Especially for multi-node systems:

- Does revoking a record mid-request let a prompt be skipped outside policy?
- Do all verification points check updated `security_version`?
- Do retries on issuing/renewing a marker spawn two unexpected records?
- Can an offline device returning after a long absence still use an expired or revoked marker?

Requirements on **consistency and revocation effective time** must be clear; never test only on a single development server.

## 15. Accessibility, Transparency, and Privacy

Remembering browsers can help users reduce repetitive difficult MFA interactions, yet should never be the **only path** to convenient sign-in.

Design should:

- Clearly state **which device is remembered, for how long, and what still needs MFA**.
- Restrict remembering on public or shared machines; avoid enabling by default without user awareness.
- Provide UI to **view, rename, and revoke** remembered clients, optionally showing creation/last-used times and approximate descriptions.
- Never force users to disclose health conditions or sensitive personal data to receive alternative MFA methods.
- Allow another sufficiently assured strong authentication method if users cannot use a form of biometrics.
- Avoid invasive fingerprinting exceeding published purposes; restrict retention, access, and comply with privacy regulations.

A label like "Chrome on Windows" **may be inaccurate**, as it comes from spoofable or mutable metadata. Display it for user convenience, never as physical device certification.

## 16. Common Mistakes

| Misconception or design flaw | Consequence | Correct understanding |
| --- | --- | --- |
| "Remembering a browser IS MFA" | Trusts a bearer cookie as an independent factor | It is a policy-based challenge-reduction decision |
| Marker used instead of password and session token | Becomes an under-protected login credential | Separate purpose and authority of each token |
| Missing account/tenant binding | Trust state applies cross-account | Enforce bindings at verifier |
| Matching IP/User-Agent guarantees same machine | Error-prone, spoofable, causes false lockouts | Use only as risk signals |
| Every use extends absolute TTL | MFA exemption stretches indefinitely | Fixed absolute expiry; renew via proper auth |
| Relying solely on browser `Max-Age` | Copied marker can still be sent | Enforce expiration on the server |
| Removing marker from UI without invalidating at verifier | Old token keeps working | Server-side revocation and verification |
| Revoking marker finishes lost-laptop response | Sessions/refresh tokens stay alive | Review all related access permissions |
| `HttpOnly` stops all malware | Compromised endpoint can still abuse session | Defense in depth |
| Enabling remember on shared PCs without warning | Next user benefits from skipped prompts | Restrict, explain, and provide forget-browser button |
| IdP remembers browser so RP has fresh MFA | False claims of freshness/assurance | RP verifies `auth_time`, `acr`, `amr` per agreement |
| Marker allows removing passkeys | Protection downgrade path | Separate step-up/action authorization |

## 17. Scenario Exercises

**Question 1.** A user enables "Remember this browser" right after entering a password but before completing MFA. Should the record become active?

**Suggested answer:** No. Issue markers only after a verified authentication event satisfying remembering policy.

**Question 2.** A browser holds a remembering cookie for Account A. The user logs into Account B on the same browser. Can MFA be skipped for B?

**Suggested answer:** No. Records must bind to the exact account/tenant; cookie presence alone is insufficient.

**Question 3.** A marker has a 14-day absolute limit, yet the server adds 14 days on every use. Is this an absolute limit?

**Suggested answer:** No. That is sliding extension, capable of stretching without bound. Absolute limits need a fixed anchor; renewal requires re-registration/reauthentication per policy.

**Question 4.** A user clicks "Forget browser"; the UI deletes the cookie, yet the server still accepts a test copy of the old token. Is revocation complete?

**Suggested answer:** Not yet. The verifier must stop accepting revoked markers regardless of what the browser sends.

**Question 5.** An admin account requires fresh phishing-resistant auth before creating an API key. Does a remembering cookie issued after WebAuthn days ago suffice?

**Suggested answer:** Not inherently. Markers do not prove WebAuthn just happened; backend must check level, freshness, and action permissions.

**Question 6.** A user loses a laptop. Support staff only deletes the remembered-browser record. Has all access been handled?

**Suggested answer:** Not necessarily. Evaluate sessions, refresh/access tokens, passkeys, authenticators, and apps logged in on that laptop.

**Question 7.** An IdP account revoked a marker, yet an RP app still shows the dashboard using an old session cookie. Is this inherently an MFA enforcement bug?

**Suggested answer:** Not necessarily. IdP markers and RP sessions are independent; verify system logout/revocation requirements and handle sessions accordingly.

**Question 8.** An IdP issues a new ID token after trusting a remembered browser. The RP uses the new token's `iat` to declare the user just ran FIDO2. Correct?

**Suggested answer:** No. `iat` is token issuance time; verify `auth_time`, actual level/methods, and the IdP–RP contract.

**Question 9.** A system treats User-Agent and IP as two secrets protecting a marker. Why is this insufficient?

**Suggested answer:** They are not independent cryptographic proofs and can change or be spoofed. Use as risk signals, not substitutes for protected tokens/bindings.

**Question 10.** A user logs out on a shared PC assuming they are no longer remembered, yet the next login skips MFA. What needs fixing?

**Suggested answer:** Policies and UI must explain the difference between logout and forget-browser, offer easy marker revocation, and restrict remembering on shared machines.

## 18. Implementation Review Checklist

| Area | Verification question |
| --- | --- |
| **Semantics** | Does browser remembering only reduce prompts or has it become a login credential? |
| **Issuance conditions** | Are policy-compliant auth and user choice required before issuing? |
| **Account/tenant** | Can a marker cross over to another user or organization? |
| **Service scope** | Is trust restricted to exact authorized IdP/RP? |
| **Purpose** | Can markers replace step-up or admin privileges? |
| **Token** | Sufficiently random, cookie protected, absent from URLs/logs? |
| **Browser binding** | Are limits of bearer cookies and IP/User-Agent acknowledged? |
| **TTL** | Are absolute TTL, inactivity, and renewal defined and server-enforced? |
| **Revocation** | Can single records and whole accounts be revoked and verified effective? |
| **Sessions** | Are logout, forget browser, and token revocation clearly separated? |
| **SSO** | Are IdP/RP roles separated and actual level/freshness verified when needed? |
| **Risk** | Is MFA re-prompted on lost device, factor change, or anomalies? |
| **Accessibility** | Do users unable to use primary methods have assured alternatives? |
| **Audit** | Are issuance/use/expiry/revocation logged without raw secrets? |
| **Testing** | Tested cross-account, expiry, token copies, revocation, APIs, and caches? |

## 19. Key Takeaways

1. **Browser remembering is a contextual exception for MFA prompts**, not inherently a new MFA factor or a login session.
2. **Issue markers only after policy-compliant authentication**, checking user intent and risk status.
3. **Bind account, tenant, service, purpose, and lifetime** on the trusted side, never trusting browser-asserted flags.
4. **Ordinary cookies can be copied**; IP and User-Agent cannot replace cryptographic device binding.
5. **Absolute limits must be genuinely absolute**, never extended indefinitely per use. Marker lifetimes differ from session lifetimes and auth freshness.
6. **Revocation must take effect at the verifier.** Deleting cookies or hiding browsers in UI does not invalidate a copied marker elsewhere.
7. **Revoking a marker does not automatically revoke sessions, refresh tokens, or passkeys.** During incidents, inspect every related access path.
8. **IdP and RP have distinct lifecycles**; remembering a browser at the IdP does not prove the RP just received fresh MFA.
9. **Sensitive operations still require right level/freshness, step-up, and authorization**, even on a remembered browser.

### References

- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticators, sessions, reauthentication, and assurance levels.
- [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA management, trusted devices, recovery, and abuse prevention.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): cookies, session IDs, expiration, and revocation.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication for sensitive actions.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `auth_time`, `acr`, `amr`, `max_age`, and federated auth details.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie): cookie attributes, `SameSite`, and `__Host-` prefix.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): distinguishing public-key authenticators from browser trust markers.

Day/hour numbers in this lesson are **illustrative examples**. Actual policies must rest on account risk, required assurance levels, system revocation capabilities, and applicable regulations; no single "Remember this browser" setting is safe for all applications.
