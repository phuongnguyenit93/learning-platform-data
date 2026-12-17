# Evaluating Dependencies by Trust

## Learning Objectives

After this lesson, learners can:

- Explain what **trust in a dependency** means and why "popular," "signed," or "no known CVEs" cannot be equated with "safe."
- Classify dependencies by execution location, data access, privileges, origin, and mutability; identify the **trust boundaries** they introduce.
- Gather and evaluate evidence on provenance, artifact integrity, build processes, version management, vulnerability handling, and operational accountability.
- Design mechanisms to accept, constrain, monitor, and replace dependencies following least privilege, secure defaults, defense in depth, and attack-surface reduction.
- Document risk profiles and test scenarios where a dependency is compromised, unavailable, or changes behavior without **violating the system's security invariants**.

**Module Context:** This lesson belongs to the *Dependency trust* chapter of the *Secure Design Principles* module. The module focuses on identifying trust boundaries, reducing attack surface, enforcing least privilege, secure defaults, and fail-secure error handling. Reusing a component can save significant effort, yet every time you introduce one into an application, you make a decision to **delegate authority and accept risk**. This lesson guides evidence-based decision-making commensurate with that component's impact.

## 1. What Is a Dependency and What Does "Trust" Really Mean?

A **dependency** is any component, tool, or service that a feature or software delivery process relies on to function. It can be:

- Direct libraries declared in a manifest, such as a JSON parser or document generator.
- **Transitive** dependencies pulled in by another library, sometimes across many levels.
- Runtimes, frameworks, compilers, underlying operating systems, container base images, or native libraries.
- Build tools, CI/CD actions, deployment plugins, code generators, or artifact signing services.
- External services such as authentication, payment, search, email delivery, mapping, analytics, or AI APIs.
- Dynamically loaded packages, user-installed plugins, browser-embedded SDKs, or CDN scripts.
- Internal services owned by other teams with independent access contracts and change lifecycles.

**Trust is not a permanent binary label of "trusted / untrusted."** In secure design, trust is a **conditional assurance** that a dependency is used for its intended purpose and does not violate security properties within a specific context. That assurance comes from evidence, privilege boundaries, verifiability, and incident response procedures when assumptions fail.

A UI-rendering library operating on public data may carry acceptable risk, whereas the very same library allowed to execute code inside a release-signing pipeline creates a vastly different impact. **Trust must always be tied to assets, privileges, data, execution location, and consequences of misuse.**

### 1.1. Core Questions

For every dependency, answer:

1. **Origin:** Who creates, maintains, publishes, and distributes the artifact? To what extent can that evidence be verified?
2. **Execution:** Where does it run, when, and with what privileges? Does it run scripts during installation or build?
3. **Data:** What data does it see or transmit, including secrets, identifiers, and tenant-scoped data?
4. **Behavior:** What actions can the dependency cause if it is buggy or controlled by an attacker?
5. **Change:** When can its version, configuration, endpoint, ownership, or data-processing terms change?
6. **Detection and response:** How does the organization know when a dependency has an issue, and can it be isolated or replaced?

A meaningful evaluation requires **evidence-backed answers or explicit documentation of what remains unverified**. Assurance must not be inferred solely from brand recognition, repository star counts, or a green checkmark on a dashboard.

### 1.2. Security Vulnerabilities and Trust Level Are Not Equivalent

A library may have a public CVE while the version in use is unaffected on the executed code path or protected by verified mitigations. Conversely, a package with zero known CVEs may still carry injected malware, be published via a compromised maintainer account, contain unauthorized data collection logic, or execute code inside the build pipeline.

| Claim | What Can Be Confirmed | What Is **Not Yet** Proven |
| --- | --- | --- |
| "Package has no CVEs" | No disclosed issues found in current scan data | Absence of malware, dangerous logic, or undiscovered vulnerabilities |
| "Version is pinned" | Avoids silently pulling newer versions outside managed updates | Artifact comes from the right source or lacks malicious behavior |
| "Checksum exists" | Received bytes match the reference checksum value | Trustworthiness of the checksum source and the package itself |
| "Artifact has a valid signature" | Artifact matches a signature from a policy-verified key/identity | Signer was not compromised or source code is safe |
| "SBOM exists" | A component list exists within the SBOM's scope and quality | Every component is safe or no dependencies were missed |
| "Service holds security certifications" | Certain controls/processes were assessed within a specific scope | Service cannot fail or fits every usage pattern |

## 2. Viewing Dependencies Through Trust Boundaries

### 2.1. Dependency Flow Diagram

Consider an order-management SaaS using a CSV export library, an email service, a build-time dependency, and a storage provider:

```mermaid
flowchart LR
    D["Developer"] --> R["Source repository"]
    P["Public package registry"] --> B["CI build"]
    R --> B
    A["CI action / build plugin"] --> B
    B -->|Controlled artifact| C["Application runtime"]
    U["User"] --> G["API Gateway"]
    G --> C
    C --> L["CSV library"]
    C --> S["Email SaaS"]
    C --> O[("Object storage")]
    C --> T["Telemetry collector"]
```

There are at least these boundaries:

- **Public registry → CI:** externally controlled content enters the build environment; install scripts or build tools can read credentials/secrets if granted access.
- **Source/CI → deployable artifact:** build outputs must be bound to the approved source, version, and workflow.
- **Runtime → library:** an in-process library can exercise the application's privileges unless isolated.
- **Runtime → external SaaS:** data and API invocation leave direct control.
- **App → telemetry/storage:** data from dependencies may enter logs or separate stores; access to those sinks must also be controlled.

A small library by line count does not imply low risk. If executed under CI privileges holding release-signing keys, it can have far greater impact than a SaaS system constrained to a narrow API.

### 2.2. Trust Boundaries and Security Invariants

Before evaluating individual components, define **what must always remain true**:

- **INV-AUTH:** Every sensitive operation must be authenticated and authorized at the point of execution, regardless of which dependencies are involved.
- **INV-TENANT:** Tenant A's data must never be returned, processed, or shared with tenant B outside authorized scope.
- **INV-SECRET:** Tokens, keys, and credentials must not be exposed to unauthorized dependencies or telemetry channels.
- **INV-BUILD:** Production artifacts must originate from an approved build/release flow with clear provenance and permissions.
- **INV-FAIL:** When a security-decision dependency fails or returns untrusted results, the system must not default to `allow`.
- **INV-AUDIT:** High-impact actions must produce appropriate evidence with integrity and access controls.

A trust assessment must identify which invariants a dependency can affect. If a component is replaced, those invariants **must not change merely because a new vendor has a different API**.

## 3. A Multi-Dimensional Trust Evaluation Model

An assessment must distinguish **provider capability**, **artifact evidence**, **granted privileges**, and **risk controls within the consuming system**.

| Dimension | Core Question | Useful Evidence | Limitations to Understand |
| --- | --- | --- | --- |
| **Origin and maintainers** | Who can merge, publish, and change package ownership? | Maintainer docs, review/release processes, ownership, transfer history | Stable history does not guarantee accounts will not be compromised |
| **Artifact provenance** | Where and by what process was this binary/package built? | Release attestations, source commit → build → digest links, signatures | Provenance is only valuable if identity and evidence chains are verified |
| **Integrity** | Could downloaded content have changed unexpectedly? | Digests, signatures, controlled registries, artifact immutability | Checksums do not prove code is benign |
| **Vulnerability & change management** | Are there update policies, advisories, incident handling, and patches? | Release cadence, disclosure policy, response history, VEX where available | Release speed or CVE count alone is inconclusive |
| **Privileges & execution surface** | What data can it read/write, networks contact, commands run, or privileges hold? | Permission manifests, sandbox configs, IAM, network policies, tests | A misconfigured sandbox can negate restrictions |
| **Data and operations** | Where does data go, how long is it retained, who can read it? | Data flows, API contracts, processing policies, retention configs, log exports | Vendor documentation does not replace checking actual configuration |
| **Resilience** | If the service fails or compromise is suspected, what does the system do? | Timeouts, fallbacks, exit plans, runbooks, drills | Backups/fallbacks can introduce control bypasses |
| **Detectability** | Can abnormal changes in version, privileges, or behavior be detected? | Inventory, SBOM, dependency diffs, audits, metrics, alerts | Absence of alerts does not prove absence of incidents |

A single team does not necessarily own all evidence. Engineering knows code paths; platform/SRE knows build, runtime, and resilience; security knows the threat model; data owners know data scope. Risk acceptance decisions require an explicit owner.

### 3.1. Evaluating by Actual Role

The same package name may yield two different conclusions:

- **Running in frontend on public pages:** focus on browser data, DOM, cookies, external resource loads, and script sources.
- **Running in backend processing records:** focus on access to user data, filesystem, environment variables, outbound network, and internal APIs.
- **Running in CI with release privileges:** focus on build secrets, artifact sources, registry tokens, and repository write permissions.
- **Running in an isolated test environment:** blast radius may be lower if no production data or real secrets are present.

Never record "approved package X" without recording **version or version range, execution location, privileges, data scope, and operational assumptions**.

## 4. Building an Inventory from Direct to Transitive Dependencies

You cannot evaluate what the system does not know it depends on. The inventory should cover direct, transitive, runtime, remote services, and tools capable of altering artifacts.

### 4.1. Fields to Manage

| Field | Purpose |
| --- | --- |
| Name, type, version/digest, download source | Precisely identify the evaluated component |
| Direct/transitive, dependency path | Understand why the component is present and what pulls it in |
| Environment and usage phase | Distinguish build, test, runtime, and production |
| Data classification and privileges | Assess impact if the dependency is controlled by an attacker |
| Update mechanism and owner | Know who changes versions, approves updates, and handles incidents |
| Provenance/scan/review evidence | Know verification depth and remaining gaps |
| Affected invariants | Tie assessment to properties that must be protected |
| Replacement/disable plan | Assess ability to mitigate when trust is lost |

Illustrative dependency tree:

```text
order-service
├── csv-exporter@2.4.1          (direct, runtime)
│   └── text-codec@1.3.0       (transitive, runtime)
├── http-client@5.2.0           (direct, runtime)
│   └── redirect-helper@3.0.2  (transitive, runtime)
└── build-plugin@1.8.0          (direct, build)
    └── template-engine@0.9.1  (transitive, build)
```

The names and versions above are **strictly illustrative** and do not represent real packages. A flaw in `template-engine` running during build may take higher priority than an unreachable runtime flaw, if the build holds broad credentials and release permissions.

### 4.2. How SBOMs and Dependency Graphs Help

A **Software Bill of Materials (SBOM)** provides a list of components within a given scope and point in time. It helps:

- Find which products contain an alerted component.
- Reconcile actual versions against lockfiles and deployed artifacts.
- Map disclosed vulnerabilities to relevant dependency paths.
- Distinguish duplicate versions of the same name, transitively pulled components, and decision ownership.

However, an SBOM may omit runtime-downloaded dependencies, CDN plugins, SaaS services, or vendored components. Clearly state the **scope and generation method of the SBOM**, reconcile against images/runtime where appropriate, and update it via the pipeline. An SBOM is not a security certificate.

### 4.3. Determining Whether a Vulnerability Actually Applies

Dependency scanner output is a starting point for analysis, not an automatic conclusion. Check:

1. Does the actual version fall within the affected range per the advisory?
2. Is the component loaded or reached along the relevant code path?
3. Do the exploitation preconditions exist in the active configuration?
4. Are effective mitigations in place with test evidence?
5. If an update is not yet possible, who accepts the residual risk and for how long?

**VEX (Vulnerability Exploitability eXchange)** data can help describe exploitability in product context, yet the basis of the conclusion must still be verified. Never use an unsubstantiated "not affected" label to suppress alerts.

## 5. Verifying Provenance and Artifact Integrity

### 5.1. Chain from Source to Production

A typical release flow:

```mermaid
flowchart LR
    S["Source + review"] --> B["Controlled build"]
    R["Registry dependency"] --> B
    B --> A["Artifact + digest + provenance"]
    A --> V["Policy verification"]
    V --> D["Deploy"]
    D --> M["Runtime inventory/monitor"]
```

Every arrow requires answers: **who is allowed to produce content, who can modify it, who has approval authority, and who verifies before the next step?** If a step fetches `latest` from the Internet after initial artifact checks, deployed integrity may diverge from reviewed integrity.

### 5.2. Pinning, Checksums, and Signatures

- **Version/digest pinning:** reduces unexpected changes; digest pinning identifies exact bytes when the source is controlled. However, a pinned version can still contain vulnerabilities or malware.
- **Lockfile:** records the resolved version graph in ecosystems that support it. Use lockfile-enforcing install modes in CI; avoid letting build steps resolve new versions arbitrarily.
- **Checksum:** detects bytes differing from a reference value; the reference value must come from an **independent or appropriately protected trusted source**. If both hash and artifact are altered together, no assurance is gained.
- **Signatures and provenance:** verify the artifact was signed/built by a policy-authorized identity matching the expected source/recipe. Seeing "signature valid" without checking the signer and policy content is insufficient.
- **Registry mirror/cache:** reduces network reliance and controls download sources, yet requires update rules, artifact immutability, and write permissions; a mirror does not sanitize malicious artifacts.

These methods support **integrity and origin assurance**. They do not verify business logic, the safety of every line of code, or runtime behavior.

### 5.3. Protecting Against Name Confusion and Wrong Sources

Supply-chain risks often emerge when package names can be resolved across multiple registries, when internal namespaces collide with public names, or when developers install a name similar to an intended package.

Designs should:

- Define preferred sources and namespaces for internal packages; prevent tools from arbitrarily falling back to unapproved public sources for the same name.
- Control package manager configuration in CI; avoid ad-hoc "quick installs of unfamiliar packages" outside the process.
- Review changes to dependency names, registry URLs, publishers, install scripts, and lockfiles during code review.
- Restrict publish permissions for internal packages and enforce login/approval controls for high-impact releases.
- Investigate when artifacts share the same version label but have different digests or unexpected publisher changes.

Never use an allowlist based **solely on package name**: the right name with the wrong publisher, digest, or source can still be dangerous.

## 6. Build and CI/CD Dependencies Carry Distinct Trust

### 6.1. Install Scripts and Build Plugins Can Execute Code

Many ecosystems allow packages to execute scripts during installation, build, or code generation. When CI holds access to environment variables, cloud credentials, and release tokens, a compromised script can exfiltrate secrets or tamper with artifacts.

An anti-pattern:

```text
CI job:
  - checkout source
  - install dependencies from Internet
  - execute install/build hooks
  - access production deploy credentials
  - publish artifact
```

If every step shares one highly privileged identity, the boundary between **external content** and **release authority** effectively disappears.

### 6.2. Separating Privileges by Stage

| Stage | Privileges to Grant | Controls to Consider |
| --- | --- | --- |
| Resolve/download | Read-only access to approved registries, no release secrets | Lockfile, download source, digest, quotas, network policy |
| Build/test | Necessary filesystem access, synthetic test data | Sandbox/container, minimal job token, restricted outbound network |
| Verify artifact | Read artifact and build evidence | Verify signature/provenance against identity and policy |
| Sign/publish | Scoped signing/publishing permissions in a protected step | Approvals, short-lived identity, separation of approvers/paths |
| Deploy | Deploy only approved artifacts to a specific environment | Ensure immutable digest, environment controls, and rollback |

Never grant production secrets to a step that downloads and executes untrusted dependencies just for "build convenience." For external CI tooling, pin by immutable identifiers where supported, manage updates, and inspect permissions granted to actions/jobs.

### 6.3. Controlling Reproducible Builds

Build reproducibility can help detect unexpected divergence between expected and actual output, though not every environment produces completely repeatable output. If pursued, manage toolchains, timestamps, download sources, and nondeterminism. A byte-identical reproducible build can still reproduce **the exact same malware** if the original source was compromised.

Reproducibility is **evidence of consistency**, not a replacement for provenance, code review, and privilege controls.

## 7. Constraining Dependency Privileges and Data at Runtime

### 7.1. Libraries Usually Inherit Process Privileges

In many applications, imported libraries can read whatever the process can read: environment variables, files, network sockets, configs, and sometimes request payloads. A package that "only processes CSVs" cannot be prevented from making outbound HTTP calls if the runtime grants network access.

For dependencies carrying notable risk, consider:

- Offloading processing to an isolated service or worker with separate privileges where boundary separation provides real benefit.
- Issuing short-lived, minimal-scope credentials sufficient for a single task; avoid passing all secrets in the environment unnecessarily.
- Restricting egress to approved endpoints; enforce DNS, proxy, and network policies appropriately.
- Passing only **required data** rather than entire request or user objects.
- Bounding CPU, memory, processing time, file sizes, and retry counts to limit damage from buggy or abused dependencies.
- Monitoring anomalous behavior such as out-of-contract network destinations, large data exports, or unexpected configuration changes.

Isolation is not a panacea: a service already permitted to read all customer data can still leak all data within that scope. Minimize data **before** passing it to a dependency.

### 7.2. Should a Dependency Know Tenant and Identity?

In multi-tenant systems, distinguish:

- **Service execution identity:** authenticated via trusted workload identity mechanisms.
- **User identity / tenant context:** derived from verified authentication and authorization.
- **Dependency-emitted metadata:** lacks inherent authority to prove what an actor is permitted to do.
- **Trace/correlation ID:** used for observability and investigation, never as a credential.

A parser receiving CSV strings does not need access tokens or admin roles. A file-processing worker must obtain its data scope from a verified job record/delegation, not merely from an arbitrary `tenant_id` field supplied by a producer.

### 7.3. Plugins and Dynamically Loaded Code

External or user-installed plugins typically carry lower trust than the core application. Design clear boundaries: callable APIs, data read permissions, resource limits, lifetimes, disable switches, and plugin versioning.

If a plugin runs in-process and receives a full-privilege database object, a flaw in the plugin can undermine all controls. For untrusted plugins, sandboxing or out-of-process execution with restricted privileges and data may be appropriate, yet escape paths, resource exhaustion, and cross-domain protocols must be tested.

## 8. External Service Dependencies: Evaluating Both Technical and Operational Aspects

A SaaS API does not appear in a lockfile yet remains a dependency: contract changes, timeouts, leaked credentials, or data-policy changes can impact the product.

### 8.1. Establishing a Trust Contract at Egress

Before integrating an external service, define:

1. **Purpose:** What function does the service need to perform?
2. **Data:** Which fields are sent; does it include personal data, secrets, tenant content, or sensitive records?
3. **Identity:** How does the application authenticate the vendor; how does the vendor authenticate webhooks/callbacks back to the application?
4. **Scope:** Can the vendor forward data to third parties, retain logs, or use data for other purposes?
5. **Operations:** How are timeouts, rate limits, retries, partial failures, and fallbacks handled?
6. **Response:** If credentials leak, the vendor suffers an outage, or terms change, can access be revoked/rerouted while preserving invariants?

If a vendor lacks evidence commensurate with data sensitivity, options include **minimizing data sent, adding protective layers, bringing processing in-house, or rejecting the integration**. Not all dependencies require the same depth of assessment.

### 8.2. API Wrappers as Enforcement Points for Security Invariants

Rather than letting every module call external services directly:

```mermaid
flowchart LR
    A["Business services"] --> W["Controlled adapter"]
    W --> V["External vendor"]
    W --> P["Policy + data minimization"]
    W --> M["Metrics / bounded audit"]
```

An adapter can enforce:

- Domain/endpoint allowlists and appropriate TLS/authentication mechanisms.
- Payloads containing only permitted fields; stripping sensitive data immediately before egress.
- Separate credentials per environment, scope, and tenant where feasible.
- Timeouts, backoff retries, circuit breakers, and idempotency for operations with side effects.
- Normalized error responses, avoiding leaking raw tokens, internal details, or vendor exceptions to clients.
- Auditing data-sharing events per permissions, retention, and purpose.

For example, if an email service fails, the application may enqueue a retry and record an unsent status, yet **must not** automatically route the entire customer list to an unapproved new provider.

### 8.3. Webhooks and Callbacks Are Untrusted Inputs by Default

For vendor webhooks, verify origin and integrity per the agreed protocol, defend against replay using timestamps/nonces/event IDs as appropriate, bound payloads, and verify valid business state server-side. A `payment_status=paid` field in JSON does not itself prove payment occurred.

Do not rely on trace IDs, an `x-vendor-id` header, or DNS/IP alone as webhook authentication when stronger mechanisms are required.

## 9. A Risk-Based Trust Decision Model

Evaluations should not become a star-rating contest. A pragmatic approach combines **mandatory gating conditions** with **evidence confidence and impact level**.

### 9.1. Step 1: Classify Impact if the Dependency Is Compromised

| Impact Level | Reference Indicators | Example |
| --- | --- | --- |
| **Low** | Handles no sensitive data, no write permissions, easily isolated | Text formatter running in a secret-free test environment |
| **Medium** | Affects production functionality with constrained data and privileges | Library processing public content inside a low-privilege service |
| **High** | Reads user data, writes business records, calls multiple services, or heavily impacts availability | Backend SDK holding credentials and access to records |
| **Very High** | Can modify policies, grant permissions, sign releases, deploy to production, or access multi-tenant data broadly | CI action with release/deploy tokens, identity provider, key management system |

This classification is **based on actual privileges and impact**, not package name. A transitive dependency can sit at the highest tier if it runs in a build holding release credentials.

### 9.2. Step 2: Check Non-Negotiable Gating Conditions

A dependency may be blocked immediately regardless of a generally favorable subjective score if:

- Artifact origin cannot be identified or changes uncontrollably in a high-privilege flow.
- It requires broad secrets/privileges violating security invariants without feasible containment.
- It transmits sensitive data beyond permitted scope or defined processing terms.
- No safe handling exists when authorization decisions are unavailable; the design fails open.
- It requires disabling mandatory controls such as signature/authorization checks or policy-mandated auditing.
- Major discovered risks have no remediation path prior to deployment.

These **gating conditions** must be defined by the organization based on function criticality. Never let a high overall score compensate for violating a core invariant.

### 9.3. Step 3: Score Evidence Maturity with Justification

An illustrative 0–2 scale across six criteria may be used:

| Criterion | 0 — Missing / Unverified | 1 — Present but Insufficient | 2 — Verifiable Evidence |
| --- | --- | --- | --- |
| Origin and owner | Unknown publisher/maintainer | Owner exists but changes lack clear control | Origin, owner, and change policy verified |
| Artifact integrity/provenance | Name/version only | Version pinned without origin proof | Digest and provenance/signature checked per policy |
| Vulnerabilities & updates | Unknown versions or no tracking | Manual scans only | Change-triggered scans, triage, and clear patch process |
| Privileges / data minimization | Full access, unrestricted | Some restrictions applied | Least privilege and minimal data enforced and tested |
| Isolation & failure | Failure bypasses controls or crashes system | Untested fallback | Fault injection and blast-radius bounds evidenced |
| Monitoring & exit | No owner or response plan | Monitoring exists without drills | Inventory, alerts, revocation, and tested exit plan |

**The maximum score of 12 is strictly instructional.** Never interpret "10/12 means safe" without impact context and gating conditions. The proper use is to pinpoint **evidence gaps** and prioritize corresponding actions.

Comparing two options using the same data:

- **Dependency A:** widely used library with clear releases, yet insists on exposing all environment variables containing production secrets to its install script. For a release pipeline, this privilege issue may be disqualifying despite popularity.
- **Dependency B:** lesser-known tool running in a dedicated container reading only synthetic data, digest-pinned, and easily replaceable. Its impact may be lower, though origin and updates still require management.

Evaluations are stored alongside **version, usage location, data/privilege scope, evidence, review date, and owner**. Scores only facilitate discussion; the actual decision must record residual risk.

## 10. From Assessment Results to Architectural Decisions

Following evaluation, a dependency may take one of several paths:

| Decision | When Appropriate | Accompanying Requirements |
| --- | --- | --- |
| **Accept with controls** | Evidence suffices for impact level; preserves invariants | Pin/version policy, owner, monitoring, review schedule |
| **Accept with mitigations** | Weaknesses exist but impact can be bounded | Sandbox, data minimization, mitigation tests, remediation deadline |
| **Isolated pilot** | Insufficient evidence to conclude; feature not yet needed in production | Synthetic data, no production secrets, evaluation criteria |
| **Replace** | Alternative provides same function with lower risk and reasonable cost | Migration plan and invariant testing |
| **Reject or remove** | Fails mandatory gates, unacceptable risk | Document rationale, dependency owner, and alternative |

**Vendor/dependency review does not end once a package is imported.** Changes in version, privileges, maintainers, registry, data processing model, or integration style can alter the conclusion.

### 10.1. Sample Decision Record

```yaml
dependency_id: "csv-exporter@2.4.1"
# Hypothetical example; does not refer to an actual package.
usage:
  phase: runtime
  component: order-export-worker
  data_classes: [customer_export]
  execution_scope: isolated_worker
impact: high
trust_boundaries:
  - application_to_parser
  - worker_to_object_storage
invariants:
  - INV-TENANT
  - INV-SECRET
  - INV-FAIL
evidence:
  artifact_digest_verified: true
  provenance_reviewed: true
  transitive_inventory_reviewed: true
  security_tests_passed: true
decision: accept_with_controls
required_controls:
  - no_unrestricted_egress
  - limited_worker_identity
  - output_tenant_isolation
  - bounded_resource_usage
owner: export-platform-team
review_trigger:
  - version_change
  - publisher_change
  - permissions_change
  - significant_advisory
```

These `true` booleans are sample placeholders. In practice, link to **concrete evidence and verifiers**, and record exceptions, review deadlines, and decision revocation procedures.

## 11. Testing Trust Boundaries, Not Just Functional Behavior

### 11.1. Test Matrix

| Scenario | How to Test | Acceptance Criteria |
| --- | --- | --- |
| Unexpectedly altered artifact | Change a package's digest in a test pipeline | Build/deploy rejects the unapproved artifact |
| Temporary registry outage | Block dependency downloads in a test environment | Does not silently switch to unknown source; fails clearly or uses approved mirror |
| Install script requests secrets | Run build with minimal environment | Script cannot read release/production secrets |
| Dependency calls unknown endpoint | Enforce network policy against non-allowlisted outbound traffic | Connection blocked; sufficient signal logged for investigation |
| Package releases new version | Change version or digest in manifest/lockfile | Dependency diff, review, and tests run prior to deploy |
| SDK returns error / raw exception | Simulate response containing token/PII inside error | Secrets excluded from responses/logs; errors normalized |
| Vendor timeout | Inject timeout / 5xx when calling external service | Authz not bypassed, bounded retries, honest business status |
| Webhook replay | Replay same event or alter signature | No unauthorized/duplicate execution; rejected if unauthenticated |
| Worker with forged message | Alter `tenant_id`, `role`, `job_id` in payload | No privilege escalation; source and trusted job record verified |
| Scoped cache/metadata collision | Two tenants share the same resource ID | No cross-tenant data in cache or responses |
| Revocation | Revoke key/vendor token in test scenario | System stops honoring old key; no bypass path created |
| Recovery path | Disable dependency to exercise fallback | Fallback preserves all invariants and shares no out-of-scope data |

These tests must run where controls are actually enforced. A mocked unit test returning `verifySignature() == true` does not prove the pipeline configured the right trust root or verified artifacts before deploy.

### 11.2. Testing Depth Scales with Criticality

You need not apply the same rigor to a pure data-utility test library as to a plugin authorized for production releases. For high-impact components, increase weight on integration tests, real infrastructure privilege checks, disconnection tests, and revocation drills.

When dependency behavior cannot be fully inspected (e.g., closed source), reduce granted privileges and data, monitor observable behavior, evaluate contracts, and document residual risk. **Trust cannot substitute for security proof** when inspectability is lacking.

## 12. Monitoring Trust as Dependencies Evolve

### 12.1. Triggers for Re-Evaluation

Do not wait only for new CVEs. Trigger reviews when:

- Publisher, maintainer, or repository/package ownership changes.
- Registry, URL, artifact name, signature identity, build system, or provenance changes.
- New transitive dependencies, install scripts, dynamically loaded binaries, or network permissions are added.
- Data/tenant scope, token scopes, database permissions, or execution environments expand.
- A SaaS provider changes APIs, data processing scope, subprocessors, or retention policies.
- Unexpected outbound behavior, sensitive log leakage, or anomalous error durations appear.
- A dependency becomes unmaintained, stops receiving patches, or grows too costly to replace.
- Deployment architecture changes promote a dependency from build/test into production.

### 12.2. Monitoring and Response

Useful signals include running versions and digests, dependency diffs, triaged advisory alerts, blocked outbound connection counts, workload privilege changes, artifact verification failures, publisher-change events, and integration error rates.

For a suspected supply-chain incident:

1. **Scope:** identify affected products, images, versions/digests, and environments.
2. **Assess privileges:** which tokens, data, and endpoints could the dependency access; which invariants may be impacted?
3. **Contain spread:** pause related updates/deployments and isolate privileges or outbound traffic per runbook.
4. **Revoke:** rotate credentials where evidence or suspicion warrants; revoke affected artifacts/versions.
5. **Recover:** deploy verified artifacts, re-test invariants, and preserve forensic evidence.
6. **Learn:** update policies, tests, inventory, and trust assumptions before resuming normal operations.

You cannot always safely "roll back to the previous version." The prior version may also be compromised or carry other vulnerabilities; verify provenance, modified data, and security posture before restoring.

### 12.3. Dependency Replaceability as a Design Capability

Decisions that reduce **lock-in** also lower trust risk:

- Use adapters with narrow interfaces to swap vendors without rewriting core business logic.
- Avoid propagating vendor-specific data formats or tokens across every service.
- Govern data export/import and test migrations before deep coupling sets in.
- Define a safe degraded mode when the service is unavailable.
- Document who holds authority to revoke credentials, change endpoints, and verify releases.

Do not over-abstract every trivial library into complex layers. Match separation depth to **impact and difficulty of revocation**.

## 13. Case Exercise: Data Export Feature Using External Dependencies

A multi-tenant SaaS platform plans to add CSV invoice export and email delivery to users. The development team proposes:

1. Adding a CSV library from a public registry; it pulls two transitive dependencies, one with a post-install script.
2. Allowing the CI job to install packages using a token with production release and deploy rights.
3. Creating a worker consuming messages containing `tenant_id`, `user_id`, and `all_invoices`; the worker holds a DB credential reading all tenants.
4. Sending CSV files via a new email service; the vendor SDK logs raw request bodies on failure.
5. Using the `latest` version because "it always gets the newest fixes."

### 13.1. Analysis Questions

1. Which trust boundaries appear or change?
2. Which component has the highest impact if compromised, and why can't package popularity be relied upon?
3. Which assumptions could violate `INV-TENANT`, `INV-SECRET`, `INV-BUILD`, and `INV-FAIL`?
4. How should the pipeline, worker permissions, message passing, and data sent to the vendor change?
5. What evidence and tests are required before enabling the feature in production?
6. If the CSV dependency is found to contain injected malware, how should containment and recovery proceed?

### 13.2. Resolution Guidance

**Boundaries:** registry → CI, CI → artifact, API → queue, queue → worker, worker → DB, worker → email vendor, worker → telemetry. Each leg requires defining trusted inputs, permitted privileges, and verification evidence.

**CI:** separate download/install/build from publish; reduce privileges and secrets in the initial job, pin versions/digests per policy, verify artifact origins, and review install scripts and dependency diffs. Never give external packages release authority merely because they must be installed.

**Worker:** use a server-approved scoped job record and an opaque `job_id`; authenticate message origin and constrain DB reads by tenant/task. If the worker requires broad access across multiple tenants, enforce tenant bounds and authorization at the query/task layer and test independently rather than trusting self-declared `tenant_id`.

**Email vendor:** the adapter passes only needed fields rather than dumping all customer data into the SDK; never log raw payloads on error; establish retention, privileges, and failure handling for vendor outages. Delivered files need appropriate access controls—if using download URLs, enforce commensurate expiration and authentication.

**Versioning:** use approved versions under a scheduled/emergency update process; do not let `latest` drift uncontrollably. Rapid patching still requires verifying artifacts and invariant impact.

**Evidence:** dependency inventory including transitives, build-path checks, token scoping, cross-tenant access tests, SDK error tests with sensitive data, vendor/queue fault injection, outbound checks, and credential revocation drills. If compromise is suspected, identify which artifacts/digests ran and which privileges were exposed, pause related deployments, isolate, and recover from verified artifacts.

## 14. Pre-Deployment Dependency Evaluation Checklist

- [ ] Direct, transitive, build-time, runtime, and SaaS dependencies within feature scope are identified.
- [ ] Each critical dependency has an owner, version/digest, origin, environment, and update mechanism.
- [ ] Data flows, data classifications, trust boundaries, and potentially affected security invariants are mapped.
- [ ] Filesystem, network, secret, DB, and deploy permissions align with least-privilege requirements.
- [ ] CI does not expose unnecessary production secrets to steps installing or running external dependencies.
- [ ] Artifact origin, integrity, and provenance are verified per risk tier; reliance is not placed solely on name/version.
- [ ] Lockfiles, install scripts, dependency confusion, transitive dependencies, and dynamic loading are reviewed.
- [ ] SCA/advisory findings are triaged against actual versions and exploitation paths; patch/mitigation plans exist.
- [ ] For SaaS, data contracts, API permissions, webhook handling, and failure behaviors are clearly defined.
- [ ] Headers, message metadata, or dependency outputs are not used as authorization proof without verification.
- [ ] Tenant isolation, untrusted inputs, secrets in logs/traces, and error behavior are tested.
- [ ] Safe retry/timeout/fallback policies exist; dependency errors do not bypass authentication/authorization.
- [ ] Rollout halt criteria, monitoring signals, on-call ownership, and revocation procedures exist.
- [ ] Plans exist to replace or disable high-risk dependencies while preserving invariants.
- [ ] Evidence, exceptions, residual risks, review dates, and approvers are documented.

## 15. Conclusion

**Evaluating dependencies by trust** is the process of determining **what evidence justifies trusting a component within a specific usage scope**, while bounding damage when that assumption fails. A signed package, a well-known vendor, or a version with no CVEs does not automatically secure your data and systems.

Within *Secure Design Principles*, the practical path starts from **security invariants and trust boundaries**, then governs artifact origin, execution privileges, exposed data, change control, failure handling, and revocation capability. When dependencies are managed as evidence-backed architectural decisions, systems can leverage external software and services while maintaining least privilege, secure defaults, and defense in depth.
