# Writing an Evidence Report, Residual Access Analysis, and Improvement Plan

In **DEVSECOPS_PIPELINE_SECURITY**, securing CI/CD pipelines must be proven using auditable data. A workflow marked read-only, a runner labeled ephemeral, or a role described as least-privilege is insufficient to conclude a system is secure. You must verify effective permissions at control planes and target systems, check lingering tokens/sessions, confirm which artifact came from which source, and link those decisions to logs and approvals.

This hands-on lab guides you through synthesizing evidence after a pipeline assessment, uncovering residual permissions/access, evaluating risk, and creating an improvement plan with owners, deadlines, and verification criteria. The final product is a report suitable for security reviews, audits, release readiness gates, or post-incident improvement sessions.

Scope spans source repositories, workflow definitions, runners/executors, dependencies/toolchains, secrets and workload identities, caches, artifacts/provenance, security gates, registries, and deployment. The report must state which evidence was collected, which evidence is missing, which permissions remain active, and which actions must finish before the next release.

## 1. Expected Outcomes

After completing this lab, learners can:

1. Define assessment scope and pipeline trust boundaries.
2. Collect evidence from CI control planes, runners, IAM, secret managers, registries, and deployment targets.
3. Correlate source commit, workflow revision, run ID, runner identity, artifact digest, and deployment event.
4. Distinguish declared configurations from effective permissions and residual access.
5. Detect obsolete credentials, tokens, sessions, roles, app installations, runner registrations, and integrations.
6. Rate risk across exposure, privilege, blast radius, and exploitability.
7. Write actionable findings with clear evidence, impact, root cause, and remediation.
8. Build an improvement plan with priorities, owners, deadlines, dependencies, and closure criteria.
9. Re-verify remediations via positive/negative tests and fresh evidence.
10. Present findings without exposing secrets, private keys, or sensitive data.

## 2. Practice Scenario

An organization is preparing to assess the build and release process of a test payment service. The pipeline already includes controls such as branch protection, SCA scanning, dedicated runners, and OIDC. However, the team does not yet know whether legacy permissions were fully revoked, whether caches enforce proper trust boundaries, who can modify workflows, or whether deployed artifacts carry complete provenance.

Several signals are flagged for investigation:

- A service account used in a legacy release process still exists in cloud IAM.
- A runner pool was repurposed, yet registration tokens and network rules were not reviewed.
- A repository app holds write permissions across more repositories than currently needed.
- An old credential may still be valid inside an unfinished session or job.
- A cache namespace is shared across workflows with different trust levels.
- A deployment record captures only the image tag, omitting digest and source commit.
- Some approvals live in tickets without linking to the released artifact.

This is a simulated scenario. Learners must collect evidence from a lab environment or synthetic dataset and never fill in unverified items as `PASS`.

### Evidence Model to Construct

~~~mermaid
flowchart TD
    A["Source commit and review"] --> B["Workflow revision and run"]
    B --> C["Runner and workload identity"]
    C --> D["Build inputs and dependencies"]
    D --> E["Artifact digest and provenance"]
    E --> F["Security gate and approval"]
    F --> G["Registry publication"]
    G --> H["Deployment event and target"]
    I["IAM, secrets, tokens, sessions"] --> C
    I --> G
    I --> H
    J["Audit logs and policy decisions"] --> K["Evidence register"]
    A --> K
    B --> K
    C --> K
    D --> K
    E --> K
    F --> K
    G --> K
    H --> K
    K --> L["Residual access analysis"]
    L --> M["Risk-ranked improvement plan"]
~~~

The diagram depicts the evidence chain from source to deployment. IAM, secrets, and sessions can impact multiple stages and must be reconciled end-to-end. The evidence register links records by ID, digest, and timestamp; a report is more than a collection of disconnected screenshots.

## 3. Preparation and Scoping

Select a lab service/repository and establish assessment boundaries prior to collecting data.

Document:

- Service, repository ID, project ID, and owner.
- CI platform, organization/group, runner pools, and registries.
- Protected branches/tags and environments under review.
- Workflows/jobs authorized to build, scan, sign, publish, or deploy.
- Associated cloud accounts/projects/subscriptions and Kubernetes clusters/namespaces.
- Secret managers, OIDC providers, KMS/signing services, and identity authorities.
- Audit log stores, retention policies, and authorized evidence consumers.
- Assessment window, time zone, and query timeframe.

### Scope That Must Not Be Missed

Do not examine only frequently triggered pipelines. Look for scheduled workflows, manual dispatches, reusable workflows, child/downstream pipelines, emergency jobs, release tags, deployment hooks, and bot/app integrations. Residual access often hides in rarely executed paths.

If you lack access to a system, explicitly document the missing source and its impact on conclusions. Never infer "no permissions exist" merely because you could not view a configuration.

## 4. W1 — Build the Control Inventory and Verification Questions

Before pulling evidence, list controls to assess. Each control needs a question, authoritative source, expected state, and verification method.

| Domain | Verification Question | Primary Evidence Source |
|---|---|---|
| Source/review | Who can alter source, workflows, branch rules, or bypass reviews? | Source control audits, branch rules, CODEOWNERS |
| Workflow | Which triggers, permissions, and reusable workflows are active? | Workflow definitions, run metadata, platform APIs |
| Runner | Which runners pick up jobs, are they ephemeral, and what host permissions exist? | Runner inventory, image digests, host/IAM configs |
| Dependency | Which packages/versions/digests do builds consume? | Lockfiles, SBOMs, scanners, registry metadata |
| Secret | Which jobs can read secrets and which secrets still exist? | Secret manager ACLs/audits, CI variables, access logs |
| Identity | Which OIDC trusts, service accounts, roles, and active sessions exist? | IAM, identity providers, token/session audits |
| Cache | Who can write/read caches and do caches cross trust domains? | Cache configs, writer/reader logs, key metadata |
| Artifact | Do artifact digests bind to source and builders? | Registries, provenance, signatures, SBOMs |
| Gate | Do gates fail closed and do approvals bind to specific objects? | Policy decisions, scan results, approval events |
| Deployment | Who deploys which artifacts to which targets? | Deployment audits, release records, cluster/cloud logs |

Assign a status to each control:

- **PASS:** complete evidence verifies requirements are met.
- **FAIL:** evidence proves the control fails requirements.
- **PARTIAL:** partial control exists, yet scopes or conditions remain uncovered.
- **UNKNOWN:** evidence missing or authoritative source inaccessible.
- **NOT_APPLICABLE:** control does not apply, with recorded rationale/approval.

Never substitute `UNKNOWN` with `PASS`. Never mark `NOT_APPLICABLE` merely because a control is difficult to implement.

## 5. W2 — Collect Verifiable Evidence

Each evidence item needs metadata enabling independent retrieval and review.

Minimum fields:

- Unique Evidence ID.
- Related control/finding.
- Source name and emitting system.
- Observed resource/project/repository/identity.
- Collection timestamp and time zone.
- Person or service identity running the query.
- Query/API endpoint/report type and filters used.
- Data version/snapshot or run ID.
- Evidence file digest/checksum where appropriate.
- Classification, storage location, and retention.
- Limitations, assumptions, or redacted data.

Sample evidence register:

| Evidence ID | Source | Subject | Timestamp | Contents | Integrity/Reference |
|---|---|---|---|---|---|
| EV-001 | Source control audit | repo-184 | UTC timestamp | Branch rules and approval events | Audit event ID |
| EV-002 | CI platform | release workflow | UTC timestamp | Workflow revision/run ID/permissions | Run URL + workflow SHA |
| EV-003 | Runner inventory | trusted-build pool | UTC timestamp | Runner image, labels, lifecycle | Image digest |
| EV-004 | Cloud IAM | release identity | UTC timestamp | Role trust and effective actions | Policy version/digest |
| EV-005 | Registry | service image | UTC timestamp | Artifact digest and signature | OCI digest |
| EV-006 | Deployment platform | production target | UTC timestamp | Deployed digest and actor | Deployment event ID |

Values in the table are structural examples, not real findings.

### Prioritize Authoritative Sources

- Pull permissions from IAM/control planes, not solely workflow YAML.
- Pull token/session state from identity providers or resource servers.
- Pull artifact digests from registries, not filenames.
- Pull runner registrations and image metadata from runner managers/host inventories.
- Pull approval events from approval systems, not comments or tickets.
- Pull deployed digests from targets/runtime, not release notes.

Screenshots can aid explanation but should accompany exports/API responses carrying IDs, timestamps, and context. Avoid saving images exposing secrets or personal data.

## 6. W3 — Correlate Source, Workflow, Build, and Deployment

The goal is answering: "Which source and workflow built the artifact running in the target environment, under which identity, and through which gates?"

Collect these identifiers:

- Repository/project ID.
- Source commit SHA and protected ref.
- Pull/merge request ID, reviewer, and merge event.
- Workflow ID, workflow revision/digest, and run ID.
- Job ID, runner ID/pool, and runner image digest.
- Builder identity, OIDC subject/audience, and session/request ID.
- Dependency lock digest and SBOM reference.
- Artifact name and immutable digest.
- Provenance/attestation subject and signer identity.
- Scan/gate results, policy version, and approval event ID.
- Registry repository/tag and push event.
- Deployment ID, target environment, workload revision, and runtime digest.

Never correlate solely by service name or mutable tag. Use stable IDs, commit SHAs, digests, and event references. If a link is missing, document the exact break in the chain.

### Traceability Matrix

| Step | Required IDs | Expected Evidence | Result |
|---|---|---|---|
| Source | repo ID, commit SHA, PR/MR ID | Review, merge, protected ref |  |
| Workflow | workflow revision, run ID | Trigger, permissions, job graph |  |
| Runner | runner ID, image digest | Isolation, cleanup, host role |  |
| Build inputs | lock digest, toolchain version | SBOM, dependency scan |  |
| Artifact | digest, provenance subject | Signature, builder/source claims |  |
| Gate | policy version, decision ID | Scan results, exceptions/approvals |  |
| Publish | registry event, identity | Target namespace, pushed digest |  |
| Deploy | deployment ID, target, digest | Approval, runtime state, actor |  |

If deployed digest differs from published digest or provenance digest, file a high-priority finding and investigate prior to continuing releases.

## 7. W4 — Distinguish Declared Permissions, Effective Permissions, and Residual Access

Three concepts must remain distinct:

- **Declared permission:** permissions written in workflows, manifests, role definitions, or configs.
- **Effective permission:** permissions an identity can actually exercise after accounting for inheritance, group memberships, trust policies, resource policies, token scopes, and target-system privileges.
- **Residual access:** permissions, credentials, sessions, trust relationships, or access paths remaining active after their need ended or components changed/retired.

Example: workflow YAML removed `packages: write`, yet a legacy cloud role still permits registry pushes; a previously issued token has not expired; a bot app retains write access; or a runner host retains service account credentials. These constitute residual access even though the current workflow looks narrowed.

### Classifying Residual Access

| Category | Examples | What to Verify |
|---|---|---|
| Identity/role | Legacy service accounts, cloud roles, IAM bindings | Principal, trust, actions, resource scope |
| Credential | PATs, deploy keys, API keys, certificates | Expiry, rotation, revoke state, last used |
| Session/token | OIDC tokens, STS sessions, CI job tokens | Issuer, audience, subject, expiry, revocation |
| App integration | GitHub Apps, GitLab integrations, Jenkins credentials | Installation scope, permissions, webhooks |
| Runner access | Registration tokens, host roles, SSH keys, sockets | Runner state, host credentials, networking |
| Registry access | Robot accounts, push tokens, delete permissions | Namespace, write/delete/admin, last used |
| Deployment access | Kubeconfigs, service accounts, cloud deploy roles | Cluster, namespace, resources/actions |
| Network path | Firewalls, egress rules, private endpoints | Source, destination, protocol, owner |
| Cache/artifact | Shared cache writers, artifact overwrite/delete | Trust domain, immutability, retention |
| Governance bypass | Admin bypasses, protected branch exceptions | Actor, approval, scope, expiry |

### Evaluating Effective Permissions

For each principal, determine:

1. Principal identity and creation source.
2. Directly attached roles/groups/policies.
3. Inherited permissions from organization, project, folder, or group.
4. Resource policies adding grants or denies.
5. Which tokens/credentials unlock those permissions.
6. Active sessions and durations.
7. Which jobs/workflows can assume that identity.
8. Last usage and business owner.
9. Actual resources/actions reachable by the principal.
10. Rationale why access remains needed or proof it is obsolete.

Never delete roles based solely on `last-used` timestamps. A rarely used role might be legitimate break-glass requiring explicit owner, approvals, alerts, and activation rules. Conversely, a role with no recent usage that remains hijacking-prone is still a risk.

## 8. W5 — Inventory Residual Access by Domain

### Source Control and CI Platform

Inspect:

- Users, bots, app installations, deploy keys, and personal access tokens.
- Repository/group/org permissions and inherited privileges.
- Branch protection bypasses, admin overrides, and CODEOWNERS.
- Permissions to edit workflows, reusable workflows, runner groups, and secrets.
- Webhooks, app callbacks, trigger tokens, and downstream pipelines.
- Manual dispatches, scheduled workflows, and unowned legacy jobs.
- Jenkins controller admins, Replay, Configure, Script Approval, and credential managers.

### Runners and Build Environments

Inspect:

- Runner registration tokens, runner identities, and service accounts.
- Host roles, instance profiles, metadata access, and mounted credentials.
- SSH keys, container sockets, privileged mode, `hostPath`, and shared volumes.
- Runner pools/labels usable by which repositories or workflows.
- Whether persistent runners retain workspaces, processes, caches, or credentials.
- Network routes/egress rules left open after repurposing runner pools.
- Whether legacy/deprecated images remain launchable.

### Secrets, Identities, and Cloud

Inspect:

- Secret ACLs, CI variables, environment secrets, and secret replication.
- Active PATs/API keys/deploy keys/certificates.
- OIDC trust policies, issuers, audiences, subjects, and branch/environment conditions.
- IAM roles, service accounts, group memberships, and resource policies.
- STS/cloud sessions, workload tokens, and session durations.
- KMS/signing key grants, signer identities, certificates, and trust stores.
- Rotation schedules, revocation events, and audit logs.

### Registries, Caches, and Deployment

Inspect:

- Robot accounts, package tokens, and pull/push/overwrite/delete privileges.
- Mutable tags, artifact retention, quarantine, and immutable release policies.
- Cache writers/readers, namespaces, key prefixes, and cross-project restores.
- Deployment service accounts, kubeconfigs, namespace roles, and `cluster-admin` bindings.
- Environment approvals, deployment freezes, and break-glass paths.
- Webhooks/deploy connectors, GitOps bots, and controller credentials.
- Running artifacts, actual digests, and provenance references.

## 9. W6 — Execute Read-Only Queries and Safe Checks

Use read-only APIs/exports or admin consoles to build inventories. Never attempt to access out-of-scope resources or use someone else's credentials.

Collection procedure:

1. Export principals, roles, and permissions from the CI platform.
2. Export app installations, deploy keys, tokens, and runner registrations.
3. Export IAM roles/trust policies, service accounts, and active session metadata.
4. Export secret metadata/ACLs/last-used (never export secret values).
5. Export registry robot accounts, repository permissions, and artifact digests.
6. Export runner inventory, image digests, labels, states, and host identities.
7. Export deployment identities, target bindings, and recent deployment events.
8. Reconcile against component inventory, owner map, and release architecture.
9. Flag unowned principals, overly broad scopes, or missing current business need.
10. Confirm suspected issues using a second authoritative source before raising findings.

If holding read access to only partial datasets, document the limitation and owners needed to assist. Never run revoke/delete commands during the evidence-collection phase.

### Simulated Query Examples

~~~text
QUERY: list-principals --scope service-payment
FILTER: enabled=true
FIELDS: principal_id, type, owner, role_ids, created_at, last_used_at

QUERY: list-active-sessions --principal release-bot
FIELDS: session_id, issuer, audience, subject, issued_at, expires_at

QUERY: list-registry-grants --repository service-payment
FIELDS: principal_id, actions, resource_scope, policy_version

QUERY: list-runners --group trusted-build
FIELDS: runner_id, state, image_digest, labels, service_identity
~~~

This is illustrative pseudo-syntax, not any vendor's CLI. Use official platform APIs/CLIs and query only approved scopes.

## 10. W7 — Analyze Residual Permissions and Risk Levels

A residual permission becomes a finding when evidence proves it still exists, is no longer needed or exceeds approved scope, and creates meaningful security impact.

Evaluate across dimensions:

- **Privilege:** read, write, delete, admin, signing, deploy, or policy bypass.
- **Exposure:** public triggers, untrusted contributors, shared runners, network reachability.
- **Blast radius:** count of affected repositories, services, environments, tenants, and artifacts.
- **Credential lifetime:** long-lived tokens, lingering sessions, difficulty rotating/revoking.
- **Exploitability:** ability to acquire identity, preconditions, and existing guardrails.
- **Data sensitivity:** private source, secrets, customer data, signing material.
- **Detectability:** audits, alerts, log integrity, and traceability.
- **Persistence:** permissions surviving jobs, retirements, or alternate integrations.

Apply the organization's approved risk methodology. If none exists, state the interim rating scale and assumptions explicitly; never present ad-hoc scores as an industry standard.

| Priority | Reference Indicators | Action |
|---|---|---|
| Critical | Unauthorized path to production/signing/policy controls or signs of credential abuse | Isolate/revoke per incident process, verify impact immediately |
| High | Broad write/admin privileges, long-lived tokens, open trust policies, or untrusted runners accessing privileged identities | Schedule urgent remediation; apply release guards if needed |
| Medium | Limited-scope excess permissions, unclear owners/reviews, partial audit gaps | Remediate in sprint with deadline and re-test |
| Low | Incomplete metadata/owners/retention with no active exploit path | Improve inventory and governance per plan |

Final severity depends on context. For example, read-only on a public repository differs from read on private source holding secrets/configs; a role deploying staging differs from one deploying production.

## 11. W8 — Write Actionable Findings

A solid finding answers:

- **Title:** specific issue and scope.
- **Condition:** what is occurring and which principals/resources are involved.
- **Evidence:** sources, timestamps, IDs, digests, and supporting excerpts.
- **Expected state:** what controls/baselines mandate.
- **Impact:** consequences if exploited or left unresolved.
- **Cause:** root cause, such as migrations omitting revocation or ownership changes not updating IAM.
- **Recommendation:** exact technical/process changes required.
- **Owner:** accountable team/individual.
- **Due date:** deadline matching risk priority.
- **Verification:** tests/evidence proving the fix works.
- **Residual risk:** risk remaining post-remediation.

### Sample Finding: Residual Registry Permissions

~~~text
Finding ID: PIPE-RES-004
Title: Release identity retains write access to unrelated repositories
Status: OPEN
Severity: HIGH
Affected principal: workload:legacy-release
Affected resources: registry/* (organization scope)
Observed condition:
  IAM export shows packages:write across all repositories.
Expected condition:
  Identity can write only to registry/service-payment.
Evidence:
  EV-021: IAM policy export, version 18, collected 2026-12-14T09:20Z
  EV-022: release workflow inventory, run references
Impact:
  A compromised workflow could publish or overwrite packages outside its service.
Root cause:
  Role was copied from a shared release template and not narrowed after migration.
Recommendation:
  Create a service-scoped role, update OIDC trust and revoke the broad role.
Owner: team-platform-identity
Due date: 2026-12-21
Verification:
  Allowed push to service-payment succeeds; push to another namespace is denied.
  Old role and active sessions are absent from IAM inventory.
~~~

This is a sample finding. Evidence IDs, timestamps, and principals are synthetic data. In real reports, use IDs pulled from queried sources and never include token/secret values.

## 12. W9 — Build a Prioritized Improvement Plan

The improvement plan converts findings into trackable work. Each action item should specify:

- Finding ID and related control.
- Desired outcome and resource scope.
- Accountable owner.
- Reviewer/approver if changes carry risk.
- Due date and priority.
- Dependencies or change windows.
- Rollback/contingency plan.
- Evidence required post-change.
- Positive and negative tests.
- Closure criteria and verifier.

### Sample Action Plan

| ID | Finding | Action | Owner | Priority | Due | Closure Criteria |
|---|---|---|---|---|---|---|
| ACT-01 | PIPE-RES-004 | Narrow registry role per service | Platform/IAM | High |  | Allow assigned namespace, deny other namespaces |
| ACT-02 | Runner access | Revoke old runner registrations and delete host roles | CI Platform | High |  | Old runners accept no jobs/hold no sessions |
| ACT-03 | Secret lifecycle | Rotate/revoke unowned credentials | Secret Ops | High |  | Metadata confirms revoked; new consumer passes |
| ACT-04 | Cache boundary | Separate cache namespaces per trust domain | Build Engineering | Medium |  | Negative test confirms PR cache not restored |
| ACT-05 | Deployment evidence | Bind digest/provenance to deployment records | Release Engineering | Medium |  | Traceable from source to runtime digest |
| ACT-06 | Audit gap | Add identity issuance and approval logs | Security Operations | Medium |  | Events carry correlation IDs and meet retention |

Set deadlines per risk policy and realistic capacity. Never assign vague owners like "DevOps" without identifying a clear accountable team.

## 13. Remediation Order for Residual Permissions

Exact sequence depends on incident/change plans, yet typically requires:

1. Identify affected principals, resources, tokens/sessions, and consumers.
2. If compromise is indicated, trigger incident response and isolate access paths.
3. Create properly scoped replacement roles/identities if services must keep running.
4. Migrate consumers to the new identity and verify positive paths.
5. Revoke legacy permissions at the authoritative source.
6. Revoke tokens/keys/certificates and terminate active sessions where supported by the platform.
7. Remove unneeded app installations, webhooks, runner registrations, or network rules.
8. Inspect caches/artifacts/secret copies and logs per retention policy.
9. Run negative tests proving legacy principals or out-of-scope actions are denied.
10. Save post-change evidence and update inventories.

Never revoke an identity actively serving production before mapping dependencies and safe cutover plans, unless incident policy mandates emergency isolation. During cutovers, prepare replacement roles and change windows; never leave broad legacy access and new access running concurrently indefinitely.

## 14. Verifying Remediation with Negative Tests

Tickets must not close merely because configs were edited. Prove effective permissions actually changed.

| Remediation | Positive Test | Negative Test |
|---|---|---|
| Narrow registry role | Publish to authorized repository succeeds | Publish to other repository denied |
| Revoke PAT/API key | Consumer works using new identity | Legacy credential rejected |
| Restrict OIDC trust | Valid protected workflow assumes role | Wrong PR/fork/ref fails to get token |
| Remove old runner | New runner picks up jobs in right pool | Old runner cannot register/accept jobs |
| Separate caches | Trusted build reads trusted cache | PR-written cache not restored |
| Protect workflows | Reviewed changes merge | Unapproved changes blocked |
| Bind provenance | Exact digest artifact verifies | Mismatched digest/source/workflow rejected |
| Narrow deploy role | Deploy to authorized namespace succeeds | Deploy to other namespace denied |

Record principal, resource, timestamp, request ID, policy version, and outcome. When negative tests cannot safely run in production, run them in a sandbox with equivalent policies and verify production configurations match.

## 15. W10 — Compile the Evidence Report

Reports must help readers grasp scope, conclusions, evidence, risks, and next decisions. Suggested structure:

1. Executive summary.
2. Objectives, scope, timeframe, and limitations.
3. Evaluated architecture and trust boundaries.
4. Methodology and evidence sources.
5. Control status by domain.
6. Source-to-deploy traceability chain.
7. Residual permission/access inventory.
8. Findings and risk ratings.
9. Remediation plan.
10. Retest results and post-fix evidence.
11. Residual risks, exceptions, and acceptance decisions.
12. Appendix: evidence register and glossary.

### Executive Summary Template

~~~text
Service:
Assessment window:
Repositories/projects:
Environments:
Assessment owner:
Overall status: PASS / PASS WITH ACTIONS / NOT READY / UNKNOWN

Controls assessed:
  PASS:
  FAIL:
  PARTIAL:
  UNKNOWN:
  NOT_APPLICABLE:

Top risks:
  1.
  2.
  3.

Residual access requiring action:
  - Principal/resource:
  - Effective permission:
  - Owner:
  - Target date:

Release recommendation:
  - Decision:
  - Conditions:
  - Approver:
  - Review date:
~~~

Never report an overall `PASS` while critical controls—such as publish identities, artifact provenance, or production deployment—remain `UNKNOWN`. If the organization accepts a residual risk, record the authorized approver, scope, expiry, and decision evidence.

## 16. Schema-Backed Evidence Register Template

Evidence registers can be managed as YAML/JSON to support automated checks.

~~~yaml
apiVersion: security.example.internal/v1
kind: PipelineAssessment
metadata:
  assessmentId: ASMT-2026-0018
  service: service-payment
  collectedAt: "2026-12-14T09:20:00Z"
spec:
  scope:
    repositoryId: repo-184
    environments:
      - staging
      - production
  evidence:
    - id: EV-021
      control: IAM-LEAST-PRIVILEGE
      source: cloud-iam-export
      resource: workload:legacy-release
      collectedAt: "2026-12-14T09:20:00Z"
      reference: evidence/EV-021.json
      sha256: "<EVIDENCE_FILE_DIGEST>"
      classification: INTERNAL
    - id: EV-022
      control: CI-WORKFLOW-TRUST
      source: ci-platform-audit
      resource: trusted-release
      collectedAt: "2026-12-14T09:25:00Z"
      reference: evidence/EV-022.json
      sha256: "<EVIDENCE_FILE_DIGEST>"
      classification: INTERNAL
  findings:
    - id: PIPE-RES-004
      status: OPEN
      severity: HIGH
      evidence:
        - EV-021
        - EV-022
      owner: team-platform-identity
      dueDate: "2026-12-21"
~~~

This schema is illustrative and should be adapted to real governance systems. Evidence files must be integrity-protected, references must point to controlled storage, and digests must be computed from actual content. Never embed credentials, tokens, private keys, or secret values.

## 17. Protecting Evidence and Handling Sensitive Data

Evidence can contain private repository URLs, usernames, IPs, resource IDs, source fragments, vulnerability details, or identity metadata. Classify prior to sharing.

Principles:

- Never collect secret values when metadata, ACLs, or access events suffice.
- Redact tokens, authorization headers, private keys, passwords, and cookies before storing.
- Minimize evidence containing source code or customer data.
- Use storage with access control, encryption, and auditing.
- Compute digests for evidence files and store metadata separately.
- Preserve originals for investigations; share redacted copies.
- Restrict edit/delete permissions on evidence post-report publication.
- Comply with organizational retention and legal holds.
- Never send sensitive evidence through public tickets or chats.

If a secret is found in logs, treat it as an incident/credential exposure: restrict log access, identify the secret owner, revoke/rotate, and store evidence safely. Redacting copies never replaces revoking compromised credentials.

## 18. GitHub Actions: Evidence and Residual Access

In GitHub Actions, inspect:

- Workflow run metadata, events/actors/refs, commit SHAs, and workflow revisions.
- Job permissions, `GITHUB_TOKEN` scopes, and environment protections.
- Repository/org secrets metadata, app installations, and deploy keys.
- Runner groups, labels, registrations, host identities, and networking.
- OIDC token claims/trust policies at cloud or registry providers.
- Artifact run IDs/digests, retention, and download permissions.
- Branch rules/rulesets, required checks, CODEOWNERS, and bypass audits.

When inspecting apps/tokens, do not examine only Settings > Secrets. Inspect app installation scopes, token grants, deploy keys, runner credentials, and cloud roles independently. An app with broad write access can retain access long after workflows stop calling it.

In reports, record repository ID, run ID, workflow SHA, runner ID, artifact digest, and approval events. Never record actual tokens.

## 19. GitLab CI: Evidence and Residual Access

In GitLab CI, inspect:

- Project/group memberships and inherited roles.
- CI/CD variables, protected/masked flags, and environment scopes.
- `CI_JOB_TOKEN` allowlists, trigger tokens, deploy tokens, and access tokens.
- Runner registrations, protected runners, tags, and executor configs.
- Protected branches/tags, merge approvals, and CODEOWNERS.
- OIDC ID token claims and cloud trust policies.
- Pipeline/job/artifact IDs, commit SHAs, environments, and deployment events.
- Downstream/child pipelines and shared templates/components.

Group permissions inherit down into projects. Removing a member from a project does not prove they lost access if they remain a group member or higher-level owner. Verify effective access at the authoritative level.

## 20. Jenkins: Evidence and Residual Access

In Jenkins, inspect:

- Controller security realm, authorization strategy, and user/group memberships.
- Folder/job permissions, Configure, Build, Replay, and Script Approval.
- Plugin inventory, publishers, versions, and update center sources.
- Credentials store, credential IDs, scopes, bindings, and last-used metadata if available.
- Agent/node identities, labels, host roles, workspace cleanup, and cloud provisioners.
- Shared library sources/revisions and trusted/untrusted library configurations.
- Webhooks, job tokens, downstream triggers, and remote API credentials.
- Build numbers, job revisions, agent identities, artifact digests, and deployment records.

A Jenkins credential ID does not show where the credential is used. Search jobs, folders, and shared libraries for references and check access logs before retiring credentials. Where reliable last-used metadata is lacking, owners must confirm dependencies prior to revocation.

## 21. W11 — Build the Improvement Roadmap

Organize the roadmap into phases:

- **Immediate containment:** revoke/isolate access paths showing signs of abuse or critical blast radius.
- **Before next release:** fix controls directly impacting source trust, publish identities, artifact provenance, gates, and deployment approvals.
- **Near-term hardening:** narrow roles, separate runners/caches, standardize audits and owners.
- **Structural improvement:** policy-as-code, central inventories, automated drift detection, evidence pipelines, and periodic access reviews.

Each action item must define:

1. Finding/control addressed.
2. Current state vs. target state.
3. Owner and approver.
4. Deadline and dependencies.
5. Exact technical change.
6. Rollback/contingency.
7. Positive/negative tests.
8. Evidence to retain.
9. Closure verifier.
10. Re-review date.

Avoid vague roadmap goals like "improve CI security." Write observable actions, e.g., "replace wildcard registry role with role scoped strictly to namespace `service-payment` and verify pushes to other namespaces are denied."

## 22. Tracking Progress and Managing Exceptions

Overdue action items must carry explicit states and decisions:

- **OPEN:** not started.
- **IN_PROGRESS:** underway with owner and updates.
- **BLOCKED:** blocked by specific dependency or issue.
- **READY_FOR_RETEST:** fixed, awaiting verification.
- **CLOSED:** retest passed and evidence stored.
- **RISK_ACCEPTED:** valid risk acceptance decision, scope, and expiry.

Never close findings solely on ticket completion or PR merge. If the control is not restored, the finding stays open or transitions to risk accepted with approval, expiry, and compensating controls. Renewals require re-evaluation rather than automatic extension.

## 23. Metrics for Measuring Improvement Effectiveness

Track:

- Percentage of controls backed by authoritative, unexpired evidence.
- Percentage of source-to-deploy chains fully traceable.
- Count of unowned principals or permissions broader than baseline.
- Count of residual credentials/tokens/sessions remaining post-migration/retirement.
- Percentage of roles scoped strictly by service/environment.
- Percentage of ephemeral runners with teardown evidence.
- Percentage of release artifacts with valid digests, SBOMs, and provenance.
- Percentage of deployments bound to digests and approval events.
- Open Critical/High findings and finding age.
- First-pass rate of remediations passing negative tests.
- Count of expired exceptions still referenced.
- Mean time from residual access detection to revoke/verify.

Never game metrics by suppressing findings or downgrading severities. Metrics must reflect real risk and evidence quality.

## 24. Common Mistakes When Writing Reports

| Mistake | Consequence | Fix |
|---|---|---|
| Attaching screenshots only | Cannot reproduce queries, timestamps, or origins | Record event IDs, APIs/exports, timestamps, and digests |
| Reading workflow YAML only | Misses IAM, app, token, and session permissions | Check effective permissions at authorities |
| Deleting roles based on last-used alone | Can break break-glass or rare jobs | Verify owner, dependencies, and policy |
| Using tags instead of digests | Cannot prove what artifact actually runs | Record immutable digests and provenance |
| Failing to link approvals to artifacts | Approvals can apply to wrong releases | Bind approvals to digest, environment, and run |
| Marking PASS with missing logs | Hides unverifiable areas | Mark `UNKNOWN` and document limitations |
| Findings lacking owners/deadlines | Zero accountability for fixes | Make owners and due dates mandatory |
| Closing findings on PR merge | Does not prove effective permissions changed | Retest positive/negative and retain evidence |
| Revoking credentials but forgetting sessions | Old access can stay active | Check active sessions and revocations |
| Putting secrets inside evidence | Creates new leakage paths | Redact, revoke/rotate, and secure originals |
| Roadmap stating only "hardening" | Unmeasurable outcomes | Specify actions, scopes, tests, and closure criteria |

## 25. Lab Completion Criteria

The lab passes when:

- Scope, owners, timeframe, and assessment limitations are documented.
- The evidence register specifies IDs, authoritative sources, timestamps, and references.
- A control status matrix covers all domains, using `UNKNOWN`/`NOT_APPLICABLE` appropriately.
- Traceability links source commit to deployed artifact digest.
- Residual access inventory covers CI, runners, IAM, secrets, registries, caches, and deployment.
- Every residual permission records principal, resource, action, owner, and rationale.
- Findings capture evidence, impact, cause, recommendation, priority, and due date.
- Roadmap defines owners, dependencies, rollbacks, and closure criteria.
- Remediations are verified via positive/negative tests.
- Evidence is protected and contains zero secret values.
- Release recommendation accurately reflects open findings and residual risks.

If read access to a critical system is missing, document it and withhold an overall `PASS`. If unowned or unjustified production/signing permissions exist, escalate per organizational governance/incident procedures.

## 26. Final Report Template

Use the structure below for submission. Replace all placeholders with real evidence; omit inapplicable sections with a written rationale.

~~~markdown
# Pipeline Security Assessment Report

## 1. Executive summary
- Service:
- Repository/project:
- Assessment window:
- Overall status:
- Release recommendation:
- Approver:

## 2. Scope and limitations
- CI platform:
- Runner pools:
- Environments:
- Cloud/IAM scope:
- Registry/deployment targets:
- Systems not accessible:

## 3. Evidence methodology
- Sources queried:
- Collection identity:
- Timestamp/time zone:
- Evidence storage:
- Integrity method:
- Redaction/retention:

## 4. Control status
| Control | Status | Evidence IDs | Limitation |
|---|---|---|---|

## 5. Source-to-deployment trace
- Repository and source commit:
- Review/merge event:
- Workflow revision and run ID:
- Runner identity/image digest:
- Dependency lock/SBOM:
- Artifact digest/provenance:
- Gate and approval event:
- Registry push:
- Deployment ID/runtime digest:

## 6. Residual access
| Principal | Resource | Effective actions | Owner | Reason | Finding |
|---|---|---|---|---|---|

## 7. Findings
### Finding ID:
- Severity:
- Condition:
- Evidence:
- Expected state:
- Impact:
- Root cause:
- Recommendation:
- Owner:
- Due date:
- Verification:
- Residual risk:

## 8. Improvement plan
| Action ID | Finding | Action | Owner | Due date | Dependency | Closure evidence |
|---|---|---|---|---|---|---|

## 9. Retest results
| Test | Expected | Actual | Evidence ID | Result |
|---|---|---|---|---|

## 10. Exceptions and accepted risks
- Exception ID:
- Scope:
- Approver:
- Compensating controls:
- Expiry:
- Review date:

## 11. Decision and sign-off
- Release decision:
- Conditions:
- Decision owner:
- Next review date:
~~~

## 27. Self-Assessment Questions

1. Which evidence proves a workflow runs the exact reviewed revision?
2. How do you link a deployed digest back to source commit, builder, and approval?
3. How do declared permissions differ from effective permissions?
4. Which kinds of residual access can survive after removing a secret from a workflow?
5. Why must tokens/sessions be audited separately from role definitions?
6. How do you discover indirect consumers of runners, apps, deploy keys, or shared libraries?
7. Which fields must a finding include so an owner can remediate without follow-up questions?
8. When should a control be marked `UNKNOWN` instead of `PASS`?
9. Which negative tests prove a remediation genuinely narrowed permissions?
10. Which conditions prevent a report from recommending release?
11. How do you share evidence with auditors without leaking secrets or sensitive source?
12. Who holds authority to accept residual risk, and when does that decision expire?

## 28. Submission Checklist

- [ ] Assessment scope, owners, timeframe, and limitations recorded.
- [ ] Evidence register lists authoritative sources, timestamps, IDs, and integrity references.
- [ ] Source, workflow, runner, dependencies, identity, artifact, and deployment linked.
- [ ] Control statuses distinguish `PASS`, `FAIL`, `PARTIAL`, `UNKNOWN`, and `NOT_APPLICABLE`.
- [ ] Effective permissions verified at both the CI platform and target systems.
- [ ] Residual access inventory spans roles, credentials, sessions, apps, runners, networks, caches, and deploy integrations.
- [ ] Principal/resource/action/owner captured for each residual permission.
- [ ] Findings specify impact, cause, recommendation, priority, and deadline.
- [ ] Roadmap specifies owners, dependencies, rollbacks, and closure criteria.
- [ ] Retests show positive/negative results and fresh evidence.
- [ ] Approvals/exceptions bind scope, digest, approver, and expiry.
- [ ] Evidence is redacted, classified, integrity-protected, and retained properly.
- [ ] Release recommendation faithfully reflects unverified controls and residual risks.
- [ ] Next review date and action owners assigned.

Writing an evidence report, residual access analysis, and improvement plan turns pipeline assessment into an auditable cycle. A report proves its worth when readers can trace back to raw data, understand which permissions remain active, see who is accountable, and verify whether remediations actually changed pipeline privileges and behavior.
