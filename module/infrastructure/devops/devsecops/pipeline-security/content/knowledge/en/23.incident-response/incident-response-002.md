# Assigning an Incident Coordinator and Defining Initial Impact Scope

In module `DEVSECOPS_PIPELINE_SECURITY`, an incident can originate from a pull request, workflow, runner, dependency, registry, signing identity, or deployment credential. Because these components are interconnected, a minor indicator can affect multiple repositories, artifacts, and environments. When an alert fires, the team must quickly establish who is coordinating, who holds technical responsibility, and which scope is at risk so response efforts neither fragment nor miss propagation paths.

Coordinating an incident does not mean one person makes every technical decision alone. The incident commander maintains the overall picture, assigns owners, manages priorities, and coordinates decisions. Domain specialists verify evidence and propose mitigations. The initial scope must be explicitly documented by repository, workflow, identity, runner, registry, artifact digest, service, and environment, while distinguishing confirmed facts, suspected items, and unknowns.

## 1. Objectives of the Initial Coordination Phase

The initial phase of incident response aims to form a response team with clear accountability and establish a sufficiently reliable impact scope for containment. It is not necessary to know the entire root cause before assigning roles; what is needed is knowing who is coordinating, who has authority to execute emergency actions, and what information is still missing.

Primary objectives:

- Confirm whether the signal represents a potential security incident or an incident affecting pipeline integrity.
- Designate an incident commander and a deputy if the primary coordinator is unavailable.
- Identify the technical lead and owners for the relevant CI/CD layers.
- Open a single incident record as the shared source of truth.
- Record timestamp, detection source, symptoms, confidence level, and affected systems.
- Define the initial scope: repositories, workflows, runners, credentials, packages, artifacts, signers, environments, and services.
- Identify immediate containment actions needed and who has authority to perform them.
- Preserve critical logs/evidence while limiting damage.
- Establish communication channels, update cadence, and escalation rules.

An incident can be well coordinated even when many details remain unclear. What matters is that every assumption is flagged, assigned an owner for verification, and never presented as proven fact.

## 2. When to Open an Incident and Designate a Coordinator

Not every scanner alert or build failure requires activating the full incident process. However, whenever indicators suggest impact to integrity, credentials, or deployment privileges, a clear coordinator is needed to evaluate and decide next steps.

Potential trigger signals:

- A workflow runs from an unexpected event, ref, repository, or actor.
- A pull request or untrusted input may have accessed secrets, tokens, or privileged runners.
- A runner exhibits anomalous processes, files, network activity, or configuration changes.
- An OIDC role, service account, or cloud principal is used from a workflow/ref outside policy.
- A signing key, certificate, registry token, or deployment credential shows signs of exposure.
- Artifact digests, package checksums, provenance, or signatures do not match.
- A package registry shows unusual pushes, overwrites, deletions, or tag movements.
- Security gates were bypassed, reports tampered with, or check results do not bind to the right artifact.
- A deployment occurs without a valid release record, approval, or source revision.
- Multiple repositories/services detect the same suspicious dependency, action, or runner image.

If it is unclear whether an event is an incident or a misconfiguration, an incident can be opened at the triage level to assign someone to verify. When evidence demonstrates normal activity with no security impact, the incident can be closed per procedure with documented rationale. Coordination should not be delayed merely because root cause cannot yet be concluded.

## 3. Designating the Incident Commander

The incident commander (IC) is responsible for overall coordination. The IC does not necessarily have to be the deepest expert on the CI platform or cloud IAM; the core role is keeping everyone aligned on a single objective, making risk-based decisions, and ensuring actions have owners.

IC responsibilities:

- Confirm the incident is opened and set the initial priority.
- Designate the technical lead and system-level owners.
- Define immediate investigation scope and key questions to answer.
- Coordinate containment, freeze, credential revocation, or quarantine decisions within authority.
- Resolve competing priorities between evidence preservation, service continuity, and damage prevention.
- Ensure decisions, assumptions, and scope changes are logged in the incident record.
- Establish update cadence, escalation, and shift handoffs.
- Designate who approves reopening releases/deployments once recovery criteria are met.

The IC must have the ability to engage the right owners and invoke emergency procedures. If the IC lacks authority to perform an action, they must know who holds that authority and how to reach them. Never let an incident depend on a single individual; always designate a deputy or escalation contact.

The IC should not manually edit workflows, alter IAM policies, or delete runners without appropriate expertise and authority. Those operations are performed by technical owners in accordance with agreed decisions and scope.

## 4. Role Assignment in the Response Team

A pipeline incident typically spans multiple teams. Early role assignment prevents two people from modifying the same system simultaneously or leaving a critical layer without an owner.

| Role | Primary Responsibility | Example Evidence/Outputs |
|---|---|---|
| Incident Commander | Coordination, prioritization, decision approval within authority | Incident timeline, decisions, scope, and status |
| Technical Lead | Connects technical analysis and proposes containment | Root-cause hypotheses, dependency map, verification plan |
| CI/CD Platform Owner | Workflows, runners, actions, queues, and CI settings | Run/job IDs, workflow revisions, runner inventory |
| Identity/IAM Owner | OIDC, tokens, secrets, IAM/RBAC, and sessions | Principals, claims, role/session audits, revocation status |
| Source/Repository Owner | Branches/tags, reviews, CODEOWNERS, and source history | Commit SHAs, PRs, branch rules, workflow changes |
| Registry/Artifact Owner | Package registries, artifact stores, digests, and tags | Push/pull audits, digests, quarantine status |
| Signing/Provenance Owner | Signing services, certificates, keys, and attestations | Signer identities, key IDs, provenance verification |
| Service/Environment Owner | Staging/production, deployments, and health | Deployment revisions, resource IDs, service impact |
| Security Analyst | Alert triage, threat hypotheses, and evidence | Findings, timelines, severity, relevant IOCs/context |
| Scribe/Communications Lead | Documentation, status updates, and approved notifications | Decision log, updates, stakeholder list |

In small incidents, one person may hold multiple roles, provided the dual-hatted roles are explicitly recorded. Do not allow the same individual to both request a privileged change and self-approve a production exception if policy requires separation of duties.

## 5. Defining Decision Authority and Escalation

Clarify early who is authorized to execute high-impact actions. An incident commander may coordinate a freeze, while revoking a cloud role, quarantining a package, or halting a production service may require different owners.

| Decision/Action | Proposer | Appropriate Executor/Approver |
|---|---|---|
| Open incident and set initial severity | Discoverer/IC | IC per procedure |
| Pause release queue | IC/Technical Lead | CI/CD Platform Owner or authorized principal |
| Revoke/rotate credentials | Security/IAM Owner | Identity/IAM Owner per emergency procedure |
| Drain or quarantine runner | Technical Lead/CI Owner | CI/CD Platform Owner |
| Quarantine artifact/digest | Security/Registry Owner | Registry/Artifact Owner |
| Disable signer/key | Security/Signing Owner | Signing service/key custodian |
| Halt production rollout | IC/Service Owner | Environment/Service Owner per change authority |
| Rollback or forward fix | Technical Lead/Service Owner | Service Owner and operations approver |
| Lift freeze | Proposed by IC/Technical Lead | Independent principal/approver per release policy |

Specific roles vary by organization. What is essential is maintaining an up-to-date escalation table containing primary contacts, deputies, communication channels, on-call hours, and emergency authorities. Never leave the incident team searching for an approver while an urgent action is waiting.

## 6. Creating a Single Incident Record as the Source of Truth

As soon as an incident is opened, create a single record with an ID, owner, and status. Chat rooms support rapid discussion, but they should not be the sole place storing decisions or evidence.

The incident record should include:

- Incident ID, short title, status, and initial severity.
- Detection time, suspected start time, and incident open time.
- Discoverer, incident commander, technical lead, and owners.
- Description of symptoms, alert source, and links to raw evidence.
- Known repositories, workflows, run/job IDs, runners, principals, artifact digests, and environments.
- Confirmed facts, active hypotheses being tested, and unknown information.
- Actions taken, executor, timestamp, and outcome.
- Containment/freeze decisions, scope, and rationale.
- Open questions, verification owners, and deadlines.
- Stakeholders requiring notification and notification status.
- Update history and handoffs.

Never record plaintext tokens, private keys, passwords, or secrets in the incident record. Use references to a secret manager, key IDs, session IDs, or controlled logs. Restrict read access to the record based on sensitivity; avoid posting unverified investigation details in public channels.

## 7. Defining Initial Impact Scope Across the CI/CD Chain

Pipeline security must examine the entire path from source to deployment. One compromised component can alter the trustworthiness of downstream components.

Layers to inspect:

| Layer | Initial Questions | Example Identifiers to Collect |
|---|---|---|
| Source repository | Which repository/branch/tag is involved? Are there unfamiliar commits or PRs? | Repository ID, commit SHA, PR, ref, actor |
| Workflow definition | Which workflow/action/reusable workflow ran? Did permissions/triggers change? | Workflow path, revision, event, run ID |
| Build dependency | Which packages, base images, or toolchains were downloaded? | Lockfile digest, PURL, registry, image digest |
| Runner | Which runner executed it? Is it shared with other jobs? | Runner ID, group, image version/digest, job ID |
| Identity/secret | Which tokens, OIDC roles, keys, or secrets could be accessed? | Principal, issuer/audience/subject, role/session/key ID |
| Artifact store | Which artifacts/packages were produced or downloaded? | Digest, package version, registry URI, tag |
| Signing/provenance | Which artifacts were signed? Which signer was used? | Signer identity, certificate/key ID, attestation reference |
| Deployment | Which services/environments received the artifact? | Cluster/account, namespace, resource ID, deployed digest |
| Observability | Which logs/audits confirm the activity? | Audit event ID, timestamp, trace/deployment ID |

Do not look solely at the component that triggered the alert. For example, a runner alert may relate to a token the runner used to push a package; that package may have been pulled and deployed by other services. Initial scope must follow potential dependency and access relationships.

## 8. Building a Blast Radius Map

The blast radius is the set of systems, data, identities, and environments that could be affected if the incident hypothesis holds true. Early on, the map may be incomplete; record the confidence level for each link.

One approach to building the map:

1. Identify the entry point or signaling component.
2. Identify principals, tokens, roles, or runners that component could use.
3. List accessible repositories, registries, cloud accounts, clusters, and service principals.
4. Find artifacts/packages created, signed, published, or downloaded during the relevant window.
5. Identify downstream workflows and services that consumed those artifacts.
6. Identify environments that deployed the associated digests.
7. Identify shared components such as reusable workflows, runner images, caches, signers, or registry namespaces.
8. Mark each link as confirmed, suspected, or unknown.

For example, if a shared reusable workflow is found to have a suspicious revision, the scope is not limited to the repository hosting that workflow. You must find every repository calling it, the refs/SHAs invoked, permissions and secrets passed, artifacts generated, and consuming environments.

Do not expand scope based on unsupported speculation. Document why a system is included in scope, what evidence supports it, and who will verify it. As new information emerges, update the map and notify affected owners.

## 9. Defining the Timeframe and Initial Timeline

Timing helps identify which artifacts, sessions, and deployments may be involved. Do not rely solely on the alert timestamp; anomalous activity may have started earlier.

Collect:

- Last known normal activity timestamp.
- First timestamp showing anomalous indicators.
- Workflow/job start and completion times.
- Credential issuance, usage, rotation, or revocation times.
- Artifact creation, push, signing, download, and deployment times.
- Tag/branch/policy/runner configuration change times.
- Alert creation, receipt, and triage times.
- Containment activation and confirmation times.

Normalize timestamps to UTC or explicitly record timezone/offset. Retain original timestamps from log sources and record the source of each event. Clocks across runners, CI platforms, registries, and cloud environments can skew; do not assume ordering solely from unsynchronized logs.

The initial timeline should separate confirmed events from estimated milestones. If a log lacks a reliable timestamp, note the uncertainty. Do not alter raw logs; store notes or inferences separately in the incident record.

## 10. Initial Severity Classification

Severity must reflect potential impact, signal confidence, and scope. A pipeline failure in a test environment may be lower severity than signs of a compromised production signer, even if both cause a workflow to fail.

Assessment factors:

- **Integrity:** Could source, workflows, dependencies, artifacts, or provenance have been altered?
- **Credential exposure:** Could secrets, signing keys, OIDC roles, or deploy tokens have been accessed?
- **Privilege:** Does the principal have permissions to write source, publish packages, sign artifacts, or deploy to production?
- **Reachability:** Could affected code/credentials impact other systems?
- **Production impact:** Are production services, data, or users impacted?
- **Scope:** A single job, one repository, multiple repositories, or shared trust infrastructure?
- **Persistence:** Could runners, tokens, webhooks, actions, or policies maintain ongoing access?
- **Evidence confidence:** Confirmed by logs/audits or only an unverified heuristic/alert?
- **Containment status:** Is risky activity ongoing or already blocked?

| Illustrative Level | Indicators | Initial Response |
|---|---|---|
| Critical | Production signer/identity abused; malicious artifact may be deployed; shared trust root compromised | Activate high-severity incident, freeze affected scope, immediate escalation |
| High | Credentials with publish/deploy rights exposed; privileged runner suspected compromised; workflow may bypass gates | Coordinate security/platform/IAM owners, high-priority containment |
| Medium | Single repository or job misconfigured with no observed credential/production impact | Owner-assigned triage, restrict permissions, and verify scope |
| Low | Unconfirmed alert, scan/build error without signs of compromise | Controlled investigation, document, and close if verified false positive |

These are illustrative examples to align discussion, not a mandatory severity policy. Organizations must define their own criteria and SLAs. Severity can be escalated or downgraded as new evidence emerges; document the reason for any change.

## 11. Distinguishing Confirmed, Suspected, and Unknown

A common mistake is turning initial hypotheses into facts in notifications or decisions. Explicitly recording information status prevents responders from applying overly broad containment or overlooking unverified risks.

| Information Status | Meaning | How to Record |
|---|---|---|
| Confirmed | Supported by credible logs/evidence | Record source, timestamp, object ID, and verifier |
| Suspected | Reasonable indicators exist but evidence is inconclusive | Record hypothesis, basis, and next verification step |
| Unknown | No data available or source inaccessible | Document the gap, owner, and verification deadline |
| Ruled out | Investigated and excluded with justification | Record verification method and source, not merely "nothing seen" |

Example: "Production token exposed" is a strong conclusion. If all that is currently observed is a job with `id-token: write`, record "workflow has permission to request an OIDC token; not yet confirmed whether a token was exchanged for a production role." Next, the IAM owner checks STS/cloud audits and OIDC trust logs.

Do not treat the absence of logs as proof that activity did not happen if retention, logging, or permissions have gaps. Explicitly document which data sources are unavailable.

## 12. Identifying Necessary Containment During Investigation

Initial containment aims to stop ongoing risky activity without destroying evidence or causing unnecessary disruption. The IC coordinates; technical owners evaluate and execute appropriate actions.

Questions before containment:

- Which activities must be blocked immediately: new releases, pending jobs, deployments, credentials, signers, or runners?
- Could the action destroy logs or snapshots needed for investigation?
- Can containment be scoped by digest, repository, environment, or principal instead of halting everything?
- Who has authority to execute and who verifies the result?
- Will the action impact running production services?
- If the operation fails or the control plane is unresponsive, what is the fallback plan?

Scope-based measure examples:

- Suspicious release queue: pause publishing/promotion for the affected workflow or repository.
- Suspected exposed credentials: halt issuance of new sessions and revoke/rotate per IAM procedure.
- Suspected compromised runner: drain from the pool, block new job assignments, and isolate per runbook.
- Suspicious artifact: quarantine by digest and block downstream promotion.
- Suspected abused signer identity: suspend signing requests from that identity and review related signatures.
- Anomalous deployment: pause rollout or block new deployments in the affected environment; assess resource state.

Do not automatically roll back or stop production workloads just because a pipeline alert fired. That is a separate operational decision requiring the service owner to evaluate data/schema state, health, and user impact.

## 13. Preserving Evidence and Avoiding Disturbing the Scene

While determining scope, avoid actions that overwrite or delete evidence. However, containment may take precedence if dangerous activity is ongoing. Document trade-offs and decision makers.

Evidence to consider:

- CI workflow/run/job logs and event payloads.
- Git commits, PR metadata, branch/tag changes, and workflow diffs.
- Runner agent logs, instance metadata, process/service inventories, and workspace/cache references.
- Safely recorded OIDC token claims, role session IDs, and cloud audit events.
- Secret manager access logs, key usage, and revocation events.
- Registry push/pull/delete/tag movement events and artifact digests.
- Signing service requests, certificate/key IDs, transparency records, and attestations.
- Deployment controller, Kubernetes API audit, cloud control plane, and runtime status.
- Security scan reports, policy results, database versions, and approval records.

Do not copy plaintext secrets/tokens into incident chats or reports. When preserving snapshots, logs, or disks, use restricted-access investigation storage and record checksums/chain of custody per procedure. Do not run additional scripts on a suspected compromised runner before assessing the impact on evidence.

## 14. Establishing Communication Channels and Update Cadence

An incident needs one primary coordination channel, one incident record, and a unified update format. Avoid multiple teams discussing separately and making conflicting decisions.

Initial communications should include:

- Incident ID and current severity.
- Incident commander, technical lead, and layer owners.
- Brief summary of the event and confirmed facts.
- Current scope and systems under inspection.
- Containment actions taken or awaiting approval.
- Critical unknowns and verification owners.
- Next update time and escalation conditions.

Update cadence depends on severity and pace of change. Severe incidents need more frequent updates, but avoid generating continuous reports with no new information. Each update should clearly highlight changes in scope, status, decisions, blockers, and the next checkpoint.

Only the communications lead or designated personnel should issue broad notifications. Do not publish names of suspected individuals, credential details, sensitive IOCs, or unverified conclusions in public channels. Stakeholder updates should state confirmed impact, affected services, active mitigations, and the next update time.

## 15. Handoffs Between Shifts and Specialist Teams

Incidents can span multiple shifts or require multiple teams. Handoffs must be detailed enough that incoming responders do not have to reconstruct the entire situation from chat logs.

A handoff must record:

- Incident ID, severity, and current status.
- Outgoing and incoming ICs/technical leads.
- Confirmed, suspected, and unknown scope.
- Timeline and latest events.
- Actions executed, outcomes, and state changes.
- Pending decisions, approvers, and deadlines.
- Evidence references, log locations, and access restrictions.
- Immediate risks to monitor.
- Next actions with specific owners.
- Escalation or re-containment triggers.

Both outgoing and incoming personnel should confirm shared understanding of severity, scope, and active decisions. If the incident commander changes, log the handover timestamp and who holds decision-making authority from that point forward.

## 16. Example Initial Impact Scope Record

The template below can be used to quickly record initial scope. This is an illustrative structure and should be adapted to your organization's incident management system.

```yaml
incident_id: INC-<ID>
title: Suspected CI/CD pipeline compromise
severity: high
status: triage
commander:
  primary: <INCIDENT_COMMANDER>
  deputy: <DEPUTY>
technical_lead: <TECHNICAL_LEAD>
detected_at: <RFC3339_TIMESTAMP>
scope:
  repositories:
    - id: <REPOSITORY_ID>
      confidence: suspected
  workflows:
    - path: .github/workflows/release.yml
      revision: <WORKFLOW_COMMIT_SHA>
      run_id: <CI_RUN_ID>
      confidence: confirmed
  identities:
    - principal: <PRINCIPAL_OR_ROLE_ID>
      confidence: unknown
  runners:
    - runner_id: <RUNNER_ID>
      confidence: suspected
  artifacts:
    - digest: sha256:<ARTIFACT_DIGEST>
      confidence: suspected
  environments:
    - name: production
      confidence: unknown
actions:
  - action: <CONTAINMENT_ACTION>
    owner: <ACTION_OWNER>
    status: pending
open_questions:
  - question: Was the production role assumed by this workflow?
    owner: <IAM_OWNER>
    due: <RFC3339_TIMESTAMP>
```

Values in angle brackets are placeholders. Never record tokens, private keys, or secrets. Statuses `confirmed`, `suspected`, and `unknown` must link to corresponding evidence or verification questions. Do not use this sample YAML as an authorization source; it is strictly a coordination record.

## 17. Example First-Hour Assignment Matrix

The matrix below helps the IC assign parallel workstreams while maintaining a single coordination source.

| Workstream | First Questions | Owner | Expected Output |
|---|---|---|---|
| CI/workflow | Which run, event, and workflow revision? | CI/CD Platform Owner | Run/job IDs, workflow diff, queue status |
| Source | Which commit/PR/ref has suspicious changes? | Repository Owner | Commit SHA, PR, branch/tag protection state |
| Identity | Which principals/tokens/sessions were issued and used? | IAM Owner | Claims, role sessions, audits, and revocation options |
| Runner | Which runner executed the job and did it pick up others? | Runner Owner | Runner ID, image, process/logs, and isolation status |
| Artifact/registry | Which digests/packages were pushed or downloaded? | Registry Owner | Digests, tag history, access logs, and quarantine status |
| Signing | Which artifacts were signed by which identity? | Signing Owner | Signer/key ID, signature/attestation references |
| Deployment | Which services/environments received the artifact? | Service Owner | Deployed digests, resource state, and impact |
| Coordination | Scope, severity, updates, and decisions? | Incident Commander/Scribe | Incident record and next checkpoint |

The IC does not need to wait for every workstream to finish before making containment decisions if there is an ongoing threat. However, you must clearly record which information is still based on hypothesis and who owns verification.

## 18. Common Coordination Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Failing to designate an IC | Fragmented decisions or no one accountable | Designate an IC and deputy as soon as the incident opens |
| IC doing everything personally | Lack of specialist depth, delayed containment and audit | Delegate workstreams across CI, IAM, runner, registry, signer, service |
| Scoping only to the initial alert | Misses downstream artifacts or shared identities | Build a dependency/blast-radius map from source to deployment |
| Mixing confirmed with suspected | Decisions based on false assumptions | Tag each claim with confidence level and evidence reference |
| Undefined approval authority | Delayed revocations/freezes or unauthorized actions | Use a defined escalation matrix and emergency authority |
| Discussing across unsynchronized channels | Conflicting decisions, lost timeline | Maintain one incident record and one primary coordination channel |
| Omitting timestamps/sources | Hard to reconstruct event sequence | Store source, timezone, and original timestamp |
| Deleting runners/logs too early | Loss of evidence or inability to bound scope | Preserve evidence when safe; log rationale if containment takes priority |
| Reflexively halting all production | Causes out-of-scope outage | Scope containment by resource, identity, digest, and environment |
| No deputy/handoff | Incident stalls when an owner is absent | Define backups and a handoff template |
| Communicating unverified conclusions | Causes confusion and reputational harm | Release only confirmed information; explicitly state unknowns |

## 19. Assignment and Initial Scope Checklist

- [ ] Incident opening signals/criteria are recorded.
- [ ] Incident commander and deputy are designated and can reach relevant owners.
- [ ] Technical lead and workstream owners are assigned.
- [ ] Incident ID and shared record are created; contains no plaintext secrets.
- [ ] Initial severity has documented rationale and can be adjusted as new evidence arrives.
- [ ] Alert source, timestamp, event, run/job ID, and workflow revision are saved.
- [ ] Involved repositories, branches/tags, actions/reusable workflows, and commits are identified.
- [ ] Runners, runner groups/images, principals, OIDC claims, tokens/keys/sessions are listed.
- [ ] Registries, packages, artifact digests, signers, and provenance references are checked.
- [ ] Services, environments, deployment revisions, and downstream consumers are identified.
- [ ] Blast radius is classified as confirmed/suspected/unknown with verification owners.
- [ ] Required containment specifies scope, executor, approver, and verification method.
- [ ] Critical evidence is preserved or inability to preserve is documented with rationale.
- [ ] Coordination channel, communications lead, update cadence, and escalation are established.
- [ ] Handoffs clearly state status, decisions, unknowns, and next actions.

## 20. After Establishing the Initial Scope

The initial scope is a structured hypothesis, not a final conclusion. As workstreams return findings, the IC must update scope, severity, and containment. New links may expand the scope to additional repositories, identities, or environments; exclusionary evidence may narrow the scope.

Typical next steps include:

- Verifying actual access paths and effective permissions of principals/runners/workflows.
- Identifying artifacts, packages, and digests produced or consumed during the risk window.
- Evaluating whether credentials/sessions, signers, and trust policies require revocation or rotation.
- Deciding on freezes, quarantines, runner isolation, or deployment pauses according to scope.
- Preserving evidence and building a detailed timeline.
- Planning eradication/recovery with owners, completion criteria, and approvers.
- Updating stakeholders on confirmed impact and next review time.

Do not leave an incident in triage indefinitely. Every open question must have an owner and a review milestone. If data is missing because logging was disabled or retention was insufficient, record this as a control gap to address post-incident.

Effective coordination moves a team from fragmented alerts to an accountable, actionable picture. Designate one incident commander, assign owners across each layer of the CI/CD chain, document confirmed facts separately, and map the blast radius from source to deployment. Once scope, decision authority, evidence handling, and communication cadence are clear, the team can contain accurately, minimize unintended disruption, and continue investigating without losing critical traces.
