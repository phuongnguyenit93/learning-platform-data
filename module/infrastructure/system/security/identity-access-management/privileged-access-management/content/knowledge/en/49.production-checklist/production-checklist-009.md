# Break-Glass Implemented

## 1. Purpose of the Item in the Production Checklist

In a Privileged Access Management (PAM) system, break-glass is a pre-staged emergency access mechanism for situations where normal administrative paths become unusable or cannot respond fast enough for recovery. Examples: the identity provider cannot authenticate administrators, the PAM portal goes down, the MFA service suffers an outage, or a bad change locks out all valid admin roles.

The **"Break-glass implemented"** item passes only when the organization proves an accountable person, using a defined device and connection path, can use emergency privileges to complete a required recovery task within an acceptable timeframe while leaving evidence and terminating that access afterward.

Having a backup admin account on hand is not enough. A password sealed in an envelope also does not prove the account can log in, its permissions are still accurate, or on-call staff know where to find the envelope.

This lesson focuses on accepting break-glass readiness before moving PAM into production. The goal is turning a checkbox into verifiable conditions: a working entry path, task-fit permissions, trained operators, audit trails, and a way to close the emergency path after use.

### Learning Outcomes

After this lesson, learners will be able to:

- Distinguish break-glass from standing admin accounts, JIT privileges, and simple backups.
- Identify dependencies that could cause the emergency path to fail alongside the primary path.
- Build acceptance criteria, drill scenarios, and evidence packages for the production gate.
- Describe approval, activation, monitoring, revocation, credential rotation, and post-event review workflows.
- Deliver pass, fail, or conditional risk-acceptance conclusions backed by concrete evidence.

## 2. What Problem Does Break-Glass Solve?

### 2.1. Typical Scenario

An enterprise requires admins to sign in with personal accounts via an IdP, authenticate with MFA, and open admin sessions via PAM. PAM fetches credentials from a vault and connects to target hosts.

The normal path looks like this:

```text
Administrator
  -> admin workstation
  -> DNS and network
  -> IdP + MFA
  -> PAM portal
  -> vault / key protection system
  -> target host
```

If the IdP fails and the emergency account still forces routing through that same IdP, the emergency account helps nothing. If the vault recovery password sits solely inside the very vault needing repair, the organization has a circular dependency.

Break-glass must sever the dependency causing the chosen incident scenario. Creating a path 100% independent of every component is unnecessary and usually impossible. State clearly which failure modes the path survives and which components it still depends on.

### 2.2. Distinguishing Related Mechanisms

| Mechanism | Primary Purpose | Usage Conditions | What Must Be Checked |
|---|---|---|---|
| Normal PAM access | Daily administrative work | Standard operational procedures | Personal identity, approvals, rights, and monitoring |
| JIT/JEA | Grant right-sized, task-fit access just in time | When authorization and policy engines work | Permissions truly bounded and expire on schedule |
| High-availability PAM | Sustain service if one component or zone fails | Architectural failover mechanics | Failover readiness and shared dependencies |
| Break-glass | Recover when normal admin paths fail in defined scenarios | Pre-staged emergency criteria and authority | Alternate access path, recovery task, evidence, and closure |
| Standing shared admin account | Give many people one privileged identity | Often abused as a daily shortcut | Weak accountability, easily persists as permanent access |

HA reduces the need for break-glass without replacing it. Two PAM clusters can still share one IdP or one key system. Conversely, break-glass does not replace HA design, backups, or disaster recovery.

A JIT role can serve emergency access if it can still be granted and revoked during the outage scenario. If the JIT engine resides inside the broken component, another approved option is needed.

## 3. Lock Scope Before Creating Accounts

Never start with "create a backup super-admin." First define which assets must be rescued, which tasks must run, and which failures must be survived.

### 3.1. List Minimum Recovery Tasks

Tasks may include:

- Restoring a misconfigured authentication or authorization setting.
- Logging into the PAM platform to repair IdP connectivity config.
- Reaching out-of-band management to recover a host or network appliance.
- Restoring an accidentally removed platform admin role.
- Retrieving the right backup and starting a tested recovery workflow.
- Stopping an abused privileged session or credential when primary controls fail.

Every task must bind to a specific scope. Emergency rights to repair PAM do not automatically mean rights to read all business data. Recovering one tenant does not mean administering every tenant.

### 3.2. Break-Glass Path Inventory Template

| Attribute | Illustrative Example |
|---|---|
| Emergency path ID | BG-PAM-ADMIN-01 |
| Asset to recover | Production PAM control plane |
| Covered scenarios | IdP unavailable; broken federation config |
| Permitted actions | Restore approved authentication config |
| Target identity | Dedicated emergency account per platform mechanics |
| Remaining dependencies | Admin device, management network, PAM, emergency credential |
| Authorized activators | Designated on-call team |
| Access material custodians | Emergency credential custodian group |
| Runbook location | Emergency docs store reachable when IdP fails |
| Known limits | Does not cover simultaneous total loss of PAM and management network |
| Closure steps | Close sessions, revoke access capability, handle credential per type |

This example intentionally avoids treating BG-PAM-ADMIN-01 as a cure-all. Total PAM destruction requires separate infrastructure and data recovery paths; cloud/platform provider outages may require vendor support processes.

### 3.3. Tier by Trust Boundary

Evaluate emergency paths separately for:

- Identity infrastructure: IdP, directory, and authentication services.
- PAM/vault and key protection systems.
- Cloud, virtualization, or physical management platforms.
- Management networks, bastions, and out-of-band access.
- Critical in-scope target systems.

One credential capable of unlocking every tier creates a massive blast radius. If broad rights are needed to rescue a control plane, document rationale, custody controls, eligible users, and usage rules rather than expanding permissions across all break-glass paths by default.

## 4. Test Independence Against Each Failure Scenario

### 4.1. Dependency Matrix

This matrix guides test design; it is not a call to bypass all authentication during incidents.

| Failed Component | Common Trap | What Must Be Proven |
|---|---|---|
| IdP or federation | Emergency account still redirects to that IdP | Alternate auth works per design and approved policy |
| MFA service | Emergency factors still call the broken service | Emergency auth method works; no wholesale MFA disablement |
| PAM portal | All docs and emergency credentials live only inside PAM portal | Scoped recovery option or alternate admin path exists |
| Vault | Vault-rescue credential stored solely inside the vault | Protected, verified recovery material exists outside circular dependencies |
| KMS/HSM or key material | Backups exist yet cannot decrypt | Data recovers alongside required key-access conditions |
| DNS, VPN, or management network | Backup path relies on the broken network component | Alternate naming, routing, and connectivity match the scenario |
| SIEM or log receiver | No alert fires and nobody knows who used the account | Local source logging, alternate alerting, and post-reconnect reconciliation exist |
| Custodian unavailable | Only one person knows where or how to open the store | Backups/alternates are designated and tested taking custody |

Never "test IdP down" merely by toggling off a login policy while the browser still holds an active SSO session. Ensure the test genuinely eliminates the dependency being evaluated, e.g., using fresh login sessions and simulating outages in an appropriate test environment.

### 4.2. Out-of-Band Paths Have Dependencies Too

Physical or cloud management consoles are not automatically independent. They may still require power, network, platform accounts, authenticators, or data center access.

When writing "console available," also document:

- Which console and for which assets.
- Who holds rights to open that console.
- Where credentials or authenticators reside.
- How to reach the console if VPN or directory fails.
- Which recovery tasks the console can actually finish.
- Where session logs or evidence get stored.

If a step depends on a vendor, response SLAs and contact flows form part of recovery assumptions. Never count it as ready for on-call use without verification.

## 5. Designing Emergency Identities and Credentials

### 5.1. Dedicated Identities with Owners

Every emergency identity needs:

- Identifier, asset scope, and purpose.
- Accountable business or platform owner.
- Lifecycle custodian and independent reviewer.
- Normal state: enabled, disabled, or activatable only via a defined mechanism.
- Auth method and custody storage location.
- Activation triggers and closure workflow.
- Review cadence and most recent successful test date.

Normal state depends on design. A disabled account enableable only by the broken IdP fails the IdP-down scenario. An always-enabled account avoids that dependency yet demands stronger credential protection, path restrictions, and alerting on every use.

No single default state fits every platform. Choices must be justified by failure scenarios and tested.

### 5.2. Prioritize Individual Attribution

Where platforms allow, use individual identities or grant mechanisms tying a specific person to the emergency session. When forced to use a shared emergency account, connect this evidence chain:

```text
Assigned responder
  -> activation decision
  -> credential / authenticator checkout event
  -> target system session
  -> recovery actions
  -> revocation and closure verification
```

A log saying "`emergency-admin` logged in" cannot identify which human acted. You need custody handover events, incident IDs, source device details, and linked evidence. If multiple people use one credential, handle session attribution explicitly rather than guessing from account names.

### 5.3. Protecting Access Material

Depending on architecture, access material may be credentials in an independent store, hardware authenticators, recovery shares, or platform-native recovery flows.

Operational principles to check:

- Storage is sufficiently independent of expected failures while remaining under organizational control.
- Custody openers are authenticated; opening and handover events are logged.
- No single person can silently extract all factors if design requires separation of duties.
- Contingencies exist for absent custodians, lost devices, or personnel changes.
- Emergency copies and backup tokens are inventoried; no orphaned copies exist.
- Credentials, recovery codes, and private keys never appear in tickets, screenshots, chats, or evidence bundles.
- Runbooks describe locations and retrieval steps, never raw secrets.

Two approvers do not equal cryptographic threshold sharing; two storage boxes do not automatically create dual control. Accurately describe the active mechanism and what one person could do alone.

### 5.4. Do Not Forget Credential Lifecycle

Credentials can expire, get rotated by policy, lock out after bad attempts, or desync when platforms restore from backups. Hardware authenticators can break or become incompatible.

Periodically test usability, reconcile target state, and update plans after changes. Checking only "an item exists in the vault" misses these failures.

## 6. Emergency Privileges Must Tie to Recovery Tasks

### 6.1. Least Privilege Still Applies

Recovery tasks often need strong rights, yet scoping still matters. For each permission answer:

1. Which recovery action uses this permission?
2. Can it execute with narrower rights?
3. Which assets, tenants, or environments does it affect?
4. Can source devices, connection paths, or duration be bounded?
5. How do we prove the permission ended post-incident?

JEA fits when recovery commands or operations can be constrained. Still, that restriction layer must also survive the failure scenario. Never claim JEA coverage if the account holds another path to unrestricted admin rights.

### 6.2. Requested Duration and Enforced Duration Differ

A ticket saying "access valid 60 minutes" is merely an administrative rule unless an enforcement mechanism backs it.

Distinguish:

- Approval window: time allowed for usage.
- Credential or token lifetime: when auth material expires.
- Permission lifetime: when roles or privileged groups drop.
- Session lifetime: when open sessions close or lose rights.
- Closure verification time: when ops obtains evidence of real state.

These timestamps can diverge. Dropping a role may not close existing sessions; changing passwords may not kill issued tokens or open connections. Enforcement depends on platform mechanics and must be tested with the exact session type used.

### 6.3. Revocation Plan Is a Prerequisite Before Activation

Before opening emergency access, runbooks must detail how to:

- Block new logins.
- Handle issued sessions and tokens per platform mechanics.
- Remove temporary grants or group memberships.
- Reclaim handed-over access material.
- Rotate credentials potentially exposed or used.
- Check dependent services before changing shared secrets.
- Confirm normal admin paths are back in service.

If a session type cannot terminate automatically, assign a manual step to a named role with a deadline, verification check, and escalation path. Never label a manual step "automatic expiration."

## 7. Approval and Assignment When Normal Paths Break

An emergency flow must preserve control while still running when normal approval tools or approvers are unreachable.

### 7.1. Define Activation Criteria

Criteria should rest on concrete conditions, such as:

- Inability to administer a critical system via normal paths.
- Recovery delay risking breach of service-acceptable downtime.
- Security incident needing urgent action while primary admin paths fail.
- Need to revert a bad change causing loss of control.

"Busy," "don't want to wait for approval," or "normal path is slow" are not valid activation reasons.

Time thresholds and incident tiers belong to the organization per service needs. Never treat minutes in training examples as mandatory standards.

### 7.2. Minimum Roles

| Role | Responsibility |
|---|---|
| Incident commander or coordinator | Confirm situation, scope, priority, and activation decision per policy |
| Emergency approver | Approve scope and duration; use delegated alternate lines if needed |
| Executor | Receive rights, execute exact task, log changes, hand over |
| Access material custodian | Verify handover conditions, record who received what and when |
| Observer or scribe | Monitor usage, maintain timeline, save permitted evidence |
| System owner | Confirm restored functionality and change impact |
| Post-event reviewer | Reconcile rights, actions, credentials, and process improvements |

Smaller organizations may combine roles. When doing so, identify conflicts of interest and compensating controls, such as independent post-event reviews. Never mark "sufficient separation" if one person self-approves, grabs credentials, and signs off all evidence alone.

### 7.3. Plan When Approvers Are Unreachable

Policy needs clear alternate lines, usage conditions, and permission bounds. If pre-authorized emergency authority allows immediate action, specify rationale logging, notifications, and post-event review.

Retroactive approval is valid only where policy explicitly permits it for that scenario. Never use post-hoc tickets to legitimize unauthorized actions.

Alternate communication channels need authentication too. A caller claiming to be the commander is insufficient; verify identity via pre-arranged directories or verification mechanisms.

## 8. Runbooks Must Work Under Pressure

Runbooks must be specific enough for a trained on-call engineer to execute without the author sitting beside them.

### 8.1. Mandatory Runbook Contents

1. Runbook ID, owner, version, and last test date.
2. Covered assets and failure scenarios.
3. Activation eligibility indicators and non-applicable cases.
4. Role roster with alternate contact lines.
5. Locations of docs, devices, and emergency access materials.
6. Preconditions and participant identity verification steps.
7. Sequence for approval, privilege retrieval, session opening, and incident ID logging.
8. Permitted recovery tasks plus stop criteria if results diverge from expectations.
9. Post-change functional checks and rollback options where feasible.
10. Session closure, privilege revocation, credential handling, and handover.
11. Evidence collection, protection, and reconciliation steps.
12. Closure verifier and post-event review steps.

Product-specific commands or steps must be confirmed and tested by the platform-owning team in appropriate environments. Never copy generic permission commands into a production runbook untested.

### 8.2. Runbook Accessibility

Keeping docs on a wiki that requires logging in via the broken IdP is a design bug. Maintain version-controlled emergency copies accessible during the chosen outage scenario.

Offline copies need controls too: who holds them, update schedules, spotting stale versions, and retrieving copies on role changes. Never print secrets inside paper backups just for convenience.

## 9. Monitoring and Evidence Under Degraded Conditions

### 9.1. Detect Both Anomalous and Legitimate Usage

Log events covering:

- Opening or modifying emergency access material storage.
- Changing config, permissions, or auth methods of emergency identities.
- Failed logins, successful logins, and session launches.
- Temporary privilege activation or extension.
- Critical recovery actions.
- Session closure, privilege revocation, and credential rotation.
- Failures of logging or notification mechanisms themselves.

Even a legitimate login needs notifications so security knows break-glass is active. An "approved" alert may handle differently from an un-ticketed alert; never turn off all detection just because a drill is running.

### 9.2. When SIEM Is Unavailable

Losing SIEM does not mean losing all recording capability. Logs may remain on target systems, admin devices, out-of-band gateways, or independent collectors.

Runbooks must specify:

- Which sources continue logging.
- Source log capacity, retention, and protection.
- Alternate notification channels to accountable leads.
- How timelines are recorded if ticketing is also down.
- How evidence ships back to central archives once services recover.
- How observation gaps are marked.

If clocks skew across sources, keep raw timestamps plus known offsets during reconciliation. Never silently edit raw logs to make timelines look seamless.

### 9.3. Protecting Evidence

Evidence packages should store incident ID, actor, approved scope, timestamps, session IDs, changes, and revocation results. Avoid storing secrets or unnecessary sensitive data.

Access controls and append-restricted storage protect evidence. Hashes detect altered copies against trusted reference values; generating a file alongside its own hash does not prove who made the file or that raw data was truthful.

If emergency paths lack session recording, state that gap and approved compensating mechanisms clearly. Never label a manually written timeline "full video recording."

## 10. Drills to Prove Recovery Capability

### 10.1. Choose Drill Depth

- **Tabletop:** walk through scenarios, roles, contacts, and decisions. Good for finding process gaps, yet does not prove live logins or real permissions.
- **Technical tests in test environments:** simulate faults, auth, grants, recovery, alerts, and revocation. Document fidelity relative to production.
- **Controlled production checks:** verify items provable only on real targets, within approved scopes and windows.

Never trigger live production outages just to check a box. Service-impacting tests need pre-approved scope, stop criteria, coordinators, and recovery plans.

Lab results do not automatically prove production credentials still work. Identify what was verified directly vs. remaining environment assumptions or deltas.

### 10.2. Suggested Acceptance Scenario Suite

| ID | Scenario | Passing Evidence |
|---|---|---|
| BG-T01 | IdP unable to serve new logins | Designated responder enters via alternate path; no cached SSO session masking dependency |
| BG-T02 | Primary custodian absent | Alternate receives and uses access material under proper authority |
| BG-T03 | Execute minimum recovery task | Task succeeds in right scope; post-recovery functionality confirmed |
| BG-T04 | Unauthorized person requests use | Request denied, logged, no secrets handed over |
| BG-T05 | Time expires or request exceeds scope | System or process enforces limits as designed; all constraints logged |
| BG-T06 | Close session and revoke access | New logins denied per expected state; in-scope sessions/tokens handled and checked |
| BG-T07 | Primary SIEM or alerting fails | Source-level evidence, alternate alerting, and post-recovery reconciliation exist |
| BG-T08 | Credential or material rotated | New material works; old material invalidated per type and session behavior verified |

Negative tests must avoid locking real rescue accounts or exhausting single-use recovery materials. Pick safe test-env methods or config checks paired with approved production probes.

### 10.3. Measure Time Using Clear Milestones

A drill can record:

```text
t0: Confirm normal admin path is unusable
t1: Decision to activate break-glass
t2: Executor receives all required access material and conditions
t3: Logged into emergency scope
t4: Completed recovery task and verified functionality
t5: Closed sessions, revoked rights, and verified end state
```

From there:

- Time to usable access: `t3 - t0`.
- Time to scenario recovery completion: `t4 - t0`.
- Time to close access post-recovery: `t5 - t4`.

The first metric does not replace service recovery time. Logging in fast yet lacking rights to fix the fault remains a failure for the recovery task.

All time targets require service owner sign-off. One drill timing does not guarantee every live incident hits the same duration.

## 11. Acceptance Example for an Emergency Path

Suppose a platform sets an illustrative target: on-call staff must reach usable admin access within 20 minutes of confirming an IdP outage. This is a scenario assumption, not a universal PAM benchmark.

Scope is restoring PAM federation configuration. The break-glass path uses a platform-supported local auth mechanism, a designated admin workstation, and a dedicated management network. It still depends on PAM itself and does not cover total PAM data loss.

### 11.1. Test Progression

1. Test team simulates IdP failure in the test environment, ensuring fresh login sessions.
2. On-call lead confirms failure and initiates an incident record via the designated channel.
3. Alternate approver confirms scope because primary approver sits out the drill.
4. Custodian verifies identity and hands over material per workflow.
5. Executor opens session, logs session ID, and completes the approved recovery task.
6. System owner confirms federation works again.
7. Operations closes emergency sessions, handles credentials, and checks lingering rights.
8. Reviewer reconciles timeline, logs, and revocation steps.

### 11.2. Results to Evaluate

| Criterion | Example Result | Assessment |
|---|---|---|
| Usable access within target | 14 minutes | Meets example target |
| Alternate fills approver role | Verification and handover evidence exists | Pass |
| Recovery task completed | Functional confirmation exists | Pass in test scope |
| Alerts to security team | Primary channel failed, alternate worked | Pass if matching approved design |
| Session revocation | One session stayed active after credential swap | Fail |
| Old material | New login with old material denied | Proves only new-login portion |

Conclusion: the emergency path cannot yet be fully accepted because session termination failed. Never average criteria into a percentage and ignore a revocation flaw.

The platform team must add session termination or invalidation per real product capabilities, update runbooks, and retest the failed area plus affected flows. Changing a ticket to "closed" does not kill an open session.

## 12. Sample Evidence Record for the Checklist

The template below illustrates record structure only, not config to load into a PAM product. Real records must link existing evidence and contain no credentials.

```yaml
controlId: BG-PAM-ADMIN-01
scope:
  environment: production
  target: pam-control-plane
  recoveryTask: restore-federation-configuration
coveredFailureModes:
  - identity-provider-unavailable
  - federation-misconfiguration
remainingDependencies:
  - approved-admin-workstation
  - management-network
  - pam-service
authority:
  activationPolicyRef: POLICY-EMERGENCY-ACCESS
  primaryRole: incident-commander
  alternateRole: delegated-duty-manager
access:
  runbookRef: RUNBOOK-BG-PAM-ADMIN
  credentialRecordRef: CUSTODY-BG-01
  targetRoleRef: ROLE-PAM-RECOVERY
  credentialValueIncluded: false
validation:
  exerciseRef: EXERCISE-BG-017
  targetVerificationRef: EVIDENCE-BG-017-TARGET
  positiveAccessTest: PASS
  unauthorizedRequestTest: PASS
  recoveryTaskTest: PASS
  alertDeliveryTest: PASS
  sessionRevocationTest: FAIL
  credentialRetirementTest: PASS
closure:
  findingRef: FINDING-BG-SESSION-01
  ownerRole: pam-platform-owner
  retestRequired: true
decision:
  state: NOT_READY
  reason: emergency-session-remains-active-after-closure
```

A record filled with `PASS` values lacking proof sources is not acceptance evidence. If a test has not run, use a status showing that truthfully rather than inferring success from planned configs.

Test records must bind to relevant runbook and configuration versions. After major changes, old results remain useful for traceability without automatically proving the new config.

## 13. Pre-Production Decision Checklist

### 13.1. Usability

- [ ] Asset list, recovery tasks, and covered failure modes documented.
- [ ] Every break-glass path has an owner and clear bounds.
- [ ] Target-side credentials or authenticators remain valid.
- [ ] On-call staff and alternates can access runbooks, devices, and access material.
- [ ] Access path tested under simulated failure conditions.
- [ ] Meaningful recovery task completed, not merely login success.
- [ ] Measured timings meet service-owner-approved targets.

### 13.2. Controls and Accountability

- [ ] Activation criteria, permission scope, duration, and alternate authority lines defined.
- [ ] Access material protected; handovers traceable.
- [ ] Permissions match task and do not expand laterally to other assets.
- [ ] Break-glass usage alerts accountable teams.
- [ ] Fallback evidence capture exists if part of logging or ticketing fails.
- [ ] Observability or separation-of-duties gaps documented and handled.

### 13.3. Closure and Maintenance

- [ ] Session closure, privilege revocation, and re-login blocking tested.
- [ ] Tokens, sessions, and credentials handled per real platform mechanics.
- [ ] Post-use material rotation and old-copy cleanup planned.
- [ ] Accountable person confirms restoration of normal admin paths.
- [ ] Retest cadence and mandatory change-driven retest triggers defined.
- [ ] Open findings have owners, deadlines, and formal risk dispositions.

Read the checklist alongside evidence. Checkboxes record test outcomes; they do not replace tests.

### 13.4. Three Conclusions to Distinguish

**Pass:** mandatory conditions in approved scope have matching evidence, no blocking errors remain, and limits are stated clearly.

**Fail:** defects exist such as inability to fetch credentials when IdP fails, insufficient task rights, unknown actor attribution, or failure to end access per criteria.

**Conditional risk acceptance:** authorized leadership accepts a stated deficiency with scope, expiration, compensating controls, and remediation ownership. This is a distinct risk decision; it never turns a failed test into `PASS`.

Moving into production also depends on organizational release governance. Checklist fillers cannot self-authorize waiving a mandatory criterion without proper authority.

## 14. Post-Use Procedure After Every Live Event

A break-glass event ends once access state and system health are verified, not merely when the outage is declared stable.

Closure sequence should include:

1. Confirm recovery tasks finished and changes were logged.
2. Close emergency sessions; handle related tokens and connections per scope.
3. Strip temporary permissions or return identities to normal states.
4. Reclaim handed-over material and rotate credentials as needed.
5. Verify new credentials and confirm old material no longer works per design.
6. Confirm normal admin paths work and no temporary shortcuts remain.
7. Gather and reconcile evidence; document missing or unverified data.
8. Review activation rationale, authority, actions, and deviations from runbooks.
9. Assign remediation items, update docs, and decide what requires re-drilling.

When rotating secrets with dependent services, coordinate to avoid causing a second outage. Never pick "change everything immediately" before identifying consumers and update order. If exposure is suspected, coordinate isolation and rotation with incident response per real risk.

Restoring a system from backups can also rewind permission or credential states to an older point. Post-restore, reconcile current state rather than assuming prior revocations stayed intact.

## 15. Keeping Break-Glass Ready After Go-Live

### 15.1. Events Triggering Re-Verification

- Changes to IdP, federation, MFA, or conditional access policies.
- Changes to PAM/vault architecture, key mechanics, or backup workflows.
- Platform upgrades altering auth, authorization, or session revocation.
- Changes to VPN, DNS, bastions, management networks, or out-of-band access.
- Changes in custodians, approvers, or on-call rotations.
- Credential rotations, authenticator replacements, or discovering old copies.
- Live break-glass use, failed drills, or signs of misuse.
- Changes to asset scope or recovery tasks.

Periodic cadences are set by criticality and rate of change. Scheduled cadences do not replace re-evaluating after a directly impactful change.

### 15.2. Useful Metrics

Track critical emergency paths with valid evidence, age of most recent test, recovery task success rate, time to usable access, time to close access, and overdue findings.

When reporting coverage, the denominator must be paths or assets in agreed scope. "100% of known accounts tested" does not prove all control planes needing rescue were inventoried.

Metrics must pair with failure reasons. Faster access times paired with rising unrevoked sessions signal an issue to fix, not overall progress.

## 16. Mistakes That Lead to False Checklist Sign-Off

| Misconception | Consequence | Proper Verification |
|---|---|---|
| Having an emergency account is enough | Account may be locked, under-privileged, or unreachable | Test fetching material, logging in, and finishing task |
| Storing credentials inside the very vault needing rescue | Unreachable when vault fails | Check circular dependencies and protected recovery options |
| Using break-glass to drop all controls | Creates untraceable admin paths | Preserve authority, scope, logging, and revocation fit for emergencies |
| Only the runbook author knows how | On-call staff cannot self-recover | Have alternates run drills using only documentation |
| Changing password closes all rights | Sessions, tokens, or temp grants may persist | Check every permission and session type per real design |
| SIEM down means no evidence needed | Cannot reconcile actions post-incident | Maintain alternate logging sources and document gaps |
| Lab drill pass suffices for production | Target credentials or configs may differ | Assess deltas and verify appropriately on real targets |
| Post-event approval is always valid | Actions may exceed authority | Reconcile against pre-approved emergency policies |
| Last year's results stay valid | Dependencies and rights shifted | Bind evidence to versions and retest on changes |

## 17. Self-Assessment Exercise

### Scenario

A team prepares PAM go-live with these facts:

- Two emergency accounts exist for the PAM control plane.
- Credentials sit in a separate store, yet that store only logs in via the primary IdP.
- The team tested login while all services were healthy.
- Alerts fire when emergency accounts log in.
- Runbooks require rotating credentials post-use, yet lack steps for open sessions.
- Only the team lead has ever executed the full workflow.

Answer:

1. Does "Break-glass implemented" have enough evidence to pass?
2. Which failure scenario remains unproven?
3. What test must be added to check alternate responder readiness?
4. Why doesn't rotating credentials prove permissions ended?
5. What evidence should be kept without exposing secrets?

### Analysis Hints

The item fails readiness for the IdP-unavailable scenario. The separate store still depends on the same IdP, and testing while everything is healthy proves no fault tolerance.

The team must redesign or add an independent material-retrieval option, then drill that path under controlled fault conditions. Alternates must execute assigned steps themselves from the runbook—covering contact, material pickup, access, and handover.

Closure must inspect permissions, sessions, and tokens per platform capabilities rather than just swapping credentials. The evidence package should cover activation decision, incident ID, handover event, session ID, recovery task, revocation result, and reviewer sign-off. Keep raw credentials, private keys, and recovery codes out of records.

## 18. Completion Conditions to Remember

A production-ready break-glass path must answer six questions with evidence: **which asset it rescues, which failure modes it survives, who may use it, how access is obtained, how actions are proven, and how access terminates.**

The "Break-glass implemented" conclusion must stay tied to verified scope and versions. Whenever any of those six answers changes, re-evaluate recovery readiness and related controls.
