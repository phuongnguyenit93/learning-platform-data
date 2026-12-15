# Device Revocation in the IAM Leaver Lifecycle

## Learning Objectives

After this lesson, learners can:

1. Explain why **device revocation** is an indispensable part of the **Leaver lifecycle** in the Joiner–Mover–Leaver (JML) model, beyond locking accounts and removing permissions.
2. Distinguish **physical asset retrieval**, **device access trust revocation**, **credential/session revocation**, and **data handling**; define separate completion criteria for each.
3. Identify the roles of HRIS, IAM/IGA, IdP, SSO, MDM/UEM, EDR, PKI, asset management systems, and target applications in the workflow.
4. Design a revocation flow based on effective timestamps, device types, risk levels, and asset ownership; properly handle corporate-owned, BYOD, shared, lost, or offline devices.
5. Perform controlled handling of certificates, keys, passkeys, MFA authenticators, tokens, SSO sessions, VPN, network access, and corporate data stored on devices.
6. Organize handover, evidence retention, data wiping, or reallocation in compliance with policy and relevant legal requirements.
7. Reconcile actual outcomes, retain audit logs, handle exceptions, and measure **residual access** after a user leaves the organization.

## 1. What Is Device Revocation in the Leaver Lifecycle?

**Leaver** is the stage where a person is no longer permitted to maintain their prior access relationship: employment termination, contract expiration, organizational departure, or loss of eligibility within a business scope. Authoritative HR sources provide the event and effective timestamp; IAM orchestrates access revocation across relevant systems.

**Device revocation** in this stage comprises two related but non-identical workstreams:

- **Physical asset retrieval and disposition:** reclaiming laptops, desktops, phones, physical security keys, hard drives, USBs, tablets, network gear, or other organization-issued assets; inspecting condition and updating asset custody.
- **Revoking device-based access capability:** blocking the device from still being used to log in, reach corporate VPN/Wi-Fi, or exploit certificates, tokens, sessions, cryptographic keys, or synchronized data.

For example, employee An leaves and returns their laptop to IT. Returning that machine **does not prove** An was signed out of SaaS apps on a personal phone, API tokens on a personal machine were revoked, or An's IdP account was locked.

Conversely, IAM may have locked An's account while the corporate laptop remains unreturned, holding local copies of sensitive data and offline credentials. Access revocation may have progressed, yet **asset management and data handling workflows remain open**.

### 1.1. Four Concepts to Separate

| Workstream | Objective | Completion evidence |
| --- | --- | --- |
| **Asset retrieval** | Organization regains control of the physical device | Handover receipt, asset tag/serial, recipient, timestamp, condition |
| **Device trust revocation** | Device no longer satisfies corporate access conditions | Verified MDM/UEM status, certificates/registrations, conditional access, VPN/Wi-Fi |
| **Session and credential revocation** | Departed user cannot use old tokens, keys, or sessions unintentionally | IdP, application, token/session/revocation status per platform capabilities |
| **Data protection and handling** | Corporate data is handed over, retained per policy, or wiped from the device | Verified backup/transfer results, wipe records, exception handling, retention |

**Do not conclude "device revocation succeeded" just because one of the four items finished.** Each requires its own owner and status; achievable control depth depends on device type and real management capability.

### 1.2. Why Is This an IAM Concern?

IAM governs **who can do what**, while a device is an environment that can hold credentials, data, sessions, and proof of trust. A principal already locked in the IdP may still leave other access paths behind:

- Local accounts or app sessions that do not traverse SSO.
- Still-valid access tokens, refresh tokens, API keys, or SSH keys.
- Device certificates still trusted by VPN/Wi-Fi or gateways.
- Passkeys, hardware tokens, MFA authenticators, or recovery codes controlled by the user.
- Synchronized local data copies allowing offline reading.
- Devices belonging to privileged admin groups capable of logging in via fallback paths.

Device revocation therefore connects directly to **Identity**, **Account**, **Device identity**, **Credential**, **Authorization**, and **Audit** in IAM.

## 2. Linking Identity, Account, and Device

One person can use multiple devices, and one device can be used by multiple accounts. Therefore, never assume "one employee = one machine."

```mermaid
flowchart TD
    HR["HRIS / Contract Source<br/>Leaver event"]
    IAM["IAM / IGA<br/>identityId, status, permissions"]
    IDP["IdP / SSO<br/>accounts, sessions, MFA"]
    ASSET["ITAM / CMDB<br/>assetId, serial, custodian"]
    MDM["MDM / UEM / EDR<br/>enrollment, posture, commands"]
    DEV["Laptop / Phone / Tablet<br/>deviceId + credentials"]
    APP["Apps / VPN / Cloud<br/>tokens, roles, access"]
    HR --> IAM
    IAM --> IDP
    IAM --> ASSET
    IAM --> MDM
    ASSET --> DEV
    MDM --> DEV
    IDP --> APP
    DEV --> APP
```

Key identifiers to recognize:

| Key | Where it lives | Notes |
| --- | --- | --- |
| `identityId` | IAM/Identity registry | Represents a governed person/entity, not a machine |
| `personId` | HRIS | Links to HR source; may differ from `identityId` |
| `accountId` | IdP or application | Authenticated and authorized account |
| `assetId` | IT Asset Management (ITAM) / CMDB | Asset and organizational ownership tracking ID |
| `serialNumber` | Manufacturer/device | Physical identification; does not prove device trust |
| `mdmDeviceId` | MDM/UEM | Enrolled device identifier in the management platform |
| `deviceRegistrationId` | IdP/registered device | Supports trust and conditional access depending on platform |
| `certificateId` / `keyId` | PKI, VPN, vault, or device | Tracks credentials requiring revocation or rotation |

Mappings across identity, account, custodian, asset, and enrollment records must be maintained. In the following sample data, a device is linked to an asset and assignee:

```json
{
  "identityId": "IDN-0159",
  "hrPersonId": "HR-2841",
  "assetId": "ASSET-LT-1042",
  "serialNumber": "SN-EXAMPLE-719",
  "mdmDeviceId": "MDM-00AB",
  "deviceType": "LAPTOP",
  "ownership": "CORPORATE",
  "custodianIdentityId": "IDN-0159",
  "assignedAt": "2025-06-01T08:00:00+07:00",
  "deviceTrustState": "MANAGED",
  "assetReturnState": "ISSUED"
}
```

This is an **illustrative schema** for internal governance, not a mandatory MDM/SCIM standard.

### 2.1. Devices and Accounts Are Not One-to-One

One employee may hold a corporate laptop, a BYOD phone, and a security key. A shared retail laptop may be logged into by multiple employees across shifts. A virtual machine or job-runner device may belong to a **workload identity** rather than a person.

Accordingly, before locking, wiping, or reassigning, the system must determine:

1. Who owns the device?
2. Who is the custodian, and who are current users?
3. Is the device shared with other people?
4. What corporate accounts and credentials exist on it?
5. Which permissions/access channels depend on device trust?
6. Are asset records and linkage evidence sufficiently reliable?

Blocking a Leaver's account operates on an **identity**. Wiping a machine operates on a **device**, which can impact other users and data needing preservation.

## 3. Device Types and Revocation Scope

| Type | Characteristics | Handling approach during Leaver |
| --- | --- | --- |
| **Corporate laptop/desktop** | Organization-owned and usually managed via MDM/UEM | Reclaim asset, block access, preserve necessary data, sanitize/reimage per policy |
| **Corporate phone** | Contains SIM/eSIM, corporate apps and data | Retrieve device/SIM, cut tokens, manage data, and reset when permitted |
| **BYOD (personal device)** | User owns hardware; org manages only agreed scope | Remove managed profile/container, enterprise apps, credentials, and access; avoid deleting personal data |
| **Shared/kiosk device** | Used by multiple people | Revoke Leaver's sessions/credentials; do not disrupt other users' operations |
| **Offline/lost device** | Cannot receive remote management commands | Cut server-side access, flag exception, monitor/investigate; never treat queued wipe as executed |
| **Security key/MFA token** | Physical authenticator, potentially holding private keys | Revoke authenticator registration and reclaim asset if org-owned |
| **USB/removable storage** | May hold offline data | Reclaim, inspect/destroy data per asset policy |
| **Privileged or production device** | Holds SSH keys, certificates, sensitive admin access | High-priority retrieval; consider forensics and separate token/permission controls |

**BYOD requires a different approach than corporate devices.** During offboarding, manage work data only within policy, consent, and technical capability; "full-wiping a personal phone" is not a default Leaver step.

### 3.1. MDM, UEM, and EDR Have Distinct Roles

- **MDM (Mobile Device Management):** manages enrollment, configuration, profiles, apps, and certain lock/wipe commands for supported devices.
- **UEM (Unified Endpoint Management):** manages diverse endpoints, OSes, configurations, and compliance posture.
- **EDR (Endpoint Detection and Response):** monitors/detects threats and supports endpoint response, depending on product.
- **ITAM/CMDB:** manages asset lifecycle, assignees, condition, handover, and reallocation.
- **IdP/Conditional Access:** evaluates accounts, device posture, registration, and access conditions; can deny logins from untrusted devices.

These systems often work together, yet **MDM sending a wipe command** is not equivalent to **ITAM confirming device return**, and **EDR isolation** is not equivalent to revoking application tokens.

## 4. Triggers and Execution Timing

The authoritative source for Leaver is typically **HRIS** or a contractor/partner management system. Events supply `personId`, termination status, `effectiveAt`, and termination category. Do not derive lock timing solely from a last day mentioned in an email or when a ticket was opened.

Illustrative internal event:

```json
{
  "eventId": "HR-LEAVER-2081",
  "sourceSystem": "HRIS",
  "personId": "HR-2841",
  "type": "LEAVER",
  "effectiveAt": "2026-12-15T17:00:00+07:00",
  "sourceVersion": 41,
  "reasonCategory": "CONTRACT_ENDED"
}
```

This format is **illustrative**, not a standard HR schema. Termination reasons should only be shared with systems and personnel having a legitimate need; IAM usually needs only termination condition, priority, and effective timestamp.

### 4.1. Standard Offboarding vs. Urgent Offboarding

| Scenario | Priority order | Key considerations |
| --- | --- | --- |
| **Planned departure** | Prepare checklist, asset/data handover schedule; cut access at exact cutoff | Do not keep access past cutoff; do not wipe before valid data handling |
| **Urgent access termination** | High-priority server-side access, credential, and token cutoff | May quarantine/preserve device for investigation; coordinate HR, Security, Legal |
| **Contractor expiration** | Revoke permissions on expiry date, loaned devices, and partner accounts | Do not assume employee HRIS is the contractor source |
| **Device lost during departure** | Flag lost, lock trust/credentials, investigate data | Wipe if permitted and feasible; verify server-side revocation |
| **Temporary leave or role change** | Adjust per Mover/Suspend policy | Do not default to sanitizing/wiping if device remains in valid use |

The **access revocation** timestamp and **physical return** timestamp can differ. For instance, a remote employee may ship their laptop back the week after termination; IAM must still block access at the cutoff without waiting for the machine to arrive at the warehouse.

### 4.2. Leaver Events Can Be Modified or Canceled

Events may arrive early, have their effective dates modified, or be canceled upon contract extension. Workflows need versioning/idempotency and current-state checks before sensitive actions. A stale Leaver event must never auto-execute a wipe if the contract was extended and an authoritative owner confirmed the change.

Conversely, once the access cutoff arrives, the user **not yet returning the laptop** is no reason to delay revoking login.

## 5. An Auditable Device Revocation Workflow

```mermaid
sequenceDiagram
    participant HR as HR / Contractor Source
    participant IAM as IAM / IGA
    participant IT as ITAM / Service Desk
    participant IDP as IdP / SSO
    participant MDM as MDM / UEM / PKI
    participant APP as VPN / SaaS / Cloud
    participant AUD as Audit / Reconciliation

    HR->>IAM: Leaver event + effective time + version
    IAM->>IAM: Verify identity, accounts, linked devices
    IAM->>IT: Open asset return and data handling checklist
    IAM->>IDP: Disable account, revoke appropriate sessions/credentials
    IAM->>APP: Revoke local access, API keys, VPN, and roles
    IAM->>MDM: Update device trust, revoke enrollment/certs safely
    MDM-->>IAM: Request status and device outcomes
    IT->>IT: Receive, match assetId, hand over data
    IT->>MDM: Sanitize/reimage when eligible
    IT-->>IAM: Asset receipt, data handling status
    IDP-->>AUD: Account/session status
    APP-->>AUD: Actual permission status
    MDM-->>AUD: Command/device registration status
    IAM->>AUD: Reconcile, track exceptions, close tasks
```

This is a **reference flow**. Some operations can run in parallel; sanitize/wipe timing depends on retention, legal hold, whether the device is org-owned, and whether data has been legitimately transferred.

### 5.1. Concrete Steps

1. **Receive and verify event:** inspect HR/contractor source, ID, status, timestamp, version, and urgency.
2. **Identify identity/accounts:** retrieve linked IdP, SaaS, VPN, cloud, and privileged accounts; avoid relying solely on email.
3. **Inventory devices:** use ITAM/CMDB, MDM/UEM, IdP device registrations, and issuance logs to find potentially linked devices.
4. **Assess ownership type:** corporate, BYOD, shared, contractor-loaned, or lost.
5. **Revoke server-side access:** block accounts, reset/revoke required credentials, block device trust, VPN, Wi-Fi, and independent paths.
6. **Handle sessions/tokens:** execute IdP/app revoke/sign-out mechanisms; assess token lifetimes, refresh tokens, and session cookies.
7. **Reclaim physical assets:** track return requests, hand over to authorized personnel, match asset ID/serial, and record actual condition.
8. **Handle data:** back up or transfer authorized business data; preserve evidence/retention where required.
9. **Manage endpoints:** selective wipe, retire, unenroll, reset/reimage/sanitize, or retain in quarantine per decision.
10. **Reconcile and close:** read back account/role/device state, reconcile assets, and record exceptions and accountability for incomplete items.

An "IT received device" outcome must not automatically close token-revocation, BYOD, or application-permission tasks.

## 6. Cutting Device Access at IdP and Target Systems

### 6.1. Revoke Accounts and Permissions Before Processing Hardware

During Leaver, the priority is cutting paths the person could use to continue accessing resources from any device. IAM must coordinate:

- **IdP:** disable account, revoke sessions and refresh tokens per platform capabilities; check fallback login mechanisms.
- **SSO/SAML/OIDC:** evaluate sessions at both IdP and apps; some apps maintain independent sessions post-SSO login.
- **SCIM/connectors:** set `active=false` or revoke groups/roles in supporting apps; read back state.
- **VPN/Zero Trust Network Access:** revoke entitlements/connections, certificates, or valid device bindings; check active tunnels.
- **Wi-Fi/802.1X:** revoke user or device certificates where appropriate; inspect NAC policies and credential caches.
- **Cloud and developer tools:** disable personal access tokens, API keys, SSH keys, and service principals held by the user against policy.
- **PAM/privileged access:** lock admin paths, revoke privileged sessions/credentials, and review related emergency accounts.

**Do not rely exclusively on locking the IdP account.** An app with local login, dedicated API tokens, or an established session can keep granting access unless corresponding measures run.

### 6.2. Changing Device Trust

Many organizations use "managed/compliant" device posture to raise access trust. During Leaver, it may be necessary to:

- Remove or disable the link between the device and the departed account.
- Remove enrollment/registration if policy and asset status allow.
- Revoke or block issuance of **device certificates** used for VPN/Wi-Fi/mTLS.
- Place the device into a group denied access to internal systems.
- Disable conditional access exceptions granted for the user or old device.
- Remove from special-privilege policies granted temporarily.

**Do not remove device management too early** while MDM still needs to send lock/wipe commands, collect final telemetry, or preserve evidence. Sequence actions by platform: typically block server-side access first, complete permitted commands while online, and retire/unenroll afterward.

### 6.3. Tokens and Sessions Are Not Always Immediately Revocable

An access token may verify offline by signature and remain valid until expiry, depending on architecture. Revoking refresh tokens or IdP sessions does not always revoke tokens already issued within other apps.

Measures to review per system:

| Object | Handling method | Known limitations |
| --- | --- | --- |
| IdP sessions | Sign out/revoke sessions as supported | Does not guarantee cutting app-local sessions |
| Refresh tokens | Revoke or invalidate per platform | Old access tokens may stay valid |
| Access tokens/JWTs | API introspection/denylist, short TTL, or supported revocation | Self-verifying JWTs can live until `exp` |
| API keys/personal access tokens | Disable/revoke at issuer or target app | May be stored across multiple devices |
| SSH keys/certificates | Remove public keys, revoke certs, update trust | Must inspect all relevant servers and caches |
| VPN/Wi-Fi sessions | Drop sessions/rights or revoke certificates | Offline devices may retain certs/keys locally |
| Passkeys/MFA authenticators | Unregister factors/credentials at IdP | May require recovery and account controls before changing |

The goal is **no authorized access path remaining outside policy**, even before the device returns to the organization.

## 7. MDM/UEM: Lock, Retire, Wipe, and Unenroll

Endpoint management systems support different operations; names and behaviors vary across vendors, OSes, and enrollment types.

| Operation | Intent | When appropriate | Verification conditions |
| --- | --- | --- | --- |
| **Lock** | Lock screen or restrict usage | Corporate device needing quick protection | Did command actually execute? Can it be bypassed offline? |
| **Selective wipe / Remove work data** | Erase managed container/profile/apps and work data | BYOD or mixed-data devices | Only managed-scope data removed |
| **Retire / Unenroll** | End device management | Returned, transferred, or offboarded BYOD devices | Does not remove ability to run needed prior commands |
| **Full wipe / Factory reset** | Erase data/reset device | Corporate asset after retention/handover completion | Authorized, exact asset ID, no active legal hold |
| **Reimage / Reprovision** | Reinstall OS for reissue | Corporate laptop after data inspection/handling | Old user credentials/keys removed and clean config applied |
| **EDR isolate** | Restrict network comms for incident investigation | Signs of compromise or containment needed | Coordinate IR, preserve evidence; does not replace revocation |

**Command sent ≠ device executed.** MDM may report `PENDING` while a machine is offline. A wipe command should be marked `VERIFIED` only upon sufficiently trustworthy evidence from the platform/device and additional policy checks.

### 7.1. BYOD: Prioritize Revoking Access and Work Data

For example, an employee uses a personal phone with a managed work profile. Post-Leaver:

1. IAM locks accounts and revokes corporate sessions/credentials.
2. IdP and apps block access via account, permission, and device posture conditions.
3. MDM/UEM runs **selective wipe** or removes the work profile per agreed enrollment and policy.
4. Verify managed data and apps were removed within permitted scope; if offline, retain an exception.
5. Terminate enrollment/management cleanly without deleting the owner's personal photos, messages, or personal apps.

If a personal device was never enrolled, the organization may lack local wipe capability. Prioritize revoking tokens and server-side access, restrict sync/export proactively beforehand, and manage downloaded-data risks via policy.

### 7.2. Corporate-Owned: Preserve Data Before Wiping

For a corporate laptop, a workflow may include:

- Confirm device identity and physical integrity.
- Classify corporate data needing handover.
- Transfer ownership of business documents/accounts with approval.
- Preserve evidence in case of incidents, disputes, or legal obligations.
- Confirm wipe eligibility and organizational sanitization standards.
- Perform wipe/reimage or approved data disposition method.
- Verify no old profiles, credentials, tokens, or user data remain before reallocation.
- Update ITAM, MDM, IdP registrations, and handling records.

Never just create a new Windows/macOS user account and consider a laptop clean. Data left on disk, in browsers, local apps, or caches may remain accessible.

## 8. Offline, Lost, and Unresponsive Devices

A major Leaver challenge is devices that are **disconnected from the network** or unreturned by users. You cannot infer "wipe succeeded" merely from clicking send in a console.

A typical strategy includes:

1. Mark the device `OFFLINE`, `LOST`, `UNRETURNED`, or an appropriate asset status.
2. Immediately cut **server-side access** for identities and credentials usable from the device.
3. Revoke related certificates, trust profiles, VPN, tokens, and keys per risk tier.
4. Queue administrative commands if permitted; store `QUEUED` status and deadline without assuming delivery.
5. Rely on full-disk encryption, hardware keystores, and pre-deployed data protection policies as risk-mitigation layers.
6. Coordinate Security/ITAM/HR/Legal to recover the device, assess data-exposure risk, and log exceptions.
7. When the device comes back online or is recovered, verify command status, data, and complete handling.

### 8.1. Device Encryption and Access Revocation

Full-disk encryption mitigates risk when a machine is lost or powered off, but does not guarantee safety if an unauthorized person knows the PIN/password or the machine is unlocked. Similarly, revoking network access does not delete offline local data copies.

**Separate remote-access risk from local-data-exposure risk** for accurate management and reporting.

### 8.2. When a Security Incident Is Suspected

If data leakage, malware, or tampering is suspected, coordinate with Incident Response (IR) before wiping. Wiping immediately can destroy logs and forensic evidence. Depending on risk, Security may require isolating the device, preserving disk images/logs, and maintaining a **chain of custody** prior to sanitization.

At the same time, block external access paths per policy; do not delay revoking accounts/tokens just because the hardware has not yet been recovered for forensics.

## 9. Physical Asset Retrieval Workflow

ITAM/Service Desk workflows need clear owners, timelines, return channels, and receipt evidence.

### 9.1. Device Receipt Checklist

| Inspection item | Data to record | Why it matters |
| --- | --- | --- |
| **Asset identification** | Asset tag, serial, model, MDM ID if any | Avoids receiving the wrong machine or misprocessing assets |
| **Current holder** | Custodian, verification source, department | Contacts right person and assigns accountability |
| **Accessories** | Charger, dock, SIM/eSIM, security key, external drive | Reclaims all org-issued equipment |
| **Physical condition** | Damage, missing parts, tamper seals, accessories | Maintenance, reimbursement, or policy investigation |
| **Data to retain** | Data owner, backup/handover requirements | Prevents accidental loss of corporate data |
| **Access state** | Accounts, tokens, VPN, certificates, device trust | Kept separate from hardware return |
| **Recipient and timestamp** | IT staff/courier, signature | Audit and chain of custody when needed |
| **Reallocation status** | Quarantine, sanitize, reimage, ready | Prevents issuing to a newcomer before clean sanitization |

Handover receipts should bind the exact `assetId` to the Leaver request rather than listing generic device names.

### 9.2. Remote Employees

Organizations may ship prepaid return labels and require courier returns. Workflows should distinguish:

- **Requested:** return request sent.
- **In transit:** carrier shipment confirmed.
- **Received:** IT received and physically verified the asset.
- **Inspected:** asset, condition, and data inspected.
- **Sanitized/Retired:** data handled and asset moved to final disposition.

Generating a shipping tracking number does not mean the organization has received the asset. Meanwhile, server-side access-blocking controls must still complete within security SLAs.

### 9.3. Shared Devices

If a Leaver used a shared machine on a factory floor or retail counter, do not wipe the entire machine if it still serves other users. Instead:

- Remove the departing user's account/profile/sessions from the machine.
- Revoke personally assigned credentials, keys, and permissions.
- Verify relevant personal/business data is handled per policy.
- Preserve legitimate functionality for remaining authorized users.
- Review shared credentials so the departed person no longer knows shared passwords/keys.

Shared accounts hinder accountability; upon a Leaver, rotate shared credentials and improve individual attribution mechanisms.

## 10. Data Handover, Retention, and Privacy

Device revocation must ensure business-critical information transfers to the right owner without arbitrary access to private data. Scope the data:

- Business data stored locally or synced to cloud.
- Documents owned or shared by the departing user.
- Data subject to retention, legal hold, or investigation.
- Secrets, credentials, and API keys to revoke rather than **handing over raw secrets** to a newcomer.
- Personal data on BYOD or corporate devices handled under acceptable-use policies.

### 10.1. Safe Processing Sequence

```mermaid
flowchart TD
    A["Device associated with Leaver"]
    B{"Device type and<br/>management scope?"}
    C["Corporate-owned"]
    D["BYOD / Shared / Unmanaged"]
    E["Check retention, legal hold,<br/>data transfer"]
    F{"Data/evidence<br/>validly handled?"}
    G["Hold/quarantine, request decision"]
    H["Sanitize/reimage/wipe per policy"]
    I["Selective wipe or<br/>remove work profile, credentials"]
    J["Update ITAM/MDM and read back"]
    A --> B
    B --> C
    B --> D
    C --> E
    E --> F
    F -->|"Not yet"| G
    G --> E
    F -->|"Yes"| H
    D --> I
    H --> J
    I --> J
```

For BYOD and shared devices, chosen actions must respect ownership and other users. For corporate-owned assets under legal hold, preservation decisions override immediate erasure; delayed wiping requires governance and an owner.

### 10.2. Never Hand Over Passwords or Private Keys

If an application must continue running post-Leaver, transfer resource ownership and issue fresh credentials to an eligible principal; never copy password files, private keys, login cookies, or old tokens from the departing person's machine to a successor's machine.

For **service accounts/workload identities** previously managed by the departing user, designate a team owner, rotate risky admin rights/credentials, and ensure services continue without unplanned disruption. A workload's developer leaving does not make the workload a Leaver; service lifecycles require separate governance.

## 11. Roles and Responsibilities Across Teams

| Role | Primary responsibility | Handover evidence |
| --- | --- | --- |
| **HR / contract management** | Confirms event, effective time, Leaver type, authoritative contact | Source event and version |
| **IAM / IGA** | Links identities, computes revocations, orchestrates tasks, certifies results | Workflow ID, account status, actual permissions |
| **IdP / SSO owner** | Disables accounts, handles sessions/MFA/credentials and conditional access | Account, session, and device-registration logs |
| **ITAM / Service Desk** | Asset catalog, machine retrieval, handovers, reallocation processing | Asset record, signed receipt, condition |
| **Endpoint / MDM / UEM team** | Lock, selective wipe, retire, reimage, and device posture | Command results and device readback |
| **Network / PKI / Cloud owner** | Revokes VPN/Wi-Fi, certificates, keys, and related roles | Certificate/trust status, network access |
| **App owner** | Blocks app-local sessions, users, roles, and non-IdP tokens | Status from target application |
| **Security / Incident Response** | Assesses lost/compromised device risk, preserves evidence | Incident case, containment decisions |
| **Legal / Privacy / Records** | Advises on retention, legal hold, and privacy | Scoped data retention/deletion decisions |

Closing a task in ITAM does not automatically close Security or IAM tasks. Each step needs an **owner**, **due date**, **status**, and **verifiable evidence**.

## 12. Applicable Revocation State Model

For a Leaver with multiple devices, track per **asset** and per **access channel**. Example states:

| Status | Meaning |
| --- | --- |
| `DISCOVERED` | Relevant device identified |
| `RETURN_REQUESTED` | Asset return requested |
| `ACCESS_REVOKE_PENDING` | Processing trust/credentials/sessions |
| `ACCESS_REVOKED_VERIFIED` | Checked access channels within controllable scope |
| `DEVICE_OFFLINE` | No command/telemetry response from device |
| `IN_TRANSIT` | Device currently in shipping transit |
| `PHYSICALLY_RECEIVED` | Received and matched against asset record |
| `DATA_REVIEW_PENDING` | Awaiting data retention/transfer/wipe decision |
| `SANITIZED_VERIFIED` | Sanitization completed with evidence |
| `REASSIGNMENT_READY` | Device ready for reallocation |
| `EXCEPTION_OPEN` | Unresolved item remaining, with owner and timeline |

These are **illustrative states**, not a mandatory ITAM/MDM schema.

One device can simultaneously be `ACCESS_REVOKED_VERIFIED` and `RETURN_REQUESTED` because it has not been shipped back; a received device may still be `DATA_REVIEW_PENDING`. Never use a single `offboardingDone=true` boolean to obscure distinct states.

### 12.1. Closure Conditions

Illustrative minimum conditions:

1. All devices within verifiable scope are identified and classified.
2. Accounts and server-side access are revoked per policy.
3. Device credentials, trust, sessions/tokens, and app-local access are checked across relevant systems.
4. All returnable assets have receipts or approved exceptions.
5. Business data, retention/holds, and BYOD privacy are handled properly.
6. Incomplete MDM commands are never misrecorded as executed.
7. All remaining exceptions have clear owners, deadlines, and risk mitigations.
8. Final audits and reconciliations reflect actual state.

If policy permits closing access portions while hardware lags in shipping, report **access closure** and **open asset exception** separately rather than declaring the whole offboarding complete.

## 13. Common Design Mistakes

### 13.1. Equating Account Locking with Device Revocation

Locking the IdP account is important, yet it does not address offline data copies, unreturned hardware, local accounts, API tokens, or certificates independent of the IdP. Manage all access paths in scope.

### 13.2. Deleting Device Registrations Too Early

Removing a device from MDM/IdP before finishing required commands can destroy the management channel and wipe verification. Sequence actions per platform capabilities: typically block server-side access and revoke tokens first, handle the device, and clean up enrollment/trust at the right moment.

### 13.3. Full-Wiping BYOD Devices

A blanket policy wiping personal devices can destroy the owner's personal data and violate agreed management boundaries. Verify ownership and apply **selective wipe/managed profile removal** when appropriate.

### 13.4. Recording Pending Wipe Commands as Succeeded

An offline device may never receive the command. Distinguish `REQUESTED`, `QUEUED`, `DELIVERED`, `EXECUTED`, and `VERIFIED` per telemetry capabilities. When unverifiable, keep an exception and enforce server-side risk controls.

### 13.5. Wiping Devices Before Data Handover

Erasing data before owner/retention/hold decisions can destroy needed business records or investigative evidence. Workflows need approval gates and recorded accountability.

### 13.6. Ignoring Uninventoried Devices

BYOD phones, security keys, or project-purchased machines may be absent from primary ITAM. Reconcile ITAM, MDM, IdP device records, and sensitive applications while acknowledging discovery limits.

### 13.7. Applying the Same Policy to Employees and Workloads

Servers/runners or service principals managed by a departing user are not personal devices to wipe automatically. Transfer ownership, rotate risky credentials, and verify operational impact before altering workloads.

### 13.8. Checking Only IdP Groups/Roles

Applications may hold app-local roles, personal access tokens, or direct permissions. Removing IdP memberships is insufficient to confirm apps cut access, especially while SSO tokens/sessions remain valid.

## 14. Auditing and Reconciling Outcomes

An illustrative audit record can separate physical and technical outcomes:

```json
{
  "offboardingCaseId": "LV-2026-2081",
  "identityId": "IDN-0159",
  "sourceEventId": "HR-LEAVER-2081",
  "assetId": "ASSET-LT-1042",
  "deviceType": "LAPTOP",
  "ownership": "CORPORATE",
  "networkAccess": {
    "idpAccount": "DISABLED_VERIFIED",
    "vpnCertificate": "REVOKED_VERIFIED",
    "appSessions": "REVIEW_IN_PROGRESS"
  },
  "deviceManagement": {
    "mdmDeviceId": "MDM-00AB",
    "wipeCommand": "NOT_REQUESTED",
    "deviceOnline": false
  },
  "assetReturn": {
    "status": "IN_TRANSIT",
    "receivedAt": null
  },
  "dataHandling": {
    "state": "PENDING_OWNER_REVIEW"
  },
  "overallStatus": "EXCEPTION_OPEN"
}
```

This is an internal example, not a standard SCIM, IdP, or MDM schema. Audit records should capture timestamps, actor/workflow, policy version, actual states, response sources, and correlation IDs; never store tokens/secrets or unnecessary HR data.

### 14.1. Reconciliations to Perform

| Discrepancy | Meaning | Remediation |
| --- | --- | --- |
| HR Leaver, IdP still active | Access not blocked properly | Prioritize disable and investigate workflow bug |
| IdP disabled, SaaS account still active | App-local access may persist | Revoke in app; check sessions/tokens |
| ITAM shows returned, MDM shows assigned to former user | Device management state drift | Update asset mapping; clean up enrollment |
| MDM sent wipe, device offline | No proof data is wiped | Keep exception; enforce server-side access controls |
| Asset serial mismatches receipt | Wrong device may have been returned | Halt reallocation; verify physically |
| Device cert still valid post-Leaver | VPN/Wi-Fi or mTLS may still accept it | Revoke/deny per trust policy; read back |
| Account locked yet access token still works | Token/app session still valid | Check invalidation mechanisms and API policies |
| Laptop sanitized before data handover | Risk of business data loss | Investigate; run recovery/exception workflow |
| BYOD unenrolled yet work data removal unverified | Residual data risk | Check selective wipe capability and risk mitigation |
| Shared machine full-wiped for one Leaver | Impacts other users | Restore service; fix ownership classification |

### 14.2. Operational Metrics

- **Access revocation latency:** from Leaver effective time until each access path is verified blocked.
- **Asset return completion rate:** percentage of recoverable assets received and inspected.
- **Unreturned asset age:** duration assets remain unreturned past due date.
- **Device trust revocation coverage:** percentage of devices with evidenced trust/credential handling.
- **Wipe/retire command verification rate:** confirmed executed commands over total requested commands.
- **Offline device exception count:** offline devices with open exceptions.
- **Residual access count:** tokens, roles, sessions, accounts, or certificates still usable against policy.
- **Data handling compliance:** percentage of devices processed per data/hold/retention decisions.
- **Reconciliation exception age:** age of unresolved drift between HR, IAM, ITAM, MDM, and apps.

Each metric needs a clear **device scope, denominator, timeframe, and verified status**. Never report 100% merely because wipe commands were dispatched.

## 15. Practice Scenario: Employee Departs Without Returning Laptop Immediately

**Context:** Lan leaves at 17:00 on Friday. Lan uses a corporate laptop and a personal phone with a work profile. Because Lan works remotely, the laptop is shipped via courier and expected at IT next week. When IAM locks the IdP account, operations discovers:

- The laptop has not received the MDM lock command because it is offline.
- Lan still holds a personal access token for the source code management system.
- The BYOD phone holds data inside a managed work profile.
- A service account for a batch job was previously created by Lan and is now used by Operations.
- Project documents need handover to a new manager.

### 15.1. Questions

1. Should we wait to receive the laptop before locking accounts and tokens?
2. MDM sent the lock command while the machine is offline—can we record "device locked successfully"?
3. Should we full-wipe Lan's personal phone?
4. Must the service account Lan created be deleted automatically when Lan leaves?
5. When can the laptop be sanitized and marked ready for reallocation?
6. What evidence is needed to report access revocation complete?

### 15.2. Solution Approach

**Step 1 – Cut server-side access at cutoff.** IAM confirms Leaver, disables the IdP, and revokes sessions per capability. App owners revoke the personal access token, app-local credentials, and check other apps. The laptop being in transit must not delay this step.

**Step 2 – Handle the offline laptop.** Issue permitted commands, but mark only `QUEUED` or actual status. Log an offline-device exception; assess risks of credentials present on the machine and cut access via PKI/VPN/IdP/apps.

**Step 3 – Handle BYOD.** Revoke accounts/tokens server-side, then selective wipe or remove the managed work profile per enrollment and policy. Do not delete personal data.

**Step 4 – Hand over the workload.** Do not blindly delete the batch job. Verify service account owner, purpose, permissions, and credentials; transfer ownership to the accountable team, rotate necessary secrets, and strip Lan's personal access.

**Step 5 – Preserve data.** Managers and data owners confirm documents to transfer; Legal/Records confirm holds/retention if any. Only after receiving the laptop, matching serial/asset ID, and confirming valid data handling should IT sanitize/reimage and verify reallocation readiness.

**Step 6 – Reconcile.** Access revocation is considered complete within verified scope only once apps, tokens, VPN, device trust, and sessions are handled. Unreturned hardware and pending MDM commands remain **separate owner-assigned exceptions**, never masked by "full offboarding succeeded."

### 15.3. Self-Check Quiz

True or False:

1. "Returning the laptop means every access path from other devices is gone."
2. "An offline device can still have its access blocked across many server-side systems."
3. "Sending a remote wipe command proves the device was successfully erased."
4. "BYOD should prioritize selective wipe per policy and management scope."
5. "Locking only the IdP account does not guarantee all app-local sessions or API keys are revoked."
6. "Sanitizing a device under legal hold should run immediately to prevent risk."
7. "Shared devices must clean up the Leaver's credentials/profiles while protecting other users."
8. "A laptop can be reissued to a newcomer after merely swapping login accounts without checking old data."
9. "Service accounts created by a departing person require ownership and credential review rather than deleting all workloads."
10. "While awaiting hardware return, asset retrieval can remain open even after server-side access is cut."

**Answers:** 1 False; 2 True; 3 False; 4 True; 5 True; 6 False; 7 True; 8 False; 9 True; 10 True.

## 16. Key Takeaways

1. **Device revocation has at least two sides:** reclaiming physical asset control and eliminating corporate access paths/data remaining on the device.
2. **Identity, account, device, credential, and session are distinct objects.** Establish accurate links before blocking or deleting.
3. **Leaver events have clear sources and effective timestamps**; do not wait for hardware return to revoke accounts, roles, tokens, and network access.
4. **IdP/SSO/SCIM, MDM/UEM, PKI/VPN, and target apps own different pieces**; read back each relevant part.
5. **BYOD, corporate assets, and shared devices require tailored approaches**, respecting ownership, retention, and other users' data.
6. **Offline devices create exceptions to manage**, not proof that wipe/lock completed.
7. **Preserve data and evidence before sanitization**, especially during business handovers, incidents, or legal holds.
8. **Workloads/service accounts need ownership transfer and access review**, avoiding service outages or unmanaged credentials.
9. **Auditing and reconciliation determine Leaver quality**: explicitly document which access is truly revoked, which devices are received, what data was handled, and which exceptions remain open.

An effective device revocation workflow completes Leaver in the JML model, connects asset management with IAM and access policy, and reduces orphaned accounts, lost data, and residual access after users depart the organization.
