# Mapping the Data Flows, Identities, and Trust Boundaries of a Sample Pipeline

A secure CI/CD pipeline must clearly show where data originates, which components it traverses, which identity processes it, and which trust boundaries it crosses. A diagram with only "build", "test", and "deploy" boxes is insufficient for security evaluation: the same job may read source, fetch secrets, download dependencies, produce artifacts, and call production APIs using multiple different permissions. When these flows are not visible, engineering teams struggle to identify where credentials could be exposed, where untrusted data is processed, or where an unverified artifact could enter critical environments.

This hands-on lab uses a fictional service named `payments-api`. Learners will model a pipeline from SCM events through build, scan, artifact signing, promotion, and deployment; map actor and workload identities; mark trust boundaries; and verify whether data, permissions, and evidence cross each boundary according to policy. The outcome is a set of diagrams and checklists usable in design reviews or threat modeling for `DEVSECOPS_PIPELINE_SECURITY`.

## 1. Lab Objectives

After completing this exercise, learners can:

- Draw separate control flows and data flows for a CI/CD pipeline.
- Identify the actor, service account, workload identity, and effective principal at each step.
- Mark trust boundaries between SCM, the CI control plane, runners, registries, scanners, the signing service, and deployment environments.
- Distinguish among source code, workflow definitions, dependencies, secrets, artifacts, reports, and deployment configurations.
- Analyze read/write/API-call permissions of each job according to the principle of least privilege.
- Point out where untrusted data can influence a higher-privileged step.
- Determine the evidence required to prove an artifact was built, scanned, signed, and deployed properly.
- Propose changes to reduce permissions, isolate execution, and prevent bypassing security gates.

## 2. Sample System Context

The development team maintains `payments-api`, a service packaged as a container image. Source code resides in SCM. Each pull request (PR) runs automated checks; when changes are merged into a protected branch, the pipeline builds an image, runs scans, issues provenance, signs the artifact, and deploys to staging. After approval, the same artifact digest is promoted to production.

Assumed components:

| Component | Role | Primary Data |
|---|---|---|
| SCM | Stores repository, PRs, branch protection, and workflow definitions | Source, commits, reviews, trigger events |
| CI control plane | Receives events, schedules jobs, and stores pipeline state | Run/job metadata, permission grants, approvals |
| Ephemeral runner | Executes jobs in a temporary environment | Checked-out source, toolchain, workspace, logs |
| Dependency registry | Provides input packages/modules/images | Dependencies, versions, digests, registry metadata |
| Secret broker | Issues short-lived credentials or secret references | OIDC exchange, tokens, secret leases |
| Build service | Builds container images from source and dependencies | Build context, image layers, build metadata |
| Artifact registry | Stores released images and packages | Image digests, tags, manifests |
| Scanner service | Evaluates source, dependencies, and images | Scan requests, reports, findings, coverage |
| Policy gate | Evaluates evidence against policy | Report references, policy decisions |
| Signing/provenance service | Issues signatures and attestations | Artifact digests, builder identity, provenance |
| Deployment controller | Promotes and deploys into clusters | Release bundles, manifests, target environments |
| Runtime platform | Runs workloads and provides post-deployment state | Pod/image digests, resource state, telemetry |

The components are hypothetical for this exercise. When applying them to a real system, replace them with the services and trust domains actually in use; do not assume every organization has a separate service for each role.

## 3. Scope and Security Assumptions

To give the exercise clear boundaries, use the following assumptions:

1. PRs may come from external contributors outside the organization or from untrusted forks.
2. Source contents, build scripts, tests, dependency manifests, and workflow changes in a PR are treated as untrusted data until reviewed/merged according to policy.
3. PR runners must not access production secrets or credentials that write to release registries.
4. Protected branches may only be updated through review and branch protection.
5. The release pipeline produces immutable artifacts identified by digest; tags are only human-readable labels.
6. Scanner reports and policy decisions must be bound to the exact source revision or artifact digest.
7. The signing service only signs an artifact after verifying the builder identity and gate decision.
8. Production deployment only accepts artifacts that have been promoted and have verified digests/provenance.
9. User permissions, CI job permissions, and deployment controller permissions belong to distinct identities.

If an assumption does not hold in the real system, document the discrepancy and its impact. Do not alter the diagram to hide an existing permission path.

## 4. Problem Statement

Create a model capable of answering the following questions:

- Who or what triggered the pipeline?
- Which source revision and workflow revision were executed?
- Which jobs can execute code supplied by a PR?
- Which jobs are allowed to read the dependency registry or secret broker?
- Which credentials are issued, to which principal, and for what duration?
- Which artifact was produced from which commit, and by which builder?
- Which report evaluated that exact digest?
- Who or which service issued the policy decision and signature?
- Which digest did the deployment controller deploy into which environment?
- When a boundary is crossed, which controls verify the data and identity?

Do not merely draw job execution order. Every arrow must indicate data type, producer, consumer, protocol/channel, identity, required permissions, and recorded evidence.

## 5. Preparing the Inventory Before Drawing

Compile a list of assets and owners. If information is missing, mark it `UNKNOWN` and record questions to verify; do not fill in fabricated values as if they were active configurations.

| ID | Asset | Owner | Criticality | Questions to Verify |
|---|---|---|---|---|
| A1 | Repository `payments-api` | Application team | High | Who can merge and modify workflows? |
| A2 | Workflow definition | Platform/application team | High | Which revision is executed? Which reusable workflows can be called? |
| A3 | CI control plane | Platform team | Very high | Who has permission to modify runner pools and permission policies? |
| A4 | Runner pool | Platform team | High | Are runners ephemeral? Do they share workspaces/caches? |
| A5 | Dependency registry | Platform/supply-chain team | High | Are read and publish credentials separated? |
| A6 | Secret broker | Security/platform team | Very high | Which issuer, audience, and subject conditions govern token issuance? |
| A7 | Artifact registry | Release/platform team | Very high | Who can push, retag, delete, or promote? |
| A8 | Scanner/report store | Product security team | High | Do reports include target digests and producer identities? |
| A9 | Signing/provenance service | Security/release team | Very high | Which conditions allow signing? |
| A10 | Deployment controller | Platform/SRE team | Very high | Where does the controller verify digests and approvals? |
| A11 | Production cluster | SRE/service owner | Very high | What are the workload identity and admission policies? |
| A12 | Audit/evidence store | Security/platform team | High | Do logs have immutable retention and access auditing? |

Criticality levels in the table are exercise assumptions. Adjust them according to data classification, business impact, and real architecture.

## 6. Distinguishing Control Flow and Data Flow

Control flow describes who commands or decides the next step. Data flow describes what content is transmitted or stored. Both often traverse the same systems but serve different purposes and carry different permissions.

Examples:

- SCM sends a webhook trigger to the CI control plane: control flow carrying event metadata.
- CI control plane assigns a job to a runner: control flow carrying job specification and permission context.
- Runner checks out source: data flow containing a source snapshot.
- Runner requests an OIDC token: authentication/identity flow.
- Secret broker returns short-lived credentials: sensitive data flow.
- Builder pushes an image digest to the registry: artifact flow.
- Scanner sends a report to the evidence store: evidence flow.
- Policy gate issues a decision: control flow carrying an evidence reference.
- Deployment controller pulls an image digest: artifact flow into runtime.

On the diagram, use different line/arrow styles or explicit labels. Do not collapse "CI calls registry" into a single arrow if there are dependency pulls, artifact pushes, and promotions; each action has a distinct principal and permission set.

## 7. Drawing the Overall Flow Diagram

Start with the high-level diagram below. Then add flow IDs, trust boundaries, and control points.

```mermaid
flowchart LR
    U[Developer or external contributor] -->|PR and source change| SCM[SCM repository]
    SCM -->|Signed event and revision metadata| CI[CI control plane]
    CI -->|Untrusted PR job assignment| PRR[Ephemeral PR runner]
    PRR -->|Checkout source and read dependencies| SRC[Source and dependency inputs]
    SRC --> PRTEST[Lint and test]
    SCM -->|Protected branch merge event| CI
    CI -->|Protected release job| RR[Ephemeral release runner]
    RR -->|Read-only dependency access| DEP[Dependency registry]
    RR -->|Build request and materials| BUILD[Isolated builder]
    BUILD -->|Image digest| REG[Artifact registry]
    REG -->|Digest-pinned target| SCAN[Scanner service]
    SCAN -->|Report and coverage evidence| EV[Evidence store]
    EV --> GATE[Policy gate]
    GATE -->|Approved digest decision| SIGN[Signing and provenance]
    SIGN -->|Signed artifact reference| REG
    REG -->|Verified digest| STAGE[Staging deployment]
    STAGE -->|Approval and promotion| PROD[Production deployment]
    PROD --> RUNTIME[Runtime platform]
```

This diagram is only a starting point. In your team's version, clearly separate the untrusted PR path from the protected release path; do not allow the PR runner to have arrows pointing to the signing service or the production secret broker.

## 8. Assigning IDs to Each Data Flow

Assign stable IDs to flows so analysis tables and diagrams reference them consistently.

| Flow ID | Source → Destination | Data | Purpose |
|---|---|---|---|
| F01 | SCM → CI control plane | Event ID, repo ID, PR/commit/ref, actor | Trigger workflow |
| F02 | CI control plane → runner | Job spec, workflow revision, permission context | Schedule execution |
| F03 | SCM → runner | Source snapshot, submodule references | Checkout code |
| F04 | Runner → dependency registry | Package request, dependency coordinates | Download dependencies |
| F05 | Runner → secret broker | OIDC assertion or workload token request | Request scoped credentials |
| F06 | Secret broker → runner/job | Short-lived credential or secret reference | Access required services |
| F07 | Runner → builder | Build context, parameters, dependency digests | Build artifact |
| F08 | Builder → artifact registry | Image/package layers, digest, metadata | Store candidate artifact |
| F09 | Registry → scanner | Artifact digest and scan request | Scan exact artifact |
| F10 | Scanner → evidence store | Report, coverage, tool identity, report digest | Store evidence |
| F11 | Evidence store → policy gate | Verified report references and metadata | Evaluate policy |
| F12 | Policy gate → signing service | Decision ID, digest, allowed action | Authorize signing |
| F13 | Signing service → registry/evidence store | Signature, provenance/attestation | Attach origin evidence |
| F14 | Registry → deployment controller | Digest and release manifest | Fetch artifact for deployment |
| F15 | Approval service → deployment controller | Approval/change reference | Authorize production action |
| F16 | Deployment controller → runtime | Image digest, manifest/config | Update workload |
| F17 | Runtime/control plane → evidence store | Deployment ID, resolved digest, rollout result | Record deployment evidence |

If additional flows exist—such as cache restore, submodule fetch, reusable workflows, action downloads, artifact uploads, log forwarding, or deployment rollback—assign separate flow IDs.

## 9. Marking Trust Boundaries

A trust boundary is where data or privilege passes from one control domain to another. Mark boundaries wherever there is a change in owner, principal, input trust level, access privilege, or enforcement point.

| Boundary | Both Sides | Primary Risk | Controls to Represent |
|---|---|---|---|
| TB1 | Contributor ↔ SCM | Source/PR contains malicious content | Authentication, review, branch protection, signed events |
| TB2 | SCM ↔ CI control plane | Forged events, wrong workflow revision | Webhook validation, repo identity, immutable revision |
| TB3 | CI control plane ↔ runner | Abused job spec or permissions | Runner attestation, ephemeral assignment, job-scoped token |
| TB4 | Untrusted PR job ↔ protected release domain | PR code hijacks release privileges | Runner pool separation, no privileged secrets, no shared writable state |
| TB5 | Runner/builder ↔ dependency/artifact registry | Dependency tampering or artifact overwrite | Read/push scope, digest pinning, registry audit |
| TB6 | Scanner ↔ evidence/policy services | Forged, missing, or mismatched-target reports | Producer identity, schema, digest, target validation |
| TB7 | Gate/signing ↔ release registry | Signing or releasing unapproved artifacts | Decision-bound signing, key isolation, immutable digest |
| TB8 | Release domain ↔ production environment | Deploying wrong artifact or bypassing approval | Environment identity, approval, digest verification, audit |

A boundary may encompass multiple controls. Do not simply draw a border around "cloud" or "network"; state why trust changes and who has authority to permit crossing.

## 10. Classifying Data by Trust Level

Classify content to determine how much downstream steps can trust and use it.

| Data | Initial Trust Level | Conditions to Elevate Trust Level |
|---|---|---|
| PR source and build scripts | Untrusted | Review/merge per policy; built in an isolated runner |
| Workflow from PR | Untrusted | Approved protected workflow revision |
| Dependency metadata | Unverified | Lockfile, source allowlist, digest/signature/provenance validation |
| Build output | Candidate | Builder identity, isolated build, digest, and provenance |
| Scan report | Unverified | Scanner producer, schema, target digest, coverage, and integrity validation |
| Policy decision | Unverified | Gate service identity, policy revision, action/digest scope |
| Signature/attestation | Unverified | Trust root, signer identity, subject digest, and policy verification |
| Deployment manifest | Candidate | Review, policy validation, and digest pinning |
| Runtime observation | Control-plane data | Authenticated source, resource identity, and timestamp |

Do not treat every job output as "trusted" simply because the CI platform stored it. Origin, producer identity, and content must be verified.

## 11. Mapping Actor and Workload Identities

User identities and workload identities must be separated. A PR author is not the principal that a runner uses to call a registry; a scanner's service account is not the identity that signs artifacts.

| Identity ID | Principal | Where Used | Assumed Least Privilege |
|---|---|---|---|
| I01 | Developer | Create PRs, review, merge per role | Repository/team SCM permissions |
| I02 | External contributor | Submit PR/fork | No release permissions or internal secret read access |
| I03 | SCM webhook identity | Send authenticated events | Trigger events only for configured repositories |
| I04 | CI control-plane identity | Schedule and manage runs | Create jobs, grant permissions per workflow policy |
| I05 | PR runner workload identity | Execute PR code | Checkout/read public or allowlisted dependencies; no publish/deploy |
| I06 | Release runner workload identity | Build from protected revision | Read dependencies; submit build requests; holds no signing key |
| I07 | Builder identity | Build images/packages | Read build inputs, write candidate artifacts scoped to run |
| I08 | Scanner identity | Read artifact/source to scan | Read target and publish reports to a dedicated evidence namespace |
| I09 | Policy evaluator identity | Read reports/policy | Issue gate decisions; cannot modify artifacts |
| I10 | Signing identity | Sign approved digests | Sign specific subject after gate check |
| I11 | Promotion identity | Promote artifacts between channels | Promote signed digests; cannot rebuild |
| I12 | Deployment controller identity | Update workloads | Deploy into authorized environments |
| I13 | Runtime workload identity | Access runtime dependencies | Runtime application permissions; does not use CI credentials |

If a system currently shares one service account across multiple roles, document the merged operations and permissions. That is a design review finding to evaluate, not a reason to merge identities in the diagram.

## 12. Per-Job Permission Table

List read, write, API call, and secret usage permissions. Use `-` when no permission is needed; use `UNKNOWN` when not yet verified.

| Job | Source | Dependency Registry | Secret Broker | Artifact Registry | Scanner/Evidence | Signing | Production |
|---|---|---|---|---|---|---|---|
| PR validation | Read PR snapshot | Read allowlisted dependencies | None | None | Submit scan if policy requires | None | None |
| Protected build | Read protected commit | Read pinned dependencies | Read-only token if needed | Write candidate namespace | Does not self-issue gate | None | None |
| Image scan | Source not needed if scanning image | None | None | Read specific digest | Write dedicated report | None | None |
| Policy evaluation | None | None | None | Read metadata/digest | Read report, write decision | None | None |
| Signing | None | None | No manual secret retrieval | Read subject digest, attach signature | Read gate decision | Sign exact digest | None |
| Promotion | None | None | None | Promote digest | Read verification evidence | Verify signature | None |
| Production deploy | None | None | Scoped runtime/deploy credentials | Read promoted digest | Verify gate/provenance | Verify signature | Deploy approved release |

This is the target matrix. If a job holds broader permissions, document the principal, resource, action, duration, and rationale; then determine whether it can be narrowed using job-scoped tokens or separate services.

## 13. Analyzing the Untrusted PR Flow

A PR can modify source, tests, build scripts, package manifests, and sometimes workflows. A test step can execute commands controlled by the PR. Therefore, the PR runner must be treated as an environment that can be compromised for the duration of the job.

Check the following points:

- Does the PR runner receive repository/org secrets?
- Does the PR runner hold tokens with write access to repositories or registries?
- Can a PR job request an OIDC token with a release audience/subject?
- Do runners share hosts, workspaces, Docker sockets, or caches with release jobs?
- Can a PR modify workflows to add data upload steps or change output paths?
- Can the job access metadata services, cloud identity endpoints, or internal networks?
- Is an artifact from a PR executed or used as a release input by a downstream protected job?

Target model: PR jobs run in ephemeral runners with no privileged secrets, no shared writable cache with release jobs, and no route to the production control plane, and they produce only results/artifacts classified as untrusted candidates.

## 14. Analyzing Workflow Definitions as Security Inputs

A workflow is code that controls runners, permissions, actions/plugins, secret access, and artifact publication. Application source is not the only input requiring review.

In the workflow inventory, record:

- Repository/path and commit revision of the workflow.
- Trigger types and branch/tag/PR filters.
- Referenced reusable workflows or external actions.
- Default permissions and per-job permissions.
- Secrets/contexts exposed to which steps.
- Runner labels/pools and isolation levels.
- Conditional expressions that could skip gates.
- Artifact/cache read/write paths.
- Environment approvals and deployment protection rules.

Release workflows should come from reviewed protected revisions. Pin actions/dependencies by managed versions or digests; prevent PR code from altering policies or privileged workflows within the same run that holds production permissions.

## 15. Tracking Dependencies and Caches as Data Flows

Dependencies can come from public registries, private registries, git URLs, submodules, action marketplaces, or build plugins. Caches can store downloaded packages, compiler outputs, and sometimes unintended credentials/configs.

For each dependency source, record:

- Source registry/host and owner.
- Package/module/action name, version, and digest.
- Lockfile or manifest revision.
- Authentication method and principal.
- Job read/write permissions.
- Cache key, namespace, trust scope, and retention.
- Checksum/signature/provenance verification mechanisms.

Do not use caches written by untrusted PRs in release builds without validation and namespace separation. Do not cache home directories or auth configs merely to speed up builds.

## 16. Secret and Credential Lifecycle Model

Draw the secret broker as a separate trust service. Specify who requests credentials, issuance conditions, audience, scope, TTL, usage, and where credentials can appear.

Example desired flow:

1. The release runner receives a workload identity token from the CI control plane.
2. The token is issued with an issuer, audience, and subject bound to the protected repo/workflow/job.
3. The secret broker verifies claims and policy.
4. The broker issues short-lived credentials scoped only to read the dependency registry or write candidate artifacts as needed.
5. The job uses the credential through a mechanism that does not log it to command lines/logs.
6. The credential expires or is revoked after the job.

Do not write token values into diagrams or documentation. Record secret references, credential classes, scopes, and TTLs. PR runners must not be able to obtain release credentials simply by changing workflow inputs or self-declaring a branch name.

## 17. Separating Build Identity and Signing Identity

The builder produces the artifact; the signer attests to the digest. If the same job can both build arbitrary code and read signing keys, signing can be abused by malicious source code.

Target design:

- The builder identity only has permission to create candidate artifacts and write provenance inputs/outputs.
- The signing service holds keys inside KMS/HSM or a separate signing boundary.
- The signing service verifies source/workflow/builder identities and the gate decision.
- Signing requests must specify an exact digest, not a mutable tag.
- The signer does not execute scripts supplied by the repository.
- Signatures and attestations are stored with subject digest, issuer, and signer identity.

When using keyless signing/OIDC, you must still check issuer, subject, audience, workflow identity, and trust policy. Keyless does not mean identity controls are unnecessary.

## 18. Verifying Reports and the Policy Gate

Scanner reports must be bound to the released target. For container images, the target is typically the image digest; for source scans, the commit SHA; for IaC, the plan/snapshot digest.

The policy gate must verify:

- Producer/scanner identity and tool version.
- Report schema, content digest, and completion status.
- Target digest/commit matches the request.
- Coverage and freshness meet policy.
- Findings are evaluated using the current policy revision.
- Exceptions, if any, have a valid owner, scope, expiry, and approval.
- Gate decisions are issued by a separate identity with an ID and audit record.

If a report is missing, a scanner fails, or targets mismatch, the decision is `UNKNOWN`/`HOLD`; do not infer a pass from zero findings. Gate decisions must be bound to a specific artifact digest and action such as `sign`, `promote`, or `deploy`.

## 19. Verifying Artifacts and Promotion

The artifact registry is a critical trust boundary because it stores inputs deployed to runtime. Separate candidate, staging, and production namespaces if required by the architecture, and restrict mutation permissions.

Verify:

- The builder only writes candidate artifacts scoped to the run/job.
- Tags are not treated as immutable identifiers.
- Digests are computed from content and recorded in the manifest.
- Signature/provenance subjects match the digest.
- Promotion preserves the digest if only moving between registries/channels.
- If a transform changes the digest, new lineage and evidence are generated.
- The deployment controller pulls the exact approved digest.
- Registry audits log push, pull, retag, delete, and promotion events.

Do not rebuild at the promotion step if the requirement is to move the same tested/scanned artifact into production. If a rebuild is needed, it produces a new artifact and requires corresponding scans, provenance, and gate checks.

## 20. Approval and Production Deployment Model

Approval is a decision with identity and scope, not merely an unaudited button click. Identify the approver, change reference, artifact digest, environment, and timestamp.

The deployment controller must verify:

- The gate decision is still valid and permits that action/environment.
- Signatures/provenance are valid per trust policy.
- The bundle manifest references the verified digest.
- The approver is authorized and does not violate separation of duties.
- Target cluster/account/namespace is accurate.
- Deployment identity has least privilege.
- Rollout/post-deploy checks are recorded.
- Runtime resolved the exact digest, not merely a tag.

Do not let an application build job hold direct permissions to modify production if that responsibility can be delegated to a dedicated deployment controller.

## 21. Analyzing Trust Boundaries Using Inspection Questions

For each boundary TB1–TB8, answer the same set of questions:

1. What data crosses the boundary?
2. Which principal/producer does the data come from?
3. How does the consumer authenticate the producer?
4. How is the data validated, sanitized, or verified?
5. What permissions does the principal hold after crossing?
6. Can the data be replayed, modified, substituted, or redirected?
7. What evidence/audit logs are generated?
8. If validation fails, what is the next action?

Explicitly mark `UNKNOWN` if no evidence is available yet. A boundary without a verified control must be flagged as a gap, not colored "trusted" by assumption.

## 22. Sample Threat Analysis for Each Boundary

| Boundary | Scenario | Potential Impact | Questions/Controls to Verify |
|---|---|---|---|
| TB1 | Contributor submits PR containing malicious script | Code executes in CI | Review policy, fork restrictions, no secrets |
| TB2 | Forged event or misinterpreted ref | Workflow runs with unintended source | Webhook signature, repo/ref/commit validation |
| TB3 | Overly broad job token or reused runner | CI privilege abuse or reading another job's data | Job-scoped token, ephemeral runner, cleanup |
| TB4 | PR runner accesses release cache/secrets | Credential theft or cache poisoning | Pool separation, cache namespace, egress control |
| TB5 | Dependency replaced or artifact retagged | Building/deploying unverified content | Lock/digest pinning, registry ACL/audit |
| TB6 | Forged report or stale report reused | False gate pass | Producer identity, target digest, freshness, schema |
| TB7 | Signing service signs unapproved digest | Forged trusted artifact | Decision-bound signing, signer isolation |
| TB8 | Deployment uses mutable tag or wrong environment | Unintended release | Approval scope, digest verification, controller audit |

These are threat prompts for investigation, not assertions that the sample system currently contains these vulnerabilities.

## 23. Exercise 1: Draw the Data Flow Diagram

**Task:** Create a diagram containing at least SCM, CI control plane, PR runner, release runner, dependency registry, secret broker, builder, artifact registry, scanner, evidence store, policy gate, signing service, deployment controller, and runtime.

Requirements:

- Draw the PR flow and protected release flow separately.
- Place trust boundaries TB1–TB8.
- Assign Flow IDs starting from F01 for every major data flow.
- Label data types on every arrow.
- Use distinct styles for control flow, data flow, and identity/token flow.
- Show where logs/audits/evidence are generated.
- Show error paths when the scanner, registry, or secret broker fails.

**Pass criteria:** A reviewer can trace from source commit to image digest, report, signature, and deployment without guessing hidden flows.

## 24. Exercise 2: Build the Identity Map

**Task:** Using identities I01–I13 or equivalent IDs, document the principal for each operation.

For each job/service, fill in:

- Issuer and identity type: user, service account, workload identity, or runner identity.
- Subject/audience or resource scope if using OIDC.
- Permissions/actions: read, write, sign, promote, deploy, or approve.
- Credential lifetime and revocation mechanism.
- Resources accessible to the principal.
- Authoritative source for auditing the operation.

Flag every case where a single principal can both build an artifact and sign it, execute untrusted code and read secrets, or request and self-approve production deployment.

## 25. Exercise 3: Build the Detailed Data Flow Table

Complete the following table for at least 12 flows. Each row must specify controls at the source, in transit, and at the destination.

| Flow ID | Data Class | Producer Identity | Consumer Identity | Transport/Storage | Validation | Audit Evidence |
|---|---|---|---|---|---|---|
| F01 | Trigger metadata | SCM webhook | CI control plane | Signed webhook | Signature, repo/ref validation | Event ID, signature result |
| F03 | Source snapshot | SCM | PR/release runner | Checkout protocol | Commit/ref verification | Checkout commit, runner ID |
| F05 | Identity assertion | CI workload | Secret broker | OIDC exchange | Issuer/audience/subject | Token exchange audit |
| F08 | Artifact | Builder | Artifact registry | Registry API | Digest, producer identity | Push event, digest |
| F10 | Scan report | Scanner | Evidence store | Authenticated API/object upload | Schema, target, digest | Report ID, validation status |
| F12 | Gate decision | Policy evaluator | Signing service | Authenticated API | Decision scope and expiry | Decision ID, policy revision |
| F16 | Deployment spec | Deployment controller | Runtime API | Cluster control plane | Signature, digest, target | Deployment ID, resolved image |

Example rows are only a starting point. Add cache, logs, approvals, provenance, promotion, and rollback per your chosen design.

## 26. Exercise 4: Identify Sensitive Data Paths

Mark every flow that may contain:

- Secret values or credential references.
- Source snippets, diffs, or private dependency metadata.
- Internal URLs, hostnames, IPs, account IDs, or cluster metadata.
- Build arguments, environment variables, or command outputs.
- Scan findings and raw reports.
- Signatures, attestations, and deployment manifests.

For each flow, specify classification, redaction/minimization, encryption, access policy, retention, and who is permitted to export it. Do not put real secret values in diagrams; use placeholders and secret references.

## 27. Exercise 5: Verify Runner Isolation

Compare the PR runner with the release runner:

| Attribute | PR Runner | Target Release Runner |
|---|---|---|
| Source | PR/fork snapshot | Protected commit |
| Workflow | Potentially influenced by PR | Protected workflow revision |
| Lifetime | Ephemeral | Ephemeral or dedicated build environment |
| Secrets | No privileged secrets | Short-lived, specifically scoped credentials |
| Registry | Read allowlisted inputs if needed | Read dependencies, write scoped candidate outputs |
| Network | Restricted egress | Egress allowlist per build requirements |
| Workspace/cache | Isolated, no shared writable state | Dedicated namespace and controlled cache |
| Production access | None | None directly; delegated to deployment controller |

Highlight actual discrepancies and explain any exceptions. Inspect Docker sockets, host mounts, metadata endpoints, privileged containers, shared caches, and runner registration tokens.

## 28. Exercise 6: Verify the Secret Flow

Draw the sequence for a release job needing to read a private dependency registry:

1. The CI control plane confirms the workflow revision and job context.
2. The runner receives a job-scoped workload identity.
3. The runner requests an OIDC assertion with the appropriate audience.
4. The secret broker verifies issuer, subject, audience, repository, ref, and environment.
5. The broker issues a short-TTL read-only token.
6. The package manager uses the token via a credential helper or stdin.
7. Log filters prevent the token from appearing in stdout/traces.
8. The token expires/is revoked after the job; audit records principal and scope.

Answer: If an attacker controls a PR workflow, can they request the same token? Which conditions prevent that? Can `ref`, `environment`, or `audience` be altered to escalate privileges?

## 29. Exercise 7: Verify Artifact Lineage

Select a hypothetical image and trace:

`repository + commit + workflow revision → build run/job → dependency materials → builder identity → image digest → SBOM/scan report → policy decision → signature/provenance → promotion → deployment ID → runtime digest`.

At each step, record the ID and digest. If only a tag or filename exists, flag it as missing evidence. If promotion alters content, record input/output transform digests and require new evidence.

## 30. Exercise 8: Test Simulated Attack Scenarios

Do not attack real systems. Use diagrams, synthetic data, and policy tests to evaluate the scenarios:

**Scenario A — PR workflow requests release secrets:** identify the boundary where the request is blocked; check OIDC subject/audience and secret broker policies.

**Scenario B — PR runner writes cache read by release runner:** identify cache namespace and producer trust; propose cache separation or digest/source verification.

**Scenario C — Scanner job exits 0 but report is missing:** identify who issues the gate decision; the result must be `HOLD`/`UNKNOWN`.

**Scenario D — Image tag is moved after scanning:** determine whether the deployment controller uses tags or digests; require digest pinning and registry auditing.

**Scenario E — Build job directly invokes signing key:** identify where signing authority resides; move signing to an independent service that verifies provenance and gate decisions.

**Scenario F — Deployment uses an artifact with a different digest than approved:** identify where digests are compared and the action on mismatch; it must block rollout and emit an audit event.

For each scenario, document preconditions, entry point, abused data/permissions, impact, preventive/detective controls, and evidence proving the control works.

## 31. Threat Modeling Question Set

Apply STRIDE or the organization's threat modeling framework. For each component, examine:

| Category | Pipeline Questions |
|---|---|
| Spoofing | Who can spoof an actor, runner, scanner, builder, or deployment identity? |
| Tampering | Who can modify source, workflows, dependencies, reports, artifact tags, or manifests? |
| Repudiation | Can you prove who triggered, approved, signed, promoted, and deployed? |
| Information disclosure | Which logs/caches/notifications could leak secrets, source, paths, or reports? |
| Denial of service | Can the scanner, registry, runner pool, or evidence store be overwhelmed? |
| Elevation of privilege | Can PR code obtain release or production tokens/permissions? |

Do not force every threat into a single label if another model fits better. What matters is traceability from threat to control, owner, and evidence.

## 32. Required Deliverables

A team completing this exercise must submit the following deliverables:

1. **Data flow diagram:** including components, actors, flows F01…, and trust boundaries TB1….
2. **Identity map:** actor/workload identities, issuers, audience/subject, scopes, and TTLs.
3. **Permission matrix:** read/write/sign/promote/deploy/approve permissions per job.
4. **Data classification map:** source, secrets, dependencies, reports, artifacts, and deployment metadata.
5. **Threat register:** at least six scenarios, impacts, controls, owners, and residual risks.
6. **Evidence map:** events/reports/digests/decisions/signatures/deployment records to retain.
7. **Remediation plan:** priority, owner, due date, and completion criteria.

Each deliverable must state assumptions and unknowns. A polished diagram that omits permissions and evidence is not considered complete.

## 33. Grading Rubric

| Criterion | Weight | Pass Criteria |
|---|---:|---|
| Components and data flows | 20% | End-to-end path from SCM to runtime complete, distinguishing control/data/identity flows |
| Trust boundaries | 20% | Boundaries have clear rationale, threats, and specific validation controls |
| Identities and permissions | 20% | Every job/service has a principal and scope; PR/release separated |
| Artifact lineage/evidence | 20% | Digests, reports, gates, signatures, and deployments accurately linked |
| Threat analysis/remediation | 15% | Includes scenarios, impacts, controls, owners, and residual risks |
| Clarity and auditability | 5% | Diagrams/tables have consistent IDs, unknowns, and evidence sources |

Do not award full marks if the PR runner holds privileged secrets, signing keys live in jobs executing untrusted source, or production deployment fails to verify artifact digests.

## 34. Sample Threat Register

Use the following table to record analysis results:

| Threat ID | Boundary/Asset | Scenario | Impact | Preventive Control | Detective Evidence | Owner | Residual Risk |
|---|---|---|---|---|---|---|---|
| T01 | TB4 / secret broker | PR job requests release credentials | Credential compromise | OIDC subject/audience restriction, no PR secrets | Token exchange deny audit | Platform security | Record after review |
| T02 | TB5 / dependency cache | PR cache poisons release build | Build integrity | Cache namespace separation, digest validation | Cache producer/read audit | Build platform | Record after review |
| T03 | TB6 / scanner | Missing report treated as clean | Unsafe artifact release | Independent evidence validator, fail closed | Gate decision and missing report event | Product security | Record after review |
| T04 | TB7 / signing | Builder signs arbitrary digest | Forged trusted artifact | Isolated signer, gate-bound request | Signing audit and attestation | Release security | Record after review |
| T05 | TB8 / deployment | Mutable tag resolves to unexpected image | Wrong code in production | Digest pinning and admission verification | Runtime resolved digest | SRE | Record after review |

Add system-specific threats. Do not leave "Record after review" in the final submission; each residual risk needs an owner and a remediation or authorized acceptance plan.

## 35. Sample Evidence Map

| Stage | Evidence | Authoritative Source | Correlation Key | Verification |
|---|---|---|---|---|
| Trigger | Event ID, actor, repo/ref | SCM/CI control plane | Event ID, run ID | Signature, repo/ref validation |
| Checkout | Actual commit, workflow revision | CI checkout/control plane | Run/job ID | Commit/ref match |
| Build | Builder identity, materials, output digest | Builder/provenance service | Run/job/attempt, digest | Provenance validation |
| Scan | Report, tool version, coverage, target | Scanner/evidence store | Report ID, target digest | Schema/integrity/target |
| Gate | Decision, policy revision, exception | Policy service | Decision ID, digest, action | Scope/expiry/issuer |
| Sign | Signature/attestation | Signing service | Subject digest | Trust root, signer identity |
| Promote | Source/destination, digest, actor | Registry audit | Promotion ID, digest | Digest preserved |
| Deploy | Approval, deployment ID, resolved digest | Deployment control plane | Bundle/digest, environment | Approval and runtime match |

If an evidence source is merely a log printed by the job itself, mark that source as supporting evidence rather than an authoritative decision.

## 36. Sample Remediation Plan

| Priority | Gap | Change | Owner | Completion Evidence |
|---|---|---|---|---|
| P0 | PR runner can read release secrets | Separate runner pools and fix OIDC trust policy | Platform security | Negative test proving PR subject is denied |
| P0 | Release deploys via mutable tag | Pin digest in release manifest and admission check | Release engineering | Runtime digest matches approved digest |
| P1 | Scanner report not bound to target digest | Add report schema/validator | Product security | Mismatch test blocked by gate |
| P1 | Build job holds signing permissions | Separate signing service and decision-bound requests | Security engineering | Build principal cannot sign directly |
| P2 | Cache shared between PR and release | Separate namespaces and control producers | Build platform | Poisoned cache test does not affect release |

Prioritize based on the ability to pivot from untrusted input into high privilege and on production impact. Adjust owners and due dates to match the actual organization.

## 37. Example Least-Privilege Permission Configuration

The YAML snippet below is a vendor-neutral conceptual model for discussion, not a configuration ready to run directly on a specific CI vendor:

```yaml
workflow:
  default_permissions:
    repository_contents: read
    packages: none
    deployments: none
    id_token: none

  jobs:
    pull_request_validation:
      runner_pool: untrusted-ephemeral
      permissions:
        repository_contents: read
        packages: read_public_or_allowlisted
        id_token: none
        deployments: none

    protected_build:
      runner_pool: protected-ephemeral
      source_ref: protected_commit_only
      permissions:
        repository_contents: read
        packages: read
        artifact_candidate: write_scoped_to_run
        id_token: request_scoped_identity
        deployments: none

    release_signing:
      runner_pool: isolated_release
      permissions:
        artifact_digest: read_specific_subject
        gate_decision: read_specific_decision
        signing_request: submit_approved_digest_only
        repository_contents: none
        deployments: none

    production_deploy:
      actor: deployment_controller
      permissions:
        artifact_digest: read_promoted_subject
        environment: deploy_after_approval
        signing_evidence: verify
```

Field names and permissions are illustrative only. A real system must map them to the actual permission model, verifying default deny, inheritance, token audience, runner labels, and enforcement mechanisms. Do not copy this configuration into production without review.

## 38. Example Digest-Bound Gate Decision

A gate decision must be bound to a subject and allowed actions:

```json
{
  "decision_id": "gate-2026-0042",
  "subject": {
    "artifact_digest": "sha256:<image-digest>"
  },
  "evidence": {
    "report_ids": ["sast-42", "sca-42", "image-scan-42"],
    "provenance_ref": "attestation://build-42"
  },
  "policy": {
    "id": "production-release",
    "revision": "v7"
  },
  "allowed_actions": ["sign", "promote-to-staging"],
  "decision": "PASS",
  "issued_by": "policy-evaluator",
  "expires_at": "<policy-defined-expiry>"
}
```

This is a sample record. Do not apply a `PASS` decision across all environments/actions if policy only approved staging. Production may require separate approval and additional policy checks. If the digest changes, this decision no longer applies.

## 39. Common Mistakes When Modeling Pipelines

- **Drawing jobs without principals:** you cannot tell who holds which permissions.
- **Merging PR and release runners:** ignores differences in source trust levels.
- **Drawing secrets like ordinary config files:** hides issuer, scope, TTL, and where credentials appear.
- **Using tags instead of digests:** cannot prove the scanned artifact is the deployed artifact.
- **Treating empty reports as clean:** ignores execution failures, coverage gaps, and target mismatches.
- **Combining builder and signer:** one job can both generate and certify its own output.
- **Ignoring caches, reusable workflows, and actions:** obscures other code/dependency sources.
- **Omitting log/evidence flows:** makes it impossible to investigate who did what and where evidence resides.
- **Not modeling error/override paths:** fail-open behavior can hide in workflow conditionals.
- **Marking boundaries without validation:** the diagram shows wishful thinking rather than real controls.

## 40. How to Conduct Cross-Team Reviews

Hold a short review session with representatives from application, platform, security, and SRE teams. Each group examines one perspective:

- Application team: source, workflows, build inputs, and ownership.
- Platform team: runners, CI control plane, caches, registries, and workload identities.
- Security team: secrets, scanners, policy gates, signers, and evidence.
- SRE/release team: promotion, approvals, deployment controllers, and runtime.

Ask each reviewer to point out at least one flow they own, one boundary they control, one permission they grant, and one evidence source they can provide. Any disagreements over ownership or semantics are recorded as action items.

## 41. Lab Completion Checklist

Before concluding, verify:

- [ ] The diagram includes SCM, CI control plane, runners, dependencies, secrets, builder, registry, scanner, gate, signer, and deployment.
- [ ] PR/untrusted flows are separated from protected release flows.
- [ ] Control, data, and identity/token flows are distinguished.
- [ ] Every major flow has a Flow ID, producer, consumer, and data class.
- [ ] Trust boundaries have IDs, rationales, and validation controls.
- [ ] Every job/service has an identity and permission scope.
- [ ] Secret flows specify issuer, audience/subject, TTL, usage, and revocation lifecycle.
- [ ] Caches and dependencies specify source, version/digest, and trust scope.
- [ ] Artifact lineage connects source commit to deployment digest.
- [ ] Scan reports and gate decisions bind to the exact target/action.
- [ ] Signing identity is separated from untrusted build code.
- [ ] Production deployment verifies approval, signature, and digest.
- [ ] The threat register includes owners and residual risks.
- [ ] The evidence map identifies authoritative sources and audit records.
- [ ] Unknowns are recorded as questions/action items rather than assumed.

## 42. Application Principles

Model the pipeline from SCM event to runtime using numbered data flows while showing control and identity/token flows separately. Place trust boundaries wherever owner, principal, trust level, or privilege changes; for each boundary, document the traversing data, producer, consumer, validation, permissions, and audit evidence. Separate PR runners from protected release runners, separate builders from signers, and issue credentials via workload identities with explicit audience, subject, scope, and TTL.

Track artifacts by digest from build through scan, gate, signature, promotion, and deployment. The security gate must validate report integrity and exact target matching; the deployment controller must verify the actual digest. When evidence for a flow or permission is lacking, record `UNKNOWN` and assign an owner to verify it. The resulting diagrams, identity map, permission matrix, threat register, and evidence map serve as the foundation for architecture reviews, control testing, and remediation prioritization in CI/CD pipelines.
