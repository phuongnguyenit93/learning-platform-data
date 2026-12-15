# MFA Enabled

## 1. "Enabled" Must Mean Enforced

In the production checklist of a Privileged Access Management (PAM) system, "MFA enabled" does not merely mean an administrator sees a multi-factor authentication toggle in a settings screen. What must be proven is that **a person cannot obtain or use special privileges through in-scope access paths without meeting the corresponding authentication policy**.

This scope may cover PAM portal login, vault administration, credential retrieval, opening SSH/RDP sessions via a broker, activating JIT/JEA access, approving requests, and modifying security configurations. Depending on architecture, a sufficiently strong authentication event may be reused within a controlled timeframe; prompting for an MFA code on every click is not mandatory. However, sensitive actions must verify the user, context, and authentication freshness required by policy.

For example, an organization enforces MFA on its SSO portal yet still allows local admin accounts to log directly into the vault with only a password. That organization has protected only one entry path. The entire MFA item cannot be marked passed just because the SSO login screen has a second factor.

After this lesson, learners should be able to perform four tasks:

- Identify which identities and access paths are subject to MFA policies.
- Distinguish conventional MFA from phishing-resistant authentication.
- Execute positive and negative tests for privileged operations.
- Store an evidence package sufficient for others to audit the go-live decision.

This lesson focuses on human identities performing privileged actions. Service accounts, workloads, and automated tasks are controlled via machine-identity mechanisms, which are distinguished in a later section.

## 2. Understanding Authentication Factors Correctly

MFA combines independent factor categories to verify identity. Common categories are something the user knows, something the user possesses (a token or device), and an inherent biometric trait of the user.

| Combination or Method | Accurate Understanding | What to Check for PAM Use |
| --- | --- | --- |
| Password and security questions | Both are knowledge factors; two questions do not make MFA | Do not count this as evidence of multi-factor satisfaction |
| Password and TOTP code from an app | Combines knowledge and possession if implemented properly | Codes can still be entered on a phishing site and relayed |
| Password and push notification | Can constitute MFA | Must control anomalous requests, push fatigue, and accidental approvals |
| FIDO-based security key or passkey | Can provide phishing-resistant authentication by binding to the relying party | Verify user verification requirement, authenticator type, and enrollment policy |
| SMS code | Can be used as a possession factor in some deployments | Carries risks around phone numbers, recovery, and SIM swap |
| Recovery code | Recovery or fallback mechanism by design | Do not treat as equivalent to primary MFA; protect as a sensitive secret |

Two login screens do not prove two factors. Two different passwords are still the same factor category. Nor can assurance be inferred from a method's commercial brand name: actual configuration, user verification behavior, and recovery paths must be inspected.

With passkeys or security keys, biometrics may be used locally on the device to unlock the authenticator. In the common model, the service receives cryptographic authentication proof, not fingerprint or facial templates for direct matching. Never log biometric data or ask users to submit biometric records into audit files.

### Phishing Resistance Differs from Merely Adding a Step

A fake site can prompt a user for both a password and a TOTP code. An attacker can relay the still-valid code to the real site in real time. Thus, TOTP is not automatically phishing-resistant.

FIDO/WebAuthn authentication is designed to bind the authentication response to the relying party. This counters credential theft and relay across spoofed domains, though it does not make the entire workstation or session immune. Compromised endpoints, post-login session hijacking, and weak recovery channels remain issues that must be addressed.

For administrators of PAM, vaults, or critical infrastructure, the checklist must explicitly state which method the organization requires. Do not write simply "any MFA" when security design requires phishing resistance.

## 3. Scoping by Identity and Access Path

Start with the question: **who can do what, via which path, at what privilege level?** A list of users enrolled in MFA is only part of the answer.

Human groups to inspect include PAM platform admins, vault admins, operators with credential retrieval rights, privileged session openers, JIT approvers, IdP admins, support staff, and vendors granted temporary access. One person may hold multiple accounts; check both their daily-work account and their separate admin account.

Tabulate access paths before concluding:

| Access Path | Example Operation | MFA Verification Question |
| --- | --- | --- |
| PAM web portal via SSO | Request session, view assigned assets | Does PAM actually require and validate the authentication context from the IdP? |
| Vault admin interface | Add secrets, modify policies, grant permissions | Is sufficiently strong authentication required for admin roles? |
| Local login to PAM | Local account in admin interface | Is any password-only path still active? |
| Credential checkout or reveal | Retrieve admin password for out-of-broker use | Does the authentication satisfy policy for secret disclosure? |
| Session broker | Open SSH/RDP or admin app | Is session creation tied to the right user and a valid authentication event? |
| Human-used CLI or API | Retrieve credentials via command-line tool | Which flow issues the token, and can policy be bypassed via another flow? |
| Direct target access | Direct SSH to server, cloud console | Is this path blocked, restricted, or protected by commensurate controls? |
| IdP administration itself | Modify policies, reset MFA methods | Are users who can weaken MFA subject to sufficiently strong controls? |
| External vendors | Access via federation or guest accounts | Is external MFA proof trusted under a specific technical agreement? |
| Emergency path | Access when IdP is unavailable | How are exceptions identified, protected, alerted, and reviewed? |

If any path in the table has an unclear mechanism, its status is **unverified**, not "pass by default." A direct access path may sit outside PAM's technical features yet remain within the risk that must be controlled before putting PAM into operation.

Shared accounts undermine accountability. If a target system forces use of a shared admin account, PAM must still authenticate each individual before issuing or using that credential, while linking the person, request, session, and target account.

## 4. Distinguishing MFA Enrollment from MFA Enforcement

Enrolling an authenticator only proves an account possesses an authentication method. Policy configuration and enforcement testing show whether the account is actually forced to use it.

A rollout may sit at different stages:

1. Users are allowed to self-enroll in MFA.
2. Users have enrolled at least one method.
3. Policy is configured but only in report-only / observation mode.
4. Policy is enforcing, but only for part of the admin group.
5. Policy enforces across in-scope paths and has passed negative testing.

Only the final state supports an "MFA enabled" decision for the defined scope. Even at 100% enrollment, an account sitting in a broad exclusion group can still sign in with just a password.

Read effective policy outcomes for sample accounts rather than just reading policy names. Factors altering outcomes include user groups, roles, applications, connection sources, devices, login flows, policy evaluation order, and rollout grace periods.

An illustrative, product-independent configuration:

```yaml
# Illustrative policy model, not a configuration to load into a product.
human_privileged_access:
  scope:
    applications:
      - pam-portal
      - vault-administration
    roles:
      - pam-administrator
      - privileged-operator
      - privileged-approver
  enforcement: enabled
  authentication:
    required_strength: phishing_resistant_with_user_verification
    freshness: defined_by_action_risk_policy
  sensitive_actions:
    - reveal_credential
    - activate_privilege
    - change_security_policy
    - reset_authenticator
  exceptions:
    source: approved_emergency_access_register
    require_owner: true
    require_review_date: true
    alert_on_use: true
```

This example clarifies scope, enforcement state, authentication strength, and exceptions. Values must map to real capabilities of the deployed IdP and PAM; do not copy the example and treat it as proof the system is protected.

## 5. Binding MFA to Privileged Actions

MFA at login time and sufficiently fresh MFA for a privileged action are two separate questions.

For example, a user logs into SSO in the morning to read documentation. Late in the day, they request to reveal a database admin credential. The organization may require additional authentication because the action's risk increased or the prior authentication is too stale per policy. This is step-up authentication.

Every action does not need an identical timeout. There must be approved decisions on authentication freshness, session lifetime, and re-authentication triggers. Values must match sensitivity and system capabilities.

### When PAM Uses SSO

The IdP performs authentication; PAM consumes the result and decides whether to allow the action. Both sides must be inspected.

PAM or supported authentication libraries must verify the token or assertion per the active protocol, including integrity, issuer, audience, expiration, and relevant protocol constraints. Never hand-roll a token handler from a learning-material snippet.

In OIDC, claims such as `acr`, `amr`, and `auth_time` can help represent authentication level, method, and time. Their exact meaning and presence depend on the IdP, configuration, and integration contract. With SAML, inspect the authentication context and corresponding constraints supported by the product.

Do not conclude a token "passed MFA" merely from a string in a claim without verifying the issuer and semantic contract. Nor should you assume an arbitrary `amr` value proves phishing-resistant authentication.

Illustrative decision logic for an action:

```text
Upon receiving reveal_credential request:
  1. Verify session and identity using supported protocol mechanisms.
  2. Check user is authorized for the target credential.
  3. Check required request and approvals are still valid.
  4. Read verified authentication context.
  5. If strength or freshness is insufficient:
       require step-up via supported flow;
       do not reveal credential yet.
  6. If step-up succeeds and binds to the right session/request:
       allow action;
       record audit event.
  7. If step-up fails, is canceled, or cannot be verified:
       deny action;
       log appropriate reason without logging secrets.
```

MFA does not replace authorization, approvals, or JIT time limits. Someone with very strong authentication may still lack permission to retrieve a credential or open a session on a specific asset.

### Avoiding Gaps After a Session Opens

Policy must define what happens when a user is disabled, an IdP session is revoked, or a role is removed while a privileged session remains open. Never assume all systems automatically close all sessions immediately.

Check actual broker and target application behavior: do they proactively close sessions, when are permissions re-evaluated, who gets alerted, and who can terminate sessions. For already-revealed credentials, revoking a login token does not erase the exposed password; appropriate rotation or target permission revocation is required.

## 6. Inspecting the Authenticator Lifecycle

Strong login-time policies can be bypassed if enrollment and recovery are weak. Someone who can enroll a new authenticator or reset MFA can shift account control.

### Initial Enrollment

Before issuing an authenticator to an admin account, verify the recipient through an approved process. Never rely solely on an email asking to "add a new device" or a phone call claiming to be an administrator.

Record allowed methods, who performed enrollment, and enrollment timestamp. If the organization requires managed devices or organization-issued authenticators, verify enforcement in the actual system rather than just in documentation.

For critical privileged accounts, backup methods may be issued per policy to avoid single-device dependency. Backup methods must be stored and inventoried properly; never turn them into a secret copy stored alongside the password.

### Device Replacement, Loss, and Recovery

Procedures must clearly answer:

- Who may request recovery and how must they prove their identity?
- Who approves, who executes, and when must approver and executor be separated?
- Where is a lost authenticator revoked?
- Must active sessions, tokens, or temporary rights be revoked?
- Are temporary methods time-bound and removed after recovery?
- Are the account owner and monitoring team notified of changes?

Do not let the helpdesk disable MFA indefinitely simply because a caller knows a few personal details. A weak recovery path can become the attacker's primary login path.

For recovery codes, never place code values in tickets or evidence screenshots. Store evidence of issuance, usage, or revocation per system capability; actual secrets reside in authorized storage.

### Offboarding and Role Transfers

Revoking an account or admin rights must trigger handling of associated authenticators and sessions per procedure. Returning a physical device does not automatically prove the account lost access; deleting an account in one system does not automatically revoke all tokens in other systems.

The checklist must include testing for a user removed from an admin group: they can no longer open privileged sessions or retrieve new credentials using an old login session beyond policy-approved limits.

## 7. Managing Exceptions and Emergency Paths

An emergency account may be designed for use when the IdP or MFA infrastructure fails. If this access mechanism depends entirely on the very component that is broken, it fails its recovery objective.

However, exceptions must not become an "MFA bypass" group holding many everyday users. Each emergency path must have a purpose, owner, protection method, usage conditions, monitoring, and post-use review process.

If products and architecture allow, use an authenticator independent of the service being recovered. If an emergency path is approved without MFA, records must state this explicitly alongside compensating controls. Never report that path as "MFA-covered" to inflate coverage percentages.

Minimum exception table:

| Field | Required Content |
| --- | --- |
| Identifier | Specific account or access path; avoid undefined groups |
| Purpose | Which incident requires it and why normal paths are insufficient |
| Owner | Person accountable for maintaining, testing, and revoking |
| Protection method | Independent MFA or approved compensating controls |
| Boundaries | Assets, permissions, duration, and authorized activators |
| Monitoring | Alert events, recipients, and active responders |
| Review | Review date, exception expiration, or emergency drill schedule |
| Post-use | Revoke sessions, rotate credentials as needed, investigate and close record |

Test emergency paths on a planned schedule within approved windows. Never test by broadly disabling MFA or cutting the production IdP just to see if things work.

## 8. Service Accounts Do Not Enter MFA Codes Like Humans

Service accounts, CI/CD pipelines, and workloads typically have no human present to enter codes. Placing a TOTP generator in the same script as a password creates no meaningful independence between factors when both can be grabbed from one place.

Do not arbitrarily force every service account through an interactive MFA flow. Instead, classify machine identities clearly and apply appropriate controls—such as workload identities, certificates, federation, or short-lived credentials—combined with least privilege, resource scoping, and revocation capability.

Two scenarios must be separated:

- **Scheduled automated workloads:** authenticate with machine identities, scoped permissions, and logged under the workload identity.
- **Humans using a CLI for privileged actions:** require a human authorization flow meeting MFA policy; do not use "calling an API" as an excuse to fall back to an uncontrolled static token.

If a human uses a service account credential to log in interactively, treat it as an unapproved human access path. Mitigations may include disabling interactive login where supported, restricting source locations, brokering via PAM, and investigating how the credential was distributed.

Nor does MFA protect a static API token simply because its creator originally signed in with MFA. A copied token can be used with its own permissions and lifetime. Therefore, the checklist must examine token paths that could substitute for interactive login.

## 9. Pre-Production Test Suite

Execute using approved test accounts, assets, and test windows. Use test credentials and redact sensitive data from evidence. Do not capture OTP codes, private keys, or real cookies in reports.

"Successful login" is only a positive test. Enforcement evidence requires cases where the system must deny access.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| MFA-01 | Admin uses permitted method meeting conditions | Login or step-up succeeds; event ties to the right person |
| MFA-02 | Valid password provided without completing required factor | Corresponding privileged session or action is not granted |
| MFA-03 | User cancels, rejects, or fails MFA step | Action denied; no pre-issued credentials or sessions left behind |
| MFA-04 | Admin account without a valid enrolled method | Cannot use privileges via tested path; onboarding flow prevents bypass |
| MFA-05 | Attempt method weaker than policy requires | Denied or prompted to switch to sufficiently strong method |
| MFA-06 | Stale login session used for action requiring fresh auth | Step-up required before action executes |
| MFA-07 | Local, CLI, API, or legacy path via password alone | Blocked or governed by separately designed and verified control |
| MFA-08 | Deprovisioned user attempts to use old session for new privilege | No new privilege granted past approved time and conditions |
| MFA-09 | Request to reset or add authenticator for admin account | Proper identity verification, approval, and notification enforced |
| MFA-10 | Simulated IdP/MFA outage in appropriate environment | Normal paths fail closed per defined behavior; no silent fallback to password |
| MFA-11 | Emergency path used per approved scenario | Scoped access works, alerts reach recipients, post-use trail exists |
| MFA-12 | Inspect policy change or exception group addition event | Logged and alerted per design, identifying who made the change |
| MFA-13 | External vendor logs in via federation | Auth level evaluated per trust agreement; missing proof not assumed passing |
| MFA-14 | Workload or pipeline retrieves secret | Uses machine identity, right permissions and TTL; no human account bypassing MFA |

This table is a framework. Expand it to cover real paths from the inventory, and do not mark a case "not applicable" merely because you do not yet know how to test it.

For each case, record preconditions, sample account/role, policy version, execution steps, expected result, observed result, timestamp, and tester. If a test fails, file an issue and retest after fixing; retain evidence from both the initial run and re-verification.

### Bypass Path Test Example

Suppose normal operations use SSO into PAM and then open RDP via broker. A local admin portal still exists for maintenance.

Test scenario:

1. Use an authorized test local account to reach that exact admin portal.
2. Check whether password-only login creates an admin session.
3. If it succeeds, record the account, entry path, and observed permissions; stop before making changes.
4. Reconcile whether this is an approved exception or an implementation gap.
5. After reconfiguration, run a negative test on the same path and inspect logs.
6. Verify valid maintenance or emergency paths still meet recovery goals.

Never revise the result to "PASS because only internal network can reach it." Network restriction is a separate control; it does not turn password-only login into MFA.

## 10. Logging and Collecting Appropriate Evidence

Evidence should show the link between configuration, execution, and outcome. Simply taking a screenshot of an "Enable MFA" toggle does not verify that a specific privileged action is protected.

The package should include:

- Inventory of in-scope humans and access paths, including blocked or excluded paths.
- Effective policy extracts, versions, timestamps, and target groups/roles.
- Enrollment evidence for appropriate methods across protected accounts.
- Results for positive, negative, step-up, recovery, and emergency path tests.
- Authentication logs correlated to privileged requests or sessions.
- Exception list and dispositions for failed items.
- Accountable owners and deployment approvers.

Illustrative event with secrets redacted:

```json
{
  "event": "privileged_action_authentication",
  "timestamp": "2026-01-15T08:30:00Z",
  "subject_id": "admin-example-17",
  "application": "pam-portal",
  "action": "reveal_credential",
  "target_reference": "database-prod-example",
  "request_id": "request-example-428",
  "policy_id": "pam-sensitive-action",
  "policy_version": "example-v3",
  "authentication_context": {
    "mapped_strength": "phishing_resistant",
    "user_verification": true,
    "authentication_time": "2026-01-15T08:29:42Z"
  },
  "decision": "allow",
  "evidence_origin": "validated_identity_provider_context"
}
```

This is an illustrative audit record schema, not a standard claim set or native output from every product. The mapped strength field must derive from verified data and an explicit integration contract.

Do not log passwords, TOTP seeds, OTP codes, recovery codes, private keys, full access tokens, or session cookies. Even secret-free logs contain sensitive user and asset details, so enforce read permissions, integrity protection, and retention periods per policy.

Time synchronization enables correlating events across IdP, PAM, and targets. If clocks drift significantly, determining which MFA event preceded an action can be wrong.

## 11. Measuring Coverage from Multiple Angles

Do not use a single percentage to mask gaps.

**Enrollment coverage** shows how many in-scope human accounts have a valid method. This metric helps track rollout, but does not prove enforcement.

**Enforcement coverage** shows how many in-scope access paths actually enforce the approved authentication requirements.

**Test coverage** shows how many required test cases have passing evidence, especially negative tests and rarely used paths.

Illustrative example:

```text
In-scope human accounts: 25
Enrolled in compliant method: 25
Inventoried access paths: 8
Paths enforcing normal auth requirements: 6
Separately approved emergency path: 1
Unverified path: 1
```

The accurate conclusion is enrollment at 25/25; six paths enforcing normal requirements; one emergency path presented separately; one path lacking sufficient evidence. You cannot conclude "100% MFA achieved" across the entire scope.

Denominators must have a locked source and timestamp. Counting only self-enrolled users or SSO-connected apps yields attractive numbers while missing the exact risk areas you need to find.

## 12. Operational Go-Live Decision

A useful checklist item must tell decision-makers what still prevents safe operation.

You can use the following statuses:

| Status | When to Use |
| --- | --- |
| Pass | In-scope paths meet approved policy, with tests and evidence |
| Fail | A path or action requiring MFA can still execute without meeting requirements |
| Unverified | Missing tests or actual behavior has not been determined |
| Approved exception | Specific path has risk acceptance and compensating controls; does not mean it has MFA |
| Not applicable | Clear technical rationale and scope, e.g., workload identities using dedicated mechanisms |

A production admin path accepting password-only login outside design, a reset flow allowing account takeover, or a policy still in observation mode are reasons to block deployment in the affected scope.

If the organization approves operating with exceptions, the record must reflect each path's true status and the proper risk acceptor. Never rename an exception to "MFA passed" and never let implementers self-waive failed test results.

Illustrative conclusion statement:

> Scope covers PAM portal, vault administration, brokered sessions, and credential reveal. MFA policy is enforced for administrative and operational roles listed in the inventory. Negative and step-up test cases passed. The emergency path has a separate record and tested alerts. The legacy CLI path did not meet policy and was disabled prior to production launch. The evidence package tied to the policy version has been approved by the accountable owner.

Conclusions must tie to actual configuration at inspection time. When configurations change, prior evidence may no longer prove current state.

## 13. Sustaining Controls After Go-Live

MFA is not "set and forget." The following changes can introduce new access paths or lower assurance:

- Adding applications, connectors, API versions, or admin portals.
- Adding admin groups, vendor accounts, or login methods.
- Changing IdP, federation, claim mappings, or session policies.
- Enabling additional fallback, reset, or recovery methods.
- Changing token lifetimes or CLI credential issuance.
- Modifying settings during an incident and forgetting to restore them.

Monitor policy changes, additions to exclusion groups, new authenticator enrollments for admins, MFA resets, and emergency path usage. Alerts must have recipients and a tested response workflow, not merely sit in a rule list.

Re-run relevant tests after impactful changes and on the organization's review schedule. When a new bypass path is found, update the inventory, contain affected privileges, fix configuration, and store retest evidence. Do not merely increase the count of MFA-enrolled users.

## 14. Practice Exercise: Reviewing a PAM Rollout

A team is about to take PAM into production with the following setup:

- Operators access the web portal via SSO with TOTP.
- Vault administrators are required to use a security key with user verification.
- Legacy CLI uses long-lived personal access tokens.
- Helpdesk resets MFA for admins based on a phone call confirming name and email.
- A local emergency account exists, though alerting on use has not been tested.
- Dashboard shows 100% of admin users enrolled in MFA.

Formulate a conclusion for each component before deciding on overall scope.

One analysis approach:

1. **Web portal:** compare TOTP against the approved auth level for the role and actions. Must check enforcement, fallbacks, and freshness; enrollment rate is insufficient.
2. **Vault administration:** security key with user verification aligns with strong protection, but local paths, resets, policy changes, and failed-auth behavior still require testing.
3. **CLI:** long-lived tokens can create an access path independent of interactive MFA. Check token issuance source, permission scope, revocation capability, and replacement flow; cannot mark passed just because an MFA-authenticated user created the token.
4. **Helpdesk:** verifying only name and email is insufficient to trust changing control of an admin account. Fix recovery workflow per policy and retest.
5. **Emergency:** lacks evidence that alerts work. Must test within approved scope and document any exception clearly.
6. **Dashboard:** reflects enrollment, not test outcomes for paths and authenticator lifecycle.

The exercise deliverable is a table listing access path, authentication requirement, evidence, status, assignee, and retest criteria. No live system changes are needed to complete this analysis.

## 15. Acceptance Review Checklist

- [ ] Human accounts and privileged access paths in scope are fully inventoried.
- [ ] Required authentication strength is defined per role and action.
- [ ] Policy is enforcing, not merely in report-only or self-enrollment mode.
- [ ] Effective policy outcomes have been verified for sample groups and accounts.
- [ ] SSO, local, web, broker, human CLI/API, and direct access flows have been checked.
- [ ] Sensitive actions check authentication context and freshness per design.
- [ ] Positive, negative, MFA cancellation, and weak-method tests have been run.
- [ ] Authenticator enrollment, device replacement, reset, and recovery have proper controls.
- [ ] Account, role, and session revocation behaviors have been verified.
- [ ] Machine identities are classified and protected via dedicated mechanisms, not used to bypass human policies.
- [ ] All exceptions have owners, bounds, reviews, and formal approval.
- [ ] Emergency paths have been tested along with alerts and post-use procedures.
- [ ] Logs correlate identity, authentication, request, and privileged actions.
- [ ] Records contain no secrets, OTPs, full tokens, or cookies.
- [ ] Acceptance conclusion specifies scope, policy version, failing paths, and accountable owners.
- [ ] Triggers requiring retesting after changes are defined.

"MFA enabled" should only be checked off based on evidence for the inspected scope. What must remain intact in operations is the chain linking **the right person, appropriate authentication strength, authorized action, and traceable evidence**.
