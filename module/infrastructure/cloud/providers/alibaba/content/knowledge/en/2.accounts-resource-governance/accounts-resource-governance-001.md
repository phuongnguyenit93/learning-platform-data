# Setting Up an Alibaba Cloud Account and Protecting Recovery Information

## 1. Objectives and Scope

An Alibaba Cloud account is the starting point for an organization to use cloud computing services: creating VPCs, ECS, OSS, databases, deploying containers or serverless workloads, monitoring operations, and managing billing. If an account is compromised or cannot be recovered, the organization may lose administrative control over its entire infrastructure, even while applications continue running. Therefore, account registration must go hand in hand with ownership design and protection of recovery methods.

This lesson belongs to the **Accounts and Resource Governance** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. After completing the practice, learners can:

- Distinguish the Alibaba Cloud account that holds the highest ownership privileges from operational identities granted through Resource Access Management (RAM).
- Prepare organizational information, register an account, and verify account accessibility in a controlled manner.
- Protect passwords, multi-factor authentication (MFA), email addresses, phone numbers, and contacts used for account recovery.
- Build response procedures for lost passwords, lost MFA devices, loss of access to recovery email/phone numbers, or suspected account compromise.
- Create handover records and conduct periodic checks so the account remains manageable when the responsible person changes.

The scope of this lesson is **establishing and maintaining account control**; it does not go deeply into complex RAM policy configurations, VPC networking, or billable resources. Section names and operational steps in the Alibaba Cloud interface may vary depending on the login portal, region, and account type; when performing actual operations, follow the labels shown in **Account Center**, the **Security Settings** page, or the corresponding official documentation.

## 2. Understanding Identity Types Correctly

### 2.1. Alibaba Cloud Account and RAM Accounts

An **Alibaba Cloud account** (often referred to as the *root account* in cloud governance contexts) represents the service owner and billing relationship. This identity has very broad permissions over resources belonging to the account. Using the root account identity daily increases the impact if the password or login session is exposed.

A **RAM user** is an identity created and granted permissions within the account through the RAM service. A **RAM role** is a role that can be assumed by an eligible principal to receive granted permissions. RAM accounts are suitable for day-to-day operational tasks, whereas the root account should only be used for tasks that genuinely require the highest level of ownership or for handling emergencies.

| Entity | When to use | Protection principles |
| --- | --- | --- |
| Alibaba Cloud account (root) | Initial setup, managing owner information, handling operations only the account owner can perform | MFA; strong password; restricted login; dedicated recovery procedure |
| Personnel RAM user | Work matching granted permissions | Least privilege; MFA for interactive access; revoke when personnel change roles |
| RAM role / temporary credentials | Applications, automation, or delegated access where supported by services | Prefer short-lived credentials; restrict scope and duration |
| AccessKey | Calling APIs when truly necessary | Do not create or embed long-term AccessKeys of the root account; store secrets securely and rotate per procedure |

MFA and passwords protect the **login step**; RAM protects the **permission to perform actions**. These two layers of control complement each other, but RAM does not reduce the inherent privileges of the root account identity.

### 2.2. Why Recovery Information Is a Security Asset

A strong password has little value if an attacker controls the mailbox receiving password reset links, the phone number receiving verification codes, or the person authorized to request account information changes. Conversely, an organization can also be locked out when the sole holder of the MFA device leaves the company.

```mermaid
flowchart TD
    A["Alibaba Cloud Account"] --> B["Sign-in: password and MFA"]
    A --> C["Verification channels: email, phone number"]
    A --> D["Ownership and support records"]
    A --> E["RAM: operational users and roles"]
    B --> F["Access protection"]
    C --> G["Recovery procedures"]
    D --> G
    E --> H["Limit daily privileges"]
    F --> I["Maintain infrastructure control"]
    G --> I
    H --> I
```

A good design must simultaneously answer two questions: **Who is authorized to use the account today?** and **Who can prove ownership to recover the account tomorrow?**

## 3. Preparation Before Registration

### 3.1. Identify the Owner and Registration Portal

Before creating an account, record the organization or individual responsible legally, operationally, and financially. For enterprise environments, use information managed by the organization; avoid tying a production account to a personal email address or a single individual's phone number without a handover plan.

Alibaba Cloud has different account portals and workflows serving different markets. Confirm the official portal, country/region of registration, identity verification requirements, currency, and appropriate payment method **before** providing information. Do not assume that an account on every portal has the same verification workflow or product access. Choosing a **region** to deploy ECS/OSS/VPC is a later resource design step, distinct from choosing the market/portal for account registration.

Preparation checklist:

1. **Owner:** legal entity name or registered owner, technical contact, and finance contact.
2. **Controlled email:** an organizational mailbox with its own MFA; domain administration, domain renewal, and email recovery permissions must be clear.
3. **Appropriate phone number:** an active number capable of receiving verification if required, with a procedure for changing the custodian.
4. **Password manager or secret vault:** a location approved by the organization for storing credentials and handover documents with restricted access.
5. **MFA option:** an authenticator app or another method supported by the actual account interface; define how to replace the device if the old device is no longer available.
6. **Payment method and cost policy:** approver, how billing notifications are received, budget limits, or cost alerts when the feature is available.

> Do not use a shared mailbox, a personal device, or an employee's phone number as the sole recovery point without ownership and handover management.

### 3.2. Create a Minimal Account Record

Assign an easily recognizable reference code, such as `cloud-alibaba-prod`, to distinguish production accounts from test accounts. This record should contain only **routing and responsibility information**, not plaintext passwords, OTP codes, recovery codes, or secret keys.

| Record field | Illustrative example | Responsible party |
| --- | --- | --- |
| Reference code | `cloud-alibaba-prod` | Platform owner |
| Login portal | Official URL verified by the security team | Platform owner |
| Owner | Approved department or legal entity | Account owner |
| Recovery email and phone number | **Reference** to a controlled record; do not store secrets here | Account owner |
| MFA method | Method type, device/custodian, supported alternative | Security owner |
| Incident response documentation path | Runbook location and official support contact | Security owner |
| Last review date | Date of non-disruptive access check and information verification | Platform owner |

## 4. Secure Account Setup Procedure

The following steps describe the control objectives and sequence. Button labels on the interface may differ; select a portal under an official Alibaba Cloud domain and verify HTTPS and the full domain name before entering information.

### Step 1 — Register and Verify Ownership Information

1. Visit the Alibaba Cloud account registration page appropriate for the selected market. Do not open registration links from unknown emails or messages.
2. Enter the information required by the portal: email/phone number, password, country/region, and other data if requested.
3. Complete email, phone number, identity, or payment method verification according to the applicable workflow. Some account/service types may have additional verification steps.
4. Sign in and verify the owner, contact methods, account portal, and billing details before granting access to others or creating resources.

Do not use an email controlled by a contractor or a departing employee to receive ownership notifications. If an account already exists, identify who owns it before creating duplicate accounts.

### Step 2 — Configure Password and MFA

The root account password must be **long and unique**, generated by a password manager, and never reused for email, Git, VPN, or internal tools. Where the password is stored must require strong authentication, have access controls, and have an approved handover mechanism.

In the account's security settings, enable **MFA** using a method currently supported by Alibaba Cloud for that account type. For MFA using a time-based one-time password (TOTP) authenticator app, scan the setup code only from an official login session and verify that a test code is accepted. Do not screenshot or send the QR code or MFA setup secret key via email or group chat. When the platform provides an MFA backup/recovery method, store it and assign usage permissions according to official guidelines, separate from daily-use devices.

After enabling MFA, perform a **supervised sign-out and sign-in** to ensure authorized personnel can complete verification. Do not deliberately lose or disable the MFA device just to test.

### Step 3 — Check Verification and Recovery Channels

In account/security settings, inspect the linked email addresses, phone numbers, and verification methods. Confirm that:

- The email can still receive notifications, has its own MFA, and has a procedure to regain access if the email provider experiences an incident.
- The phone number is under valid organizational control, the subscription is active, and there is a contact to handle SIM loss or number changes.
- Personnel authorized to modify this information are identified; changes to sensitive details must be logged, verified, and reported to the owner.
- Additional recovery options that are actually **supported by the platform** are configured; do not assume backup codes or a secondary recovery email address are always available.

Use only the update workflows presented by Alibaba Cloud. Changing an email, phone number, or MFA device typically requires additional verification; do not remove the old method before the new method is confirmed to work.

### Step 4 — Complete Profile and Notifications

Verify the owner's name and contacts for receiving security, billing, and payment notifications. If the account is used for an enterprise, complete identity or enterprise verification when required by the portal/service. Confirm which channels receive alerts for account changes, security events, and costs.

If enabling alerts or access logs, verify the actual destination and monitoring personnel. Alibaba Cloud provides services such as **ActionTrail** for tracking operational/API events and monitoring services, but the scope of recorded events, retention, and cost depend on configuration. Do not treat enabling a logging service as proof that every sign-in event or every action has been fully captured.

### Step 5 — Establish Operations via RAM

After securing the root account, provision operational personnel with RAM identities or a supported organizational identity federation mechanism. Grant only the permissions needed for their work, enforce MFA for interactive access where possible, and review permissions periodically. Automation should prefer RAM roles or appropriate temporary credentials instead of long-term access keys. Do not create root account AccessKeys for scripts, CI/CD, or applications.

For organizations, clearly separate **who holds account ownership**, **who administers systems**, and **who manages billing**. Being able to create ECS instances or read OSS does not mean someone needs permission to alter recovery information.

### Step 6 — Document and Hand Over

Update the account record, runbook location, support contacts, change approvers, and review schedule. Grant documentation permissions sufficient for those responsible for account recovery to access it during an incident, without exposing information that could be abused to impersonate the owner.

## 5. Threat Model for Recovery Information

| Risk | Typical scenario | Prevention and detection measures |
| --- | --- | --- |
| Recovery mailbox compromise | Attacker reads password reset links | Email MFA, email forwarding controls, unusual sign-in alerts, domain administration |
| Phone number hijacking | Unauthorized SIM swap, transfer of number ownership | Carrier subscription protection, SIM/number change alerts, additional verification channels where supported |
| Loss of MFA device | Device damaged, lost, employee leaves | Tested device handover/replacement and recovery support procedures prepared in advance |
| Phishing | Fake sign-in page or support email | Verify official URL, use password manager matching the exact domain, never share OTPs with callers |
| Leak of password, AccessKey, or session | Secret committed to Git, logs, tickets, or chat | Secret vault, least-privilege RAM, revoke/rotate credentials, activity review |
| Loss of organizational ownership | Email/phone belongs to a departed individual | Organizational ownership, handover records, periodic reviews, at least two people involved in incident response per authorization |
| Unauthorized information changes | Linked email/MFA changed after account compromise | Security change alerts, appropriate history checks, emergency response procedure |

### 5.1. Dependency Chain That Must Be Protected

Alibaba Cloud recoverability can depend on multiple systems **outside** Alibaba Cloud:

- Corporate email depends on the email provider, mail system administration rights, and the domain.
- The domain depends on the registrar account, DNS, renewal period, and payment channel.
- The phone number depends on the telecom carrier, subscription management rights, and SIM status.
- The password vault depends on its own login mechanism, MFA, and emergency access procedure.
- The MFA device depends on custody, device replacement, and supported recovery options.

For example: `ops@example.invalid` is the recovery mailbox, but the domain has expired and no one holds registrar admin rights anymore. In that case, even if the Alibaba Cloud account has not been breached, the organization may be unable to receive verification emails to change the password. Therefore, recovery review schedules must include external dependencies as well.

### 5.2. Protecting Data While Remaining Able to Respond

Apply the **two-person control** principle for particularly sensitive actions according to organizational policy: one person initiates, and a second independent person verifies/approves. For information such as passwords, MFA seeds, verification codes, or identity documents, use an approved vault with access controls; do not copy them into tickets or team documents. Recovery procedures should clearly state *who may request*, *who approves*, *trigger conditions*, and *how post-operation records are kept*.

Do not confuse separation of duties with sharing the same root account among multiple people for daily logins. The root account should rarely be used; each administrator should have an individual operational identity so actions are traceable.

## 6. Recovery Procedures by Scenario

Before taking action, responsible personnel must confirm they are accessing the **official Alibaba Cloud portal** and distinguish credential loss incidents from signs of account compromise. Steps such as resetting a password, changing contact channels, or unbinding MFA may trigger additional identity verification. There is no single self-service recovery procedure guaranteed to succeed in every case; if no valid verification method remains, contact official support channels.

### Scenario A — Forgotten Password, Verification Channels Still Controlled

1. Open the official sign-in page directly and select the **forgot/reset password** option if provided.
2. Complete verification using the channels requested by the system; do not forward verification links or codes to others.
3. Set a unique new password; update the record in the approved password vault.
4. Verify sign-in, MFA status, linked email/phone number, and recent security changes.
5. If there are signs of credential exposure, revoke affected sessions/keys using platform-supported capabilities and inspect RAM permissions and account activity.

### Scenario B — Lost Phone or MFA App

1. Report the incident to the security contact / account owner; assess whether the device was **stolen** or merely **broken** to determine urgency.
2. Check the alternative/recovery MFA methods actually configured on the account and the Alibaba Cloud documentation for that account type.
3. If a valid session is still active and the interface allows switching MFA methods, perform the change with approval and verify the new method before removing the old one.
4. If no required verification factor remains, use the official identity verification and support workflow; never ask support staff or others to bypass verification.
5. After recovery, review available sign-in/operation history and update the MFA device custody record.

### Scenario C — Loss of Access to Email or Phone Number

1. Identify the lost channel and cause: locked mailbox, expired domain, deactivated subscription, SIM swap, or suspected compromise.
2. Prioritize regaining control of that channel through the email provider, domain registrar, or carrier under valid organizational ownership.
3. If another verification method remains available, use the update workflow in Account Center according to current requirements.
4. If all necessary channels are unusable, contact Alibaba Cloud support through the official portal. Prepare ownership proof required by support, such as organizational records, billing transactions, and relevant registration data; submit documents only through verified channels.
5. After updating the recovery channel, test receiving a non-sensitive notification and complete the handover of the new information.

### Scenario D — Suspected Account Compromise

This is a security incident, not merely a password reset request. Activate the organization's incident response procedure: record timestamps and indicators, use trusted devices/channels, secure email and phone numbers, and contact official support if control is lost. Once sufficient valid access is established, rotate exposed credentials, disable or rotate relevant AccessKeys, inspect RAM and resource changes, and reconcile anomalous activity/billing.

Prioritize preserving evidence according to the organization's security policy before making changes that could erase traces. Do not declare the account safe solely because you can log back in; inspect the scope of unauthorized access, created/modified resources, data impact, and incurred charges.

### Scenario E — Administrator Leaves or Changes Department

1. Verify that the root account remains under organizational management and recovery channels no longer depend on the departing individual.
2. Revoke or adjust RAM permissions, access sessions, and credentials within the handover scope per HR procedures.
3. Transfer custody of MFA devices and linked email/phone numbers if necessary via supported change workflows; require confirmation from an independent approver.
4. Update the runbook, billing contacts, and review schedule; retain handover records per policy.

## 7. Recovery Runbook and Change Governance

A runbook helps the operations team act consistently during emergencies. This document must remain accessible even if internal systems or SSO are disrupted. Do not store secrets in the runbook; reference only the secret vault or the organization's secret control process.

An **illustrative** record structure, which must be populated with approved details in actual deployment:

```yaml
account_reference: cloud-alibaba-prod
provider: Alibaba Cloud
portal_reference: "Verified official URL"
owner_role: "Role responsible for account ownership"
security_approver_role: "Independent approver"
recovery_channels_reference: "Record ID in account governance vault"
mfa_custody_reference: "MFA device custody procedure ID"
support_reference: "Verified official support path"
incident_runbook_reference: "SEC-CLOUD-ACCOUNT-RECOVERY"
last_review_date: "YYYY-MM-DD"
```

The process for handling recovery information change requests should include these checkpoints:

| Stage | Minimum evidence | Completion criteria |
| --- | --- | --- |
| Open request | Reason, account reference, requester, timestamp | Request ID and responsible person assigned |
| Verify | Cross-check via pre-registered trusted channel; risk assessment | Requester has authority |
| Approve | Independent approval per policy | Authorized to proceed with sensitive action |
| Execute | Make change on official portal; do not record secrets in the log | New method verified successfully |
| Validate | Sign in / verify safely; monitor change notifications | Organization does not lose access |
| Close | Update runbook, change log, owner, and next review date | Who, why, and outcome are traceable |

Keeping documentation and approval authority across multiple roles does not mean every approver needs to know the root password. They must verify the request is valid, while the operation itself is executed through secure methods defined by the organization.

## 8. Hands-On Practice: Setting Up and Self-Assessing Recoverability

**Scenario:** A development team is preparing to run an application on Alibaba Cloud using ECS, OSS, and databases. The team has one company-owned account and three operators. The goal of this practice is to ensure administrative control is not lost if one person leaves or loses their phone. No billable resources need to be created to complete this exercise.

**Prerequisites:** The practitioner is authorized by the account owner to view and modify relevant security configurations. Only change passwords, emails, phone numbers, or MFA on a real account with approval and an appropriate recovery plan; viewing information and tabletop simulations can be done first.

### Part A — State Inventory

1. Identify the login portal, account name/reference code, and official ownership contact.
2. Check whether the root account has MFA enabled; record the **enabled/disabled status** and device custodian without copying OTP codes or seeds.
3. Check the email, phone number, and security notification channels; record the custodian for each channel without publishing personal data to a study group.
4. Review how the root account is used in daily work; list tasks that can be moved to appropriately scoped RAM users/roles.
5. Assess the recovery mailbox and domain: if Alibaba Cloud cannot be accessed, who can recover the email and who maintains the domain?

### Part B — Configuration Hardening

1. Create or update a strong, unique password in the approved secret vault **if** the learner is authorized to make changes.
2. Enable supported MFA if missing, with a designated owner and approver; test signing back in safely.
3. Remediate outdated recovery channels via official procedures; do not remove the old method before the new one is verified.
4. Verify that operators use RAM instead of sharing the root password; propose specific permission scopes for their tasks.
5. Create a runbook record following the template in Section 7 within the approved documentation system.

### Part C — Tabletop Exercise

Assume at 09:00, the holder of the root account's MFA device reports a lost phone and will leave the company at the end of the day. Describe who receives the incident, who verifies ownership, which recovery channels remain operational, when to contact Alibaba Cloud support, and what evidence must be preserved. Then evaluate the additional scenario where the recovery email is locked at the same time.

The drill tests only **decision-making and contact readiness**; do not intentionally delete the MFA device, lose a SIM, or disable the account to test. If an authorized contact or platform-supported option cannot be identified, record that as a gap to be addressed before placing critical systems on the account.

### Completion Criteria

| Criterion | Expected evidence |
| --- | --- |
| Clear ownership | Responsible person/department and official login portal identified |
| Sign-in protection | Unique password, MFA configured, and safe login tested |
| Operational recovery channels | Valid email/phone number, designated custodian, and loss-handling plan |
| Reasonable delegation | Daily tasks can use RAM; no reliance on sharing the root account |
| Handover readiness | Runbook includes approver, support contacts, and review date |
| Drill results | Documented resolution paths for MFA loss and simultaneous channel loss, plus gaps to remediate |

## 9. Periodic Maintenance and Common Pitfalls

Setting things up once is not enough. During operations, email providers may change, custodians may switch roles, phone numbers may be retired, and verification mechanisms may evolve on the platform. Inspection schedules can be based on account criticality; for example, quarterly reviews and immediately upon personnel changes, phone number changes, domain changes, or security alerts.

Each review should confirm ownership, MFA, accessibility of linked mailboxes, phone subscription status, backup contacts per policy, RAM permissions, anomaly alerts, billing, and runbook updates. When readiness checks are needed, prefer **non-disruptive** activities rather than actually triggering lockouts or credential resets.

Mistakes to avoid:

- **Using the root account for CI/CD:** One exposed AccessKey can lead to broad compromise. Delegate via RAM and use temporary credentials when appropriate.
- **Assuming email MFA is enough:** If the domain expires, the email admin loses access, or email auto-forwards to an unknown mailbox, recovery can still be abused.
- **Storing MFA QR/seeds in a team wiki:** Anyone who reads the seed can generate the same codes as the authenticator device. Store only via approved secret management workflows.
- **Keeping a departing employee's phone number:** Verification may go to someone no longer authorized. Replace it through a controlled process before the handover date.
- **Treating support as a way to bypass verification:** Providers may require proof of ownership and do not guarantee immediate recovery. Protect channels and registration data upfront.
- **Not checking for changes after an incident:** Changing a password does not automatically revoke all API keys, active sessions, or revert modified resources.

## 10. Principles Carried Forward to Subsequent Lessons

The account is the ownership boundary encompassing VPC, ECS, OSS, databases, containers, serverless, monitoring, and billing. Subsequent deployment lessons must inherit the foundation established here: a protected root account, operators with appropriate RAM identities, securely managed application credentials, and the organization's ability to recover access when an incident occurs.

Whenever creating new resources, always tie responsibility to **who owns the account**, **who is granted operational permissions**, and **who can recover it**. These are the three foundational conditions for operating Alibaba Cloud safely and sustainably.
