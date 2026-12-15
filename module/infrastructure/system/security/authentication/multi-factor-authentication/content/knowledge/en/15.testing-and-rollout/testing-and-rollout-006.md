# Pilot Rollout, Mandatory Expansion, and Effectiveness Evaluation

## 1. Problem to Solve

Enabling MFA across an entire organization overnight frequently causes account lockouts, missing backup factors, surging help desk tickets, and dangerous workarounds to "unblock people quickly." A reliable rollout must reduce account takeover risk while preserving legitimate access, measure actual impact, and address groups facing barriers.

This lesson builds a roadmap from current-state discovery to pilot, phased expansion, mandatory enforcement, and continuous improvement. The subject is **general security policy**, independent of framework or programming language. MFA does not replace identity governance, session controls, fraud detection, or recovery policies.

## 2. Scoping and Segmentation Before Pilot

Inventory at least these groups: privileged administrators, office staff, frontline workers, contractors, partners, customers, remaining shared accounts, bot/service accounts, and emergency accounts. Do not force accounts without interactive human sessions into OTP flows; for service identities, choose appropriate non-human credentials and dedicated workload identity policies.

Survey all login entry points: central IdP, SSO, VPN, web/mobile apps, legacy systems using app passwords, CLI access, APIs, RDP/SSH, password reset paths, recovery accounts, and sensitive privilege-granting steps. Any path capable of issuing a session or token without obeying the same MFA policy undermines the rollout.

Measure baselines before changing anything:
- Share of accounts currently holding strong factors, TOTP, SMS, or lacking compatible devices; segmented by account type.
- Login success rates, completion durations, failures, and support tickets; separate usability errors from attack activity.
- Detected account takeover/credential stuffing incidents, data limitations, and reporting lag.
- Frequency of factor resets, recoveries, phone number changes, lost phones, and sync errors.
- Specific rules regarding personal data, accessibility, shared devices, and legal jurisdictions.

Baseline figures must define measurement methods, sources, and observation windows; never use total logins as the denominator for factor enrollment rates.

## 3. Setting Assurance-Driven Target Policies

The objective is not "having any second verification step," but ensuring authentication outcomes fit assets, threat models, and business requirements. For instance, administrator accounts may require phishing-resistant methods like FIDO2/passkeys or security keys; regular user accounts may have a migration path from OTP to stronger methods with an approved fallback policy.

**Enrollment policy:** require re-authentication when adding factors, permit more than one backup factor where appropriate, notify and audit changes. **Authentication policy:** block legacy bypass paths, distinguish assurance of TOTP/SMS vs. passkeys, require step-up for settings changes or fund transfers. **Recovery policy:** establish identity evidence and risk controls that are not dangerously weaker than login. **Exception policy:** require owner, justification, time limit, compensating controls, and independent approval; never turn on permanent "no MFA" for an entire group.

Put policies into versioned, audited configuration. You need to know who made changes, whom they apply to, before/after states, and where rollback executes. Rollout tests must verify policy at the server/API layer, not merely by inspecting the UI.

## 4. Designing an Intentional Pilot

Select a representative sample rather than only highly technical staff. The pilot should include users on personal/corporate devices, varied network regions, people with disabilities, shift workers, staff without stable phone numbers, system administrators, and IT support. Each group needs an owner, test scenarios, feedback channel, and authority to pause expansion upon critical defects.

Roll out across four phases:

| Phase | State | Phase transition criteria |
| --- | --- | --- |
| Preparation | Communications, factor testing, recovery guides, baselines, and dashboards | No blockers regarding bypass paths or support permissions |
| Voluntary/controlled pilot | Small group enrolls and uses MFA daily | Sufficient scenario coverage; tickets and accessibility handled |
| Phased enforcement | Enforce first for high-risk groups, then other cohorts | Enrollment rate, login success, support capacity, and security gates met |
| Stabilization/improvement | Gradually retire exceptions, boost phishing-resistant methods, monitor | Long-term owner and review schedule in place |

Do not use an arbitrarily picked "pretty" percentage threshold to overlook security flaws. For example, 99% login success cannot compensate for 1% of API flows issuing sessions while skipping MFA. Security blockers must be resolved before expanding.

## 5. Pre-Enforcement Testing Matrix

For each cohort, test unenrolled users, users with one enrolled factor, users with backups, lost devices, password resets, logins from new devices, old sessions, API access, behaviors flagged by the risk engine, and IdP outages.

| Case | Action | Mandatory result |
| --- | --- | --- |
| Unenrolled user | Login after enforcement milestone | Guided verified enrollment; no full session granted before satisfying policy |
| Holds compliant passkey | Normal login | Fresh challenge, origin/RP binding, allowed by policy |
| User loses phone | Selects recovery | Verified and audited; not reliant solely on a potentially compromised email |
| Legacy application | Calls older API/endpoint | Cannot bypass MFA via tokens/sessions lacking assurance |
| Shared device | Logout or user switch | Does not inherit session/remembered device for the wrong user |
| Privileged admin | Login/step-up | Strong method meeting threshold, fully logged |
| Temporary exception | Attempt after expiration | Mandatory policy takes effect; no auto-renewal |

Supplement with tests for performance, accessibility, help-desk escalation, UI localization, and support quality. Communications should clearly state why MFA matters, what users need to do, how to spot fake prompts, and official support channels.

## 6. Measuring Effectiveness Without Misleading Metrics

**Adoption:** users completing compliant factor enrollment divided by in-scope users, excluding non-human accounts per explicit rules. **Enforcement:** logins genuinely satisfying policy divided by logins subject to policy; must measure APIs and legacy paths too. **Security outcome:** shifts in account takeovers, successful credential stuffing, phishing, and bypasses, accounting for reporting lag. **Usability:** completion rate, authentication duration, attempt counts, tickets per thousand users, fallback/recovery rates, and disproportionately impacted groups.

Hypothetical dashboard example:

~~~text
cohort=staff-wave-2
eligible_users=1200
enrolled_policy_compliant=1140
enrollment_rate=95%            # 1140/1200
required_logins=18000
verified_at_required_level=17820
enforcement_rate=99%            # 17820/18000
recovery_requests=36
support_tickets=58
security_bypass_findings=0      # never infer from enrollment_rate
~~~

These are illustrative numbers; denominators, sources, and confidence must be proven before reporting conclusions. If completion drops, analyze by network, device, user group, and method rather than simply blaming users.

Beware of vanity metrics: users turn on MFA but pick weak methods; the main app enforces MFA while a mobile API still bypasses it; users are prompted too often causing MFA fatigue; ticket counts drop because users do not know how to reach support. Evaluation should combine technical logs, surveys, and incident reviews.

## 7. Organizing Communications and Support

Ahead of enforcement milestones, provide concise guides, accessible screenshots, walkthrough sessions, device policies, backup options, and clear timelines. Never ask users to send OTPs, recovery codes, or QR images containing secrets to the help desk. Support staff must properly verify identity when resetting factors, follow least privilege, log actions, and enforce separation of duties with approvals for sensitive accounts.

Prepare runbooks for: lost/replaced devices, phone number transfers, locked factors, provider outages, users unable to reach their current method, and business travel without cellular signal. Exception workflows must have time limits, owners, and automated alerts approaching expiry. Temporary account locks must not mean dropping MFA.

## 8. Safe Rollback and Phase Gates

Rollback cannot simply mean disabling MFA tenant-wide. Prepare options upfront: pause cohort expansion, revert to a tested policy version, restore provider configuration, use already-enrolled backup methods, or invoke monitored emergency access procedures. For privileged resources, **never** reduce assurance just because a campaign missed a KPI.

Specify stop triggers: discovered bypass, session data loss, corrupted challenge states, widespread provider outage without backup, lockout rate exceeding organization-approved thresholds, or severe accessibility defects. Who has authority to stop? Who must confirm recovery? How is evidence captured before changing policy? Answer these questions before rollout.

## 9. Campaign Evaluation Exercise

Suppose an enterprise has 3,000 staff, 120 administrators, 400 frontline workers who rarely use personal phones, and 250 contractors. Perform the following:
1. Define cohorts, risk-based policies, preferred methods, and backup options.
2. Design a representative pilot including screen readers and weak networks.
3. Propose five KPIs with clear numerators/denominators, at least three non-adoption metrics.
4. Write four rollback/stop scenarios and the evidence to collect.
5. Design a procedure to handle an administrator losing their security key without creating a backdoor.
6. Describe how to detect a legacy API still issuing tokens without step-up.

**Key takeaway:** an MFA rollout succeeds when methods and policies are genuinely enforced, no bypass paths exist, legitimate users retain access, incidents have handling procedures, and metrics are verifiable. "Enabling MFA for 100% of accounts" is only part of the outcome.
