# Post-Incident Lessons Learned and Threat Model Updates

Security incidents in CI/CD pipelines often expose flawed assumptions about code sources, workflows, runners, dependencies, secrets, artifacts, or deployment privileges. An exposed credential may reveal that the boundary between untrusted jobs and release jobs was not tight enough. A replaced artifact may reveal that digest verification happened only at build time and was not re-checked at deploy time. A compromised runner may expose gaps in workspace, cache, or workload identity isolation.

Once an incident is contained, the work is not finished. The organization must reconstruct events from evidence, identify the conditions that enabled the incident, and evaluate which threat model assumptions no longer hold. Findings must translate into concrete changes: updating assets, actors, trust boundaries, data flows, attack paths, controls, security gates, telemetry, and test plans.

An effective post-incident review does not stop at naming a "root cause" or listing tasks. It must explain which parts of the software supply chain were impacted, which controls succeeded or failed, where impact scope remains unclear, and what changes will prevent similar scenarios from recurring. The updated threat model must reflect the real system and inform design, change reviews, testing, and future incident response.

This lesson guides conducting post-incident reviews and updating threat models after CI/CD pipeline incidents. Topics include evidence preservation, timeline reconstruction, analyzing causes and contributing factors, assessing blast radius, updating STRIDE/attack trees/trust boundaries, turning findings into verifiable controls, managing action items, and validating remediation effectiveness.

## Learning Objectives

After this lesson, learners will be able to:

- Organize evidence-based, blameless post-incident reviews.
- Reconstruct timelines across source control, CI orchestrators, runners, registries, identity providers, and deployment platforms.
- Distinguish direct causes, contributing conditions, control gaps, and late-detection factors.
- Determine impact scope across source, builds, artifacts, secrets, identities, caches, and deployment environments.
- Update assets, actors, trust boundaries, data flows, and abuse cases in the threat model.
- Apply STRIDE, attack trees, or equivalent techniques to evaluate new scenarios.
- Turn lessons into control changes, security gates, telemetry, tests, and specific owners.
- Manage risk acceptance, action items, deadlines, and completion evidence.
- Version threat models and link them to incidents, changes, and releases.
- Measure remediation effectiveness through testing and exercises.

## 1. Purpose of Post-Incident Review

### Learning from How the System Actually Operates

A post-incident review (PIR) analyzes an incident after emergency actions have stabilized. The goal is to understand how systems, processes, and controls interacted. Key questions include:

- Which assets were affected or potentially accessed?
- What is the earliest event backed by credible evidence?
- Which trust boundaries were crossed or behaved unexpectedly?
- Which permissions were used, newly granted, expanded, or not revoked on time?
- Which artifacts were built, downloaded, replaced, promoted, or deployed?
- Which controls detected, prevented, limited, or missed the behavior?
- Why did alert signals not trigger earlier action?
- What missing evidence leaves impact scope inconclusive?
- What changes will make similar scenarios harder to pull off or easier to detect?

PIRs should aim to improve design and operations. Avoid attributing causes to individuals such as "operator forgot to check." Identify why the process allowed a critical step to rely on memory, why interfaces failed to surface required information, or why the system failed to enforce the condition.

### Distinguishing Containment, Recovery, and Learning

Three related activities have distinct goals:

| Activity | Objective | Pipeline Example |
|---|---|---|
| Containment | Stop the incident from spreading | Revoke tokens, lock publisher, quarantine artifacts |
| Recovery | Restore services and trusted state | Rebuild runners, build clean artifacts, re-verify releases |
| Post-incident learning | Reduce recurrence likelihood and impact | Fix trust boundaries, add digest gates, improve audits |

Do not delay containment to finish analysis. Conversely, never treat restoring a working pipeline as proof that the risk has been resolved. Conduct a dedicated review to verify root cause, scope, and remediation effectiveness.

### Defining the Review Scope

A PIR may cover a single pipeline, one service, or multiple interconnected systems. Scope must clearly state:

- Incident ID, timeframe, and impact severity.
- Involved repositories, workflows, runner pools, and registries.
- Environments, cloud accounts, clusters, or namespaces.
- Affected artifacts, packages, digests, and releases.
- Involved identities, tokens, secrets, or policies.
- Dependent parties and downstream consumers.
- Timeframe under review.
- Open questions and evidence limitations.

If an incident potentially spans multiple repositories or shared runners, do not restrict the review to the team that first detected it.

## 2. Preserving Evidence Before Analysis

### Retaining Evidence with Provenance and Integrity

Before logs rotate or runners are destroyed, identify data to preserve. Typical evidence includes:

- Source commits, pull requests, reviews, and branch protection events.
- Workflow definitions, reusable workflow revisions, and run metadata.
- CI orchestrator events, job statuses, runner IDs, and execution logs.
- Runner images, workspace metadata, cache keys, and cache provenance.
- Identity provider audits, token issuance/revocation, and workload claims.
- Secret manager access logs and rotation history.
- Registry audits: pull, push, overwrite, delete, tag movements, and digests.
- Artifact digests, signatures, provenance, SBOMs, and scan reports.
- Deployment manifests, rendered plans, approval records, and runtime digests.
- Network, endpoint, cloud control-plane, and admission audits.
- Alerts, tickets, chat/incident timelines, and response decisions.

Store originals in an access-restricted evidence store. Generate checksums or signed manifests for evidence bundles when supported. Record who collected them, timestamps, sources, methods, and all transfers.

### Avoiding Evidence Loss During Containment

Containment may require immediately disabling runners or credentials. Coordinate evidence preservation where safe:

- Capture required metadata and logs before deleting runners if doing so does not increase risk.
- Revoke credentials by safety priority; never delay revocation just to retain tokens.
- Export audit logs from systems independent of the runner.
- Record registry state prior to quarantining or deleting tags.
- Record digests and references before altering deployments.
- Retain copies of configurations and policies prior to modifying them.

Never keep a suspected compromised runner running solely to collect extra data if it can continue accessing resources. Follow approved forensic procedures to isolate and collect.

### Classifying Evidence Confidence

Each finding should distinguish:

- **Confirmed:** supported by direct evidence with clear integrity and origin.
- **Strongly supported:** multiple independent sources align, though one detail remains unverified.
- **Possible:** hypothesis fits current data but lacks conclusive proof.
- **Unknown:** no evidence available or logs insufficient.
- **Disproven:** credible evidence refutes the hypothesis.

Never convert "no logs found" into "event did not occur." Explicitly document retention, coverage, and observability gaps.

## 3. Reconstructing the Incident Timeline

### Time Normalization and Correlation

Systems may use different timezones or clocks. Timelines must:

- Convert times to UTC while keeping original timestamps.
- Record clock sources and skew where known.
- Correlate run IDs, job IDs, request IDs, trace IDs, and incident IDs.
- Distinguish when an event occurred, when the log was written, and when operators detected it.
- Note estimated intervals when timestamps are imprecise.

Do not deduce ordering solely from log export order. Clock skew and event buffering can distort sequence.

### Timeline Across the CI/CD Chain

A complete timeline typically spans:

1. Source event: commit, pull request, review, or workflow dispatch.
2. Workflow resolution: workflow file, reusable action, and policy revision.
3. Job scheduling: runner pool, runner image, and identity.
4. Execution: commands, dependency access, secret access, and network activity.
5. Build output: artifact creation, digest, and provenance.
6. Registry activity: push, pull, tag, overwrite, copy, or delete.
7. Security evaluation: scanners, verifiers, gate decisions, and waivers.
8. Approval: approver identity, payload digest, environment, and expiry.
9. Promotion/deployment: executor identity, target resource, and applied digest.
10. Runtime: actual image/package, workload behavior, and alerts.
11. Response: containment, revocation, quarantine, recovery, and validation.

Timelines must highlight uncertainties. If you cannot determine which artifacts were downloaded during an interval, treat that as an observability and scope finding—not a detail to overlook.

### Example Timeline Structure

| UTC | System | Event | Subject/Reference | Confidence |
|---|---|---|---|---|
| 09:10 | Source control | Commit merged | Commit SHA | Confirmed |
| 09:12 | CI orchestrator | Workflow started | Run ID, workflow revision | Confirmed |
| 09:15 | Runner | Workload token issued | Runner ID, audience | Confirmed |
| 09:22 | Registry | Candidate uploaded | Package digest | Confirmed |
| 09:31 | Security gate | Incomplete scan report | Digest/report ID | Confirmed |
| 09:40 | Release service | Promotion request | Approval/promotion ID | Possible if audit missing |
| 09:48 | Deployment platform | Runtime digest observed | Cluster/workload | Confirmed |

This timeline is purely illustrative. In real reviews, use events and timestamps from the evidence bundle rather than filling in assumed values.

## 4. Analyzing Root Causes and Contributing Factors

### Do Not Stop at the Most Proximate Event

An incident can have a direct cause and multiple contributing conditions. For example, failing to check the exact digest may be the direct cause leading to deploying an unapproved package. Contributing conditions might include:

- Registry allowing overwrites of the same version.
- Pipeline scanning by mutable tag.
- Release job not verifying digest post-promotion.
- Deployment manifest referencing a tag instead of a digest.
- Approval bound to release name rather than payload.
- Audit logs omitting tag movements.
- Runners holding both push and deploy permissions simultaneously.

Fixing a single line in a workflow may leave the remaining conditions unresolved.

### Using Evidence-Backed "Why" Chains

Ask why each control failed to prevent the incident, checking every answer against evidence. For example:

- Why was the wrong artifact deployed?
- Why did the gate accept that artifact?
- Why did the gate miss the differing digest?
- Why did the deployment service use a mutable tag?
- Why did policy allow that job to read tags instead of digests?
- Why did tests not cover tag changes occurring post-scan?

Do not force every incident into a single cause. Multiple independent or interacting causal branches may exist.

### Classifying Findings

| Category | Question | Example |
|---|---|---|
| Root cause | Which foundational condition enabled the incident? | Publisher identity shared across trust tiers |
| Contributing factor | What increased likelihood or impact? | Caches shared across jobs of differing trust |
| Prevention gap | Which control should have blocked the behavior? | Registry not locking release versions |
| Detection gap | Why was it not detected earlier? | Audits did not alert on tag movement |
| Response gap | Why were containment/recovery slow? | No per-runner token inventory |
| Recovery gap | Why could cleanliness not yet be confirmed? | No runtime digest records |
| Governance gap | Why was the risk not addressed earlier? | Threat model lacked owner/review triggers |

### Distinguishing Human Error from Systemic Flaws

If someone used an overly broad token, examine:

- Was the token issued broader than the task required?
- Did the interface make scope and expiry clear?
- Were mechanisms present to block token usage in untrusted workflows?
- Were alerts generated when tokens were used from different runners?
- Was the review process feasible within operational timeframes?
- Did automation create an easier but insecure path?

The objective is designing systems where safe behavior is the default and risky behavior is difficult to perform and easy to detect.

## 5. Determining Supply Chain Impact Scope

### Inventorying Subjects and Consumers

Pipeline incidents can affect more than one package. Identify:

- Impacted source revisions and workflow runs.
- Runners and jobs with potential access.
- Tokens, secrets, and identities used.
- Dependencies or packages downloaded.
- Artifacts built or published.
- Digests and tags altered.
- Consumers that pulled artifacts.
- Environments and workloads that deployed them.
- Evidence, signatures, provenance, or approvals potentially affected.

If exact consumers cannot be determined, expand the investigation by repository, time window, identity, and audit events. Never assume only known consumers were impacted.

### Distinguishing Exposure from Confirmed Compromise

A credential may have been readable by a job with access without evidence of actual use. A package may have been downloaded without being deployed. Reports must separate:

- Confirmed access.
- Potential exposure.
- Confirmed modification.
- Potential modification.
- Confirmed deployment.
- Potential runtime execution.
- Unknown due to missing telemetry.

This distinction supports proportionate containment and communication without exaggerating or downplaying impact.

### Inspecting Downstream Artifacts

For each potentially affected artifact:

1. Identify package coordinates, tags, and digests.
2. Retrieve registry audits and pull history.
3. Compare digests against build records and provenance.
4. Inspect signatures, SBOMs, and scan evidence.
5. Identify promotion events.
6. Identify deployment records and runtime digests.
7. Assess caches or mirrors that could hold stale/different copies.
8. Record conclusions and confidence levels.

If artifacts were deployed, inspect actual runtimes and consumers; deleting a package from a registry does not recall already-downloaded content.

## 6. Updating Assets, Actors, and Trust Boundaries

### Assets Required in the Threat Model

Post-incident, check whether any assets were missing or undervalued in the inventory:

- Source repositories and workflow definitions.
- Branch protections, review rules, and reusable workflows.
- Runner images, runner agents, workspaces, and caches.
- Build toolchains, dependency proxies, and package managers.
- Workload identities, service accounts, tokens, and secrets.
- Signing services, keys, trust roots, and attestations.
- Artifact registries, package namespaces, and release repositories.
- Scanners, policy engines, and approval services.
- Deployment controllers, GitOps agents, and admission controllers.
- Cloud accounts, clusters, namespaces, and production resources.
- Audit logs, evidence stores, backups, and incident records.

Record owners, classifications, trust levels, data sensitivity, and dependencies. Shared systems like runner pools or registries can be critical assets even when not tied to a single service.

### Updating Actors and Capabilities

Actors are not solely human. Include:

- Contributors or pull request authors.
- Maintainers/reviewers.
- CI orchestrators.
- Runners/workload identities.
- Build publishers.
- Scanners/verifiers.
- Registry principals.
- Release approvers.
- Promotion/deployment services.
- GitOps controllers.
- Administrators.
- External dependencies/providers.
- Attackers possessing specific capabilities, such as executing code in a job or using exposed credentials.

Describe actors by capabilities and effective permissions. Avoid citing a generic "attacker" without specifying the targeted trust boundary or asset.

### Redrawing Trust Boundaries

Trust boundaries must show where identities, data, or privileges change:

- From contributor/fork to trusted repository.
- From workflow orchestration to runner execution.
- Between runners for untrusted jobs and release runners.
- Between workspaces/caches and artifact stores.
- From build publishers to signing services.
- From candidate registries to release registries.
- From approval systems to deployment executors.
- From CI identities to production cloud accounts/clusters.
- From workload runtimes to secret managers.

Post-incident, mark which boundaries were crossed, which lacked enforcement, and which could be bypassed via alternate paths. Do not draw only the desired architecture; the threat model must explicitly show current state and target state.

## 7. Updating Data Flows and Abuse Cases

### Tracking Sensitive Data Flows

For each flow, record:

- Producer and consumer.
- Data type: source, artifact, token, secret, provenance, approval, deployment config.
- Transport and storage.
- Identity used for reading/writing.
- Integrity/confidentiality protections.
- Retention and deletion.
- Crossed trust boundaries.
- Validation at producer and consumer.

For example, workload tokens travel from the identity provider to the runner and are used to pull dependencies. If the runner can print environments or persist workspaces, the secret flow must be updated to depict that exposure and corresponding controls.

### Writing Abuse Cases from What Occurred

Abuse cases describe goals, conditions, and paths at a level sufficient to design defenses. Examples:

- A job from an untrusted source can obtain release job credentials.
- A cache created in a lower trust tier can be consumed in a release build.
- A package with the same version can be swapped post-scan.
- An approval can be reused for a different digest or target.
- A compromised runner can use still-valid identities after the job finishes.
- A secondary deployment path can bypass required gates.
- A cryptographically valid attestation lacks builder/source claim validation.

For each abuse case, record preconditions, assets, trust boundaries, existing controls, incident evidence, impact, detections, and residual risks. Do not turn the threat model into a detailed exploitation guide; the aim is articulating assumptions and controls to verify.

### Using STRIDE or Equivalent Methodologies

You can apply STRIDE across components and flows:

| Category | Pipeline Question |
|---|---|
| Spoofing | Can a workflow or runner impersonate a builder/approver identity? |
| Tampering | Can source, artifacts, caches, manifests, or provenance be altered? |
| Repudiation | Can we identify who published, approved, or deployed? |
| Information disclosure | Can secrets, source, or internal packages leak via logs/workspaces? |
| Denial of service | Can a tool outage or artifact deletion halt releases/rollbacks? |
| Elevation of privilege | Can a job or token exceed its scope to publish/deploy/administer? |

STRIDE is a categorization aid, not a final output. Link each threat to incident evidence, controls, and tests.

## 8. Evaluating Failed and Successful Controls

### Distinguishing Control Design from Control Operation

A control may be well designed yet fail to execute, or execute without checking the right subject.

- **Design gap:** policy does not require digest binding.
- **Implementation gap:** policy requires it, yet the workflow does not invoke the verifier.
- **Configuration gap:** verifier runs, yet the allowlist is overly broad.
- **Operational gap:** scanner fails and errors are treated as passing.
- **Coverage gap:** an alternate deployment path bypasses the gate.
- **Evidence gap:** decisions are made without storing subject/policy versions.
- **Response gap:** alerts exist without an owner or escalation path.

PIRs should also evaluate controls that worked well. For example, rapid token revocation or registry audits enabling digest identification are capabilities to retain and expand.

### Reviewing Effectiveness Across Layers

| Control | Review Question | Effectiveness Evidence |
|---|---|---|
| Least privilege | Do identities hold only required permissions? | Permission snapshots, denied events |
| Runner isolation | Can jobs of different trust tiers share state? | Runner configs, isolation tests |
| Secret management | Were credentials exposed or overly long-lived? | Access logs, TTLs, revocations |
| Artifact integrity | Are digests pinned and verified post-copy? | Build/promotion/deploy digests |
| Provenance | Are builder/source/materials verified? | Signed attestations, verifier outputs |
| Security gates | Can tool errors fail-open? | Fault injection, decision records |
| Approvals | Are approvals bound to payloads/scopes? | Payload digests, approver records |
| Deployment audits | Do intended changes match actual changes? | Plan digests, runtime state, audits |

### Evaluating Compensating Controls

If a primary control failed, determine whether another control reduced impact. For example, an immutable registry may prevent overwrites even if pipelines scan by tag. Document compensating controls, their limits, and whether they were intentional or incidental.

Never declare a risk controlled simply because the incident caused minor impact. Low impact may be luck rather than durable control.

## 9. Turning Lessons into Threat Model Updates

### Structured Model Updates

Threat models must have versions and change histories. Every update should specify:

- Incident/reference and review date.
- Scope and evaluated architecture.
- Added or modified assets/actors/trust boundaries.
- New data flows and abuse cases.
- Changed threats/risks and rationale.
- Existing controls and control gaps.
- Proposed mitigations and residual risks.
- Owners, review dates, and test references.
- Approvers of the threat model update.

Do not simply append a line reading "incident occurred." Revise the parts of the model proven missing or incorrect.

### Recording Before-and-After Deltas

| Component | Pre-Incident | New Evidence | Model Update |
|---|---|---|---|
| Runner trust | Runners assumed clean between jobs | State/cache can persist post-job | Separate runner trust tiers, reset state, and test isolation |
| Artifact identity | Gates used package tags | Tags can move | Pin digests and verify at promotion/deploy |
| Approvals | Approvals bound to release ID | Config/scope can change post-approval | Bind payload digest, scope, and expiry |
| Identity | Tokens shared across multiple jobs | Tokens usable outside intended task | Job-scoped short-lived workload identities |
| Audit | Logged only deploy success | Lacked digest and principal details | Log subject, actor, decision, and resource changes |

These are illustrative examples. Each incident must record actual deltas backed by evidence.

### Linking Threats to Controls and Tests

Every updated threat needs:

- Stable Threat ID.
- Assets and trust boundaries.
- Attack preconditions/abuse cases.
- Likelihood/impact and rationale.
- Existing controls.
- Control gaps.
- Mitigations.
- Verification tests.
- Owner and due date.
- Residual risk/acceptance.
- Incident/change reference.

A threat without an owner or verification method easily turns into an unaddressed note.

## 10. Updating Security Controls and Pipeline Gates

### Turning Causes into Enforcement

Example mapping:

| Incident Finding | Control Update | Verification Method |
|---|---|---|
| Untrusted job accessed release secrets | Separate identities and secret scopes by trust tier | Test PR/fork receives no token |
| Caches crossed trust boundaries | Partition cache namespaces/keys and check provenance | Poisoned-cache isolation test |
| Artifact tag changed post-scan | Pin digests and verify at every stage | Tag movement test |
| Approvals failed to lock config | Bind rendered config/plan digest and scope | Config mutation invalidation test |
| Scanner outage still published | Fail-closed for mandatory gates | Fault-injection timeout test |
| Runners retained state between jobs | Ephemeral runners or verified resets | Cross-job residue test |
| Deploy path bypassed gates | Enforce at deployment API/admission boundary | Alternate-path test |
| Tokens persisted post-job | Short TTLs and revocation | Expired/revoked token test |

Do not merely add another scan job if the root cause is that deployment paths fail to enforce scan results. Controls belong at the boundary where actions are authorized.

### Updating Policies and Secure Configurations

When modifying policies:

- Assign an owner and version.
- Conduct independent review.
- Test against pass/fail/timeout/partial evidence.
- Prepare rollout plans and rollback policies.
- Inspect shared repositories/workflows.
- Assess backward compatibility.
- Document exceptions and expiration dates.
- Verify the control in production post-rollout.

Never edit production policies directly without versioning and change records.

### Updating Telemetry

If an incident could not be investigated due to missing logs, adding generic logs is insufficient. Specify events to capture and link:

- Principal/workload identity.
- Repository/workflow/ref/run ID.
- Runner ID and trust tier.
- Artifact digest and package coordinates.
- Cache namespace/key/provenance.
- Registry actions and resources.
- Gate decisions, policy versions, and evidence references.
- Approval payload digest and approvers.
- Deployment targets, actual digests, and resource diffs.
- Credential issuance, expiration, and revocation.

Verify logs ship to an independent system, have adequate retention, and never record secret values.

## 11. Creating Completable, Verifiable Action Items

### Writing Action Items by Desired Outcome

Good action items specify desired state and completion evidence rather than vague phrases like "improve security."

Examples:

- Separate release publisher identity from PR/test workflows; evidence is permission snapshots and a test confirming PRs cannot push releases.
- Block promotion if destination digest differs from candidate digest; evidence is an integration test mutating the manifest.
- Record approval payload digests and rendered plan digests; evidence is reconcilable audit records.
- Add alerts when workload tokens are used past expiry; evidence is a test showing expired tokens denied and alerts generated.
- Update the threat model with runner/cache trust boundaries; evidence is reviewed diagrams and isolation tests.

Every action needs an individual or team owner, due date, priority, dependencies, status, and acceptance criteria.

### Prioritizing by Risk

Prioritize using:

- Impact severity if it recurs.
- Exploitability likelihood.
- Asset and environment scope.
- Evidence certainty.
- Speed of risk reduction.
- Dependencies or implementation time.
- Legal/contractual requirements.

Do not prioritize solely by ease of implementation. Quick tasks do not necessarily reduce the largest risks.

### Separating Immediate Fixes from Systemic Improvements

| Category | Objective | Example |
|---|---|---|
| Immediate containment | Reduce ongoing impact | Revoke tokens, quarantine digests |
| Short-term remediation | Close direct vulnerability | Fix ACLs, lock overwrites |
| Systemic improvement | Prevent similar flaw classes | Separate identities, policy enforcement |
| Detection improvement | Shorten time to detect | Alerts on token misuse |
| Resilience improvement | Reduce outage impact | Recovery tests, evidence stores |
| Governance improvement | Keep models and ownership current | Threat model review triggers |

Action items must link to PIR findings and Threat IDs in the threat model.

## 12. Managing Risk Acceptance and Residual Risk

### Not Every Finding Can Be Fixed Immediately

Some risks require time or platform upgrades. When temporarily accepting risk:

- Write a concrete risk statement.
- Record affected assets, threats, and environments.
- Assess likelihood/impact and rationale.
- Specify compensating controls.
- Designate an authorized risk owner.
- Set an expiration and review date.
- Define revocation conditions.
- Link related incidents and action items.

Risk acceptance is not an indefinite waiver. Upon expiration, gates or governance processes must require re-evaluation.

### Never Downgrade Severity to Close Actions

Never lower severity or close findings simply because actions are hard to execute. If risk scores change, retain rationale and new evidence. Risk owners must formally accept residual risk within their authority.

### Tracking Dependencies

An action may wait on upgrades to registries, runner platforms, or identity providers. Document dependencies, workarounds, and deadlines. If a workaround weakens security, obtain risk-owner approval and review periodically.

## 13. Versioning and Maintaining Threat Models

### Threat Models Are Living Documents

A threat model should include:

- Service/system scope.
- Version and last-updated date.
- Owners and reviewers.
- Architecture/data flow diagrams.
- Assets, actors, and trust boundaries.
- Threat/abuse case inventory.
- Controls and evidence.
- Residual risks and accepted exceptions.
- Incident/change references.
- Review triggers and next review date.

Every major pipeline change should trigger review: new runner pools, registry migrations, OIDC federation, signing services, deployment platforms, cache designs, workflow reuse, or production privileges.

### Managing Change History

Store diffs across versions to track:

- Which threats were added, closed, or modified.
- Which boundaries moved.
- Which controls were implemented and tested.
- Which risks were accepted or expired.
- Which incidents prompted changes.
- Who reviewed and approved.

Never overwrite older threat model versions when needed to explain pre-incident decisions.

### Syncing with Other Documentation and Systems

Threat models must link to:

- Architecture diagrams.
- Security requirements.
- Policy repositories.
- Pipeline workflows.
- Control tests.
- Incident management.
- Risk registers.
- Change/release records.
- Operational runbooks.

If a diagram depicts ephemeral runners while actual configs use persistent runners, log the drift and create an action. Models must describe reality or clearly distinguish target state.

## 14. Testing and Confirming Remediation Effectiveness

### Every Mitigation Needs a Repeatable Test

Examples:

| Threat/Control Gap | Verification Test |
|---|---|
| PR job can obtain release tokens | Run workflow from a fork and confirm no token issued |
| Caches can cross trust tiers | Write cache in untrusted job and confirm release job rejects it |
| Tags altered post-scan | Move tag in staging and confirm deploy gate detects differing digest |
| Approvals fail to lock configs | Alter rendered manifest post-approval and confirm invalidation |
| Scanner errors still pass gates | Simulate timeout and confirm credentials are not issued |
| Runners retain old state | Run two jobs of different trust tiers and check zero readable residue |
| Tokens used post-expiry | Use expired token and confirm authorization denies |
| Alternate deploy paths bypass gates | Test API/CLI/GitOps paths and confirm identical policy enforcement |
| Audits omit digests | Run test promotion and confirm records include source/dest digests |
| Revoked artifacts still deploy | Mark revoked and confirm admission/deploy rejects |

Tests must validate actual enforcement rather than merely asserting a policy file contains a rule.

### Using Exercises and Tabletop Drills

Exercises validate both technology and process:

- Who is the incident commander?
- Who holds authority to revoke workload identities?
- Who identifies affected artifacts?
- Where is evidence stored?
- Can releases be quarantined without losing evidence?
- Who decides rebuilds, rollbacks, or revocations?
- How is the threat model owner notified?
- How do we confirm all deployment paths enforce the new control?

Measure times to detect, contain, scope, and recover. Set improvement targets against baselines rather than arbitrary numbers.

### Independent Verification

For controls impacting production or trust roots, the action implementer should not be the sole verifier of completion. Require independent confirmation from security reviewers, platform owners, or automated tests.

## 15. Sample Post-Incident Review Record

A PIR record can follow this structure:

```yaml
incident_review:
  incident_id: "INC-0000"
  service: "DEVSECOPS_PIPELINE_SECURITY"
  review_date: "YYYY-MM-DD"
  scope:
    repositories: []
    workflows: []
    runners: []
    registries: []
    environments: []
  summary:
    confirmed_impact: []
    potential_impact: []
    unknowns: []
  timeline:
    evidence_refs: []
    normalized_timezone: "UTC"
  findings:
    - id: "F-001"
      category: "control-gap"
      statement: "Evidence-based finding description"
      confidence: "confirmed"
      affected_assets: []
      trust_boundaries: []
  threat_model_delta:
    added_threats: []
    changed_boundaries: []
    changed_controls: []
  actions:
    - id: "ACT-001"
      owner: "team-or-role"
      due_date: "YYYY-MM-DD"
      acceptance_criteria: []
      verification_refs: []
      status: "open"
  residual_risks:
    - risk_id: "R-001"
      owner: "risk-owner"
      expires_at: "YYYY-MM-DD"
```

This is an illustrative template, not a mandatory schema. Never enter sensitive details, secrets, or unnecessary personal data. Evidence references should point to controlled repositories.

### Sample Threat-Model Delta

```yaml
threat_model_update:
  model_id: "pipeline-security"
  previous_version: "1.4"
  new_version: "1.5"
  incident_ref: "INC-0000"
  changes:
    assets_added: []
    actors_changed: []
    trust_boundaries_changed: []
    data_flows_changed: []
    abuse_cases_added:
      - id: "TM-NEW-01"
        statement: "Approvals can be reused after deployment config changes"
        affected_assets:
          - "approval-record"
          - "deployment-config"
        controls:
          - "bind-approval-to-rendered-digest"
          - "revalidate-before-execution"
        tests:
          - "config-mutation-invalidates-approval"
  residual_risks: []
  reviewers: []
```

For real updates, replace sample values with actual IDs, versions, owners, and references. Threat IDs should remain stable across revisions to preserve history.

## 16. Example: Updating the Threat Model After an Artifact Replacement Incident

Suppose an incident revealed that a package tag in the release registry pointed to a different digest after scanning. The pipeline deployed by tag and deployment records stored only package versions. The review confirmed that the scan report referenced the original digest, yet the deployment controller pulled the new digest. No evidence showed the new package had been scanned before deployment.

### Evidence and Conclusion Summary

- Scan report recorded digest A.
- Registry audit recorded tag updated to digest B.
- Deployment record captured only tag/version.
- Runtime inventory showed workloads received digest B.
- No approval record bound to digest B.
- Audits omitted principals and reasons for tag movements in some repositories.

Conclusions must distinguish confirmed facts from unknowns. For example, if registry audits lack principals for a timeframe, never conclude no human or job altered the tag. Expand investigation into identity logs, CI runs, and registry replication logs.

### Before-and-After Threat Model

| Component | Old Model | Finding | Update |
|---|---|---|---|
| Artifact identity | Package version/tag | Tags can change digests | Pin digests at scan, promotion, and deploy |
| Registry | Trusted artifact source | Writers can move tags | Immutable releases, writer scoping, and audits |
| Security gate | Scan passes for version | Scans did not lock digests | Gates compare subject digests |
| Approvals | Release name approved | Approvals unbound to exact artifacts | Approval payloads include digests |
| Deployment | Pulls tag | Runtime digests not saved | Deploy digests and record runtime |
| Detection | Monitors publishes | Tag movements lacked alerts | Alert on overwrites/tag movements |

### Action Items

1. Disable overwrites on release repositories or enforce immutable versions.
2. Update pipelines to scan and deploy by digest.
3. Require gates to verify scan report subjects match deployed digests.
4. Bind approvals to artifact digests and config digests.
5. Add audit fields for principal, action, resource, and before/after digests.
6. Scan runtime inventory to identify active running digests.
7. Add regression tests simulating post-scan tag movements.
8. Update threat models and release runbooks.

Every action requires an owner, due date, and acceptance evidence. Close actions only after tests verify behavior in a representative environment.

## 17. Measuring Post-Incident Effectiveness

### Measuring Detection and Response Capabilities

Metrics to track:

- Mean time to detect (MTTD).
- Mean time to contain (MTTC).
- Mean time to recover (MTTR).
- Time to identify affected artifacts/digests.
- Percentage of runs with complete provenance and deployment digests.
- Percentage of required gates with tested fault behavior.
- Count of trust boundaries lacking enforcement tests.
- Overdue action items.
- Expired waivers not yet revoked.
- Percentage of incident actions independently verified.
- Count of deployment paths inventoried and tested.

Metrics require definitions, data sources, owners, and review cadences. Never use closed action item count as the sole proxy for security posture.

### Measuring Control Effectiveness

New controls may be deployed yet fail to genuinely prevent scenarios. Monitor:

- Do negative tests actually get rejected?
- Do alerts reach the right owners within target SLAs?
- Are credentials revoked on time?
- Are revoked artifacts blocked across all deployment paths?
- Is evidence retrievable during investigations?
- Are policies enforced consistently across repositories and environments?

If tests run only in simple sandboxes, document limitations and plans for deeper verification.

### Re-evaluating Residual Risk

After completing actions:

- Update likelihood/impact based on new controls.
- Re-check related abuse cases.
- Assess new dependencies or side effects.
- Confirm risk owners accept any remaining residual risk.
- Set the next review date.
- Reopen threats if tests fail or architecture changes.

## 18. Governance and Triggers for Subsequent Reviews

### Ownership of Threat Model Sections

Ownership can be divided as follows:

| Section | Typical Owner |
|---|---|
| Source/workflow trust | Source platform owner |
| Runner isolation | CI platform owner |
| Identity/secrets | IAM/security owner |
| Dependency/artifact registries | Supply chain/platform owner |
| Signing/provenance | Build security owner |
| Security gates/scanners | Product security owner |
| Approvals/deployments | Release/platform owner |
| Incident timeline/evidence | Incident commander/response lead |
| Threat model integration | Security architect/service owner |

One individual may hold multiple roles in smaller organizations, provided responsibilities are clearly assigned.

### Mandatory Update Triggers

Review the threat model whenever:

- A pipeline-related incident or near miss occurs.
- Runners, registries, identity providers, or signing services change.
- Reusable workflows/actions or external build services are added.
- Trust tiers, caches, workspaces, or artifact promotions change.
- New deployment paths or cloud accounts open.
- Approval, waiver, or break-glass processes change.
- New vulnerabilities alter threat assumptions.
- Control tests fail or audits uncover bypasses.
- Risk acceptances expire.

Do not wait for scheduled periodic reviews if an incident proved the current model flawed.

## 19. Post-Incident Lessons Learned and Threat Model Update Checklist

- [ ] Incident scope, ID, and review questions are defined.
- [ ] Evidence is preserved with source, timestamps, and integrity.
- [ ] Timelines are normalized to UTC and correlated by run/request/resource IDs.
- [ ] Confirmed facts are separated from hypotheses and unknowns.
- [ ] Source, workflows, runners, caches, identities, registries, and deployments are reviewed.
- [ ] Artifact digests and downstream consumers are identified.
- [ ] Root causes, contributing factors, and prevention/detection/response gaps are distinguished.
- [ ] Trust boundaries and data flows are updated to reflect the real system.
- [ ] Assets, actors, abuse cases, and STRIDE threats are added/modified as needed.
- [ ] Control gaps are linked to mitigations and repeatable tests.
- [ ] Policies, gates, telemetry, and runbooks are updated with versioning.
- [ ] Action items have owners, due dates, priorities, and acceptance evidence.
- [ ] Risk acceptances have owners, expiries, and compensating controls.
- [ ] Threat model updates have reviewers and incident/change references.
- [ ] Negative tests confirm controls block unintended behavior.
- [ ] Exercises validate containment/recovery procedures.
- [ ] Audits demonstrate controls operated in representative environments.
- [ ] Residual risks and subsequent review triggers are documented.

Post-incident learning only creates value when it changes how an organization understands and protects its pipelines. Evidence reconstructs what happened; root-cause analysis pinpoints failed assumptions or controls; updated threat models translate findings into explicit assets, trust boundaries, abuse cases, and risks; and action items paired with tests prove remediations actually work. When PIRs link directly to versioned policies, workflows, deployment records, and threat models, organizations convert every incident into measurable improvements across the software supply chain.
