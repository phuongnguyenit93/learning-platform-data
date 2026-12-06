# Isolating Build Tasks from Resource-Provisioning Tasks

## 1. Why Should a Build Pipeline Not Hold Production Provisioning Privileges?

A developer creates the `orders-api` service from an **Internal Developer Platform (IDP)**. The template generates a repository and a CI workflow. When a pull request opens, the runner checks out source, installs dependencies, runs tests, builds an image, and pushes the artifact. Then the same workflow uses a token authorized to create databases, register services, grant IAM roles, and deploy to Kubernetes.

At first glance, this looks like convenient automation: one pipeline taking code all the way to production. Yet there is a trust-boundary flaw. **Source code and dependencies in a pull request are potentially untrusted inputs**, whereas resource provisioning carries high-impact authority. If PR code executes inside a job holding provisioning tokens, a malicious change can read credentials from the environment, call cloud APIs, create out-of-scope resources, or alter production infrastructure.

Signing the image or adding a scanner does not solve this. Even if the final artifact carries a valid signature, **the runner that built it may have held excessive privileges while running untrusted code**. Likewise, if a resource-provisioning task runs a template- or repo-provided shell script under an admin token, a golden path can turn self-service into a privilege escalation route.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, an IDP is designed as **an internal product** helping developers self-create services, provision resources, and deploy via *golden paths*, anchored on a service catalog, templates, self-service APIs, guardrails, platform operations, and developer experience metrics. Consequently, the platform must design **two execution planes with distinct trust levels and privileges**:

- **Build/validation tasks:** process source, dependencies, template outputs, and build scripts; treat inputs as untrusted by default, use isolated runners, short-lived credentials, and zero production provisioning rights.
- **Provisioning/privileged tasks:** interact with cloud, clusters, IAM, databases, repositories, and the platform control plane; accept validated, policy-checked, approved structured requests, using narrow per-operation identities.

**Central principle:** build code must never acquire resource-provisioning privileges merely by sitting in the same pipeline. Builds produce **artifacts and evidence**; a separate control plane verifies requests and issues grants for a **provisioner** to execute side effects. The link between the two must pass through verifiable data contracts, never shared tokens or wide-privilege scripts.

### Learning Outcomes

After this lesson, you will be able to:

1. Identify risks when untrusted build code and privileged provisioning share runners, tokens, or networks.
2. Design trust boundaries between the source/build plane and the resource control plane.
3. Separate runners, identities, filesystems, networks, caches, secrets, and artifact handoffs.
4. Build a provisioning broker accepting structured intents, enforcing policies, and issuing short-lived grants.
5. Design plan/approve/apply workflows with idempotency, audits, concurrency controls, and cleanup.
6. Protect multi-tenant IDPs against cross-team access, confused deputies, and privilege escalation.
7. Test negative cases, runner compromises, partial provisioning, and privilege revocation.
8. Measure isolation, reliability, and time for developers to receive usable resources.

## 2. Distinguishing Build, Release, and Provisioning

These activities often sit side by side in pipelines yet hold **different goals and privilege levels**.

| Activity | Goal | Primary Inputs | Typical Required Privileges |
| --- | --- | --- | --- |
| **Build/validate** | Check source, run tests, create artifacts | Code, dependencies, build configs | Read source/registries; write outputs to workspace/artifact staging |
| **Release/publish** | Publish immutable artifacts and evidence | Approved source revision, build output | Publish to allowed namespaces, sign/attest on trusted pipelines |
| **Provision/apply** | Create/modify/delete resources and capability bindings | Validated intent, plan, approval | Target-scoped cloud/platform/IAM permissions |
| **Deploy/reconcile** | Roll out artifacts to environments and observe state | Artifact digest, deployment spec | Environment/service-scoped deploy rights |
| **Operate/cleanup** | Tune, back up, rotate, decommission | Resource identity and operation policy | Dedicated operational rights, risk-based audit/approval |

**Build is not release.** A PR can build for checks without meeting release criteria. **Release is not provision.** Released artifacts do not need database-creation or IAM-altering rights. **Provisioning should not execute arbitrary source code** just to make a handful of cloud API calls.

### Service Workflow Example

- PR job: compile, unit test, SAST/SCA, produce test artifacts; zero cloud admin tokens.
- Trusted release job: build from approved commits, emit digest, SBOM/provenance/signature, and publish artifact.
- Provisioning workflow: accept database request via IDP API, verify owner/quota/policy, generate plan, execute via adapters.
- Deployment workflow: verify digest and release evidence, deploy into authorized namespace/service.

You can use a single CI/CD orchestrator to schedule jobs, yet **each job needs its own identity, runner, secrets, and permissions**. Sharing a CI product does not mean sharing a security boundary.

## 3. Threat Model: What Happens When Both Planes Share Privileges?

Suppose a workflow holds a `cloud-admin` token and runs `npm install` on PR source. A package with a malicious install script can read environment variables or the filesystem, then exfiltrate the token or invoke cloud APIs. Attackers need not compromise the CI server itself; executing pipeline code inside an over-privileged context suffices.

| Attack Vector | Cause | Potential Consequence |
| --- | --- | --- |
| **Credential theft** | Build runner holds provisioning tokens | Unintended creation/modification/deletion of cloud resources |
| **Command injection** | Template input concatenated into privileged shell scripts | Arbitrary commands inside privileged jobs |
| **Dependency compromise** | Package install/build scripts run alongside credentials | Secret exfiltration or artifact tampering |
| **Runner persistence** | Workspaces/caches/daemons reused across jobs | Malware persists across builds |
| **Cache poisoning** | Untrusted PR cache reused by trusted release jobs | Swaps binaries/dependencies or tools |
| **Artifact substitution** | Build output/tag swapped between scan and deploy | Deploys unevaluated artifacts |
| **Confused deputy** | Provisioner uses broad service account on client-chosen target | Creates resources for other teams |
| **Cross-tenant access** | Failing to bind identity to service/team/environment | Reads or alters another tenant's resources |
| **Network pivoting** | Runner has egress to control plane/metadata endpoints | Reaches internal services or cloud metadata |
| **Approval bypass** | Build job submits apply request and self-marks approved | Bypasses reviewers and guardrails |
| **Partial failure abuse** | Non-idempotent provisioning retries | Creates duplicate resources, inflates cost, or strands grants |
| **Cleanup failure** | Temporary resources lack TTL/owner | Orphaned resources accumulate ongoing costs |

### Assets to Protect

- Cloud credentials, Kubernetes service accounts, signing keys, workload identities.
- Control plane APIs, policy bundles, quotas/budgets, and approval records.
- Artifact registries, build caches, provenance/SBOMs, and release metadata.
- Repositories, service catalog, tenant/team ownership.
- Production data, IAM policies, networks, databases, and secret stores.
- Audit trails, operation state, and resource inventories.
- Runner hosts, container runtimes, build workers, and orchestrator credentials.

**Assume PR source, dependency scripts, template inputs, and generated code can be malicious.** Trust grows only as revisions, publishers, reviews, and build paths satisfy explicit conditions. Never assume all internal repositories are safe by default.

## 4. Two-Plane Architecture: Untrusted Build Plane and Privileged Control Plane

~~~mermaid
flowchart TD
    Dev["Developer / Pull Request"] --> Git["Source Repository"]
    Git --> BuildCtl["Build Orchestrator"]
    BuildCtl --> Runner["Ephemeral Isolated Build Runner"]
    Runner --> Tests["Tests / SAST / SCA"]
    Runner --> Artifact["Artifact + digest"]
    Tests --> Evidence["Scan evidence"]
    Artifact --> Evidence
    Evidence --> Registry["Artifact Registry / Evidence Store"]
    Registry --> Verify["Release / Artifact Verifier"]
    Dev --> API["IDP Self-service API"]
    API --> Auth["Identity + Authorization"]
    Auth --> Intent["Validated Capability Intent"]
    Intent --> Policy["Policy / Quota / Approval"]
    Policy --> Plan["Plan / Change Preview"]
    Plan --> Approve["Approval when required"]
    Approve --> Queue["Durable Provisioning Workflow"]
    Queue --> Broker["Privileged Provisioning Broker"]
    Broker --> Adapter["Scoped Resource Adapter"]
    Adapter --> Infra["Cloud / Kubernetes / IAM / DB"]
    Verify --> DeployGate["Deployment Admission"]
    DeployGate --> Runtime["Runtime / GitOps"]
    Queue --> Audit["Operation State + Audit"]
    Broker --> Audit
    Runtime --> Audit
~~~

This is a logical diagram; components may live across different services or orchestration platforms. Non-negotiable principles:

- Build runners hold no production provisioning credentials.
- Provisioners never check out and run arbitrary PR source scripts.
- Artifacts and evidence cross via **digest-bound handoffs**.
- Provisioners receive schema-backed intents, never arbitrary shell commands.
- Privileges derive from identity, service ownership, environment, and policy.
- Every side effect carries an operation ID, audit, retry semantics, and cleanup plan.
- Deployment admission verifies artifacts and targets independently from builds.

### Do Not Split Into Microservices at Any Cost

Smaller systems can share a control-plane process or workflow engine while preserving **boundaries in identity, execution environment, API contracts, and permissions**. Splitting processes while sharing the same admin token, wide network, and writable filesystem achieves no meaningful isolation.

## 5. Trust Boundaries Defined by Data and Privileges, Not Job Names

A job named `build` may still hold publish or deploy tokens; a job named `provision` may run template scripts. Naming does not create boundaries.

### Four Questions at Every Boundary

1. **Who initiates?** Human identity, CI workload, GitOps controller, or service account?
2. **What data crosses?** Source, artifact digest, plan, manifest, secret reference, or free-form script?
3. **Which privileges travel along?** Read/write, cloud role, repo scope, network, secrets, and TTL?
4. **Who executes?** Runner, broker, provider adapter, controller, or external service?

| Boundary | Permitted Across | Must Be Blocked |
| --- | --- | --- |
| PR → build runner | Source revision, build config, fixtures | Production secrets, admin tokens, host mounts |
| Build runner → artifact store | Artifact outputs, scan results, provenance requests | Credentials able to overwrite released artifacts |
| Release verifier → release record | Verified digests and evidence references | Self-declared metadata used as evidence |
| Developer/CI → IDP API | Schema-validated intent, target, request identity | Shell commands and self-declared actors |
| IDP API → provisioner | Validated plan, policy decision, scoped grant | Raw source repositories or user tokens |
| Provisioner → provider | Resource/action-scoped API calls | Shared admin rights and unverified targets |
| Runtime → audit | Operation/action/result metadata | Unneeded secrets and sensitive payloads |

**Never pass credentials across boundaries as ordinary data.** When a step truly needs a token, issue one tailored to the workload identity, audience, scope, and expiration.

## 6. Choosing Build Runner Isolation Levels

Build runners handle potentially untrusted code. Isolation choices depend on threat models, workload sensitivity, and available infrastructure.

| Model | Characteristics | Suitable When | Limitations to Evaluate |
| --- | --- | --- | --- |
| **Shared long-lived worker** | Jobs share host/workspace | Only very narrow, equal-trust jobs | Persistence, cross-job contamination, caches, and credentials |
| **Ephemeral container** | Fresh container per job | Standard workloads needing speed | Shared kernel; mount/capability configs are critical |
| **Ephemeral VM** | Dedicated VM per job, short lifecycle | Higher isolation, cross-team/external code | Cost, boot latency, image maintenance |
| **MicroVM/sandbox runtime** | Lighter boundary than traditional VMs depending on implementation | High-risk multi-tenant builds | Verify threat model and escape mitigations |
| **Dedicated runner pool** | Separate pools per trust tier | Sensitive workloads or private network needs | Cross-pool isolation, lifecycle, capacity |
| **Remote build service** | Builds execute in a separate service | Centralized toolchains and policies | Provider trust, data residency, identity, and egress |

### Selecting by Trust Tier

- PRs from untrusted contributors: ephemeral runners, zero secrets, restricted networking.
- Protected-branch builds: dedicated runners and workload identities publishing only to staging/artifact namespaces.
- Release signing: separate jobs receiving verified artifacts only, with bounded signing authority.
- Lower-trust plugin builds: stronger sandboxing, zero host credential mounts.
- Compliance workloads: dedicated runner pools, logs, retention, and network governance.

Never claim containers are always insecure or VMs always invulnerable. **Verify real isolation configurations**, including host mounts, privileged mode, kernel settings, daemon sockets, device access, namespaces, and seccomp/AppArmor/SELinux or equivalents.

## 7. Ephemeral Runners: Create, Execute, Destroy, and Prove Cleanup

Long-lived runners accumulate temp files, background processes, credential caches, package manager caches, and altered configs from previous jobs.

### Reference Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> ALLOCATED
    ALLOCATED --> INITIALIZED
    INITIALIZED --> RUNNING
    RUNNING --> COLLECTING_OUTPUTS
    COLLECTING_OUTPUTS --> DESTROYING
    RUNNING --> DESTROYING: timeout / cancel / failure
    INITIALIZED --> DESTROYING: initialization failure
    DESTROYING --> DESTROYED
    DESTROYING --> CLEANUP_FAILED
    CLEANUP_FAILED --> RETRY_CLEANUP
    RETRY_CLEANUP --> DESTROYED
~~~

### Required Conditions

- Runners boot from versioned images/toolchains with provenance.
- Each job gets its own workspace, identity, and execution ID.
- Never reuse writable filesystems or process namespaces across trust tiers.
- Issue credentials late and revoke/expire them early.
- Enforce timeouts, CPU/memory/disk/PID quotas, and log limits.
- Copy retained outputs to artifact/evidence stores prior to destruction.
- Cleanup runs even on cancellation, timeout, or worker crash.
- Failed cleanups trigger inventory alerts for operators.
- Trace runner ID → job → source revision → artifact digest.

**Ephemeral does not automatically mean clean.** If a runner creates disks, volumes, cloud resources, or credentials outside its own lifecycle, maintain dedicated cleanup controllers and inventories.

## 8. Keep Provisioning Secrets Out of Build Jobs

A simple rule: **build jobs do not need tokens to create databases or alter production IAM**. If current pipelines require such tokens, redesign the split of responsibilities.

### Commonly Mixed Credentials

| Credential | Job That May Need It | Recommended Scope Limit |
| --- | --- | --- |
| Source checkout token | PR/build | Read specific repository/commit |
| Dependency registry token | Build | Read required package namespaces |
| Artifact staging token | Build output | Write dedicated staging paths; cannot overwrite releases |
| Release signing identity | Trusted release job | Sign/attest verified artifacts |
| Provisioning identity | Privileged provisioner | Specific resource/action/team/environment |
| Deployment identity | Deploy controller | Specific namespace/service/environment |
| Cleanup identity | Cleanup controller | Delete only resources with valid owner/operation metadata |

### Practices to Avoid

- One token capable of reading source, publishing images, creating IAM, and deploying production.
- Secrets passed as environment variables to jobs running untrusted dependency installs.
- Long-lived developer tokens stored in CI.
- Runners mounting host credential files or unnecessary container runtime sockets.
- Cloud instance metadata credentials accessible to every process in the runner.
- Credentials lacking audience/TTL or per-job revocation.

If tests need access to a service for integration checks, use **mock/test identities** or narrow-scoped brokers. Never grant production credentials merely to run tests.

## 9. Short-Lived Workload Identities per Job and Operation

Workload identities bind permissions to **job/service identities** rather than shared static secrets. Identity helps only when trust policies validate the right claims.

### Claims Worth Binding

- Exact issuer/audience for the target service.
- Precise subject/workflow identity, avoiding broad wildcards.
- Repository/project and immutable revision or protected ref where applicable.
- Environment/job context and runner pool.
- Actor/requester when human-initiated.
- Short expiration and revocation mechanisms.
- Action/resource-bound permission scopes.

### Two Distinct Identities

**Build workload identity** reads source, dependency registries, and writes artifacts to staging namespaces. **Provisioning workload identity** calls capability brokers to provision a database for a specific service in staging after policy approval.

Build tokens should never talk directly to cloud providers. Provisioners need **dedicated identities**, issued per verified operation and resource target.

### Illustrative Claims Model

~~~json
{
  "iss": "https://issuer.example.internal",
  "aud": "idp-provisioning-broker",
  "sub": "workflow:platform/provisioner:environment:staging",
  "jobId": "job-6150",
  "operationId": "op-6150",
  "serviceRef": "team-commerce/orders-api",
  "environment": "staging",
  "exp": 1796112900
}
~~~

Values are illustrative, not real tokens. Never trust `serviceRef` or `environment` merely because they appear in claims; verifiers must validate signatures, issuer, audience, claims mapping, and backend request/approval bindings.

## 10. Artifact Handoff: Transfer Build Outputs, Not Runner Privileges

Post-build, runners should emit **artifacts and evidence** over an integrity-protected channel and terminate. Provisioners do not need to re-run scripts inside build workspaces.

### Handoff Contract

| Field | Purpose |
| --- | --- |
| Artifact kind/name | Output type: image, package, chart, bundle |
| Immutable digest | Identifies exact bytes |
| Source revision | Traces built source |
| Build identity/provenance | Proves builder/workflow against policy |
| SBOM/scan refs | Digest-bound inventory and check results |
| Signature/attestation refs | Verifiable evidence |
| Build status | Pass/fail/unknown and required checks |
| Producer/job ID | Audit linkage |
| Retention/expiry | Storage policy |
| Consumer eligibility | Permitted scopes/environments post-policy |

### Never Hand Off via Shared Workspaces

- Never mount the same writable directory between build jobs and privileged provisioners.
- Never let provisioners execute `./deploy.sh` from a PR-modified repo if arbitrary edits are possible.
- Never trust runner-emitted `buildSucceeded=true` without reliable CI attestations/records.
- Never use mutable tags as the sole linkage key.
- Never let build runners edit release records or approval states.

Provisioners or deployment controllers should fetch artifacts by **digest**, verify evidence, and act through governed schemas/adapters.

## 11. Separating Provisioning APIs from Shell Execution

A self-service API must not accept an arbitrary shell string and run it as cloud admin.

### Anti-Pattern

~~~http
POST /v1/admin/execute
Content-Type: application/json

{
  "command": "terraform apply -auto-approve && kubectl ..."
}
~~~

Such requests obscure resources, permissions, impacts, state, and rollback. Input validation becomes hard; clients can slip out-of-scope commands.

### Capability-Oriented Contract

~~~http
POST /v1/capability-requests
Authorization: Bearer <workload-token>
Idempotency-Key: orders-db-staging-184
Content-Type: application/json

{
  "capability": "managed-relational-database",
  "serviceRef": "team-commerce/orders-api",
  "environment": "staging",
  "intent": {
    "profile": "small",
    "storageGiB": 20,
    "dataClass": "internal"
  }
}
~~~

This is a design example. The backend resolves owner, tenant, quota, target, and permissions from trusted sources; the payload expresses only schema-allowed intent. Provisioning adapters pick appropriate Terraform/providers/APIs server-side.

### Why Structured APIs Are Better

- Policy understands **action, resource, and environment**.
- Plans/diffs can be generated prior to apply.
- Privileges can be granted solely for the specific capability.
- Operation IDs and retry semantics are supported.
- Outcomes can be audited and measured.
- Developer-submitted arbitrary code is never executed.
- Provider implementations can evolve behind a stable product contract.

## 12. Provisioning Broker: A Narrow-Privilege Execution Gate

A **provisioning broker** receives authenticated requests, checks permissions/policies, and dispatches narrow-scoped adapters.

### Broker Responsibilities

1. Authenticate actor/workload identity.
2. Resolve service ownership, team, environment, and resource scope.
3. Validate capability schema and domain invariants.
4. Check quotas, budgets, policies, network/data classifications.
5. Generate plans and surface impacts.
6. Require approvals when rules demand.
7. Persist durable operations and issue scoped grants.
8. Invoke constrained adapters.
9. Track outcomes, reconcile partial failures, and clean up.
10. Record audits and revoke grants upon operation completion.

### Adapters Must Not Become Generic Admin Proxies

Database adapters may hold permissions solely to create databases in designated projects/namespaces; IAM adapters may bind only allowlisted roles; repository adapters create repos only within team namespaces. If every adapter shares one admin credential, the broker is just an API facade over excessive privilege.

### Splitting Privileges by Capability

| Adapter | Suggested Minimum Permissions |
| --- | --- |
| Repository adapter | Create repos within verified team/namespace |
| Database adapter | Create/update DBs in authorized account/project/environment |
| Kubernetes adapter | Manage resources within scoped namespaces/clusters |
| IAM adapter | Bind allowlisted roles only; cannot invent admin policies |
| DNS adapter | Manage zones/records matching service ownership |
| Secret binding adapter | Create secret references/role bindings without returning plaintext secrets |
| Cleanup adapter | Delete resources carrying valid owner/operation metadata |

## 13. Plan/Preview: Showing Impact Before Granting Execution Rights

A database request may create subnets/security groups, instances, secret bindings, backup policies, and costs. Developers need to inspect the **plan**, and the platform must verify it before applying.

### What a Plan Should Surface

- Resource CREATE/UPDATE/DELETE/REPLACE actions.
- Service/team/environment and owner.
- Profile/size/region/retention and assumptions.
- Network/IAM permissions to be provisioned.
- Quota/budget checks and cost estimates where data exists.
- Policy checks and approval requirements.
- Dependencies and ordering.
- Plan ID/revision, expiry, and input hash.
- Which changes invalidate the plan.

### Illustrative Plan Example

~~~json
{
  "planId": "plan-6150",
  "serviceRef": "team-commerce/orders-api",
  "environment": "staging",
  "expiresAt": "2026-12-01T10:00:00Z",
  "changes": [
    {"action": "CREATE", "kind": "database", "name": "orders-db"},
    {"action": "CREATE", "kind": "secret-binding", "name": "orders-db-credentials"},
    {"action": "CREATE", "kind": "backup-policy", "name": "orders-db-backup"}
  ],
  "policy": {
    "decision": "ALLOWED",
    "checks": ["OWNER_VALID", "QUOTA_OK", "DATA_CLASS_ALLOWED"]
  },
  "approvalRequired": false
}
~~~

Data is hypothetical, not a real plan. Uncertain cost estimates must be marked unavailable/with assumptions rather than defaulting to 0.

### Plans Are Not Perpetual Authorization

If quotas, owners, policies, inputs, artifact digests, or environments change, plans must be re-evaluated. Approvals should bind to the **plan hash/revision**, not merely the capability name.

## 14. Approvals and Separation of Duties

Not every action needs human approval. However, operations touching production, sensitive data, broad IAM, resource deletion, or high cost generally require policy-driven review.

| Action | Policy Example |
| --- | --- |
| Create short-TTL preview namespace | Self-service within quota |
| Create standard staging database profile | Automated if data class/quota pass |
| Create production database | May require owner/security/operations approval |
| Grant special IAM privileges | Independent review, narrow scope, expiry |
| Public network exposure | Review per risk policy |
| Delete database holding data | Approval/backup/retention confirmation |
| Alter cluster-wide policy | Restricted to platform/security roles |

### Approvals Must Bind to the Exact Action

Reviewers must inspect target, plan diff, data class, environment, cost/impact, and permission scope. **Approval for plan A cannot be reused for plan B** if impacts changed. Build jobs must never self-approve their own requests; approval identities should remain distinct from requesters where policy requires.

## 15. Provisioners Must Not Run Code from Build Workspaces

A common architectural flaw shares one workspace:

1. Build runner checks out repository.
2. Runs dependency installs and tests.
3. Generates `deploy.sh` from a template or PR.
4. Passes the same workspace to a job holding cloud admin credentials.
5. Job executes that script to provision/deploy.

This creates a **privilege bridge through the filesystem**. Scripts can be modified or generated from untrusted inputs.

### Replace with Structured Handoffs

- Build runners emit artifacts/digests and evidence.
- IDP API accepts separate intents and builds plans.
- Provisioners process only validated request schemas.
- Deployment controllers fetch artifacts by digest under policy.
- If repo-supplied configs are needed, parse/validate via schemas and policies; never run arbitrary shells with provisioning authority.
- Side-effecting operations run via authorized adapters/APIs.

**Never pass scripts to convey intent.** Pass inspectable, verifiable intent.

## 16. Isolating Filesystems, Workspaces, and Container Runtimes

Build runners write numerous files and generate outputs. Restrict where code can read and write.

### Filesystem Controls

- Dedicated workspaces per job and trust tier.
- Never mount host root, Docker sockets, or credential directories unless backed by specific threat models and protections.
- Read-only root filesystems where suitable; quota-bounded writable temp volumes.
- Block symlink/path traversal during artifact extraction.
- Enforce disk, inode, file count, and archive expansion limits.
- Never share writable volumes between PR runners and release/provisioner jobs.
- Separate writable caches from caches read by trusted privileged jobs.
- Clean up temp files and volumes post-job.
- Prevent runners from mounting secret stores or reaching cloud metadata endpoints.

### Container Runtimes

Containers can be over-privileged via `privileged`, host network, host PID, hostPath, capabilities, or socket mounts. Rely on container isolation only when **runtime configs** actually block these paths. For lower-trust builds, consider VMs/microVMs or isolated runner pools per threat model.

## 17. Network Isolation: Needing Internet for Builds Does Not Mean Accessing the Control Plane

Builds typically need dependency downloads. Provisioners need cloud APIs. Both needs should not share one wide network policy.

| Workload | Appropriate Network Access |
| --- | --- |
| PR build | Git read, approved dependency proxies, artifact staging; blocked from production control plane |
| Trusted release | Registry publish, permitted signing/evidence endpoints |
| SBOM/scanner | Artifact/evidence stores and policy-approved advisory sources |
| Provisioner | Control plane/provider APIs needed for capabilities; runs no arbitrary code |
| Deployment controller | Registry pull, cluster APIs within environment scope |
| Cleanup controller | Resource APIs scoped to owner/operation inventories |

### Controls to Enforce

- Per-workload egress allowlists or proxies.
- Block cloud metadata endpoints for build jobs that do not need them.
- Block network paths to Kubernetes APIs/production databases from untrusted runners.
- DNS/redirect/SSRF protections for user- or template-provided endpoints.
- Never share network namespaces across trust tiers.
- Restrict inbound access to runners; expose no debug ports.
- Enforce service-to-service authentication and audiences.
- Monitor anomalous egress without logging sensitive payloads.

**Network segmentation supports least privilege**, yet does not replace authorization. Even if a build runner reaches the provisioning broker, the broker must still reject out-of-scope identities.

## 18. Caches and Dependency Reuse: Fast Without Cross-Tier Contamination

Caches hold packages, compiler outputs, generated code, tool binaries, or build layers. A cache written by an untrusted PR and read by a trusted release job creates a **cache poisoning** path.

### Cache Rules

- Namespace by repository/project, trust tier, toolchain, and dependency lock hash.
- Untrusted PRs must never write to caches directly read by trusted release/signing jobs.
- Cache keys must include content identity and version, not just branch or package name.
- Verify integrity on restore and pin registries/sources.
- Never cache secrets or credential-bearing files.
- Enforce retention limits and cache cleanup.
- Skip caches in privileged jobs if provenance cannot be proven.
- Log cache hits/misses to monitor performance and origins.
- Ensure explicit invalidation when toolchains/base images change.
- Test against malicious cache entries and archive metadata.

### Separation Example

~~~text
cache/
  pr-untrusted/team-commerce/orders-api/
  protected-build/team-commerce/orders-api/
  trusted-release/platform/
  provisioner-tools/platform/
~~~

Directory names are illustrative only. **Read/write access must be enforced via storage policies**, not merely key prefixes.

## 19. Multi-Tenant Isolation: `serviceRef` Is Not Proof of Authorization

An IDP often serves many teams on one control plane. Provisioners must verify targets against authoritative catalog/ownership backends and actor permissions.

### Cross-Tenant Risks

- Developer swaps `serviceRef` in a request to another team's service.
- CI workload identity from repo A requests provisioning for team B.
- Caches or workspaces leak data across tenants.
- Token brokers issue cluster-wide instead of namespace-scoped tokens.
- Adapters trust `team` in payloads instead of querying real ownership.
- Logs/evidence of one team leak to another.
- Cleanup jobs delete resources based solely on colliding names.

### Controls

1. Authenticate actor/workload issuer/audience/subject.
2. Resolve service owner/team from authoritative sources.
3. Verify the relationship actor ↔ repository ↔ service ↔ environment.
4. Bind tenant/resource scope into operation records.
5. Issue tokens for resolved targets, never raw client inputs.
6. Adapters perform a final check on resource identity and ownership.
7. Run cross-tenant negative tests for read/write/delete.
8. Audit actor, service, operation, and provider resource IDs.
9. Isolate caches, logs, artifact namespaces, and secret references.
10. Prevent IDOR on operation/resource lookup endpoints.

## 20. Separating Control Plane and Data Plane in Provisioning

The **control plane** decides who can request what, which policies apply, which plans are approved, and which workflows execute. The **data plane/adapters** execute actions against clouds, clusters, Git providers, or databases.

### Proposed Boundary

| Control Plane | Privileged Executor/Adapter |
| --- | --- |
| AuthN/AuthZ, service ownership | Provider-scoped workload identity |
| Capability schema/domain validation | Structured API calls |
| Policy/quota/approval | Executes only valid decisions/grants |
| Plan/diff/approval records | Applies exact approved plan |
| Operation state/orchestration | Provider step execution and reconciliation |
| Audit/telemetry | Emits resource IDs, results, and action evidence |
| Revocation/disable decisions | Halts/cancels/cleans up as provider permits |

Never let adapters accept raw requests and self-decide permission without policy context. Conversely, the control plane should avoid holding cloud admin credentials or making direct provider calls inside request handlers.

### Useful Rule of Thumb

**Control planes decide; executors act within granted bounds; providers remain the source of truth for side effects.** Each layer validates its inputs rather than relying on an unscoped boolean passed down from above.

## 21. Durable Provisioning Workflows: Request, Plan, Approve, Apply, Verify

Provisioning can span seconds to minutes, awaiting approvals, provider throttling, or resource readiness. Never hold HTTP requests open for the entire job.

### Reference Lifecycle

~~~mermaid
sequenceDiagram
    participant Dev as Developer / CI
    participant API as IDP API
    participant Policy as Policy + Quota
    participant WF as Durable Workflow
    participant Broker as Privileged Broker
    participant Cloud as Resource Provider
    Dev->>API: Submit capability intent
    API->>Policy: Validate actor, target, quota
    Policy-->>API: Decision + plan
    API-->>Dev: Plan / approval requirements
    Dev->>API: Confirm approved plan
    API->>WF: Create operation
    WF->>Broker: Request scoped execution grant
    Broker->>Cloud: Apply exact planned changes
    Cloud-->>Broker: Resource IDs / provider result
    Broker-->>WF: Step result
    WF->>Cloud: Verify observed resource state
    WF-->>API: Operation status + resource refs
    API-->>Dev: READY / FAILED / WAITING
~~~

### Stages to Distinguish

1. **Submit:** record intent, actor, and request identity.
2. **Validate:** schema, owner, environment, quota, policy.
3. **Plan:** project impacts, dependencies, cost, and approvals.
4. **Approve:** authorized decision bound to plan revision.
5. **Apply:** issue temporary grants and execute steps.
6. **Verify:** inspect actual resource state.
7. **Bind:** register required service bindings/secret references/metadata.
8. **Complete:** report success only when completion contracts pass.
9. **Reconcile:** handle drift, partial failures, and retries.
10. **Cleanup/decommission:** dedicated workflow governing data and ownership.

**HTTP 202 Accepted means only that the request was queued**, not that the database is ready or resources were created.

## 22. Operation IDs and Recoverable State

Every provisioning request should have a stable **request ID** and **operation ID**. On client timeouts or pipeline restarts, callers can poll status without re-triggering resource creation.

### Suggested Operation Record

~~~json
{
  "operationId": "op-6150",
  "requestId": "req-6150",
  "type": "managed-database.provision",
  "serviceRef": "team-commerce/orders-api",
  "environment": "staging",
  "actor": {
    "type": "workload",
    "id": "workflow:orders-api"
  },
  "state": "RUNNING",
  "planRevision": "plan-6150-v3",
  "steps": [
    {"id": "create-database", "state": "SUCCEEDED"},
    {"id": "create-secret-binding", "state": "RUNNING"},
    {"id": "verify-connectivity", "state": "PENDING"}
  ],
  "resourceRefs": [],
  "createdAt": "2026-12-01T08:15:00Z",
  "updatedAt": "2026-12-01T08:16:00Z"
}
~~~

This is a structural example, not a real operation. State must be persisted durably, never solely in worker memory.

### Operation Status Differs from Resource Readiness

| Operation State | Resource State | Meaning |
| --- | --- | --- |
| RECEIVED | Does not exist | Request recorded |
| WAITING_APPROVAL | Unchanged | Awaiting review |
| RUNNING | PROVISIONING | Workflow creating resource |
| VERIFYING | NOT_READY | Resource exists yet fails usability criteria |
| SUCCEEDED | READY | Operation completion contract met |
| FAILED | PARTIAL | Partial side effects occurred |
| SUCCEEDED | Later DEGRADED | Historical operation finished; resource currently degraded |

A PR-creation operation may reach SUCCEEDED once the PR exists; a deploy operation reaches SUCCEEDED only when rollout/health pass. **Define success per operation type**, rather than reusing one label across phases.

## 23. Idempotency: Retries Must Not Create Duplicate Resources

Provisioning creates side effects and can fail after the provider acted yet before the client received a response. Retrying without idempotency risks creating two databases or two bindings.

### Idempotency Contract

- Clients send a stable `Idempotency-Key` for **one intent**.
- Backend stores the key scoped to actor/tenant/capability alongside a payload fingerprint.
- Same key + same payload returns the existing request/operation.
- Same key + different payload returns conflict without altering the prior request.
- Concurrent requests sharing a key are handled atomically.
- Key retention periods and post-expiry behavior are documented.
- Individual workflow steps maintain step-level idempotency/reconciliation with providers.
- On provider timeouts with unknown side effects, read/reconcile resource state before retrying.
- Retries must never multiply grants or resources.
- Audits link request ID, operation ID, and provider reference.

### What Should the Key Reflect?

If each PR gets its own preview environment, bind the key to that PR/commit intent. If a service maintains one long-lived staging database, bind the key to resource identity or desired operation, not each build number. **Design keys around semantics**, not random timestamps.

### Retry Illustration

~~~text
CI submits request (key=orders-db-staging)
        |
Backend records req-6150 / op-6150
        |
Provider creates database yet response is lost
        |
CI retries with same key + payload
        |
Backend finds op-6150 and reconciles provider state
        |
Returns op-6150; no second database created
~~~

## 24. Concurrency and Plan Freshness: Approvals Must Bind to What Was Reviewed

Two developers can modify the same resource concurrently. A plan computed when quota had 10 GiB left or at resource version 17 may be invalid by apply time.

### Conditions Bound to a Plan

- **Input fingerprint:** hash/canonical form of the intent.
- **Resource version/ETag:** target state at plan time.
- **Policy version:** evaluated ruleset.
- **Quota/budget snapshot:** timestamp and scope.
- **Environment/owner:** verified service and team.
- **Approval identity/scope:** reviewer and authority.
- **Expiry:** when plan/approval ceases to be valid.
- **Artifact digest:** when provisioning/deployment references an artifact.
- **Side-effect summary:** resources created/updated/deleted.

### At Apply Time

1. Verify plan ID and revision.
2. Compare request fingerprints.
3. Re-read resource version/ETag and ownership.
4. Re-evaluate policies/quotas if underlying state changed.
5. Verify approval remains active and scoped properly.
6. If the plan is stale, require regenerating the plan or re-reviewing.
7. Never blindly re-apply stale plans as if failures were mere timeouts.

**Approvals apply to a specific diff.** If the diff changes, re-evaluate; never rely solely on resource names or ticket IDs.

## 25. Temporary Per-Operation Grants Instead of Permanent Runner Authority

Provisioners may need cloud API permissions briefly. Issue privileges **just in time** and scoped to the operation.

### What Execution Grants Should Bind

- Operation ID and plan revision.
- Provisioner workload identity.
- Authenticated actor/requester.
- Service/team/tenant and target resources.
- Allowed actions and resource selectors.
- Cloud account/project/cluster/namespace.
- Target API audience.
- Expiry, revocation handle, and maximum duration.
- Approval/evidence reference where needed.
- Nonces or execution contexts preventing reuse where supported.

### Illustrative Scope Example

~~~json
{
  "grantId": "grant-6150",
  "operationId": "op-6150",
  "audience": "database-provisioner",
  "actions": ["database.create", "database.describe"],
  "resources": ["project/staging/team-commerce/orders-api/*"],
  "environment": "staging",
  "expiresAt": "2026-12-01T08:25:00Z"
}
~~~

Data is illustrative, not a real credential. Provider IAM may not support these exact selectors natively; where unsupported, brokers/adapters must enforce remaining constraints and document limits.

### Revoking When Workflows End

- Tokens/grants expire or are explicitly revoked.
- Runners never cache credentials for subsequent jobs.
- When operations cancel, halt new step grants and safely revoke active ones.
- On worker crashes, grants still expire via process-independent TTLs.
- During incidents, support revocation by operation/component/identity.
- Audit grant issuance/use/denial/revocation without logging tokens.

## 26. Adapters and Provider APIs: Partition Permissions by Action/Resource

A broker can orchestrate many adapters. Each needs a small, explicit contract with target validation.

### Database Adapter Example

**Inputs:** validated capability intent, operation ID, target project/environment, grant.

**Allowed operations:** create database per profile, describe, bind approved network, create secret reference, check readiness.

**Forbidden:** create arbitrary IAM admin roles, modify project-wide networking, read all secrets, run client-submitted Terraform scripts.

### IAM Adapter Example

- Assign only allowlisted roles.
- Bind only authenticated principals.
- Never create custom wildcard roles without special approval.
- Check resource hierarchy and tenant ownership.
- Set expiry/revocation where provider supports.
- Record actual role bindings and provider request IDs.

### Kubernetes Adapter Example

- Touch only granted namespaces/resources.
- Never default to `cluster-admin`.
- Admission policies still enforce when adapters submit manifests.
- Restrict CRDs/cluster-scoped resources.
- Forbid `hostPath` mounts or privileged pods outside policy.
- Verify rollout and actual image digests.

**Adapters are not shell proxies.** If Terraform/Helm/kubectl run server-side, code and modules must be platform-managed, version-pinned, reviewed, and run inside separate boundaries.

## 27. Terraform/IaC Execution: State and Provider Credentials Need Their Own Boundary

Some IDPs use Terraform, Pulumi, Crossplane, or other IaC engines to provision. These tools execute provider/plugin code, read state, and hold sensitive data.

### Risks to Control

- State files containing secrets or sensitive metadata.
- Provider plugins executing code during plan/apply.
- Backend state read/written by the wrong tenant.
- One job applying another team's workspace.
- Stale plan files applied after inputs/policies changed.
- Mutable module sources/tags or unpinned dependencies.
- Apply runners holding credentials exceeding module scope.
- State locks stranded after crashes.
- Outputs leaking passwords/tokens into logs or CI artifacts.

### Safeguards

- Partition workspaces/state by tenant/service/environment.
- Backend encryption, access controls, and audits.
- Pin provider/module versions from approved sources.
- Dedicated isolated runners for plan/apply with per-operation identities.
- Plan artifacts with integrity, revision, expiry, and target binding.
- Apply checks that the plan matches the approved revision and current state version.
- Redact sensitive outputs; withhold raw state from unauthorized developers.
- State locking, recovery, and crash runbooks.
- Never run PR-modified modules in production-privileged jobs prior to review/policy.

**Even `plan` can execute provider/data-source code.** Never assume `plan` is completely harmless; check provider behavior and runner permissions.

## 28. Secret Management: Brokers Issue References Instead of Passing Plaintext Through Pipelines

Database provisioning may generate passwords, certificates, or connection strings. Build jobs never need these secrets.

### Safer Model

1. Provisioner creates resource and asks the secret broker to generate/register credentials.
2. Secrets reside in a secret manager under governed paths/identities.
3. Services receive **secret references or workload identity bindings**.
4. Runtime workloads fetch secrets directly when authorized.
5. Provisioning workflows receive only metadata needed to complete bindings, avoiding plaintext printing.
6. Rotation/revocation follows lifecycle policy.
7. CI/build runners receive only mock credentials or test secrets with zero production access.

### Practices to Avoid

- Passwords appearing in Terraform outputs, plan logs, or operation responses.
- Secrets baked into build artifacts or generated repositories.
- Build runners mounting production secret stores.
- Provisioners writing plaintext into tags/annotations or error messages.
- Copying secrets into environment variables of every workflow step.
- Secrets lacking owners/rotation policies.
- Cleaning up resources while forgetting to revoke credentials or service bindings.

### Illustrative Secret Reference

~~~yaml
connection:
  endpoint: "db-staging.example.internal"
  credentialRef:
    provider: internal-secret-manager
    path: "teams/team-commerce/services/orders-api/staging/database"
    accessMode: workload-identity
~~~

This schema is hypothetical; provider/path names represent no real system. The point is that **service runtime holds identity-based access to credentials**, while build runners never see secret values.

## 29. Provisioning Workflows Must Tolerate Partial Failure

Multi-resource provisioning is not an atomic transaction. A database may succeed while secret binding fails; IAM binding may complete while DNS lags.

### Outcome Classification

| State | Example | Action |
| --- | --- | --- |
| **No side effect** | Validation fails prior to apply | Return error, no cleanup |
| **Complete success** | Resource + binding + readiness satisfied | Mark operation SUCCEEDED |
| **Partial success** | DB created, binding failed | Persist resource refs, retry appropriate step or clean up |
| **Unknown outcome** | Provider times out after create call | Reconcile before retrying |
| **Compensating action failed** | DB cleanup failed | Alert, preserve inventory, and create incident/task |
| **Irreversible side effect** | Data written or external notification sent | Do not fake rollback; handle via separate remediation |

### Sagas/Compensation

Workflows can use compensating steps instead of atomic rollbacks:

- Create database → if binding fails, keep resource in PARTIAL state and retry binding.
- Create preview namespace → if deploy fails, delete namespace if no data needs keeping.
- Add IAM binding → if later step fails, revoke binding by operation ID.
- Create external repo → if catalog registration fails, retry registration; delete repo only when policy confirms safe.

**Never auto-delete all resources on workflow failure.** Data may already exist, side effects may be irreversible, or cleanup itself may be risky. Compensation requires understanding ownership, data retention, and action semantics.

## 30. Cleanup and TTL: Temporary Resources Need a Lifecycle

Preview environments, ephemeral databases, and build sandboxes can be orphaned after PRs close or operations fail.

### Minimum Ownership Metadata

- Service/team owner.
- Environment and capability.
- Creating operation ID/request ID.
- Creator workload identity.
- Creation time and expiry/TTL.
- Applied policy/profile.
- Provider resource ID.
- Cleanup policy and retention exceptions.
- Current state and last observed time.

### Cleanup Workflow

1. Identify resources reaching expiry/triggers.
2. Resolve resource IDs from trusted inventory.
3. Check owner, environment, protection/retention policies.
4. Confirm no active dependencies/consumers remain.
5. Create an idempotent cleanup operation.
6. Issue cleanup identity authorized solely to delete in-scope resources.
7. Execute delete/disable/secret revocation in safe order.
8. Verify provider state and record results.
9. If cleanup fails, retry within bounds and alert owner/operator.
10. Retain audit records per policy; never erase history just because resources are gone.

### TTL Does Not Replace Authorization

Never let a cleanup controller delete resources purely from a client-written `expiresAt` label. It must verify owner/operation lineage and backend policy; labels are merely timing hints.

## 31. Cancel and Timeout: Stop at the Right Step Without Abandoning Privileges

When a developer cancels an operation, a workflow may be mid-provider call. Killing a local process does not guarantee the provider stopped.

### Cancel Contract Questions

- In which states is cancellation allowed?
- Does the active provider call support cancellation?
- If not cancelable, does the operation enter CANCEL_REQUESTED/CANCEL_PENDING?
- Are created side effects retained or cleaned up?
- How long do grants/tokens remain valid?
- Which operation status does the client see?
- Who handles cleanup if automation cannot finish it?

### Client Timeouts Differ from Workflow Timeouts

- **Client wait timeout:** caller stops waiting; operation may continue.
- **Step timeout:** one provider step exceeds limit; outcome may be unknown.
- **Workflow deadline:** total cap; policy must cover partial effects.
- **Credential expiry:** grant expires; subsequent steps need reauthorization.
- **Resource readiness timeout:** resource exists yet fails READY checks.

Never treat every timeout as FAILED and submit a brand-new create call. On provider timeouts, **reconcile actual state prior to retry**.

## 32. Reconciliation: Desired State, Observed State, and Drift

A provisioning controller can store desired intent and continuously compare against provider state.

| Concept | Example |
| --- | --- |
| Desired state | Database profile `standard`, backup enabled |
| Observed state | Provider currently has `small`, backup disabled |
| Drift | Divergence between the two states |
| Reconciliation | Decide whether to fix provider, update desired state, or require review |
| Operation history | Who requested changes and which operations acted |

### Crucial Rules

- Never blindly "auto-heal drift" if doing so could destroy data or alter security posture without policy.
- Distinguish external out-of-band drift from provider normalization.
- Use ETags/versions to avoid overwriting concurrent updates.
- For GitOps-managed resources, clarify the authoritative desired-state source.
- Record operation/reconciliation reasons and actors.
- If permissions were revoked, controllers must not keep reconciling with stale tokens.
- Surface DEGRADED/DRIFTED states in the service catalog for developers/operators.

## 33. GitOps: Building a Manifest Grants No Permission to Apply It

Templates can generate Kubernetes YAML or Terraform configs. Build jobs should validate manifests and produce artifacts/PRs; GitOps controllers or provisioning control planes perform applies under policy.

### Suggested Flow

~~~mermaid
flowchart TD
    PR["Developer PR"] --> Build["Untrusted build / validation"]
    Build --> Check["Policy checks + rendered manifests"]
    Check --> Review["PR review / required checks"]
    Review --> Merge["Approved desired-state commit"]
    Merge --> GitOps["GitOps controller"]
    GitOps --> Admission["Policy + artifact verification"]
    Admission --> Apply["Scoped deployment/provisioner"]
    Apply --> Observe["Observed resource state"]
    Observe --> Catalog["IDP service catalog / operation status"]
~~~

### Key Separations to Keep Clear

- PR builds hold no production cluster credentials.
- Merging never skips admission.
- GitOps controllers hold identities scoped per cluster/namespace/environment.
- Manifests include checked owner/serviceRef and resource scopes.
- Image references use digests or controlled resolution/pinning.
- Plans/diffs and approvals bind to exact revisions.
- Controllers manage only resources they are authorized to touch.
- Resource drift and reconciliation are audited.
- When resources are provisioned outside GitOps, ownership boundaries between API and Git must be explicit.

**Never let two control planes overwrite the same resource** without an ownership contract.

## 34. Durable Workflows and Queues: Workers Cannot Hold Sole State

Queues/job systems decouple API requests from execution time. However, if state lives only in queue messages or process memory, restarts lose operations.

### Durable Components

- Request/operation database.
- Step states, attempt counts, and provider request IDs.
- Idempotency records.
- Plan hashes/revisions and approval references.
- Scoped grant metadata (never plaintext tokens).
- Resource references and ownership tags.
- Retry schedules/dead-letter states.
- Audit events.
- Cleanup/compensation tasks.

### Worker Rules

- Workers can restart and resume from persisted state.
- Each step has an idempotency key/reconciliation handler.
- Workers never self-escalate privileges on retries.
- Queue messages hold necessary references only, never secrets.
- Job execution identities are never derived from user-supplied fields.
- Dead-letter queues have owners and controlled replay processes.
- Replayed operations revalidate stale approvals/policies.
- Never route payloads onto higher-trust worker pools without inspection.

## 35. Rate Limits, Quotas, and Blast Radius Bounds

Self-service can accidentally spin up numerous resources from bugs, CI loops, or repeated user clicks.

### Limiting Layers

| Layer | Examples |
| --- | --- |
| Per-user/workload | Concurrent requests or submission rates |
| Per-team | Database counts, CPU/storage quotas, budgets |
| Per-service | Preview environment counts, deployment concurrency |
| Per-environment | Production change windows, approval thresholds |
| Per-capability | Max storage/profile/region and provider API limits |
| Per-provider | Rate limits, concurrency, retry budgets |
| Per-operation | Max steps, max duration, resource counts, cost ceilings |

Check quotas prior to planning and revalidate before applying if state changed. Rate limits must return structured errors/`Retry-After`. **Never treat quotas as access permissions**; actors still need authorization.

## 36. Resource Naming and Ownership Metadata Prevent Cleanup Mistakes

Resource names can collide, change, or lack uniqueness. Cleaning up by service name alone is dangerous.

### Resource Identities to Retain

- Provider-native immutable IDs.
- Resource type and account/project/cluster.
- Verified tenant/team/service ownership.
- Creating or adopting operation ID.
- Capability and lifecycle state.
- Creation timestamp, expiry, and policy.
- Dependencies/relationships.
- Provider tags/labels for lookup, cross-checked against authoritative inventory.

### Never Delete by Label Alone

A user might attach `owner=team-commerce` to another team's resource if the provider allows it. Cleanup controllers must reconcile provider IDs against operation/inventory records, checking scope and policy before deleting. If ownership is ambiguous, route to REVIEW_REQUIRED instead of guessing.

## 37. Audits: Record Both Who Requested and Which Workload Executed

Provisioning typically involves multiple identities:

- Requesting human developer.
- Submitting CI workload.
- Authenticating Platform API creating the operation.
- Executing provisioner workload.
- Provider-recorded service account/role.
- Plan reviewer/approver.

If audits record only `system`, investigations stall. Distinguish **requester, approver, executor, and provider principal**.

### Illustrative Audit Event

~~~json
{
  "event": "idp.resource.provisioned",
  "requestId": "req-6150",
  "operationId": "op-6150",
  "requester": {
    "type": "workload",
    "id": "ci:team-commerce/orders-api"
  },
  "approver": {
    "type": "human",
    "id": "reviewer-42"
  },
  "executor": {
    "type": "workload",
    "id": "idp:database-provisioner"
  },
  "target": {
    "serviceRef": "team-commerce/orders-api",
    "environment": "staging",
    "providerResourceId": "db-9281"
  },
  "decision": "SUCCEEDED",
  "policyVersion": "provisioning-policy-7",
  "timestamp": "2026-12-01T08:20:00Z"
}
~~~

Data is hypothetical. Never log tokens, passwords, private keys, or raw secret outputs. Audits need retention, access control, and integrity protection against alteration by the audited workloads themselves.

## 38. Observability: Measuring Operations and Side Effects End-to-End

A provisioning workflow needs correlation from request to provider resource—never judge solely by a green CI job.

### Correlation Fields

- Request ID, operation ID, idempotency key fingerprint.
- ServiceRef, owner/team, environment, capability.
- Build job/release ID and artifact digest where relevant.
- Plan ID/revision and policy version.
- Provisioner identity/grant ID (not the token).
- Provider request ID/resource ID.
- Step names, attempts, timestamps, and error codes.
- Approval reference and actor.
- Cleanup/reconciliation operations.

### Useful Metrics

| Metric | Purpose |
| --- | --- |
| Provision request acceptance rate | Is the API admitting valid requests? |
| Time to plan / approval | Is latency in validation or review? |
| Time to resource READY | How long developers wait for usable results |
| Step retry / unknown outcome rate | Are provider/APIs unstable or semantics unclear? |
| Partial provisioning rate | Where workflows fail partway |
| Duplicate resource rate | Is idempotency holding? |
| Privileged grant duration | How long privileges stay active |
| Grant revoke lag | Are revocations timely? |
| Cleanup success / orphan count | Are temporary resources cleaned up? |
| Cross-tenant denials | Is authorization blocking wrong requests? |
| Runner isolation violations | Are mounts/networks/credentials breaching policy? |
| Cost per operation | Financial impact of self-service |

Do not optimize solely for **requests accepted**. Developers need READY resources; security needs controlled privileges and side effects.

## 39. When Runners or Provisioners Fail

| Incident | Risk | Appropriate Action |
| --- | --- | --- |
| Build runner compromised | Source/cache/artifact tampering, credential theft | Isolate runner, revoke identity, inspect outputs and provenance |
| Provisioner worker crashes | Operation stuck partway | Read durable state, reconcile provider, no blind retries |
| Provider timeout | Side effects unknown | Query provider request/resource ID before retrying |
| Grant broker outage | Cannot issue new grants | Hold operations; never fall back to broad credentials |
| Queue backlog | Delayed provisioning, expired approvals | Show WAITING/STALE, revalidate on resume |
| Cleanup failure | Orphaned resources/costs | Inventory, bounded retries, alert owner |
| Policy service outage | Cannot verify decisions | Fail-safe per risk tier; never auto-ALLOW |
| Registry/evidence outage | Cannot verify artifacts | Hold deploys/releases per policy |
| Network partition | Workers and control plane out of sync | Durable leases, idempotency, reconciliation |
| Exposed token | Privilege abuse | Revoke, rotate, audit operations, incident response |

### Two Distinct Runbooks

**Build runner incidents** focus on source, caches, artifacts, signing evidence, and runner identities. **Provisioner incidents** focus on grants, provider principals, resource changes, partial states, cleanup, and exercised privileges. Both link via operation/artifact IDs without conflating responsibilities.

## 40. Testing Privilege-Separation Architectures

Test not only successful provisioning, but also **build code trying to exercise privileges it must not hold**.

### Mandatory Negative Tests

- PR jobs cannot read production secrets.
- PR jobs cannot call cloud/Kubernetes provisioning APIs.
- Dependency install scripts cannot access release/provisioner tokens.
- Runners cannot read other jobs' workspaces/caches.
- PR-written caches cannot be consumed directly by trusted release jobs.
- Build outputs cannot overwrite published release artifacts.
- Provisioners reject raw shell commands and free-form scripts.
- Developers swapping `serviceRef` to another team are blocked by backend.
- CI identity from repository A cannot provision for service B.
- Stale plan approvals cannot apply to new plans.
- Expired grants fail subsequent steps.
- Provider timeouts do not duplicate resources on retry.
- Worker restarts recover state and reconcile side effects.
- Canceling workflows does not leave immortal grants/tokens.
- Cleanup never deletes solely on client-supplied names/labels.
- Secrets never appear in logs, operation responses, or artifacts.
- Deployments accept only verified digests.
- Provisioners do not self-sign/approve build-job artifacts without authority.
- GitOps merges never bypass admission policies.
- Cross-tenant reads/writes/deletes are all tested.
- Runner networks cannot hit metadata endpoints/control planes outside allowlists.

### Given–When–Then

**Given** a pull request containing a malicious package install script, **when** PR validation runs, **then** the script stays confined to the isolated runner, cannot read production provisioning credentials, and cannot invoke privileged provider APIs.

**Given** a build produced artifact digest A, **when** a provisioning workflow requests deploying artifact B yet evidence covers only A, **then** deployment admission rejects B and requires separate verification.

**Given** a developer on team A submits a database request for team B's service, **when** the broker resolves ownership, **then** the backend denies before issuing execution grants or calling providers.

**Given** a provider created a database yet the response dropped, **when** the workflow retries with the same idempotency key, **then** the provisioner reconciles the existing resource without creating a second one.

**Given** an approved plan whose quota/owner/policy shifted before apply, **when** the worker resumes, **then** the plan is revalidated or routed back for review; old approvals do not bypass.

**Given** a cleanup worker receives a resource ID absent from operation inventory, **when** preparing deletion, **then** ownership checks block the action and record an audit event.

## 41. Practical Scenario A: PR Runner Given Cloud Tokens "For Integration Tests"

**Context:** a Node.js template generates pipelines giving every PR job a cloud service account. Developers explain integration tests need temporary databases.

### Analysis

- Integration tests may need resources, yet **never need direct cloud admin tokens**.
- PR code and dependencies remain untrusted inputs.
- Credentials can be read or exfiltrated by package scripts/tests.
- Tests can leak unexpected resources or skip cleanup.
- If runners reach production networks, scope widens dangerously.

### Alternative Design

1. Provide a **test environment broker** with limited capability creating small sandbox database profiles only.
2. Bind identities to repository/PR/operation with short TTLs.
3. Enforce quotas on database counts, storage, and duration.
4. Restrict runners to test endpoints, blocked from production.
5. Tag resources with operation ID, owner, TTL, and cleanup controller tracking.
6. Scope test credentials strictly to that single database.
7. Supply synthetic data; never inject production secrets into tests.
8. Verify cleanup; cleanup failures open tickets/alerts per policy.
9. Integration tests stay automated without general cloud rights.

**Question:** if tests need to verify production IAM policies, should PRs get production IAM tokens? Explore policy simulation, fixtures, or separate staging environments instead.

## 42. Practical Scenario B: Provisioner Executing Template-Generated Scripts

**Context:** a template exposes a `postProvisionCommand` field. The provisioner accepts requests, checks out the new repo, and runs that command using a service account authorized to create DBs, networks, and IAM.

### What Is Wrong

- Request mixes intent with executable code.
- Reviewing templates cannot guarantee every input value/script is safe.
- Runner holds wide privileges and arbitrary shell access.
- No plan/action schema exists for policies to understand side effects.
- Hard to audit exact script actions or plan rollbacks.

### Redesign

- Replace commands with schema-defined capability actions like `requestDatabase`, `bindSecretReference`, `registerService`.
- Platform-managed adapters execute reviewed actions.
- If extension scripts are truly unavoidable, run them in an unprivileged sandbox producing **validated structured outputs** only.
- Privileged executors consume checked outputs and re-apply policies.
- Every resource action holds an operation/step ID and idempotency.
- Disallow scripts returning arbitrary credentials or targets.

### Question

Suppose a sandboxed script writes `plan.json`. What must be verified before a privileged executor consumes that file? Consider schema, origin, integrity, actor, target, plan hash, and policy.

## 43. Practical Scenario C: Retrying After Timeout Creates Duplicate Databases

**Context:** CI calls the database-creation API. The provider creates the resource, yet the network times out before the response returns. CI retries with a new request ID and creates a second database.

### Remediation

1. Clients generate stable idempotency keys per intent.
2. Backend persists request/operation before dispatching.
3. Pass idempotency tokens to providers when supported.
4. Otherwise, adapters attach operation IDs/unique external names to resource metadata.
5. On timeout, workflows query providers/inventory by key prior to retrying.
6. If found, reconcile step state.
7. If indeterminable, transition to UNKNOWN and follow runbooks; never blind retry.
8. Record provider request IDs and resource IDs in operation history.
9. Add quota/duplicate detection as secondary safeguards.

### Question

If a provider lacks idempotency tokens and disallows custom metadata, which adapter strategies cut duplicate risk? Consider deterministic naming, lookups, locking, and manual reconciliation on unknown outcomes.

## 44. Practical Scenario D: Cleanup Job Deletes the Wrong Resource

**Context:** a cleanup controller queries every resource with `expiresAt < now` and deletes it. Developers can edit labels or tag databases outside preview environments.

### Analysis

- Client-controlled labels are not ownership proof.
- Resources might have been promoted or transferred.
- Retained data may exist.
- Delete permissions carry high blast radius.
- Cleanup retries matching by name alone can wipe wrong resources.

### Alternative Design

1. Authoritative inventory records provider resource IDs and creating operations.
2. Cleanup policies select only eligible capabilities/lifecycles.
3. Resolve owners, environments, protection flags, and dependencies.
4. Plan deletion, requiring approval if resources carry data/production status.
5. Issue cleanup grants restricted to exact resource IDs.
6. Call providers and verify post-delete state.
7. If owners or resource identities mismatch, escalate for review.
8. Audit requests, plans, grants, and provider results.

## 45. End-to-End Acceptance Matrix

| Scenario | Expected Outcome |
| --- | --- |
| PR from untrusted contributor | Ephemeral runner, zero production secrets/provisioning roles |
| Build needs dependency registry | Read-only access to allowed namespaces via proxy/narrow identity |
| Build needs to publish outputs | Writes staging namespace/path only; cannot overwrite releases |
| Trusted release needs signing | Dedicated job identity, reviewed inputs, narrow signer scope |
| Provisioning request from CI | Schema-validated intent; actor/target backend-authenticated |
| Client sends raw shell command | API rejects; never forwarded to privileged executor |
| Build job attempts calling broker | Rejected for invalid identity/scope |
| Provisioner receives mutable artifact tag | Resolves/pins digest and verifies before use |
| Artifact evidence belongs to wrong digest | Admission BLOCKS |
| Request targets another team | Cross-tenant authorization DENIES |
| Stale plan | Requires replan/reapproval |
| Approval lacks proper role/scope | Grant not issued |
| Grant expires | Provider action denied or refreshed with revalidation |
| Provider timeout | UNKNOWN/reconcile; no duplicate resources |
| Worker crashes mid-workflow | Resumes from durable state, keeps operation ID |
| Partial provisioning | Resource refs/step state saved; cleanup/retry per policy |
| Canceled mid-provider call | Explicit cancel state, reconciles side effects |
| Cleanup encounters unrecognized resource | Not deleted; reviewed/audited |
| PR-written cache | Not reused directly by privileged trusted release jobs |
| Runner has unneeded Docker socket/hostPath | Policy tests detect and block |
| Build network reaches metadata endpoint | Egress policy denies |
| Secret binding | Runtime receives references/identities; build sees no plaintext |
| IaC plan holds sensitive outputs | Log/plan access protected and redacted |
| GitOps PR merged | Admission still verifies target/artifact and policy |
| Provider resource READY | Operation reaches SUCCEEDED only after completion checks |
| Preview TTL expires | Cleanup targets verified owner/resource ID |
| Cleanup provider failure | Inventory keeps resource, alerts owner, bounded retries |
| Duplicate submit with same key | Returns same operation |
| Same key, different payload | Conflict; old request untouched |
| Provisioner credential revoked | New steps receive no grants; clear incident state |
| Audits | Distinguish requester, approver, executor, and provider principal |
| API/portal/CLI | Identical policy decisions and operation statuses |
| Orphaned resources | Tracked in inventory/reconciliation with identified owners |

### Given–When–Then

**Given** a pull request containing a malicious package install script, **when** PR validation runs, **then** the script runs solely within the isolated runner, cannot read production provisioning credentials, and cannot call privileged provider APIs.

**Given** a build produced artifact digest A, **when** a provisioning workflow requests deploying artifact B while evidence covers only A, **then** deployment admission rejects B and requires separate verification.

**Given** a developer on team A submits a database request for team B's service, **when** the broker resolves ownership, **then** the backend denies prior to issuing execution grants or calling providers.

**Given** a provider created a database yet the response dropped, **when** the workflow retries with the same idempotency key, **then** the provisioner reconciles the existing resource without creating a second one.

**Given** an approved plan whose quota/owner/policy shifted before apply, **when** the worker resumes, **then** the plan is revalidated or routed back for review; old approvals do not bypass.

**Given** a cleanup worker receives a resource ID absent from operation inventory, **when** preparing deletion, **then** ownership checks block the action and record an audit event.

## 46. Design Checklist for Separating Builds and Provisioning

- [ ] Build/validate, release/publish, provisioning/apply, and deploy/reconcile are cleanly separated.
- [ ] PR source, dependency scripts, template inputs, and generated code are treated as untrusted.
- [ ] Build runners hold no cloud admin, production IAM, or provisioning credentials.
- [ ] Runners are isolated by trust tier; ephemeral preferred for untrusted code.
- [ ] Workspaces/filesystems/process namespaces share no writable mounts with privileged jobs.
- [ ] Container/VM runtimes mount no host sockets/credentials or unnecessary capabilities.
- [ ] CPU/memory/disk/time/PID quotas and runner cleanup exist.
- [ ] Build identities carry appropriate audiences, subjects, scopes, and TTLs.
- [ ] Release signing identities are separate from PR jobs and governed by trust policies.
- [ ] Artifact handoffs pass digests, provenance, SBOMs, and scan/signature evidence.
- [ ] Workspaces and arbitrary scripts are never passed from builds to provisioners.
- [ ] Provisioning APIs accept schema-backed intents, never arbitrary shell commands.
- [ ] Service owners/tenants/environments resolve from authoritative sources.
- [ ] Brokers enforce authorization, policy, quotas, budgets, and approvals before side effects.
- [ ] Plans/diffs bind input hashes, resource versions, policy versions, and expirations.
- [ ] Approvals bind exact plan revisions/targets/environments/permission scopes.
- [ ] Provisioners hold dedicated identities with short-lived per-operation/resource grants.
- [ ] Adapters hold narrow capability-specific rights without shared admin credentials.
- [ ] Secrets pass via brokers/references; build jobs never see production secrets.
- [ ] Network segmentation blocks untrusted builds from control planes/metadata endpoints.
- [ ] Caches are partitioned by trust tier with integrity/freshness policies.
- [ ] Multi-tenant authorization validates actor ↔ repo ↔ service ↔ resource.
- [ ] IaC/provider states, modules, and execution tools are separately governed.
- [ ] Workflows maintain durable operation IDs, idempotency, and concurrency controls.
- [ ] Provider timeouts/unknown outcomes reconcile prior to retry.
- [ ] Partial failures follow compensation policies without blind rollbacks.
- [ ] Cancellations/timeouts revoke grants and handle side effects.
- [ ] Cleanup relies on inventory/provider IDs, owners, and lifecycle policies.
- [ ] TTLs are never trusted purely from client-supplied labels.
- [ ] Audits distinguish requester, approver, executor, and provider principal.
- [ ] Runtime inventory tracks actual resource/artifact states.
- [ ] GitOps and APIs have clear ownership boundaries without overwriting each other.
- [ ] Negative tests cover credential theft, cache poisoning, cross-tenant, and shell injection.
- [ ] Separate runbooks cover build runner vs. provisioning incidents.
- [ ] Track time-to-plan, time-to-ready, partial failures, grant lifetimes, and orphaned resources.
- [ ] Developers see status, owner, actionable errors, and recovery paths.

## 47. Conclusion

**Isolating build tasks from resource-provisioning tasks** is foundational for scaling self-service on an Internal Developer Platform without turning CI runners into infrastructure admin accounts. Source, dependencies, and template hooks must execute in appropriately trusted environments; artifacts and evidence cross via immutable digests; and provisioning flows through a control plane verifying actors, service ownership, plans, policies, and approvals prior to issuing privileges.

For **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, developers can still request repositories, databases, namespaces, and deployments along golden paths. Execution authority, however, resides inside **narrow-scoped provisioning brokers and adapters**, driven by durable stateful operations with idempotency, audits, and cleanup. Build jobs never need production tokens; provisioners never run arbitrary repository scripts; deployment controllers consume only verified artifacts.

When boundaries are properly designed, platforms minimize the blast radius of malicious code and pipeline bugs, simplify partial-failure investigation, control costs and privileges, and provide predictable self-service. **Build in isolation, decide in the control plane, execute with least privilege, and verify side effects at providers** are the principles keeping IDPs both fast and safe to operate.
