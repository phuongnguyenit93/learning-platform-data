# Establishing Trusted Sources for Templates, Plugins, and Integrations

## 1. Why Does an Internal Developer Platform Need a Clear Trust Boundary?

In an **Internal Developer Platform (IDP)**, developers can select templates to create services, enable plugins to add capabilities to the portal, or connect to CI/CD systems, Git, observability, secret management, and cloud providers. These operations usually happen very quickly: pick an item from the catalog, fill in a few fields, and click **Create** or **Install**.

That speed also increases risk. A modified template can generate a workflow that executes unintended commands. A plugin can read tokens or alter permissions of other services. An integration can register a webhook to a spoofed endpoint, request overly broad scopes, or introduce a malicious update into the deployment chain.

Suppose the platform team manages the `service-node-standard` template. A developer selects this template to create `orders-api`. If the template contains a `post-create hook` that downloads a script from an uncontrolled URL, the developer's **permission to create a service** can turn into **permission to execute external code** on a runner that has permissions to create repositories, modify CI, or provision secrets. An "Approved" badge in the catalog does not guarantee that the template content currently in use is still the version that was reviewed.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, an IDP is designed as **an internal product**: developers self-create services, provision resources, and deploy via *golden paths*, using a service catalog, templates, self-service APIs, guardrails, platform operations, and developer experience metrics. **Supply chain security** is therefore not just container image vulnerability scanning. It begins with defining **which sources are trusted, what they are trusted for, within what scope, and with what evidence they must be verified** before the platform lets a component participate in the self-service journey.

**Core message:** do not trust a template, plugin, or integration just because it appears in the portal, bears a familiar name, or carries an arbitrary signature. You must verify **publisher identity, content integrity, build provenance, permission scope, and current policy state**. A component can have a valid signature and still contain bugs or exhibit over-privileged behavior.

### Learning Outcomes

After this lesson, you will be able to:

1. Identify the **trust boundary**, assets to protect, and code/data paths flowing through templates, plugins, and integrations.
2. Design a **trusted source catalog**, publisher identity, ownership, review workflow, and appropriate trust tiers.
3. Understand how to use **digests, signatures, provenance/attestations, SBOMs, and dependency policies** without mistaking them for guarantees of absolute safety.
4. Control template hooks, plugin sandboxes/permissions, and third-party integration permissions.
5. Define the **intake → verify → approve → publish → consume → monitor → revoke** flow for an IDP.
6. Design UX and APIs that explain why a component is allowed, blocked, or requires approval.
7. Test and measure supply chain risk while preserving a useful self-service experience.

## 2. Defining a "Trusted Source" Before Building an Allowlist

A **trusted source** is not merely a hostname, a repository, or a publisher email. It is **a scoped set of trust conditions**:

- **Who** is authorized to publish? Organization identity, team, publishing workload, and owner.
- **What** is published? Artifact type, package name, capability, release channel, version.
- **Where** was it built from? Source repository, commit, build workflow, and build environment.
- **Which exact content** is consumed? Specific artifact digest, manifest file, dependency graph.
- **What is it allowed to do** after installation? Read/write permissions, network egress, secret access, API scopes.
- **Where is it applied**? Dev/staging/production, team, tenant, data region.
- **Until when** is it trusted? Certificate/key, publisher status, version, and approval expiration.
- **What is the verification evidence**? Signature, provenance, policy checks, review, and audit.

A source may be permitted to publish **templates for dev**, yet not permitted to supply **plugins running on the production control plane**. A vendor may be trusted enough to receive telemetry data, but not authorized to provision resources.

### Four Easily Confused Concepts

| Concept | Question Solved | Does Not Automatically Prove |
| --- | --- | --- |
| **Source** | Which registry/repo/endpoint is the artifact fetched from? | That the source cannot be altered |
| **Publisher identity** | Who signed/published it, and is that identity in the allow policy? | That the content has been reviewed and is safe |
| **Integrity** | Do the current bytes match the identified/signed content? | That the content complies with policy or is non-malicious |
| **Provenance** | Which source/build process produced the artifact according to a verified statement? | That the build and source have no bugs or malicious behavior |

**A signature check that succeeds only confirms the specific claim guaranteed by the signing mechanism and verification policy.** If a signing key is leaked, a legitimate publisher is compromised, or a release pipeline executes unreviewed code, a signature can still be valid.

## 3. Identifying Three Component Groups and the Permissions They May Carry

| Component | How It Is Consumed | Where Risk Can Occur | What Must Be Trusted |
| --- | --- | --- | --- |
| **Template / golden path** | Generates repos, config files, CI, IaC, initial resources | Scaffolder runner, new repo, pipeline, and cloud provisioning | Source, version, hooks, outputs, dependencies |
| **Plugin / extension** | Extends portal, backend, workflows, or catalog | IDP process, browser, backend worker, database, permission model | Package integrity, publisher, runtime permissions, and isolation |
| **Integration / connector** | Connects Git, CI, cloud, metrics, secrets, ticketing | Tokens, webhooks, API scopes, bidirectional data exchange | Endpoint, tenant, scopes, callbacks, data handling, and rotation |

Not every plugin runs in the same environment. A frontend plugin reading browser data differs from a backend plugin holding access tokens and permissions to call the control plane. A template generating a README performs almost purely static file operations, unlike a template with hooks running shell commands and calling cloud APIs.

### Grouping by Permissions, Not Just by Name

| Example Impact Level | Component | Suggested Controls |
| --- | --- | --- |
| **Low** | Static documentation template, no hooks | Source/digest verification, basic review |
| **Medium** | Standard repo/CI template or metadata-read-only plugin | Signature, provenance, dependency scan, scopes |
| **High** | Backend plugin calling provisioning APIs, template running code, integration with repo write permissions | Independent review, sandbox, least privilege, execution testing |
| **Very High** | Extension managing secrets, IAM, or multi-team production deployments | Restricted sources only, dedicated runner separation, approval, audit, emergency disable |

This table is a **reference evaluation framework**. Actual risk depends on permissions, data, environment, and execution paths; you should not assign a fixed level to an entire component category.

## 4. Mapping the Trust Boundary Before Writing Policy

A service creation request crosses multiple boundaries: user, portal, API, catalog, artifact store, build runner, Git provider, CI, and infrastructure.

~~~mermaid
flowchart LR
    Dev["Developer / CI"] --> Portal["Portal / API"]
    Portal --> Catalog["Catalog metadata"]
    Catalog --> Resolver["Source & version resolver"]
    Resolver --> Verify["Signature + provenance + policy verification"]
    Registry["OCI registry / source repository"] --> Verify
    Verify --> Gate{"Trusted for this scope?"}
    Gate -- "No" --> Block["BLOCK + explanation"]
    Gate -- "Review" --> Approval["Approval / exception"]
    Gate -- "Yes" --> Runner["Isolated scaffolder / plugin runtime"]
    Approval --> Runner
    Runner --> Outputs["Generated repo / deployment / integration"]
    Outputs --> Runtime["Runtime and downstream dependencies"]
    Runner --> Audit["Audit + evidence"]
~~~

**Critical boundary:** catalog metadata is **discovery information**, not authorization to execute code. The artifact still needs to be verified at the point of download/consumption. A frontend "Approved" badge is a representation of a backend decision, not a replacement for the verifier.

### Assets to Protect

- Permissions to publish templates and plugins into the official catalog.
- CI tokens, workload identities, signing keys, secret managers, and OIDC trust configurations.
- Source code and newly generated repositories produced by the scaffolder.
- Permissions on Git providers, registries, cloud subscriptions, Kubernetes, and IDP APIs.
- Sensitive metadata: service names, dependencies, environments, tenant/team data.
- Audit trails, policy bundles, attestations, and verification results.
- Production provisioning/deployment outcomes and the data plane they affect.

### Actors or Points That May Be Exploited

An adversary may compromise a repo, publish a package with a look-alike name, inject code into a transitive dependency, compromise a build worker, mutate a tag to point to a different digest, steal a connector token, or abuse overly broad plugin permissions. The goal is to **block privilege escalation and propagation through golden paths**.

## 5. Specific Threat Model for the IDP Supply Chain

| Attack Vector | Example | Boundary Crossed | Preventive/Mitigating Controls |
| --- | --- | --- | --- |
| **Typosquatting** | `service-n0de-standard` mimicking the standard name | Selecting the wrong source | Canonical ID, publisher identity, allowlist |
| **Tag mutation** | `stable` tag repointed to a new package | Content changed after review | Digest pinning + release verification |
| **Repo compromise** | Maintainer account compromised and hook modified | Source review → artifact | Branch protection, review, build provenance |
| **Build compromise** | CI runner compromised | Source → binary/package | Isolated build, ephemeral credentials, attestation |
| **Dependency confusion** | Public package with the same name as an internal dependency | Package resolution | Private namespace/registry policy, lockfile |
| **Malicious template hooks** | `postCreate` fetches script from an uncontrolled URL | Catalog → runner shell | Hook allow policy, sandbox, egress restriction |
| **Plugin privilege escalation** | Plugin reads secrets of another team | Extension → control plane | Capability-scoped permissions, isolation, runtime authorization |
| **Webhook spoof/replay** | Forged callback reporting approval | External → workflow | Verify signatures, replay protection, idempotency |
| **OAuth over-scoping** | Connector requests write access to all repositories | IDP → third party | Least privilege, consent review, tenant binding |
| **Stale vulnerable release** | Old plugin with unaddressed vulnerability | Installed package → runtime | Inventory, advisories, update/disable |
| **Provenance substitution** | Valid attestation but for a different artifact | Evidence → artifact | Bind predicate/subject to exact digest |
| **Policy bypass** | CLI directly installs a plugin blocked by portal | UX → backend | Enforce policy at API and executor |

A threat model helps determine **which controls are mandatory** for each capability. Not every case requires the same review depth; however, any path executing privileged code requires checks beyond a source label.

## 6. Defining Roles and Permissions in the Trust Lifecycle

One person should not simultaneously self-publish, self-assign a trusted label, self-approve, and self-install a high-privilege production plugin.

| Role | Responsibilities | Should Not Have by Default |
| --- | --- | --- |
| **Author** | Writes template/plugin/integration config | Permission to publish to the production trusted catalog |
| **Maintainer** | Maintains source, releases, handles issues and vulnerabilities | Permission to approve all policy exceptions |
| **Publisher** | Executes releases from an identified pipeline | Permission to modify verification policy |
| **Security reviewer** | Evaluates risk, policy, permission deltas | Permission to execute entire workflows unless needed |
| **Platform owner** | Manages catalog, runtime, admission, rollback | Ability to self-exempt from all guardrails |
| **Capability owner** | Defines inputs/outputs, READY criteria, support | Permission to sign with another publisher's key |
| **Consumer** | Selects approved versions, executes requests | Permission to alter trust roots/catalog policy |
| **Auditor/operator** | Investigates, inspects evidence according to permissions | Permission to modify stored history |

In small teams, one person may hold multiple roles, but reasonable **segregation of duties** is still required for high-risk changes: branch protection, independent reviewers, CI enforcement, and audit.

## 7. Building a Trusted Source Registry: The Catalog Is Not a Place to Paste Arbitrary URLs

A trusted source registry should be the source of truth for **publisher, namespace, release source, policy scope, and owner**.

### Minimum Metadata

| Metadata Group | Example and Purpose |
| --- | --- |
| **Stable source ID** | `corp-platform-templates`, invariant across display name changes |
| **Type** | Source repository, OCI registry, package registry, vendor API |
| **Canonical location** | Allowed host, repository/package namespace |
| **Owner** | Team responsible for receiving vulnerability/incident notifications |
| **Publisher identity** | OIDC identity, signing via governed key/certificate |
| **Build provenance policy** | Accepted source repository, workflow, builder identity |
| **Allowed artifact types** | Template/plugin/integration manifest or image |
| **Scope** | Dev/staging/production, team, capability |
| **Trust tier** | Proposed, approved, restricted, suspended |
| **Review metadata** | Reviewer, conditions, review date, rationale |
| **Revocation metadata** | Blocked digests, revoked publisher, related incidents |

### Illustrative Entry Example

~~~yaml
apiVersion: idp.example.internal/v1
kind: TrustedSource
metadata:
  id: corp-platform-templates
spec:
  kind: ociRegistryNamespace
  location: registry.example.internal/platform/templates
  owner: team-platform
  publisher:
    type: oidc-workload
    issuer: https://issuer.example.internal
    subject: repo:platform/templates:workflow:release
  allowedKinds: [service-template]
  allowedEnvironments: [dev, staging, production]
  build:
    sourceRepository: https://git.example.internal/platform/templates
    workflowRef: .ci/release-template
  policy:
    requireDigest: true
    requireSignature: true
    requireProvenance: true
  review:
    state: approved
    ticketRef: REVIEW-1234
~~~

All hosts, schemas, and fields in the example are **hypothetical**, not a policy engine configuration to apply verbatim. OIDC subject matching rules must **match the actual identity provider precisely**, without substring truncation or suffix-only matching on repo names.

### Do Not Confuse a Trusted Source with Allowing Every Artifact

Allowing `registry.example.internal/platform/templates` does not mean **every tag, every digest, and every publisher in that namespace** is valid. Both the registry and the artifact must be verified under the **same identity–content–version policy**.

## 8. Publisher Identity: A Display Name Is Not Evidence

A package can self-declare an author or organization name. A `publisher: "TrustedPlatform"` field in a manifest is **package-supplied data** and can be forged.

Trustworthy identity must rely on **authentication and governance systems external to the package contents**:

- Release pipeline workload identity via OIDC or an equivalent mechanism.
- Managed signing keys scoped per publisher, with rotation/revocation processes.
- Signing certificates bound to an identity verified against trust policy.
- Approved repositories/build workflows with restricted modification access.
- Publish permissions on the registry namespace enforced by the registry.
- Auditing for release creation, policy changes, and publisher authorization.

### Verifying Issuer, Subject, and Audience

When using short-lived certificate/workload-identity-based signatures, the verifier must validate the **trust chain, issuer, and identity claims** against policy, not merely whether "the signature is mathematically valid." When using long-lived key pairs, the verifier must have a reliable **trust store** and revocation/rotation mechanism.

**Do not store private signing keys in repositories or long-lived CI environment variables.** Where feasible, prefer ephemeral workload identities, KMS/HSM, or a suitable managed signing system. There is no single choice optimal for every organization; the threat model determines it.

## 9. Trusting a Specific Artifact: Digests and Immutable References

Package names and tags are convenient for humans, but do not necessarily identify **the exact same set of bytes** over time.

### Distinguishing References

| Reference | Meaning | Risk |
| --- | --- | --- |
| `latest` | Convenient tag, mutable | Non-reproducible, hard to audit |
| `v2.4.1` | Meaningful version for compatibility | Can be retagged if the registry permits |
| Git branch | Branch moves with commits | Content may differ when a job runs |
| Git commit ID | Identifies a source snapshot | Does not itself verify that the source/repo is trusted |
| OCI digest `sha256:...` | Identifies artifact content by digest | Does not itself verify publisher or safety level |
| Signed release manifest | Signed evidence for a set of content/metadata | Must verify signer, subject, and scope |

**Best practice:** pin artifacts by **actual digest** and verify signatures/provenance bound to that exact digest. For Git, pin the commit and verify the appropriate source/policy; do not merely fetch the `main` branch name at execution time.

### Preventing Checking One Thing and Running Another

Error-prone workflow:

1. Check `template:stable`.
2. Review reports PASS.
3. The `stable` tag changes between check and download.
4. Runner downloads the new artifact and executes it.

Replace with:

1. Resolve the tag to an **immutable digest**.
2. Verify digest + identity/provenance and evaluate policy.
3. Record the digest in the plan/approval.
4. Runner fetches by digest and **re-verifies the actual bytes** before use.
5. If the digest changes, regenerate the plan and required review.

This is the **check what you execute** principle. Caches must also enforce rules against artifact confusion and reusing expired evidence.

## 10. Digital Signatures: What Do They Prove and What Do They Not Prove?

A **cryptographic signature** confirms that an identity/key signed data or a statement about specific content, and that the content has not changed in the way the verifier checks. This helps prevent artifact substitution, but has limits.

A sound verification policy should answer:

- Does the signature cover the **artifact digest** or only a separate file/manifest?
- Is the signing identity in the **allow policy** for this artifact type/scope?
- Is the key/certificate/trust root still valid, or has it been revoked or misissued?
- Does the signature bind the **correct release, source, workflow, and builder** if policy requires it?
- Is there protection against downgrade/replay/rollback to a blocked version?
- Is verification evidence stored alongside the decision for auditing?

### Common Mistakes

- Treating "signed" as synonymous with "safe."
- Accepting **any valid certificate** without constraining the publisher.
- Trusting a self-declared `publisherName` inside the artifact.
- Verifying only at publish time, not at point of use.
- Failing to pin digests or bind the attestation subject to the digest.
- Arbitrarily skipping verification when the registry/network is unreachable.
- Keeping old trust roots indefinitely even after a publisher has been revoked.

If using a signing/attestation ecosystem such as Sigstore or equivalent mechanisms, configure the verifier for **identity/issuer, timestamp evidence, trust root, and internal policy**. Protocol details, transparency log storage, and offline checks must be chosen for the specific deployment; do not infer from "we use Sigstore" that all trusted-source requirements are automatically met.

## 11. Provenance: Where and How Was the Artifact Produced?

**Build provenance** is evidence of how an artifact was produced, such as source commit, builder/workflow, input dependencies, and output digest. Concepts from SLSA and in-toto help reason about the chain of evidence, but **having an attestation alone is insufficient** if the attestor is untrusted or it is not bound to the exact artifact.

### Fields to Verify

| Attribute | Reason |
| --- | --- |
| **Artifact subject digest** | Evidence belongs to the exact package being installed |
| **Source repo + immutable revision** | Enables tracing the code that was built |
| **Build workflow identity** | Only accepts approved release pipelines |
| **Builder identity** | Shows which environment claims to have produced the artifact |
| **Build parameters/materials** | Detects out-of-scope inputs, non-reproducible builds |
| **Signing/attesting identity** | Verifies the origin of the attestation |
| **Time/evidence metadata** | Supports replay/expiry/policy per design |
| **Policy evaluation result** | Whether it was allowed at time of use, and under which rules |

### Abbreviated Attestation Example (Not a Complete Standard Format)

~~~json
{
  "subject": {
    "name": "registry.example.internal/platform/templates/service-node",
    "digest": {"sha256": "illustrative-digest"}
  },
  "predicateType": "https://example.internal/attestations/build/v1",
  "predicate": {
    "sourceRepository": "https://git.example.internal/platform/templates",
    "sourceRevision": "commit-abc123",
    "buildWorkflow": ".ci/release-template",
    "builderIdentity": "platform-template-builder"
  }
}
~~~

This example only illustrates data fields and **is not a complete in-toto Statement or SLSA provenance**. Signing, schema verification, identity checks, and digest binding must be performed by tested libraries/tools.

### The Evidence Chain Does Not End at CI

A pipeline can produce an artifact from valid source while using a malicious dependency or a compromised runner. Therefore, provenance should be combined with reviews, dependency governance, build isolation, vulnerability scanning, testing, and runtime restrictions. **Provenance answers origin; policy decides whether that origin is acceptable in this context.**

## 12. SBOM and Dependency Management: Knowing What You Are Carrying

Templates and plugins often contain both direct and transitive dependencies. A repo-creating template may pin initial versions; a backend plugin has its own package libraries, runtime, and image; an integration adapter depends on a vendor SDK.

A **Software Bill of Materials (SBOM)** helps describe components within an artifact. Common formats include SPDX and CycloneDX, yet having an SBOM file does not automatically guarantee it is **complete, accurate, or vulnerability-free**.

### Distinguishing Two Sets of Dependencies

1. **Dependencies of the template/plugin itself at runtime:** packages used to render, validate, build, run hooks, or power the backend plugin.
2. **Dependencies generated by the template into new services:** packages, base images, workflow actions, IaC modules, and plugin runtimes placed into the output repository.

If you only scan the template package without checking the **generated repository/CI/image**, the IDP may inadvertently propagate outdated dependencies to hundreds of services.

### Useful Controls

- Lockfiles and dependency resolution from controlled registries/namespaces.
- Version pinning and periodic update strategies, rather than pinning vulnerabilities forever.
- License/compliance policies scoped to the organization.
- Vulnerability scanning paired with impact in the actual environment; do not treat all CVEs equally.
- SBOMs bound to **artifact digest and version**, checked for consistency.
- Dependency update reviews, CI regression tests, and post-build artifact provenance.
- Preventing dependency confusion/typosquatting via registry configuration and namespace ownership.
- Inventory to identify which services were created from which template/plugin versions.

**Do not equate "no published CVEs" with "safe."** Malware, logic flaws, and undisclosed vulnerabilities can still exist.

## 13. Catalog Metadata and Attestations Must Have Distinct Ownership

A catalog entry may indicate that a template belongs to the Platform team, version 2.1, status Approved. However, metadata can be edited by a catalog editor account; it does not prove that the **artifact package being downloaded** is the reviewed version.

### Separating Types of Evidence

| Information Type | Expected Source | Purpose |
| --- | --- | --- |
| Catalog display name, description | Catalog owner | Discovery and UX |
| Source/publisher policy | Trusted Source Registry | Decides allowed identities |
| Artifact digest | Registry/build output | Identifies exact bytes |
| Signature/attestation | Publisher/build/signing system | Proves integrity/provenance per contract |
| Review/approval | Change control workflow | Human and risk oversight |
| Vulnerability/SBOM findings | Scan/analysis pipeline | Assesses dependencies and known issues |
| Runtime permissions | Plugin/integration manifest + policy | Constrains capabilities at runtime |
| Effective trust decision | Backend verifier/policy engine | May it be consumed in this context? |

Do not let a self-declared `approved: true` field in a package manifest grant execution rights. **Trust decisions must be derived from verified evidence and trust policies controlled by IDP administrators.**

## 14. Templates: Checking Both Generated Files and Scaffolding Actions

Templates typically have two surfaces:

- **Content:** source code, configuration, README, Dockerfile, CI workflows, IaC, deployment manifests.
- **Actions/hooks:** creating repos, calling REST APIs, running shell commands, installing dependencies, modifying policies, provisioning secrets or infrastructure.

A template can look like harmless skeleton files while a hook performs privileged actions.

### Template Risk Vectors

| Component | Risk | Control |
| --- | --- | --- |
| Static files | Generates insecure policies, outdated dependencies | Output review, test repo generation, scanning |
| Shell/script hook | Arbitrary code execution inside the runner | Hook allowlist, sandbox, egress/credential restrictions |
| Remote download | Downloads scripts or packages that change after review | Digest pinning, approved registries, verification |
| Variable interpolation | User input injected into commands/files without escaping | Schema validation, safe templating, no shell concatenation |
| Git workflow templates | Adds uncontrolled CI actions/dependencies | Pin/review actions and permissions |
| IaC templates | Provisions network/IAM/storage outside golden paths | Plan + policy-as-code + approval |
| Generated secrets | Prints credentials into repos/logs | Secret references, workload identity, redaction |
| Post-create tasks | Creates unintended resources | Preview side effects, audit, rollback/cleanup |

### Do Not Run Shell Commands from Form Inputs

An anti-pattern:

~~~text
# Dangerous pseudocode — illustrates what to avoid only
run("create-repo --name " + userProvidedServiceName)
~~~

If input is concatenated directly into a shell command, special characters can cause unintended command execution. A better design is **schema validation**, calling APIs/SDKs with structured arguments, or invoking a process with an argument array when truly needed, without shell interpolation.

### Verifying Repository Generation Results

For each template release, CI can generate a sample repository in a sandbox and verify:

- Code compiles/tests under supported versions.
- CI workflows have minimal permissions.
- Base image/package dependencies and action references are controlled.
- Secrets do not appear in generated files.
- Policy tests for Kubernetes/IaC detect no forbidden configurations.
- Service catalog entry and owner are validly populated.
- Output includes an operation ID, repo link, and remediation path on failure.

## 15. Template Versioning: A Golden Path Can Be "Poisoned" Over Time

A previously approved template can become outdated, get altered, or pull in new dependencies. Users must distinguish:

- **Template family:** `service-node-standard`.
- **Capability/version:** supported parameters and outputs.
- **Artifact digest:** the specific verified content.
- **Review status:** approved, restricted, deprecated, suspended.
- **Output lineage:** which services were created from which version/digest.
- **Upgrade path:** how to bring older services onto the new golden path.

### Lineage Record Example

~~~yaml
generatedService:
  serviceId: team-commerce/orders-api
  createdByOperation: op-5012
  template:
    id: service-node-standard
    version: "2.1.3"
    artifactDigest: "sha256:<illustrative>"
    sourceId: corp-platform-templates
    verificationDecisionId: trust-eval-5012
  sourceRevision: commit-abc123
~~~

**Note:** the digest in the example is an invalid placeholder for real deployment. When writing a production record, store the actual computed/verified digest value, not an illustrative label.

Lineage helps answer: "Which services were created by a revoked template?", "Which services use a version containing an affected workflow action?", and "Who needs migration?" Do not assume revoking a template deletes already-created services; a separate **downstream impact assessment plan** is needed.

## 16. Plugins: Treating Extensions as Privileged Code with a Lifecycle

Plugins often look like UI features, but can:

- Run JavaScript in the browser with access to session/context.
- Run backend code in the same process as the IDP.
- Register routes, task executors, processors, or event handlers.
- Read the catalog, modify metadata, call cloud APIs, create repos, access the secret broker.
- Run background jobs even when the user does not have the plugin page open.

Therefore, plugins must be governed as **partially trusted code running within the platform's permission boundary**, not merely as UI packages.

### Isolation Models

| Model | Benefits | Limitations |
| --- | --- | --- |
| **In-process plugin** | Deep integration, low overhead | A faulty plugin can affect the shared process and permissions |
| **Separate process/container plugin** | Can constrain identity, CPU/memory, filesystem, and network | Higher operational complexity, requires clear API boundaries |
| **Browser sandbox/iframe** | Isolates some DOM/JS resources per configuration | Must control origins, message protocols, CSP, and tokens |
| **Worker/job sandbox** | Suits short tasks, can grant per-job permissions | Must control runner escapes, side effects, and cleanup |
| **Remote plugin service** | Loads no third-party code into core IDP | Needs auth, API versioning, network/data trust |

**Isolation is not absolute.** Containers do not replace permission policies, iframes do not automatically prove data safety, and in-process plugins can inherit host privileges. Choose a model based on risk and technical capability, then verify runtime controls.

## 17. Plugin Permission Manifests: Requested Permissions Must Be Explicit and Verifiable

A plugin should declare **required permissions**, while the platform enforces least privilege by capability and scope.

**Illustrative manifest** example, not an off-the-shelf standard:

~~~yaml
apiVersion: idp.example.internal/v1
kind: PluginPackage
metadata:
  id: observability-linker
  version: "1.4.0"
spec:
  sourceRef: plugins/observability-linker@sha256:illustrative
  publisherId: corp-observability-team
  runtime: isolated-backend
  permissions:
    - action: catalog.services.read
      scope: owned-services
    - action: operations.read
      scope: owned-services
    - action: observability.links.create
      scope: approved-data-sources
  network:
    egress:
      - observability-api.example.internal
  secrets:
    directRead: false
  data:
    classifications: [internal]
  execution:
    maxRuntimeSeconds: 30
~~~

All permission/network field names are hypothetical; a real system must define a **permission taxonomy, scope enforcement, and denial behavior**. A plugin requesting `catalog:*` or `secrets.read-all` needs special review or should be blocked if no valid need exists.

### Distinguishing Declared vs. Effective Permissions

A permission manifest is a **request**, not automatically granted authority. Effective permissions must be the **intersection** of:

1. Permissions requested by the plugin.
2. Permissions allowed by platform policy.
3. Permissions of the installing environment/team.
4. Permissions of the user/workload invoking the plugin, where applicable.
5. Time, purpose, and resource constraints.

For backend plugins, do not hand out a shared super-admin token and trust the plugin to behave strictly as declared. The platform needs enforced capability APIs, scoped tokens, or real isolation mechanisms.

## 18. Plugin Dependencies and Download Sources Must Be Controlled Independently of Permissions

A plugin with very narrow permission scopes can still carry malicious code, buggy dependencies, or network beacons. Conversely, a validly signed package can still request overly broad permissions. Therefore, **two independent control layers** are needed:

- **Supply chain controls:** source, digest, signature, provenance, SBOM, dependency scanning, and release policy.
- **Runtime controls:** identity, permissions, egress, filesystem, resource quotas, admission, monitoring, and revocation.

### Plugin Change Example

Version `1.3.0` only reads service metadata. Version `1.4.0` adds `operations.write` and egress to an external host. Even when both versions are signed by the same valid publisher, upgrading **should not automatically grant new permissions**.

The system can require:

1. Verifying the new artifact.
2. Comparing the **permission diff**.
3. Assessing impact and data that may leave the system.
4. Review/approval when privileges expand.
5. Limited rollout, monitoring, and rollback availability.
6. Recording who approved the scope change.

## 19. Integrations: Do Not Treat a Vendor Endpoint as "Trusted" Just Because It Has a Token

Integrations can send and receive data, create webhooks, sync metadata, or trigger workflows. An integration from a valid source with **overly broad OAuth scopes** can still harm the system.

### Dimensions to Verify

| Dimension | Specific Questions |
| --- | --- |
| **Provider identity** | Which tenant/host and application are we connecting to? |
| **Authentication** | OAuth, mTLS, workload identity, or API key? How are rotation/revocation handled? |
| **Authorization scope** | Read/write permissions on which repositories, services, secrets, projects? |
| **Data flow** | Which data leaves the IDP; is there sensitive PII/metadata? |
| **Inbound webhooks** | Signatures, timestamps/nonces, replay protection, and sender authorization? |
| **Callbacks/outbound** | Could SSRF or exfiltration occur via user-supplied URLs? |
| **Tenant isolation** | Filter strictly by organization/team/environment to prevent data mixing |
| **Failure behavior** | How far does provider outage impact workflows; how do retries/idempotency work? |
| **Lifecycle** | Token expiry, revocation, vendor offboarding, ownership |
| **Audit** | Who connected, changed scopes, gave consent, or disconnected? |

**Do not let users enter an arbitrary URL and have a high-privilege IDP backend send requests to it.** You may need to block private/internal IP targets per your threat model, use allowlists, and control redirects/DNS rebinding and egress policies. Syntactic URL validation alone is insufficient to mitigate SSRF.

### Scope Example

An integration that only needs to post preview status comments on PRs does not need **admin rights on every repository**. Use a Git App or workload identity scoped strictly to the needed repositories and actions. Production operations require separate boundaries.

## 20. Securing Integration Webhooks and Callbacks

Webhooks create a trust path from external systems into the IDP or vice versa. If the backend accepts an "approved" event merely because the payload contains `status: approved`, an adversary can trigger unapproved production workflows.

### Recommended Controls

1. **Source authentication:** signatures/HMAC or mTLS per the provider contract.
2. **Scope correctness:** the event belongs to the tenant/repo/service linked to the integration.
3. **Replay protection:** timestamp/nonce/event ID, appropriate time window.
4. **Idempotency:** duplicate deliveries do not execute duplicate actions.
5. **Internal authorization:** authenticated webhooks must still pass policy before acting.
6. **Payload validation:** schema, event type, source, size limits, and encoding.
7. **Out-of-order handling:** older events do not overwrite newer decisions.
8. **Secret rotation:** supports key rollover and safe revocation.
9. **Dead-letter/monitoring:** path to handle failed deliveries.
10. **Audit correlation:** tie webhook event IDs to operation/change request IDs.

### Verification Flow

~~~mermaid
sequenceDiagram
    participant Vendor as External Provider
    participant Gateway as Webhook Gateway
    participant Policy as Identity / Policy
    participant WF as IDP Workflow
    Vendor->>Gateway: Signed event + eventId
    Gateway->>Gateway: Verify signature, freshness, schema
    Gateway->>Policy: Validate tenant, action, actor and scope
    Policy-->>Gateway: Allowed / denied / review
    Gateway->>WF: Enqueue idempotent action if permitted
    WF-->>Gateway: operationId
    Gateway-->>Vendor: Acknowledge according to webhook contract
~~~

This example does not represent a specific webhook provider. For providers that do not support event signing, consider gateways, IP policies, or equivalent trust mechanisms according to risk level; **do not assume self-declared headers are proof**.

## 21. Intake Flow: Keep Unverified Artifacts Out of Execution Environments

A trusted source management process should separate **propose → verify → assess → publish → consume**.

### Proposal Stage

- Requester states **benefits and capabilities**.
- Declares source ID, publisher, owner, artifact type, and scope.
- Identifies required permissions, data access, environments, and lifecycle.
- Collects documentation, license, support contact, and update plan.
- Assigns risk tier to choose proportional review.

### Verification Stage

- Resolve immutable digest.
- Verify signature and publisher identity.
- Check provenance/attestation and source/build workflow against policy.
- Fetch/check SBOM or dependency evidence where required.
- Scan code/permissions/config or run tests per component type.
- Assess egress, secret, API scope, hook, and side-effect risks.
- Record PASS/BLOCK/REVIEW/UNKNOWN with reasons.

### Publication Stage

- Register the **exact digest/version** in the approved catalog.
- Attach owner, review date, policy, environments, docs, changelog, and support path.
- Restrict who can edit trust metadata or promote releases.
- Enable runtime enforcement at installation and execution points.
- Audit actor, artifact, evidence, and decision.

### Operations Stage

- Monitor vulnerabilities/revocations/permission changes.
- Update templates/plugins/integrations via controlled process.
- Maintain emergency disable when a source is compromised.
- Identify downstream consumers needing action when a release is revoked.

**Do not scan only upon initial catalog onboarding.** Trust is a stateful lifecycle and can be revoked.

## 22. Trust State Model for Sources and Versions

A source or release should have well-defined states.

| State | Meaning | Consumability |
| --- | --- | --- |
| `PROPOSED` | Proposed but unverified | Must not be installed directly into privileged environments |
| `VERIFYING` | Evidence and policy checks in progress | Pending; not considered approved |
| `APPROVED` | Meets conditions for a specific scope | Consumable **with appropriate revalidation** |
| `RESTRICTED` | Allowed only in dev/preview or requires review | Does not auto-expand to production |
| `DEPRECATED` | Transitional support remains; discouraged for new use | Allowed per policy, with migration |
| `SUSPENDED` | Paused due to suspicion/incident or missing evidence | Blocks new installs/upgrades per policy |
| `REVOKED` | Source/release no longer trusted | Blocks new usage; handle running instances per incident policy |

**An APPROVED source does not mean every version is APPROVED.** Trust decisions can exist at both **source level** and **artifact release level**, paired with context (capability, actor, environment).

### Audited Transitions

~~~mermaid
stateDiagram-v2
    [*] --> PROPOSED
    PROPOSED --> VERIFYING
    VERIFYING --> APPROVED: evidence + review pass
    VERIFYING --> RESTRICTED: limited scope
    VERIFYING --> REJECTED: policy fail
    APPROVED --> DEPRECATED: replacement available
    APPROVED --> SUSPENDED: new risk / missing evidence
    RESTRICTED --> APPROVED: additional review
    SUSPENDED --> APPROVED: remediation + re-verification
    SUSPENDED --> REVOKED: confirmed compromise
    DEPRECATED --> REVOKED: unsafe / support ended
    REVOKED --> [*]
    REJECTED --> [*]
~~~

This is an illustrative state machine. In urgent incidents, transitions can go directly from APPROVED to REVOKED under an authorized emergency process.

## 23. Enforceable Trust Policies: Context-Aware Checks, Not Just Name Lists

A rule such as `allowedRepositories: ["platform/*"]` is usually too broad. Policy needs to bind publisher identity, artifact, provenance, permissions, and environment.

### Hypothetical Policy Example

~~~yaml
apiVersion: idp.example.internal/v1
kind: SupplyChainTrustPolicy
metadata:
  name: production-plugin-admission
spec:
  match:
    artifactKinds: [backend-plugin]
    environments: [production]
  require:
    immutableDigest: true
    signature:
      issuers:
        - https://issuer.example.internal
      subjects:
        - repo:platform/idp-plugins:workflow:release
    provenance:
      allowedSourceRepositories:
        - https://git.example.internal/platform/idp-plugins
      allowedBuildWorkflows:
        - .ci/release-plugin
      subjectMatchesArtifactDigest: true
    sbom: true
    dependencyAssessment: true
    permissionReview: true
    isolatedRuntime: true
  deny:
    runtimePermissions:
      - secrets.read-all
      - iam.admin-global
    networkEgress:
      - "*"
  onVerificationError: block
  onUnknownEvidence: require-security-review
~~~

**This is a hypothetical DSL used to illustrate concepts**, not runnable configuration for Kubernetes, OPA, or Sigstore. The wildcard in the deny list likewise illustrates "reject unrestricted egress"; replace it with real rules that have clear semantics.

### Layered Verification Checks

1. **Identity trust:** publisher allowed for this artifact kind/scope.
2. **Artifact integrity:** bytes match the verified digest.
3. **Build trust:** provenance from an allowed pipeline/builder.
4. **Content risk:** dependencies/hooks/permissions are acceptable.
5. **Runtime policy:** isolation, egress, secrets, resource limits.
6. **Context decision:** actor/team/environment, valid approvals and exceptions.
7. **Lifecycle:** digest not revoked/suspended, version not blocked.

Do not turn a `trusted=true` boolean into a replacement for the entire chain. Record **reason codes** so the UI can explain precisely why something was denied.

## 24. Verification Pipeline: Same Artifact, Same Decision Across All Channels

If the portal blocks an unsigned plugin while the CLI or GitOps reconciler still fetches and runs it, the trust policy has no value.

### Verification Logic Pseudocode

~~~text
function evaluateArtifact(request, actor, targetEnvironment):
    source = trustedSourceRegistry.lookup(request.sourceId)
    assert source is not null
    assert source.status allows request.artifactKind and targetEnvironment

    artifact = registry.resolveToImmutableDigest(request.reference)
    bytes = registry.fetchByDigest(artifact.digest)
    assert sha256(bytes) == artifact.digest

    signature = verifier.verifySignature(
        artifactDigest = artifact.digest,
        requiredPublisherIdentity = source.publisherPolicy
    )
    assert signature.valid

    provenance = verifier.verifyProvenance(
        artifactDigest = artifact.digest,
        allowedSource = source.allowedRepository,
        allowedBuilder = source.allowedBuildWorkflow
    )
    assert provenance.valid

    assessment = inspectDependenciesAndPermissions(
        artifactDigest = artifact.digest,
        runtimeContext = request.context
    )

    decision = policy.evaluate(
        actor,
        targetEnvironment,
        artifact.digest,
        signature,
        provenance,
        assessment,
        source.status
    )

    recordAudit(decision, evidenceReferences)
    return decision
~~~

This is **pseudocode**, not production code. Digest parsing must handle real algorithms/formats and registry semantics, signature/provenance verification must go through trusted libraries, and **actual bytes must be verified** immediately before execution. If a data source is untrusted, never force `valid=true` just to keep the workflow moving.

### When Must Re-Verification Happen?

- When resolving a version tag to a digest.
- Before installing/running a plugin or template hook.
- When upgrading or changing permission scopes.
- When promoting across environments (dev → production).
- When policies/trust roots/revocation lists change.
- When resuming a long operation after approval or when cached evidence expires.

**Re-downloading the artifact every time is not mandatory if a secure content-addressed cache exists**, but freshness of the **trust decision** and revocations must still be controlled. A digest confirms content; an approval may no longer be valid after an incident.

## 25. APIs and Operations Tracking Component Installation

An API-first IDP should have official endpoints for proposing, checking, approving, installing, and revoking components, without simulating portal clicks.

### Verification Request Example

~~~http
POST /v1/supply-chain/assessments
Authorization: Bearer <workload-token>
Content-Type: application/json

{
  "artifactKind": "backend-plugin",
  "sourceId": "corp-idp-plugins",
  "reference": "registry.example.internal/plugins/observability-linker@sha256:example",
  "target": {
    "environment": "production",
    "platformInstance": "idp-primary"
  }
}
~~~

### Hypothetical Response

~~~json
{
  "assessmentId": "assessment-5521",
  "state": "REQUIRES_REVIEW",
  "artifact": {
    "id": "observability-linker",
    "version": "1.4.0",
    "digest": "sha256:illustrative"
  },
  "checks": [
    {"code": "PUBLISHER_IDENTITY_VERIFIED", "status": "PASS"},
    {"code": "PROVENANCE_VERIFIED", "status": "PASS"},
    {"code": "NEW_PERMISSION_SCOPE", "status": "REVIEW"}
  ],
  "permissionsDelta": ["operations.write"],
  "nextAction": "REQUEST_SECURITY_REVIEW",
  "links": {
    "details": "/assessments/assessment-5521",
    "policy": "/docs/policies/plugin-trust"
  }
}
~~~

Endpoints, statuses, and digests are **illustrative data**. In a real API, digests must be valid strings and assessment IDs must link to tamper-evident evidence.

### Outcomes Must Be Distinguished

| Status | Meaning |
| --- | --- |
| `RECEIVED` | Assessment request received, no trust decision yet |
| `VERIFYING` | Fetching evidence/checking policy |
| `APPROVED` | Allowed to install under scope/conditions |
| `REQUIRES_REVIEW` | Cannot install until a reviewer decides |
| `BLOCKED` | Policy not satisfied; includes reason codes |
| `INSTALLED` | Version deployed; not yet assumed healthy |
| `ACTIVE/HEALTHY` | Runtime plugin/integration operating per criteria |
| `SUSPENDED/REVOKED` | No longer permitted per policy |

An API returning `202 Accepted` for an assessment does not mean the plugin is installed; an operation `SUCCEEDED` for "create plugin installation PR" does not mean the plugin is running healthily. You need **operation IDs, phases, and a completion contract**.

## 26. Portal UX: Show Source, Permissions, and Evidence Without Creating a False Sense of Security

A trustworthy catalog item should explain **who owns it, which artifact it is, what permissions it needs, and where it is allowed**.

### What a Template/Plugin Card Should Show

- Capability name and purpose.
- Owner/maintainer and support path.
- Source/publisher identity verified against policy.
- Selected version **and digest**, noting mutable channels.
- Allowed environments: dev, staging, production.
- Release date, review date, deprecation/suspension.
- Required permissions and data accessed.
- Changelog, SBOM/provenance details, or evidence links when authorized.
- Warnings on dependency/permission changes compared to the currently installed version.
- Clear actions: **Use approved version**, **Request review**, or **Blocked**.

There is no need to force every developer to read raw in-toto formats. The UI can summarize:

> **Approved for staging use.** Version 2.1.3 has been verified from an approved release pipeline. The plugin requests read access to the catalog and creation of observability links. Production requires additional review due to a new network scope.

### Clear Messaging for Trust States

| State | Answer for the Developer |
| --- | --- |
| Verified and approved | Allowed **within the specified scope**, not a guarantee of zero bugs |
| Review required | Can submit a request, **not yet installed** |
| Unverified publisher | Publisher identity not verified; will not execute |
| Digest mismatch | Content does not match the evaluated version; blocked |
| Deprecated | Version remains supported for transition per policy, with upgrade guidance |
| Suspended/revoked | Version no longer trusted; see replacement/incident guidance |

**Avoid green "100% secure" badges.** Trust is a decision grounded in evidence and policy at that point in time, not an absolute security certification.

## 27. Least Privilege at Runtime: Trust Does Not Replace Runtime Security

After verifying a package, the template/plugin must still run with **minimum privileges**.

### Suggested Runtime Controls

| Component | Controls |
| --- | --- |
| Scaffolder runner | Short-lived identity, temporary filesystem, network egress policy, resource limits |
| Template hooks | Supported action allowlist, structured parameters, no shell interpolation |
| Backend plugin | Runtime isolation, scoped tokens, per-plugin authorization |
| Frontend plugin | CSP/origin policy, avoid exposing session/tokens, boundary from core portal |
| Cloud provisioner | Capability/target-scoped permissions, API policy enforcement, no shared admin token |
| Integration connector | Per-tenant/service tokens, explicit scopes, rotation, rate limiting |
| Webhook gateway | Signature verification, replay protection, audit, queuing |
| Build runner | Ephemeral identity, controlled materials, provenance and output signing |

### Do Not Hand Out Secrets Because "The Plugin Is Approved"

A validly signed plugin may need to generate a report; that does not mean it should read database credentials. Provide **capability APIs or narrow-scoped tokens** instead of raw secret reads. Audit who/what received permissions, expiration, and revocation paths.

### Supply Chain + Runtime Defense-in-Depth

These two layers serve different goals: **supply chain verification** reduces the chance of untrusted code entering the system; **runtime isolation/least privilege** limits the blast radius if trusted code still has flaws, gets compromised, or is abused.

## 28. Updates, Deprecation, Rollback, and Trust Revocation

Trusted sources need an operational lifecycle just like production software: **publish, review, roll out, detect risk, deprecate, and recover**.

### Update Rules

1. New releases must have their own digest, signature, and provenance.
2. Do not auto-grant new permissions on plugin updates; **permission diffs** require policy review.
3. Check compatibility across plugin/IDP API, template/capability version, and integration provider.
4. Use canary/batched rollouts with behavioral observability.
5. Track installed versions by digest, not just display version.
6. Maintain a rollback path **to a version still permitted by trust policy**.
7. If an older version is revoked, rolling back to it **is not a safe option**.
8. For templates, updating the template does not automatically fix previously generated services; a migration plan is needed.
9. For integrations, token/scope changes and revocations can affect running workflows.
10. Audit who approved the upgrade and when it took effect.

### Revocation Workflow Example

~~~mermaid
flowchart TD
    Detect["Detect suspected compromised publisher/release"] --> Scope["Identify digests, versions, permissions, consumers"]
    Scope --> Suspend["SUSPEND source/release + block new installs"]
    Suspend --> Contain["Disable runtime / revoke tokens as needed"]
    Contain --> Assess["Assess downstream repos, services, integrations"]
    Assess --> Remediate["Rotate credentials, replace artifact, patch/migrate"]
    Remediate --> Verify["Re-scan, re-attest, re-approve trusted version"]
    Verify --> Resume["Safe rollout and monitoring"]
    Scope --> Audit["Preserve evidence and incident timeline"]
~~~

**Actual revocation capability depends on side effects:** disabling a plugin does not erase data already exfiltrated; revoking a template does not revert already-generated repositories. When secret exposure is suspected, rotate secrets and evaluate actions/permissions that already occurred.

## 29. Trust Roots, Rotation, and Verifier Outages

Trusted source policies depend on **trust roots**: CA/certificate chains, public signing keys, issuer configurations, registry roots, identity policies, or transparency/evidence services.

### Design Considerations

- Who is authorized to **add, change, or revoke trust roots**?
- Is root material versioned and tightly access-controlled?
- Is there a rotation path that avoids disrupting all deployments?
- When an old signer is revoked, are previously signed releases still trusted, based on what timestamp evidence?
- Can the verifier tolerate outages or expired caches?
- Does offline verification have up-to-date trust roots and required evidence?
- Are decisions logged sufficiently for post-policy-change investigation?
- Are signature/attestation acceptance windows defined in policy?

### Fail Closed vs. Fail Open?

No single answer fits every situation. However, **installing new privileged plugins, running production template hooks, or granting high-privilege integration scopes** should block when mandatory evidence cannot be verified. For read-only status views of already-running components, the platform can still let users **view status** even if the verifier is temporarily unavailable.

| Situation | Recommended Safe Behavior |
| --- | --- |
| Verifier down when installing a new production plugin | Do not install; return `TRUST_VERIFICATION_UNAVAILABLE` |
| Evidence cache still valid per policy | Usable if contract allows and revocation freshness is met |
| Signature does not match digest | Block; disallow click-through bypass |
| Publisher revoked | Block new releases, assess installed runtime instances |
| Static dev template, missing evidence | Allow submitting a review/sandbox assessment request; do not auto-trust |
| Active runtime during a new trust incident | Follow incident policy: isolate, disable, assess impact |

**Do not turn every verification error into "permanently untrusted."** Distinguish `DENIED` (confirmed violation) from `UNKNOWN/UNAVAILABLE` (insufficient evidence), with fail-safe behavior proportional to risk.

## 30. CI/CD and GitOps Must Enforce the Same Trust Policy

The portal is not the only way to consume templates/plugins. Developers can use the CLI, run CI from manifests, or open PRs altering integration configs. If each channel uses different rules, adversaries will pick the weakest path.

### Enforcement Points

| Point | Required Controls |
| --- | --- |
| Repository/PR check | Source/publisher config, digest pinning, schema, permission diff |
| Artifact publish pipeline | Build identity, signing, attestations, SBOM, and review evidence |
| Registry admission | Namespace ownership, immutable release rules |
| IDP API | Authorization + artifact trust + context policy |
| Scaffolder/task runner | Re-verify pinned digest and permissions at execution time |
| GitOps reconciler/admission | Block artifacts/images/configs failing policy |
| Plugin runtime | Isolation, least privilege, audit, and runtime deny |
| Integration gateway | Scopes, endpoint identity, signed webhooks |
| Update controller | Upgrade only to approved and still-trusted releases |

### Actionable PR Check Example

~~~text
Check: idp-supply-chain / BLOCKED
Artifact: plugin/observability-linker 1.4.0
Digest: sha256:<illustrative>
Environment: production

Publisher identity: PASS
Build provenance: PASS
Permission diff: REVIEW REQUIRED
New permission: operations.write
New network egress: external-telemetry.example.org

Next:
- Review why write access is required.
- Reduce requested permissions or open security review.
- No plugin has been installed.
~~~

Do not return a generic "policy check failed" line. A good check tells developers **which evidence passed, what was blocked, and the valid next actions**.

## 31. Audit and Lineage: Knowing Who Uses Which Version

If a release is confirmed malicious, the platform must locate **every consumption point**. Without inventory/lineage, a Disable button in the catalog only blocks new installs while missing already-running instances.

### Relationships to Persist

- **Source → Publisher → Release → Digest → Evidence**.
- **Release → Installed plugin instances/environments**.
- **Template digest → Generated repositories/services**.
- **Integration config version → Connected tenants/scopes/tokens**.
- **Operation → Actor/approval/policy decision → Resource effects**.
- **Release → Dependencies/SBOM → Vulnerability/advisory findings**.
- **Revocation → Affected consumers → Remediation state**.

### Illustrative Audit Record

~~~json
{
  "event": "idp.supply_chain.artifact_admitted",
  "assessmentId": "assessment-5521",
  "actorType": "workload",
  "artifactKind": "service-template",
  "artifactId": "service-node-standard",
  "artifactVersion": "2.1.3",
  "artifactDigest": "sha256:illustrative",
  "sourceId": "corp-platform-templates",
  "policyVersion": "trust-policy-7",
  "decision": "APPROVED",
  "scope": {
    "environment": "staging",
    "team": "team-commerce"
  },
  "operationId": "op-5012"
}
~~~

Numbers are hypothetical. Real audits must attach **verification evidence**, provenance/certificate references, reliable timestamps, and policy versions; avoid storing tokens, private keys, or sensitive payloads beyond necessity.

**Audits are not only for investigations:** lineage also supports deprecation, migration, ownership, and accurate notifications to affected teams.

## 32. Case Study A: Valid Template Whose Hook Fetches an External Script

A `service-python-standard` template published by the platform team has a reviewed source repository and a properly signed artifact. In an update, a maintainer adds a hook:

~~~yaml
# Example illustrating risky behavior, not actual scaffolder syntax
steps:
  - id: initialize-repository
    action: run-command
    input:
      command: "fetch-and-execute remote setup script"
      source: "https://unreviewed.example.org/setup.sh"
~~~

### Analysis

- **Publisher** may be valid; signature may PASS.
- **Hook content** introduces a new runtime dependency, **not pinned to a digest** and outside the template's build provenance.
- **Runner** may hold repo-creation or CI-modification tokens, enlarging the blast radius.
- **Having reviewed the template source** does not mean the external URL's script was reviewed.
- **Do not** assume HTTPS URLs guarantee safe content; TLS only secures the transport layer.

### Remediation Design

1. Block "fetch and execute" actions outside allow policy.
2. If the task truly requires a script, distribute it as an internal artifact **with digest, signature, and provenance**.
3. Run hooks in an isolated runner with minimal permissions and restricted egress.
4. Describe hook side effects in the plan before the developer creates the service.
5. Test scaffolding on sample inputs, verifying outputs and dependencies.
6. Review new releases if permissions/egress change.
7. Record the executed template digest in the new service's lineage.

**Question:** if the hook is built from a signed package, yet that package automatically pulls `latest` dependencies, what risks remain? Think about transitive dependencies and runtime content resolution points.

## 33. Case Study B: Look-Alike Plugin Requesting Broad Permissions

A developer wants to install a log-viewing plugin. Searching the catalog returns two entries:

| Attribute | Plugin A | Plugin B |
| --- | --- | --- |
| Name | `observability-linker` | `observabiIity-linker` (look-alike character) |
| Publisher | `corp-observability-team` | `community-helper` |
| Source | Approved internal registry | Public package registry |
| Permissions | Catalog read + create links | Catalog write + secrets read + unrestricted egress |
| Evidence | Valid digest/signature/provenance for scope | Has package signature, but publisher not in trust policy |
| Runtime | Isolated backend | Unreviewed same-process extension |

### Observations

Plugin B may **have a valid signature** yet have no authorization to be installed in the IDP. A look-alike name and a signature from a different publisher are not proof of being the same component.

### Expected Outcomes

- Catalog uses **canonical plugin ID + publisher identity**, not merely display name.
- Search results display source and trust status per scope.
- Backend blocks B while unreviewed/unapproved, even if the user calls the API directly.
- Permission diff must be clear prior to installation.
- If the user has a legitimate need, submit an evaluation request and scoped sandbox test.
- Plugin is installed with scoped permissions; does not inherit admin tokens.
- Audit records who decided, package digest, and version.

**Question:** if Plugin A releases a new version requesting `secrets.read`, is having the same publisher sufficient to auto-approve? Why or why not?

## 34. Case Study C: Integration Receiving a Forged Webhook

A Git provider integration is configured to record production approvals. The platform team receives a webhook with the payload:

~~~json
{
  "eventType": "pull_request.review",
  "repository": "team-commerce/orders-api",
  "pullRequest": 42,
  "decision": "APPROVED",
  "actor": "release-owner"
}
~~~

If the IDP trusts this payload simply because it contains the right actor name, a forged request can bypass review in the workflow.

### Correct Design

1. Verify webhook signature and binding to the connected installation/tenant.
2. Check event ID, timestamp/replay protection per the provider contract.
3. Confirm repository, PR, commit/revision, and reviewer authorization against policy.
4. If approval pertains to a specific manifest/plan, verify the approved **version/hash**.
5. Re-check permissions and policy/quotas before applying when needed.
6. Enqueue an idempotent operation so webhook retries do not trigger duplicate actions.
7. Audit the decision and link the PR/operation.
8. When unverifiable, keep `WAITING_APPROVAL` or `UNKNOWN` per contract; **do not transition to APPROVED**.

Even a validly signed webhook could come from a **different installation** or describe a PR that no longer matches what is about to be deployed. Source verification is only the first prerequisite, not full authorization.

## 35. Supply Chain Security Test Matrix

| Test Case | Expected Result |
| --- | --- |
| Artifact with matching digest, publisher/provenance in scope | Assessment may PASS after policy/content checks |
| Artifact signed by an unknown signer | BLOCKED, reporting identity error code |
| Approved source, but tag changed digest | Regenerate plan/verification; do not run unreviewed bytes |
| Attestation subject mismatches artifact digest | BLOCKED; do not reuse evidence from another build |
| SBOM missing when required by production policy | BLOCKED/REVIEW per policy; do not treat as passed |
| Template contains hook fetching unpinned script | Block or require approved source/execution restrictions |
| Template input contains special characters | Does not lead to shell command injection |
| Plugin requests new permissions in update | Permission diff and approval when required |
| Properly signed plugin requesting `iam.admin-global` | Not auto-granted; blocked by rule |
| Plugin runtime attempts out-of-scope secret read | Runtime authorization denies and audits |
| Integration supplied forbidden internal callback URL | SSRF path blocked per policy |
| Webhook lacks valid signature | No privileged operation created |
| Duplicate or out-of-order webhook delivery | Does not apply twice or overwrite newer state |
| Source/release revoked | Blocks new installs; running instances inventory assessed |
| Verifier temporarily down on production plugin install | Does not fail open; user gets retry/review path |
| CI calls API directly | Same trust policy as portal |
| PR trust check PASS, artifact changed before run | Runner re-verifies exact digest or blocks |
| Plugin uninstalled, token remains | Uninstall/offboarding revokes tokens and permissions |
| Source removed from catalog | Install/lineage/audit history remains traceable within retention |
| Rollback to a revoked version | Denied under current policy |
| Key/certificate rotation | Trust root update path tested without unintended disruption |
| User lacks permission to view detailed evidence | UI shows appropriate explanation without leaking source/private metadata |
| Template used to create production service | Lineage records template/version/digest on the service |
| Signed plugin has critical dependency vulnerability | Signature does not bypass dependency/risk policy |
| Integration token revoked | Connection enters clear state, does not silently use stale credential |

### Given–When–Then

**Given** a template with a trusted publisher whose **artifact digest differs** from the reviewed digest, **when** a developer creates a service, **then** the backend blocks hook execution, reports a mismatch code, and requires re-verification before proceeding.

**Given** a backend plugin requesting additional secret read permissions in a new version, **when** the platform team clicks Upgrade, **then** the portal displays the permission delta and the backend upgrades only after the appropriate policy/review decision.

**Given** an approval webhook delivered a second time with the same event ID, **when** the gateway processes it, **then** the workflow creates no duplicate apply operation and history records/deduplicates per policy.

**Given** a signer is revoked after a plugin was installed, **when** the system syncs trust policy, **then** the IDP blocks new deployments and triggers an inventory/containment workflow for installed instances according to impact, without silently claiming everything is fixed.

**Given** both CLI and portal request using an unverified artifact, **when** submitted to the Platform API, **then** both receive the same backend decision and error code, with no guardrail bypass.

## 36. Measuring Effectiveness Without Sacrificing Developer Experience

If trust policies are too vague or every request awaits manual review, developers may abandon the IDP and deploy outside the platform. Measure both **protection effectiveness** and **experience friction**.

| Metric | How to Measure | Question Answered |
| --- | --- | --- |
| **Verified consumption rate** | % of installs/executions with policy-compliant evidence | Are there bypass paths? |
| **Unpinned artifact rate** | % of artifacts still using mutable tags/branches | Is there risk of checking one version and running another? |
| **Provenance coverage** | % of releases with provenance bound to the exact digest | Are builds traceable? |
| **SBOM/dependency coverage** | % of required artifact kinds with inventory | Do we know what is inside? |
| **Permission escalation review** | % of privilege-expanding updates reviewed | Are scope changes passing guardrails? |
| **Time to trustworthy availability** | From release proposal to scope approval | Is the process efficient? |
| **False block / appeal rate** | Incorrect blocks or overly rigid policies | Is it disrupting journeys? |
| **Unsafe admission incidents** | Uses of insufficient-evidence or revoked artifacts | Are there enforcement gaps? |
| **Revocation propagation time** | From detection to blocking new installs and inventory check | Can we contain incidents in time? |
| **Affected consumer coverage** | % of service/plugin instances located upon revocation | Is lineage complete? |
| **Template-generated risk density** | Policy/dependency issues in generated repos by version | Are golden paths spreading issues? |
| **Developer recovery time** | Time for users to resolve trust blocks using valid guidance | Does UX provide actionable next steps? |
| **Bypass attempts** | Attempts to bypass via CLI/API/Git | Are enforcement points inconsistent? |

Do not use "more blocks equals safer." High block counts may reflect **missing documentation, unclear policies, or catalog items offering unusable options**. Categorize by reason, severity, environment, and capability.

### Illustrative Telemetry Event

~~~json
{
  "event": "idp.supply_chain.assessment.completed",
  "artifactKind": "service-template",
  "artifactId": "service-node-standard",
  "environment": "staging",
  "policyVersion": "trust-policy-7",
  "decision": "APPROVED",
  "checks": ["PUBLISHER", "DIGEST", "PROVENANCE", "PERMISSIONS"],
  "sourceId": "corp-platform-templates",
  "durationMs": 850
}
~~~

Do not log private keys, access tokens, or sensitive payloads in telemetry. Link events to assessment/operation IDs and store evidence with appropriate retention/authorization.

## 37. Practical Rollout Roadmap for Platform Teams

### Phase 1 — Inventory and Boundary Setting

- List active templates, plugins, integrations, and owners.
- Identify where code runs, packages are fetched, tokens are held, and releases are published.
- Classify risks by privileges and environments.
- Define **canonical artifact IDs**, publisher identities, and trust sources.
- Pick a pilot journey, such as creating a service from a catalog template.

### Phase 2 — Protect Critical Consumption Points

- Pin immutable digests/artifacts.
- Verify publisher identity/signatures at download/execution points.
- Separate the trust registry from catalog metadata.
- Establish review workflows and rules blocking when mandatory evidence is missing.
- Restrict runner permissions and network egress.

### Phase 3 — Provenance, Dependencies, and Lifecycle

- Sign/attest releases from managed-identity pipelines.
- Bind provenance/SBOMs to exact digests.
- Test template outputs, plugin dependencies, and integration scopes.
- Persist lineage from artifacts to generated services/installed instances.
- Establish deprecation, vulnerability response, and revocation workflows.

### Phase 4 — UX and Multi-Channel Consistency

- Portal shows source/owner/version/trust scope/permission diff.
- API/CLI/Git checks use the same backend trust decision.
- Provide error codes and remediation links instead of a generic "not trusted" label.
- Approvals/exceptions have owners, expiration, audit, and re-review.
- Provide inventory pages, assessment history, and support channels.

### Phase 5 — Operations and Incident Drills

- Drill revoking a simulated plugin; locate affected instances.
- Test compromised publishers, tampered digests, verifier outages, and forbidden rollbacks.
- Monitor revocation propagation, false blocks, time to approval, and developer recovery.
- Refine policies based on real risk, without removing checks just to reduce clicks.

**The goal is not to do everything at once**, but to close privileged code-execution paths first, then expand protection across the entire build–publish–consume–operate chain.

## 38. Role Responsibilities and Policy Change Governance

| Stakeholder | Responsibility |
| --- | --- |
| **IDP product owner** | Developer outcomes, experience selecting and using trusted components |
| **Platform security owner** | Trust model, policy tiers, incident/revocation |
| **Source/publisher owner** | Repositories, release pipelines, signing, provenance, dependency updates |
| **Catalog owner** | Metadata, discoverability, versions/statuses, and ownership |
| **Plugin runtime owner** | Isolation, API permissions, lifecycle, monitoring |
| **Integration owner** | Vendor scopes, tokens, webhooks, privacy/data flows |
| **CI/CD/build owner** | Build identities, runner protection, artifact provenance |
| **Service owner/consumer** | Choosing approved versions, tracking migrations and impact |
| **Audit/compliance** | Decision evidence, retention, change controls |
| **On-call/incident response** | Revocation/containment, investigation, and recovery on compromise |

### Trust Policy Changes Are Also Supply-Chain-Sensitive

If a maintainer can unilaterally change a policy from `requireSignature: true` to `false` and immediately publish a plugin, other controls can be neutralized. Policies, trust roots, exceptions, and bypass roles require **review, versioning, auditing, and pipeline protection** as high-tier assets.

A valid exception should have a **narrow scope, expiration, rationale, approver, and removal plan**. There should be no permanent "Allow untrusted" switch in the portal.

## 39. Trusted Source Design Checklist

- [ ] Threat model and risk classification exist for templates, plugins, and integrations by permissions/actions.
- [ ] Source, publisher identity, integrity, provenance, and runtime permissions are distinguished.
- [ ] Registry holds canonical source IDs, owners, locations, publishers, scopes, statuses, and review metadata.
- [ ] Catalog metadata cannot self-grant trust permissions to a package.
- [ ] Artifacts are pinned by digest/immutable reference; `latest` is not trusted after review.
- [ ] Signature verification binds exact artifact digests and permitted publisher identities.
- [ ] Provenance binds exact digests, source commits, and evaluated builders/workflows.
- [ ] Build/signing identities have lifecycles, rotation/revocation, and trust root governance.
- [ ] SBOM/dependency assessments have explicit scope; "has SBOM" is not treated as safe.
- [ ] Templates scan both generated repos/CI/IaC and hooks with side effects.
- [ ] Template inputs are never concatenated directly into shell commands.
- [ ] Remote scripts/dependencies are pinned/verified or blocked per policy.
- [ ] Plugin manifests declare permission scopes, network egress, data access, and runtime isolation.
- [ ] Privilege-expanding plugin updates are not auto-approved solely due to a valid publisher.
- [ ] Integrations have tenant binding, minimal OAuth/API scopes, token rotation, and offboarding.
- [ ] Webhooks/callbacks have authentication, replay/deduplication protection, and policy verification.
- [ ] Runners and plugins do not hold broad admin/secret privileges without justified need.
- [ ] Intake enforces verify/review/publish decisions based on context and exact artifacts.
- [ ] Portal/CLI/API/GitOps share the same backend verifier/policy and execution enforcement.
- [ ] Digests are re-verified at fetch/run time, preventing TOCTOU and tag mutation.
- [ ] Clear behavior exists for verifier outages, missing evidence, revoked keys, or suspended sources.
- [ ] Inventory/lineage maps releases to plugin instances and generated services.
- [ ] Deprecation, revocation, credential rotation, rollback/migration, and incident runbooks exist.
- [ ] Never roll back to a revoked version or conceal downstream side effects.
- [ ] UI shows source/owner/version/scope/permission diffs and block/review reasons.
- [ ] Test cases cover typosquatting, forged signatures, wrong digests, dependency confusion, webhook replay, and SSRF.
- [ ] Audit logs record policy decisions and evidence references without logging tokens/secrets.
- [ ] Policies and trust roots are reviewed/versioned/audited; exceptions have scopes, expiry, and owners.
- [ ] Track trust coverage, unsafe admissions, revocation time, and time to developer outcome.

## 40. Conclusion

An **Internal Developer Platform** seeking to scale self-service cannot rely on vague assumptions that "every template in the catalog is safe" or "a signed plugin is automatically trustworthy." It requires **governed release sources**, **provenance and integrity evidence**, **scoped admission policies**, **least-privilege execution**, and **rapid update/revocation capabilities**.

For **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, golden paths, service templates, plugins, and integrations can impact numerous services, repositories, and production environments. When the platform verifies **who published it, which exact content it is, from which build, where it is allowed to run, and with what permissions**, developers can discover and consume capabilities more confidently without manually vetting every dependency from scratch.

A strong trusted source system **does not obstruct self-service**; it turns security controls into a predictable, explainable, and auditable part of the internal product experience while maintaining feedback, support, and recovery paths when the supply chain changes or encounters incidents.
