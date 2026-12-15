# Authentication control — Authentication controls and compliance evidence

> **Chapter:** Compliance  
> **Topic:** Authentication control

**Authentication control** is the set of policies, processes, technologies, and control evidence that ensure only an appropriate principal can prove its identity and establish access to a system. In a compliance context, an organization needs to demonstrate that authentication mechanisms are designed appropriately for risk, deployed consistently, operated continuously, and independently testable.

Authentication control is not just enabling MFA or setting password rules. Its scope covers the identity and credential lifecycle, enrollment, login, step-up, federation, session, recovery, privileged access, service identity, revocation, monitoring, and exception handling. A control may be very well written on paper yet still be ineffective if shared accounts exist, recovery has a weak bypass, sessions are not revoked, or operational evidence is not retained.

This lesson belongs to the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, helping learners understand identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. The compliance focus is on turning control requirements into verifiable control objectives, assigning owners and scope, collecting evidence safely, evaluating design/operating effectiveness, and addressing gaps responsibly.

## 1. Learning outcomes

After this lesson, learners can:

1. Explain authentication control and distinguish between authentication, authorization, identity governance, and compliance evidence.
2. Construct a control objective, control activity, owner, scope, frequency, and evidence.
3. Map authentication requirements to appropriate frameworks/standards without confusing mapping with compliance certification.
4. Evaluate passwords, MFA, passkeys, certificates, federation, sessions, and recovery according to risk.
5. Design dedicated controls for privileged accounts, workforce, customer, and workload identities.
6. Verify enrollment, account lifecycle, access reviews, revocation, and exception management.
7. Distinguish between design effectiveness and operating effectiveness.
8. Collect evidence with provenance, timestamps, scope, and integrity without storing secrets.
9. Design tests of control, sampling, walkthroughs, and remediation tracking.
10. Avoid anti-patterns such as shared accounts, MFA bypasses, stale access, weak recovery, and purely formal evidence.

## 2. Authentication control in governance systems

Authentication answers the question of how a principal proves control over a credential. Authorization decides what a principal is allowed to do on a resource. Identity governance manages the creation, modification, review, and termination of identities/permissions. Compliance evaluates whether those activities meet criteria and are proven by evidence.

| Concept | Question | Control example |
| --- | --- | --- |
| Authentication | Who is proving identity? | MFA, passkey, certificate |
| Authorization | What is the principal allowed to do? | Role, permission, resource policy |
| Identity governance | Who is granted and allowed to retain an account/permissions? | Joiner-mover-leaver, access review |
| Session management | How long does authenticated access persist? | TTL, rotation, revocation |
| Compliance | Does the control meet criteria and operate effectively? | Policy, test, evidence, audit trail |

An organization cannot prove authentication controls solely with a screenshot of an MFA configuration page. It must prove that the policy applies to the right population, accounts are actually protected, exceptions are approved, recovery does not bypass the control, and operations are monitored.

## 3. From compliance requirements to control objectives

Requirements in laws, contracts, frameworks, or internal policies are often written at an objective level. Organizations must translate them into observable and testable activities.

### 3.1. Structure of a control

A good control description should define:

- **Control ID:** unique identifier;
- **Objective:** security outcome to be achieved;
- **Risk addressed:** risk if the control is absent;
- **Scope:** systems, tenants, user population, environments, and account classes;
- **Owner:** person accountable for design/operation;
- **Operator:** team performing the activity;
- **Frequency/trigger:** periodic or event-driven;
- **Procedure:** execution steps;
- **Evidence:** evidence generated;
- **Exception path:** how exceptions are approved and tracked;
- **Test procedure:** how design and operation are tested;
- **Retention:** evidence retention period per policy.

### 3.2. Example control objective

**Objective:** Accounts with access to sensitive data must use an authentication method that meets the approved assurance level.

**Control activity:** The IAM service enforces policy by account class and resource sensitivity; privileged accounts require phishing-resistant MFA; adding or removing an authenticator requires reauthentication and auditing.

**Evidence:** Policy version, list of in-scope accounts, data-minimized authenticator status, enrollment events, exception approvals, and periodic test results.

### 3.3. Controls must be testable

A statement like "all accounts must be secure" is too broad. It must be converted into testable propositions, for example:
- Active workforce accounts have an owner and an appropriate employment status;
- Privileged accounts are protected by MFA per policy;
- Departing accounts are disabled within SLA;
- Recovery transactions are single-use;
- Sessions are revoked after a compromise event per procedure;
- Exceptions have an approver, justification, and expiration date.

## 4. Control frameworks and how to map them

Frameworks provide criteria for organizations to build or assess controls. Not every framework applies to every organization, and a mapping does not by itself prove compliance.

| Framework/requirement source | Authentication-related topics | How to use |
| --- | --- | --- |
| NIST SP 800-63 series | Identity proofing, authenticators, federation, and lifecycle | Designing assurance and technical requirements |
| NIST SP 800-53 | Account management, identification/authentication, authenticator management, audit | Building a control catalog and assessment procedures |
| ISO/IEC 27001:2022 and 27002 | Access control, identity management, authentication information, access rights | ISMS risk treatment and control operation |
| SOC 2 Trust Services Criteria | Logical access, credential protection, access removal, and monitoring | Demonstrating controls within engagement scope |
| PCI DSS | User identification, authentication, MFA, and access control in cardholder data environments | Applying per assessed PCI scope and version |
| CIS Controls/Benchmarks | Accounts, access, secure configuration, and audit | Technical baselines and hardening |
| Data protection regulations/contracts | Protecting accounts and personal data | Identifying obligations by jurisdiction and contract |

### 4.1. Mapping does not equal compliance

An internal control may support multiple criteria, but an auditor still needs to verify scope, implementation, evidence, and operating period. A mapping row in a spreadsheet does not prove that a control operates.

### 4.2. Specifying version and scope

When using a framework, explicitly record:
- Name and version;
- Control/criterion reference;
- Applicability;
- In-scope systems/tenants;
- Shared responsibility with cloud/IdP/vendors;
- Rationale if a control is not applicable;
- Evidence source and test method.

Do not mix requirements from multiple versions without citing sources. For standards that receive updates, confirm the version required by contracts, assessors, or regulators.

### 4.3. Do not claim certification on behalf of an organization

Implementing a few controls does not automatically make an organization "ISO-certified," "SOC 2 compliant," or "PCI compliant." Certification/attestation depends on scope, independent assessment, review period, evidence, and criteria beyond authentication.

## 5. Risk-based control design

Controls must be commensurate with risk. An account reading public content does not have the same requirements as an identity system administrator account or a service account with bulk data access.

### 5.1. Assessment factors

- Data sensitivity and value;
- Account privileges and blast radius;
- Potential financial/operational impact;
- Threat model and likelihood of phishing/credential theft;
- Principal type: workforce, customer, partner, workload;
- Access devices and environments;
- Recovery and support capabilities;
- Legal, contractual, and framework obligations;
- Monitoring, detection, and revocation capabilities.

### 5.2. Account classification

| Account class | Example | Control direction |
| --- | --- | --- |
| Workforce standard | Regular employees | Policy-based MFA, lifecycle, and access reviews |
| Privileged | Admins, security operators | Phishing-resistant MFA, PAM/JIT, approval, audit |
| Customer | Learners, customers | Assurance aligned with sensitivity and fraud risk |
| Partner/vendor | Third-party accounts | Federation or dedicated accounts, scope, and expiry |
| Workload/service | API services, workers | Workload identity, short-lived credentials, mTLS |
| Emergency | Break-glass | Independent credentials, narrow scope, dual control, and review |

### 5.3. Do not use one policy for all accounts

A single policy may be too weak for admins or too rigid for low-risk users. Policies should classify accounts and actions, while avoiding uncontrolled exceptions.

## 6. Password and authenticator controls

### 6.1. Password storage

Controls should verify:
- Passwords are stored using an appropriate password hashing/KDF scheme with a unique salt;
- Plaintext or reversible encryption is not stored unless there is a specific architectural requirement;
- Weak/breached passwords are screened per policy;
- Reset tokens are protected and have a TTL/one-time use;
- Passwords are not written to logs, traces, analytics, or support tickets;
- Rate limiting and monitoring are in place for authentication abuse.

### 6.2. Password policy

Policies should be based on the organization's chosen standard and threat model. Avoid imposing unconditional periodic password rotation rules without justification; prioritize length, password screening, MFA, compromise detection, and resets when indicators warrant. Do not claim a specific configuration is mandatory across all frameworks.

### 6.3. Authenticator lifecycle

Each authenticator must:
- Be enrolled after appropriate proofing;
- Be bound to a specific principal;
- Have an active/revoked/lost state;
- Have an owner or account owner;
- Have enrollment and removal events;
- Have replacement and revocation procedures;
- Be reviewed according to risk.

### 6.4. Secret management

Secret credentials must have least-privilege access, encryption at rest and in transit, rotation per policy, and compromise-handling procedures. Do not include secrets in evidence packages.

## 7. MFA and phishing-resistant authentication

MFA is an important control, but not all MFA provides the same level of phishing resistance.

### 7.1. MFA control objective

- Identify which accounts/actions require MFA;
- Verify MFA is enforced server-side;
- Define acceptable factors;
- Manage enrollment and recovery;
- Record bypasses/exceptions;
- Test post-MFA sessions and step-up;
- Monitor factor removal/replacement.

### 7.2. Distinguishing factor types

SMS OTP, email OTP, TOTP, and standard push notifications can be phished or relayed. Passkeys/WebAuthn and security keys can resist phishing via RP/origin binding when implemented properly. Certificates/mTLS can protect service authentication if private keys, peer identity, and channel validation are configured properly.

Do not mark an account as phishing-resistant simply because it has two factors.

### 7.3. Privileged access

For admins and high-blast-radius operations, consider:
- Phishing-resistant MFA;
- Backup security keys;
- Privileged access workstations;
- Just-in-time elevation;
- Approval/dual control;
- Recent reauthentication close to the operation;
- Appropriate session recording/auditing;
- Controlled break-glass access.

### 7.4. MFA evidence

Evidence should demonstrate that the policy is enforced, accounts are in scope, and authentication events meet requirements. There is no need to collect OTPs, biometric templates, or private keys to prove MFA.

## 8. Passkey and WebAuthn controls

Passkeys are public-key credentials. The RP stores the public key and credential metadata; the private key is protected by the authenticator/platform.

### 8.1. Required controls

- RP ID and origin allowlist are configured accurately;
- Challenges are random, have a TTL, and are consumed once;
- The server verifies type, origin, RP ID hash, signature, and flags;
- User verification is required per policy;
- Credential IDs are bound to the correct principal;
- Enrollment requires appropriate reauthentication/step-up;
- Credential removal and lost-device revocation are audited;
- Recovery is no weaker than the required assurance level.

### 8.2. Synced passkeys and device-bound credentials

Synced passkeys depend on the security of the sync account and platform recovery. Device-bound credentials can reduce certain sync risks but increase lockout risk. Compliance evidence should record which policy types are accepted, rather than assuming all passkeys have identical properties.

### 8.3. Safe evidence

Pseudonymized credential references, registration timestamps, state, UV policy results, and verifier versions may be stored. Do not store private keys, biometric data, or raw assertions unless there is an assessed need.

## 9. Certificate and workload identity controls

Certificate authentication is commonly used for mTLS, smart cards, devices, or workloads. Controls must manage both the PKI lifecycle and authorization mapping.

### 9.1. PKI lifecycle

- CAs and trust anchors are managed;
- Enrollment includes identity proofing;
- Subject/SAN/EKU/key usage are appropriate;
- Private keys are protected;
- Certificates have expiry and rotation;
- Revocation is handled;
- Certificate inventory has owners;
- Certificate compromise has an incident procedure.

### 9.2. Workload identity

Services should use dedicated identities, short-lived credentials, and restricted audiences/scopes. Do not use shared, non-expiring API keys for all services. mTLS authenticates the workload peer and protects the channel; the backend still needs authorization on actions/resources.

### 9.3. Evidence

Evidence may include certificate inventories, issuance/revocation events, CA configuration reviews, rotation reports, and connection tests using revoked certificates. Do not attach private keys or secrets.

## 10. Federation, SSO, and identity linking

Federation transfers authentication results from an IdP to a relying party. Trust must rely on configured issuers, keys, audiences, and protocol validation.

### 10.1. OIDC

The RP must verify signature, issuer, audience, nonce, expiry, and token type per the flow. ID tokens are intended for the OIDC client; access tokens are intended for the resource server. Claims such as acr/amr/auth_time only carry meaning according to defined agreements and mappings.

### 10.2. SAML

The SP must verify signature, issuer, audience restriction, recipient/destination, time conditions, and replay. AuthnContext must be explicitly mapped to the assurance policy; do not trust a URI merely because its name sounds strong.

### 10.3. Identity linking

Do not automatically link accounts solely because emails match. Control over both the existing identity and the new identity must be verified, issuer + subject mappings retained, and auditing along with unlink/recovery procedures maintained.

### 10.4. Shared responsibility

A third-party IdP may be partially responsible for authentication. The relying party must still verify tokens/assertions, check account state, tenant membership, authorization, and handle deprovisioning per contract.

## 11. Session and token controls

Successful authentication typically creates a session or token that can persist longer than the login action itself.

### 11.1. Session requirements

- Session identifiers have sufficient entropy and are rotated after authentication/privilege changes;
- Cookies have appropriate Secure, HttpOnly, and SameSite attributes;
- Idle timeouts and absolute lifetimes are defined;
- Logout/revocation takes effect;
- Sessions are bound to the principal and authentication context;
- Step-up updates assurance properly;
- Session fixation and CSRF are controlled.

### 11.2. Token requirements

- Issuer, audience, signature, expiry, and token type are verified;
- Scopes/claims are minimized;
- Access token TTL is appropriate;
- Refresh token rotation/reuse detection is in place;
- Key rotation and revocation policies exist;
- Tokens are not placed in URLs or logs;
- Sender-constrained tokens are used when required by the threat model.

### 11.3. Evidence

Retain policy/version, TTL configurations, revocation test results, aggregated session events, and exceptions. Do not store real tokens/cookies in audit evidence.

## 12. Account lifecycle and access governance

Authentication controls cannot be separated from managing accounts from creation through termination.

### 12.1. Joiner-mover-leaver

- Joiner: accounts are created from an authoritative HR/CRM/tenant source;
- Mover: role/tenant/team changes trigger permission reviews;
- Leaver: accounts, sessions, tokens, API keys, and certificates are revoked within SLA.

### 12.2. Dormant and orphan accounts

Detect accounts that no longer have an owner, accounts inactive past a threshold, service accounts without an accountable owner, or vendor accounts whose contracts have ended. Dormant accounts do not necessarily have to be deleted immediately, but require disable/review and retention policies.

### 12.3. Access review

Owners must confirm that accounts and permissions are still needed. Reviews should include:
- Principal and owner;
- Account class;
- Tenant/role;
- Privileged groups;
- Authenticator state;
- Last activity and exceptions;
- Decision: retain, modify, suspend, or revoke.

### 12.4. Shared accounts

Shared accounts reduce accountability and make it hard to prove who performed an action. Avoid shared accounts for human users. If a technical scenario requires one, require an owner, checkout, secret rotation, attribution, and exception approval; prefer dedicated workload identities.

## 13. Privileged access and emergency accounts

Privileged accounts have high impact and therefore require stronger controls than standard accounts.

- Phishing-resistant MFA per policy;
- Admin accounts separated from daily-use accounts;
- JIT elevation and short durations;
- Approval/dual control for critical actions;
- Comprehensive auditing;
- Session/token revocation;
- Periodic reviews;
- Dedicated break-glass accounts that are tested in drills.

Break-glass is not a permanent exception. Every use must have a reason, actor, approver if required by policy, timestamp, scope, actions taken, and post-use review.

## 14. Recovery and exception management

Recovery is a common point that weakens authentication controls.

### 14.1. Recovery controls

- Risk-appropriate identity proofing;
- Recovery tokens/codes with entropy, TTL, and subject/purpose binding;
- One-time consumption and replay protection;
- Helpdesk roles/approvals/dual control;
- Notifications to verified channels;
- Handling of existing sessions/tokens;
- Revocation of old credentials upon loss/compromise;
- Audit evidence containing no secrets.

### 14.2. Exceptions

Each exception requires:
- Justification and risk assessment;
- In-scope systems/accounts;
- Compensating controls;
- Owner and approver;
- Start date and expiry;
- Remediation plan;
- Additional monitoring;
- Review and closure of the exception.

Do not allow a "temporary exception" with no expiration date or no owner.

### 14.3. Compensating controls

If a requirement cannot be implemented immediately, a compensating control must reduce the same risk to a justifiable level. For example, network restrictions are not automatically equivalent to MFA; a compensating control must be evaluated against the threat model, scope, and evidence.

## 15. Logging, monitoring, and audit trail

Authentication controls require sufficient telemetry to detect and reconstruct events, while never storing credential secrets.

### 15.1. Events to record

- Authentication success/failure and reason class;
- Authenticator enrollment/removal/revocation;
- Password resets and recovery outcomes;
- MFA challenges/step-up;
- Token issuance/refresh/revocation;
- Session creation/renewal/revocation;
- Privileged logins/elevations;
- Federation/IdP issuer and context;
- Admin/helpdesk actions;
- Policy changes and exception approvals.

### 15.2. Integrity and access

Audit logs should have separated read/write permissions, integrity protection, reliable timestamps, retention, and alerts when logging is interrupted. Access to sensitive logs also requires auditing.

### 15.3. Do not log secrets

Do not log passwords, OTPs, recovery codes, access/refresh tokens, session cookies, private keys, or full secret-bearing assertions. Use references/pseudonymized identifiers and authorized evidence links.

### 15.4. Monitoring

Monitor for brute force, spraying, credential stuffing, MFA fatigue, token reuse, session anomalies, recovery abuse, certificate expiry/revocation, and admin activity. Alerts need an owner, severity, runbook, and disposition.

## 16. Privacy and data minimization in evidence

Audit evidence may contain personal data. Collect only the information necessary to prove the control.

- Use aggregates or pseudonymous references where possible;
- Limit raw email, phone, IP, and device details;
- Enforce access control and auditing for the evidence store;
- Define retention and deletion;
- Do not attach tokens/secrets;
- Mask data in screenshots/exports;
- Distinguish auditor evidence from detailed operational data;
- Have a legal hold process if required.

Pseudonymization is not anonymization. If the organization can still link a reference back to an individual, the data may still constitute personal data under applicable regulations.

## 17. Design effectiveness and operating effectiveness

These are two distinct evaluation perspectives.

### 17.1. Design effectiveness

Is the control designed sufficiently to mitigate the risk?

Examples:
- Policy requires MFA for privileged accounts;
- Recovery has proofing and one-time tokens;
- Sessions have expiry and revocation;
- Account lifecycle has SLAs;
- Exceptions have owners and expiry.

A policy may look sound on paper yet not be enforced in the real system.

### 17.2. Operating effectiveness

Did the control actually operate as designed throughout the evaluated period?

Examples:
- Pull the admin population during the period and verify MFA;
- Test a sample of leaver accounts disabled within SLA;
- Inspect enrollment/recovery events;
- Verify session revocation actually takes effect;
- Review that access reviews were completed by owners;
- Verify expired exceptions were closed.

### 17.3. Evidence must cover the period

A screenshot on the audit date can prove configuration at that point in time, but does not by itself prove the control operated throughout the entire period. Time-series evidence, change history, event records, and sample tests are required.

## 18. Evidence design and chain of custody

An evidence package must show an assessor:
- Which control is being demonstrated;
- Source that generated the evidence;
- Point in time and review period;
- Population/scope;
- Query/filter or extraction method;
- Who collected and who reviewed it;
- Whether the evidence was altered;
- Any limitations or missing data.

### 18.1. Evidence examples

| Control objective | Appropriate evidence |
| --- | --- |
| MFA for privileged accounts | Admin population, policy version, aggregated enrollment/status, sample login events |
| Credential lifecycle | Enrollment/revocation events, account owner inventory |
| Leaver deprovisioning | HR termination sample and IAM disable timestamps |
| Recovery protection | Recovery policy, test report, redacted sample audit events |
| Session revocation | Revocation test results, propagation metrics |
| Certificate lifecycle | Certificate inventory, expiry/rotation/revocation reports |
| Access review | Review population, owner decisions, remediation records |
| Exception governance | Exception register, approvals, expiry, and closure |

### 18.2. Screenshots are not enough on their own

Screenshots can illustrate configuration, but easily lack context, timestamps, population, and history. Combine sourced exports, audit logs, configuration versions, test results, and reviewer sign-off.

### 18.3. Evidence integrity

Use an evidence repository with access control, versioning/retention, and checksums or appropriate integrity mechanisms. Record who exported it, when, and from which system. Do not modify evidence contents without preserving the source and transformations.

## 19. Control testing and sampling

A test of control needs an objective, population, sampling method, procedure, expected result, exception criteria, and conclusion.

### 19.1. Population

Example populations:
- All privileged accounts in the period;
- All recovery transactions;
- All leaver accounts;
- All expired/revoked certificates;
- All active exceptions;
- All session revocation events related to incidents.

The population must be complete and reconciled against an authoritative source. If the population is incomplete, the test conclusion is limited.

### 19.2. Sampling

Select samples based on risk and assessment criteria. Random sampling, targeted sampling for privileged/high-risk items, or full-population testing when the population is small may be used. Document sample size, selection method, and rationale; do not select samples consisting only of easy-to-prove cases.

### 19.3. Test procedure

1. Define the control objective and period.
2. Pull the population from an approved source.
3. Verify completeness/accuracy of the population.
4. Select the sample and document the method.
5. Perform walkthroughs and inspect evidence.
6. Compare expected results against actuals.
7. Record exceptions and impact.
8. Assess root cause.
9. Assign a remediation owner and due date.
10. Retest and close the finding once evidence is available.

## 20. Example control register

| ID | Control objective/activity | Owner | Frequency | Evidence |
| --- | --- | --- | --- | --- |
| IAM-AUTH-01 | Workforce accounts have an approved provisioning source and owner | IAM | Event-driven | Provisioning records |
| IAM-AUTH-02 | Privileged accounts use phishing-resistant MFA | Security/IAM | Continuous + quarterly review | Policy, account population, tests |
| IAM-AUTH-03 | Recovery tokens are one-time, TTL-bound, and purpose-bound | Product/IAM | Per transaction + quarterly test | Design, test reports, audit |
| IAM-AUTH-04 | Leaver accounts/sessions/credentials are revoked within SLA | IAM/HR Ops | Event-driven + monthly sample | HR/IAM timestamps |
| IAM-AUTH-05 | Workload credentials are short-lived and rotated | Platform | Continuous + periodic review | Inventory, issuance/rotation logs |
| IAM-AUTH-06 | Sessions/tokens have expiry and revocation | Application owner | Continuous + tests | Config, revocation tests |
| IAM-AUTH-07 | Access reviews for privileged identities | Control owner | Quarterly or per policy | Review sign-off |
| IAM-AUTH-08 | Exceptions have approval, expiry, and monitoring | Risk owner | Per exception + monthly review | Exception register |
| IAM-AUTH-09 | Authentication events are audited and protected | Security Operations | Continuous | Log config, access audit |
| IAM-AUTH-10 | Identity provider trust and federation mappings are reviewed | IAM Architecture | Change-driven + periodic | Trust config, change records |

This is a structural example, not a mandatory control set. Organizations must tailor owners, frequencies, and evidence according to risk, frameworks, contracts, and operating models.

## 21. Pseudocode for assessing an authentication control

~~~text
assess_authentication_control(control, period):
    require control.owner is assigned
    require control.scope is defined
    require control.objective is testable

    design = inspect_control_design(control)
    require design.addresses_documented_risk

    population = collect_authoritative_population(
        control.scope,
        period
    )
    validate_population_completeness(population)

    sample = select_sample_by_documented_method(population)
    results = []

    for item in sample:
        evidence = collect_minimized_evidence(item, control)
        result = test_expected_control_activity(
            item = item,
            evidence = evidence,
            criteria = control.expected_result
        )
        results.append(result)

    exceptions = identify_failures(results)
    assess_root_cause_and_impact(exceptions)
    record_test_conclusion(
        design_effectiveness = design.result,
        operating_effectiveness = summarize(results),
        limitations = population.limitations
    )
    assign_remediation_owner(exceptions)
~~~

The pseudocode illustrates the assessment workflow. In practice, appropriate independence between operators and testers, an approved sampling method, evidence retention, access auditing, and finding-handling rules are required.

## 22. Common compliance mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Policy only, no evidence | Cannot prove operation | Retain events, samples, and test results |
| Framework mapping by name | Misleading scope claims | Record control references, versions, and rationale |
| MFA enabled only for an undefined subset | Population gaps | Define scope and reconcile account inventory |
| Shared admin accounts | No accountability | Named identities, PAM, and controlled exceptions |
| Recovery weaker than login | Assurance bypass | Appropriate recovery proofing and approvals |
| Not revoking sessions for leavers | Access persists after termination | Lifecycle automation and SLA testing |
| Single screenshot | Evidence lacks period/population coverage | Combine config history, logs, and sampling |
| Exceptions without expiry | Bypasses become permanent | Owners, expiry, compensating controls, and reviews |
| Logs containing tokens/OTPs | Evidence store becomes a credential store | Redaction and evidence minimization |
| Not checking service identities | Unmanaged workload access | Inventory, short-lived credentials, and mTLS |
| Not reviewing IdP trust | Stale or overly broad federation trust | Trust inventory and change reviews |
| Not testing revocation | Stale credentials/sessions still work | Integration tests and propagation SLAs |
| Not recording test limitations | Overstated conclusions | Explicit scope, samples, and missing evidence |

## 23. Production and audit readiness checklist

1. **Scope:** Are in-scope accounts, systems, tenants, data, and environments defined?
2. **Risk:** Are control objectives tied to specific threats/risks?
3. **Ownership:** Does every control have an owner, operator, and reviewer?
4. **Policy:** Are password, MFA, passkey, certificate, and federation policies approved?
5. **Enrollment:** Are credentials enrolled with appropriate proofing and authorization?
6. **Privileged access:** Do admins have phishing-resistant MFA, JIT/approval, and audit?
7. **Lifecycle:** Are joiner-mover-leaver, dormant, and orphan accounts handled?
8. **Recovery:** Do tokens/codes have TTL, purpose, subject binding, and one-time use?
9. **Session/token:** Are expiry, rotation, revocation, and reuse detection tested?
10. **Federation:** Are issuers, audiences, keys, claim mappings, and deprovisioning managed?
11. **Workload:** Do service identities have owners, scopes, expiry, and rotation?
12. **Exceptions:** Do they have risk rationale, approvers, compensating controls, and expiry?
13. **Logging:** Are events sufficient for investigation without containing secrets?
14. **Privacy:** Is evidence minimized, access-controlled, and retained appropriately?
15. **Design effectiveness:** Does the control design address identified risks?
16. **Operating effectiveness:** Is there evidence proving the control ran throughout the period?
17. **Population:** Is the population source complete and reproducible?
18. **Sampling:** Are method, size, and selection rationale documented?
19. **Findings:** Do gaps have impact, root cause, owner, due date, and retest?
20. **Framework mapping:** Are versions, references, and applicability defined?
21. **Shared responsibility:** Are responsibilities across the organization, cloud, IdP, and vendors delineated?
22. **Audit trail:** Are policy changes, approvals, access reviews, and evidence access audited?
23. **Testing:** Are negative, replay, bypass, recovery, revocation, and failure-mode tests conducted?
24. **Governance:** Are periodic reviews, management sign-off, and improvement processes in place?

## 24. Case study exercise

A multi-tenant learning platform is preparing for an access control assessment. The organization has a policy requiring MFA for admins, but lacks a verified admin population list. Some shared accounts still exist. Email-based password resets do not revoke existing sessions. Service accounts use API keys with no expiration. The helpdesk can add a passkey if a caller provides a name and email. The compliance team only saved a screenshot of the MFA configuration on the assessment date.

**Requirements:**

1. Identify at least **ten risks/gaps** in design and operation.
2. Write control objectives for privileged authentication, recovery, service identity, and session revocation.
3. Define the population and evidence needed to prove MFA across all admins.
4. Design a test of control with sample and expected results.
5. Propose how to remediate shared accounts, long-lived API keys, and helpdesk overrides.
6. Design an evidence package with source, period, owner, integrity, and privacy controls.
7. Distinguish design effectiveness from operating effectiveness.
8. Build a remediation plan with owners, due dates, compensating controls, and retests.
9. Explain why an MFA screenshot is insufficient to conclude that the entire authentication control is effective.

**Reference hints:** Need a complete admin population; individual accounts and attribution; recovery assurance; session revocation; expiring workload identities; helpdesk proofing/approval; period-covering evidence and sample tests; explicit scope and limitations.

## 25. Key takeaways

- **Authentication control** encompasses policies, processes, technologies, and evidence that protect identity verification.
- Compliance requires control objectives with scope, owner, frequency, procedure, evidence, and test methods.
- Framework mapping does not equate to certification or compliance conclusions.
- Controls must be risk-based and classify workforce, customer, privileged, partner, workload, and emergency accounts.
- Passwords, MFA, passkeys, certificates, federation, sessions, and recovery all belong to the control lifecycle.
- Recovery and exceptions must not become bypass paths weaker than the primary policy.
- Account lifecycle, access reviews, revocation, and workload identities must be verified.
- Design effectiveness differs from operating effectiveness; a point-in-time screenshot does not prove the entire period.
- Evidence requires source, timestamp, scope, integrity, and access controls; it must never contain secrets.
- Sampling, test results, findings, remediation, and retests must be reproducible.
- Privacy and data minimization also apply to audit evidence.
- Any claim about a framework must state the version, scope, and shared responsibility.

Authentication controls have compliance value when **an organization clearly identifies the risks to control, deploys appropriate activities over the right population, proves operation across the assessment period, and handles all exceptions transparently**. Evidence must be sufficient for verification without becoming a repository of credentials or excessive personal data.
