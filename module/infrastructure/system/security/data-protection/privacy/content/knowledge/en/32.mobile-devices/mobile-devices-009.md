# Lost Devices and Data Risk

A phone left in a car, an employee tablet stolen, or a misplaced work device can put personal data into unauthorized hands. Even when server databases are well protected, a mobile device may still hold active login sessions, offline-synced data, photos, documents, notification previews, and access keys. A single lost device can therefore lead to unauthorized access, exposure of many people's information, or fraudulent transactions performed in the owner's name.

The lesson **"Lost Devices and Data Risk"** belongs to the **Mobile Applications and Devices** chapter of the `SECURITY_DATA_PROTECTION_PRIVACY` module. The focus is applying **Privacy by Design** across the entire personal data lifecycle: minimal collection, purpose specification, bounding on-device storage, protecting data in use and when control is lost, transparent notice, handling data subject requests, proper sharing authorization, and conducting privacy impact assessments when needed.

After this lesson, learners will be able to:

- Identify data exposure paths when a device is **lost, stolen, or falls into someone else's hands**, even while locked.
- Distinguish risks tied to local storage, login sessions, notifications, backups, and account sync.
- Design protective layers across **OS, application, server, and operational procedures**.
- Explain limitations of screen locks, encryption, biometrics, remote wipe, and session revocation.
- Build incident response, testing, and personal data impact assessment scenarios for lost devices.

## 1. How Is a Lost Device Both a Security and Privacy Event?

**Device loss** occurs when the owner or managing unit loses physical control of a device. Loss does not automatically prove data was accessed, yet creates a **threat scenario requiring assessment**. Severity depends on device lock state, data present, protections, account reachability, and elapsed time since loss.

| Scenario | Finder / Thief Reachability | Risks to Inspect |
| --- | --- | --- |
| Device locked, strong passcode, properly configured encryption | Reading lock-protected data may be hard; other info paths still exist | Notification previews, passcode guessing, off-device copies, synced accounts |
| Device lost while unlocked | Immediate use of apps and active sessions | Reading data, executing actions, exporting records, changing security settings |
| Weak passcode or shared among multiple users | Others may know or guess unlock credentials | Access to local data, signed-in accounts, in-app authentication |
| Device lost while offline | Cannot receive remote lock/wipe commands until reconnected, depending on system capability | Offline data and tokens remain on device; erasure cannot be confirmed |
| Organization-managed device | Policies, locks, revocation, and wipe can apply via management tools | Actual management scope, command enforcement timing, user privacy |
| Personal device used for work (BYOD) | Organization may control only work data or in-app accounts | Mixing personal and work data; risk of accidentally wiping personal data |
| Device sold/gifted without proper wipe | New holder has ample time to inspect leftover data | Unlogged-out apps, downloads, SD cards, backups, and synced accounts |

A locked device's safety cannot be judged merely by a padlock icon. For example, an encrypted phone snatched **while unlocked** poses a different risk profile from a powered-off phone with a strong passcode. Device management policies also vary by OS version and configuration.

### Distinguishing Three Types of Impact

1. **Confidentiality breach:** strangers view addresses, transaction details, medical records, personal photos, or other users' data.
2. **Integrity compromise:** strangers alter delivery addresses, modify account details, or submit fraudulent requests.
3. **Availability disruption:** users lose access to services, lack data to complete work, or get locked out of accounts.

This lesson focuses on **privacy and personal data**, while the other two impacts help evaluate full consequences.

## 2. What Data Can Remain on the Device?

A mobile app does more than "render API responses". It can retain copies in forms engineering teams easily overlook.

| Location / Mechanism | Examples of Persisting Info | Control Direction |
| --- | --- | --- |
| Local databases and files | Customer lists, order histories, addresses, unsent form inputs | Store only required fields, enforce retention limits, encrypt appropriately, delete when purpose ends |
| Caches and offline data | Profile photos, document contents, delivery lists, work maps | Limit granularity, offline usage windows, and viewing after permission revocation |
| Auth data | Refresh tokens, session cookies, app keys, saved credentials | Store in platform secret facilities, bind permissions, support server-side revocation |
| Push notifications & lock screen content | OTPs, customer names, message previews, appointments, transaction statuses | Omit sensitive info from lock screen alerts; configure preview visibility |
| Clipboard and sharing mechanisms | Account numbers, note contents, photos, or links | Avoid auto-copying PII; restrict sharing and persistence when appropriate |
| App snapshots and multitasking switcher | Screens showing personal info visible in app switcher | Obscure sensitive content when backgrounding; check OS behavior |
| Logs, crash reports, analytics | User IDs, emails, tokenized URLs, PII-containing requests/responses | Minimize at source, keep secrets out of logs and unnecessary third-party transfers |
| Exported or downloaded files | Profile PDFs, customer CSVs, ID photos, invoices | Control download rights, storage paths, lifetimes, and external sharing |
| Backups and sync | Cloud copies of app data, photos, files, or configs | Define what enters backups, encryption mechanisms, and restore behavior |
| Memory cards and shared storage | Files saved outside app-private sandboxes | Keep sensitive data out of spaces readable by multiple apps or users |

**Temporary data is still data needing protection.** A file cached for only a few hours can still be accessed if the phone is lost during that window. Account for copies created by the OS, third-party libraries, and sharing features as well.

### Asking the Right Questions About Data

- Do users or staff actually need **record-level data** off the server, or only live viewing while connected?
- If a phone is lost **right after syncing**, how many other people have their data sitting on that device?
- Which fields need not appear offline—such as ID numbers, internal notes, or exact addresses?
- Is data in exports or shared storage still protected by the app's logout mechanism?
- When a user requests data deletion, are local and synced copies handled within applicable scope?

## 3. Threat Model by Device State

No single "lost-device mode" covers all cases. Evaluate at least:

1. **Lock state:** locked, unlocked, freshly rebooted, or unlocked at least once since boot.
2. **Account reachability:** does the app require re-auth for sensitive actions, how long do sessions last, are refresh tokens stored?
3. **Connectivity:** online, offline, or intermittent; can it receive management commands?
4. **Data volume:** one individual, a group of customers, or an entire work dataset cached?
5. **Owner role:** customer, courier, physician, support agent, administrator.
6. **Hardware/software protections:** updated OS version, lock screen policy, encryption, key protection, MDM config.
7. **Potential accessor:** casual finder, someone knowing the passcode, fraud-motivated actor, or colleague who previously shared the device.

For example, a support agent's phone with a **strong device passcode** still poses high risk if the app is open, thousands of customer records are downloaded, and exporting requires no re-authentication. Conversely, an app that caches no PII, holds no active session, and shows only generic alerts carries a smaller blast radius.

**Do not treat biometrics as magic:** fingerprint or face unlock is typically a convenient gating mechanism built atop OS protections. It does not automatically encrypt every app file or stop someone holding an already-unlocked app from reading data.

## 4. Privacy by Design: Minimize Data Before Protecting Data

The first defense is **not putting fields onto the device unless the app truly needs them**. Encryption, MDM, and remote wipe help, yet all carry prerequisites and limits.

| Design Decision | Implementation | Value When Device Is Lost |
| --- | --- | --- |
| **Do not download full datasets** | Paginate, query by task/role, cap record counts | Shrinks number of affected subjects if device is accessed |
| **Fetch only needed fields** | API returns initials or reference codes instead of full profiles | Lowers sensitivity of cached data |
| **Limit offline work** | Sync only assigned tasks with expiry windows | Prevents one device from accumulating unbounded history |
| **Mask info by default** | Conceal phone numbers or IDs; reveal only on authorized task action | Limits exposure on screens, alerts, and snapshots |
| **Shorten retention** | Purge caches after task completion, session end, or expiry | Shrinks data exposure window |
| **Segregate data** | Work containers carry separate governance; no auto-copying to personal apps | Improves ability to revoke and erase work data |
| **Restrict export rights** | Disallow bulk exports when only per-task viewing is needed | Reduces PII files outside app control |

**Example:** a driver app needs only stops in the current shift. Syncing 12 months of full delivery history—names, phone numbers, addresses—creates risk by design, regardless of screen locks.

## 5. Defense Across Four Layers

~~~mermaid
flowchart TB
    A[Device and OS<br/>Screen lock, encryption, updates] --> B[Application<br/>Minimal storage, proper encryption, UI masking]
    B --> C[Server and Sessions<br/>Authorization, re-auth, token revocation]
    C --> D[Operational Procedures<br/>Loss reporting, support, revocation, notifications]
    D --> E[Reconciliation & Incident Learning<br/>Testing, policy updates]
~~~

### 5.1. Device and Operating System

- Enforce screen locks matching sensitivity: strong passcodes, auto-lock timeouts, and restricting weak unlock methods for the risk level.
- Use platform-supported **device encryption**, regular security updates, and actual config verification.
- For managed devices, deploy **Mobile Device Management (MDM)** or app management to enforce policies, inventory devices, revoke access, and handle loss.
- For personal devices, clearly define management boundaries and stored work data types without imposing unnecessary control over employees' personal files.

**Limitation:** full-device encryption defends against certain offline attacks while locked and key-protected. If someone unlocks the phone or steals it while the app is open, the app decrypts and displays data normally.

### 5.2. Application and Local Data

- Store tokens/secrets in **OS-provided key and credential stores** (e.g., iOS Keychain or Android Keystore paired with proper storage), rather than embedding in code or plain configs.
- Choose key/data accessibility classes matching background needs while locked; avoid granting broader decryption windows than necessary.
- Consider **app-level encryption** for sensitive offline datasets; never place keys next to ciphertext in easily readable form.
- Purge caches when purpose ends; protect app-private folders; control exports, shared storage, clipboard, and multitasking previews.
- Keep PII out of debug logs, crash reports, analytics, and URLs; audit third-party libraries and SDKs.
- Show only minimal notification text on lock screens; gate details behind authentication.

**Note:** Keychain, Keystore, or local encryption protect specific items under specific conditions; they **do not guarantee all caches are encrypted**, replace server authorization, or exempt backup reviews.

### 5.3. Server and Session Management

- Grant **least privilege** by role and task; enforce server-side authorization on every data fetch.
- Track sessions per device where appropriate so users can inspect and **log out a lost device** without necessarily signing out all others.
- Support revoking refresh tokens, device access, and related sessions; require re-authentication for high-sensitivity actions.
- Use reasonable access token lifetimes plus session state checks/denylists or introspection when **near-immediate revocation** is required.
- Log auth and anomalous activity with minimal data; avoid collecting extra unneeded personal details.
- Ensure network outages do not allow an app holding an old token to keep **downloading new data** indefinitely.

A **self-contained JWT access token** generally continues working until expiry if servers verify only signatures and expiration without checking session state. Revoking a refresh token only blocks minting new tokens; it does not automatically invalidate issued access tokens. Revocation mechanisms must therefore be designed and tested against target enforcement latencies.

### 5.4. Human and Operational Procedures

- Provide simple loss-reporting channels that work even when the user lacks the device for normal 2FA.
- Maintain identity verification alternatives before altering access, preventing impersonators from triggering wipes or account takeovers.
- Define decision makers, authorized tools, escalation triggers to security/privacy teams, and minimal evidence retention.
- Distinguish **misplaced device**, **suspected unauthorized access**, and **confirmed data leak**. Each level carries different actions and assessment duties.

## 6. Commonly Overlooked Leakage Paths

### 6.1. Lock Screen Notifications

"Lab results ready" reveals less than full names, diagnoses, and numeric results. Likewise, OTPs shown on lock screens can be read by anyone holding the phone. Use generic alerts and require opening an authenticated session to view sensitive details.

### 6.2. Open Apps and Multitasking Switcher

Pages showing ID numbers or patient records can remain visible in app-switcher previews. Verify screen-masking on backgrounding, suitability of screenshot-blocking where platform-supported, and limits of management tools. Never rely solely on screenshot blocking, as external cameras can still photograph screens.

### 6.3. Downloads, Shares, and Third-Party Apps

A PDF exported from the app can persist in Downloads or sync services beyond "app logout" control. Design export flows with user confirmation, destination warnings, download link expiry, and file access controls. For sensitive workflows, restrict or disable exports upfront.

### 6.4. Cloud Sync and Backups

Wiping a phone does not guarantee erasing copies in cloud backups, email, file apps, or enterprise archives. Know **who governs each copy**, retention periods, restore privileges, and deletion workflows. Never promise remote wipe deletes data copied outside managed boundaries.

### 6.5. Tokens, Keys, and Account Recovery Channels

If the device receives password-reset emails and SMS messages, someone holding an unlocked phone can abuse those channels. Response actions may include revoking email sessions, rotating auth factors, reviewing trusted devices, and updating recovery methods. Assess linked accounts, not solely one business app.

### 6.6. Pseudonymous Data and Persistent IDs

An order ID or customer ID replacing a name can still link back to profiles. Combining delivery stops, route histories, and timestamps exposes routines or personal identities. Protect pseudonymous data according to real linkage context.

## 7. Responding to a Lost Device Report

Response should start by **cutting off new access** and assessing data residing on the device, while recording investigative steps.

~~~mermaid
flowchart TD
    A[Receive lost device report] --> B[Verify reporter and identify device]
    B --> C[Revoke sessions, tokens, and permissions per risk]
    C --> D{Device management solution exists?}
    D -- Yes --> E[Lock or wipe managed data per policy]
    D -- No --> F[Guide user to lock account and use Find My Device]
    E --> G[Assess data and access indicators]
    F --> G
    G --> H{Risk to personal data?}
    H -- Yes --> I[Escalate to response workflow and assess privacy duties]
    H -- Unclear --> J[Continue limited verification and monitoring]
    I --> K[Remediate, notify if required, and review]
    J --> K
~~~

### 7.1. Operational Steps

1. **Intake and verification:** record reported loss time, device type, expected lock state, accounts/apps used, alternate contact; never ask reporters for passwords, OTPs, or unneeded personal data.
2. **Prevent further access:** invalidate device-bound sessions and refresh tokens, audit permissions across linked services; force re-auth where appropriate. Temporarily suspend sensitive features if risk is high.
3. **Protect accounts and recovery channels:** rotate exposed credentials, check email sessions and trusted devices; guide users to platform find/lock tools when valid.
4. **Evaluate remote lock / wipe:** execute per admin authority, device ownership, BYOD policy, authorized approval, and risk. Track command state: sent, received, executed, or unverified.
5. **Inventory potentially affected data:** data types, record counts, last sync time, offline-viewable data, exports, and displayed notifications.
6. **Check access indicators:** review logins, API activity, data downloads, and anomalies within authorized logs; distinguish normal usage from suspicious indicators.
7. **Assess privacy obligations:** coordinate with incident response teams to gauge impact and notify affected parties or authorities when required by law.
8. **Safe work recovery:** issue replacement devices or access methods, verify identity, provision fresh sessions, and review permissions before re-syncing data.
9. **Follow-up and improvement:** verify revoked permissions took effect, review detection gaps, and update sync, caching, and training policies.

**Do not wait for proof of malicious access before revoking sessions** when a credible high-risk loss report arrives. Conversely, do not label every lost device a confirmed data breach; evaluate actual evidence and impact.

## 8. Remote Wipe: Useful Yet Limited

**Remote wipe** sends commands to erase data or reset a device via a management platform. Outcomes depend on OS, management tool, connectivity, and granted permissions. Offline devices may not receive commands; devices whose data was copied earlier cannot have those copies recalled by later wipe commands.

| Measure | What It Addresses | Limitations |
| --- | --- | --- |
| Remote device lock | Reduces ongoing usage if command applies | Not guaranteed while offline or if accessed beforehand |
| Full device wipe | Removes data on managed device per platform capability | Can affect personal data; misses exported data/cloud backups |
| Work container wipe | Revokes work data on BYOD devices within tool support | Does not control external copies or prior photos |
| Server session/account revocation | Blocks or limits service access once effective | Already-downloaded data remains; self-contained access tokens may stay valid until expiry if unchecked |
| App cache wipe on reconnect | Shrinks local copies once app executes command | Unenforced before reconnect; does not replace storage encryption |

### BYOD and Employee Privacy

For **Bring Your Own Device**, organizations must disclose management scope upfront: what data is governed, what can be wiped, who can trigger wipes, and impacts on personal data. If tools support wiping **work profiles/containers** without touching personal photos, contacts, or apps, prefer the less intrusive option matching risk. Full-device wipe authority should never be assumed merely because a work app logged in once.

### Do Not Confuse "Command Sent" With "Data Erased"

Management consoles may show "command sent" upon queuing a request without confirming device receipt or execution. Operational evidence must distinguish **requested**, **executed**, and **verifiable**, updating risk assessments for uncontactable periods.

## 9. Designing Per-Device Session Revocation and Access Control

One risk-reduction pattern binds sessions to a **server-managed session/device ID**, protecting that metadata as linkable data and allowing targeted revocation upon loss.

Conceptual flow example:

~~~text
User reports lost phone
        |
        v
Verify identity via alternate method
        |
        v
Mark device-session = REVOKED on server
        |
        +--> Stop issuing new refresh/access tokens for this session
        |
        +--> API checks session status on sensitive requests
        |
        +--> Revoke linked tokens/devices per system capability
        |
        v
Record outcome and require re-auth on replacement device
~~~

### Server-Side Access Check Example

The following **simulated Python logic** illustrates authorization checks after session revocation. It is not a production-ready authentication system:

~~~python
from dataclasses import dataclass


@dataclass
class SessionRecord:
    session_id: str
    subject_id: str
    revoked: bool


def may_read_private_profile(
    authenticated_subject: str,
    session: SessionRecord | None,
    requested_subject: str,
) -> bool:
    if session is None or session.revoked:
        return False
    if session.subject_id != authenticated_subject:
        return False
    return requested_subject == authenticated_subject


def test_lost_device_session_cannot_read_profile():
    lost_session = SessionRecord(
        session_id="session-demo-lost",
        subject_id="user-demo-042",
        revoked=True,
    )
    assert not may_read_private_profile(
        authenticated_subject="user-demo-042",
        session=lost_session,
        requested_subject="user-demo-042",
    )


def test_user_cannot_read_another_person_profile():
    active_session = SessionRecord(
        session_id="session-demo-active",
        subject_id="user-demo-042",
        revoked=False,
    )
    assert not may_read_private_profile(
        authenticated_subject="user-demo-042",
        session=active_session,
        requested_subject="user-demo-099",
    )
~~~

In real systems, **authenticated_subject** must come from trusted server authentication, and **session** must be looked up via verified IDs/tokens rather than arbitrary client inputs. Check token expiry, signature/issuer/audience where applicable, revocation status, object-level authorization, and race conditions. Note this example does not protect data already downloaded previously.

A critical design choice is **maximum revocation propagation delay**: signature-only tokens may stay valid until expiry, whereas per-request session checks block earlier at the cost of availability and latency considerations. Set targets by sensitivity and test empirically.

## 10. Practical Scenario: Courier Loses Work Phone

Suppose a delivery app syncs 80 active orders offline. Each holds recipient name, phone number, address, delivery notes, and status. The phone is lost mid-shift while the app screen may still be unlocked. The courier reports the loss 30 minutes later.

### Preliminary Assessment

| Question | Conclusion to Verify |
| --- | --- |
| Who might be affected? | Recipients in locally stored orders; do not extrapolate to all customers |
| What data may be exposed? | Names, phone numbers, addresses, and notes in the synced list |
| Was the device locked? | Must establish state and protections at loss time; do not guess |
| Are sessions still live? | Check refresh tokens, access token lifetimes, and revocation support |
| Can it be wiped remotely? | Verify MDM enrollment and connectivity to receive commands |
| Are there other copies? | Check exports, captured photos, shared storage, and backups in scope |
| Signs of post-loss access? | Inspect API/download audits rather than relying solely on login logs |

### Response Actions

Upon verifying the loss report, operations should revoke the related session and suspend order viewing rights for that device. If MDM or a managed work container exists, trigger lock/wipe per policy and monitor confirmation. Meanwhile, identify cached records and actions possible offline. Never paste all 80 customers into an incident ticket; record only **incident ID, count, field types, and controlled evidence locations**.

### Design Improvements

- Sync **only shift-assigned orders in scope**; purge automatically upon completion.
- Keep phone numbers/addresses out of histories no longer needed offline; reveal details just in time for task execution.
- Minimize or appropriately encrypt caches and guard keys while locked.
- Hide detailed addresses on lock screens and multitasking snapshots.
- Let admins revoke sessions per device; verify list-refresh rights server-side.
- Define acceptable offline windows balancing operational needs and data risk.

This case shows **account revocation stops new downloads, yet cannot erase records already sitting on an offline phone**. Upfront data minimization and retention limits are therefore vital.

## 11. Testing Lost-Device Scenarios

Tests must run on **authorized test devices and accounts**. Use synthetic/canary data, keeping real data out of test logs and avoiding unsafe modes on production apps.

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| LOST-01 | Lock screen while viewing PII page | Sensitive content does not leak via notifications or lock screen |
| LOST-02 | Background app while viewing profile | App-switcher preview handled appropriately for sensitivity level |
| LOST-03 | Lose network right after syncing data | Only genuinely needed offline data is saved; bounded per design |
| LOST-04 | Report loss and revoke session while online | API calls from revoked session rejected within revocation target time |
| LOST-05 | Revoke while offline then reconnect | Cannot fetch new data; app handles revocation and cache per design |
| LOST-06 | Old access token unexpired after refresh revoke | API behaves per access-token revocation design; do not assume JWT signatures self-invalidate |
| LOST-07 | Unauthorized user attempts to open local data | Data protected by lock/encryption and absent from shared storage |
| LOST-08 | Generate PDF/CSV and log out | Verify where files remain and who can view; scope export and cleanup properly |
| LOST-09 | Send notification for sensitive event | Lock screen display stays minimal |
| LOST-10 | Send remote wipe while offline | System reports command state honestly; never logs "wiped" before verification |
| LOST-11 | Recover account on new device | User verified and re-authorized cleanly; lost device stays revoked |
| LOST-12 | BYOD device with work container | Only managed scope processed per policy; personal data untouched |
| LOST-13 | App crashes/logs while handling data | Logs, crash reporters, and analytics contain no personal canaries or secrets |
| LOST-14 | Execute data subject erasure request | Locate and process local, synced, and linked copies per disclosed scope |

### Recommended End-to-End Test Flow

1. **Prepare environment:** representative test device; sign in with test account and load tagged synthetic data.
2. **Map data:** record all copy locations: caches, DBs, files, notifications, logs, backups, and third-party sources.
3. **Test lock/backgrounding:** verify exposure across notifications, app switcher, and downloaded files.
4. **Simulate online/offline loss:** use a separate test device without harming user hardware; measure revocation latency and cache state.
5. **Test remote management:** distinguish sent, pending, and executed commands; document discrepancies if status lags.
6. **Verify recovery:** confirm fresh sessions can be issued to verified users while the lost device's session stays rejected.
7. **Collect minimal evidence:** record test session ID, timestamp, role, app version, and observed results; keep sensitive data out of public reports.

**Never declare "lost devices are completely safe" from a single test.** Limit conclusions to tested OSes, versions, configs, data classes, and checkpoints.

## 12. Privacy and Notification Responsibilities

A lost device can engage duties of **transparency, personal data protection, processor sharing, and data subject rights**, though exact obligations depend on law, contracts, and processing context. Organizations should pre-define workflows:

- **Impact assessment:** what data types, who might be affected, evidence of unauthorized reading vs. mere possibility, whether data was encrypted and keys uncompromised?
- **Coordination:** system owners, security, legal/privacy, device management, and data storage/processing partners.
- **Notifications when needed:** define triggers, deadlines, content, and recipients per applicable regulations; avoid asserting every lost device mandates identical notifications.
- **Mitigating user impact:** assist with credential rotation, session revocation, transaction reviews, notification adjustments, and self-protection steps.
- **Data subject rights:** ensure workflows handle valid access, correction, erasure, or other rights across managed copies.
- **Retention and deletion:** investigation records may also hold personal data; keep minimal evidence, restrict access, and set explicit retention limits.

If an incident poses high risk to health, financial, location, or vulnerable-group data, consider a privacy impact assessment per applicable criteria and procedures. Assess **sensitivity and potential harm**, not record counts alone.

## 13. Governance Metrics and Continuous Improvement

Track metrics helping product teams evaluate real-world protections:

| Metric | Meaning | Interpretation Caveats |
| --- | --- | --- |
| Share of devices meeting screen lock and security configs | Platform protection coverage on managed devices | Does not measure exported data or exposed sessions |
| Volume/rate of PII records synced offline | Potential exposure scope upon loss | Must weigh sensitivity, retention, and subject count |
| Time from loss report to session revocation | Speed of cutting off new access | Does not prove offline data was erased |
| Rate of confirmed lock/wipe executions | Verifiable success of remote actions | Distinguish pending from completed |
| Share of apps meeting notification/app-switcher masking | Coverage of on-screen exposure controls | Does not replace encryption and authorization |
| Incidents with caches exceeding purpose/TTL | Signals data minimization and retention gaps | Evaluate by feature rather than raw incident count |
| Stale devices holding active sessions | Session and device lifecycle risks | Distinguish active authorized devices from abandoned ones |

Collect only needed operational metrics; never over-monitor employees' personal locations or private activities merely to prove compliance. Transparency, purpose, and telemetry access controls are also part of Privacy by Design.

## 14. Case Study Exercises

**Exercise A – Risk Classification:** a front-desk tablet goes missing at 18:00. It has a passcode, yet the booking app stays signed in, caches 300 appointments, and displays guest names on notifications. IT sends a remote wipe at 18:20; the console shows only "pending".

Answer: (1) Can we conclude data was erased? (2) Which data sources must be audited? (3) What must happen to active sessions? (4) How can data on similar kiosk devices be minimized going forward?

**Hint:** "pending" does not prove erasure; revoke server sessions, audit offline data, notifications, and exports, and check granted permissions and access logs. Improve via shift-scoped minimal caches, auto-lock, masked notifications, record caps, and task-scoped access.

**Exercise B – BYOD:** an employee uses a personal phone to view work data via a managed app. The phone is lost while holding family photos and personal contacts. Management tools support **wiping the work container** or **wiping the full device**.

Select the appropriate action per policy, describe factors to verify beforehand, and explain solution limits. **Hint:** assess work-container wipe capabilities, risk level, and agreed authorities; prefer actions sufficient to protect work data with minimal impact on personal data, combined with session revocation. Never promise data is wiped while commands remain incomplete.

## 15. Pre-Release Mobile App Checklist

- [ ] Mapped data collected, stored locally, synced, backed up, and shared; each item has a clear purpose.
- [ ] Syncs only required fields, records, and durations; sensitive data is never cached indefinitely.
- [ ] Screen lock and device encryption assessed against risk; app adds supplementary protections where appropriate.
- [ ] Tokens/secrets use platform secret storage; never placed in logs, source code, shared storage, or exports.
- [ ] APIs enforce server-side authorization; lost-device sessions can be revoked within clear time targets.
- [ ] Tested limits of unexpired access tokens, offline states, and recovery post-loss.
- [ ] Notifications, multitasking previews, clipboard, logs, analytics, and crash reports do not leak excess info.
- [ ] Exported data and backups have defined owners, access controls, retention/deletion limits, and handling procedures.
- [ ] Processes exist for loss reporting, verification, revocation, impact assessment, remote lock/wipe, and recovery support.
- [ ] For BYOD, management scope, wipe conditions, and owner privacy are clearly disclosed.
- [ ] Tested across online/offline, locked/unlocked, backgrounded states, and remote wipe statuses.
- [ ] Defined incident responsibilities, data subject rights, notifications, and impact assessments per applicable law.

**Key takeaway:** when a phone or tablet is lost, what matters is not merely **whether the device is encrypted**, but **which data resided on it, who can view it, what authority the session holds, and how fast the organization can revoke access**. Upfront data minimization, layered defenses, and tested response procedures limit privacy impact even when the device is never recovered.
