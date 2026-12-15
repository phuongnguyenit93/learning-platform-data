# New dependency review: assessing security before adding a dependency

**New dependency review** is the process of evaluating a package, library, SDK, plugin, module, container base image, or build tool before introducing it into source code, pipelines, or runtime environments. The review determines whether the dependency is genuinely necessary, comes from a trusted source, can be updated and controlled, holds appropriate permissions, meets licensing requirements, and does not open additional attack paths beyond acceptable levels.

A new dependency can solve a problem quickly, but it also introduces external code into the organization's trust boundary. A package may run inside the application's process, read data the application can read, open network connections, execute install scripts, download additional binaries, or impact release artifacts. A payment-integration SDK may receive transaction data; a build plugin may read source code and CI tokens; a parser library may process untrusted files. Risk depends on execution location, processed data, granted permissions, and the trustworthiness of maintainers and release processes.

New dependency review is part of the change lifecycle and software supply chain security. A good review does not merely ask whether a package has CVEs; it evaluates need, origin, dependency tree, maintainers, release integrity, permissions, data flows, licensing, replaceability, and lifecycle plans. The goal is to reach an evidence-based decision: approve, approve with conditions, request replacement, limit scope, or reject.

## Where do new dependencies enter the system?

Dependencies can be added in many places:

- Runtime application manifests.
- Build plugins, compilers, code generators, or package manager extensions.
- Test frameworks and development tools.
- Container base images or image layers.
- Helm charts, operators, sidecars, or agents.
- SDKs, API clients, and integration connectors.
- Browser/mobile bundles or frontend packages.
- Scripts that download binaries or modules in CI.
- Vendored source or binaries copied into a repository.
- Models, plugins, or packages dynamically loaded at runtime.

~~~mermaid
flowchart TD
    REQ[Dependency request] --> NEED[Business and technical need]
    NEED --> ALT[Alternatives and scope]
    ALT --> SOURCE[Source and maintainer review]
    SOURCE --> GRAPH[Dependency graph and integrity]
    GRAPH --> RISK[Security / privacy / license review]
    RISK --> GATE{Decision}
    GATE -->|Approve| PIN[Pin and record]
    GATE -->|Conditional| LIMIT[Scope and compensating controls]
    GATE -->|Reject| STOP[Do not introduce]
    PIN --> BUILD[Build and test]
    LIMIT --> BUILD
    BUILD --> SBOM[SBOM and provenance]
    SBOM --> RELEASE[Release and monitor]
    RELEASE --> REVIEW[Lifecycle review]
~~~

The diagram illustrates the general workflow. For low-risk dependencies, some steps can be automated. For packages with high privileges, handling sensitive data, or running in CI, deep review and appropriate approval are required.

## Why review before adding?

### Expanding trusted code

Dependencies running inside an application's process typically inherit the process's permissions. If the application can read files, access databases, or call cloud APIs, the package may have similar capabilities depending on sandboxing and architecture.

### Expanding the dependency tree

A small package can pull in dozens of transitive dependencies. Each package has its own maintainers, versions, release processes, licenses, and potential vulnerabilities. Reviewing only the direct package while ignoring the dependency tree does not accurately reflect risk.

### Adding build or install behavior

Package managers, build plugins, and installers can run scripts during resolution, installation, compilation, or packaging. If executed in CI with tokens or publish permissions, malicious code can compromise repositories and artifacts.

### Creating new data flows or trust boundaries

An SDK may send telemetry, crash reports, or business data to a vendor. A parser may read untrusted files. An agent may run as root. A package may make network calls or store caches not accounted for in the initial architecture.

### Creating licensing and operational obligations

Dependencies may carry licenses requiring attribution, notices, or distribution terms. Poorly maintained packages or those supporting only certain platforms can create upgrade costs and operational risks.

## Starting from need and scope

Do not pick a package first and look for a justification afterward. The request must describe the problem, requirements, and scope:

- Technical or business problem to solve.
- Features, services, repositories, and environments using it.
- Data the package will read, write, or transmit externally.
- Actions and permissions required.
- Runtime, build, test, or tool-only usage.
- Number of workloads or tenants affected.
- Performance, availability, and compatibility requirements.
- Expected usage duration and owner.
- Conditions for retirement or replacement.

### Checking whether a dependency is truly needed

Compare alternatives:

- Built-in functionality in the platform or standard library.
- Internally maintained and reviewed code.
- Managed platform services.
- Dependencies already approved by the organization.
- Another package with smaller scope and fewer permissions.
- Architectural adjustments that eliminate the need for the package.

Do not reimplement cryptographic libraries, complex parsers, or protocol implementations from scratch just to avoid a dependency. A well-maintained package can be safer than custom-built code. Decisions must weigh maintainability, security expertise, and total attack surface.

## Classifying dependencies and execution locations

| Type | Examples | Review focus |
|---|---|---|
| Runtime library | Parser, database driver, HTTP client | Data, process permissions, network, and vulnerabilities |
| SDK/integration | Payment, analytics, identity SDK | Data sharing, credentials, vendor, and API scope |
| Build plugin | Compiler plugin, code generator | CI identity, lifecycle scripts, and artifact integrity |
| Test/dev tool | Test runner, linter, mock server | Whether it enters production artifacts |
| Container image | Base image, sidecar, agent | OS packages, user, capabilities, and provenance |
| Frontend package | UI component, browser SDK | Browser permissions, bundle, XSS, and telemetry |
| Native/binary dependency | Driver, shared library | Platform, signing, ABI, and update channel |
| Optional plugin | Dynamically loaded extension | Discovery, isolation, and runtime permissions |
| Model/data package | Model artifact or rule bundle | Source, integrity, data lineage, and execution |

Execution location determines trust level. A package running only in a test sandbox may carry different risks than one loaded into a production API. However, test tools can still access source code, test secrets, registries, or CI tokens, so supply chain review must not be skipped.

## Evaluating package source and maintainers

### Release source

Verify:

- Official registry/repository and namespace.
- Organization or maintainer owning the package.
- Source repository clearly linked to the published package.
- Release artifacts built through an inspectable process.
- Package has checksums, signatures, or provenance where appropriate.
- Registry mirrors and source priority are managed.
- Package shows no signs of typosquatting or dependency confusion.

Do not rely on a package name resembling a well-known project. Check the namespace, publisher, repository, release history, and actual download source.

### Maintainers and project health

Assess:

- Is there an accountable maintainer or organization?
- Is the release history consistent with documented changelogs?
- How are security advisories handled?
- Is there a vulnerability reporting process?
- Are issues and pull requests responded to?
- Are there signs of abandonment, ownership transfer, or maintainer concentration?
- Is there a version support policy and maintenance timeline?
- Is there an unusual release history or sign of package hijacking?

A popular package is not inherently trustworthy. An obscure package is not inherently bad; evaluate using evidence, criticality, and replacement options.

## Evaluating version, integrity, and provenance

### Version pinning and lockfiles

Manifests should declare appropriate constraints, and lockfiles should record resolved versions and integrity metadata. For production environments, builds must use a reviewed and locked dependency graph.

Principles:

- Pin versions or revisions per policy.
- Commit lockfiles where required by the ecosystem.
- Do not use floating references for critical dependencies without controls.
- Verify checksums/signatures where supported by the package manager.
- Record the resolved registry/source.
- Inspect platform-specific and optional dependencies.
- Review lockfile diffs to identify new transitive packages.

Pinning versions does not prove a package is safe. It makes the dependency graph reproducible and prevents unintended changes; vulnerability, source, and provenance reviews are still required.

### Provenance and build origin

For critical dependencies, examine:

- Source repository and commit.
- Builder/workflow identity.
- Build parameters and materials.
- Artifact digest.
- Signatures or attestations.
- Transparency evidence if available.

Provenance helps verify where and how a package was built. It does not prove source code is free of vulnerabilities or that maintainers have no malicious intent. Combine it with source review, scanning, and runtime controls.

## Evaluating the full dependency graph

A new package can pull in many transitive packages. Know:

- Number of new direct/transitive dependencies.
- Which dependencies are added, upgraded, or downgraded.
- Whether there are packages with conflicting names/namespaces.
- Whether any package is fetched from a Git URL, tarball, or custom registry.
- Whether there are native binaries or install scripts.
- Whether any dependencies are unmaintained.
- Whether there are known vulnerabilities or license conflicts.
- Whether optional packages are unexpectedly enabled.

### Dependency graph and blast radius

A package used by many services can have broader impact than one in a single standalone tool. The review must record affected consumers, owners, and artifacts.

If a new dependency is transitive, identify the parent package and feature pulling it in. If the parent package only needs a subset of functionality, check whether optional features can be disabled or a vendor-supported alternative configuration chosen.

## Evaluating vulnerabilities and security posture

Check:

- Existing CVEs/advisories and affected versions.
- Exploit maturity and public exposure of the related functionality.
- Security history and vulnerability remediation turnaround.
- Static/dynamic analysis or code review when needed.
- Whether the package contains parsers processing untrusted input.
- Whether it handles authentication, authorization, cryptography, or serialization.
- Whether it opens network listeners, outbound connections, or local services.
- Whether it has file system, process execution, or native code privileges.
- Whether it can run with least privilege and sandboxing.

Do not look only at CVE counts. A package with zero CVEs may still contain dangerous behavior, supply chain compromise, or lack proper protective mechanisms.

## Evaluating permissions and runtime behavior

A new dependency needs least privilege to perform its function:

- Files/paths read and written.
- Network destinations, protocols, and ports.
- Environment variables or secrets accessed.
- Database schemas, tables, and operations.
- Cloud IAM actions/resources.
- Process execution, native capabilities, or device access.
- Browser APIs or permissions.
- Telemetry, crash reporting, and analytics.

If a package demands broad permissions, consider process isolation, sandboxing, sidecars, separate service identities, or narrowed broker APIs. Do not grant admin rights just because an SDK asks for a broad token.

### Behaviors to inspect

- Install/postinstall/build scripts.
- Auto-updates or runtime binary downloads.
- Default telemetry.
- Remote configuration.
- Undocumented DNS/network calls.
- File caches, temporary files, and logs.
- Dynamic code loading or plugins.
- Background workers, threads, and scheduled tasks.
- Crash dumps or diagnostic uploads.

If a behavior is unnecessary, disable it via supported configuration and verify through tests/telemetry. Do not rely on an unverified flag.

## Privacy and data flow review

An SDK or library may send data to a vendor even when the primary feature processes locally. Determine:

- Inputs and outputs.
- Metadata, identifiers, and telemetry transmitted.
- Destinations, regions, and subprocessors.
- Processing purpose and legal basis.
- Retention, deletion, and data subject requests.
- Encryption, key ownership, and access controls.
- Data processing agreements and contractual terms.
- Whether telemetry can be disabled or unnecessary fields reduced.

Do not send production data to a vendor merely to test a package without approval and appropriate controls. Use synthetic data or a sandbox.

## Licenses and usage terms

Review licenses of direct and transitive dependencies. Check:

- License identifier and version.
- Attribution/notice requirements.
- Copyleft or source disclosure obligations.
- Patent clauses and trademark conditions.
- Dual licensing or commercial terms.
- Restrictions by use case or distribution.
- License compatibility with the product and other dependencies.

When scanners cannot identify a license or a package has a custom license, escalate to owners/legal per process. Do not infer licensing solely from a README or marketing website.

## Build and supply chain controls

If the dependency runs during builds:

- Use ephemeral runners or isolated build environments.
- Restrict tokens and publish permissions.
- Do not expose production signing keys to unnecessary scripts.
- Pin plugin versions and build images.
- Inspect install hooks and scripts.
- Restrict network egress from build jobs.
- Separate untrusted pull requests from release credentials.
- Generate provenance and SBOMs for artifacts.
- Protect caches and artifact stores.

If the dependency enters runtime:

- Copy only required packages into production images.
- Use a non-root user and restricted filesystem.
- Restrict network and capabilities.
- Inspect the final image SBOM.
- Maintain patch/upgrade and rollback procedures.

## Review decisions and approval conditions

A decision must reflect need, risk, and evidence.

| Decision | When applicable | Conditions |
|---|---|---|
| Approve | Clear need, trusted source, acceptable risk | Pin version, owner, inventory, and monitoring |
| Approve with conditions | Controllable risk or minor missing evidence | Scope limit, compensating controls, deadline, and approver |
| Replace | Better alternative exists or package violates policy | Review replacement package and migration |
| Defer | Insufficient evidence or missing owner | Do not deploy to production until completed |
| Reject | Unacceptable risk or untrusted source | Record rationale and alternatives |

### Exceptions

If an exception is needed:

- Record the business justification and accepted risk.
- Specify package/version, service, environment, and data scope.
- Record approver, owner, and compensating controls.
- Set an expiry and review date.
- Define triggers to revoke the exception.
- Link the exception to the change record and SBOM.

Do not allow indefinite exceptions or apply an exception to all services simply because one team received approval.

## Example: reviewing a new OCR SDK

A team wants to add an OCR SDK to extract text from invoices. The SDK runs in a file-processing worker and has an option to send failure samples to a vendor service.

### Need and alternatives

- Business need: reduce manual invoice data entry time.
- Data class: documents may contain names, addresses, and financial info.
- Scope: dedicated worker in production.
- Alternatives: internal OCR service, approved managed service, or another SDK.
- Owner: document processing team.

### Evidence to examine

- Package source, publisher, release history, and maintainers.
- Version pinning, lockfile, and registry.
- Transitive dependency graph and licenses.
- Install/build scripts and native binaries.
- Network destinations and default telemetry.
- Data region, retention, and vendor terms.
- API credential scope and file permissions.
- Vulnerability scan, SBOM, and provenance.
- Testing with synthetic documents.

### Approval conditions

1. Install the SDK only in the OCR worker; do not add it to all services.
2. Disable diagnostic uploads by default or send only redacted metadata.
3. Use a service identity scoped solely to read the input bucket and write a dedicated output bucket.
4. Restrict egress strictly to approved vendor endpoints.
5. Pin version, lockfile, and verify artifact integrity.
6. Record SBOM/provenance and owner in the inventory.
7. Test using synthetic invoices and verify no real data is uploaded outside purpose.
8. Enforce timeouts, file size limits, retention, and an SDK replacement process.

If the vendor demands broad access permissions or fails to explain data handling, the request must be deferred or an alternative chosen.

## Designing a New dependency review inventory

| Field | Content |
|---|---|
| Request ID | Change/request identifier |
| Requester/owner | Requester and accountable team |
| Package | Name, ecosystem, version, and source |
| Purpose | Problem and functionality to solve |
| Scope | Service, environment, artifact, and consumers |
| Dependency type | Runtime, build, test, dev, plugin, image, or SDK |
| Dependency graph | Direct/transitive and newly pulled packages |
| Maintainer/source | Publisher, repository, registry, and release history |
| Integrity/provenance | Digest, signature, attestation, and lockfile |
| Vulnerability | Advisories, scans, and exploitability context |
| Permissions | File, network, process, cloud, browser, and secret |
| Data flow | Input/output, destination, region, and telemetry |
| License | License, notices, and approval |
| Alternatives | Built-in, internal, approved service, or other package |
| Decision | Approve, conditional, replace, defer, or reject |
| Conditions | Scope, controls, expiry, and review |
| Evidence | PR, tests, SBOM, scans, provenance, and approval |
| Lifecycle | Owner, upgrade, deprecation, and removal plan |

Do not store tokens, private keys, or production data in the inventory. Use references to secret stores, evidence stores, and approval records.

## Discovery and evaluation process for New dependency review

### 1. Receive request and determine need

Record problem, feature, owner, data class, environment, and execution location. Determine whether the package is truly needed or built-in capabilities suffice.

### 2. Compare alternatives and scope

Compare built-in options, internal libraries, approved services, and alternative packages. Limit affected services, runtime/build/test scope, and consumers.

### 3. Verify source and maintainers

Inspect publisher, repository, registry, release history, maintainers, security policy, and signs of forged packages.

### 4. Analyze dependency graph and integrity

Resolve direct/transitive graph, lockfile, sources, checksums, signatures, provenance, lifecycle scripts, and binaries.

### 5. Evaluate security, privacy, and licensing

Examine vulnerabilities, permissions, network, data flows, telemetry, regions, retention, licenses, and compatibility.

### 6. Select decision and conditions

Approve, approve with conditions, replace, defer, or reject. Record owner, approver, scope, compensating controls, and expiry.

### 7. Add package and verify

Pin version, update lockfile, build/test, scan, generate SBOM, verify provenance, and inspect runtime behavior. Check that the package appears only in permitted artifacts/environments.

### 8. Maintain lifecycle

Monitor advisories, releases, maintainers, licenses, usage, and deprecation. Set review dates and upgrade/removal plans.

## Testing and verification after adding a dependency

Testing must prove the package meets requirements and creates no unexpected privileges:

- Package source and publisher match the request.
- Version and lockfile are reproducible.
- Dependency graph contains no unexpected packages.
- Lifecycle scripts and build plugins are evaluated.
- Provenance/signatures are verified when required by policy.
- Licenses/notices are compliant.
- Package is present only in required scope.
- Runtime identity has only necessary permissions.
- Network destinations and egress match the allowlist.
- Telemetry/data sharing is verified.
- Secrets do not appear in logs or package configs.
- Clean build and tests pass on supported platforms.
- SBOM reflects packages in the final artifact.
- Rollback and removal paths are documented.
- Owner confirms results and review date.

Use synthetic data and sandboxes to verify data transmission behavior. Do not use real customer data or production credentials during evaluation without approval.

## Maintaining reviews across the lifecycle

Re-review when:

- The package changes maintainers, publishers, or repositories.
- Unusual releases, advisories, or signs of compromise occur.
- Versions, registries, lockfiles, or build plugins change.
- The package adds transitive dependencies or binaries.
- Permissions, network destinations, or data handling change.
- Licenses or vendor terms change.
- The service moves environments, regions, or runtimes.
- The feature is no longer used or a replacement package exists.
- The owner leaves the team or an exception expires.

Useful metrics:

- Percentage of new dependencies with an owner and review record.
- Percentage of packages with clear source/version/integrity.
- Number of new dependencies rejected/deferred due to risk.
- Number of packages with abnormal transitive dependencies.
- Percentage of packages with SBOM/provenance.
- Number of overdue exceptions.
- Number of packages lacking maintainers or an advisory process.
- Time from request to review decision.
- Percentage of dependencies re-reviewed on schedule.

## Common misconceptions

- **Popular packages are inherently trustworthy.** Publishers, sources, release integrity, and permissions still need verification.
- **No CVEs means safe.** Supply chain compromise and unwanted behavior may lack advisories.
- **Only direct dependencies matter.** Transitive dependencies can make up most of the new graph.
- **CI-only packages need no review.** Build plugins can access source, tokens, and artifacts.
- **Lockfiles prove safety.** Lockfiles support graph reproducibility, not publisher or source trustworthiness.
- **Version pinning replaces vulnerability review.** Pinning stabilizes builds, but pinned versions can still contain vulnerabilities.
- **SDKs send data only on primary API calls.** Telemetry, crash reports, and remote configs can transmit data independently.
- **License scanners are the final legal authority.** Licenses must be interpreted according to actual distribution and usage.
- **One approval applies to all services.** Scopes, data classes, permissions, and runtimes differ.
- **Once added, a dependency needs no re-review.** Maintainers, advisories, permissions, and behaviors change over time.

## Self-check

1. How does a New dependency review differ from vulnerability scanning after installing a package?
2. Why must transitive dependencies also be evaluated?
3. What evidence helps verify a package's publisher and source?
4. What risks can a build plugin pose even if it does not run at runtime?
5. Which permissions and data flows of an SDK must be assessed?
6. How do version pinning, lockfiles, and provenance complement one another?
7. When should a dependency be approved with conditions or deferred?
8. What elements must be included in an exception?
9. How do you verify a dependency exists only in permitted artifacts/environments?
10. What events trigger re-review of an approved dependency?

## Conclusion

New dependency review controls risk before external code enters applications, build pipelines, or runtimes. Reviews must start from need and scope, verify source/maintainers, analyze the entire dependency graph, integrity/provenance, vulnerabilities, permissions, data flows, licenses, and maintainability. Decisions must have clear owners, evidence, and conditions; afterward, pin versions, build/test, update the SBOM, and monitor the lifecycle. This approach ensures the organization accepts only necessary dependencies with clear origins and tightly bounded scope.
