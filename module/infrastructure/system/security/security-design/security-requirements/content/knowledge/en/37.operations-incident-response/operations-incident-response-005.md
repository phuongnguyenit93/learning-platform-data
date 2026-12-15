# Eradication: specifying and verifying intrusion removal

## 1. Lesson objectives

**Eradication** in incident response is the activity of removing unauthorized presence and access-persistence mechanisms, and addressing weaknesses that enabled the incident within the defined scope. Results must be proven through technical evidence and accountable decisions, rather than relying solely on alerts stopping.

In the Security Requirements module, the focus is translating the "eradicate intrusion" objective into concrete requirements for authentication, authorization, data, logging, and recovery. Consequently, the design team knows what the system must support before an incident, and the response team knows what must be verified before transitioning affected scopes to recovery.

NIST SP 800-61 Rev. 3, section RS.MI-02, covers removing persistence mechanisms and entry points while identifying affected hosts and services to remediate weaknesses. This serves as the conceptual basis for this lesson; the requirements and examples below are illustrative internal models. [Source: NIST SP 800-61 Rev. 3](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-61r3.pdf#page=41).

After completing this lesson, you can:

- Distinguish containment, eradication, and recovery by desired outcomes.
- Establish remediation scope covering systems, identities, secrets, data, and deployment paths.
- Write eradication requirements with owners, behaviors, and verification criteria.
- Prevent old sessions, tokens, permissions, tasks, or artifacts from creating re-entry paths.
- Build evidence and transition criteria for recovery while clearly preserving evaluation limits.

Identifiers, deadlines, and scenarios in this lesson are internal examples. Verification operations are described for test environments and synthetic data, not instructions for making changes on a system experiencing a real incident.

## 2. How does eradication differ from containment and recovery?

| Activity | Core question | Example outcome |
|---|---|---|
| Containment | How to limit damage and spread right now? | Isolate suspected compromised worker, lock admin paths, or pause data exports. |
| Eradication | Have unauthorized presence, re-entry mechanisms, and exploited conditions in scope been removed? | Remove unauthorized permissions, revoke exposed secrets, replace untrusted components, and verify old paths no longer work. |
| Recovery | How to return functions to an acceptable operating state? | Restore data, reopen business flows, and monitor the verified system. |

The three activity groups can overlap and must adjust to new findings. CISA playbooks describe continuing analysis and monitoring after eradication; if new adversary activity appears, contain and reassess scope. [Source: CISA Incident and Vulnerability Response Playbooks, Eradication & Recovery section](https://www.cisa.gov/sites/default/files/2024-08/Federal_Government_Cybersecurity_Incident_and_Vulnerability_Response_Playbooks_508C.pdf).

For instance, disabling a compromised account is a useful containment measure. However, if the adversary created additional machine identities and copied deployment keys, disabling only the initial account has not eliminated access capability.

Similarly, patching an exploited weakness does not automatically remove active sessions or unauthorized permissions granted earlier.

### 2.1. Outcomes cannot be inferred from a single action

- Deleting a suspicious file does not prove all persistence mechanisms have been addressed.
- Restarting a process does not prove configurations and identities returned to approved state.
- Rebuilding a host does not revoke copied secrets.
- Changing a password may not invalidate all old sessions and tokens.
- Restoring from an old backup does not prove the backup lies outside the compromise window.

Eradication also does not make exfiltrated data confidential again. Impact assessment and handling consequences of data exposure still need separate tracking.

## 3. Questions to answer before planning

An actionable plan needs to determine:

1. What is known about the initial access path and exploited conditions?
2. What privileges did the adversary obtain, on which identities and assets?
3. What alternative access paths or persistent states might still exist?
4. Which evidence must be preserved before state-destroying changes?
5. Which assets or deployment sources can still serve as trust anchors?
6. Which actions must coordinate to avoid re-granting access during handling?
7. What evidence is required to permit transitioning each scope to recovery?
8. What would trigger expanding scope or returning to containment?

There is no need to know every detail before stopping ongoing harm. However, unknowns must be clearly recorded and must inform decisions on trust levels, rebuild methods, and reopening criteria.

## 4. Managing scope: do not just list alerted hosts

### 4.1. Scoping by assets and trust relationships

| Group | Objects to examine |
|---|---|
| Infrastructure and runtime | Hosts, containers, workers, startup configs, scheduled jobs, and admin tools in scope. |
| Identities | Users, administrators, machine accounts, sessions, tokens, recovery methods, and delegation relationships. |
| Permissions | Roles, groups, policies, tenant rights, file store rights, deployment rights, and secrets management rights. |
| Secrets and keys | API keys, connection strings, signing keys, certificates, or encryption keys potentially accessed. |
| Deployment chain | Source code, runners, pipeline configs, artifact registries, images, and release identities. |
| Data and state | Business records, queued tasks, export files, download links, snapshots, backups, and temporary data. |
| Observability | Audits, logs, collection configs, deletion permissions, and observability data gaps. |
| Integrations | External systems, vendor accounts, and related secret or data exchange paths. |

Do not assume everything is compromised. The goal is identifying objects needing investigation and the basis for remediation decisions.

### 4.2. Distinguishing confirmed, suspected, and unassessed

For each object, record:

- Confirmed affected, with evidence.
- Potentially exposed due to permissions or access relationships, requiring assessment.
- Assessed within a specific scope, no signs of involvement found.
- Insufficient facts or not yet assessed.

"No signs found" differs from "proven unaffected." Observation duration, log coverage, and data sources must accompany conclusions.

Excluding an object from scope requires rationale. For instance, keys reside in an isolated service and the compromised identity lacked read or usage permissions; that conclusion must rely on appropriate configuration and evidence, not solely on an outdated diagram.

### 4.3. Tracking pre-existing persisted state

A new instance may still use:

- Previously valid tokens.
- Copied deployment keys.
- Unauthorized roles in the identity system.
- Queued tasks created by a compromised principal.
- Files or download links issued before containment.
- Malicious configurations from a shared deployment store.

Remediation scope must cover these relationships. Replacing only the runtime while keeping the source that recreates untrusted state leaves a re-entry path behind.

## 5. Preserving evidence and managing changes

### 5.1. Planning collection before state-destroying changes

Depending on the incident, the plan may require session states, identities, permission configurations, processes, tasks, logs, or data copies for analysis.

Before deleting, rebuilding, or performing bulk revocations, determine:

- Which evidence must be collected within allowed time.
- Who may collect it and where it is stored.
- How to protect provenance, timestamps, and integrity.
- Which operations will destroy still-needed data.
- Which emergency conditions allow acting first and how to record rationale.

Do not turn evidence collection into an indefinite delay when damage is ongoing. Trade-off decisions require proper authority and recording.

### 5.2. Evidence and working copies

Copies used for analysis and those used for rebuilding or testing must be managed separately by purpose. Do not directly modify evidence sources merely for handling convenience.

Hashes help verify whether a file changed; by themselves they do not prove the file came from a trusted source or contains no malicious content.

Records need collector, source, timestamp, incident ID, key handoffs, and access permissions. Do not put tokens, keys, or customer data into broadly distributed reports merely for illustration.

### 5.3. Action log

Each eradication action should include:

- Action ID and link to finding or risk.
- Target, scope, and prior state.
- Executor and approver per process.
- Timestamp, change, and observed outcome.
- Verification evidence and limitations.
- Incomplete portions, accountable owner, and next step.

Record failed actions or changed approaches as well. Clearing trails in operational systems does not permit deleting response history.

## 6. Translating eradication goals into requirements

A specification template:

> Given [scope and incident condition], [component or role] must [eradication or supporting behavior], within [milestone or limit], while preserving [protection condition]. Verify by [tests, reconciliation, or evidence] before [decision milestone].

Illustrative requirement set for a records service:

| Code | Required statement |
|---|---|
| ERAD-SCOPE-01 | Every asset, identity, and secret in scope must have an assessment status, owner, and handling decision linked to evidence. |
| ERAD-ID-01 | Sessions and credentials identified for revocation must lose access capability at in-scope enforcement points within at most 5 minutes from the recorded revocation milestone. |
| ERAD-AZ-01 | Unauthorized permissions and delegations must be removed; caches and alternate access paths must not retain effectiveness beyond defined limits. |
| ERAD-KEY-01 | Secrets assessed as exposed must be rotated or revoked per plan; consuming systems must stop accepting old values within committed scope. |
| ERAD-BUILD-01 | Untrusted components may be replaced only with artifacts and configurations from verified sources, not pulled directly from compromised environments. |
| ERAD-LOG-01 | Response actions and phase-transition decisions must have protected history; observation channels must operate and gaps must be clearly stated. |
| ERAD-VERIFY-01 | Before reopening, old access paths, current permissions, data, and observability mechanisms must be verified per scope; unmet items must appear in the decision. |

The 5-minute limit here is an example to clarify measurement, not a universal deadline. Organizations must select based on risk and end-to-end enforcement capability.

A statement like "keys rotated" only describes an action. A complete requirement must prove old values are no longer accepted at relevant points and new values are not pushed back into untrusted environments.


## 7. Handling identities, sessions, and secrets across the full trust path

### 7.1. Listing what needs revocation

Do not only write "change password for account X." Identify:

- Browser sessions and administrative sessions.
- Access tokens, refresh tokens, and credentials enabling new token issuance.
- API keys and machine identities.
- Unauthorized recovery methods or authentication devices added.
- Delegated permissions for other applications or services.
- Secrets located in environments the adversary could read.
- Secondary identities or access rights created during the investigation window.

A locked account may no longer allow new logins, yet issued access tokens may still be accepted by some services if they validate tokens locally. Requirements must state the behavior of those enforcement points as well.

### 7.2. Defining milestones and revocation limits

For ERAD-ID-01, define:

- t0 as the time the authoritative management source records revocation.
- Which validators, services, gateways, workers, and download paths are in scope.
- How caches, synchronization, and long-lived sessions interact.
- How time is measured and clock skew handled.
- Conditions to temporarily block functions if architecture cannot meet the limit.

Test using fixture credentials that are valid prior to revocation. After the expiration milestone, reuse those exact credential types across inventoried paths. Already-expired tokens do not prove revocation works.

Token lifetime is a design factor, yet insufficient if new tokens can still be minted or access paths use other secret types.

### 7.3. Rotating secrets and stopping acceptance of old secrets

A plan needs to track at least:

1. Which secrets were exposed or potentially accessed, with basis.
2. Issuing systems and all usage locations.
3. Whether administration and new-secret distribution environments are sufficiently trusted.
4. Cutover sequence to reduce disruption while restricting old paths.
5. Time when consumers stop accepting old values.
6. Verification that old values fail and new values hold only permitted rights.
7. Handling configuration files, tasks, or artifacts still containing old references.

Do not place new secrets into an uncontrolled runtime and assume adversary access is cut off. Trust conditions of receiving environments must be in the plan.

### 7.4. Distinguishing key purposes

| Type | What must be clarified when affected |
|---|---|
| API key | Who issued it, which consumers use it, where old keys are still accepted, and new key permissions. |
| Token signing key | Which verification points still trust the old key, cache and issued-token handling, criteria to stop trusting for authentication. |
| Keys or certs for connections | Which parties actually enforce trust changes; do not assume every side reacts identically. |
| Data protection key | Which data and copies may have been exposed, suitable re-keying or re-encryption plan, and recoverability. |
| Artifact signing key | Which artifacts need re-evaluation, whether build sources and release chains remain trustworthy. |

Creating a new key does not make previously read data or copied secrets safe again. Retaining a public key to verify historical evidence is also a different purpose from continuing to trust it to grant current access.

Do not rotate every key merely because an incident occurred without identifying dependencies and basis. Nor exclude a key from assessment solely because no direct alert mentioned it.

## 8. Removing unauthorized permissions and persistence mechanisms

### 8.1. Reconciling against approved permissions

Scoped reviews may include:

- Group and role memberships.
- Resource permission policies.
- Trust or delegation relationships.
- Access rights to secret stores and deployments.
- Direct permissions on file stores or download paths.
- Machine accounts, added keys, and recovery mechanisms.
- Scheduled jobs or automation configurations that could recreate unauthorized states.

The approved permission baseline needs a current authoritative basis. Restoring all permissions from an old backup may lose legitimate changes or bring back revoked permissions.

Do not assume every account created during the incident window is unauthorized. Classify and reconcile against approval sources.

### 8.2. Checking enforcement points, not just the admin console

After removing a grant, check:

1. Permission source updated properly.
2. Caches and replicas serving authorization decisions reflect changes within limits.
3. Direct APIs deny corresponding actions.
4. Workers do not trust permission snapshots inside old tasks alone.
5. Download paths and store permissions do not bypass the new mechanism.
6. No sync mechanism or scheduled job automatically re-grants permissions.

"Role no longer visible in UI" does not prove all access paths lost effectiveness.

### 8.3. Response-supporting access must also terminate

During incident handling, the team may use emergency identities or temporary privileges. These need scope, owner, expiration, and usage history.

Before closing the corresponding work, verify temporary privileges were revoked or explicitly transitioned to approved status. A response-enabling mechanism must not become an untracked administrative path.

## 9. Handling runtimes, weaknesses, and deployment sources

### 9.1. Choosing in-place fix vs. rebuild based on trust level

Consider:

- Privilege level the adversary obtained.
- Ability to alter runtime, configuration, and observability tools.
- Completeness of evidence.
- How thoroughly post-fix state can be verified.
- Rebuild sources and required time.
- Risk of missing persistence mechanisms.

If grounds to trust the runtime are insufficient, rebuilding from verified sources may be appropriate. However, that action must still coordinate with handling identities, secrets, and deployment sources.

Do not treat a "new machine" as clean if it automatically pulls the same modified artifact or receives configurations from an unassessed source.

### 9.2. Verifying rebuild sources

Records need to identify:

- Selected code version, dependencies, configurations, and artifacts.
- Supply sources and change permissions at those sources.
- Related pipelines, runners, and release identities.
- How contents are reconciled against approved baselines.
- Relevant test and security check results.
- Unconfirmed assumptions.

Signatures or hashes hold meaning only within a specific trust chain. If the release source or signing key was affected, an artifact having a signature does not by itself prove it is fit for rebuilding.

### 9.3. Addressing the exploited weakness

If the entry point was a software bug, link the fix to the behavior that enabled intrusion and regression test cases. If the entry point was configuration or process, verify corresponding changes rather than installing unrelated patches.

Examples:

- Admin permission checks must occur server-side.
- Tokens must not be logged along identified paths.
- Log stores must not allow out-of-scope identities to read sensitive contents.
- Operations accounts must not hold deployment or secret-read privileges exceeding approved needs.

A temporary blocking measure may still be necessary when a complete fix is unavailable. Records must reflect that it is temporary, its bounds, deadline, and residual risk. Do not rename a containment measure to "root cause fixed" to close the work.

## 10. Data, tasks, files, and backups

### 10.1. Removing access does not replace integrity repair

After blocking unauthorized access, still assess:

- Whether data was modified, deleted, or added.
- Whether tasks had inputs, tenants, or principals altered.
- Whether export outputs match scope and recipients.
- Whether business configurations were altered to cause delayed consequences.
- Whether backups or recovery artifacts fall within the investigation window.

Data repair must rely on reference sources and appropriate decisions. Do not delete all changes during the incident window at the cost of dropping legitimate transactions.

### 10.2. Accepted tasks and issued links

For asynchronous flows, the plan must decide:

- Which tasks are canceled, held for analysis, or allowed to continue.
- At which points workers re-check identity and permissions.
- Which files must stop being published or have access locked.
- Whether old links can carry independent access rights.
- Whether mechanisms exist to regenerate files or reissue download rights.
- Under which lifecycle evidence and temporary data are retained or cleaned.

Hiding a download button or disabling the task-creation API does not invalidate existing links. Verification must exercise those very paths.

### 10.3. Evaluating recovery backups

A backup prior to detection time may not precede intrusion time. Identify sources, data timestamps, relevant indicators, and usage conditions.

When restoring, note that data may contain old permissions, unauthorized identities, scheduled jobs, or altered configurations. Do not check only whether the database opens.

A copy chosen for evidence preservation is not automatically fit to put back into production.

## 11. End-to-end example: incident in a record export service

### 11.1. Findings and confirmed assumptions

Hypothetical incident INC-027 has the following evidence:

- A support logging path recorded an admin token.
- Log store read permissions were configured broader than approved scope.
- That token was used to create an unapproved data export schedule and grant extra permissions to a service identity.
- An API key of the service identity was read within the compromised account's scope.
- The worker had configurations outside the approved baseline; currently insufficient evidence to trust the full runtime.
- No evidence confirms the release pipeline was compromised, yet related activities require assessment.

These findings do not prove every tenant lost data. The scope of accessed data requires separate evidentiary analysis.

### 11.2. Post-containment state

The team isolated workers, stopped accepting export tasks, and locked the affected admin account. This is input for eradication, not a completion conclusion.

Remaining open questions:

- Which APIs or services still accept the old token?
- Is the old API key disabled across all consumers?
- Do unauthorized grants persist in caches or file store permissions?
- Is the export schedule recreated by shared configurations?
- Are previously published files and links still accessible?
- Are the logger and log store permissions fixed, or can new tokens still leak?

### 11.3. Outcome-oriented plan

| Work group | Desired outcome | Primary evidence |
|---|---|---|
| Identity | Revoked tokens and sessions have no access in scope, within limit | Reuse fixture credentials, check enforcement points and timing. |
| Permissions | Unauthorized grants and bypass rights removed; legitimate permissions remain accurate | Reconcile policies, caches, APIs, workers, and file store. |
| Secrets | New API key issued in controlled environment; old key rejected | Consumer list, cutover timestamps, and tests for both old and new. |
| Runtime | Worker replaced from verified artifacts and configurations | Build source, config milestone, test results, and state reconciliation. |
| Exposure point | Log path no longer writes tokens; log store read permissions match approved scope | Synthetic data test and read permission checks. |
| Persisted state | Related export schedules, tasks, files, and links have handling decisions | Object inventory, accessibility checks, and action history. |
| Observability | Audits and detection channels operate, gaps documented | Control event generation test and observability scope record. |

This example illustrates why "worker rebuilt" is not enough: the token exposure source, API key, and unauthorized permissions could still let the adversary back into the new worker.


## 12. Verifying eradication results

### 12.1. Using active testing and state reconciliation

Do not merely wait for alerts. Combine:

- Reconciling identities, permissions, and configurations against approved sources.
- Retrying behaviors formerly allowed by affected state.
- Checking that mechanisms do not recreate themselves after restart or sync.
- Checking legitimate access to avoid concluding safety merely because the function broke.
- Observing post-change events and behavior in the selected scope.

In the INC-027 drill, the team chooses a 5-minute limit for revoking related sessions and permissions. Cases use simulated fixtures, never putting real incident secrets into test suites.

| Case | Condition and action | Result to prove |
|---|---|---|
| TC-ERAD-01 | Initial credential valid, then revoked; tested across inventoried enforcement points | No access after limit; not merely rejected because token was already expired upfront. |
| TC-ERAD-02 | Remove unauthorized grant, test API, worker, and download paths; inspect cache | Permissions not retained past limit and no bypass path exists. |
| TC-ERAD-03 | Rotate API key across consumers | Old key rejected; new key works with approved permissions only. |
| TC-ERAD-04 | Trigger errors and operations with fake data containing token markers | New logs contain no token; log store read permissions properly scoped; required audits exist. |
| TC-ERAD-05 | Start worker from verified source, inspect configs and schedules | Unauthorized configs or schedules not recreated; business outputs accurate. |
| TC-ERAD-06 | Test old fixture files and links | Cannot continue reading data through revoked or de-scoped paths. |
| TC-ERAD-07 | Legitimate principal executes valid-tenant task | Controls do not "false-pass" due to full service outage. |

Each case needs version, configuration, timestamps, and observation sources. Do not use a high-privilege observer identity in place of the identity under test.

### 12.2. Checking delayed outcomes too

A denied request might already have spawned a task earlier. A stopped worker might be automatically restarted by orchestration. An old link might bypass the new API.

Therefore, oracles need to inspect:

- Responses and returned data.
- Related job records and queues.
- Authoritative permission and data state.
- Files, download permissions, and published outputs.
- Schedules, configurations, and automation mechanisms.
- Audits by requestId or operationId.

For asynchronous processing, define completion points or processing milestones. Waiting briefly and seeing nothing does not prove no side effects remain.

### 12.3. Post-action monitoring

Observation duration must tie to behaviors to detect, schedules, sync cycles, and data source coverage. No fixed number of hours suffices to prove intrusion eradication across every system.

If observability channels are down, having no new alerts is weak evidence. If new signs emerge, re-evaluate scope and containment measures rather than merely resetting a "clean time" counter.

Monitoring supports decisions; it does not substitute for verifying permission revocation, deployment sources, and fixes.

## 13. Conditions to transition to recovery

### 13.1. A verifiable decision gate

Before reopening a scope, answer:

1. To what extent have affected scope and key assumptions been assessed?
2. How have identified presence and persistence mechanisms been addressed?
3. Have relevant identities, secrets, and permissions lost effectiveness per requirements?
4. Has the exploited weakness been fixed or given an appropriate protection decision for that exact scope?
5. Do runtime, configuration, data, and recovery sources have sufficient trust basis?
6. Have old access paths and persisted states been verified?
7. Are required observability and audits operating?
8. Do unmet items still leave an entry path into the scope planned for reopening?
9. Who confirms the evidence and who decides reopening?

An absolute guarantee that the adversary cannot exist anywhere is not required. The decision must state scope, evidence, uncertainty level, and monitoring conditions.

### 13.2. Unhandled parts must not hide inside an aggregate status

Separate:

- Parts meeting eradication criteria and ready as inputs for recovery.
- Parts still in progress, kept isolated, or not reopened.
- Parts needing further assessment due to missing evidence.
- Long-term improvements not substituting for mandatory current-incident actions.

If an asset can still re-grant permissions or push untrusted configurations into the scope planned to reopen, leaving it off the list while allowing integration fails to resolve the risk.

An exception, if process permits, must have scope, expiration, safeguards, accountable owner, and risk acceptance authority. Exceptions do not turn gaps into evidence of remediation.

### 13.3. Rollback and fallback options

Deployment rollback must not silently reintroduce:

- Exposed secrets.
- Untrusted artifacts or configurations.
- Permissions identified as unauthorized.
- Locked files and links.
- Token-logging paths.

Fallback options must specify sources and protection conditions. If an old version fails requirements, affected functions may need to stay down while using an alternate decided approach.

## 14. Eradication records and responsibilities

### 14.1. Outcome-based assignment

| Role | Illustrative responsibility |
|---|---|
| Incident coordination | Consolidate scope, dependencies, action order, and required decisions. |
| Identity team | Sessions, tokens, recovery methods, machine identities, and related permissions. |
| Service owner | Business flows, tasks, files, data, and enforcement point behavior. |
| Infrastructure or platform team | Runtime, configs, build sources, and administrative relationships in scope. |
| Development team | Fix software weaknesses, application configs, and regression tests. |
| Observability or response team | Evidence, tracing, detection, and observability limits. |
| Authorized decision maker | Decide trade-offs and authorize scope transitions per process. |

Roles may be held by the same person in small teams, yet responsibilities must not be left vacant. When vendors are involved, clarify which actions they execute, what evidence they provide, and what the organization must verify itself.

### 14.2. Illustrative record structure

The example below is documentation content, not an executable configuration:

```yaml
incident_id: INC-027
work_package: ERAD-EXPORT-01
scope:
  - Affected admin and service identities
  - Record export worker
  - Log store permissions and token-logging path
  - Related tasks, files, and links
requirement_refs:
  - ERAD-ID-01
  - ERAD-AZ-01
  - ERAD-KEY-01
  - ERAD-BUILD-01
  - ERAD-LOG-01
  - ERAD-VERIFY-01
actions:
  - action_id: ACT-KEY-03
    objective: Stop accepting old API key across in-scope consumers
    owner: Service team
    execution_state: IMPLEMENTED
    verification_state: PENDING
    evidence_refs: []
open_questions:
  - One old download path still needs verification
transition:
  recovery_ready: false
  reason: Insufficient evidence on old key and download path
```

IMPLEMENTED does not mean verified passing. Nor should the record mark READY while critical questions remain that affect reopening conditions.

Real evidence must link to exact application versions, configurations, identities, and timestamps. Do not replace missing data lists with a generic note saying "handled."

## 15. Designing eradication capability into the product

An organization will struggle to meet requirements if architecture does not support them. Capabilities to specify in the development lifecycle include:

- Ability to inventory where an identity, key, or token type is used.
- Revoking and verifying effectiveness across enforcement points.
- Separating admin privileges for identity, deployment, logs, and backups matching the risk model.
- Rebuilding from verifiable sources instead of relying on configurations existing only on running hosts.
- Managing tasks with stable identifiers, clear states, and permission-checking policies.
- Locking or unpublishing results without relying solely on the UI.
- Auditing changes to permissions, secrets, configurations, and response decisions.
- Protecting evidence and limiting sensitive data in logs.
- Drilling secret rotation, rebuilds, and recovery transitions using fixtures.

If an access token lacks a revocation mechanism meeting chosen deadlines, that is a gap between requirements and architecture. Resolve it upfront or establish an explicitly decided scope-limiting approach rather than discovering it during an incident.

### 15.1. Measuring progress without creating false completion

Track:

- Unassessed objects in scope.
- Access paths with unverified revocation.
- Rotated secrets where consumers still accept old values.
- Implemented actions lacking evidence.
- Assets still using unverified build sources or configs.
- Observability gaps and unreconciled time windows.
- Temporary work items, expiring exceptions, and unterminated response privileges.

If measuring time to completion, define start point and completion criteria. Do not use time of deleting the first file or the last alert as proxy for full eradication.

Completion rate is useful only when denominator and scope are clear. Do not turn percentage of closed actions into percentage certainty that no intrusion remains.

## 16. Common mistakes

| Mistake | Consequence | Adjustment |
|---|---|---|
| Deleting only the discovered artifact | Misses identities, permissions, or recreation mechanisms | Scope by trust relationships and verify re-entry paths. |
| Rebuilding while keeping exposed secrets | Adversary can access the new environment | Coordinate runtime handling with secret revocation and distribution. |
| Changing password and assuming all sessions invalidated | Other tokens or sessions may remain usable | Check every credential type and enforcement point. |
| Deleting grant only at source | Caches, store permissions, or old tasks still permit | Test full path and persisted states. |
| Using signed image without assessing signing source | Release chain may have been compromised | Check trust basis of source, pipeline, and keys. |
| Deleting logs to remove recorded tokens | Loses evidence without necessarily blocking access | Revoke exposed info, protect evidence, and fix leak source. |
| Assuming backups prior to alert are clean | Intrusion may have occurred earlier | Assess timestamps, contents, and permissions before restoring. |
| Closing work because no alerts occur | Detection channel may lack coverage or be broken | Verify observability and combine with active testing. |
| Disabling UI while leaving download links | Independent access path still works | Check permissions at every in-scope download path. |
| Restoring old runtime on rollback | Reintroduces weakness or untrusted state | Have rollback plans preserving protection conditions. |

## 17. Practice exercise

A record export service experiences a hypothetical incident. The team reports:

1. Workers have been rebuilt.
2. Admin password has been changed.
3. A new API key was created, yet it is unknown which consumers still use the old key.
4. An unauthorized grant was deleted at the source, yet caches are unchecked.
5. Old export files remain downloadable via issued links.
6. No new alerts in 24 hours; log collector lost connection during the first 6 hours.
7. New logger does not write tokens, yet log store read permissions remain unverified.
8. Pipeline creating new images has not been assessed even though the compromised account could manage part of deployment configuration.

Perform the following:

- Classify what has been done, what has been verified, and what remains unknown.
- Re-establish scope across identities, permissions, runtime, secrets, data, and observability.
- Select at least five requirements with concrete acceptance criteria.
- Write one test case for old tokens or keys and one case testing old download paths.
- Identify evidence to preserve before subsequent actions.
- State conditions to allow partial service recovery.
- Record decisions for insufficiently trusted components and their relationship to parts planned for reopening.
- Explain why the information above is insufficient to declare full eradication complete.

### Self-assessment hints

- Rebuilding is only part of handling; image sources and configs need trust basis.
- Changing passwords does not replace verifying sessions, tokens, and new credential issuance methods.
- Existence of a new key does not prove the old key is rejected.
- Deleting a source grant does not prove all enforcement points updated.
- Old links are an access path still needing handling or policy assessment, not to be ignored because new functions are disabled.
- Log gaps reduce confidence in "no activity" conclusions.
- Fixing the logger and fixing log store permissions are two related yet distinct requirements.
- Decisions must follow individual scopes and evidence; do not lump completed items into a single global completion status.

## 18. Self-check questions

1. When can a containment measure be useful yet fail to complete eradication?
2. Why must both identities and secrets be examined when rebuilding systems?
3. How does "no signs found" differ from "assessed as unaffected"?
4. What must be defined to measure revocation effectiveness across multiple services?
5. Why must a signed artifact still have its trust source assessed?
6. Which persisted states can bring access permissions back?
7. Why must evidence be managed before state-destroying operations?
8. Why is an alert-free window insufficient as the sole criterion?
9. How do recovery-transition criteria differ from "actions implemented" status?
10. How should an incident produce new requirements or regression tests in the development lifecycle?
