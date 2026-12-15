# Plans When an MFA Provider Is Unavailable Without Opening Default Bypasses

> **Chapter:** Method Selection and Policy  
> **Module:** `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` — understanding the nature of multi-factor authentication (MFA), its factors, and related assurance levels. This lesson covers **general information security**, independent of any specific programming language, product, or vendor.

## 1. The Problem: The MFA Service Fails—Should MFA Be Temporarily Turned Off?

An organization uses passwords and push notifications from an external MFA provider. On Monday morning, the push service suffers a widespread outage. Users can still enter passwords yet receive no approval prompts. Operations proposes: "Turn off MFA requirements for two hours so everyone can work."

This is a **high-risk proposal**. While MFA is off, anyone holding a leaked password can walk through a login path that was previously blocked. Attackers can also **deliberately trigger congestion or exploit outages** to pressure the organization into relaxing controls.

The right goal is not "restore logins at all costs," but rather:

> **Maintain the ability to perform essential work using pre-designed, pre-tested, and pre-approved authentication paths—never automatically replacing multi-factor requirements with passwords alone.**

This lesson guides selecting options before, during, and after an MFA provider becomes unavailable. The focus is on policy, independence of fallback methods, emergency workflows, and account protection; **not** instructions for disabling MFA or configuring a specific product.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **code/push delivery channel** failures, **MFA verifier** failures, and **entire Identity Provider (IdP)** outages.
2. Explain why **fail secure** does not mean abandoning availability, and **fail operational** does not mean abandoning authentication.
3. Evaluate the independence of a fallback method: device, network, verifier, IdP, key store, enrollment, and recovery.
4. Design fallback MFA methods **bound prior to incidents** that still meet action assurance requirements.
5. Distinguish **fallback login**, **account recovery**, and **emergency / break-glass access**.
6. Build a decision matrix for general users, sensitive transactions, and privileged accounts.
7. Establish procedures for activating, monitoring, ending emergency states, and conducting periodic drills.
8. Detect "default bypasses" such as org-wide MFA disablement, auto-switching to SMS, or unverified helpdesk grants.

## 2. Identify the Exact Failure Layer Before Choosing an Option

Saying "MFA is down" is too broad. An authentication system has multiple components; a fallback only helps if it **does not depend on the exact failing component**.

| Failing Layer | Example Symptoms | Components Possibly Still Working | Assessment to Check |
|---|---|---|---|
| **Delivery channel** | Push never reaches phone; SMS/voice delayed | Verifier and IdP still handle requests; TOTP or cryptographic keys may still work | Is another method already bound and verified independently of the broken channel? |
| **MFA app / SDK** | Push sent yet verification fails; device confirmation error | Another verifier or method with a different verification flow, if integrated | Does the "fallback" method genuinely use an independent processing path? |
| **MFA verification service** | Unable to verify codes or check authenticator status | IdP may remain up, yet the MFA step is missing | Must not issue sessions meeting high AAL by skipping MFA results |
| **Entire IdP / SSO** | Fails to issue tokens/assertions; login redirects fail | Apps and existing sessions may survive, yet no new authentications succeed | Will switching from push to TOTP inside the **same IdP** solve this? |
| **Network / DNS / TLS / routing** | Only one region or site cannot reach the IdP | Other regions or backup network paths may work | Can traffic reroute while preserving authentication and certificate checks? |
| **Individual account / device** | One person lost their phone or security key | Provider remains healthy | This is **authenticator loss**, handled via backup or recovery; not a broad outage |
| **Security incident** | Provider suspected compromised or signing keys leaked | Parts of the system may still respond | Never treat an "up and responding" endpoint as trustworthy enough to continue authenticating |

### 2.1. Dependency Diagram

~~~mermaid
flowchart LR
    U["User"] --> RP["Application / Relying Party"]
    RP --> IDP["IdP / SSO"]
    IDP --> V["MFA verifier"]
    V --> P["Push gateway"]
    V --> S["SMS / PSTN provider"]
    V --> T["TOTP / public-key crypto"]
    IDP --> A["Token / assertion issuance"]
    A --> RP
~~~

This diagram shows only one typical architecture, not every product. **TOTP generates codes offline in the app**, yet a verifier still must validate the code; **FIDO2/WebAuthn needs no push**, yet the RP/IdP still must handle challenges, signatures, sessions, and policy. Hence, if the **IdP is completely dead**, a security key or TOTP app in the user's hand **cannot by itself make new logins work**.

### 2.2. Do Not Confuse Availability Errors with Trust Errors

A timeout can stem from network issues, overload, or an active attack. An error saying "no MFA response received" **is not proof that the user authenticated successfully**.

In all cases, systems should distinguish at least:

~~~text
AUTHENTICATED: Valid authentication evidence exists per policy.
DENIED: Confirmed policy mismatch or authentication failure.
UNAVAILABLE: Cannot reach a trustworthy authentication decision.
~~~

**`UNAVAILABLE` must never automatically convert into `AUTHENTICATED`.** An "unknown" outcome differs from "proven to be the right person."

## 3. Principles That Must Never Be Broken During Service Recovery

### 3.1. Security Invariants

A fallback policy must uphold these conditions:

1. **No new session exceeds the assurance level actually achieved.** Login AAL depends on the method used, not on what authenticators are registered in the account profile.
2. **Never replace a missing MFA result with `allow`.** Timeouts, HTTP errors, or missing callbacks must be treated as unauthenticated.
3. **Never alter policy globally for all users.** Emergency access belongs strictly to approved targets and scopes.
4. **Never replace the second factor with a challenge from the same factor category.** Password + security question does not create two factors.
5. **Never use account recovery as a fast login lane for every outage.** Recovery has its own goals, evidence, and controls.
6. **Never grant higher privileges merely because authentication succeeded.** Authorization and transaction approval still apply.
7. **Every exception requires an owner, timeframe, purpose, logs, and revocation step.**

### 3.2. Fail Secure vs. Fail Operational

- **Fail secure:** if sufficient factors cannot be verified, do not grant **new access** to MFA-protected resources. This is the default behavior for sensitive operations.
- **Fail operational:** a **pre-prepared path** exists to restore critical functions while a component is broken, yet it must have proper authentication/authorization and supplemental controls.

Example of **proper fail operational**: an on-call admin uses a dedicated emergency account with a phishing-resistant hardware security key over a verification path independent of the broken IdP to recover the IdP; the event triggers alerts and audit logs.

Example of **unacceptable default fail open**: all accounts require only a password while push is down, with zero other proof, no resource restrictions, and no time bounds.

In systems involving life safety, essential infrastructure, or special mandates, organizations may need **continuity workflows assessed legally and for risk**. Do not infer from this that MFA is automatically waived; emergency access must be designed separately with residual risk documented.

## 4. What Makes a Fallback Method Truly Independent?

Two icons saying "Push" and "TOTP" on the login screen do not prove the two options are independent. **Multiple dependency axes** must be checked.

| Independence Axis | Evaluation Question | Shared-Dependency Example |
|---|---|---|
| **Authenticator** | Does the user still hold a second independent device/key? | Both passkey and TOTP codes live solely on the lost phone |
| **Delivery channel** | Does the alternative method need the same push/SMS gateway? | Switching from push to SMS through the same failing aggregator |
| **Verifier** | Who validates codes/signatures and bound status? | Both methods still call the same downed MFA API |
| **IdP / session issuer** | Is there another designed, trusted session-issuance path? | TOTP is valid, yet the IdP cannot mint tokens |
| **Operational infrastructure** | Is there shared DNS, region, database, secret store, or network? | Two regions sharing one unavailable key vault |
| **Recovery / enrollment** | Can a backup authenticator **bound prior to the incident** be used? | Needs new registration while the binding system is also down |
| **People / process** | Are authorized people, devices, and runbooks reachable in an emergency? | The backup key holder is unreachable or left the company |
| **Logging / monitoring** | Can fallback usage be recorded and investigated? | Alert channel depends on the same failing provider |

**Absolute independence is often hard to achieve.** Evaluations must document acceptable **common-mode failures** and which dependencies must be separated before calling a solution a "backup."

### 4.1. Option Matrix by Outage Type

| Option | Push/SMS Undelivered, Verifier Healthy | MFA Verifier Down | Entire IdP Down |
|---|---|---|---|
| **Pre-registered TOTP** | **Possible** if verifier still validates TOTP | Usually **no**, if using the same verifier | **No** if still dependent on that IdP |
| **Pre-registered WebAuthn security key** | **Possible** if WebAuthn/IdP flow stays up | **Only if** verified via an independent path | **No** if that IdP is the sole session issuer |
| **Another SMS channel** | **Only if** incident and PSTN risks permit | Usually does not solve verifier failure | Does not solve IdP failure |
| **Second IdP with pre-configured federation/failover** | Possible, though often unnecessary | **Possible** if truly independent and RP accepts under control | **Possible** if trust, bindings, policies, and routes are pre-tested |
| **Dedicated emergency admin account** | Can help fix the fault | Can help fix if auth path is independent | **Only if** emergency access issuer does not depend on the dead IdP |
| **Recovery codes** | Useful in valid recovery workflows while system processes | **Does not help** if CSP/verifier cannot check them | **Does not help** if entire IdP/CSP is down |

"Possible" is a **condition requiring verification via testing**, not a promise that backup services always work.

### 4.2. Select Fallbacks by Phishing Resistance, Not Just Convenience

- **FIDO2/WebAuthn security keys:** strong for phishing resistance when RP ID/origin and full protocol checks succeed; must assess whether verifier and IdP are available.
- **Device-bound or synced passkeys with UV:** can support AAL2 if standard-compliant; synced models carry ecosystem recovery risks distinct from non-exportable keys.
- **TOTP:** can form MFA with a password without needing push/SMS channels to generate codes; **not phishing-resistant** when users type codes manually.
- **SMS/voice:** usable within suitable policy limits; PSTN is **restricted** per NIST and vulnerable to SIM swap, porting, or network congestion.
- **Recovery codes:** serve CSP-managed recovery workflows, not automatic evidence that a login retains the prior AAL.

**Do not switch to a weaker method merely because "that button still works."** Check required AAL, replacement-method conditions, and recovery paths.

## 5. Advance Preparation: Fallbacks Must Be Bound During Normal Operations

### 5.1. Register Multiple Authenticators Before Incidents Occur

NIST SP 800-63B-4 encourages users to maintain **at least two distinct authentication methods**, and requires account-management providers to support binding multiple authenticators. Adding an authenticator must be protected by appropriate authentication and send an **independent notification** so users spot unauthorized changes.

A readiness program should:

1. **Classify users:** general, business-critical, service operations, privileged admins.
2. **Select primary methods:** prefer phishing-resistant for high risk.
3. **Select backup methods:** separate device or separate verification path when the threat model demands.
4. **Bind during normal operation:** verify account ownership and new authenticator proof rather than provisioning mid-outage.
5. **Test both paths:** verify operationally with test accounts.
6. **Track coverage:** count accounts with genuinely usable backups, not just UI toggles.
7. **Manage lifecycle:** role changes, device loss, certificate expiry, key rotation, vendor swaps, and revocation.

For example, an admin has a primary passkey on their work laptop and an **independent backup security key** stored safely. However, if both depend on the **same crashed IdP**, they solve **device/method loss**, not an **IdP outage**.

### 5.2. Do Not Rely on Quick Enrollment During Emergencies

When a provider fails, "allowing password-only TOTP enrollment" creates an attack path: anyone with a leaked password can bind their own device.

**New enrollment is a sensitive operation** and must preserve appropriate authentication or a dedicated pre-designed recovery workflow. Even when restoring operations, do not use an MFA outage as an excuse to weaken binding rules.

### 5.3. Accessibility Is Part of Fallback Policy

Not every user has a smartphone, cellular signal, biometric sensor, or spare security key. Organizations should support alternative methods **meeting required assurance levels**, budgeting devices, costs, and training ahead of outages.

Supporting an alternative method **should not** mean forcing everyone onto SMS or asking the helpdesk to turn off MFA.

## 6. Policy Matrix by Resource and System State

A good policy answers **who may do what, in which outage state, with what authentication evidence**. Below is an **illustrative example**, not fixed AAL mandates across all industries.

| Action Category | When MFA Works Normally | Push/SMS Channel Down, Verifier Healthy | Cannot Verify MFA / IdP |
|---|---|---|---|
| **Public content** | Allow per normal policy | No MFA needed if login wasn't required | May continue serving public content |
| **User logs in to view private data** | Require data-appropriate AAL | Use **pre-bound** backup authenticator meeting AAL | Do not issue new unverified sessions; show error notice |
| **Change email/number, add MFA, edit recovery** | Step-up and binding protection | Only compliant alternative methods | **Pause** operations until valid verification returns |
| **Payments / high-value actions** | Auth and transaction checks per risk | Only policy-compliant methods, possibly phishing-resistant | **Never** default to password-only |
| **System / IdP administration** | Strong privileged method, audit | Tested backup admin method | Only pre-approved independent **break-glass** path, scoped to recovery |
| **Users with existing valid sessions** | Per session limits and authorization | May continue permitted tasks **within current session lifetime** | Never auto-extend sessions or raise AAL; step-up actions wait |

### 6.1. Existing Sessions Are Not "Forever Passes"

If the verifier loses connectivity, applications may continue honoring **previously validly authenticated sessions** for tasks policy still permits. Maintain:

- Designed **session lifetimes** and inactivity timeouts; do not extend indefinitely to avoid re-login.
- **Actually achieved AAL and auth timestamp**; never silently promote to AAL2/AAL3.
- **Authorization, permission limits, and transaction controls** as normal.
- **Ability to invalidate** sessions if compromise signs or revocation requests appear.

If the system relies on the IdP to validate sessions/permissions on every request and the IdP is unreachable, **do not blindly accept unverified tokens**. Pre-designed signature verification / policy caching mechanisms can be evaluated, yet never skip issuer, audience, signature, expiry, or revocation checks when mandatory.

### 6.2. Read-Only Does Not Mean Unauthenticated

A "read-only" screen can still hold personal, financial, or confidential data. Keeping a **public status page** up during an IdP outage can be safe; letting anyone access a "read-only database" unauthenticated is not.

## 7. Emergency Access (Break-Glass): Bounded Recovery, Not MFA Bypass

**Break-glass** is a **special mechanism for recovery operations**, prepared for when normal administrative paths fail. It **differs from** everyday fallbacks for all users.

Example: an IdP federated via an external identity system becomes unavailable. An organization holds an **emergency admin account in a surviving system**, using a phishing-resistant security key from an approved admin workstation, to fix the federation link or misconfigured policy blocking authentication.

### 7.1. Controls Required Before Calling It "Safe Break-Glass"

| Control | Purpose |
|---|---|
| **Dedicated account** | Independent of locked personal accounts or daily HR lifecycles |
| **Different dependency path** | Can function when standard methods/IdP fail |
| **Strong auth, prefer phishing-resistant** | Avoids turning rescue accounts into password-only backdoors |
| **Sufficient redundancy** | Prevents a single key/person/site from being a single point of failure |
| **Protected credential/device storage** | Accessed only by authorized responders; avoids personal smartphones |
| **Recovery-aligned permissions** | Restricts to recovery actions; segregation of duties when possible |
| **Conditional activation & approval** | Requires incident ID, accountable owner, reason, and scope |
| **Monitor every usage** | Alerts and audit independent of failing system when feasible |
| **Post-incident review** | Confirm actions, rotate credentials / revoke privileges if needed |
| **Periodic drills** | Prove account, device, network, and on-call staff actually work |

**Architectural note:** on some platforms, emergency accounts must be **excluded from Conditional Access policies causing the outage dependency**, yet still retain **another strong authentication method**. Excluding one policy may be needed to avoid self-lockout—**not** permission to create an MFA-less everyday account.

Current Microsoft Entra guidance recommends at least two emergency access accounts on separate dependency paths, using phishing-resistant methods like FIDO2 or certificates, alerting on every use, and testing functionality **at least every 90 days**. This is a **platform-specific example**, not a universal count or cadence for all products.

### 7.2. Activation and Termination Conditions

~~~mermaid
flowchart TD
    A["Admin IdP/MFA unavailable"] --> B["Confirm incident, impact, and normal path failure"]
    B --> C{"Pre-bound compliant backup exists?"}
    C -->|Yes| D["Use normal backup path"]
    C -->|No| E{"Approved essential recovery task?"}
    E -->|No| F["Stay fail secure; notify and await recovery"]
    E -->|Yes| G["Activate monitored break-glass"]
    G --> H["Execute defined recovery actions only"]
    H --> I["Verify normal services work"]
    I --> J["Close exception, review, and archive evidence"]
~~~

A break-glass account **should not** become a default login lane for accountants, customer support, or end users. If emergency access is required inside business apps, build a **separate model** defining subjects, data, durations, authentication, and auditing.

### 7.3. How Least Privilege and Emergency Privileges Can Conflict

Recovering an IdP can require very broad administrative rights. Do not promise that every break-glass account always holds a minimal role. What is required:

- **Restrict usage scope** to defined recovery scenarios.
- **Limit who can activate** and how credentials are stored.
- **Strict monitoring** precisely because privileges can be broad.
- **Never integrate into daily automation**, never share casually.
- **Do not depend on the failing service to grant temporary roles**, if doing so renders it useless in an emergency.

Where platforms provide independent temporary privilege elevation, short-lived activation can be designed; where platforms require standing emergency rights, enforce strong compensating custody, alerting, and review.

## 8. Account Recovery Is Not an Outage MFA Bypass

Three concepts differ:

| Concept | When Used | What Must Be Checked |
|---|---|---|
| **Backup authenticator** | User still holds another eligible pre-bound method | Does the new auth event meet required AAL? |
| **Account recovery** | User lost control of required authenticators | Does recovery evidence suffice per policy/NIST, and is new binding secure? |
| **Break-glass** | Staff assigned to recover critical auth/privilege infrastructure | Are account, auth path, approval, and recovery target separate? |

### 8.1. Recovery Codes Do Not Automatically Substitute for MFA on Every Login

NIST SP 800-63B-4 recognizes recovery mechanisms such as **saved recovery codes**, **issued recovery codes**, **recovery contacts**, and **repeated identity proofing**. For accounts up to AAL2, it specifies concrete evidence combinations, such as:

- **Two recovery codes from two different methods** in permitted categories;
- **One recovery code and one single-factor authenticator** already bound to the account;
- Or **repeating identity proofing** for previously proofed accounts under applicable rules.

AAL3 cases may impose additional requirements depending on prior proofing. Upon successful recovery, **bind new authenticators** and send appropriate notifications.

Never write a policy saying "Anyone with a recovery code can log in anytime at AAL2." **Recovery has a different contract and control flow from routine authentication.** Issuance and storage of recovery codes must also ensure secrecy and single-use enforcement.

### 8.2. Can Recovery Codes Help If the Verifier/CSP Also Crashes?

**Not on their own.** Recovery codes must be **verified by an operational system**, tied to the exact account, unused state, and policy. When the IdP/CSP cannot process requests at all, a user holding a paper code in their wallet still cannot mint a valid login session.

That is why service recovery design treats **infrastructure admin paths** and **user account recovery paths** as two separate problems.

### 8.3. Do Not Use the Helpdesk as a "Second Factor"

Names, dates of birth, departments, or emails can be guessed/leaked; a phone call confirming a "familiar voice" does not automatically satisfy authentication standards. Support staff must not **bulk-clear MFA** to clear ticket backlogs.

When support workflows are needed, enforce risk-based verification and approval, limit authorized agents, keep audit trails, and notify the account owner. Never let an already compromised channel (email/phone) self-confirm switching authenticators to an attacker-controlled channel.

## 9. Outage Runbook Without Downgrading Authentication

A runbook must be **written and drilled before an incident**. During an outage, never make up policy, grant admin rights, and reconfigure platforms simultaneously under time pressure.

### Phase 1 — Detect and Triage

1. Confirm the **source of failure** via direct telemetry and provider status, not a single "timeout" log line.
2. Separate push/SMS channel, verifier API, IdP/SSO, internal network, or security incident.
3. Assess blast radius: user groups, apps, regions, step-up functions.
4. Record incident ID, timestamps, incident owner, provider state, and initial decisions.
5. Verify **authentication failures are never interpreted as success** across all app integrations.

### Phase 2 — Select Continuation Path

1. Prioritize **other pre-registered authenticators** if verifier/IdP remains healthy and outcomes meet AAL.
2. For infrastructure faults, use **pre-tested technical failover** such as secondary regions or backup network routes without breaking signature/certificate validation.
3. If the IdP is down, evaluate a **genuinely independent emergency admin path** for recovery duties.
4. For regular users lacking an eligible auth path, **pause issuing new sessions** to protected resources; prioritize status updates, support, and communication channels.
5. Never enable a blanket "Skip MFA" toggle across the whole tenant or app suite.

### Phase 3 — Approve, Activate, and Monitor

- State the **reason**, allowed functions, and risk accepted by an authorized party.
- Record **approval** per procedure (possibly via pre-defined out-of-band emergency mechanisms).
- Permit only **accounts/access paths** on the pre-prepared roster.
- Protect with appropriate strong authentication, hardened workstations, alerts, and auditing.
- Set **review/re-evaluation checkpoints**; never leave exceptions open-ended.
- Monitor logins, role edits, authenticator additions, and sensitive operations throughout the incident.

### Phase 4 — Recover and Close

1. Re-verify primary paths for both general users and admins: login, step-up, recovery, and authenticator enrollment.
2. Stop emergency access usage and **revoke temporary privileges/credentials** or return rescue accounts to normal standby custody per design.
3. Audit issued sessions, policy changes, privileged grants, account bindings, tokens, and audit events.
4. Record **closure time**, verifier sign-off, and remaining follow-ups.
5. Conduct a post-incident review: root cause, common-mode failures, lockout volume, exceptions, recovery time, and needed improvements.

### 9.1. Statements That Should Never Appear in a Runbook

~~~text
WRONG: If MFA service doesn't reply in 10 seconds, auto-skip MFA.
WRONG: Switch everyone to password-only until the vendor recovers.
WRONG: Helpdesk can turn off MFA if the user knows name and date of birth.
WRONG: If IdP fails, apps accept tokens without verifying signatures.
WRONG: Let all staff use the shared emergency admin account.

RIGHT: Verification errors do not produce authentication evidence.
RIGHT: Use only pre-registered/tested paths meeting policy.
RIGHT: Emergencies have scope, approval, monitoring, expiration, and post-review.
~~~

## 10. Activation Policy: Product-Independent Verbal Decision Template

A rule can be written as a **decision contract** shared by operations and engineering:

~~~text
INPUT:
  requested_action
  required_AAL
  current_authenticated_session
  available_authentication_paths
  provider_health
  incident_approval

RULES:
  If valid, unexpired authentication exists meeting required_AAL:
      Proceed to check authorization and action policy.

  If one factor/channel is unavailable, yet another pre-bound method
  verified by a healthy verifier exists:
      Allow trying that method.
      Grant access only if the new auth meets required_AAL.

  If required_AAL cannot be verified:
      Do not issue new sessions/permissions for that action.

  If essential infrastructure recovery task:
      Consider approved dedicated break-glass path.
      This path still requires its own authentication and authorization.

  NEVER:
      Convert timeout/error/unavailable into authenticated=true.
~~~

The essence of the contract is that **post-auth AAL must reflect actual evidence**, and **fallback paths must exist prior to the incident**. One fallback may work during a push outage yet **fail** during a full IdP outage.

### 10.1. Exception Approval Record Template

| Field | Example Entry |
|---|---|
| Incident ID | `INC-MFA-EXAMPLE` |
| Failure layer | Push provider down; verifier/IdP healthy |
| Affected resource | Internal operations admin application |
| Required AAL / policy | AAL2 with permitted phishing-resistant method |
| Failing primary method | Push via external service |
| Alternative method | Pre-bound security key, still verifiable by verifier |
| Emergency path if needed | Dedicated recovery account, MFA config recovery only |
| Prohibited actions | Password-only; tenant-wide MFA disable; helpdesk bypass |
| Approvers | Head of Operations and designated risk owner |
| Bounds / re-evaluation | Per runbook time, scope, and targets |
| Logging | Alert on every emergency-path use, audit changes |
| Exit criteria | Push/IdP restored, end-to-end tested, sessions and policy reviewed |

This is an **illustrative template**, not a real incident or approved decision.

## 11. Testing Resilience Before Providers Fail

A system cannot claim a fallback plan just because nice diagrams exist or docs say "switch to backup key." Controlled **drills** are needed to test both technical paths and accountable humans.

### 11.1. Acceptance Matrix

| ID | Test Scenario in Authorized Environment | Expected Outcome |
|---|---|---|
| T01 | Push gateway down, verifier/IdP healthy, user has backup FIDO2 key | Can log in with policy-compliant key; no need to disable MFA |
| T02 | SMS provider down, user has bound TOTP | Can use TOTP if verifier works and AAL fits |
| T03 | Push down, user has **no** other authenticator | No unverified session issued; proper recovery guidance shown |
| T04 | MFA API returns timeout | State **unavailable**, never auto-marked success |
| T05 | Entire verifier down, yet app shows TOTP button | TOTP cannot grant login without an independent verification path |
| T06 | IdP stops minting tokens, FIDO key still works on device | Cannot self-create new sessions just because the key signs |
| T07 | Primary region down, secondary region up sharing state per policy | Failover path does not lower auth or introduce replay flaws |
| T08 | Old session data past overall timeout | Reauthentication required per policy; never extended indefinitely |
| T09 | AAL1 session requests AAL2 action during MFA failure | Action denied; never elevated by assumption |
| T10 | Changing MFA phone/device during outage | Cannot change via password-only |
| T11 | Using one recovery code like a "Skip MFA" button | Rejected unless satisfying valid recovery workflow |
| T12 | Adding new authenticator after successful recovery | Binding checks and independent notification fire |
| T13 | Break-glass account attempts login from unapproved machine/location | Blocked or alerted per emergency policy |
| T14 | Break-glass activated legitimately | Alerts, audits, and executes approved recovery actions only |
| T15 | Provider recovers | Primary path resumes, exceptions closed |
| T16 | One emergency key holder absent | Independent backup holder and key still work |
| T17 | Two backup methods share one failing verification API | Fails as expected in dependency test; never claimed independent |
| T18 | Regular account attempts emergency admin path | Lacks permissions or credentials |
| T19 | RP integration receives invalid token/assertion during IdP timeout | Still enforces signature, audience, expiry, and policy checks |
| T20 | Primary alert channel shares failing provider | Designed independent logging/alerting exists and status is explicitly noted |

**Test only on authorized accounts, apps, and environments**; blocking traffic or fault-injection drills must never disrupt production outside approved scope.

### 11.2. People and Hardware Drills

A technical test succeeding when an engineer already holds a key in hand does not prove the night shift can do the same. Test whether:

- On-call staff can locate runbooks and contacts when SSO / internal docs portals are down.
- Emergency hardware, PINs, and storage remain reachable to authorized people.
- Alternate network routes and DNS exist if primary routes fall inside the outage.
- Enough approvers are reachable within the required timeframe.
- Rescue accounts were not auto-disabled by inactivity, credential expiry, or staff turnover.
- Triggered alerts actually reach monitoring teams.
- Operators know **when to deny**, not only which buttons to click.

### 11.3. Metrics to Measure

| Metric | Question |
|---|---|
| **Backup authenticator coverage** | How many accounts have at least one genuinely usable alternative method? |
| **Dependency independence** | How many methods remain functional when each single component fails? |
| **Detection / triage time** | Can teams distinguish Push vs. MFA verifier vs. IdP accurately? |
| **Recovery Time Objective (RTO)** | How fast do critical services and functions return? |
| **Policy violation rate** | Were there sub-AAL logins, unverified tokens, or unapproved overrides? |
| **Break-glass exercises** | Which emergency paths were practiced and audited? |
| **Account recovery failures** | How many users were locked out and how many support calls resulted? |
| **Accessibility cases** | Which user groups cannot use provided fallback methods? |
| **Exception hygiene** | Did any temporary privileges/methods remain open post-incident? |

**RTO is meaningful only without breaking security invariants.** "Recovered in 30 seconds by turning off MFA" is not an acceptable drill result.

## 12. Real-World Scenarios for Analysis

### Scenario A — Push Provider Down, User Has Backup TOTP

Operations confirms the IdP still mints tokens and the verifier still validates TOTP; only the push gateway failed. TOTP was bound prior to the incident and resource policy permits password + TOTP.

**Option:** route users to TOTP **within the controlled authentication flow**. Do not disable MFA. Track how many used the backup method and follow up on push-only accounts.

**Limitation:** manually entered TOTP is not phishing-resistant; if a resource mandates phishing resistance for every access, **do not downgrade to TOTP** merely because it is still running.

### Scenario B — IdP Crashes, Yet Everyone Still Has Security Keys

Both main apps and the admin portal redirect to one IdP. The IdP stops issuing tokens. Users have FIDO2 security keys, yet no independent system verifies assertions and grants access.

**Option:** cannot "log in with keys offline" just because keys generate signatures. Focus on **recovering the IdP** via pre-built break-glass admin paths or failing over to a **pre-configured secondary IdP** if RP, claim mappings, user bindings, and policies were pre-tested.

**Limitation:** spinning up an ad-hoc replacement IdP mid-incident without managing account bindings risks logging in the wrong users or privilege escalation.

### Scenario C — Helpdesk Demands Turning Off MFA Because 40% of Staff Are Locked Out

Most employees only registered push on one app. Support proposes turning off MFA company-wide for two hours.

**Option:** deny a blanket bypass, triage failures, and steer eligible staff to pre-registered methods. Staff lacking compliant methods receive recovery schedules/support paths; sensitive functions wait for valid authentication. Long-term, the organization must **raise backup-method coverage** instead of turning helpdesk into an MFA bypass.

### Scenario D — Emergency Account Locked Out by the Failing MFA Policy Itself

A rescue account uses the same push app and sits under the same Conditional Access policy denying logins. When the IdP needs fixing, on-call staff cannot get in.

**Option:** this is a **non-independent fallback design**. Fix the architecture before the next incident: independent strong authentication path, dedicated emergency privilege controls, credential protection, drills, and alerting. Waiting for a real incident to "disable all Conditional Access" with an unapproved trick is unacceptable.

### Scenario E — Hospital System Must Continue Emergency Care

A mission-critical system requires on-duty doctors to access a function during an identity outage. Delay risks severe harm, yet patient data still requires protection.

**Option:** the organization needs a **pre-designed, pre-approved domain-specific emergency access model**, including valid identity verification via another path, task-aligned least privilege, access justification, logging, post-hoc audit, and applicable legal compliance. Never infer "since it's an emergency, anyone may use a shared password."

**Limitation:** ensuring availability in life-safety contexts is a specialized problem requiring legal, security, and clinical/operations experts working together; a general MFA policy does not solve it alone.

## 13. Misconceptions and Signs of Weak Policy

| Claim | Counterargument |
|---|---|
| "Provider not responding means skip MFA for convenience." | Timeout means **unverifiable**, not successful authentication |
| "With TOTP, the IdP is no longer needed." | Verifier/IdP still must validate codes and mint sessions |
| "Having Push and SMS buttons means independent backup." | Both may share the same vendor or same phone |
| "Enabling SMS by default during outages is always better than lockouts." | PSTN is restricted; may fail required AAL / phishing resistance |
| "Any recovery code replaces MFA." | Recovery follows a separate process and proof rules; not automatically a high-AAL session |
| "Helpdesk verifying via date of birth is a strong factor." | Data can leak or be guessed; insufficient to bind new authenticators |
| "Break-glass is an admin password without MFA." | Should have strong, independent authentication and special controls |
| "Emergency accounts can be used regularly to avoid hassle." | Defeats exception governance and widens attack surface |
| "Existing sessions can be extended indefinitely during outages." | Must still obey timeouts, assurance levels, and authorization |
| "Unverified tokens can still be read for roles to grant login." | Claims/roles are untrustworthy if token/assertion is invalid |
| "A fallback documented on paper definitely works." | Only real testing uncovers dependency, device, and permission flaws |
| "Once service recovers, we're done." | Must close exceptions, audit sessions/rights, investigate, and post-review |

## 14. Policy Design Practice Exercise

**Context:** an organization has 2,000 employees, 30 infrastructure admins, and three apps: information portal, finance system, and identity management system. Login runs through a central IdP, primary MFA is push; some users have TOTP, admins have FIDO2 keys. A push vendor reports an extended outage, while IdP status is not yet confirmed.

### Tasks

1. Draw the dependency diagram: apps, IdP, MFA verifier, push gateway, TOTP, FIDO2 keys, network, and session issuer.
2. List at least **three failure layers** that can produce the same "MFA unavailable" message.
3. Propose how to distinguish **push delivery failure** from **IdP token issuance failure** using operational evidence.
4. Build a matrix of resources/user groups/target AAL and allowed actions under each failure layer.
5. Explain when TOTP is usable and when it fails phishing-resistance requirements.
6. Design a pre-enrollment program so regular users hold valid backup authenticators.
7. Design two protection paths for admins recovering the IdP while avoiding common-mode dependencies.
8. Distinguish in policy: backup authenticator, account recovery, and break-glass.
9. Write criteria for the helpdesk to **refuse MFA-disable requests**, even under user pressure.
10. Build an incident approval path: incident owner, security owner, permitted actions, review deadline, and audit.
11. Describe conditions letting existing sessions continue and conditions requiring step-up.
12. Write three tests proving that when the verifier times out, the system grants no new sessions.
13. Plan a drill simulating complete IdP crash; prove the backup plan has a truly independent authorization path.
14. Design the procedure to close exceptions once the provider recovers.
15. Propose how to measure usable-backup coverage and recovery time **without lowering security**.

### Self-Check Questions

- Is a push provider failure the same as an IdP failure?
- Why does offline-generated TOTP still depend on a healthy verifier?
- At which layers must a fallback authentication path be independent?
- Why is a method registered before an outage usually safer than adding a device mid-outage?
- How does fail secure differ from fail operational?
- Why must an `UNAVAILABLE` response never automatically become `AUTHENTICATED`?
- Can recovery codes help if the CSP itself cannot validate codes?
- Who should break-glass serve, and to what tasks should it be limited?
- Should session TTL be extended indefinitely to avoid re-logins during an outage?
- Is an emergency account without push automatically independent of the IdP?
- Why must drills test network paths, credential storage, on-call staff, and audit channels too?
- After the provider recovers, which privileges, sessions, and policies must be reviewed?

**Passing criteria:** choose options per **failure layer and AAL**, have pre-registered backup methods, have no default password-only fallback, have an independent controlled break-glass path, have a runbook/test matrix, distinguish recovery from routine authentication, and prove safe exception closure.

## 15. Summary and References

**When an MFA provider is unavailable, security requirements do not vanish.** A sound fallback plan must answer: which component broke, which verifier/IdP remains trustworthy, whether alternative authenticators are already bound, whether auth events satisfy policy, and who is authorized to recover infrastructure.

Three decisions to remember:

1. **Fallback per failure layer:** push failures can use TOTP/FIDO2 if the verifier is alive; IdP failures require pre-designed solutions with independent dependencies.
2. **Governed emergencies:** break-glass is a special administrative path with strong authentication, accountable owners, logging, and post-review—not a "Skip MFA" feature for everyone.
3. **No new access without evidence:** timeouts do not become `allow`, recovery does not become automatic login, and old sessions do not become infinite.

**Official references:**

- [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): binding multiple authenticators, notifications, revocation, account recovery, and fallback methods.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): distinguishing AAL1–AAL3, allowed methods, and phishing-resistance requirements.
- [NIST SP 800-63B-4 — Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): authenticators, rate limiting, OOB, and restricted methods.
- [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/): session lifetimes and reauthentication requirements.
- [Microsoft Entra — Manage emergency access accounts](https://learn.microsoft.com/en-us/entra/identity/role-based-access-control/security-emergency-access): example break-glass account design, independent phishing-resistant methods, custody, alerting, and drills.
- [CISA — Implementing Phishing-Resistant MFA](https://www.cisa.gov/sites/default/files/publications/fact-sheet-implementing-phishing-resistant-mfa-508c.pdf): guidance on the value of phishing-resistant MFA and limits of weaker methods.
