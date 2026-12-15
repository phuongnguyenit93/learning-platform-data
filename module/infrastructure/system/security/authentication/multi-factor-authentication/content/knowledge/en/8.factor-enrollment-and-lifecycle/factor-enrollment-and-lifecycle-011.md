# Authenticator Inventory, Identification Labels, and Change History

An account can use multiple authentication methods: a passkey on a personal device, a physical security key, a TOTP app, and a backup recovery option. After a few months, users often forget which methods are enrolled, which are active, or when they were last used. Security teams also need to know **who added, renamed, suspended, or revoked a method**, especially when an account shows signs of compromise.

Therefore, a multi-factor authentication (MFA) system needs two related yet distinct capabilities:

- **Authenticator inventory:** reflects which methods/credentials are currently linked to the account, their status, and enough details to recognize and manage them.
- **Change history / audit trail:** records the events leading to the current state to support anomaly detection, explanation, and investigation.

Bridging those two capabilities is the **display label**: a human-friendly name like "Backup USB Key" or "Work Phone." Labels help users, yet **are not cryptographic evidence and not trustworthy technical identifiers**.

This lesson belongs to the **Factor Enrollment and Lifecycle** chapter of the general MFA security module. Its content is independent of specific programming languages, operating systems, or vendors.

**After this lesson, you will be able to:**

1. Distinguish physical devices, credentials, contact channels, and recovery methods.
2. Design an inventory with clear states, stable identifiers, and appropriate display fields.
3. Assign and manage display labels without turning labels into authorization grounds.
4. Build an event history sufficient to audit factor addition, editing, replacement, and revocation.
5. Understand the limitations of "device," "last used," and synced passkey data.
6. Test privacy protection, consistency, revocability, and tamper resistance.

## 1. Why Is an Authenticator Inventory Needed?

Suppose an employee has three ways to authenticate:

- A daily security key.
- A passkey on a phone.
- A previously enrolled TOTP app.

If the phone is lost, the user needs to identify **the exact associated credential** to revoke it without accidentally deleting the security key they still hold. If a "new method added" alert arrives, they need to inspect the inventory to tell whether an unfamiliar entry exists.

A sound inventory answers these questions:

| Stakeholder | Question |
| --- | --- |
| **Account holder** | What methods do I have? Which is my backup? Which must I revoke if lost? |
| **Authorized support** | Is the method still active? Can I assist without seeing secrets? |
| **Security team** | Which credentials were added recently? Are there unusual changes or repeated recoveries? |
| **Auditors** | Were MFA policies enforced and are changes traceable? |

**The inventory is not sole proof that a specific person currently holds a device.** It only reflects system-managed links and verified or collected attributes. To know whether a credential is still allowed to authenticate, inspect its actual state at **the verification system (verifier)**.

## 2. Distinguishing Authenticators, Credentials, and Factors

This step is essential to keep the inventory from causing confusion.

| Concept | Example | What Can Be Inferred? |
| --- | --- | --- |
| **Authenticator** | USB/NFC key, TOTP software, passkey component on device | Mechanism generating authentication proof |
| **Credential** | WebAuthn public–private key pair, TOTP secret, push device link record | Technical link used by verifier to validate proof |
| **Physical device** | Phone, laptop, hardware key | Carrier of one or more authenticators/credentials |
| **Authentication factor** | Knowledge, possession/control, biometric characteristic | Evidence category, not device count |
| **Communication channel** | Email, phone number, notification app | Message delivery path; does not prove a strong factor alone |
| **Recovery method** | Recovery codes, backup key, assisted procedure | Path to regain access when primary factors fail |

One device can hold **multiple credentials** for multiple services. One account can bind multiple credentials of the same type. Conversely, **one synced passkey can be available on multiple devices** without the service holding an exact list of physical devices storing copies of the key.

Therefore:

- Never assume **one inventory row = one physical device**.
- Never assume **two entries = two independent factor categories**.
- Never call recovery codes or contact emails "security keys" if they lack those properties.
- Never infer from the label "Phone A" that only Phone A can use that credential.

### Passwordless Sign-In Still Has an MFA Inventory

With passkeys/WebAuthn using *user verification* (UV), one sign-in action can combine authenticator control with a local PIN or biometric. The inventory still tracks the credential and relevant policy, yet **need not know whether the user just used a fingerprint or a PIN**. The UV flag is not a device name or biometric identifier.

## 3. Information Model: Account, Credentials, and Events

Visualize three data layers:

```mermaid
flowchart TD
    A["Verified account"] --> B["Current credential inventory"]
    B --> C["Credential 1: WebAuthn / ACTIVE"]
    B --> D["Credential 2: TOTP / ACTIVE"]
    B --> E["Credential 3: Backup key / REVOKED"]
    F["Timestamped events"] --> G["Enrollment / Verification"]
    F --> H["Rename / Suspend / Revoke"]
    F --> I["Recovery / Admin action"]
    G --> B
    H --> B
    I --> B
    B --> J["UI for account holder"]
    F --> K["Authorized investigation and auditing"]
```

- **Account** must have a stable technical identifier within the right tenant or identity namespace.
- **Current inventory** represents active state used for display and management decisions.
- **Event history** reflects changes over time; it is not merely the current label text.
- **Verifier** must rely on trusted credential/state records at authentication; audit history does not replace state enforcement.

The two data layers may be stored separately yet must stay **consistent by design**. If the inventory shows "revoked" while the verifier still accepts the credential, the UI creates a false sense of security.

## 4. Data Fields Worth Including in the Inventory

A minimal credential record should distinguish methods and manage lifecycles properly.

| Field | Purpose | Trust or Privacy Notes |
| --- | --- | --- |
| `credential_ref` | Stable internal ID of the credential | Never use display label as primary key |
| `account_ref` and tenant scope | Identifies owning account | Never trust arbitrary client-sent account IDs |
| `type` | WebAuthn, TOTP, push, SMS, etc. | Classify mechanism accurately; never inflate assurance |
| `status` | PENDING, ACTIVE, SUSPENDED, REVOKED... | Must stay synchronized with verification system |
| `display_label` | Human-friendly name for account owner | Data may be user-supplied |
| `label_source` | User, administrator, system | Helps separate self-declared names from verified info |
| `registered_at` | Enrollment timestamp | Use service-side timestamps |
| `verified_at` | When control was proven if flow includes this step | Distinct from initial request start time |
| `last_used_at` | Last time **the verifier observed** a valid use | May be missing or approximate depending on method |
| `revoked_at` or `status_changed_at` | State-change timestamp | Aids support and investigations |
| `assurance_metadata` if needed | Method/UV properties meeting policy | Never infer from label or icon |
| `recovery_eligible` if managed | Permitted under backup policy? | Never grant via client flag |

**No need to display every internal field to users.** The UI may show name, type, enrollment date, status, and recent usage info. Investigation details must obey separate permissions.

### Example Inventory Record

```yaml
# Illustrative record, NOT a product data standard.
account_ref: "acct-example-042"
tenant_ref: "tenant-demo"
credentials:
  - credential_ref: "cred-a1"
    type: "webauthn"
    display_label: "Backup NFC Key"
    label_source: "user"
    status: "ACTIVE"
    registered_at: "2026-01-02T08:00:00Z"
    verified_at: "2026-01-02T08:01:00Z"
    last_used_at: null
  - credential_ref: "cred-b2"
    type: "totp"
    display_label: "Code app on personal phone"
    label_source: "user"
    status: "ACTIVE"
    registered_at: "2026-01-03T09:00:00Z"
    verified_at: "2026-01-03T09:02:00Z"
    last_used_at: "2026-01-06T13:20:00Z"
```

This is fictional educational data, not a real account. The record **does not** contain private keys, TOTP seeds, provisioning QRs, or live OTPs.

If the inventory includes a "last used" field, clarify its source—e.g., **"Last recorded successful authentication"**—instead of claiming "this device was physically held by the user at 13:20."

## 5. Credential States Across the Lifecycle

Well-defined states prevent incomplete requests from being accepted as sign-in methods.

| State | Meaning | Accepted by Verifier? |
| --- | --- | --- |
| **PENDING** | Awaiting proof of control or policy check | No |
| **ACTIVE** | Enrolled and permitted under current policy | Yes, if all other auth conditions pass |
| **SUSPENDED** | Paused under suspicion, pending check, or policy | No while suspended |
| **REVOKED** | Revoked; no longer a valid method | No |
| **REPLACED** | Replaced by another credential via workflow | Old credential no longer accepted |

Status labels are an **illustrative model**; products may use other names or omit a separate `REPLACED` state.

A typical flow:

```mermaid
flowchart LR
    A["PENDING"] -->|"Verify + approve"| B["ACTIVE"]
    A -->|"Cancel / expire"| E["Not activated"]
    B -->|"Suspend"| C["SUSPENDED"]
    C -->|"Controlled restore"| B
    B -->|"Revoke"| D["REVOKED"]
    C -->|"Revoke"| D
    B -->|"Replace"| F["REPLACED"]
```

**Revocation differs from deleting a label.** Renaming a credential does not alter its ability to generate proof. To revoke, the system must make the verifier **stop accepting** that credential, even if an attacker holds a copy of the key or secret.

A revoked credential must never be "resurrected" by editing a label or replaying an old enrollment request. If physical hardware needs to be reused, a new credential enrollment or controlled recovery workflow may be required.

## 6. Identification Labels: Useful Yet Not as Trustworthy as Technical IDs

Labels exist so users recognize their methods:

- "Desk USB key."
- "Work phone."
- "Personal laptop passkey."
- "Home safe backup key."

A good label should be **short, distinguishable across items, and free of secret data**. Renaming helps usability, yet must never alter keys, bound accounts, or assurance levels.

### What Cannot Be Concluded from Labels

| Visible Label | Must Never Assume |
| --- | --- |
| "Director's FIDO2 key" | Device was issued to the director or the user is a director |
| "My iPhone" | Credential exists solely on one specific iPhone |
| "Strongest security key" | Credential passed certification or meets highest assurance |
| "Trusted device" | Policy-compliant device health proof exists |
| "Backup TOTP" | Seed was never copied to another device |
| "Revoked" (if merely a name) | Verifier actually disabled the credential |

**Never use `display_label` to make policy decisions.** For instance, an API must never permit deleting anything labeled "backup key"; it must identify via `credential_ref`, verify authority for the exact account, and act per policy.

### Two Sources of Information to Keep Separate

- **Self-assigned labels:** changeable by the account owner; solely for UX.
- **System-verified attributes:** credential type, status, recorded timestamps, verified protocol data.

If OS/browser-declared device names exist, explicitly mark them as **declared or inferred info**, not ownership certification. `User-Agent` strings, Bluetooth names, or hostnames do not become trustworthy evidence on their own.

## 7. Rules for Safe Label Assignment and Editing

A naming policy should balance usability and UI-spoofing defense.

**Recommended rules:**

1. Enforce reasonable length limits and strip control characters or extraneous sequences.
2. Render labels strictly as **plain text**, never interpreting as HTML, script, or UI control syntax.
3. Control confusable Unicode characters, bidirectional control characters, and deceptive lookalikes.
4. Provide understandable defaults, e.g., "Passkey · enrolled 2026-01-02."
5. Let users edit names **without changing credential ID or privileges**.
6. When two labels collide, distinguish via method type / enrollment date / shortened identifier; never force users into names holding sensitive details.
7. Log label-change history when useful for investigation and support.
8. Prevent labels from misleading users into believing a self-added method was "verified by admin."

For example, two physical keys both named "Backup Key" might display as:

```text
Backup Key · FIDO2 · Enrolled 2026-01-02 · id …a1
Backup Key · FIDO2 · Enrolled 2026-02-08 · id …c7
```

"id …a1" in this example is merely a **non-sensitive** shortened display reference if deemed safe by the system; never substitute it for the full credential ID in management commands.

### Does Renaming Require Reauthentication?

Routine renaming carries lower risk than adding or deleting authenticators. A valid session may suffice depending on policy. However, defend against **CSRF, unintended edits, session abuse, and UI spoofing**, because attackers could rename entries to disguise an unfamiliar method.

Renaming must never permit **changing type, altering credential ID, erasing enrollment trails, or editing verified attributes**. Those fields are not arbitrary user descriptions.

## 8. Limitations of "Enrolled Device" and "Last Used"

These details are helpful yet easily over-interpreted.

### 8.1. Synced Passkeys

A passkey credential can sync across a user's ecosystem. The verifier usually sees **valid credentials and assertions**, not automatically an exact inventory of every physical device holding a copy.

WebAuthn includes signals regarding credential backup eligibility/backup state where supported, yet **these do not equal physical identifiers or counts of synced devices**.

UI copy should avoid claiming "This passkey resides only on Phone X" without appropriate proof. Use "Enrolled passkey" alongside the user's label and facts the service actually verified.

### 8.2. TOTP Apps

TOTP uses a shared secret. If that secret was copied onto another device, the verifier can confirm **valid TOTP codes** without inherently knowing which physical device generated them.

Hence `last_used_at` for TOTP normally means **"last successful use of this TOTP credential,"** not "last time the app was opened on the named phone."

### 8.3. SMS or Voice

A system can log that a code sent to a number succeeded. That does not prove **the account owner** holds the SIM or answered the call: numbers can be hijacked via SIM swap, forwarding, or recycling.

### 8.4. Physical WebAuthn Keys

A credential bound to a security key may be recognized during assertions. Yet model names or transport types, when available, must be interpreted based on metadata sources and supporting evidence—never inferring exact geolocation or device ownership.

**General rule:** separate *what the verifier verified* from *what the user declared* and *what the system estimated*.

## 9. Inventory UI for Account Holders

An MFA management screen should quickly answer three questions: **What do I have? Which are active? What do I do if I lose one?**

Illustrative content example:

| Display Name | Type | Status | Enrolled | Last Recorded Use |
| --- | --- | --- | --- | --- |
| Primary USB Key | FIDO2/WebAuthn | Active | 2026-01-02 | 2026-01-18 |
| Phone Passkey | WebAuthn | Active | 2026-01-05 | No data yet |
| Backup Code App | TOTP | Active | 2026-01-06 | 2026-01-12 |
| Lost Key | FIDO2/WebAuthn | Revoked | 2025-12-20 | No longer accepted |

Dates and methods are hypothetical. **"No data yet" does not equal "never used"** if the system does not log usage completely or experienced logging gaps.

The UI should provide:

- Method type labels clearly distinguishable via **text**, not color or icons alone.
- Explicit statuses; never say "deleted" if the verifier has not revoked it.
- Enrollment/last-used details when reliable and meaningful.
- **Rename**, **add**, and **revoke** actions per permissions and policy.
- Warnings about the impact of removing the final method.
- Links to security history or reporting unfamiliar methods.
- Keyboard navigation, screen-reader support, and plain phrasing.
- Never display old TOTP QRs, seeds, private keys, recovery codes, or unnecessary sensitive data.

**Sensitive operations like adding, deleting, or replacing methods** may require recent reauthentication. Being signed in does not automatically grant credential-management rights to whoever holds the session.

## 10. Inventory Access Permissions and Data Scope

The authenticator inventory is account-security data and must not be public.

Core requirements:

1. **Account owners** see only inventories of accounts they are authorized to manage.
2. **Authorized administrators** see only info needed for their duties, without default rights to view every secret.
3. **Support agents** may need limited status and action history, never private keys or OTP seeds.
4. **APIs** must enforce server-side authorization for reads, renames, and revocations—never just hiding frontend buttons.
5. **Tenant scope** must be part of access checks when one system serves multiple organizations.
6. **Masking/redaction** must apply consistently across UI, exports, and logs.

Common flaw example: an API accepts `account_ref` from the URL and returns the inventory to any signed-in user. That is an object-level authorization flaw; strong login MFA **cannot fix** it.

In organizations with a centralized IdP, clarify **which system is the source of truth** for credentials. Relying party apps must not let users "revoke" an IdP-managed method if that only hides a row inside the app.

## 11. How Does Change History Differ from Current Inventory?

The inventory is a **snapshot of current state**. History is the sequence of **events that occurred**.

Example:

```text
09:00  Started enrolling new security key
09:02  Verified key and activated
10:15  User changed label to "Backup Key"
11:30  User reported key lost
11:35  Credential revoked at verifier
```

Current inventory only shows "Backup Key — REVOKED." Yet investigations need to know **when the credential was added, how it was renamed, which session/actor did it, whether approval occurred, and when revocation took effect**.

Two principles:

- **Never overwrite history by mutating current records.** Keeping only the latest label erases old names and rename requests.
- **Never treat logs as the sole enforcement source for current state.** The verifier must still check authoritative credential records and active policy.

## 12. Events Worth Recording

A typical event catalog includes:

| Event | When Does It Occur? | Investigative Value |
| --- | --- | --- |
| `factor_enrollment_started` | Enrollment request created | Spots repeated or unusual requests |
| `factor_enrollment_verified` | New method proved control | Separates initiation from completion |
| `factor_activated` | Credential activated | Pinpoints when sign-in capability began |
| `factor_label_changed` | Display name changed | Traces concealment or confusion |
| `factor_suspended` | Temporarily locked | Explains why authentication was denied |
| `factor_reactivated` | Restored from suspension per policy | Evaluates authority to re-enable |
| `factor_revoked` | Credential revoked | Matches when verifier stopped accepting it |
| `factor_replaced` | New credential replaced old credential | Links two lifecycle events |
| `recovery_initiated` | Access recovery started | Detects anomalous resets |
| `recovery_approved` | Recovery approved | Traces approval proof/workflow |
| `security_notification_queued` | Alert requested | Never confuse "queued" with "received" |

A **successful authentication** may also update `last_used_at` or emit a separate security event, yet should not be treated as an **enrollment change**. Depending on scale, usage logs and credential-management history may be stored/aggregated separately.

### Fields Worth Including in Events

| Field | Purpose |
| --- | --- |
| `event_ref` | Unambiguous event ID |
| `timestamp` | Service-side timestamp with explicit time zone |
| `account_ref` and `tenant_ref` | Affected subject/organization |
| `credential_ref` | Associated authenticator |
| `event_type` | Action that occurred |
| `actor_ref` and `actor_type` | Self-service user, authorized staff, or system process |
| `session_ref`/`request_ref` | Correlates with request flow when needed |
| `result` | Success, denied, or failed |
| `reason_code` | Non-secret policy reason |
| `previous_state`/`new_state` | State transition if applicable |
| `approval_ref` if needed | Reference proof for approval or recovery |

Not every event needs every field. For example, a **rejected label-edit attempt** may have no `new_state`, yet remains valuable for detecting abuse.

## 13. Example Event History and Final State

Illustrative event record:

```yaml
event_ref: "evt-1002"
event_type: "factor_label_changed"
timestamp: "2026-01-03T11:20:00Z"
tenant_ref: "tenant-demo"
account_ref: "acct-example-042"
credential_ref: "cred-a1"
actor_type: "account_owner"
actor_ref: "acct-example-042"
session_ref: "session-ref-example"
result: "success"
previous_label: "NFC Key"
new_label: "Backup NFC Key"
```

Once renamed, the current inventory shows **the new label**. History retains the change details per retention policy.

For a revocation action:

```yaml
event_ref: "evt-1003"
event_type: "factor_revoked"
timestamp: "2026-01-05T14:00:00Z"
tenant_ref: "tenant-demo"
account_ref: "acct-example-042"
credential_ref: "cred-a1"
actor_type: "account_owner"
actor_ref: "acct-example-042"
result: "success"
previous_state: "ACTIVE"
new_state: "REVOKED"
reason_code: "reported_lost"
```

Neither event above **contains credential secrets**. When displaying history to users, the system may redact certain session/device metadata to protect privacy.

### State and Events Must Stay Consistent

Example revocation sequence:

1. Verify session, permissions, and required authentication level.
2. Identify credential via trusted ID.
3. Apply state change so verifier stops accepting the credential.
4. Record a durable event or ensure reliable event emission.
5. Return accurate actual state to user; send alerts per policy.

If state and logs live in two systems, design a **transactional outbox** or equivalent pattern to avoid "revocation succeeded but audit trail lost." Never report `REVOKED` before the actual action takes effect.

For high-security operations, explicitly decide how to handle audit-component unavailability: never silently drop trails just for speed, yet consider emergency procedures to block compromised credentials. Response policies must define this scenario upfront.

## 14. Tamper Resistance and History Viewing Limits

History is useful when it preserves **integrity, traceability, and appropriate retention**.

Measures to consider:

- Allow appending events only through controlled services; never let users edit recorded history.
- Separate log-viewing permissions from credential-modification permissions; restrict support staff access.
- Stamp timestamps from trusted service clocks using a uniform format like UTC.
- Protect integrity via controlled storage, delete/edit restrictions, versioning, or tamper-detection mechanisms proportional to risk.
- Control history access and exports; audit sensitive admin actions too.
- Ensure logs contain no passwords, TOTP seeds, OTPs, private keys, recovery codes, or raw cookies.
- Set retention periods and deletion/segregation workflows per privacy, legal, and business mandates.
- Clarify that an event being **logged** differs from a notification being **received** by the user.

Hash chains, signatures, or append-only stores help detect tampering, yet **do not secure the system by themselves** if signing keys, admin rights, or event producers are compromised. Assess the entire logging pipeline.

### Do Not Retain Data Forever "To Be Safe"

MFA management history touches an individual's usage habits and security posture. Over-retaining or over-sharing creates privacy risks.

In particular, details such as IPs, devices, geolocation info, self-chosen names, or recovery methods should be bounded by **processing purpose, access rights, and retention limits**. "Security" is not an automatic excuse to retain all metadata indefinitely.

## 15. Scenario: Adversary Renames an Entry to Hide an Unfamiliar Method

Suppose an adversary hijacks an account session and enrolls an extra passkey. They then rename the unfamiliar passkey to "My backup key."

If the UI shows only labels, the user may mistake it for a familiar method. Defenses must not rely solely on label inspection.

**Inventory must also show:** credential type, enrollment date, status, and safe distinguishing references. **History must record:** when the passkey was added, which actor/session did it, when the label was edited, and whether reauthentication occurred beforehand.

**Response upon suspected compromise:**

1. Verify alerts via official channels without clicking suspicious links.
2. Inspect inventory and history rather than trusting display names alone.
3. Revoke the unfamiliar credential at the verifier.
4. Evaluate sessions/tokens and recovery channels that may be compromised.
5. Audit business actions during the affected window.
6. Recover the account and strengthen enrollment, alert, and audit controls.

Changing passwords **may be insufficient** if the unfamiliar passkey stays active. History does not remove risk on its own either; it supports investigation and proves the attack path.

## 16. Scenario: Device Lost Without Knowing Which Credentials Reside on It

A user says: "I lost my work phone—please delete every method on that phone."

The inventory lists three entries: "Phone Passkey," "Backup TOTP," and "USB Security Key." The catch is that label data **does not prove accurately which credentials sit on which device**.

The handling workflow should:

1. Authenticate the requester per lost-device policy.
2. Inspect each credential and metadata source, not just labels.
3. For synced passkeys, assess **exposure of the sync account and lost device**, rather than assuming deleting one list item wipes every device copy.
4. For TOTP, if the secret could have been copied or exposed, revoke the credential and issue a new secret via a protected enrollment flow.
5. For truly lost hardware keys, revoke the corresponding credential and check backup methods.
6. Check active sessions and recovery channels commensurate with risk.
7. Record revocation history, reason, actor, and effective timestamp.

The goal is not deleting as much as possible. The goal is **revoking the at-risk authentication capability** while preserving legitimate access for the account owner whenever safe.

## 17. Synchronization Across Systems and IdP

In enterprises, the MFA inventory may reside at the **Identity Provider (IdP)** while applications receive only authentication outcomes.

Clarify:

- Which system is the **source of truth** for each credential?
- Does the app UI show live data or a stale/cached view?
- Upon IdP revocation, do apps still trust previously issued sessions?
- Can one credential serve multiple federated services or only one RP?
- Which correlation identifiers link IdP history and application history?
- How are tenants sharing the same display email kept isolated?

If an app UI deletes only a local inventory row while **the IdP still trusts the credential**, that is not safe revocation.

Conversely, when an app relies purely on an IdP, the app **need not** hold rights or capability to display every credential detail. It may need to direct users to the official IdP management page or sync only authorized attributes.

### Identifier Note

Never use email alone as the linking key for credentials in multi-tenant or multi-IdP environments. Stable identifiers must be verified within the exact **issuer/tenant/account namespace**. Display names, emails, and method labels can change; never use them to resolve target accounts.

## 18. Inventory, Label, and History Test Suite

Execute tests using **authorized test accounts and environments**; never collect secrets from real users.

| Case | Action / Condition | Expected Result |
| --- | --- | --- |
| T01 | Account owner opens inventory | Sees only methods they are authorized to view |
| T02 | User A swaps account ID to B in API call | Cannot read/edit B's inventory |
| T03 | Two tenants share same display email | Credentials never mix into the other tenant |
| T04 | Enrollment started but unverified | New entry stays `PENDING`, unusable for sign-in |
| T05 | Enrollment completes validly | Credential becomes `ACTIVE` with matching event |
| T06 | Label edited | Credential ID, type, keys, and rights unchanged; history logged per policy |
| T07 | Two methods share identical label | UI still safely distinguishes them |
| T08 | Label holds special chars or HTML/script | Rendered strictly as text; no code execution |
| T09 | Fake label "verified by administrator" | Never treated as certification metadata |
| T10 | Multiple rapid label edits | History preserves event order and accurate final state |
| T11 | User revokes credential | Verifier rejects old credential, not just UI hide |
| T12 | Revocation concurrent with auth or rename | Consistent state decision; never revives credential |
| T13 | Revocation command retried due to network timeout | No corrupted state or reactivation |
| T14 | Account uses synced passkey | Does not fabricate physical device list without proof |
| T15 | TOTP succeeds from copied secret | Never claims to know which physical phone generated code |
| T16 | Credential has no usage logs yet | Shows "no data yet" accurately without guessing |
| T17 | Support agent views inventory | Sees only authorized fields, zero secrets |
| T18 | History viewing UI | Exposes no session tokens, OTPs, seeds, recovery codes |
| T19 | Account deleted/suspended | Inventory and verifier obey lock policy |
| T20 | Audit connection interrupted during revocation | Applies designed durability/fallback; never drops trail silently |
| T21 | Method renamed after already REVOKED | Does not make credential accepted again |
| T22 | Admin acts on user's behalf | Accurately logs actor, target account, and authority/approval |
| T23 | User reports unfamiliar method | Can trace addition, renames, and revocation timestamps |
| T24 | Notification queued yet delivery failed | Never logs "notification received" without proof |

**Test evidence** should include verifier credential state, redacted API responses, audit events, and secret-free UI screenshots. Seeing "Deleted" in the frontend alone does not prove revocation succeeded.

## 19. Pre-Implementation Design Checklist

- [ ] Inventory clearly separates **credentials, devices, contact channels, and recovery methods**.
- [ ] Each credential has a stable internal ID bound to the exact account and tenant.
- [ ] Clear lifecycle states exist; `PENDING` cannot authenticate and `REVOKED` is rejected by verifier.
- [ ] Labels are **display data**, never used for security decisions or primary identification.
- [ ] Labels treated as untrusted input, blocking HTML/script execution and UI spoofing.
- [ ] UI distinguishes duplicate-labeled entries using type, status, and trustworthy metadata.
- [ ] Metadata sources classified: **verified**, **user-declared**, or **estimated**.
- [ ] Never fabricate physical device lists from synced passkeys or TOTP generators.
- [ ] `last_used_at` clearly defined, nullable, and updated only from valid evidence.
- [ ] Reading/editing inventory enforces server-side authorization, including multi-tenant isolation.
- [ ] Adding, replacing, and revoking methods enforce risk-appropriate reauthentication/step-up.
- [ ] Revocation takes real effect at verifier; handles races, retries, and durable state updates.
- [ ] History captures **who, did what, to which credential, when, and with what outcome**.
- [ ] Renames, enrollments, recoveries, and revocations carry proper correlated events.
- [ ] Audit trails have read/edit/delete protections and appropriate retention policies.
- [ ] Never store private keys, live OTPs, TOTP seeds, secret QRs, or recovery codes in inventory/logs.
- [ ] Alerts on sensitive changes go to pre-trusted channels per policy.
- [ ] Fast paths exist to detect, report, and revoke unfamiliar methods.
- [ ] Tested authorization flaws, malicious labels, replay, concurrency, and audit inconsistency.

## 20. Applied Exercises

**Exercise 1 — Designing an Inventory.** An account has two FIDO2 keys, one synced passkey, and one TOTP. Draft an inventory table with internal ID, display name, type, status, enrollment time, and confidence level of device info. Explain why row count does not equal physical device count.

**Exercise 2 — Distinguishing Names and Identifiers.** Two methods share the label "Backup key." Propose how the UI distinguishes them without leaking secrets. Specify which field may serve as the key for revocation.

**Exercise 3 — Protecting Labels.** Someone tries setting a label containing HTML syntax or the name "Verified device." Propose input validation, rendering rules, and how to distinguish metadata sources.

**Exercise 4 — Last Used.** Both a synced passkey and a TOTP have `last_used_at`. Describe accurately what the service truly knows, conclusions that must not be drawn, and UI phrasing.

**Exercise 5 — Event History.** Create an event sequence for adding a key, renaming it twice, suspending, and revoking it. Indicate which events alter authentication rights and which alter only display.

**Exercise 6 — Tamper Resistance.** A support agent can view inventories. Design access controls so they cannot alter history or read TOTP seeds, yet can still assist users who lost a key.

**Exercise 7 — Concurrency.** When a user submits a revocation twice while a login request using that credential arrives near-simultaneously, explain state-handling principles preventing credential "resurrection."

**Exercise 8 — Multi-Tenant.** Two organizations have users sharing the same display email. Design account/tenant/credential keys to avoid exposing inventories or misbinding events.

**Exercise 9 — Lost Phone Scenario.** A user loses a device holding a synced passkey and TOTP. Propose steps to assess impact, revoke, re-enroll, and log history without assuming only one phone holds the credentials.

**Exercise 10 — Testing.** Pick eight cases from Section 18; document preconditions, actions, verifier outcomes, inventory contents, and expected events. Use test accounts/data only.

### Self-Assessment Questions

1. How does an authenticator inventory differ in purpose from change history?
2. Does one credential always map to one physical device?
3. Why can `display_label` never serve as primary key or authorization basis?
4. Does a user-set label "Verified key" prove trustworthiness?
5. Why must `PENDING` never be usable for sign-in?
6. After the UI says "deleted," what must be verified at the verifier?
7. Why do synced passkeys make physical device labels misleading?
8. Does a successful TOTP tell the service which phone generated the code?
9. How should `last_used_at` be interpreted when log sources are incomplete?
10. What value does rename history provide when investigating an unauthorized credential?
11. Which audit fields identify who revoked a factor?
12. Why should seeds, private keys, or recovery codes never enter logs?
13. Which identifiers must multi-tenant inventory UIs check for authorization?
14. If a session is hijacked and the attacker renames an entry, what detection helps?
15. Does a "queued" notification prove the user received the alert?
16. During concurrent revocation and authentication, what state principle must hold?

## 21. Takeaways

- **Inventory** tells which credentials are linked to the account; **history** explains the events that produced that state.
- **Identification labels are conveniences for humans**, not proof of device type, owner, or assurance level; technical IDs must be stable and protected.
- **One credential is not always one device.** Especially for synced passkeys and TOTP, the system may not know exactly which physical device holds authentication capability.
- **States must take effect at the verifier:** real revocation differs from renaming or hiding a UI row.
- **Every sensitive change needs authorization checks, reauthentication when appropriate, and auditing**, including helpdesk actions.
- **History is valuable when accurate, consistent, protected, and not over-collected**; never store authentication secrets in inventories or logs.
- **Good design helps users spot unfamiliar methods, revoke the exact lost method, and maintain safe recovery** without relying on misleading names.
