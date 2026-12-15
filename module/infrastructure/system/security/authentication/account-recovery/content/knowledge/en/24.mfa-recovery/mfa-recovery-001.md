# MFA factor inventory: Inventorying authenticators for MFA recovery

## 1. Objectives and Context

In the **MFA Recovery** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, this lesson explains how to build an **MFA factor inventory**: an inventory record of authenticators and their associated dependencies, used to decide how to recover an account when a user loses MFA, a passkey, or a device.

A flag `mfaEnabled = true` only states that the account has MFA enabled. It does not indicate which authenticators the user can still use, which ones might be controlled by someone else, or how many access paths would be lost simultaneously if a single phone is lost.

For example, a person has TOTP, SMS, and a passkey, yet all three can only be used on the same phone. The list has three items, yet losing the phone can render all three unavailable at once. Conversely, a backup security key kept separately can provide a far more useful access path than adding another method that still depends on that same phone.

After this lesson, learners can:

- Distinguish between an authentication factor, an authenticator, a credential, a recovery channel, and a session.
- Design inventory data with states, evidence sources, observation timestamps, and lifecycle history.
- Identify shared dependencies on devices, sync vaults, phone numbers, and identity providers.
- Use the inventory to propose recovery paths, then require fresh evidence before granting authority.
- Update the inventory and control sessions when replacing or revoking authenticators.

The data structures and policies below are **illustrative application designs**. They must be tailored to the threat model and the level of assurance required by the system.

## 2. What to Inventory?

### 2.1. Concepts Easily Conflated

| Concept | Meaning in This Lesson | Example |
| --- | --- | --- |
| Authentication factor | Category of evidence regarding something the user knows, has, or is | Password; key control; biometric characteristic |
| Authenticator | Means that generates or presents authentication evidence | TOTP app, security key, platform-integrated authenticator |
| Credential | Data bound to an account for the system to verify evidence | Public key and credential ID of a WebAuthn registration |
| Binding | Link between an account and an authenticator/credential | Security key F04 registered to account U123 |
| Recovery channel | Path supporting a specific recovery policy | Pre-registered address for receiving recovery codes |
| Session | Access state created after an authentication event | Browser session with authentication timestamp and method |
| Risk signal | Data that helps adjust decisions | New device, recent phone number change, code attempt rate |

The name "factor inventory" is often used more broadly than the strict meaning of "factor". In implementation, there should be a separate record for each binding or credential, and those records should be linked to devices and dependent resources. Do not create a mixed list where every row is counted as an independent factor.

Two passwords do not create two factor categories. Two TOTP apps copying the same seed do not create two independent authentication secrets. An authenticator can combine key possession with an activation mechanism using a PIN or biometrics; therefore, the number of rows in the database also does not determine whether a single authentication satisfies MFA.

### 2.2. Classification by Usage Role

| Object | Inventory Information to Retain | Limitations When Used for Recovery |
| --- | --- | --- |
| Password | Active binding, last changed timestamp, management source | Knowing the password is not enough to change MFA if policy requires additional evidence |
| TOTP | Binding, protected seed reference, most recent verification | Requires checking a fresh code; seed copies with the same scope must be revoked |
| WebAuthn/passkey | Credential ID, public key, binding state, verified metadata | Requires a fresh assertion and verification compliant with policy |
| Push authenticator | Per-device binding, key or verifier data, registration state | Delivering a notification does not prove the user approved the right transaction |
| SMS/voice | Masked number, protected routing reference, verification timestamp | Must assess number takeover, SIM swap, and dependency on the lost device |
| Recovery email | Masked address, verification state, allowed roles | Does not automatically equate receiving an email to MFA evidence |
| Recovery code set | Set identifier, unused code count, issuance/revocation timestamps | Each code must be verified and consumed exactly once |
| Existing session | Authentication level, timestamp, session creation source, revocation state | Session may be stolen; requires re-authentication policy for sensitive actions |

A phone number can be used for sign-in, receiving alerts, or receiving recovery codes. These three roles must be declared separately. The fact that the number exists in a contact profile does not imply it is permitted for MFA recovery.

### 2.3. Standards Basis and Scope of Application

NIST requires maintaining a record of authenticators bound to an account along with key lifecycle events. This is the basis for organizing an inventory with history rather than just keeping an MFA-enabled flag. However, having a record does not prove the requester currently controls that authenticator. See [NIST SP 800-63B-4, Authenticator Binding](https://pages.nist.gov/800-63-4/sp800-63b/events/#authenticator-binding).

## 3. Three Perspectives to Separate

### 3.1. Binding Record: What Does the System Currently Accept?

This is the authoritative data: which account owns which credential, whether the binding has been activated, whether it has been revoked, and what the current version is.

Example: `F02` is an `ACTIVE` TOTP binding created on 02/09. This record does not know by itself whether the user still possesses the phone holding the seed.

### 3.2. Incident Availability: What Is Currently Usable?

This is a per-recovery-request perspective. The user may report losing their phone while still having their USB key. This data has a timestamp and confidence level; it must not arbitrarily alter the long-term binding record.

Example: in request `RC42`, `F02` has availability `REPORTED_UNAVAILABLE`. This conclusion helps avoid proposing TOTP on the lost phone, but is not sufficient to let an unverified requester permanently revoke the victim's binding.

### 3.3. Transaction Evidence: What Was Just Successfully Verified?

This is a fresh verification result for a specific purpose: which assertion, TOTP code, recovery code, or identity verification workflow was checked; when; for which request; and whether it is still valid.

A successful key use from last month is historical data. A fresh assertion bound to the current transaction's challenge is what constitutes evidence for this operation.

Relationship between the three perspectives:

```text
Valid binding
    + incident information and dependencies
    + current policy
        -> propose candidate plans to try

Selected plan
    + freshly verified evidence
    + re-check of state and version
        -> decide whether to grant authority for the action
```

The inventory supports selection. The evidence verifier and policy are what decide authority.

## 4. Designing Inventory Data

### 4.1. Binding/Credential Record

A practical model should answer the following questions:

| Data Group | Illustrative Fields | Purpose |
| --- | --- | --- |
| Subject and scope | `tenant_id`, `account_id`, `binding_id`, `issuer` | Prevent confusing accounts, tenants, or management domains |
| Type and role | `method_type`, `allowed_purposes` | Distinguish sign-in, re-authentication, recovery, and notifications |
| Lifecycle | `lifecycle_state`, `bound_at`, `activated_at`, `revoked_at`, `expires_at` | Know whether the authenticator is accepted by the verifier |
| Verifier | `verifier_ref` | Point to protected verification data; do not copy secrets into the list |
| Assurance properties | `capabilities`, `evidence_source`, `observed_at` | Explicitly record which properties have evidence and which are unknown |
| Dependencies | `dependency_edges` | Link devices, sync vaults, providers, and other recovery sources |
| Most recent use | `last_success_at` | Support UX and detect long-unused authenticators |
| Consistency | `record_version`, `security_version` | Detect decisions based on stale state |
| Traceability | `created_by`, `change_reason`, `source_event_id` | Investigate changes and synchronize safely |

`binding_id` is an internal identifier. It is distinct from the credential ID in the WebAuthn protocol and distinct from the device identifier. Do not use a single field to represent all three.

### 4.2. Every Conclusion Needs a Source and Timestamp

Avoid hard-to-interpret flags like `trusted = true` or `independent = true` without context. An observation should be able to represent:

```json
{
  "property": "physical_storage",
  "value": "separate_location",
  "source": "USER_DECLARED",
  "observed_at": "2026-11-23T08:00:00Z"
}
```

This is a declaration about storage location, not evidence that the server can cryptographically verify. It can be used to advise on backup readiness, but must not be used as a reason to skip checking the key in a fresh transaction.

Other sources can be `VERIFIED_PROTOCOL`, `IDP_API`, `ADMIN_REVIEWED`, or `UNKNOWN`. "Unknown" must be stored and handled explicitly; do not turn missing data into a safe default.

### 4.3. Snapshot for a Recovery Request

The example below is an internal projection with sensitive verifier and routing data stripped. It is not a response to return in full to a public recovery page.

```json
{
  "account_ref": "U123",
  "request_ref": "RC42",
  "security_version": 17,
  "policy_version": "recovery-policy-3",
  "snapshot_at": "2026-11-23T08:05:00Z",
  "bindings": [
    {
      "binding_id": "F02",
      "method_type": "TOTP",
      "lifecycle_state": "ACTIVE",
      "allowed_purposes": ["LOGIN", "REAUTH"],
      "dependency_refs": ["PHONE-A", "TOTP-SEED-GROUP-1"],
      "incident_availability": "REPORTED_UNAVAILABLE",
      "availability_source": "USER_DECLARED"
    },
    {
      "binding_id": "F04",
      "method_type": "WEBAUTHN",
      "lifecycle_state": "ACTIVE",
      "allowed_purposes": ["LOGIN", "REAUTH"],
      "dependency_refs": ["USB-KEY-B"],
      "incident_availability": "REPORTED_AVAILABLE",
      "availability_source": "USER_DECLARED",
      "last_success_at": "2026-07-01T09:00:00Z"
    }
  ],
  "recovery_resources": [
    {
      "resource_id": "R01",
      "resource_type": "SAVED_RECOVERY_CODE_SET",
      "lifecycle_state": "ACTIVE",
      "remaining_codes": 6,
      "incident_availability": "UNKNOWN"
    }
  ]
}
```

`REPORTED_AVAILABLE` only permits proposing to try key F04. It is not yet `VERIFIED_AVAILABLE` for request RC42. Even a verified state must be bound to an expiration and purpose, rather than becoming a permanently valid flag.

## 5. Specific Characteristics of Each Authenticator

### 5.1. TOTP: Inventorying Bindings and Seed Scope

TOTP relies on a shared secret and time. Two copies sharing the same seed with the same parameters produce the same sequence of codes; the server generally cannot distinguish which copy is submitting the code. Therefore, they must be treated as sharing the same blast radius if the seed is exposed. The algorithmic basis is in [RFC 6238, Sections 3–4](https://www.rfc-editor.org/rfc/rfc6238.html#section-3).

In inventory design, `seed_group_ref` can be used to express this relationship when reliable information is available. If the application allows seed export outside of observation, the server must account for the possibility of unknown copies.

For example: phones A and B both scan the same registration QR code. Deleting the app on A does not invalidate the copy on B. To invalidate all copies of the old binding, the verifier must stop accepting that seed and the user must register a new seed.

For stored data, the inventory holds only a reference. The TOTP verification service needs access to the protected seed, such as encrypted using a key controlled by a key management system. Do not replace the seed with a password hash and expect to still compute TOTP. Do not put the seed, enrollment QR, or user-entered codes into audit logs.

### 5.2. Passkey and WebAuthn: One Credential Does Not Mean One Device

A synced credential can exist across multiple devices while the system sees only a single registration. Different credentials can also depend on the same sync vault. Therefore, credential identifiers must be separated from information about devices and backup sources.

Under WebAuthn, `BE` indicates backup eligibility; `BS` is the observed backup state. `BE` is fixed for a credential, while `BS` can change. The combination `(0,1)` is invalid. These flags do not provide a list of devices or prove that another copy is currently usable. See [WebAuthn Level 3, Credential Backup State](https://www.w3.org/TR/webauthn-3/#sctn-credential-backup).

The application should store metadata after successful protocol verification, along with the observation timestamp. Do not infer the sync vault provider solely from the browser name or a user-assigned label. A description such as "passkey on laptop" also does not prove the key exists only on the laptop.

When policy requires user verification at the authenticator, the verifier must check the result of the current ceremony. Prior use of a PIN or biometrics does not substitute for checking the fresh transaction. Biometric data does not need to be copied into the service's inventory.

In this design, revoking a binding means the server rejects that credential in subsequent attempts. Do not display a message claiming "all passkey copies have been deleted from devices", because the application has no authority to guarantee that action.

### 5.3. Push and Authenticator Devices

An account can register push on multiple phones. The inventory needs per-device bindings and corresponding verification data. A push token from a notification delivery service is routing information; it is not by itself proof that the user possesses the authentication key.

If a push token expires, distinguish "unable to deliver notification" from "credential has been revoked". When rotating a routing token, do not automatically re-establish trust for a binding that has been disabled.

An approval must be bound to the requested transaction. The inventory only helps find candidate bindings to try; it does not solve risks of accidental approval or approval fatigue on behalf of the verifier.

### 5.4. Recovery Codes and Delivery Channels

In the application model, a code set has an aggregate record, while each individual code has its own state. If six unused codes remain, that represents six potential uses of a single recovery resource, not six independent backup paths. The entire set could reside in the same file that was lost or stolen.

The inventory holds the set identifier and the remaining count. The value used to verify each code is stored in a protected area, as a one-way derivation appropriate to the entropy and key design. Do not store plaintext for support agents to read back to users.

A code issued during a recovery transaction must be managed separately from a saved code set: purpose, destination, expiration, attempt count, and consumption state. A new email address or phone number entered by the requester is not yet a pre-established channel.

Do not use `remaining_codes > 0` as evidence that the requester possesses a code. The system only knows there are unconsumed codes on the server; whether the user still has them is a separate question.

## 6. Shared Dependencies and Independence of Recovery Paths

### 6.1. Building a Dependency Graph

A flat list struggles to express "losing one resource breaks multiple methods". A graph can be added with the following edge types:

- `STORED_ON`: which device a credential or seed is stored on.
- `SYNCED_VIA`: which sync vault a credential is backed up through, if known.
- `DELIVERED_TO`: which channel a code or notification is sent to.
- `RECOVERED_BY`: through which resource access to this resource is recovered.
- `MANAGED_BY`: which IdP or system manages the binding.

The following example graph describes the known information for an account:

```mermaid
flowchart LR
    T[TOTP F02] -->|stored on| P[Phone A]
    S[SMS] -->|received on| P
    K[Passkey F03] -->|has copy used on| P
    K -->|synced via| V[Sync vault C]
    V -->|recovered via| E[Mailbox E]
    E -->|can be recovered via| S
    U[USB Key F04] -->|stored on| B[Separately kept Key B]
    R[Code Set R01] -.->|storage location unknown| X[Unknown]
```

In this example, the chain sync vault → email → SMS creates an indirect dependency on the phone number. If the user loses control of the number, the impact can cascade to other resources. The graph does not assert that every sync vault or mailbox is configured this way; relationships must derive from evidence or be explicitly marked as user-declared.

### 6.2. Independence Depends on the Scenario

There is no single "independent" flag that holds true for every incident. Specific questions must be asked:

| Scenario | Why Can Two Authenticators Become Invalid/Unavailable Together? | What Needs to Be Checked? |
| --- | --- | --- |
| Dropping a phone | TOTP, push, and SIM reside on the same device | Is there a separate device or key outside that phone? |
| Phone number hijacked | SMS and resources recovered via that number | Do email or sync vault rely on that number? |
| Password vault compromised | Passwords, TOTP seeds, passkeys, or backup codes reside in the same vault | Is there an authenticator outside the vault that does not recover via the vault? |
| Losing an entire bag | Laptop, phone, and USB key are carried together | Is the backup key truly kept in a different location? |
| IdP outage | All credentials verified by the same IdP cannot be used via the service | Is there a pre-designed procedure, or must the service wait for IdP recovery? |

Separate **shared loss domains** from **shared compromise domains**. Two devices syncing the same credential protect against one device breaking, but do not necessarily provide two independent roots of trust against sync vault compromise.

### 6.3. Do Not Count Rows to Infer Safety

The following three metrics answer different questions:

```text
Number of active bindings
    -> how many bindings is the system currently accepting?

Number of plans satisfying policy in an incident
    -> how many evidence combinations are permitted to be tried?

Number of plans sharing no known critical dependency
    -> what is the redundancy level against that scenario?
```

A plan may require a combination of password and security key, or a recovery code plus another piece of evidence. Do not count each component of a combination as a complete recovery plan.

A graph with unknowns must increase verification requirements or limit conclusions. It must not be used to automatically conclude "no dependency" simply because no edge has been found yet.

## 7. Lifecycle and Freshness of the Inventory

### 7.1. Binding State Differs from Incident State

An illustrative state machine for a binding:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> ACTIVE: Registration and check completed
    PENDING --> EXPIRED: Registration expired
    ACTIVE --> SUSPENDED: Temporarily blocked by valid decision
    SUSPENDED --> ACTIVE: Eligible to reopen
    ACTIVE --> REVOKED: Binding revoked
    SUSPENDED --> REVOKED: Binding revoked
    ACTIVE --> EXPIRED: Expired if this type has expiration
    REVOKED --> [*]
    EXPIRED --> [*]
```

These are application-defined states. Not every credential type has an expiration date. `REVOKED` terminates the binding in this model; if re-registered, create a new binding to preserve history.

Conversely, `REPORTED_LOST`, `UNKNOWN`, or `VERIFIED_FOR_REQUEST` belong to the incident record or transaction evidence. Do not put them into the same enum and leave services to interpret them differently.

A lost-device report from an unverified person can be a way for an attacker to lock out an account. The system needs separate policies on the level of evidence required to record a report, temporarily suspend, or revoke. Recording a declaration does not automatically grant authority to change MFA.

### 7.2. Which Events Require Refreshing Data?

The inventory must reflect relevant changes: registration completed, successful authentication, phone or email change, observed backup state change, code set reissuance, credential revocation, and changes at the IdP.

Two types of versions should be separated:

- `record_version`: serves optimistic concurrency/update control for a single record, including metadata.
- `security_version`: increments when a change affects the account's security decisions, such as adding/revoking a binding or changing a recovery channel.

It is not necessary to increment the security version on every `last_success_at` update; doing so could invalidate ongoing legitimate flows. Changes that force recovery re-evaluation must be explicitly defined.

### 7.3. Authoritative Source and Synchronized Data

If MFA is managed by an IdP, the application's inventory is a mirror. It is necessary to know which source is authoritative for the binding and how to check current state at that source. Do not mark a credential at the IdP as revoked merely because the application recorded a local flag.

For synchronized data, store the update timestamp from the source and the sync status. Webhooks or events can arrive late, duplicated, or out of order; handle them by event identifier and source version when supported.

A stale snapshot can still be used to suggest the next step. To grant sensitive authority, sufficiently fresh state must be checked from the authoritative source. If that cannot be done and the missing information could change the decision, stop the authorization step or fall back to a controlled process; do not treat a sync failure as successful authentication evidence.

## 8. From Inventory to Recovery Decision

### 8.1. Identify the Authority to Grant Before Selecting an Authenticator

The following operations should not share a single "recovery succeeded" decision:

- Allowing an attempt at a challenge.
- Allowing the start of enrolling a replacement authenticator.
- Allowing activation of a new binding.
- Revoking a lost or suspected-compromised authenticator.
- Reissuing a normal sign-in session.
- Allowing high-value actions after recovery.

Policy must know the target of each step. Evidence sufficient only to start a workflow is not automatically sufficient to modify recovery email, change password, and grant administrative privileges.

### 8.2. Proposing Plans by Evidence Combination

The pseudocode below illustrates the role of the inventory. This is not complete authentication code:

```text
function proposePlans(account, incident, targetAction):
    snapshot = loadInventoryFromAuthoritativeSources(account)
    policy = loadApplicablePolicy(account, targetAction)

    candidates = snapshot.resources.filter(resource ->
        resource.belongsTo(account)
        and resource.lifecycleAllowsUse()
        and resource.purposeAllows(targetAction)
        and not incident.hasRelevantCompromiseEvidence(resource)
    )

    plans = policy.buildEvidenceCombinations(candidates)

    for each plan in plans:
        plan.attachDependencyAssessment(snapshot.dependencies, incident)
        plan.attachMissingEvidenceAndFreshnessRequirements()

    return policy.keepPermittedPlans(plans)
        .rankByAssuranceAndExpectedAvailability()
        .bindTo(snapshot.securityVersion, policy.version)
```

`lifecycleAllowsUse()` must inspect actual state, expiration, and managing source restrictions. `purposeAllows()` checks granted roles rather than automatically adding a recovery role to a contact email.

Plans with missing information may be kept to try a safe challenge, if policy permits. They must be marked as needing evidence, not presented as "already eligible for recovery". Ranking must not turn into permitting a weaker plan merely because it is easier to execute.

### 8.3. Evidence Must Be Bound to the Transaction

When the user selects a plan, the server generates a challenge bound to the account, request, purpose, expiration, and operation step. After successful verification, store the verification result server-side with bounded usability.

Do not accept `verified = true`, `factor_type = PASSKEY`, or `allowed_to_reset_mfa = true` from the browser as ground truth. The browser only sends protocol outputs for the verifier to check.

Single-use recovery codes must be consumed atomically. If two concurrent requests submit the same code, only one request may transition the code from unused to used. Updating the code state and creating authority for the next step must share a transaction boundary, or use an equivalent design with replay protection and clear idempotency.

OWASP recommends re-authenticating with a registered factor when changing MFA and warns against relying solely on an open session. See [OWASP, Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors). If the user has lost all authenticators, the application must go through a pre-designed fallback recovery policy; do not treat the re-authentication requirement as an impossible step and simply skip it.

### 8.4. Re-Check Immediately Before Writing Changes

Suppose a plan is built at `security_version = 17`. While the user is acting, another valid session revokes key F04 and the version increments to 18. An assertion submitted afterward must not continue to be accepted for changing MFA simply because the challenge was generated while the key was active.

Before committing, re-check:

1. The recovery request is still valid and not completed/cancelled.
2. The evidence matches the right account and purpose, is unexpired, and has not been used improperly.
3. The relied-upon bindings are still valid at the authoritative source.
4. Security version, policy, and risk information still permit the decision.
5. The new authenticator has completed required registration checks.

If state has changed, re-evaluate the plan or require fresh evidence. Do not merely compare timestamps in the browser.

## 9. Changing MFA Must Coordinate with Sessions and Tokens

Deleting a binding does not automatically invalidate old sessions. These are two different kinds of state. Someone holding an existing session or refresh token can continue operating if services only check token signatures without considering account state.

In an application design, when completing an authenticator replacement due to suspected compromise, the transaction might include:

```text
Re-verify authority and relevant versions
    -> activate the verified new binding
    -> revoke bindings in the affected scope
    -> consume the active recovery grant
    -> increment security_version and mark sessions/tokens for revocation
    -> write audit event and outbox event
    -> commit
```

Revocation scope must derive from the incident. Exposure of a TOTP seed affects all copies of that seed. Losing a phone holding a synced credential does not mean there is only that single credential copy on the phone; the risk of someone else using the device and related credential copies must be evaluated. Server-side binding revocation must describe the scope accurately.

If the user is only replacing a key because the old key broke, policy may differ from suspected account compromise. Do not apply a blanket "delete all MFA" command to every case without evaluating the impact of locking out legitimate users.

Components outside the database need a change-propagation mechanism: for example, an outbox with retries and idempotent processing. If security version is placed in tokens, token-accepting services must have a way to compare against the authoritative version. Merely adding a claim to a JWT without checking it will not revoke sessions.

For self-contained access tokens verified completely offline, immediate revocation requires additional mechanisms such as state checks or a blocklist. If the architecture relies solely on short-lived tokens, the window during which old tokens remain accepted must be known, and immediate revocation must not be claimed.

A temporary grant to enroll new MFA should be narrowly scoped: which account, which request, which action, expiration, and usage count. That grant must not simultaneously allow changing alert addresses or accessing full account data.

## 10. Protecting Inventory Data and Management UI

### 10.1. Separating Data Zones by Need

Three access layers can be organized:

| Layer | Data Used | Who Needs Access? |
| --- | --- | --- |
| Business metadata | Type, state, label, timestamps, reference IDs | Recovery service and authorized UI |
| Verification/routing data | Public key, protected seed, recovery code derivation, full destination address | Corresponding verifier or delivery service |
| Audit and risk | Change events, reason codes, actor, outcome, version | Authorized investigative functions |

A public key is not a secret like a TOTP seed, yet the full dataset still carries privacy and operational value. Do not expose the links between accounts, credentials, and devices just because some fields are public.

Read permission on the inventory does not imply permission to read seeds, reissue codes, change channels, or revoke bindings. Support staff need to view enough data to guide users per procedure; they do not need to view users' backup codes or enrollment QR codes.

### 10.2. Before and After Verifying the Requester

If a public page returns "this account has a USB key, SMS ending in 1234, and a corporate email", an attacker can use it to enumerate accounts and craft support impersonation pretexts.

Before the requester has authorization to view information, the UI should use generic messages and guidance that do not leak specific inventory details. The recovery flow can still accept evidence as designed, without returning a detailed list based solely on an entered email.

After an appropriate level of verification, display only the necessary choices, with masked labels and contact details. The specific level of masking should balance user recognition against guessing risk in the product. At every step, check authorization by account and tenant server-side; do not trust `account_id` or `binding_id` submitted by the client.

Mutating operations must have separate authorization checks, request forgery protection appropriate to the session mechanism, and rate limiting. Do not let a list-reading API with a side parameter like `reset=true` trigger mutations.

### 10.3. Understandable Labels and Guidance

Labels like "Backup key stored at home" help users recognize authenticators, but are user-supplied data. Do not use a label like "hardware key" to decide assurance properties without proper evidence.

The UI can present:

```text
Backup security key
Registered: 2026-07-01
Last successful use: 2026-07-01
Status: currently accepted by the account

You will need to use the key to verify in the next step.
```

Do not change the last line to "the key is still in your possession" based on an old usage timestamp. For long-unused authenticators, re-verification via a valid challenge can be encouraged without collecting secrets in support forms.

## 11. End-to-End Example: Phone Lost but Backup Key Remains

### 11.1. Pre-Incident Inventory

Account U123 has the following resources:

| ID | Resource | Known State | Dependencies / Unknowns |
| --- | --- | --- | --- |
| F01 | Password | Active binding | User says they remember it; must check if plan requires |
| F02 | TOTP | Active binding | Seed resides on Phone A; unknown whether other exports exist |
| F03 | Syncable passkey | Active credential | Used on Phone A; no evidence another device can use it |
| F04 | Backup USB key | Active binding | User declares stored separately; last successful use a few months ago |
| R01 | Recovery code set | Six unused codes remaining | User does not remember where stored |
| E01 | Alert email | Verified for notification role | Not configured as sufficient evidence to change MFA |

The requester reports losing Phone A. The new incident information makes F02 unavailable per declaration and F03 uncertain. It does not turn F04 into verified, nor does it automatically grant recovery authority to E01.

### 11.2. Selecting and Executing a Plan

Suppose the account's illustrative policy permits MFA management after re-authenticating with a password and a valid assertion from key F04. Then:

1. The system identifies candidate F04 from the current inventory, after an appropriate verification level to display choices.
2. The user performs fresh authentication according to the policy-required combination. The verifier checks the evidence; the old key usage timestamp does not replace this step.
3. The server grants bounded authority to enroll a replacement authenticator, bound to request RC42.
4. The user registers a new authenticator; the server checks completion before activating.
5. The server re-checks the state of F04 and the security version, then commits the allowed changes.
6. Bindings assessed as within the risk scope are revoked per policy. Related sessions and tokens are handled per the revocation design.
7. Notifications and audit events are recorded via established channels, without using a newly supplied address from the requester as the sole channel.

If F04 cannot be used, the system evaluates other policy-permitted plans. The six R01 codes only become evidence when the user presents a valid code. E01 must not have its role automatically elevated merely because other plans failed.

Cases with no remaining satisfactory self-service plan must transition to an identity verification or controlled support workflow designed by the product. Do not create a "skip MFA" button to finish the flow.

### 11.3. Comparing Outcomes With and Without Inventory

| Decision Point | Only `mfaEnabled` | With Properly Maintained Inventory |
| --- | --- | --- |
| Choosing paths to try | Unknown what exists besides the phone | Can propose key F04 and explicitly note fresh evidence is required |
| Understanding passkeys | Easy to assume losing device loses everything or backup surely exists | Distinguishes credential, backup eligibility, and unverified facts |
| TOTP revocation scope | Easy to mistakenly think deleting the app suffices | Knows bindings using the old seed must be invalidated |
| Alert email | Easy to misuse as a replacement MFA method | Role of E01 is checked independently |
| Concurrent changes | Hard to detect an authenticator was just revoked | Re-checks state and version before commit |
| Old sessions | Easy to overlook after changing MFA | Has a separate session/token handling plan |

## 12. Common Design Mistakes

| Mistake | Why It Breaks Decisions | Fix in the Model |
| --- | --- | --- |
| Counting methods to measure redundancy | Multiple methods can share the same device or vault | Evaluate combinations and dependencies per incident |
| Treating `ACTIVE` as the user still holding the authenticator | This is only the server's acceptance state | Separate usability from transaction evidence |
| Treating last use as current verification | Old evidence is not bound to the new operation | Require a fresh challenge and check validity period |
| Treating synced passkeys as multiple independent credentials | Can share the same credential or recovery root | Record backup relationships and unknowns |
| Using newly entered email/SMS as MFA replacement verification | Requester could provide a channel they control | Only use channels with valid roles or separate setup flows |
| Returning full inventory before verification | Leaks authenticators and aids account enumeration | Restrict data by authorization and stage |
| Trusting client reports of verified status | Attackers can tamper with requests | Only use server-side verifier results |
| Letting an unverified lost-device report directly revoke MFA | Can cause denial of service for the account owner | Verify authority to change and apply lost-report policy |
| Revoking bindings while keeping all tokens | Compromised sessions can persist | Coordinate credential state, sessions, and token acceptors |
| Letting a stale inventory decide sensitive actions | Bindings or policy may have just changed | Check authoritative source and version at commit |
| Logging seeds or backup codes | Logs become a source of authentication secrets | Use reference identifiers and reason codes |

## 13. Operational Data to Observe

A useful audit event can include `event_id`, `account_ref`, `request_ref`, `binding_ref`, event type, timestamp, actor, reason code, and before/after versions. Code values, seeds, session tokens, or biometric data do not need to be placed in the event.

Some meaningful metrics:

- Percentage of accounts with at least one backup plan assessed to meet policy for a primary-device-loss scenario.
- Percentage of resources with unknown dependencies or overly stale observation data.
- Success rate of recovery via registered authenticators, distinguished from alternative support workflows.
- Number of transactions halted due to state or version changes.
- Propagation latency of revocations to session/token acceptors.
- Number of cases unable to recover because all resources depend on a single point of failure.

When reporting the percentage "having a backup plan", specify whether it is inferred from metadata, user-declared information, or recently tested authenticators. Metrics must not claim users can definitely self-recover if the system has not verified it.

A useful practice setup is to construct an account with TOTP and a passkey on the same phone and a backup key elsewhere, then step through changing scenarios to losing the phone, compromising the sync vault, and revoking the backup key mid-transaction. For each scenario, document the plans permitted to try, the missing evidence, and which changes must block granting authority. The results should clearly show the difference between inventory data, incident declarations, and fresh authentication evidence.
