# Dependency Inventory

A modern application is rarely built solely from source code written by a single team. Applications can use open-source libraries, frameworks, vendor packages, container images, base operating systems, build tools, cloud services, partner APIs, and many internal services. A change or incident in any of those components can affect product security.

A **dependency inventory** is a structured catalog of the components, services, and systems an application or environment requires to be built, deployed, operated, and deliver functionality. This catalog records what each component is, which version is in use, where it resides, what it depends on, who is responsible, and which assets or attack paths it can affect.

In attack surface management, a dependency inventory helps organizations identify components that can create exposure points, expand access permissions, process data, or serve as propagation paths when compromised. It also helps determine impact scope when a library has a vulnerability, a package's publishing account is hijacked, a third-party API goes down, or a shared service changes configuration.

## 1. What Is a Dependency?

A dependency is a component that an application, service, or process relies on to perform a function. Dependencies can be direct or indirect, explicitly declared in source code or formed at runtime within an environment.

Examples:

- A Java application depends on a web framework, a JSON processing library, and a database connectivity driver.
- A container image depends on a base image, operating system packages, a runtime, and additionally installed components.
- A build pipeline depends on compilers, build plugins, package registries, runners, and third-party actions.
- A payment service depends on vendor APIs, SDKs, certificates, DNS, and platforms.
- A cloud application depends on an identity provider, secret manager, message broker, object storage, and monitoring service.
- A business workflow depends on other internal services to verify identity, calculate pricing, or send notifications.

Dependencies are not limited to libraries in manifest files. An application may not explicitly declare that it needs a DNS service, a TLS certificate, a service account, or a partner endpoint, yet if that component fails or is compromised, the application can still be impacted.

### 1.1. Direct and Transitive Dependencies

A **direct dependency** is a component explicitly declared or used by the project. A **transitive (indirect) dependency** is a component pulled in by another dependency.

For example: application A declares library B; library B in turn uses libraries C and D. A depends directly on B and transitively on C and D. If C has a vulnerability, application A may still be affected even though developers do not call C's APIs directly.

Dependency tree depth and package counts can change when updating versions or modifying build configurations. Therefore, inventory the resolved dependency output actually produced, not just direct declarations.

### 1.2. Dependencies by Usage Phase

A component may be used only in a specific phase:

| Group | Purpose | Examples | Risks to Consider |
|---|---|---|---|
| Build-time | Compile and package software | Compilers, build plugins, package managers | Malicious code or unsafe behavior during build |
| Development-time | Support development and testing | Test frameworks, linters, IDE plugins | Secret leakage or access permissions from developer machines |
| Test-time | Run automated tests | Test runners, mock servers, browser drivers | Test environments holding overly broad permissions or data |
| Runtime | Required while the application runs | Frameworks, drivers, data processing libraries | Vulnerability exploitation during live processing flows |
| Deployment-time | Deploy and configure environments | Helm charts, deployment actions, IaC modules | Infrastructure alteration or mis-assigned permissions |
| Operational | Support operations and observability | Agents, log forwarders, backup tools | Privileged access and widespread impact |

Classifying by phase helps assess reachability and impact. A package used only during builds can still carry high risk if it executes scripts with access to release tokens or pipeline secrets.

## 2. Scope of a Dependency Inventory

Inventory scope must align with the architecture and security goals. A catalog containing only application libraries will miss dependencies capable of impacting releases, infrastructure, or data.

### 2.1. Software Components

Includes:

- Direct and transitive libraries and packages.
- Frameworks, runtimes, SDKs, and drivers.
- Operating system packages and system components.
- Container images, base images, and packaged layers.
- Plugins, extensions, modules, and binaries distributed alongside the application.
- Proprietary components or packages developed internally by the organization.

### 2.2. Tooling and Build Chain

Includes compilers, build tools, package managers, plugins, CI/CD runners, actions, deployment scripts, code-signing tools, registries, and artifact stores. These components may hold permissions to read source code, secrets, tokens, artifacts, or deploy to production.

### 2.3. Services and Integrations

Includes internal APIs, partner APIs, SaaS, payment gateways, email/SMS services, identity providers, customer support systems, analytics platforms, and file processing services. For each integration, record data exchanged, connecting identity, permissions, endpoints, and vendor.

### 2.4. Infrastructure and Platform Services

Includes cloud services, databases, caches, message brokers, DNS, CDN, WAF, load balancers, secret managers, key management services, logging, monitoring, backups, and network services. These may be shared dependencies across multiple applications.

### 2.5. Dependency Identities and Permissions

A dependency often needs credentials or a machine identity to call other services. Record service accounts, workload identities, roles, API keys, tokens, machine certificates, and associated permission scopes. Actual secret values should not be copied into the inventory; store only reference identifiers, management location, owner, and rotation procedures.

## 3. Why Inventory Dependencies?

A dependency inventory plays a role in many security activities:

1. **Vulnerability assessment:** identify which applications, images, and environments contain affected component versions.
2. **Supply chain management:** know where packages originate, who publishes them, how integrity is verified, and which components enter artifacts.
3. **Understanding attack paths:** recognize which components can call other services, read data, or exercise special privileges.
4. **Reducing unnecessary dependencies:** identify outdated, unused, or overly privileged packages, integrations, or services.
5. **Faster incident response:** scope potentially affected products, versions, environments, and customers.
6. **Change management:** assess impact when upgrading, replacing, adding, or removing a dependency.
7. **Audit and compliance support:** provide evidence of components used, provenance, and governance accountability.

Without a reliable inventory, organizations struggle to quickly answer "where are we using this component?" or "if this vendor is compromised, which systems are affected?".

## 4. Information Fields to Collect

A dependency record needs enough detail for identification, traceability, assessment, and accountability assignment. Appropriate fields depend on dependency type, though this common structure can be used:

| Field | Meaning | Example |
|---|---|---|
| Dependency ID | Record identifier | DEP-PAYMENT-SDK-01 |
| Component name | Package, service, or tool name | payment-client |
| Ecosystem / type | Package ecosystem or service type | npm, Maven, container, SaaS |
| Version / identifier | Version, digest, release, or service code | 4.2.1, sha256 digest |
| Source | Registry, repository, vendor, or endpoint | Official vendor registry |
| Consuming component | Application, image, or pipeline consuming the dependency | checkout-api |
| Relationship | Direct, transitive, or external service | Transitive |
| Phase | Build, test, runtime, deployment, operational | Runtime |
| Owner | Team accountable for updates and risk acceptance | Payments Team |
| Deployment location | Repository, artifact, cluster, account, or environment | Production cluster |
| Reachability | Internet-facing, internal, build-only, or privileged | Internal runtime |
| Permissions and data | Credentials, data, or actions the dependency can access | Reads payment secrets via workload identity |
| Status | Active, trial, deprecated, or pending removal | Active |
| Risks / findings | CVEs, weak configurations, licenses, or unknown source | Security update available |
| Evidence | Manifest, lockfile, SBOM, scan, or configuration | Release SBOM |
| Verification date | When the inventory was reconciled | Most recent build date |

Not every dependency is versioned identically. SaaS services may require recording plan, region, endpoint, tenant account, and API version; container images require digests; external APIs require contract versions or endpoints. Use identifiers suited to each component type to avoid recording generic names that cannot be traced.

### 4.1. Recording Dependency Relationships

The catalog should show which component uses which dependency and what that dependency itself depends on. These relationships form a dependency graph.

Example:

~~~text
checkout-api
  -> payment-client 4.2.1
       -> http-library 3.8.0
       -> json-library 2.5.0
  -> identity-service
       -> identity-provider
  -> payment-gateway API
  -> secrets-manager
~~~

When a package has a vulnerability, the graph traces upstream to affected applications and artifacts. When an external service experiences an outage or incident, the graph identifies which functions depend on that service.

### 4.2. Example Dependency Record

Illustrative YAML example of a software dependency. Values are hypothetical and do not describe a real system:

~~~yaml
dependency_id: DEP-CHECKOUT-HTTP-01
name: http-library
ecosystem: npm
version: 3.8.0
source: approved-package-registry
used_by:
  - checkout-api
relationship: transitive
introduced_by: payment-client
phase:
  - runtime
owner: payments-team
environment:
  - staging
  - production
status: active
evidence:
  - lockfile
  - release-sbom
last_verified: 2026-11-20
~~~

The inventory should not store tokens, passwords, private keys, or customer data contents. These must be kept in secret management systems or controlled data stores; the inventory only references storage locations and related permissions.

## 5. Sources for Discovering and Verifying Dependencies

No single source reveals all dependencies. Reconcile developer declarations against built artifacts and what is actually running.

### 5.1. Repositories and Manifests

Manifests describe dependencies declared by the project. Lockfiles record resolved versions and typically include transitive dependencies. Examples:

- `package.json` and `package-lock.json` in the npm ecosystem.
- `pom.xml` and Maven dependency resolution outputs.
- `build.gradle` and Gradle lockfiles.
- `requirements.txt`, `pyproject.toml`, and Python lockfiles.
- `go.mod` and `go.sum`.
- `Cargo.toml` and `Cargo.lock`.
- `Gemfile` and `Gemfile.lock`.

Manifests explain declared intent; lockfiles establish locked versions. However, they do not necessarily reflect every package baked into an image or every component added manually during deployment.

### 5.2. Built Artifacts and Images

Post-build artifact analysis identifies what was actually packaged. JARs, WARs, binaries, package archives, container images, and image layers can be scanned. Record digests or immutable identifiers to link inventory results to the exact released artifact.

A base image may contain OS packages unmentioned in application manifests. Similarly, a binary may carry statically linked libraries. Scanning only repository manifests can miss these components.

### 5.3. SBOM

A **Software Bill of Materials (SBOM)** is an inventory of software components in a product or artifact. An SBOM can record packages, versions, suppliers, relationships between components, and identifying metadata for traceability.

Two common formats are:

- **SPDX:** a format and specification for describing software components, licenses, and related metadata.
- **CycloneDX:** an SBOM format supporting component descriptions, relationships, and various information types for supply chain risk management.

An SBOM can be generated from source, build, or artifacts. Record the stage at which the SBOM was generated, the tool and version used, scan scope, generation timestamp, and corresponding artifact. An SBOM does not by itself prove software is secure, guarantee detection of every component, or replace provenance verification or exploitability assessment.

### 5.4. Containers, Cloud, and Running Environments

Reconcile against container registries, clusters, workload inventories, host package inventories, cloud configurations, and active services. This uncovers differences between repository declarations and deployed reality.

Situations to look for:

- Running images with digests differing from approved artifacts.
- Packages installed manually on hosts without appearing in manifests.
- Workloads using outdated or revoked base images.
- Cloud or SaaS services created outside managed processes.
- Active external integrations lacking owners or records.

### 5.5. CI/CD and Build Tools

Pipeline inventorying should include runners, plugins, actions, tasks, scripts, build images, registries, secrets, and deployment permissions. Save versions or digests of critical components, download sources, maintainers, and granted permissions.

Actions or plugins referencing mutable branches can introduce new code into pipelines without visible changes in the repository. For critical components, pin versions or digests, verify sources, and review access permissions.

### 5.6. External Services and Vendors

Reconcile integration lists across architecture docs, API gateways, application configs, contracts, SaaS catalogs, and vendor records. Record endpoints, sent/received data, connecting identities, permission scopes, processing regions, owners, and fallback mechanisms when a service is unavailable.

A vendor should not be treated as a dependency solely because a contract exists. Verify which actual services are called, which applications use them, and what data is exchanged.

## 6. From Inventory to SBOM and Dependency Graph

Inventory, SBOM, and dependency graph play complementary roles:

| Concept | Question Answered | Scope |
|---|---|---|
| Dependency inventory | Which components does the organization depend on and who manages them? | Software, services, infrastructure, tooling, and relationships |
| SBOM | Which components are inside a software product or artifact? | Software components within a product or build |
| Dependency graph | Which component depends on which component? | Direct and transitive relationships |
| Vulnerability report | Which components have known weaknesses? | Security findings tied to packages/versions |
| Provenance / attestation | From which sources and processes was an artifact created? | Origin and build/release evidence |

A workflow can generate an SBOM per release, ingest results into a central inventory, link packages to applications and owning teams, and construct a dependency graph for impact analysis. When a new advisory arrives, the organization queries the inventory to find the exact affected artifacts, environments, and owners needing action.

### 6.1. Provenance and Integrity

Package names and versions alone do not prove a component came from a trusted source. Inspect registries, publishers, signatures or checksums, build processes, artifact digests, and provenance evidence where available.

A malicious package can mimic a popular package name, result from a compromised maintainer account, or be published through an unapproved registry. Thus, inventorying should capture actual provenance and verification steps, not just package names.

### 6.2. Completeness and Limitations of SBOMs

An SBOM may miss components if tools fail to recognize binaries, statically linked libraries, dynamically installed packages, or vendor-bundled components. Outdated SBOMs may no longer represent running artifacts. Link SBOMs to artifact digests and regenerate them whenever builds or dependencies change.

## 7. Assessing Dependency Risk

Not every dependency with an alert creates equal risk. Prioritization must examine both weakness severity and the component's reachability and potential system impact.

Factors to consider:

- **Severity:** to what extent can the weakness lead to code execution, data read, privilege escalation, denial of service, or other impacts?
- **Exploitability:** are public exploits, active exploitation, or easily met exploitation conditions present?
- **Reachability / exposure:** is the dependency in a path handling untrusted input, on a public endpoint, or in a high-privilege pipeline?
- **Code reachability:** is the vulnerable code actually loaded or invoked in the product? Not finding a call path does not automatically prove unexploitability.
- **Component permissions:** can the dependency or tool read secrets, write artifacts, access data, or deploy to production?
- **Blast radius:** how many applications, images, environments, tenants, or customers depend on it?
- **Origin and replaceability:** is the package maintained, is a fix available, and are alternatives available?
- **Licenses and obligations:** are usage terms compatible with the product and organizational policy?

For example, a vulnerability in a request-handling library used on a public API may warrant high priority if input data reaches the affected code. A test-only package may have different exposure, yet still requires evaluation if the test pipeline accesses secrets or release artifacts.

Do not rank solely by CVE count or CVSS score. Combine version, patch status, exploitability, reachability, permissions, exposure, and business impact. A package having no CVEs also does not prove it is safe or from a trustworthy source.

## 8. Linking Dependencies to Attack Paths

A dependency can be the entry point, an intermediate link, or a propagation path in an attack path.

Example 1: a vulnerable file-processing library is invoked from a public file-upload API. An attacker submits a crafted file, triggers the bug in the library, and impacts the application process. From that process, the attacker may attempt to access data or credentials granted to the workload.

Example 2: a third-party CI/CD action's publishing permissions are hijacked. A pipeline uses that action with a token holding permissions to write artifacts and deploy. Malicious code can alter the release package and push it to production.

High-level diagram of an attack path via a dependency:

~~~mermaid
flowchart LR
  attacker["Actor"] --> entry["API or pipeline"]
  entry --> dep["Compromised dependency"]
  dep --> process["Application / build process"]
  process --> credential["Credential or workload permissions"]
  credential --> target["Critical data or environment"]
~~~

An inventory is valuable when it links dependencies to consuming components, data flows, permissions, and target assets. With only a disconnected package list, teams struggle to determine propagation paths or real-world priority.

## 9. Managing and Reducing Dependency Risk

After detection and assessment, choose appropriate controls:

### 9.1. Update or Replace

- Upgrade to fixed versions per vendor guidance.
- Replace unmaintained packages or packages lacking trustworthy release sources.
- Remove unused dependencies.
- Disable unnecessary features or modules if safely configurable.
- Test compatibility, regressions, and impact before deploying.

### 9.2. Control Sources and Release Processes

- Use only approved registries and package sources.
- Pin versions and verify checksums or digests for critical components.
- Verify signatures, publishers, and provenance where supported.
- Protect maintainer accounts, publishing permissions, and repository write permissions.
- Generate SBOMs for artifacts and store evidence linked to releases.
- Restrict install scripts or hooks running automatically with high privileges.

### 9.3. Reduce Permissions and Blast Radius

- Run builds and workloads with least privilege.
- Separate build secrets from runtime secrets and limit token lifetimes.
- Isolate runners, build environments, and deployment environments.
- Restrict network egress and endpoints that dependencies are permitted to call.
- Segment shared services and protect data reachable by dependencies.
- Monitor abnormal behavior from packages, plugins, and service accounts.

### 9.4. Handling When Immediate Patching Is Not Possible

If upgrading is blocked by compatibility or business dependencies, record the rationale, risk-accepting owner, review deadline, and mitigating controls. Affected features may be disabled, access sources restricted, bug-triggering data types blocked, or the component isolated. Compensating controls must be verified and have an expiration date; do not allow exceptions to become unreviewed permanent states.

## 10. Process for Building a Dependency Inventory

A practical process can be deployed in these steps:

### Step 1: Define Scope

List applications, repositories, artifacts, images, pipelines, environments, and services to inventory. Decide whether build, test, runtime, cloud, SaaS, and external vendor dependencies are included. Document assumptions and unobservable portions.

### Step 2: Collect from Multiple Sources

Read manifests and lockfiles, generate SBOMs, scan artifacts and images, gather CI/CD configurations, and reconcile running workloads and integration lists. Record source and collection time to evaluate freshness.

### Step 3: Normalize Identifiers

Normalize names, ecosystems, versions, publishers, registries, and digests. Handle aliases or differing names for the same package. Do not merge two components solely because names match if sources, namespaces, or publishers differ.

### Step 4: Determine Relationships and Owners

Link dependencies to repositories, applications, images, pipelines, consuming services, and owning teams. Specify direct vs. transitive, usage phase, and related permissions.

### Step 5: Reconcile Against Actual State

Compare declarations with artifacts and running environments. Investigate unknown-source components, version drift, manually installed packages, outdated images, and unowned services.

### Step 6: Evaluate and Prioritize

Combine vulnerabilities, reachability, exposure, permissions, impact, provenance, and replaceability. Choose actions, accountable persons, and deadlines.

### Step 7: Maintain Through Changes

Update the inventory on every build, release, lockfile change, image upgrade, added integration, or service change. Periodically reconcile against runtime state and confirm owners.

## 11. Integrating Inventorying into CI/CD

Embedding inventorying into build pipelines keeps data fresh on every release and catches unapproved dependencies prior to release.

An illustrative pipeline:

~~~mermaid
flowchart TD
  source["Source and lockfile"] --> resolve["Resolve dependencies"]
  resolve --> scan["Scan packages and licenses"]
  scan --> build["Build artifact / container"]
  build --> sbom["Generate SBOM bound to digest"]
  sbom --> verify["Verify provenance and policy"]
  verify --> decision{"Meets release criteria?"}
  decision -->|Yes| publish["Publish artifact"]
  decision -->|No| review["Create finding and require remediation"]
  publish --> inventory["Update dependency inventory"]
  review --> inventory
~~~

Policies can mandate:

- Blocking release of dependencies from unapproved sources.
- Requiring lockfiles and SBOMs for in-scope releases.
- Blocking or requiring approval for vulnerabilities exceeding agreed thresholds.
- Requiring immutable digests for critical images and artifacts.
- Checking licenses against software usage policies.
- Requiring owners and remediation tracking for exceptions.

Do not turn the pipeline into a contextless blocking gate. Findings must specify the package, version, application, dependency path, evidence, impact level, and remediation guidance so development teams can act.

## 12. Maintaining Inventory Quality

A dependency inventory goes stale rapidly if generated once. Packages get updated, services change endpoints, images are rebuilt, and owning teams change.

Metrics to track:

- Percentage of critical applications and artifacts with valid inventories or SBOMs.
- Percentage of dependencies with identified source, version, and owner.
- Count of unmaintained dependencies or dependencies with unknown sources.
- Count of unresolved vulnerable dependencies by priority level.
- Time from vulnerability disclosure to identifying affected products.
- Time to remediate high-risk dependencies.
- Count of overdue exceptions or exceptions lacking an accountable person.
- Drift between declared inventory and actual running components.

Metrics must be interpreted alongside scope and data completeness. An application with few findings is not necessarily safer if its inventory is incomplete or scanners fail to recognize components.

## 13. Practical Example: Tracing a Vulnerable Dependency

Suppose a security advisory reports a vulnerability in an HTTP processing library across a range of versions. Teams can:

1. Query the affected package and version range in the inventory.
2. Find direct and transitive dependencies containing that library.
3. Identify repositories, artifacts, images, and environments in use.
4. Check whether the library sits in a processing path reachable from untrusted input.
5. Determine process permissions and data reachable by it.
6. Assign owners for each affected application or image.
7. Upgrade or apply approved mitigations.
8. Rebuild, re-scan, generate new SBOMs, and verify deployed digests.
9. Update finding status and store remediation evidence.

When the inventory clearly represents dependency and artifact relationships, the organization can scope impact without guessing from project names or asking every team to check manually.

## 14. Common Mistakes

- **Inventorying only direct dependencies:** missing transitive packages and components packaged inside images.
- **Relying only on manifests:** failing to reconcile built artifacts and running workloads.
- **Unbound SBOMs not tied to releases:** not knowing which artifact or digest an inventory belongs to.
- **Omitting package sources:** missing risks of typosquatted/forged packages, untrusted registries, or hijacked publishers.
- **Ignoring build dependencies:** forgetting that build tools and CI/CD actions can access secrets and release permissions.
- **Failing to link owners:** findings exist without an accountable team to fix them.
- **Assessing solely by CVE:** ignoring reachability, exposure, permissions, and actual impact.
- **Failing to track external services:** APIs, SaaS, and vendors continue processing data even when software inventory is complete.
- **Failing to update on release:** stale inventories stop reflecting what is actually deployed.
- **Storing secrets in the inventory:** creating another sensitive repository that can be abused.

## 15. Self-Check

1. How does a direct dependency differ from a transitive dependency?
2. Why do lockfiles and SBOMs provide different information, and how should they be linked to artifacts?
3. How can a dependency that runs only in the build pipeline still affect production?
4. When a package has a vulnerability, why is it necessary to know reachability, permissions, and running artifacts?
5. Which sources must be reconciled to detect discrepancies between declared and actual dependencies?

A dependency inventory is the foundation for understanding what components applications and operational processes rely on. When the catalog captures identifiers, versions, provenance, relationships, owners, and fresh evidence, teams can trace impact, assess attack paths, address vulnerabilities, and control changes across the entire supply chain.
