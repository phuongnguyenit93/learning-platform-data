# Detecting Workarounds After Hard-to-Use Measures Are Introduced

A security measure can be technically sound yet still increase risk if users cannot complete their work through supported paths. When security gates are slow, approval requirements are unclear, runners lack tools, credentials expire constantly, or exception processes take days, development teams may look for ways to work outside the standard flow. They may use personal access tokens, download artifacts locally and upload them manually, run builds on laptops, skip scanners, switch to alternative registries, or create unmonitored private workflows. These actions usually stem from the need to get work done, yet they create blind spots in identity, artifact provenance, secrets, and auditing.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, workarounds must be treated as signals that control design and operational experience are misaligned. The goal is not merely catching rule-breakers. Detect off-path behavior, evaluate friction root causes, measure resulting risk, and improve workflows so the secure path is also the easy path. Detection must rely on telemetry, trends, and context; never infer malicious intent from a single manual action.

## 1. What Is a Workaround in a CI/CD Pipeline?

A workaround is an action or flow created to evade, substitute, or neutralize a designed control. Workarounds can be intentional, temporary, or arise from helper tooling that teams do not realize crosses a trust boundary.

Common examples:

- Using personal access tokens or personal credentials because workload identity/OIDC is hard to configure.
- Copying artifacts via workstations, file shares, or personal storage because pipeline handoffs are unstable.
- Running builds on laptops or self-managed runners because standard runners queue too long.
- Disabling security gates, adding `continue-on-error`, or dropping required checks to meet release deadlines.
- Using alternative registries, package mirrors, or image tags because the standard registry is blocked or slow.
- Creating private pipelines to bypass reusable workflows or mandatory approvals.
- Putting secrets into plain variables, `.env` files, caches, or scripts to avoid permission workflows.
- Using shared accounts so multiple people can deploy when approval workflows are cumbersome.
- Running scanners outside the pipeline and uploading only final results, breaking links to commit/digest.
- Using `latest` tags or pulling artifacts from the latest run because exact handoff mechanisms are awkward.

Not every off-path action is a dangerous workaround. A manual step may be an approved break-glass control. Distinguish governed exception processes from ownerless, evidence-free, or out-of-policy actions.

## 2. Why Hard-to-Use Controls Create Risk

When the standard path takes too long or fails to solve real needs, users optimize for completing immediate work. Without an equally safe alternative, they build solutions with fewer controls.

Common friction sources:

- **Wait times:** runners, scanners, approvals, or access requests are slow with no clear SLA.
- **Lack of self-service:** developers must ask admins for routine read access or scanner project setup.
- **Confusing errors:** gates fail without pointing to findings, owners, fix guidance, or how to request review.
- **Inconsistent rules:** different repositories enforce conflicting policies or templates for the same workload type.
- **Missing documentation:** users do not know how to configure OIDC, caches, artifact handoffs, or exceptions.
- **Poor integration:** scanners lack language/framework support, registries are incompatible, or output fails to reach tickets/PRs.
- **Overly broad requirements:** gates block on legacy findings, test environments, or changes lacking a viable handling path.
- **Unpredictable approvals:** unclear who approves, what evidence is required, and how long it takes.
- **No recovery path:** tokens/runners get revoked without guidance on replacements or rollback.

When these issues repeat, workarounds can become the “de facto process” despite having no documentation or accountable owner. Therefore, bypass counts and off-path behavior must be analyzed alongside latency, failure rates, and user feedback.

## 3. Define the Standard Flow and Monitored Boundaries

Workarounds cannot be detected without knowing what the approved process looks like. Map the standard flow from source to deploy:

1. Source is fetched from a verified repository, branch/ref, and commit.
2. Workflows are reviewed, pin dependencies/actions, and run on appropriate runners.
3. Jobs receive least-privilege identities/secrets matching scope.
4. Builds produce artifacts with digests, SBOMs, and provenance.
5. Scanners and security gates evaluate the exact commit or digest.
6. Artifacts are stored in approved registries/repositories.
7. Promotion/deployment uses immutable digests and environment-specific approvals.
8. Audit records link source, workflow run, artifact, identity, and deployment.

For each step, specify allowed systems, identities, permissions, artifact locations, events, and owners. The standard flow must also cover error handling, retries, and exceptions; otherwise users must improvise when normal paths fail.

## 4. Build a Catalog of Workaround Signals

Combine technical signals with operational friction signals. A single event may be benign; a recurring chain of events or activity on sensitive assets can indicate control evasion.

| Signal group | Observed examples | Risk to evaluate |
|---|---|---|
| Gate bypass | Required checks disabled, skipped, or overridden frequently | Artifacts advance lacking controls |
| Off-standard credentials | Personal tokens, long-lived keys, or user credentials appear in jobs | Loss of workload traceability and privilege creep |
| Off-path runners | Personal runners, unknown pools, or builds outside CI | Loss of execution environment control |
| Manual artifact movement | Uploads/downloads via file shares or unapproved storage | Loss of provenance and digest continuity |
| Alternative registries/dependencies | Pulls/pushes to endpoints outside allowlists | Package substitution or incomplete scanning |
| Private workflows | New pipelines skipping approved reusable workflows/templates | Policy drift and missing audits |
| Unusual secret handling | Secrets appearing in logs, files, or caches | Credential leakage |
| Approval exceptions | Repeated bypasses/exceptions on the same step | Misaligned policy or insufficient handling capacity |
| Unmatched build/release | Deployed digest lacks a valid producer run | Broken source-to-deploy trace |
| User friction | High wait times, reopened tickets, repeated help requests | Root causes driving workarounds |

Tailor the catalog to your actual CI platform, registry, identity provider, and deployment methods. Avoid collecting unnecessary personal data; focus on workloads, repositories, workflows, credential references, and technical events.

## 5. Monitor Signs of Security Gate Bypass

Bypassed gates leave traces in configurations, events, or job states. Monitor:

- Changes to required status checks, branch protection, or environment protection.
- Scan jobs deleted, renamed, or having dependencies/conditions altered so they do not run.
- `continue-on-error`, `allow_failure`, skip flags, or overrides added to workflows.
- Mass finding suppressions or sudden baseline jumps right before releases.
- Releases created when scanners time out, reports are missing, or status is incomplete.
- Users requesting bypasses for the same rule across multiple releases.
- Manual workflows running publish/deploy without a matching decision record.

Correlate events with the commit modifying the workflow, reviewer, run ID/attempt, and artifact digest. Even an approved change must be assessed for impact; approval alone does not prove the new gate is equivalent to the old gate.

## 6. Detect Credentials and Secrets Used Outside Design

Personal credentials or long-lived tokens frequently appear when workload identity is hard to use or needed permissions are not granted promptly. This signals a need to review both behavior and provisioning experience.

Indicators:

- User tokens used from runners or service accounts instead of workload identities.
- One credential appearing across multiple unrelated repositories/jobs.
- Tokens holding broader scope than actual actions, e.g., admin tokens used only to fetch packages.
- Secret manager audits showing secrets read by new workflows/jobs.
- Credentials used outside run windows or from IPs/agents differing from assigned runners.
- Secrets copied into variables, `.env` files, caches, artifacts, or command lines.
- Shared accounts used to deploy instead of individual identity-bound approvals.

Never log raw secret values in alerts. Store only credential type, principal ID, redacted secret reference, scope, usage source, and request ID. If credential exposure is suspected, trigger revoke/rotate workflows and investigate resources accessible to that credential.

## 7. Detect Artifacts Moving Through Uncontrolled Channels

When official handoffs are slow or flaky, teams may transfer artifacts manually. This path easily breaks links between source, producer run, digest, and deployment.

Monitor:

- Artifacts/packages uploaded to storage or registries outside the allowlist.
- Build files sent through file shares, personal object storage, or out-of-band devices.
- Deployments using digests with no corresponding producer run/attestation.
- Same version label carrying changing digests across environments.
- Artifacts built outside managed runners or lacking SBOMs/provenance.
- Workstations or user identities performing direct publishes.
- Registry tags moved or artifacts overwritten after gates passed.

Do not merely block unknown endpoints. Improve the speed, reliability, and traceability of standard registries; provide digest-preserving promotion across staging/production and clear notices before artifact retention expires.

## 8. Detect Off-Path Runners and Builds

Standard runners may lack capacity or required toolchains, prompting teams to stand up their own runners or build on personal machines. Those environments may lack patches, network policies, and hold long-lived credentials.

Telemetry should include:

- Runner ID, pool, image digest, OS/architecture, and owner.
- Assigned job/run ID and workflow revision.
- Provision, registration, de-registration, and cleanup timestamps.
- Out-of-process image/toolchain changes.
- Connections to registries, package mirrors, and cloud APIs.
- Caches/workspaces persisting after jobs finish.
- Build/deploy events lacking a managed runner identity.

If special workloads require self-hosted runners, provide managed pools with pinned images, isolation, egress controls, and clear lifecycles. Do not force users to choose between waiting indefinitely on runners and building on personal laptops.

## 9. Detect Custom Workflows or Integrations

Custom workflows can meet legitimate needs, yet can also evade standard templates, scans, or approvals.

Signals to inspect:

- Repositories creating new publish/deploy workflows without approved templates.
- Workflows calling actions/reusable workflows from mutable branches or tags.
- Default permissions expanded or jobs receiving secrets outside the contract.
- New pipelines using different runner pools or registries.
- Workflow files modified right before release without matching review.
- New integrations/webhooks authorized to trigger privileged workflows.
- Teams maintaining separate custom release scripts instead of shared pipelines.

Distinguish controlled experimentation from release pipelines. Custom workflows may be permitted if they register an owner, declare a risk tier, inherit mandatory policies, and emit equivalent evidence.

## 10. Correlate Friction Signals with Off-Path Behavior

To find root causes, connect technical events with operational data. For example, gate bypasses rise after scanner P95 duration spikes; personal tokens appear after OIDC requests take days; manual artifact copies increase during registry outages.

Friction signals to measure:

- Runner wait times by pool and workload type.
- Scan durations and infrastructure timeout/failure rates.
- Approval/access request wait times and bounce-back rates.
- Rate of findings lacking owners or remediation guidance.
- Repeat support tickets for the same integration/template.
- Rate of workflows needing exceptions to complete releases.
- Retry, re-run, and pre-gate job cancellation rates.
- Developer satisfaction with release and self-service workflows.

When a friction signal spikes alongside bypasses, examine temporal relationships and affected repositories/workflows. Correlation does not prove causation; interview owners, review logs, and reproduce the workflow.

## 11. Normalize Events for Correlation

Detection systems must join events across CI, source control, identity, secret managers, runners, networks, registries, ticketing, and deployments.

Useful fields:

- UTC timestamp, event ID, source system, and correlation ID.
- Organization/project/repository ID and service owner.
- Workflow ID/revision, run ID/attempt, job/step ID, and trigger.
- Actor/workload identity, issuer/audience/subject, and permission scope.
- Runner ID/pool/image digest.
- Secret reference, credential type, and action (without secret values).
- Artifact ID/digest, registry location, and provenance reference.
- Gate/policy ID, decision, exception ID, and approver.
- Request/ticket ID, wait duration, and support status.
- Environment, deployment ID, and runtime digest.

Normalizing timestamps and identities enables detecting cross-system action sequences. Use stable IDs rather than mutable display names. Keep sensitive data in access-controlled evidence stores and include only necessary fields in alerts.

## 12. Create Detection Rules Based on Behavior Chains

Do not treat a single manual upload or single override as proof of policy violation. Combine multiple signals, asset sensitivity, and historical behavior to prioritize investigations.

Example notable chain:

1. Standard runner wait times spike sharply.
2. A repository begins running builds on an unregistered runner.
3. A personal user token is used to push an artifact.
4. The artifact appears in a registry outside the allowlist.
5. A production deploy pipeline uses that digest without provenance.

This chain carries higher risk than any individual event alone. Still, an authorized emergency release may exist; verify incident/change records and accountable owners before concluding.

### Conceptual Rule Example

```yaml
rule:
  id: ci-release-workaround-pattern
  description: Detect release artifacts produced outside the approved pipeline path
  match:
    all:
      - artifact.publish == true
      - target.environment in [staging, production]
    any:
      - producer.runner_managed == false
      - producer.identity_type == personal_token
      - artifact.provenance_verified == false
      - artifact.registry_in_allowlist == false
      - required_gate.overridden == true
  enrich:
    include_wait_metrics: true
    include_recent_exceptions: true
    include_service_owner: true
  severity: risk_based
  response: validate_context_and_preserve_evidence
```

This is illustrative logic, not a specific SIEM schema. Map fields from real telemetry sources, validate events, and test against historical data before enabling automated alerting.

## 13. Classify and Prioritize Investigations

Prioritize based on potential impact, signal confidence, and likelihood the workaround was used to release.

| Level | Examples | Initial action |
|---|---|---|
| Critical | Production artifact without provenance; secret/signing key used from unknown runner; out-of-approval deploy | Trigger incident response, preserve evidence, restrict identity, and assess artifact/runtime |
| High | Personal token writing to registry, repeated gate overrides, unmanaged runner handling releases | Priority investigation, pause sensitive flows per policy, verify owner and credentials |
| Medium | Custom workflow skipping template, slow approvals/access requests, off-path registry used only in staging | Verify rationale, review privileges, and add to improvement backlog |
| Low/Informational | Runner experiment or manual step with ticket and clear bounds | Record, monitor trends, and improve guidance |

Do not assume off-standard behavior is malicious. Alerts must provide evidence, context, asset, owner, and verification questions. Repeated production behavior or broad credentials take higher priority than secret-free experiments.

## 14. Process for Investigating a Workaround

When a signal arrives:

1. Identify observed action, event ID, run ID/attempt, repository, and target.
2. Verify source identity, trigger, workflow revision, and actor/effective principal.
3. Locate corresponding security controls: gates, runners, credentials, registries, approvals, or provenance.
4. Identify the standard flow and which step was skipped/replaced.
5. Check change/incident/exception records to see if valid authorization existed.
6. Assess potentially affected artifact digests, secret accesses, permissions, and deployments.
7. Interview the owner on friction causes: latency, bugs, missing docs, permissions, or missing features.
8. If compromise is possible, contain per incident playbook without waiting for UX analysis to finish.
9. Record root cause, mitigation actions, and improvement owner.
10. Monitor whether workarounds decrease after improvements or merely shift to another method.

Do not delete suspicious workflows, runners, or artifacts before preserving needed evidence. If an active impactful action must be stopped, record the timestamp and scope of containment.

## 15. Improve Controls to Make the Secure Path Easy to Use

Detecting workarounds has value only when results drive fixing root causes. Good controls achieve security goals at reasonable usability cost.

Improvement approaches:

- **Paved road:** provide maintained build/scan/release templates with examples and secure defaults.
- **Self-service:** let owners create workload identities, scanner projects, registry namespaces, or access requests per policy without manual admin steps.
- **Fast feedback:** surface findings and gate failure reasons directly in pull requests with fix guidance and owners.
- **Predictable approval:** publish approvers, required evidence, SLAs, and request status.
- **Risk-based gate:** separate new/severe risks from known backlogs, test environments, and inapplicable findings.
- **Reliable runner:** scale capacity, support standard toolchains, and offer dedicated pools for special workloads.
- **Artifact continuity:** provide run-ID/digest handoffs, same-digest promotion, and appropriate retention.
- **Credential ergonomics:** make OIDC/workload identity templates easy to reuse, with short-lived tokens and clear scopes.
- **Exception workflow:** establish audited break-glass processes with target limits, expiries, and post-event reviews.
- **Documentation/support:** concise guides, troubleshooting, and owner-backed support channels.

Never resolve friction by turning off controls or widening privileges. Keep the security objective intact and change how it is achieved.

## 16. Design Controlled Exceptions

Off-path actions are sometimes necessary during incidents, emergency releases, or CI outages. Exceptions must be pre-designed, observable, and self-expiring.

An exception record should include:

- Requester, owner, and independent approver where required by policy.
- Rationale, incident/change ticket, and which standard step cannot be used.
- Specific action/target, repository, environment, and artifact digest.
- Granted credentials/capabilities, scope, and duration.
- Compensating controls such as manual review, independent scans, checksums, and extra logging.
- Start time, expiry, and early revocation conditions.
- Post-event reviewer and plan to return to the standard flow.

Do not use indefinite exceptions to mask a broken standard process. If the same exception recurs frequently, treat it as a platform improvement backlog item.

## 17. Measure Friction and Workaround Levels

No single metric captures control quality. Combine friction metrics, off-path behavior, security quality, and remediation outcomes.

| Category | Suggested metrics | Interpretation |
|---|---|---|
| Runner | Median/P95 queue time, timeout rate, retry rate | High wait times can drive off-path builds |
| Scanner/gate | Scan duration, failure rate, gate false-positive rate | Slow or confusing gates increase override requests |
| Approval | Median/P95 approval wait, requests returned for missing evidence | Unpredictable approvals incentivize finding out-of-band approvers |
| Identity | OIDC setup lead time, personal token count, long-lived credential count | Difficult workload identity setup drives personal credential usage |
| Artifact | Manual transfer count, external registry use, provenance coverage | Unstable handoffs break provenance chains |
| Bypass | Gate override rate, exception recurrence, skipped required checks | Measures control evasion and exception frequency |
| Adoption | Approved template adoption, managed runner usage, paved-road completion | Measures standard flow usage |
| Security outcome | Unverified deploy count, credential exposure, incidents from shadow paths | Measures actual risk impact |

Analyze by repository, service criticality, environment, and workflow type. Report denominators as well: relevant releases, runs, or requests. Rising bypass counts may reflect better telemetry; cross-check against coverage and verification levels.

## 18. Verify Whether Improvements Actually Reduce Workarounds

After changing runners, gates, or provisioning flows, track before and after over a representative window.

- Establish baselines: queue time, approval latency, override rate, token types, artifact paths, and exception recurrence.
- Select a pilot cohort with comparable repositories/services.
- Announce changes, owners, usage instructions, and feedback channels.
- Track adoption of new templates/runners/identities.
- Compare workaround rates against corresponding release/run counts.
- Verify control quality: scan coverage, provenance verification, least privilege, and audit completeness.
- Interview pilot teams on remaining rough edges and unsupported cases.
- Check whether off-path behavior truly dropped or merely shifted to another channel.
- Expand when outcomes are positive and maintain a rollback plan if controls weaken.

A successful improvement reduces friction while maintaining or raising evidence quality. If release times drop while unverified deployments without provenance rise, that is not a security improvement.

## 19. Example Detection and Improvement Flow

```mermaid
flowchart TD
    A[Collect CI, identity, runner, registry and support signals] --> B[Normalize by repository, run and artifact digest]
    B --> C[Detect behavior outside approved path]
    C --> D[Correlate with queue, scan and approval friction]
    D --> E{Authorized exception?}
    E -->|Yes| F[Verify scope, expiry and compensating controls]
    E -->|No or unclear| G[Assess artifact, credential and deployment risk]
    G --> H{Potential compromise or unsafe release?}
    H -->|Yes| I[Contain and preserve evidence]
    H -->|No| J[Interview owner and identify friction cause]
    F --> J
    I --> K[Remediate security exposure]
    J --> L[Improve paved road, self-service or feedback]
    K --> L
    L --> M[Measure adoption, bypass rate and control quality]
    M --> N[Review whether workaround behavior declined]
```

Example: many teams use personal tokens to publish images because OIDC trust setup requires admin requests per repository. The platform team spots personal tokens in registry audit logs, correlates them to workflows/runs, and measures identity provisioning lead time. They then build a reusable OIDC template with repository/workflow-scoped subject claims, configuration docs, and self-service onboarding. They track personal token counts, workload-identity publish rate, onboarding time, and provenance coverage. Old tokens are revoked after owners confirm migration and tests verify the old privileges no longer work.

## 20. Checklist for Detecting and Addressing Workarounds

- [ ] Standard flow from source to deploy is documented with identities, permissions, runners, artifacts, and owners.
- [ ] Inventories exist for approved gates, exceptions, runner pools, registries, and credentials.
- [ ] Changes to required checks, bypasses, suppressions, and continue-on-error are monitored.
- [ ] Personal tokens, long-lived credentials, and off-pattern secret accesses are monitored.
- [ ] Off-runner builds, custom workflows, and unmanaged runner images are monitored.
- [ ] Manual artifact transfers, off-allowlist registries, and provenance-less deploys are monitored.
- [ ] Queue times, scan latencies, approval waits, and support requests are collected to measure friction.
- [ ] Events are normalized and linked by repository, run/attempt, identity, and digest.
- [ ] Alerts contain context, owner, risk level, and verification steps; never speculate on intent.
- [ ] Exceptions record requester, approver, target, digest, mitigations, expiry, and review.
- [ ] Containment playbooks exist for suspicious credentials, runners, and artifacts.
- [ ] Paved roads, self-service, fast feedback, and runner capacity are improved based on root causes.
- [ ] Standard-flow adoption is measured alongside bypass rates and security evidence quality.
- [ ] Post-improvement checks verify workarounds declined rather than shifting to another channel.
- [ ] Legacy workflows/credentials/exceptions are removed once replacement paths are verified.

## 21. Records to Retain for Auditing

For each off-path action or improvement wave, retain:

1. **Behavior:** event ID, workaround type, timestamp, repository, workflow/run/attempt, and target.
2. **Identity/privileges:** initiator, workload identity, credential type/reference, scope, runner, and effective principal.
3. **Artifact:** artifact ID/digest, registry, producer run, provenance, SBOM, scan, and deployment digest.
4. **Controls:** gate/policy revision, required check status, override/exception ID, approver, and expiry.
5. **Friction context:** queue/scan/approval latency, integration errors, support tickets, and owner feedback.
6. **Assessment:** risk level, evidence, whether authorized, and triager.
7. **Response:** containment, revoke/rotate, quarantine, rollback, remediation, and accountable person.
8. **Improvement:** root cause, template/runner/identity/gate changes, owner, rollout, and rollback plan.
9. **Outcome:** adoption, bypass/exception rate, latency, provenance coverage, least-privilege compliance, and incident trends.
10. **Preservation:** log/report references, digests, access controls, retention, and relevant holds.

Re-examine when changing security gates, runner platforms, identity flows, registries, or approval workflows. Repeated workarounds are data about control design quality. Proper detection connects behavior to risk and friction causes; proper improvement makes the standard path easy, fast, and better evidenced while upholding least privilege and end-to-end traceability from source to deploy.
