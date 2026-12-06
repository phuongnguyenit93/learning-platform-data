# Verifying Content and Execution Permissions Before Admitting Components to the Platform

## 1. A Validly Signed Plugin Can Still Request Excessive Privileges

A team wants to install the `incident-helper` plugin so developers can view service logs directly inside the **Internal Developer Platform (IDP)**. The plugin is distributed from an internal registry, carrying a digest, a valid signature, and provenance from an approved pipeline. However, the update's manifest requests an additional `secrets.read-all` permission, the ability to call IAM-modifying APIs, and outbound connections to an unreviewed Internet endpoint.

This is no longer a simple question of "does the artifact have a trusted origin?" We must also check: **what does the code actually contain, where will it run, which data and systems can it reach and impact, are the new permissions necessary, and who is authorized to approve them?**

A signature verifies **integrity and signer identity under policy**; it does not prove that code matches business intent, has no vulnerabilities, or genuinely needs its declared permissions. Conversely, thorough permission review is useless if the runner fetches a different artifact after evaluation.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, an IDP is designed as **an internal product** helping developers self-create services, provision resources, and deploy via *golden paths*, tied to a service catalog, templates, self-service APIs, guardrails, operations, and developer experience metrics. Therefore, before a **template, plugin, or integration** is admitted to the platform, we need a **pre-execution admission gate** that evaluates simultaneously:

1. **Origin and content:** exact artifact, exact version/digest, from an authorized publisher/build, with code and configs inspected proportionally to risk.
2. **Permissions and execution scope:** which actor runs, which resources/data/networks it can access, and whether those bounds are technically enforced rather than merely declared.
3. **Deployment context:** service, team, tenant, environment, platform version, data classification, and impact level.
4. **Auditable decision:** pass, block, review required, or insufficient evidence, with reason codes, timestamps, and validity conditions.

**Central thesis:** *trusted publisher* does not equal *trusted behavior*, and *approved installation* does not equal *unrestricted execution*. Every boundary requires matching evidence, policy, and enforcement mechanisms.

### Learning Outcomes

After this lesson, you will be able to:

- Classify content and execution permissions of templates, plugins, integrations, and workflow actions.
- Define the data package required prior to an install/execution admission decision.
- Verify immutable artifacts and inspect contents, dependencies, hooks, configs, and sandbox behavior.
- Design permission manifests and compute **effective permissions** from requested permissions, policies, actors, environments, and expiration.
- Detect **privilege escalation, confused deputy, secret exposure, supply-chain substitution, SSRF, and TOCTOU**.
- Design admission workflows, policies, UI/API/CLI/Git checks, approvals, and safe revocations.
- Write test cases, build metrics, and operate controls as an IDP capability.

## 2. Three Questions to Keep Separate: Is It Authentic, Is It Safe, Is It Permitted?

Some workflows have only a `Verify signature` button. That is an important layer, yet insufficient.

| Decision Axis | Question | Typical Evidence/Controls |
| --- | --- | --- |
| **Identity + integrity** | Is this the exact artifact released by an allowed publisher? | Digest, signature, provenance, trust roots, source/build identity |
| **Content + behavior risk** | Do contents, dependencies, hooks, configs, and behavior fit the risk profile? | SAST/SCA/IaC/secret scans, manual review, permission diff, sandbox tests |
| **Execution authorization** | What may this component do, to which data/targets, in which environment, and until when? | Least-privilege policy, scoped identity, broker, sandbox/network enforcement, approval |

An artifact may be:

- **Validly signed yet blocked** for requesting platform-wide secret reads.
- **Apparently valid in code yet blocked** because publisher or digest cannot be verified.
- **Passing content checks in staging yet requiring production review** due to sensitive data.
- **Installed yet not activated** because runtime sandboxing cannot yet guarantee network limits.
- **Permitted to run yesterday yet suspended today** when a signer is revoked or permission policies tighten.

**Never collapse everything into a single `trusted=true` boolean.** Decisions must record **what was verified, what remains unknown, the approved scope, and runtime constraints**.

## 3. What Does "Admitted to the Platform" Encompass?

Content can enter an IDP through many more paths than a plugin installation screen.

| Kind | Examples | Content to Inspect | Execution Permissions That May Arise |
| --- | --- | --- | --- |
| **Service template** | Generates REST service, repo, and CI workflow | Skeleton, actions/hooks, IaC, dependencies, outputs | Create repositories, call cloud APIs, run scripts |
| **Frontend plugin** | Catalog widget, log viewer | JavaScript bundle, dependencies, iframe/message handlers | Read browser context, call backend, issue requests |
| **Backend plugin** | Scaffolder action, processor | Package, entrypoint, worker code, dependencies | Catalog writes, secrets, databases, network, cloud APIs |
| **Workflow action** | Build/publish/deploy step | Source/binary/container/action pin | CI tokens, artifact registries, clusters |
| **Integration/connector** | Git provider, observability, ticketing | Adapter, endpoint configs, webhook handlers | OAuth scopes, outbound/inbound data, repo actions |
| **Policy/config bundle** | Admission policies, templates | Rules, imports, versions, and variables | Widening/narrowing permissions and protective gates |
| **IaC module/chart** | Database, namespace, network | Plans, scripts/providers, manifests | Create/delete cloud resources and IAM |
| **Runtime extension** | Sidecar, operator/controller | Images, CRDs, deployment configs | Cluster read/write, admission/webhooks, secrets |

**What needs review is not only the uploaded file.** A template can generate a CI workflow that executes later; a plugin can load dynamic modules; an integration can receive OAuth tokens when a user clicks Connect. You must examine the **entire permitted execution path** and any dependencies the component pulls in.

## 4. Mapping Trust Boundaries and Privilege Elevation Points

A self-service request passes through catalog, resolver, scanner, policy engine, runner, plugin host, external APIs, and runtime. Each layer holds different authority.

~~~mermaid
flowchart TD
    User["Developer / CI actor"] --> API["IDP API / portal"]
    API --> Catalog["Catalog metadata: discovery only"]
    API --> Resolve["Resolve immutable artifact digest"]
    Resolve --> Verify["Verify signer, provenance, content evidence"]
    Catalog --> Verify
    Verify --> Policy["Context + permission policy"]
    Policy --> Gate{"Admission decision"}
    Gate -- "BLOCK / UNKNOWN" --> Stop["No activation; actionable reason"]
    Gate -- "REVIEW" --> Review["Scoped independent approval"]
    Gate -- "ALLOW" --> Grant["Issue scoped runtime grant"]
    Review --> Grant
    Grant --> Sandbox["Isolated runner / plugin boundary"]
    Sandbox --> Broker["Authorized capability APIs"]
    Broker --> Targets["Git / cloud / catalog / secrets / observability"]
    Sandbox --> Audit["Execution events + resource effects"]
    Policy --> Audit
~~~

### Five Boundaries Worth Checking

1. **Catalog → artifact bytes:** a catalog entry is metadata; it does not prove fetched bytes are the reviewed build.
2. **Artifact → executable runtime:** verified content must be the exact content executed, without tag swaps or unverified dynamic modules.
3. **User identity → platform authority:** plugins must not automatically inherit full IDP host or admin privileges.
4. **Platform → third parties:** OAuth scopes, webhooks, network destinations, data, and tenants are governed.
5. **Approval → execution:** permissions, policies, source revisions, and plans can shift before runners execute.

Mapping trust boundaries upfront answers the question: **which privileges could be abused if a validly signed component deliberately acts maliciously?**

## 5. Collecting an "Admission Package" for Repeatable Evaluation

Before inspection and approval, the system needs a complete input bundle describing the **artifact, requester, and execution scope**.

| Field | Purpose |
| --- | --- |
| `artifactKind`, `artifactId`, `artifactDigest` | Pinpoints exact object and risk category |
| `publisherId` and trust source | Verifies publishing identity for the target scope |
| `sourceRevision`, `buildWorkflow` | Traces code and pipeline |
| `sbomRef`, `provenanceRef`, `signatureRef` | Links verifiable evidence |
| `permissionsRequested` | Identifies actions, resource scopes, secret/network/data access |
| `entrypoints` and `executionMode` | Identifies hook, same-process, container, or remote service |
| `dependencies`, `dynamicLoaders` | Checks whether additional code loads at install/runtime |
| `serviceRef`, `owner`, `environment` | Drives contextual policy/approval |
| `plannedEffects` | Repositories, network/IAM, CREATE/UPDATE/DELETE effects |
| `currentInstalledDigest` | Compares permission/content diff on upgrade |
| `reviewRefs`, `exceptionRefs` | Approval evidence, scope, and expiry |
| `policyVersion`, `evaluatedAt` | Traces why admission was granted |
| `operationId` | State and cross-step audit |

### Illustrative Data Sample

~~~yaml
apiVersion: idp.example.internal/v1
kind: ComponentAdmissionRequest
metadata:
  requestId: req-6150
spec:
  component:
    kind: backend-plugin
    id: observability-linker
    version: "1.4.0"
    sourceId: internal-idp-plugins
    digest: "sha256:REPLACE_WITH_REAL_DIGEST"
  target:
    platformInstance: idp-primary
    environment: production
    team: team-commerce
  execution:
    mode: isolated-worker
    entrypoint: "handler.main"
  requestedPermissions:
    - action: catalog.services.read
      resources: ["team-commerce/*"]
    - action: observability.links.create
      resources: ["team-commerce/*"]
  evidence:
    provenanceRef: "evidence://provenance/plugin-140"
    sbomRef: "evidence://sbom/plugin-140"
    signatureRef: "evidence://signature/plugin-140"
~~~

**This is a fictional schema, not a directly deployable manifest.** Digests and URIs are placeholders. Real implementations must standardize resource identifiers, evidence read permissions, wildcard contracts, and obtain identities from trusted systems rather than self-declarations.

## 6. Pinning Exact Content Before Inspection

A critical mistake is inspecting `plugin:stable` and then resolving `stable` to a different digest at install time.

### Recommended Lifecycle

1. **Resolve** name/tag/version to an immutable content digest.
2. **Fetch** the exact artifact in a verifiable manner.
3. **Verify** actual byte digest, signature, and provenance against trust policy.
4. **Inspect** source/binary/package/dependencies for **that exact digest**.
5. **Assess** permission manifest and content/behavior for the same digest.
6. **Record** decision, digest, policy version, evidence IDs, and expiration.
7. **Execute** using the pinned digest, re-verifying at load/run time.
8. **Revalidate** policies/permissions/revocations appropriately, especially after long approval waits.

**Digests prove content integrity only.** To know an artifact is permitted, verify publisher identity, build origin, and contextual risk. To constrain running code, enforce runtime controls.

### Do Not Treat "Signed" as an Exemption from Content Scanning

A signature can be valid even when a release contains CVEs, scripts running unintended commands, or code intentionally requesting excessive permissions. Integrity and content evaluations must remain independent.

## 7. Inspecting Archives/Packages Before Extraction or Module Loading

Many templates/plugins ship as ZIPs, tarballs, OCI artifacts, or package archives. **Reading and extracting** is itself an attack surface.

### Safety Questions When Handling Packages

- Are compressed/uncompressed sizes, file counts, and directory depths bounded?
- Is **path traversal** blocked when archives contain filenames escaping the target directory?
- Can symlinks/hardlinks point to privileged files outside the sandbox?
- Are absolute paths, special device files, permissions, and executable bits controlled?
- Are automatic `preinstall`/`postinstall` scripts outside contract disabled?
- Are entrypoints and module load paths explicitly constrained?
- Are checksums verified after storage/caching/transfer?
- Are nested packages/binaries and actually executed files scanned?
- Do contents include tokens/private keys or build secrets?
- Are metadata fields like name/version/publisher trusted directly for permission decisions?

### Path Traversal Is a Real Risk for Template Packages

An archive containing `../../runner-config/credentials`, if extracted carelessly, can overwrite files outside the intended directory. Do not rely solely on naive `".."` string checks: validate the **final canonicalized destination path**, symlink traversal, and filesystem behavior. Use safe extraction libraries, isolated temporary directories, resource limits, and avoid running extraction as admin unless strictly needed.

### Static Source Does Not Mean Harmless

A file-generating template can drop a CI workflow with `permissions: write-all` into a repo; when the pipeline runs on a later commit, it wields elevated privileges. Review **generated outputs and where they will execute**, not solely immediate hooks.

## 8. Multi-Surface Content Analysis: Source, Dependencies, Config, and Executable Code

No single scanner verifies all content. Select a layered test suite according to component type.

| Layer | Suggested Checks | Risks Mitigated |
| --- | --- | --- |
| Source | SAST, code review, dangerous patterns | Injection, improper file/network access |
| Credentials | Secret scanning, build-output scanning | Exposed tokens/private keys |
| Dependencies | SCA, lockfiles, package sources | CVEs, dependency confusion, install scripts |
| IaC/CI | Policy-as-code, action/workflow permission lint | Over-broad IAM, network, deploy privileges |
| Container/package | Final artifact scan, SBOM | OS packages, binaries, transitive deps |
| Provenance | Source/build identity, subject digest | Builds from disallowed sources/runners |
| Plugin API calls | Capability usage mapping, API access review | Calling APIs outside declared permissions |
| Frontend | CSP/origin, injected scripts, sensitive DOM/API | Session/data exposure |
| Integration | Endpoint/OAuth scopes, webhook semantics | SSRF, over-scoping, replay |
| Runtime behavior | Sandbox tests, egress/file/API observation | Hidden side effects and delayed execution |

### Distinguishing Scanner Findings from Policy Decisions

- Scanners emit **signals** with confidence, rule, and subject.
- Reviewers/policy engines evaluate **contextual risk**.
- Admission decides **whether installation/execution is permitted in this scope**.
- Runtime brokers **enforce actual permissions**, even when scanners find nothing.

SAST has false positives and false negatives; a clean scan does not guarantee non-malicious code. Conversely, a finding does not always prove exploitability. You need an evidence-based triage workflow, not alert counting.

## 9. Dynamically Loaded Content and Runtime Dependencies

A plugin may be signed and scanned, yet inside `init()` call a remote endpoint to load new modules; a template hook may invoke `curl`, a package manager, or dynamic imports outside approved sources.

### Risks

- Runtime artifacts differ from reviewed artifacts.
- Remote modules change over time without changing plugin versions.
- Package install scripts can execute in the runner before scanners finish.
- CDN-fetched update scripts can be altered or misdirected.
- Dynamic code inherits the plugin host's privileges.

### Control Options

1. Enumerate **dynamic dependencies** and why they are needed.
2. Fetch from **approved sources** with immutable references/digests and integrity verification.
3. If runtime resolution is unavoidable, require policy verification on **every loaded package**.
4. Constrain network egress and runtime code loading via sandbox policy.
5. Separate fetch/verify from execute; verify bytes immediately before loading.
6. Record loaded dependency/module digests in execution logs.
7. For unverifiable code, block or confine to a tightly scoped evaluation sandbox.
8. Never treat HTTPS alone as proof of a safe source/publisher.

**Anti-pattern:** "The platform team signed the template, so every script it downloads from the Internet is trusted too." Trust does not automatically propagate transitively across arbitrary dependencies.

## 10. Templates: Treating Every Action as a Permission Request

A service template may declare steps to create repos, install dependencies, generate CI, provision DBs, and run post-create hooks. Verification should model **action-level permissions** rather than just "can this template run?"

### Action Evaluation Pattern

| Action | Required Permissions | Side Effect | Guardrail |
| --- | --- | --- | --- |
| Render file skeleton | Read bundle, write temp directory | New files | Safe paths, escaping, size limits |
| Create repository | Call Git provider on team scope | New repository | Owner, namespace, idempotency |
| Register service | Catalog create/update on new service | Metadata | Canonical ID, authorization |
| Provision database | IDP capability API in environment | Cloud resource, cost | Plan, quota, policy, approval |
| Push initial commit | Git write on new repo | Source history | Scoped token, audit |
| Enable CI | Configure workflow | Runner/token usage | CI permission policy |
| Post-create hook | Arbitrary code execution if unconstrained | Unbounded if runner over-privileged | Allowlisted actions, sandbox, egress |
| Send notification | Create ticket/webhook | Data leaving platform | Data handling, destination allowlist |

### Eliminating Ambient Authority

Runners must not hold an admin token able to create repos across every organization, read all secrets, and modify production, while merely "hoping" templates stick to declared actions. Use **capability-scoped credentials** or a broker gating every call by operation, target, and expiration.

### Minimizing Arbitrary Shells

Instead of accepting arbitrary `command: <string>` supplied by templates/fields, the IDP can expose schema-defined actions such as `createRepository`, `registerService`, and `requestDatabase`. If a script must run, enforce sandboxing, script provenance, resource limits, and review.

## 11. Inspecting Template Outputs, Not Only Template Bundles

A validly released template can generate repositories carrying mutable image tags, unpinned workflow actions, overly broad tokens, or flawed IaC network policies.

### Template Testing Pipeline

1. Select **test fixtures** for supported profiles/environments.
2. Render the template in a sandbox using valid and boundary inputs.
3. Check file paths, placeholder rendering, and absence of embedded secrets.
4. Run source lint/SAST/SCA/CI/IaC policies against the generated repo.
5. Inspect CI job permissions, dependency registries, and cloud manifests.
6. Verify outputs build/test cleanly and satisfy the service catalog contract.
7. Observe **scaffolder side effects** (repos/APIs/resources created) in a test environment.
8. Persist template digest, sanitized test inputs, generated commits, and results.
9. When template versions change, run regression tests comparing outputs.
10. Once used in production, maintain **template digest → generated service** lineage.

**Never confuse the template bundle's SBOM with the SBOM of the image the new service builds later.** Each new artifact has its own bytes and evidence.

### Injection via Developer-Provided Values

Service names, descriptions, environment variables, and option strings can enter shells, YAML, template expressions, or URLs. Validate schemas, encode/escape contextually, and call structured SDKs/APIs. Never concatenate untrusted inputs into shell command strings.

## 12. Frontend and Backend Plugins Need Two Distinct Permission Lenses

### Frontend Plugins

A plugin running in the browser can:

- Call APIs using the user's session identity.
- Read DOM/context elements if sharing an origin.
- Embed iframes, attach message handlers, and use browser storage.
- Load external JavaScript, CSS, images, or make network calls.

Evaluate **origin isolation, CSP, `postMessage` payloads, token handling**, and backend API permissions. An iframe sandbox reduces surface area, yet does not guarantee isolation if origin/capability configs are misset.

### Backend Plugins

A backend plugin can:

- Run in-process with core IDP and share singleton services.
- Register HTTP routes, processors, catalog ingestors, or scaffolder actions.
- Obtain tokens for Git, cloud, Kubernetes, secret managers, and observability.
- Send network requests or execute background jobs even when developers are not using the portal.

If a plugin runs **in-process with direct access to host memory/credentials**, a permission manifest is merely social policy, not a trustworthy enforcement boundary. For code trusted less than core, consider **isolated services/processes/containers**, scoped tokens, and API brokers; evaluate sandbox escape risks.

### Avoid One Generic "Trusted" Level

A plugin reading service metadata differs completely from one managing secrets or deploying to production. Inspection depth and isolation models must scale with **effective privilege and data access**, not merely the "plugin" label.

## 13. Permission Manifests: Structured Permission Request Contracts

A sound permission manifest specifies **actions, resources, conditions, data, network, execution mode, and lifecycle**.

~~~yaml
# Example schema for discussion, NOT a runnable standard.
apiVersion: idp.example.internal/v1
kind: ComponentPermissions
component:
  id: observability-linker
  version: "1.4.0"
requested:
  actions:
    - name: catalog.services.read
      resourceSelector:
        team: team-commerce
    - name: operations.read
      resourceSelector:
        environments: [dev, staging]
    - name: observability.links.create
      resourceSelector:
        teams: [team-commerce]
  data:
    classifications: [internal]
    allowedPurposes: [diagnostics]
    exportAllowed: false
  secrets:
    directRead: false
  network:
    outboundHosts:
      - observability-api.example.internal
    inboundWebhooks: false
  execution:
    mode: isolated-worker
    maxRunSeconds: 30
    maxConcurrentRuns: 5
  lifecycle:
    validFor: one-operation
    requireReauthorizationOnPrivilegeChange: true
~~~

**Permission names, selectors, resource IDs, and policies are illustrative.** A real system must define:

- How `resourceSelector`, wildcards, and inheritance match.
- Which permissions enforce at the API/gateway versus container/network layers.
- Whether permissions act **on behalf of the user** or under a service identity.
- Cross-tenant and ownership validation rules.
- Behavior when data classifications/owners change.
- Scope/time-to-live and revocation rules.
- Manifest versioning and compatibility checks.

### Declaration Is Not Enforcement

A plugin declaring `secrets.directRead: false` proves nothing if the host hands it an admin token. **Permission enforcement must occur at actual resource access points**: capability APIs, authorization services, secret brokers, network policies, and runtime identities.

## 14. Effective Permissions Are the Intersection of Multiple Constraints

Suppose a plugin requests reading the entire catalog; platform policy restricts it to `team-commerce`, the user may view staging only, and the operation needs just one service. Effective permissions should be narrower than any individual claim.

Conceptually:

\[
P_{\mathrm{effective}} =
P_{\mathrm{requested}}
\cap P_{\mathrm{componentPolicy}}
\cap P_{\mathrm{actor}}
\cap P_{\mathrm{target}}
\cap P_{\mathrm{environment}}
\cap P_{\mathrm{runtime}}
\]

This is a **mental model**, not a formula directly applicable to every IAM system. Conditions such as time, purpose, resource relationships, or explicit deny rules must be evaluated explicitly and may not reduce to simple set intersection.

### Permission Computation Flow

1. Authenticate caller or workload identity.
2. Verify artifact/manifest identity and requested permissions.
3. Resolve owner/tenant/service/resource/environment from trusted backend sources.
4. Apply **explicit denies** and environment policies.
5. Determine minimum actions needed for the operation.
6. Bind resource IDs, scopes, and expiry into an execution grant.
7. Issue short-lived tokens or use a broker; never pass super-admin tokens.
8. Re-check permissions on **every sensitive operation** and context change.
9. Audit actor, component digest, action, target, and outcome.
10. Revoke grants when the operation ends/cancels or policy revokes.

**Never assume that because a user holds broad rights, the plugin may perform all of that user's actions.** A plugin may execute only what both the user **and** component policy allow for the declared purpose.

## 15. Confused Deputy: When the Platform Performs Unauthorized Work on Someone's Behalf

A *confused deputy* occurs when a privileged component is tricked into acting for a caller lacking those permissions.

### Example

A backend plugin holds `git.repositories.write-all`. Its endpoint accepts `repositoryId` from a query string and calls the Git provider using an admin token. A developer authorized only on `team-commerce/orders-api` submits another team's repository ID; the plugin alters out-of-scope data.

### Controls

- Never trust `target/resourceRef` merely because it appears in a request.
- Authorization must evaluate **caller + component + action + resource + environment**.
- Use brokers issuing resource-scoped tokens; avoid broad admin tokens.
- When plugins act on behalf of users, **bind delegated identity** and scopes explicitly.
- Forbid plugins from calling arbitrary privileged backend routes outside contract.
- Reject client-supplied `actingAs=platform-admin` or unverified tenant headers.
- Write integration tests for cross-tenant/ownership checks and IDOR.
- Audit both caller identity and executing component, avoiding logging everything merely as "system."

### Review Test Question

A helpful review question: **"If the plugin author intentionally modified one line of code to access another team's service, what technical mechanism prevents it?"** If the answer is only "we reviewed the source," the boundary is not strong enough.

## 16. Comparing Permissions on Upgrade: Do Not Auto-Grant Based on Old Signatures

Version `1.3.0` only read service metadata. Version `1.4.0` adds `operations.write`, `secrets.read`, or a new outbound host. Publisher and signature may still be valid, yet the **risk profile changed**.

### Permission Deltas Must Be Visible

| Group | Currently Granted | Requested by New Version | Recommended Action |
| --- | --- | --- | --- |
| Catalog | Read team-commerce | Read team-commerce | Keep, check compatibility |
| Operations | Read staging | Read + write staging | Review write necessity |
| Secrets | None | Read secrets scoped to services | High-risk review, prefer broker |
| Network | Internal observability API | Adds external host | Review data egress |
| Runtime | Isolated worker | Same-process plugin | Re-evaluate trust boundary |
| Tenancy | Team commerce | All teams | BLOCK/REVIEW per policy |

**Do not diff manifest text alone.** Effective rights can expand through changed wildcard semantics, policy inheritance, or runtime modes even when manifests look similar.

### Upgrade Contract

1. Verify new digest/signature/provenance.
2. Run content/behavior checks for the new version.
3. Compute **before/after effective permissions** in real context.
4. Highlight **privilege deltas, data flows, and blast radius**.
5. Require review if thresholds are crossed.
6. Never grant new permissions when an upgrade received "code approval" without privilege approval.
7. Canary/roll back to a version still trusted by policy.
8. Retain history and rotate tokens when permissions change.

**A valid publisher does not get blank-check authority to escalate privileges of installed code.**

## 17. Integrations: Permissions Live Beyond Plugin Manifests

A connector to a Git provider, ticketing tool, or observability system adds third-party boundaries:

- OAuth client/application identity and tenant/installation.
- Consent scopes: read vs. write, repository/project selection, org-wide rights.
- Refresh tokens or installation credentials and lifetimes.
- Webhook subscriptions, signing secrets, and callback endpoints.
- Outbound network/API destinations and exported data.
- Rate limits, retries, and idempotency of external operations.
- Permissions to view/edit connector configuration inside the IDP.
- Disconnection/offboarding, revocation, and data deletion policies.

### Example: PR Commenting Integration

An integration that only adds preview status comments to `orders-api` does not need default **admin rights across all repositories**, secret reads, or branch protection edits. If the vendor lacks granular scopes, assess **residual risk**, isolation, approval, or pick another integration.

### Verifying Endpoints Before Handing Over Tokens

Never let developers input arbitrary URLs that a high-privilege IDP backend fetches automatically. Control schemes/hosts, redirects, DNS, and network policies per threat model to reduce SSRF, unauthorized egress, and credential leaks. Checking `startsWith("https://")` alone is not safety.

## 18. Webhooks, Callbacks, and Indirectly Triggered Privileges

An integration may receive an `APPROVED` event from a provider and use it to trigger deployment. This is an **external input → privileged action** path requiring multi-layer verification.

~~~mermaid
sequenceDiagram
    participant Ext as External Provider
    participant GW as Webhook Gateway
    participant Policy as IDP Authorization
    participant WF as Workflow
    Ext->>GW: Event + signature + id
    GW->>GW: Verify sender, integrity, freshness
    GW->>Policy: Check tenant, resource, reviewer, revision
    Policy-->>GW: ALLOW / DENY / REVIEW
    GW->>WF: Enqueue idempotent operation on ALLOW
    WF-->>GW: Operation ID
    GW-->>Ext: Delivery acknowledgment
~~~

### Required Evidence

- Correct event type and matching integration installation.
- Signature/HMAC/mTLS or provider-supported authentication; never trust self-declared headers.
- Timestamp, nonce, or event ID for replay protection and duplicate handling.
- Repository/tenant/service/resource within the connector's scope.
- Reviewer/actor authorized to approve the **exact revision/plan under processing**.
- Backend revalidates policy before apply; events never self-create authority.
- Audits and error codes when info is missing.

Even a validly signed event can come from **another tenant** or refer to a PR whose code already changed. Integrity verification is only the first gate.

## 19. Controlling Data Access: Read Permissions Can Be Very Dangerous Too

A "read-only" plugin can still read sensitive data and exfiltrate it. Risk tiers cannot rely solely on **read vs. write**.

### Data Permission Lens

| Aspect | Question |
| --- | --- |
| **Classification** | Public, internal, confidential, or restricted per internal policy? |
| **Purpose** | Needed for diagnostics display or for training/export? |
| **Scope** | One service, one team, one environment, or platform-wide? |
| **Fields** | Metadata/timestamps only, or raw logs holding payloads/secrets? |
| **Destination** | Stays in IDP or sent to external vendors/tenants? |
| **Retention** | How long is data retained and can it be deleted? |
| **Consent/approval** | Who holds authority to approve data flows? |
| **Audit** | Can we trace who accessed, exported, or changed scopes? |

### Hand Out Deep Links or References Instead of Raw Secrets

A plugin linking to observability does not need tokens to read every service. Call an **observability link broker** returning a deep link scoped by service, time window, and viewer permissions. For database connections, pass **secret references or workload identities** rather than plaintext credentials into plugins.

**Third-party data does not become trusted merely because the vendor is an approved supplier.** Inspect data transmission scopes and effective permissions.

## 20. Verification Sandboxes: Observing Behavior Before Real Execution

**Behavioral verification** runs artifacts in controlled environments to observe commands, network, filesystem, API calls, dependency fetches, and resource effects.

### Characteristics of a Useful Sandbox

- Temporary filesystem/namespace; no production source/secret mounts.
- Process/container isolation suited to the code type.
- Dedicated workload identity with minimal permissions and short TTL.
- Default-restricted network egress; mock API endpoints for sensitive services.
- CPU/memory/timeout/process-count quotas.
- Records command/API/network/file events needed by policy.
- Test fixtures covering failure and restart cases.
- Verifiable cleanup leaving no lingering resources/credentials.
- Runs the exact verified digest, avoiding scanning one build and running another.
- Access controls on sandbox telemetry and sensitive-data redaction.

### Checking Against Expected Behavior

| Declared Task | Sandbox Test | Suspicious Signs |
| --- | --- | --- |
| Generate log links | Supply mock service context | Attempts reading secret manager, connects to unknown hosts |
| Scaffold repo | Create mock repository | Writes outside workspace, fetches unpinned scripts |
| Sync tickets | Mock ticket API | Exports entire catalog or another tenant |
| Build template | Run staging fixture | Alters CI to production write access, concatenates shell |
| Provision dev DB profile | Mock provisioning API | Requests admin IAM/public networking beyond plan |

**Sandboxes do not prove code is harmless.** Malicious logic can wait for production-only conditions, detect test environments, or activate after a delay. Sandboxes complement source review, provenance, runtime isolation, and authorization; they do not replace them.

## 21. Sandboxes Have Limits: Separate OS Trust from Application Authority

Containers isolate processes/filesystems per configuration, yet are not an absolute security boundary against malicious code. Iframes restrict certain browser capabilities, yet do not replace backend auth. VMs/microVMs offer stronger isolation at higher cost, depending on threat models.

| Model Choice | Suitable When | Watch Out For |
| --- | --- | --- |
| **Same-process** | Core-managed, high-trust code | May share memory/credentials/permissions |
| **Isolated process/container** | Standard task plugins with clear API boundary | Token scopes, host mounts, kernel/isolation, egress |
| **Ephemeral job runner** | Scaffolder hooks, build/test tasks | Cleanup, input tampering, job identity |
| **VM/microVM sandbox** | Running lower-trust code within bounds | Cost, boot time, host integration |
| **Remote service** | Vendor plugins/integrations behind API boundaries | Network/auth/data egress and SLA |
| **Browser iframe/origin isolation** | Origin-separated UI extensions | PostMessage, CSP, storage, and session boundaries |

**Select sandboxes by risk, then prove effectiveness.** Do not treat `sandboxed=true` in a manifest as a free pass without verifying real configurations.

### Special Principle for Privileged Runners

If a runner creates repos and cloud resources, separate **untrusted rendering/validation** from **privileged API actions**. Privileged steps accept only validated/authorized structured outputs, never running arbitrary template shells under admin tokens.

## 22. Policy Gates Must Combine Content Results with Effective Permissions

Some systems record `scanPassed: true` and `approved: true`, then infer a plugin may run anywhere. This ignores distinctions among **content checks, identity trust, runtime permissions, and context**.

An admission policy should evaluate:

~~~text
decision = evaluate(
    artifact_identity_and_integrity,
    source_and_build_provenance,
    content_and_dependency_findings,
    permission_request_and_effective_scopes,
    execution_mode_and_runtime_controls,
    actor_target_environment_and_data_class,
    existing_installation_and_permission_delta,
    approvals_and_exceptions,
    current_revocation_and_policy_version
)
~~~

This is **conceptual pseudocode**, not a specific product's function.

### Five Useful Outcomes

| Decision | Meaning | Action |
| --- | --- | --- |
| `ALLOW` | Sufficient evidence for **exact scope and version** | Prepare execution grant; runtime checks still apply |
| `DENY` | Violates a mandatory condition | Do not install/run; return rule and remediation |
| `REVIEW_REQUIRED` | Risk requires authorized review | Await approval; do not activate |
| `UNKNOWN` | Incomplete evidence or inconclusive | Never assign PASS; guide supplementing/verifying evidence |
| `VERIFICATION_UNAVAILABLE` | Tool/trust service failed or timed out | Retry/fail-safe per risk level; audit |

**ALLOW never means "permitted to do anything."** Decisions must return **granted scopes, constraints, expiry, and rule versions**; backends keep checking at point of use.

### Avoiding Accidental "Fail Open"

If a scanner, provenance verifier, or permission broker loses connectivity during a **production-privileged backend plugin install**, never turn timeouts into ALLOW. Users may still view stale statuses, submit reviews, or perform non-sensitive reads, while clearly separating **unverifiable** from **confirmed unsafe**.

## 23. Risk Tiers Drive Inspection Depth, Not Component Labels Alone

Risk levels derive from **contents, permissions, data, environment, and blast radius**.

| Situation | Risk Signal | Appropriate Controls |
| --- | --- | --- |
| Static README template | No hooks, no privileged access | Pin digest, basic content/license check |
| Repo/CI generating template | Can propagate workflows and dependencies | Scan outputs, review CI permissions, provenance |
| Catalog-reading frontend plugin | Runs in browser with user context | CSP/origin, backend auth, package verification |
| Backend plugin creating log links | Reads operation metadata, connects observability | Team scope, sandbox, network broker |
| Repo-updating integration | Code/PR write privileges | OAuth scopes, repo binding, approval |
| Secret-reading plugin | Can expose credentials | Consider denying direct reads, use broker and special review |
| Production IAM controller | Broad permission changes | Strong isolation, approval, audit, fail-safe |
| Production resource cleanup template | Can delete data | Plan/diff, backup/retention policy, review |

### Signals Never to Underestimate

- **Read-only** can still mean data exfiltration.
- **Internal publishers** can still be compromised.
- **Dev environments** may still hold real tokens/metadata or reach production if networks are unsegmented.
- **Limited duration** does not prevent immediate harm.
- **Clean CVE scans** do not rule out anomalous logic.
- **Container isolation** is meaningless if privileged secrets or host sockets are mounted.

Review depth must be **proportional to effective authority**. Avoid blanket tables like "all templates = low risk" regardless of hooks and side effects.

## 24. Approval Workflow: From Proposal to Activation

A clean design separates the install/execution lifecycle from the artifact release lifecycle.

~~~mermaid
stateDiagram-v2
    [*] --> PROPOSED
    PROPOSED --> RESOLVING
    RESOLVING --> VERIFYING
    VERIFYING --> BLOCKED: evidence/policy violation
    VERIFYING --> REVIEW_REQUIRED: high risk or change
    VERIFYING --> APPROVED: all required checks pass
    REVIEW_REQUIRED --> APPROVED: scoped authorization
    REVIEW_REQUIRED --> REJECTED: review denied
    APPROVED --> INSTALLING: revalidate and grant
    INSTALLING --> INSTALLED: deployment completed
    INSTALLED --> ACTIVATING: runtime checks
    ACTIVATING --> ACTIVE: health and policy satisfied
    ACTIVATING --> FAILED: execution problem
    ACTIVE --> SUSPENDED: risk or policy change
    SUSPENDED --> ACTIVE: verified remediation
    SUSPENDED --> REVOKED: confirmed compromise
    BLOCKED --> [*]
    REJECTED --> [*]
    FAILED --> [*]
    REVOKED --> [*]
~~~

### Milestones with Distinct Semantics

- `PROPOSED`: intent recorded only; no new privileges issued.
- `VERIFYING`: verifying bytes, signer, provenance, content, effective permissions.
- `APPROVED`: eligible for the **approved digest and scope**, not necessarily installed.
- `INSTALLED`: package deployed, not yet proven operational/healthy.
- `ACTIVE`: runtime meets startup contract and current policy.
- `SUSPENDED`: activation/actions restricted due to incident or policy, without necessarily deleting binaries.
- `REVOKED`: no longer allowed for new use; running versions require separate containment.

**Do not slap "success" on every milestone.** Successful approval does not mean runtime is active; successful install does not mean the plugin poses zero risk.

## 25. Approvals Must Specify What, Where, and For How Long

A generic "Approve" button makes it easy for reviewers to grant unintended authority.

### Recommended Review Dossier

| Field | What to Inspect |
| --- | --- |
| **Artifact identity** | ID, version, immutable digest, publisher |
| **Evidence** | Scans, provenance, signatures, and unresolved findings |
| **Permissions requested** | Actions, resource selectors, secrets, network, data |
| **Effective permissions** | Privileges after applying policy/actor/environment |
| **Permission delta** | Changes from the currently running version |
| **Environment/team** | Installation scope and consumers |
| **Planned effects** | Created/modified/deleted resources, data flows, costs if any |
| **Runtime controls** | Isolation, token expiry, quotas, network |
| **Owner/support** | Team responsible for updates, disabling, and failures |
| **Approval scope** | Digest, environment, permission set, expiry |
| **Alternatives** | Can permissions be narrowed or replaced with a safer broker/hook? |

### Suggested Rules

- **Approval does not transfer to a new digest** when content updates.
- **Approval does not expand from staging to production** unless policy explicitly permits.
- **Approval does not grant new permissions** when a manifest widens scope.
- Sensitive changes require independent reviews and proper separation of duties.
- If small team size forces dual roles, increase technical/audit controls correspondingly.
- Persist reasons/evidence and a path to revoke approval when sources or policies change.

**Reviewers cannot approve what is undescribed.** If an execution plan only states "run script" without showing network/filesystem/credential effects, require clarification, sandboxing, or reduced scope.

## 26. Pre-Execution Previews Must Express Privileges and Blast Radius

Developers must see not just plugin/template names, but also **material consequences** before confirming.

### Illustrative Backend Plugin Install Preview

~~~text
Component: observability-linker
Publisher: corp-observability-team
Version: 1.4.0
Digest: sha256:<verified-digest>
Target: IDP production / team-commerce

Content:
  - Provenance/signature: VERIFIED
  - Dependency findings: 1 warning reviewed
  - Runtime type: isolated-worker

New permissions:
  + operations.write on staging
  + outbound connection to approved-telemetry.example.internal

Not granted:
  - secrets.read-all
  - production IAM admin

Assessment: REVIEW_REQUIRED
Reason: new write capability + new external data destination
Action: Reduce permissions or request review.
No plugin was activated at preview time.
~~~

This is an **illustrative screen**, not an actual check result.

### Tailoring Visibility by Persona

- Developer: concise summary "Plugin requests modifying operation state and sending data to a new service."
- Operator: action/resource/environment selectors, signed evidence, and detailed diffs.
- Security reviewer: provenance chains, threat models, data flows, and mitigations.
- CLI/CI: JSON containing `reasonCodes`, `requiredApprovals`, `permissionsDelta`.
- Catalog: version, owner, allowed scope, status, and support links.

**Never hide secret reads, network egress, or resource deletion under a collapsed "Advanced" section** when they are material to deciding whether to install.

## 27. TOCTOU: Yesterday's Decision Is Not Automatically Valid at Runtime

*Time-of-check/time-of-use (TOCTOU)* occurs at two layers:

1. **Content TOCTOU:** tags or artifact bytes change between verification and execution.
2. **Permission/policy TOCTOU:** a reviewer approves a permission set, yet actor/target/policy/permission manifest changes before installation.

### Prevention at Activation Time

~~~text
At proposal:
  resolve digest A
  validate content evidence for A
  compute permission set P under policy v7
  approve (A, P, environment, expiry)

At execution:
  fetch A by immutable reference
  verify bytes/evidence for A
  revalidate current actor + target + policy
  compare effective permission set against approved P
  if mismatched: block or re-review
  issue short-lived scope-specific grant
  execute in enforced runtime boundary
~~~

This flow is **pseudocode**, not a production implementation.

### Edge Cases

- Service ownership moves teams: permissions must be recomputed.
- Plugin bumps versions: digest changes and new permissions may appear.
- Production policy tightens: old approvals do not bypass it.
- Provider endpoint switches tenants: integration bindings must revalidate.
- Evidence verifier receives a new revocation: never trust caches indefinitely.
- Runner resumes after long queuing: re-evaluate sensitive conditions before issuing tokens.

**Never use a scope-less, timeless `"approved=true"` flag as a perpetual execution license.**

## 28. Runtime Grants via Brokers or Narrow-Scoped Identities

Reviewing manifests while executing with a **shared admin token** breaks least privilege.

### Illustrative Broker Flow

~~~mermaid
sequenceDiagram
    participant C as Component Runner
    participant B as Permission Broker
    participant P as Policy Engine
    participant R as Resource API
    C->>B: Request operation-scoped authorization
    B->>P: Check component digest, actor, action, target
    P-->>B: Allow constrained scope or deny
    B-->>C: Scoped short-lived grant
    C->>R: Perform permitted action
    R->>R: Enforce resource authorization
    R-->>C: Result / denial
    B->>P: Record grant and expiry
~~~

### Useful Grant Attributes

- Approved component ID and **artifact digest**.
- Actor/workload identity and tenant/team.
- Allowed actions/resource selectors.
- Target service audience.
- TTL/expiry and revocation handle.
- Operation/request ID for reconciliation.
- Additional conditions: environment, data class, purpose, approval.
- Audit of grant issuance and consumption.
- Protection against reuse across services or after the operation completes.

If an underlying API lacks scoped identities, use a **mediating service** enforcing authorization before upstream calls; verify the broker itself does not become a new confused deputy.

## 29. Enforce at Multiple Checkpoints—Eliminate the Weakest Bypass

A portal "Install plugin" gate means nothing if developers can call an API or open a PR to load unverified artifacts directly.

| Touchpoint | Required Controls |
| --- | --- |
| **Catalog publication** | Publisher/owner, artifact digest, and review metadata |
| **Portal preflight** | Content/permission risk preview, clear messaging |
| **Platform API** | Identity, policy, content verification, and operation tracking |
| **CI/PR checks** | Manifest, dependencies, permission diffs, and evidence |
| **Artifact registry** | Immutable references, namespace ownership, and signing |
| **Runner admission** | Re-verify digest, context, and runtime grant |
| **Plugin host** | Isolation, component API access, permission broker |
| **GitOps/admission** | Block invalid artifacts/policies before reconciliation |
| **Integration gateway** | Tenants, OAuth scopes, endpoints, and webhook trust |
| **Runtime monitor** | Detect policy violations, privilege misuse, revocations |

**The same policy need not run the same binary everywhere**, yet conclusions must share identical semantics. API/CLI/GitOps paths must never soften portal guardrails.

## 30. API-First: Preflight and Admission as Platform Capabilities

In DEVOPS_INTERNAL_DEVELOPER_PLATFORM, self-service APIs must let automation run pre-install/pre-run checks without clicking through the portal.

### Logical Endpoints

| Purpose | Illustrative API | Notes |
| --- | --- | --- |
| Discovery | `GET /v1/components` | Filter by permissions and status |
| Component versions | `GET /v1/components/{id}/releases` | Digest/owner/permissions/evidence |
| Preflight assessment | `POST /v1/component-assessments` | May process asynchronously |
| View assessment | `GET /v1/component-assessments/{id}` | Checks, decision, reason codes |
| Request review | `POST /v1/component-assessments/{id}/review-requests` | Authorization and idempotency |
| Install/enable | `POST /v1/component-installations` | Mandatory backend admission |
| Operation status | `GET /v1/operations/{id}` | INSTALLING/ACTIVE/FAILED, history |
| Revoke/disable | `POST /v1/component-installations/{id}:disable` | Policy-governed and audited |

**These are hypothetical design endpoints**, not off-the-shelf APIs. Real systems must publish schemas, semantics, auth, and compatibility rules.

### Illustrative Assessment Request

~~~http
POST /v1/component-assessments
Authorization: Bearer <authorized-workload-token>
Idempotency-Key: plugin-observability-v140-prod
Content-Type: application/json

{
  "component": {
    "kind": "backend-plugin",
    "id": "observability-linker",
    "artifactDigest": "sha256:REPLACE_WITH_REAL_DIGEST"
  },
  "target": {
    "environment": "production",
    "platformInstance": "idp-primary"
  }
}
~~~

### Explanatory Response

~~~json
{
  "assessmentId": "assessment-6150",
  "state": "REVIEW_REQUIRED",
  "artifactDigest": "sha256:REPLACE_WITH_REAL_DIGEST",
  "policy": {"id": "idp-component-admission", "version": "7"},
  "checks": [
    {"code": "SIGNATURE_IDENTITY", "result": "PASS"},
    {"code": "CONTENT_POLICY", "result": "PASS"},
    {"code": "NEW_PERMISSION_SCOPE", "result": "REVIEW_REQUIRED"}
  ],
  "permissionsDelta": {
    "added": ["operations.write:team-commerce/staging"],
    "removed": []
  },
  "requiredApprovals": ["platform-security-review"],
  "nextActions": [
    {"type": "REDUCE_SCOPE", "label": "Reduce requested permissions"},
    {"type": "REQUEST_REVIEW", "label": "Request review"}
  ],
  "installationActivated": false
}
~~~

**All data is illustrative**, not real inspection evidence. Never let clients submit `checks.PASS` to justify installation; backends must verify and persist decisions.

## 31. Idempotency and Async Operations for Installation/Authorization

SCA, sandboxing, or human review can take time. A proper API distinguishes **request accepted** from **permissions granted**.

### Semantically Accurate API States

- HTTP `202 Accepted`: processing task recorded, not yet approved/installed.
- `VERIFYING`: gathering evidence.
- `WAITING_REVIEW`: awaiting authorized decision.
- `APPROVED`: permitted for specific digest/scope.
- `INSTALLING`: deploying component, not yet active.
- `ACTIVE`: runtime/health and policy conditions satisfied.
- `BLOCKED/REVOKED`: execution denied for scope.
- `FAILED`: workflow error; may require cleanup or restart per policy.

### Retries Must Never Create Duplicate Installations/Grants

If a client times out after submitting a request, it must query by **operationId or idempotency key**, never creating multiple installations and token grants for one intent. Retrying with the same key and payload within validity returns the existing request/operation per contract; same key with different payload yields conflict.

For **enable/disable or grant/revoke**, enforce backend idempotency and concurrency controls. Disabling twice must not leave corrupt state; enabling a new version must re-check policy and actual installation state.

## 32. CI/GitOps: Permission-Changing Manifests Need Reviewable Diffs

Plugins/integrations are often declared in Git manifests. A PR altering an image digest or permission scope must be assessed as a **risk-bearing change request**.

### Illustrative PR Check

~~~text
Check: idp-component-admission / REVIEW_REQUIRED
Component: observability-linker
Target: IDP production
Current digest: sha256:<old-verified-digest>
Proposed digest: sha256:<new-verified-digest>

Content verification:
  Publisher identity: PASS
  Provenance subject: PASS
  Required dependency checks: PASS

Permission change:
  + operations.write (team-commerce/staging)
  + outbound host approved-telemetry.example.internal

Required:
  - Explain need for write access
  - Confirm data exported to new host
  - Security reviewer approval

No component was activated by this PR check.
Assessment: assessment-6150
~~~

This is hypothetical output; digests are not valid strings.

### Distinguishing PR Merge from Plugin ACTIVE

A clean PR merge means only that the desired config passed Git workflow. Runtime must still resolve the exact digest, re-verify, install, issue bounded grants, start up, and pass health checks. If admission blocks, the system must report **the old deployed version** and **the new version is not ACTIVE**, never faking success.

## 33. Protecting Secrets and Credentials in Preflight and Runtime

Secret access is one of the sharpest risk multipliers when onboarding a plugin/integration into an IDP.

### Preventive Rules

1. Never expose signing keys, cloud admin tokens, or runtime secrets to **untrusted scanning steps**.
2. Never run untrusted PR/plugin content in jobs holding release/production deploy tokens.
3. Use **short-lived workload identities** scoped by audience, scope, and operation.
4. Access secrets via controlled brokers or references instead of raw credentials.
5. Never print secrets in scanner outputs, PR comments, logs, or support tickets.
6. Grant only policy-allowed secret scopes; deny `secrets.read-all` unless a reviewed justification exists.
7. When disabling/revoking components, revoke grants and rotate potentially exposed credentials.
8. When plugins connect to vendors, govern token rotation and revoke installations at the provider.
9. Treat build hooks, install scripts, and backend plugins as credential consumers needing code-level controls.
10. Audit sensitive accesses without logging secret values.

**Zero secrets in source does not mean code cannot access them.** CI workflows can inject powerful tokens at runtime; clean secret scans do not fix flawed privilege models.

## 34. Data Egress and Network Policies: Look Beyond API Permissions

A plugin might avoid privileged APIs yet exfiltrate metadata or internal data to external hosts.

### Control Objectives

- Default-deny unnecessary egress for higher-risk backend plugins.
- Allow hosts/protocols by **function and owner**, avoiding Internet wildcards unless justified.
- Enforce redirect, DNS resolution, and SSRF controls per threat model.
- Isolate sensitive data sources from unprivileged runtimes.
- When vendor endpoints are needed, enforce tenant bindings and data processing terms per policy.
- Bound outbound request rates, payloads, timeouts, and retries where helpful.
- Maintain appropriate audits/telemetry without logging sensitive data.
- Re-evaluate **permission diffs** whenever upgrade targets/destinations change.
- Do not rely solely on hostname allowlists if DNS rebinding/redirects can bypass them.
- For browser plugins, review CSP, CORS, origins, and real browser capabilities.

### Denial Message Pattern

> Plugin requests sending data from IDP production to an unapproved host. No connection was opened. Narrow egress scope or document purpose and data scope for evaluation.

Clear messages explain *what was denied and how to fix*, rather than "Network denied."

## 35. Scoped, Time-Bound Exceptions with Exit Paths

Legitimate exceptions arise: an integration needs a broader scope because a vendor API lacks narrower ones, or a plugin lacks a compatible sandbox yet. Granting these must be a **time-bound risk decision**, not a "Trust anyway" checkbox.

### Illustrative Exception Record

~~~yaml
# Illustrative data; copying into a real system grants no permissions.
exceptionId: SEC-EX-6150
component:
  id: observability-linker
  digest: "sha256:REPLACE_WITH_REAL_DIGEST"
scope:
  environment: staging
  team: team-commerce
  permittedExtraAction: operations.write
reason: "Legacy API cannot expose required read-only function"
mitigations:
  - "Isolated worker; no secret mount"
  - "Only staging resources via broker"
  - "Weekly audit of write operations"
owner: team-platform
approval:
  reviewerRole: authorized-security-reviewer
  decisionRef: review-6150
validUntil: "2026-12-31T00:00:00Z"
status: APPROVED
~~~

Exceptions must have **reviewer, scope, expiry, and reason verified** from trusted storage. If the digest changes, staging becomes production, or permissions expand, the exception does not auto-expand.

### Not Everything Is Exemptible

Digest mismatches or completely unverifiable sources can be hard-blocked with no bypass. For production admin requests, instead of blanket exceptions, platforms can introduce an **API broker** that genuinely reduces privileges.

**A valid exception must never let reviewers forget privilege-reduction plans or expiration dates.**

## 36. Runtime Does Not Stop Checking After Successful Installation

A plugin approved today can become risky when:
- Its signer is revoked or compromise is discovered.
- User/service owner identities change.
- A service promotes from staging to production.
- The plugin updates or loads different dynamic modules.
- The vendor requests additional OAuth scopes.
- Network/tenant/data classification settings change.
- A critical advisory or out-of-policy behavior is detected.

### Continuous Controls

| Layer | Action |
| --- | --- |
| **Inventory** | Track installed digest, version, instance, owner, and effective scopes |
| **Runtime identity** | Bounded-TTL tokens/grants, revoked when conditions change |
| **API authorization** | Every action checks target, actor, and component |
| **Network** | Egress constrained and monitored for anomalies |
| **Policy re-evaluation** | Triggered when trust roots/advisories/permission policies change |
| **Upgrade control** | Never silently upgrade across privilege increases |
| **Emergency disable** | Ability to halt further actions for suspected compromised components |
| **Audit/incident** | Traceable actions and downstream effects |

**Not every policy change demands halting a running plugin immediately**; choices depend on risk, evidence, and process. Still, the system needs the **technical ability to stop/downgrade privileges**, not merely update a catalog badge.

## 37. Managing Lineage and Blast Radius After Installation

Persist **component digest → installation sites → granted permissions → executed actions → affected resources**.

~~~mermaid
flowchart TD
    Source["Publisher / source revision"] --> Artifact["Component digest"]
    Artifact --> Assessment["Admission assessment + policy"]
    Assessment --> Install["Installed instance / environment"]
    Install --> Grants["Effective grants / scopes"]
    Install --> Exec["Operations / execution attempts"]
    Exec --> Effects["Repositories / resources / external API effects"]
    Grants --> Effects
    Install --> Owner["Owner / on-call / support"]
    Incident["Revocation / threat signal"] --> Impact["Impact query"]
    Artifact --> Impact
    Grants --> Impact
    Effects --> Impact
~~~

### What Must Be Queryable During Incidents

- Which plugins are running on which IDP instances?
- Which template digests generated which services?
- Which integrations hold access tokens and scopes over which repositories?
- When were elevated permissions granted, to whom, and are they still active?
- Which sensitive APIs did a component call, and which resources did it touch?
- Which versions were upgraded/rolled back, and do stale tokens remain?
- Who is responsible for contact and remediation in each team?

**Disabling a component does not undo side effects.** If code already exported data or modified IAM, investigate, rotate credentials, and restore resources separately.

## 38. Revocation and Incident Response for Dangerous Components

Suppose a running plugin is caught sending requests to an unapproved host and reading out-of-scope data. A runbook should cover:

1. **Containment:** suspend new activations, block egress/grants under incident authority.
2. **Preserve evidence:** capture digests, attestations, approvals, runtime logs, and timestamps.
3. **Scope impact:** locate installed instances, resource accesses, tokens, outbound destinations.
4. **Revoke/rotate:** revoke credentials/broker grants/connector OAuth tokens as needed.
5. **Assess data/resources:** check exfiltration, altered configs, or created/deleted resources.
6. **Remediate:** fix/rebuild the component, emitting a new digest and evidence.
7. **Re-review:** inspect content, permissions, sandbox, and policy with proper reviewers.
8. **Controlled rollout:** canary, health checks, and monitoring.
9. **Verify restoration:** confirm actual running digests, grants, and resource states post-change.
10. **Retrospective:** see which policy/test missed the behavior; improve golden paths and docs.

### Rollbacks Also Require Admission

Never auto-roll back to a revoked version or one violating current permission policies. Older versions must pass the **current trust policy**. If no safe version exists to restore, keep the component disabled and offer developers a fallback.

### Note on Data Impact

Cutting a plugin's network stops ongoing activity yet **cannot recall data already sent externally**. Trigger appropriate information-incident workflows rather than declaring "risk eliminated" simply because the plugin button vanished.

## 39. Team Responsibilities: Who Decides, Who Fixes, Who Operates?

| Role | Core Responsibilities |
| --- | --- |
| **IDP product owner** | Install/upgrade UX, time to active capability, error UX |
| **Component maintainer** | Source/manifests, dependencies, scopes, changelogs, fixes |
| **Trusted publisher/build owner** | Signing/provenance, immutable releases |
| **Catalog owner** | Canonical metadata, status/owner/versions, and discoverability |
| **Platform security owner** | Policies, risk tiers, reviewer rules, exceptions/revocations |
| **Runtime/platform owner** | Sandbox isolation, token brokers, resource limits, and logs |
| **IAM/secret owner** | Workload identities, grant TTLs, rotation, delegated authorization |
| **Integration owner** | Vendor tenants, OAuth consent, webhooks, data processing |
| **Service owner/consumer** | Business purpose, target scopes, and outcome verification |
| **Incident/on-call** | Containment, tracing, remediation, and restoration |
| **Audit/compliance** | Evidence integrity, retention, traceability per policy |

### Separation of Duties for High Privileges

One maintainer must not have a single unguarded path to edit source, self-sign, alter admission policies, self-approve production scopes, and enable high-privilege plugins. In small organizations, combine roles carefully with compensating controls like peer reviewers, branch protection, audits, and pipeline enforcement.

## 40. Observability and Audits: Record Both Decisions and Actual Permissions Used

An assessment record must suffice to **explain a historical decision**, while runtime audits must reveal **which grant an individual action actually used**.

### Illustrative Assessment Record

~~~json
{
  "assessmentId": "assessment-6150",
  "componentId": "observability-linker",
  "artifactDigest": "sha256:REPLACE_WITH_REAL_DIGEST",
  "environment": "production",
  "policy": {"id": "component-admission", "version": "7"},
  "content": {
    "signature": "VERIFIED",
    "provenance": "VERIFIED",
    "dependencyAssessment": "REVIEWED"
  },
  "permissions": {
    "requested": ["catalog.services.read", "operations.write"],
    "approved": ["catalog.services.read"],
    "denied": ["operations.write"]
  },
  "decision": "REVIEW_REQUIRED",
  "reasonCodes": ["UNAPPROVED_WRITE_PERMISSION"],
  "evaluatedAt": "2026-12-01T08:10:00Z"
}
~~~

Data is illustrative only; no real component digest or evidence exists.

### Illustrative Runtime Event

~~~json
{
  "event": "idp.component.permission_check",
  "componentId": "observability-linker",
  "operationId": "op-6150",
  "actorType": "workload",
  "action": "operations.write",
  "target": "team-commerce/staging/orders-api",
  "grantId": "grant-6150",
  "decision": "DENY",
  "reasonCode": "SCOPE_NOT_GRANTED",
  "timestamp": "2026-12-01T08:14:00Z"
}
~~~

Never put secrets, bearer tokens, or sensitive data payloads into audit logs. Enforce retention, read access controls, data minimization, and integrity protection so audits do not become a new leak source.

## 41. Actionable Error Messages: Beyond "Unauthorized"

For developers, a good blocker specifies **issue, scope, evidence, and next steps**.

| Example Error Code | Explanation | Resolution Path |
| --- | --- | --- |
| `ARTIFACT_DIGEST_MISMATCH` | Downloaded bytes differ from approved digest | Halt, inspect source/publisher, create new assessment |
| `PUBLISHER_NOT_ALLOWED` | Signing identity outside scope policy | Use approved source or open source review |
| `CONTENT_EVIDENCE_MISSING` | Missing mandatory scan/provenance | Publish evidence bound to exact digest |
| `DYNAMIC_CODE_UNVERIFIED` | Component loads uninspected extra code | Pin/verify dependencies or remove loader |
| `PERMISSION_SCOPE_TOO_BROAD` | Requests permissions exceeding allowed function | Narrow scope/switch to broker |
| `PERMISSION_DELTA_REVIEW_REQUIRED` | Upgrade expands privileges | Inspect diff and request review per rules |
| `UNTRUSTED_EGRESS_DESTINATION` | Host or data flow not yet permitted | Fix allowlist/justify data flow |
| `RUNTIME_ISOLATION_UNAVAILABLE` | Required sandbox profile missing | Switch execution mode or hold |
| `APPROVAL_EXPIRED` | Approved authorization expired | Re-run assessment/review |
| `POLICY_CHANGED_REVALIDATION_REQUIRED` | Policy/target changed post-approval | Refresh preview and re-review |
| `SECURITY_VERIFIER_UNAVAILABLE` | Cannot verify; content inconclusive | Retry per guidance or contact platform team |
| `COMPONENT_REVOKED` | Artifact/source no longer allowed | Pick replacement and follow incident guidance |

### Do Not Leak Restricted Info in Errors

If a user lacks permission to view secrets or another team's services, errors must not disclose sensitive names or contents. Return high-level messages and support routes while reserving details for authorized reviewers/operators.

## 42. Practical Scenario A: "Read-Only" Plugin Requesting Secrets and Egress

**Context:** the `logs-companion` plugin links to service logs. Version `2.0` is signed by an internal pipeline and passes SCA, yet requests:

~~~yaml
# Illustrates suspicious requests ONLY, NOT a real manifest.
component: logs-companion
version: "2.0"
permissions:
  - catalog.services.read
  - secrets.read-all
  - cloud.iam.write
network:
  egress:
    - "*"
runtime: same-process
~~~

### Analysis

- **Origin:** valid signature/provenance cannot prove the code needs broad rights.
- **Content:** review source, dynamic imports, and dependency behavior.
- **Permissions:** three permissions far exceed "create log links," especially secrets/IAM.
- **Runtime:** same-process risks inheriting the IDP host's ambient authority.
- **Egress:** wildcards raise external data exfiltration risk.
- **Decision:** BLOCK or REVIEW_REQUIRED per policy; never auto-grant solely due to a trusted publisher.

### Redesign

1. Define `observability.links.create` scoped to service/environment.
2. Broker creates viewer-scoped links; plugin never holds raw observability tokens.
3. Run the plugin in an isolated worker with a narrow-scoped identity.
4. Restrict egress to approved internal endpoints or go through an API broker.
5. Rebuild/re-sign the new release with an updated permission manifest.
6. Run regression and negative tests for out-of-scope permissions.
7. Preview permission delta, activating only after valid policy approval.

### Questions

- Why does SCA PASS not dismiss concerns over permissions?
- What should happen if the backend host does not yet support isolation?
- When can even a `catalog.read-all`-only plugin pose risk?
- How do you prove permissions are enforced, not merely declared?

## 43. Practical Scenario B: Template Hook Fetches Scripts and Generates Over-Privileged CI

**Context:** a developer uses `service-python-standard`. The bundle comes from an approved publisher, yet its post-create hook fetches and runs a script at tag `latest`. The generated repo has a CI job running untrusted PRs with a repo-write token.

### Analyzing Two Privilege Paths

**First path: during scaffolding.** The runner may hold tokens to create repos, register catalog entries, and provision resources. Unpinned remote scripts execute inside this boundary.

**Second path: post-scaffolding.** The newly generated CI workflow can grant broad permissions whenever PRs/code run. Inspecting only the bundle without its output misses this.

### Redesign Approach

1. Remove or replace remote scripts with managed actions holding immutable digests and provenance.
2. Restrict sandbox network/filesystem/credentials.
3. Separate untrusted code rendering from privileged repository creation.
4. Validate inputs to eliminate path/command injection.
5. Test-generate sample repos across supported profiles; scan/lint CI permissions/IaC/secrets.
6. Keep CI PR jobs read-only; isolate release/sign/deploy identities.
7. Record lineage template digest → scaffold operation → repository commit.
8. When an older template version is found flawed, trace generated services for remediation.

**Never fix only the template in the catalog.** Repositories created from the flawed version may keep running dangerous workflows and need separate fixes.

## 44. Practical Scenario C: Git Integration Needing Only Comments Requests Admin Access

**Context:** integration `preview-pr-commenter` posts preview URLs on PRs. Vendor OAuth asks for `repo:admin` or equivalent across all repositories; the integration also registers webhooks and stores refresh tokens.

### Analysis

- Functional purpose is **reading PRs and posting comments**, not administering repositories.
- Providers may offer coarse scopes; evaluate installing as a per-repo app or using a brokered Git provider API.
- Refresh tokens require encryption, rotation/revocation, and ownership.
- Webhooks require authentication, tenant binding, replay protection, and schema validation.
- Comment URLs can reveal preview environments; require clear access controls and TTLs.
- Outbound data flows must send only needed fields.

### Risk-Based Decisions

1. Prefer app/installation permissions scoped strictly to target repositories and actions.
2. If the vendor lacks granular permissions, evaluate alternatives or document a formal risk review.
3. Never configure one platform-wide admin token just to save setup time.
4. Separate OAuth consent/approval from verifying the connector binary.
5. Maintain support/offboarding to revoke webhooks and credentials on disconnect.
6. Test revoked tokens and duplicate webhook deliveries.

### Question

Can an integration with clean code and properly signed artifacts still be rejected purely over OAuth scopes? **Yes**, because **execution authority** is an independent evaluation axis.

## 45. Practical Scenario D: Plugin Upgrade Alters Privileges Without Changing Its Name

**Context:** `catalog-enricher` version `1.7` reads metadata only. Version `1.8` adds a task auto-updating owners for every service from an external SaaS while keeping the same display name.

### If Checking Version Alone

An "Update" button hiding the permission diff misleads users into thinking it is merely a security patch.

### Data That Must Be Compared

| Axis | Version 1.7 | Version 1.8 | Assessment |
| --- | --- | --- | --- |
| Publisher identity | Internal trusted | Same identity | Still verify new digest |
| Content | Digest A | Digest B | Scan/verify B |
| Catalog permissions | Read | Read + owner write | Privilege increase |
| External data flow | None | SaaS API read | Tenant/egress/data review |
| Runtime | Isolated process | Isolated process | Confirm config stays enforced |
| Side effects | Query only | Update owner metadata | Can affect service authorization |

**A permission delta can be a breaking/security-significant change** even on a minor SemVer bump with a valid signature. Require review, canarying, rollback readiness to a still-trusted version, and audit of owner changes.

## 46. Testing Negative Cases: Proving the System Rejects Properly

A useful gate must be tested on **disallowed paths**, not solely happy-path install demos.

| Test | Expected Result |
| --- | --- |
| Valid signature, signer outside allowlist | BLOCKED per identity policy |
| Tag changes digest post-assessment | Runner blocks if bytes differ from approved build |
| New component digest reusing old approval | Re-assessment or review per policy |
| Manifest requests `secrets.read-all` without justification | BLOCK/REVIEW, never auto-granted |
| Plugin declares read-only yet calls write API | API broker denies and audits |
| Developer supplies another team's `serviceRef` | Backend authorization blocks |
| Plugin calls endpoint outside egress allowlist | Network policy denies and emits telemetry |
| Unpinned dynamic script URL | Blocked or requires separate verification |
| Archive with path traversal/symlink escape | Safe extractor rejects |
| Template input with dangerous shell chars | Validation/structured API prevents command injection |
| Frontend plugin sends message from unknown origin | Origin/message validation blocks |
| Same-process plugin requests broad privileges | Risk policy requires isolation/denies |
| PR CI job holds signing token | CI policy flags missing separation |
| Sandbox runner mounts out-of-scope secret | Security test fails; blocks promotion |
| Provider webhook has invalid signature | No privileged operation created |
| Duplicate webhook delivery | Action does not execute twice |
| OAuth consent bound to wrong tenant | Connector not activated |
| Plugin upgrade widens permissions | Diff preview and fresh approval required |
| Staging approval used to enable production | Rejected for scope mismatch |
| Approval expires while queued | Revalidated prior to execution |
| Policy changes after preview | Recomputes plan/permissions |
| Verifier outage | Never auto-ALLOW; reports UNAVAILABLE |
| Runtime grant expires | Blocks subsequent sensitive actions |
| Token revoked after disable | Plugin cannot keep calling APIs |
| Revoked artifact remains installed on host | Inventory and containment workflow triggered |
| Rollback to revoked digest | Policy blocks |
| Support ticket contains raw secret | Redacted and scope-checked |
| User lacks rights to view detailed evidence | Returns safe summary without data leak |
| Install retry after response timeout | Idempotent; never multiplies grants/instances |
| CI/CLI calls endpoint directly | Same policy as portal |

### Given–When–Then

**Given** a validly signed backend plugin requesting IDP-wide secret access, **when** a user attempts production installation, **then** the backend evaluates effective permissions and denies/requires review appropriately; signature PASS does not override permission policy.

**Given** a template with a post-create hook fetching code from an unapproved host, **when** a user clicks create service, **then** content/runtime checks block the hook before executing with privileged credentials.

**Given** a permission manifest declaring read-only, **when** the plugin attempts calling a write API on another team's service, **then** the backend API enforces authorization and logs DENY; the manifest is never trusted as self-enforcing proof.

**Given** a new version from the same publisher requesting additional network egress and catalog writes, **when** Upgrade is selected, **then** the system displays the permission diff and refuses activation without policy-required approval.

**Given** an approval expired by the time a job fetches tokens, **when** the runner prepares execution, **then** the backend revalidates rather than issuing grants from the stale approval.

**Given** the verifier temporarily cannot read mandatory provenance, **when** a job attempts installing a production plugin, **then** status returns `VERIFICATION_UNAVAILABLE` with next steps, never `ALLOW`.

**Given** a component is revoked after installation, **when** an administrator disables it, **then** the system revokes grants, halts further actions, and provides inventory/incident history without claiming all side effects were undone.

## 47. Measuring Protection Effectiveness and Developer Experience

An admission mechanism that is too slow or opaque drives developers to run scripts outside the IDP, harming both security and usability.

| Metric | Suggested Definition | Question |
| --- | --- | --- |
| **Pre-execution verification coverage** | % of installs/executions with policy-evaluated content + permission decisions | Are there bypasses? |
| **Artifact/decision binding correctness** | % of executions using the exact approved digest | Any TOCTOU/mismatches? |
| **Least-privilege coverage** | % of components using scoped grants vs. ambient admin tokens | Are privileges truly bounded? |
| **Unreviewed permission expansion** | Count of privilege-widening upgrades skipping required review | Are permission diffs enforced? |
| **Sandbox policy coverage** | % of runtimes in required risk tiers actually isolated | Is isolation real or merely declared? |
| **Denied out-of-scope actions** | Count/rate of API/network denies by cause | Signs of misuse or misconfiguration? |
| **Admission decision latency** | p50/p95 from request to decision, separating scan/review | Where do developers wait? |
| **Time to usable component** | From request to runtime ACTIVE per completion contract | How fast does value reach developers? |
| **False block/appeal rate** | Confirmed erroneous blocks | Are policies/tools noisy? |
| **Remediation self-service rate** | % of blocked requests resolved cleanly by users | Is feedback actionable? |
| **Temporary exception age** | Age, expiry rate, and renewals of exceptions | Is risk debt lingering? |
| **Grant revocation lag** | Time from revoke until APIs reject related grants | Is containment timely? |
| **Affected consumer discovery** | Time tracing component digest to installed instances/resources | Is lineage complete? |
| **Policy bypass attempts** | CLI/API/Git actions attempting to skirt rules | Are there enforcement gaps? |
| **Developer confidence** | Survey on clarity of permissions and outcomes | Is the IDP trusted and usable? |

### Interpreting Metrics Properly

- Increasing BLOCK counts do not by themselves prove stronger security.
- Falling scanner findings may mean scanners were disabled.
- Numerous permission denies can indicate **policy working**, or poorly configured components.
- Low review latency achieved by granting overly broad permissions is not success.
- `ACTIVE` should follow the **execution/readiness contract**, not merely approval sign-off.
- Evaluate by capability, risk tier, environment, permission type, and trust boundary; never use metrics to score individuals.

## 48. Maturity-Based Rollout Roadmap

### Phase 1 — Pick One High-Impact Execution Path

Choose a backend plugin or a service template with hooks creating repos/provisioning resources. Map execution identities, permissions, data, and reachable resources.

### Phase 2 — Artifact and Content Verification

Mandate immutable digests, publisher/provenance checks, source/dependency/content scans, safe extraction, and template output tests. Produce machine-readable outputs with owners and reason codes.

### Phase 3 — Permission Manifests and Least Privilege

Define a taxonomy of actions/resource scopes, network/data/secret access; design policies computing requested vs. effective permissions without running code under shared admin tokens.

### Phase 4 — Sandboxing and Pre-Execution Admission

Isolate runners/plugins by risk tier, introduce API brokers, enforce egress controls, validate approvals/expiries, and re-verify digests at point of use. Ensure portal, CLI, and Git offer no bypass.

### Phase 5 — UX, Workflows, and Ownership

Add permission previews, permission diffs, review flows, operation states, evidence links, and support. Measure request-to-ACTIVE latency alongside false blocks and self-remediation.

### Phase 6 — Lifecycle and Incident Response

Add inventory, revocation, controlled upgrades, out-of-scope call monitoring, audits, key/token rotation, and recovery runbooks. Drill emergencies with simulated compromised plugins/connectors.

**Practical priority:** eliminate places where **code from unverified sources runs with admin rights** first. Only then optimize UX and inspection depth on lower-risk components.

## 49. Checklist Before Shipping Component Installation/Execution Features

- [ ] Threat model covers templates, plugins, integrations, and privileged actions.
- [ ] Identity/integrity, content risk, and execution authorization are separated into explicit decisions.
- [ ] Artifacts are identified by immutable digests; mutable tags are never trust keys.
- [ ] Signatures, provenance, publisher/build identities, and subjects are verified for the exact scope.
- [ ] Packages/archives extract safely with size/path/symlink limits.
- [ ] Source/secret/dependency/config/artifact scans fit each component type.
- [ ] Dynamic code/dependencies are pinned/verified or blocked per policy.
- [ ] Template hooks have action schemas, sandboxes, side-effect previews, and quotas.
- [ ] Template outputs are verified for CI/IaC/secrets/configs and linked via lineage.
- [ ] Frontend/backend plugins have distinct threat models and isolation.
- [ ] Components declare required actions/resources/data/network/secrets/TTL.
- [ ] Effective permissions are computed from actor, component, target, policy, and environment.
- [ ] Backend and resource APIs enforce permissions; never rely solely on self-declared manifests.
- [ ] Ambient admin tokens are never handed to plugins lacking matching rights.
- [ ] Confused deputy/IDOR and cross-tenant protections exist.
- [ ] Plugin upgrades compare permission deltas, runtime modes, and data flows.
- [ ] OAuth scopes and webhook subscriptions are narrowed to required tenants/repositories.
- [ ] External endpoints/egress are controlled to mitigate SSRF/data exfiltration.
- [ ] Sandboxes enforce filesystem/network/process/resource bounds per risk tier.
- [ ] Sandbox tests use fixtures and mock credentials, never mounting production secrets.
- [ ] Content/permission/risk policies return ALLOW/DENY/REVIEW/UNKNOWN with reason codes.
- [ ] High-privilege plugin installs never fail-open when verifiers are unavailable.
- [ ] Approvals bind to digest, permission set, environment, reviewer, and expiry.
- [ ] Preflight shows developers new permissions, data flows, blast radius, and unknowns.
- [ ] Exact artifacts and current authorizations/approvals are re-verified prior to execution.
- [ ] Runtime grants are short-lived, action/resource-scoped, and revocable.
- [ ] Portal/CLI/API/GitOps/admission share identical backend policy decisions.
- [ ] APIs provide idempotency, operation statuses, and actionable errors.
- [ ] PR checks distinguish source validation from runtime activation without prematurely reporting ACTIVE.
- [ ] Logs, telemetry, and tickets never contain tokens/secrets/plaintext credentials.
- [ ] Exceptions have narrow scopes, expirations, owners, audits, and reviews.
- [ ] Inventory maps component digests → installations → grants → resource effects.
- [ ] Disable/revoke revokes grants and triggers incident/data-export runbooks.
- [ ] Rollbacks never revert to revoked or currently policy-violating builds.
- [ ] Tests cover tampered digests, altered permissions, dynamic code, scanner outages, and webhook replay.
- [ ] Negative tests cover out-of-scope API/network/resource access.
- [ ] Measure coverage, false blocks, approval latency, time to ACTIVE, and revocation lag.
- [ ] Every component has an owner, support route, upgrade policy, and re-review schedule.

## 50. Conclusion

**Verifying content and execution permissions before admitting components to the platform** is a critical boundary of an Internal Developer Platform operated **as an internal product**. Templates, plugins, and integrations give developers convenient golden paths, yet can turn a single click into actions holding repository-creation, secret-reading, IAM-altering, or data-exporting privileges.

For **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, effective controls must answer simultaneously: **which exact artifact is being used**, **how far contents and dependencies have been evaluated**, **within which boundary the code will run**, **what the true effective permissions are**, and **how it can be revoked/investigated when conditions change**. Evidence like digests, signatures, provenance, SBOMs, and scans complement permission policies, sandboxes, scoped identities, approvals, and runtime enforcement; no single element replaces the rest.

When an IDP delivers **transparent preflight checks, consistent backend admission, enforced least privilege, reviewed upgrades, and clear recovery paths**, developers stay fast via self-service without shouldered supply chain risk. The platform becomes a controlled place to extend capabilities — **verified before execution, constrained during execution, and traceable after execution**.
