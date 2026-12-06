# Managing Trusted Template Sources and Execution Permissions

## 1. Why Are Templates a Critical Security Boundary in an IDP?

In an **Internal Developer Platform (IDP)**, project templates let developers self-serve repositories, application skeletons, pipelines, deployment configs, service catalog metadata, and sometimes cloud resources. This eliminates repetitive work while creating a concentration of privilege: **a template executed with broad permissions can affect many repositories, infrastructure resources, and teams**.

A template is not always plain text waiting for variable substitution. It can declare steps calling APIs, executing scaffolder actions, installing dependencies, creating repositories, configuring CI, registering catalog entities, and provisioning namespaces or databases. Therefore, "where does the template live?" must be paired with "**who can publish it, who can invoke it, under which identity does it run, what is it permitted to do, and what proof verifies the exact approved version ran?**"

For example, a developer on `team-checkout` wants to create `orders-api`. The portal lists `node-http-service`. If users could swap the template source for an arbitrary Git URL, they could inject malicious generator or CI code. If every action ran under one organization-wide admin token able to create or delete production resources, a step meant only to "create a repo" could tamper with other teams' resources.

**This lesson focuses on trusted template sources and execution permissions.** Together, they protect the self-service experience: developers bootstrap services quickly along the golden path while the platform controls which code executes and the exact scope of every operation.

### Learning Outcomes

After this lesson, you will be able to:

1. Map trust boundaries across the portal, template registry, generator, action plugins, and Git/cloud/catalog providers.
2. Distinguish approved templates from untrusted developer inputs, runner execution, and generated artifacts.
3. Design a template registry with signing/provenance verification and immutable version references.
4. Define least-privilege capabilities and permissions scoped by action, caller, owning team, and environment.
5. Isolate rendering/code execution, protect secrets, and prevent parameter injection.
6. Design auditing, policy testing, template revocation, and incident response for compromised templates.

## 2. Identifying Actors and Trust Boundaries

A service creation operation spans multiple systems, each with its own identity, configuration source, and privileges.

| Component | Data / Actions | What Should Never Be Trusted Automatically? |
| --- | --- | --- |
| Developer / portal | Service name, chosen owner, workload, environment | Form inputs, hidden fields, and arbitrary client payloads |
| Self-service API | Authentication, policy checks, operation persistence | Client-side permission checks or stale prior decisions |
| Template registry | Approved templates, manifests, versions, sources | Mutable tags or source repos with lax write access |
| Renderer / scaffolder | Reads template, substitutes variables, orchestrates steps | Rendered content and scripts from unverified templates |
| Action / plugin | Calls Git provider, CI, catalog, cluster, or cloud | Availability of a plugin in runtime does not authorize every call |
| Git / CI provider | Creates repos, branches, workflows, and runs code | Committed workflows can be modified afterward |
| Cloud / Kubernetes | Provisions resources, deploys workloads | Passing manifest lint or `plan` is not permission to apply |
| Catalog / telemetry | Registers service, assigns owner, emits observability | Self-declared user metadata or unverified constructed links |

Answer three separate questions:

- **Is the source trusted?** Did the template artifact come from an authorized repository and publisher matching the approved digest/version?
- **Is the request authorized?** Is the developer authenticated and permitted to create projects for the selected owner and resources?
- **Is execution properly scoped?** Do the runner and actions hold only the credentials, network access, filesystem access, and API scopes required for that operation?

A validly signed template **never replaces** caller authorization. Conversely, a developer authorized to create services **must not gain arbitrary permission to run generator code from unapproved sources**.

### Trust Flow Diagram

~~~mermaid
flowchart TD
    U[Developer / CLI / Portal] -->|Request + identity| A[Self-service API]
    A -->|Authorize request| P[Policy + Identity + Quota]
    A -->|Resolve approved template| R[Template Registry]
    R -->|Artifact digest + provenance| V[Verification Gate]
    V -->|Verified bytes| S[Isolated Scaffolder]
    A -->|Narrow capability grant| S
    S -->|Scoped action| G[Git Provider]
    S -->|Scoped action| C[Service Catalog]
    S -->|Scoped action| I[Provisioning API]
    I -->|Authorize again| P
    I -->|Provider identity| K[Cloud / Cluster]
    S -->|Logs + outputs| O[Operation Store / Audit]
    G -->|Real repository ID| O
    C -->|Real catalog ref| O
    K -->|Real resource IDs| O
~~~

**Every arrow crossing a boundary requires an explicit contract.** Data from the portal to the API is untrusted input; templates moving from the registry to the scaffolder need identity and content verification; calls from the scaffolder to the Git provider require organization-scoped authorization; and calls from the provisioning API to clusters must not rely on shared renderer privileges.

## 3. Threat Modeling Before Designing Permissions

You cannot design permissions simply by looking at UI buttons. Identify assets, threat actors, and abuse paths first.

### Critical Assets

- Tokens or workload identities capable of creating repositories, pipelines, and infrastructure.
- Source code, dependencies, secret references, build artifacts, and provisioned resources.
- Owner metadata, data classifications, Git permissions, IAM roles, quotas, and billing labels.
- Audit logs, provenance records, the template registry, and trust policies.
- IDP runtime infrastructure: runners, queues, APIs, action plugins, and artifact caches.

### Realistic Abuse Scenarios

| Scenario | Attack Vector | What Must Be Prevented |
| --- | --- | --- |
| **Spoofed template source** | Caller replaces template URL with personal repo | Resolve template ID/version strictly from approved registry |
| **Mutable tag swap** | Reviewed tag is moved to a different commit | Pin immutable digest/commit; re-verify at execution |
| **Over-privileged plugin** | Generic action can call unrestricted APIs | Plugin allowlist, capability scopes, code review, sandboxing |
| **Owner spoofing** | Caller submits `ownerTeam=platform-team` | Authorize against real caller identity, never form text |
| **Parameter injection** | Name/description injected into shell/YAML/expressions | Type-safe validation, context-aware serialization, no eval |
| **Secret leakage** | Generator prints tokens into files, logs, or workflows | Secret managers, runtime identities, log redaction |
| **Cloud privilege abuse** | Template creates cluster-wide roles or prod resources | Deny-by-default, quotas, approvals, provider/admission checks |
| **Supply chain attack** | Uncontrolled skeleton or upstream dependencies | Source pinning, provenance/scans, generated artifact checks |
| **Runner compromise** | Package install script runs with host/cloud creds | Ephemeral runners with filesystem/network/credential isolation |
| **Duplicate creation** | Retry after timeout runs creation action twice | Idempotency, atomic reservations, real provider readback |

These are **defensive scenarios to guard against**, not claims that any specific tool is vulnerable. Controls scale with risk: multi-tenant cloud platforms with shared runners and extensible templates need stricter isolation than static file renderers.

## 4. Defining a Trusted Template Source

A trustworthy registry is more than a list of Git URLs. It must publish **template identity, owner, version, approval status, and source provenance**.

### Minimum Attributes of a Template Release

| Attribute | Example | Protective Role |
| --- | --- | --- |
| `templateId` | `node-http-service` | Stable identifier preventing arbitrary user URLs |
| `version` | `2.3.0` | Inventoryable release version |
| `sourceRepository` | `example-org/platform-templates` | Repository governed by owning team |
| `sourceRevision` | Full Git commit SHA | Exact revision of source tree |
| `artifactDigest` | SHA-256 of packaged bundle | Verifies fetched bytes weren't tampered with |
| `publisherIdentity` | Approved release pipeline identity | Identifies who/what published the release |
| `provenance` | Source, builder, and workflow attestation | Verifies the release chain |
| `declaredActions` | `repo:create`, `catalog:register` | Baseline for matching required permissions |
| `approvalStatus` | `approved` or `revoked` | Blocks end-of-life or revoked templates |
| `ownerRef` | `group:default/platform-team` | Accountability for releases and incidents |

Never treat `version` alone as immutable proof: mutable tags or release names can be overwritten if storage is unprotected. Map versions to immutable digests/commits and **verify fetched bytes against that mapping** at runtime.

### Trust Tiers for Sources

Consider three tiers:

1. **Official/managed:** owned by the platform team; permitted to invoke verified contract actions.
2. **Approved delegated:** application teams allowed to publish templates within a narrower scope; tighter default permissions and capability review required.
3. **Experimental:** tested in isolated sandboxes with zero privileged credentials, restricted egress/publishing, and no production resource access.

Avoid rules trusting "any repo in our Git organization" when many teams hold write access. **Trust must bind to owner, publisher pipeline, version, and review controls**, not just Git org membership.

## 5. Publishing and Verifying Provenance

**Provenance** answers where a template came from, which pipeline built it, and from which revision and artifact. A signature proves an artifact binds to a specific signer identity; it **does not automatically prove the contents are safe or that the signer is authorized to publish**.

A sound chain of custody:

1. Only designated release repos/branches may supply official templates.
2. Repo changes require pull requests, `CODEOWNERS`, scoped reviews, and mandatory checks.
3. Release pipelines run under a controlled identity, build artifacts from an exact revision, compute digests, and emit provenance/attestations where supported.
4. The registry records the manifest and artifact digest, marking `approved` only after gates pass.
5. At execution, the scaffolder resolves version to digest, fetches exact bytes, and verifies checksum/signature/provenance against policy before proceeding.
6. Operation records store the template ID, revision, digest, and policy version actually used.

~~~mermaid
sequenceDiagram
    participant M as Template Maintainer
    participant CI as Release Pipeline
    participant R as Approved Registry
    participant S as Scaffolder
    M->>CI: Merge reviewed PR
    CI->>CI: Test, package, compute digest
    CI->>R: Publish artifact + provenance
    R-->>CI: Version + approved digest
    S->>R: Resolve templateId@version
    R-->>S: Digest + verification metadata
    S->>S: Verify exact artifact bytes + signer policy
    S->>S: Render/execute only on PASS
~~~

Tool-agnostic registry manifest example:

~~~yaml
# Illustrative organization-defined schema, not built-in Backstage config
apiVersion: idp.example/v1
kind: ApprovedTemplateRelease
metadata:
  templateId: node-http-service
  version: 2.3.0
  ownerRef: group:default/platform-team
spec:
  source:
    repository: example-org/platform-templates
    revision: "<full-commit-sha>"
  artifact:
    digest: "sha256:<actual-64-hex-digest>"
    provenanceRef: "registry://provenance/node-http-service/2.3.0"
  publishing:
    allowedBuilder: platform-template-release
  state: approved
~~~

Bracketed values are **placeholders requiring real values**, not production-ready entries. With OCI registries, Git, or object stores, verify digest semantics, signers, builder identity, and access controls accordingly. Checking a checksum without securing where the checksum is stored lets an attacker swap both artifact and checksum.

### Preventing Source Time-of-Check/Time-of-Use (TOCTOU)

If review checks tag `release-2.3` and execution fetches that tag again later, the tag may have moved. **Resolve once to an immutable content digest/commit**, verify at fetch time, and pass those exact verified bytes to both rendering and execution. Never switch source revisions between validation and resource provisioning.

## 6. Who Can Publish and Approve Template Changes?

Permission to **publish templates** is completely distinct from permission to **use templates**. If any developer can push templates into the official catalog unreviewed, the registry loses its value as an approved source.

| Role | Appropriate Permissions | Must Not Automatically Hold |
| --- | --- | --- |
| Template maintainer | Open PRs, edit source of owned templates | Instant publish or expanding action privileges |
| Template reviewer | Review source, tests, and output contracts | Production cloud permissions |
| Release pipeline | Sign/publish verified artifacts to registry | Read unrelated secrets or modify other repos |
| Registry approver | Transition release state to approved/revoked | Bypass source/provenance checks |
| Developer consumer | Select supported template versions and submit requests | Edit official templates or run arbitrary URLs |
| Policy administrator | Define allowed capabilities and exceptions | Arbitrarily deploy teams' application code |
| Platform operator | Operate engine, runners, and revoke releases | Implicit ownership of app repositories |

Tighten review requirements when changes touch **executable code**, **action plugins**, **CI permissions**, or **resource provisioning**. A README edit may need standard review; changing a template from creating private repos to provisioning production write roles requires security and privilege review.

Separate **template authors**, **permission approvers**, and **release pipeline identities**. In smaller organizations, people may hold overlapping roles, provided audit trails and change controls stay distinct.

## 7. Declaring Capabilities Before Running Actions

A strong pattern is requiring each template to declare **the maximum capabilities it may invoke**. Execution workflows must still authorize per request, because a developer does not inherit permission over every resource merely by picking a template.

Illustrative internal capability contract:

~~~yaml
# Policy/manifest pseudocode, not a specific product schema
templateId: node-http-service
templateVersion: 2.3.0
capabilities:
  - action: repository.create
    scope:
      organizations: [example-org]
      visibility: [private, internal]
  - action: repository.configure
    scope:
      policyProfile: standard-service
  - action: catalog.register
    scope:
      kinds: [Component]
      namespaces: [default]
  - action: environment.request
    scope:
      environments: [dev]
      resourceProfiles: [small, medium]
deniedCapabilities:
  - repository.delete
  - cloud.iam.admin
  - environment.production.apply
~~~

This is an **illustrative design** showing a template's "requested privileges"; real systems need enforceable schemas and policy engines. Allowed execution should be the **intersection** of:

- Platform-approved capabilities for that **template version**;
- Permissions and groups of the **authenticated caller**;
- Policies for the **owning team, resource type, data classification, and environment**;
- Actual privileges of the **service identity granted to the action**;
- Permissions enforced by the **provider or admission controller** at apply time.

If any layer denies, halt or route to a formal approval workflow. Never treat a template's self-declared `approved: true` flag as authorization.

### Avoid Overly Generic Action Names

A generic `run:command` action can do almost anything when given shell, filesystem, network, and broad credentials. For repository creation, prefer **narrowly scoped actions** like `repository.create` accepting a resolved organization, policy profile, and idempotency key. This is far safer and easier to audit than assembling `gh repo create ...` shell strings from user inputs.

When generic execution is unavoidable, restrict it to specially reviewed templates running inside sandboxes with zero out-of-contract access and strict resource caps.

## 8. Caller Authentication and Resource-Scoped Authorization

A self-service request typically contains an authenticated developer and selections: service name, owning team, environment, and workload kind. **Never treat `ownerTeam` from the request body as proof of team membership.**

Suppose caller Alice belongs to `team-checkout` and requests `orders-api` for `group:default/team-checkout`:

1. API authenticates Alice via SSO/OIDC or organizational IAM.
2. API resolves the group from identity/catalog and verifies Alice is authorized to create for that group.
3. Policy resolves allowed Git organization, namespace, region, and quota.
4. API resolves the template version from the approved registry, ignoring any caller-supplied URLs or scripts.
5. Provisioning actions are constrained strictly to approved scopes.
6. Provider outputs are read back; the operation logs real resource IDs, caller, and policy decisions.

Example decision table:

| Request | Expected Outcome | Reason |
| --- | --- | --- |
| Alice creates private repo for her team using approved template | Allowed if quota/constraints pass | Valid permissions and capabilities |
| Alice sets owner to `platform-team` without delegation | Denied | Cannot spoof owner |
| Alice requests public repo for confidential data | Denied | Violates data policy |
| Alice uses experimental template to provision prod database | Denied or requires separate approval | Template and caller lack capability |
| Same request retried after timeout | Returns existing operation or resumes safely | Idempotency and reservation |
| Alice sends `templateSource=https://random.example` | Reject field or ignore per strict contract | Callers cannot swap approved sources |

Permissions change over time: users leave teams, quotas fill up, or production freezes occur. **Re-verify authorization right before external side effects**, rather than relying permanently on form preview checks.

## 9. Execution Identities, Short-Lived Credentials, and Least Privilege

A template may create repos, assign Git teams, register catalog entries, and request dev infrastructure. Using **one organization-wide admin token** across all actions introduces unnecessary blast radius.

### Three Identities to Separate

- **Requester identity:** who submitted the request and on behalf of which team? Drives authorization, audit, and ownership.
- **Execution identity:** which worker/runner executes the operation? Governs registry access, action dispatch, and state updates.
- **Provider-scoped identity:** targeted credential operating on the Git host, cloud account, cluster, or catalog with minimal permissions.

Use **delegation**: actions receive short-lived credentials scoped to a specific resource, organization, or environment. With cloud federation/OIDC, restrict trust policies by issuer, audience, repository/workflow/subject, and supported claims. OIDC alone **does not make credentials safe** if the trust policy accepts any workflow on any branch.

### Example Action → Permission Mapping

| Action | Permissions Needed | Permissions Not Needed |
| --- | --- | --- |
| `renderSkeleton` | Read approved artifact, write temp output dir | Cloud IAM, production secrets |
| `createRepository` | Create repo in target org with approved visibility | Delete other repos, org-wide admin |
| `configurePipeline` | Configure settings/rulesets on the new repo per policy | Run production deployments |
| `registerCatalog` | Register entity in target namespace/owner | Global catalog administration |
| `requestDevNamespace` | Call provisioning API for dev profile | Direct `cluster-admin` privileges |
| `publishArtifact` | Push to target registry/path in protected environment | Read unrelated secrets |
| `applyProduction` | Production permissions via separate approval flow | Triggered by ordinary repo creation templates |

Separate dev environment creation from production deployment. If teams need self-service production provisioning, define a separate golden path with tailored policies, approvals, evidence, and service identities rather than elevating permissions for every scaffolder run.

### Credential Handling Rules

- Never place tokens in template sources, generated repository YAML, `.env.example`, stdout, or catalog metadata.
- Never pass full secrets into processes performing only static rendering.
- Issue credentials per action or step, favoring short-lived, revocable identities.
- Secret references must point to secret managers under access policy; templates never copy secret values into Git.
- Audit logs can record **credential ID/type and timestamp**, never raw token strings.
- After operations finish, close sessions, wipe temporary workspaces, and revoke ephemeral grants where supported.

## 10. Sandboxing and Isolating Executable Code

Templates may run renderers, action plugins, package installs, and hooks. These become attack surfaces if engines process untrusted code or inputs with high privileges.

### Isolation Surfaces to Address

| Surface | Control | Risk Mitigated |
| --- | --- | --- |
| Filesystem | Ephemeral workspace, block path traversal, minimal mounts | Prevents reading host or cross-job files/secrets |
| Process | Ephemeral container/VM, non-root user, dropped capabilities | Limits host manipulation |
| Network | Egress allowlists, block cloud metadata endpoints, DNS policy | Prevents exfiltration and unintended API calls |
| Credentials | Inject only step-needed, short-lived scoped tokens | Bounds blast radius if one step is compromised |
| Resources | Timeouts, CPU/memory/disk/process quotas, concurrency caps | Prevents infinite loops and resource exhaustion |
| Dependencies | Approved artifact/package mirrors, checksum verification | Blocks malicious packages in build steps |
| Logs/output | Redaction, size limits, retention, access controls | Reduces sensitive data leaks |
| Cross-tenant isolation | No shared writable caches, tokens, or workspaces across teams | Prevents cross-team interference |

Never mount the Docker socket or admin cloud credentials into a renderer just to run a convenient shell script. Runners can render files **with zero internet egress**, opening connections step-by-step only to explicit service APIs.

Isolation controls must match threat reality. Ephemeral non-root containers reduce risk but **are not absolute isolation**; higher-risk arbitrary code workloads may require VMs/microVMs, kernel policies, and stricter egress controls.

### Separating Rendering from Provisioning

~~~mermaid
flowchart LR
    A[Verified Template] --> B[Renderer Sandbox]
    B -->|Generated files + manifest| C[Static Validation]
    C -->|Requested actions| D[Authorization Engine]
    D -->|Scoped credentials| E[Provisioning Worker]
    E --> F[Git / Catalog / Cloud Providers]
    E --> G[Audit + Readback]
~~~

Separating these stages ensures the renderer **holds zero infrastructure credentials**. It emits checked files and an execution plan; the provisioning worker evaluates authorization and runs well-scoped actions. While not mandatory for every IDP, this boundary shines in multi-template or multi-tenant environments.

## 11. Untrusted Inputs: Preventing Template and Command Injection

Even when a template is approved, **developer-supplied inputs remain untrusted data**. Values like `displayName`, `description`, branch names, or environments can land in YAML, JSON, Markdown, shells, URLs, file paths, Helm values, or SQL. Each context demands proper handling.

### Input Handling Rules

1. **Schema validation:** enforce types, lengths, enums, and allowed characters; re-validate on the backend.
2. **Semantic validation:** confirm owner exists, region is supported, name is unique, and quota suffices.
3. **Context-aware encoding:** generate YAML/JSON via serializers; escape Markdown/HTML/URLs appropriately.
4. **Never evaluate input:** never treat user strings as template expressions, JavaScript, or shell commands.
5. **Never let input select source/code:** template URLs, action IDs, plugin classes, and executables must come from approved version allowlists.
6. **Path safety:** resolve canonical paths inside the workspace, rejecting `../`, escaping symlinks, and banned filenames.
7. **Keep logs clean:** requests may hold internal descriptions, and credentials must never be accepted as public inputs.

### Dangerous Pattern and Safer Alternative

Suppose an action builds a shell string to create a repository:

~~~typescript
// Anti-pattern pseudocode: NEVER do this with user input.
const cmd = "git clone " + input.templateUrl + " " + input.serviceName;
await shell(cmd);
~~~

If `templateUrl` or `serviceName` is poorly constrained, input turns into command injection. A safer approach **forbids user-supplied sources** and uses provider APIs/SDKs instead of shells:

~~~typescript
// Tool-agnostic pseudocode: interfaces are illustrative.
const approved = await registry.resolveApproved(
  request.templateId,
  request.templateVersion
);

await verifier.assertArtifactMatchesPolicy(approved);

const input = validateAndNormalize(request.parameters);
const owner = await identity.resolveOwner(input.ownerTeam);
await authorization.assertCanCreate(caller, owner, approved.capabilities);

const repo = await gitProvider.createRepository({
  organization: policy.resolveOrganization(owner),
  name: input.serviceName,
  visibility: policy.resolveVisibility(input.dataClassification),
  idempotencyKey: request.idempotencyKey
});
~~~

This is **pseudocode**, not a drop-in API. It illustrates the sequence: fetch source from an approved registry, validate inputs, authorize against real identity, and invoke providers with structured arguments. If an external process is strictly necessary, pass an explicit argument vector without shell interpolation, inside a sandbox with minimal privileges.

### Do Not Confuse Valid Placeholders with Injection

Generated workflows contain runtime expressions like `${{ github.sha }}` or framework template syntax. Unresolved-token scans must distinguish **scaffolder renderer syntax** from **permitted CI/Helm/application syntax**. Blindly stripping curly braces breaks workflows or introduces new injection bugs.

## 12. Governing Action Plugins and Shared Components

Many IDPs rely on **scaffolder actions/plugins** to create repos, register catalogs, request clusters, push code, or trigger workflows. These extension points execute external side effects.

### Plugin Approval Gates

| Gate | Questions |
| --- | --- |
| Ownership | Which team owns the plugin, reviews PRs, and handles incidents? |
| Source & supply chain | Where do code, dependencies, packages, and provenance come from? |
| Contract | What are the input/output schemas, errors, idempotency, and side effects? |
| Privilege scope | Which exact Git/cloud/catalog scopes does the action need? |
| Isolation | Does it run in-process or in an isolated worker? What network/file access does it have? |
| Input safety | Does it invoke shells, eval, template engines, or arbitrary HTTP URLs? |
| Auditing | Does it log caller, resource ID, action version, outcome, and policy decision? |
| Retry safety | Do timeouts or failures after resource creation cause duplicates? |
| Versioning | Are support windows, compatibility tests, and rollbacks defined? |
| Revocation | If compromised, can the action/version be disabled immediately? |

A plugin named `create-service` is not automatically safe. Inspect the exact APIs and credentials it requires. **Even approved plugins must undergo request-time authorization**, because permitted resource scopes vary per request.

### Transitive Dependency Risks

An action safe today may pull a compromised dependency tomorrow, or a template may invoke a reusable CI workflow on a floating branch. Pin actions, packages, and workflows; maintain lockfiles; scan dependencies; and check provenance. Automated, tested version-bump PRs keep code patched without silent drift.

### When Using Backstage or Specific Tools

Many platforms build catalogs and scaffolders from plugins. **Do not infer exact product syntax from illustrative manifests in this lesson.** When configuring Backstage Scaffolder, verify your exact version, enabled built-in/custom actions, template/action authorization framework, and Git/catalog policies. A valid action ID in a template file does not guarantee that target providers permit the action.

## 13. CI/CD Permissions in Generated Repos as a Second Defense Layer

Templates often generate repos with CI workflows that run later under identities separate from the scaffolder. **Generated CI/CD permissions must be governed independently**, since app teams modify repo code after creation.

### Minimal Verification Workflow Example

~~~yaml
name: Verify service

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version-file: .nvmrc
          cache: npm
      - run: npm ci
      - run: npm test
      - run: npm run build
~~~

This YAML **illustrates structure**, not a production-approved file. In production, pin actions by **approved commit SHA** and align runtime/lockfile versions. Verification pipelines do not need registry write tokens, `id-token: write`, or production secrets.

For publish/deploy, use protected jobs/workflows and environments enforcing branch/tag/review policies, granting OIDC tokens and cloud roles only where strictly needed. Guard against untrusted pull requests, forks, and privileged workflow triggers. Enforce CI policies via Git host settings/rulesets/providers wherever possible, since YAML inside a repo can be edited.

### Actions Templates Must Not Enable Arbitrarily

- Switching repos to public when data classification is `internal` or `confidential`.
- Disabling branch protection or mandatory security scans to get "faster green builds."
- Running untrusted PRs with release credentials.
- Attaching wildcard org-wide cloud roles.
- Creating static repo secrets or embedding tokens in sample files.
- Adding workflows that auto-deploy to production immediately on scaffold.

## 14. Building a Policy Layer Independent of Template Files

**Template files are reviewed content; the policy engine makes authorization decisions.** Never embed all access rules inside templates where maintainers or developers can bypass them.

Example policy checkpoints:

| Stage | Condition | Enforcement Point |
| --- | --- | --- |
| Select template | ID/version approved, not revoked | Template registry and self-service API |
| Render | Inputs match schema, valid source digest | Backend + verifier |
| Create repository | Caller authorized, org/visibility match policy | API authorization + Git provider |
| Configure CI | Branch protection, default permissions, trusted runners | Git rulesets, CI provider |
| Provision infra | Environment, quota, allowed region/profile | Provisioning API + policy engine |
| Deploy | Approved image registry/provenance, security context | CD system + admission/provider |
| Register catalog | Valid owner, entity schema, registration rights | Catalog API/policy |
| Emit telemetry | Secret/PII scrubbing, retention, access control | App/collector/backend policies |

Static checks provide fast feedback, but **authorization must be enforced at the point of action**. Passing IaC lint never entitles a pipeline to create a production namespace just because it came from a standard template.

### Handling Additional Approvals

An action may exceed default capabilities without being permanently banned. Provisioning a production database might require an authorized owning group, a change request, and data-classification approval.

Approval workflows should display a **concrete plan**: resource type, environment, owner, cost/quota impact, and granted permissions. Once approved, the backend must verify that request/resource/version have not changed—never let an old approval apply to a mutated payload.

Avoid adding manual approvals to low-risk dev golden paths, as that destroys self-service speed. Scope capabilities so low-risk tasks run automatically within approved bounds.

## 15. Atomic Checks, Idempotency, and Side-Effect Steps

Authorization valid when a user opens a form may no longer hold at provisioning time—quotas may exhaust or repo names may be claimed. Move permission checks and reservations as close to side effects as possible.

### Safe Orchestration Sequence

~~~mermaid
sequenceDiagram
    participant U as Developer
    participant A as IDP API
    participant R as Approved Registry
    participant P as Policy / Identity
    participant W as Scoped Worker
    participant G as Git Provider
    U->>A: Create orders-api + idempotency key
    A->>P: Authorize caller, owner, quota
    P-->>A: Scoped decision
    A->>R: Resolve immutable template digest
    R-->>A: Approved artifact
    A->>A: Reserve name / create operation atomically
    A->>W: Execution plan + approved capabilities
    W->>P: Recheck sensitive action before call
    W->>G: Create repo with scoped identity
    G-->>W: Actual repository ID
    W->>A: Save step output + audit
    A-->>U: Operation status + real URL
~~~

**Idempotency:** retrying with the same key and payload returns the same operation/result. Reusing the key with a different payload must be rejected. Checking name availability and creating without atomic reservation causes race conditions under concurrent requests.

**Partial failure:** if repo creation succeeds and catalog registration fails, save `repositoryId` and support retrying just catalog registration. Never use admin tokens to wipe resources blindly for a "clean rollback"; cleanup requires explicit ownership, preconditions, and compensation authority.

**Time-of-check/time-of-use:** if policies, template approvals, or team memberships change between queuing and worker execution, re-evaluate before sensitive actions—especially for production resources and ephemeral credentials. Cancel or pause for re-verification if trust changed.

## 16. Auditing and Explainability of Security Decisions

When a template creates the wrong repo or resource, platform teams must know **who requested it, which template ran, which action used which permissions, and what the provider actually created**.

### Sample Audit Event

~~~json
{
  "operationId": "op-8127",
  "eventType": "action.authorized",
  "timestamp": "2026-12-01T09:00:00Z",
  "requester": "identity:example/developer-123",
  "ownerRef": "group:default/team-checkout",
  "templateId": "node-http-service",
  "templateVersion": "2.3.0",
  "templateDigest": "sha256:<verified-digest>",
  "action": "repository.create",
  "resourceScope": "example-org/orders-api",
  "policyDecision": "ALLOW",
  "policyVersion": "repo-policy-v5",
  "requestId": "req-8127"
}
~~~

This is an **illustrative internal event**, not a mandatory OpenTelemetry or cloud schema. Replace digest and identity placeholders with real values. In practice, also log execution identity ID, action/plugin version, signature verification result, provider request ID, resource ID, final outcome, and latency.

### Audit Principles

- Keep audit logs immutable or tamper-evident within infrastructure capabilities.
- Correlate `operationId` across the API, registry, runner, provider, and catalog.
- Record policy ID/version and denial reasons or approval IDs, not just an `ALLOW` boolean.
- Never log tokens, private keys, secret-bearing payloads, or unnecessary personal data.
- Apply role-based access and retention policies to logs; restrict sensitive views to authorized roles.
- Log template revocations and action permission changes to trace impacted operations.

A log reading "create succeeded" without repo ID, digest/version, and execution identity hinders investigations. Conversely, dumping all runner environment variables "for easier debugging" risks exposing secrets.

## 17. Testing Trusted Sources and Execution Permissions

Verifying "the template renders" is necessary but insufficient. Tests must prove **templates cannot execute untrusted sources or out-of-contract permissions**.

### Recommended Test Matrix

| Scenario | Expected Behavior |
| --- | --- |
| Approved template version, valid digest and signer | Runs if caller and resource policies also pass |
| Missing source revision or moved tag | Rejected, or fetches exact approved immutable digest |
| Artifact bytes differ from digest | Blocked before render/execution |
| Valid signature from unapproved signer | Rejected by publisher policy |
| Template marked `revoked` | Rejects new requests; handles pending ops per policy |
| User submits external `templateUrl` | Rejects field or request |
| Caller outside owner team | Rejected by authorization |
| Dev-only template requests production | Rejected or requires explicit approval, never self-escalates |
| Action attempts API outside declared capabilities | Blocked at action/backend/provider |
| Renderer tries reading host filesystem or cloud metadata | Blocked by sandbox/egress controls |
| Input contains `../`, shell metacharacters, or expressions | Validated/escaped; no injection or workspace escape |
| Template contains real token | Blocked by secret scanning before release |
| CI workflow grants write access on untrusted PR | Blocked by template release policy |
| Retry with same idempotency key | Produces no duplicate resources |
| Connection lost after repo creation | Readback and safe step resume with full audit |
| Policy/membership changes between queue and execute | Re-evaluated prior to sensitive actions |
| Plugin version bumped outside allowlist | Blocked from running unapproved version |

Run these across unit tests for policies/schemas, integration tests with mock registries and test identities, and sandbox end-to-end tests with test Git/catalog/cloud tenants. Never place production credentials inside environments running untrusted code.

### Negative Tests Matter More Than "Check Exists"

Example test for denying production requests:

~~~text
Given: template node-http-service@2.3.0 is approved
And:   template only grants environment.request capability for dev
And:   valid developer belongs to team-checkout
When:  request specifies environment=production
Then:  policy rejects before calling cloud provider
And:   zero production resources are created
And:   audit records DENY, rule ID, and operation ID
And:   response identifies missing permission and supported channel
~~~

Verify **side effects truly did not occur**: an API returning an error after a provider already created a resource still leaves risk behind. Similarly, "renderer exited 0" does not prove zero exfiltration if the sandbox lacks observability.

## 18. Template Revocation, Incident Response, and Blast Radius Containment

A previously approved template or plugin can become unsafe due to leaked credentials, compromised dependencies, altered signers, validation bugs, or new policies. An IDP needs **revocation and impact investigation workflows**.

### Response Procedure

1. **Detect and triage:** identify affected template ID/version/digest, action/plugin, credentials, and scope; Security and Platform coordinate triage.
2. **Block new runs:** mark the release `revoked`/`quarantined` in the registry so it can no longer resolve. Disable affected capabilities/plugins if needed.
3. **Inspect pending operations:** cancel or re-verify queued jobs; for active jobs, revoke credentials or stop workers within system capabilities.
4. **Rotate affected secrets/roles:** rotate or revoke compromised tokens and audit provider/service identity permissions.
5. **Inventory created resources:** query audit trails for repos, pipelines, catalog entities, and cloud resources created during the exposure window.
6. **Investigate and remediate:** scan generated files/CI, inspect Git history/artifacts, check policy drift, and address root causes.
7. **Publish a safe release:** review, test, attest, and approve a new version/digest—never silently overwrite old tags and erase history.
8. **Migrate consumers:** send PRs or upgrade plans to generated repos; verify source and runtime rather than assuming the new release fixes old repos.
9. **Post-incident review:** update rules, tests, runner isolation, detection, support docs, and metrics.

**Never bulk-delete repositories created from a revoked template.** Many contain legitimate business code and data. Scope impact accurately, engage owners, and execute destructive actions only with explicit authorization and evidence.

### Blast Radius by Distribution Mechanism

| Compromised Component | Potential Impact | Mitigation |
| --- | --- | --- |
| Template release used to create repos | Repos created during window may hold flawed files | Halt release, inventory lineage, send migration PRs |
| SHA-pinned reusable workflow | Primarily repos bumped to compromised ref | Revoke version, open PRs reverting/pinning safe ref |
| Floating-branch workflow | Broad impact across subsequent runs | Lock branch/pin refs, stop workflows, audit runs |
| Lockfile-pinned SDK | Repos/images containing vulnerable version | Update dependency, rebuild, redeploy |
| Scaffolder-executed plugin | Operations invoking plugin with granted scopes | Disable plugin, revoke creds, audit side effects |
| Runtime platform API | Consumers calling API directly | Roll back/canary provider, maintain compatibility |

## 19. Measuring Source and Permission Controls as a Product

Security controls succeed when they protect resources tightly while still letting developers complete golden paths without constant permission tickets.

| Metric | How to Measure | What to Analyze |
| --- | --- | --- |
| Trusted-source coverage | % of operations using approved digests and valid provenance | Are unverified fallbacks still open? |
| Template verification failures | Failure rate by digest, signer, version, policy | Release pipeline bugs or real tampering? |
| Permission denial rate | `DENY` / valid requests, by rule and template | Are forms/permissions causing friction? |
| Privilege overgrant | Actions/identities holding broader scope than contracted | Trim privileges and split steps |
| Credential exposure incidents | Tokens/secrets in templates, logs, or artifacts | Fix in source, runner, or logging pipeline |
| Time to first safe repository | Request to repo passing all mandatory guardrails | DX impact of auth/verification gates |
| Sandbox escapes / blocked attempts | Telemetry/tests catching out-of-scope actions | Isolation effectiveness |
| Template revocation lead time | Risk detection to blocking new executions | Incident responsiveness |
| Remediation coverage | % of affected consumers verified patched | Gap between template fix and fleet fix |
| False-positive / exception age | Valid denials vs. aging exceptions | Policy accuracy and support responsiveness |

Avoid placing user emails, tokens, or payloads into high-cardinality **metric labels**; use bounded IDs/rule codes and role-restricted audit logs. Interview developers occasionally after denials to learn whether error messages, required permissions, and remediation paths made sense.

**A good guardrail** fails by field and rule, names the exact missing permission, links to the official access workflow, and never forces developers to run privileged manual commands to "work around" the platform.

## 20. Practical Scenario: Letting `team-checkout` Create `orders-api` Safely

**Context:** a Checkout developer selects `node-http-service@2.3.0` in the portal. The template runs three actions: render source, create a private repo in `example-org`, and register the catalog entry. Production databases are outside this golden path.

### Pre-Execution Design

**Step 1 — Trusted source.** Portal lists only approved versions. Self-service API takes `templateId` and `version`, resolves digest and signer metadata from the registry, and verifies the exact artifact before rendering. Callers cannot inject external Git URLs.

**Step 2 — Inputs and identity.** API authenticates the caller and verifies membership/delegation for `group:default/team-checkout`. `serviceName=orders-api` passes naming schemas; uniqueness and quota are checked at creation time.

**Step 3 — Build execution plan.** Plan contains only `renderSkeleton`, `repository.create`, `repository.configure`, and `catalog.register`. Every step fits approved capabilities; production environments and repo deletion are absent.

**Step 4 — Isolated render.** Runner fetches the verified artifact and renders inside an ephemeral workspace with zero provider tokens. Checks scan for leftover placeholders, secrets, and syntax errors; inputs cannot escape the output root or run commands.

**Step 5 — Narrow repo provisioning.** The provisioning action uses a short-lived credential scoped strictly to `example-org`. Repo is created private with branch rules applied. The operation logs real repository ID/URL; retries with the same idempotency key never create a second repo.

**Step 6 — Catalog registration.** Action registers `orders-api` with the verified owner. If registration fails, the operation enters `PARTIAL_FAILURE`, preserves the repo, and allows retrying only the catalog step.

**Step 7 — Handoff.** Portal returns real repository URL, catalog ref, pipeline link, and status per output contract. Audit preserves template digest, action versions, requester, policy decisions, and provider results.

**Step 8 — Post-creation tracking.** When newer templates ship or older sources show vulnerabilities, inventory locates `orders-api` via lineage and active refs; Platform proposes fixes while the Service Owner reviews and deploys under team permissions.

### Example API Response (Illustrative Data)

~~~json
{
  "operationId": "op-8127",
  "status": "READY",
  "template": {
    "id": "node-http-service",
    "version": "2.3.0",
    "verifiedDigest": "sha256:<actual-digest>"
  },
  "resources": {
    "repositoryUrl": "https://github.com/example-org/orders-api",
    "catalogRef": "component:default/orders-api"
  },
  "policy": {
    "decision": "ALLOW",
    "version": "repo-policy-v5"
  }
}
~~~

`READY` is valid only when **all mandatory contract steps succeed**. Links and digests above are illustrative; production code must read outputs from providers rather than synthesizing strings and assuming success.

### Discussion Questions

1. If a template is validly signed but the signer is outside the approved release team, should it run? Why or why not?
2. Why are permission to use a template and permission to create a production database two distinct decisions?
3. Why does `run:shell` carry a different risk profile from `repository.create` with a fixed scope?
4. When a template's Git tag moves after review, which controls guarantee the worker still executes the reviewed source?
5. If a provider token leaks in logs, beyond rotating the token, which resources and operations must be investigated?
6. If a new repo's CI has `contents: read` while deployment requires OIDC, how should permissions be structured?
7. The template itself is safe, yet a developer tries creating a resource for another team: which boundary must block it?
8. A revoked template already created 50 repos: how do you separate blocking new creations from remediating existing repos?

## 21. Acceptance Checklist for Trusted Sources and Execution Permissions

### Before Publishing a Template

- [ ] Template specifies ID, owner, version, official source, commit/digest, and approval status.
- [ ] Publishing passes PR/review and a controlled pipeline identity, with provenance/signatures per policy.
- [ ] Registry verifies artifact, publisher, and revision rather than trusting floating tags or arbitrary URLs.
- [ ] Every action/plugin defines contract, owner, version, capabilities, timeouts, idempotency, and revocation.
- [ ] Rendering and execution isolate privileges; ephemeral runners limit filesystem, network, and credentials.
- [ ] Schema/renderer handles inputs context-safely, preventing code/command/path injection.
- [ ] Zero hard-coded secrets in skeletons, CI, docs, outputs, or audits.
- [ ] Generated repo CI/CD enforces least privilege with protected publish/deploy steps.
- [ ] Backend policies and provider/admission controls enforce real authorization beyond YAML linting.
- [ ] Tests cover spoofed sources, wrong signers, digest mismatches, injection, overgrants, timeouts, and retries.

### Before and After a Service Creation Operation

- [ ] Caller is authenticated; owner team, quota, environment, and data policies are verified.
- [ ] Template version resolves to an immutable digest verified at execution time.
- [ ] Execution plan includes only actions within approved capabilities and request scope.
- [ ] Credentials are scoped per step with short lifetimes; never saved into repos or logs.
- [ ] Resource IDs and statuses are read back from providers; retries never duplicate resources.
- [ ] Audit links operation ID, requester, template digest, action, policy, and provider results.
- [ ] Procedures exist to revoke releases, disable actions, rotate credentials, and inventory consumers on risk.
- [ ] Developers receive specific policy denial messages and clear remediation channels.

**A trustworthy project template combines verified sources with request-scoped execution permissions.** In an Internal Developer Platform operated as an internal product, this trust layer lets developers create services and resources rapidly via self-service APIs while bounding the blast radius of buggy templates, spoofed sources, malicious inputs, or excessive privileges. The value of a golden path lies not merely in successful creation, but in proving **the right code ran, the right person requested it, and only authorized actions occurred**.
