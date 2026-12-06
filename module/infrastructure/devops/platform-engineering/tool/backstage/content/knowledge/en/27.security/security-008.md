# Auditing Libraries, Plugins, and Images in the Software Supply Chain

## Learning Objectives

After this lesson in the **Security** chapter of **DEVOPS_BACKSTAGE**, you will be able to:

1. Describe supply chain risk points from source code, package dependencies, Backstage plugins, and build pipelines to container images and deployments.
2. Inventory direct dependencies, transitive dependencies, lockfiles, and packages installed across Backstage workspaces.
3. Evaluate dependencies by known vulnerabilities, exploitability, usage scope, license, release origin, and maintenance status.
4. Vet Backstage plugins prior to installation, including source code, maintainers, access privileges, dependencies, and sensitive data handling.
5. Scan container images, Dockerfiles, OS packages, application dependencies, secrets, and insecure configurations.
6. Generate Software Bills of Materials (SBOMs), verify image signatures, and validate build provenance.
7. Integrate audit results into CI/CD to prevent non-compliant dependencies or images from being released.
8. Use the Software Catalog, Scaffolder, and TechDocs to link security evidence with owners and remediation workflows.
9. Establish time-bound exception policies, track residual risks, and re-verify after upgrades.
10. Design an auditable operational workflow for DEVOPS_BACKSTAGE and services managed through the portal.

## 1. Why Audit the Software Supply Chain?

An application does not consist solely of code written by your team. It also depends on external libraries, plugins, build tools, GitHub Actions, base images, OS packages, container registries, and deployment systems.

A compromised or vulnerable component can enter production via an apparently routine change:

- A new package with a name similar to a popular library is added to `package.json`.
- A transitive dependency contains a CVE while the team audits only direct dependencies.
- A community Backstage plugin contains malicious code or handles credentials unsafely.
- A GitHub Action referenced by tag has its contents swapped.
- A base image contains outdated OS packages.
- An image is pushed to a registry without verifying digest, signature, or build origin.
- An SBOM is generated yet not tied to the image actually deployed.

Supply chain auditing must answer four questions:

1. **Which components are in use?** Is there an accurate inventory covering transitive dependencies?
2. **Where do components come from?** Are release sources, maintainers, and build processes trustworthy?
3. **What risks do components carry?** Are there CVEs, license conflicts, secrets, weak configurations, or inappropriate behaviors?
4. **Is evidence bound to the running artifact?** Do the SBOM, scan report, digest, signature, and provenance all point to the exact same image?

### 1.1. Scope of Three Component Categories

| Category | Examples | Risks to audit |
| --- | --- | --- |
| Libraries | npm packages, OS packages, transitive dependencies | CVEs, typosquatting packages, dependency confusion, licenses, maintainers, and install scripts |
| Backstage plugins | Frontend plugins, backend plugins, backend modules, custom plugins | Executable code, access privileges, API endpoints, secrets, dependencies, and maintenance status |
| Container images | Base images, runtime images, application images | OS/application CVEs, container configuration, secrets, build origin, digests, and signatures |

These categories are interconnected. A plugin adds libraries to the dependency graph; those libraries are packaged into the backend image; the image is signed and published via a registry. Scanning only one layer leaves blind spots in the others.

## 2. Supply Chain Map and Control Points

~~~mermaid
flowchart TD
    SRC["Source code<br/>Repository / Catalog metadata"] --> DEP["Dependency graph<br/>Manifest + lockfile"]
    DEP --> PLUG["Backstage plugins<br/>Frontend / Backend / Modules"]
    PLUG --> BUILD["Build pipeline<br/>Actions / runners / tools"]
    BUILD --> SBOM["SBOM + provenance"]
    BUILD --> IMG["Container image"]
    IMG --> SCAN["Image scan + signature verify"]
    SBOM --> SCAN
    SCAN --> REG["Container registry"]
    REG --> DEPLOY["Deployment / admission policy"]
    DEPLOY --> RUN["Runtime workload"]
    CATALOG["Backstage Software Catalog<br/>Owner + evidence links"] -.-> DEP
    CATALOG -.-> PLUG
    CATALOG -.-> IMG
    CATALOG -.-> RUN
~~~

Controls can be placed at four stages:

| Stage | Controls | Desired outcome |
| --- | --- | --- |
| When adding or updating dependencies/plugins | Review source, lockfile, vulnerabilities, license, and permissions | No unapproved components enter the repository |
| On Pull Request | Dependency review, SCA, secret scan, IaC/Dockerfile scan | Risks detected before merge |
| During build and release | Image scan, SBOM, signature, and provenance | Artifact has verifiable identity, composition, and build origin |
| During deploy and operation | Check digest, signature, policies, runtime findings, and owner | Only policy-compliant artifacts run, and findings are actionable |

## 3. Backstage's Role in the Supply Chain

Backstage provides a developer portal, Software Catalog, Software Templates, TechDocs, and tool integrations. Backstage helps teams discover:

- Which Components use a vulnerable library or plugin.
- Which owner is responsible for remediation.
- Which image digest is released for a service.
- Where SBOM, vulnerability scan, and provenance reports reside.
- Which remediation procedures or upgrade guides apply.

Backstage does not replace SCA scanners, image scanners, registries, signing systems, or deployment admission controllers. CI/CD and the deployment platform must enforce policies. The Catalog provides context and ownership so findings are not forgotten.

### 3.1. Understanding the Backstage Trust Model

This is a key point when vetting plugins: the Backstage Threat Model treats builders and plugins as highly trusted components. Plugins installed on the same host are not sandboxed by Backstage to restrict privileges like untrusted apps. Plugins can access configuration, secrets, and shared resources granted to the backend.

Therefore:

- Treat third-party plugins as source packages requiring vetting prior to installation.
- Review source code, dependencies, and runtime behavior before allowing a plugin to run.
- Be especially cautious with backend plugins authorized to call internal APIs, read databases, or use credentials.
- Check whether a plugin logs sensitive data, sends data to external hosts, or exposes unnecessary endpoints.
- When strong trust boundaries are required, consider isolating workloads/plugins into separate deployments or services with separate credentials and databases.

Never assume a plugin is safe solely because it appears in the Plugin Directory or has many users.

### 3.2. Distinguishing Active Plugins from Vetted Plugins

The Backstage Plugin Directory explicitly notes that community plugins have not been thoroughly vetted by the core Backstage team. Active/inactive status reflects package update activity per the Directory's audit workflow; for instance, plugins lacking npm updates for an extended period may be marked inactive.

That status does not prove:

- Source code passed a security audit.
- The plugin has no CVEs.
- Maintainers follow secure release practices.
- Backend plugins do not over-access resources.
- The license fits organizational policy.
- The plugin is compatible with the current Backstage version.

Use the Directory to discover options, then execute your own internal review process.

## 4. Inventorying Libraries and Dependencies

### 4.1. Reading the Dependency Graph Properly

In a Backstage monorepo, dependencies can be declared across multiple workspaces:

- Root workspace.
- `packages/app`.
- `packages/backend`.
- `plugins/*`.
- Common or internal packages.
- Build/test tooling.

Distinguish among:

- **Direct dependency:** package declared directly in a manifest.
- **Transitive dependency:** package pulled in by another dependency.
- **Development dependency:** package serving build, test, lint, or tooling.
- **Production dependency:** package bundled or required at runtime.
- **Optional/peer dependency:** package used conditionally or supplied by the consumer.

Do not inspect only `package.json`. The lockfile describes actual resolved versions, including numerous transitive dependencies.

### 4.2. Keeping Lockfiles and Reproducible Installs

With modern Yarn, keep reviewed lockfiles and run immutable installs in CI:

~~~bash
yarn install --immutable
~~~

This command causes CI to fail if installing would modify the lockfile. Never delete the lockfile to resolve dependency conflicts without reviewing the entire graph again.

Rules to enforce:

- Commit `yarn.lock` alongside dependency changes.
- Never update packages by manually editing the lockfile.
- Review both direct and transitive version diffs in Pull Requests.
- Use an internal or organization-approved registry when available.
- Pin package manager and Node/Yarn versions.
- Inspect package install scripts before adding new dependencies.
- Avoid wildcards or overly broad version ranges for sensitive packages when policy requires controlled versions.

### 4.3. Auditing Dependencies with Yarn

Yarn Modern includes an audit command:

~~~bash
yarn npm audit --all --recursive
~~~

You can filter by severity threshold from `high` upward:

~~~bash
yarn npm audit --all --recursive --severity high
~~~

Flags:

- `--all` checks all workspaces.
- `--recursive` expands into transitive dependencies.
- `--severity high` filters reports to the selected severity threshold and above.

Yarn audit queries registry advisories. Results may include vulnerable packages where not every advisory is exploitable in the actual application. Inspect the dependency path, affected versions, fixed versions, and usage context.

If the project uses Yarn Classic 1.x, the audit syntax differs. Check the package manager version with `yarn --version` and consult the matching documentation before placing commands in CI.

### 4.4. Tracing Transitive Dependencies

When a scanner reports an affected package, find the parent packages pulling it in:

~~~bash
yarn why PACKAGE_NAME
~~~

Questions to answer:

- Which package declares the direct dependency?
- Do multiple paths pull the same package in?
- Is the package in the runtime bundle or only in test tooling?
- Is there a safe version compatible with the parent dependency?
- Does upgrading the parent package alter many other packages?

If the package is purely a transitive dependency, prefer upgrading the parent package or adopting a patched upstream release. Use `resolutions`/`overrides` only when compatibility is understood and verified by tests.

### 4.5. Checking Packages with Install-Time Behavior

JavaScript packages can execute scripts during installation or build. When reviewing new packages:

- Check `scripts` in the package manifest.
- Check whether the package downloads binaries or executable code from external hosts.
- Check whether scripts read environment variables or secrets.
- Verify pulled dependencies are genuinely necessary.
- Confirm repository links and publishers match the expected package.
- Check for package renames, ownership transfers, or abandoned maintainers.

Yarn provides controls for postinstall scripts. Never enable scripts globally just to get one dependency working without assessing impact.

## 5. Evaluating Library Vulnerabilities

### 5.1. Reading Vulnerability Scanner Findings

A finding typically includes:

| Field | Question |
| --- | --- |
| Package and version | Exactly which package is affected? |
| CVE/advisory | Where is the vulnerability described and what are exploitation conditions? |
| Severity/CVSS | What is the technical severity of the vulnerability? |
| Fixed version | Which version contains the fix? |
| Dependency path | Which dependency pulls the package in? |
| Direct/transitive | Does the team declare this package directly? |
| Reachability | Can the vulnerable code be invoked in the application? |
| Runtime exposure | Is the package inside the production image or runtime process? |
| Exploit status | Is there active exploitation or a public exploit? |

Do not prioritize solely by CVSS. A High CVE in a package not shipped to production may carry different priority than a Medium CVE in a public endpoint handling sensitive data.

### 5.2. Remediation Priority Matrix

| Situation | Action |
| --- | --- |
| Critical/High, active exploit, public service or sensitive data | Prioritize immediately; consider blocking release or reducing exposure |
| High, fixed version available and package in runtime | Open urgent upgrade PR, run regression tests, and release patch |
| Medium, runtime package without exploit or low exploitability | Schedule in backlog with SLA deadline and track |
| Finding strictly in dev tooling | Assess impact on build pipelines, runners, and developer workstations; do not auto-ignore |
| No fixed version available | Identify workarounds, replace package, reduce exposure, and file time-bound exception |
| Verified false positive with evidence | Document rationale, versions, paths, and approver; schedule re-review |

A package in `devDependencies` can still execute in CI with access to repositories and secrets. Never assume dev dependencies are harmless.

### 5.3. Using Reachability and Exploitation Context

When data is available, combine:

- CVSS to understand technical severity.
- EPSS or exploit intelligence to estimate likelihood of exploitation.
- Reachability to check whether affected code is callable.
- Dependency scope to see if the package runs in production.
- Service exposure and data sensitivity.
- Fixed versions and breaking-change impact of upgrading.

Negative reachability does not prove safety when scanners miss call paths. False negatives can occur due to language quirks, frameworks, dynamic loading, or missing build metadata.

### 5.4. Dependency Upgrade Workflow

1. Identify the parent package and all dependency paths.
2. Select a patched upstream version or alternative.
3. Create a branch and update the manifest via the package manager.
4. Update the lockfile through Yarn.
5. Run typecheck, unit tests, integration tests, and build.
6. Re-run SCA to confirm the finding is resolved.
7. Check whether new packages introduce other findings or license conflicts.
8. Review lockfile diffs and merge per branch protection rules.
9. Rebuild images and scan new artifacts.
10. Monitor production after deployment.

Never run repo-wide auto-fix commands and merge without reading the diff. A single upgrade can change APIs, behavior, licenses, or large parts of the dependency graph.

## 6. Evaluating Licenses and Release Provenance

Supply chain security is not only about CVEs. Packages may also violate organizational license or origin policies.

### 6.1. License Review

Check:

- Licenses of direct and transitive packages.
- Whether notices/attributions must accompany distributions.
- Redistribution or source-disclosure obligations.
- Packages lacking clear licenses.
- Compatibility with organizational policy.
- Whether a plugin's license differs from Backstage core's license.

Never infer licenses from repository names or READMEs. Inspect the `LICENSE` file, package metadata, and the actual distributed version's information.

### 6.2. Release Origin and Package Identity

For new packages, verify:

- Exact package name to avoid typosquatting.
- Publisher/organization matches the project.
- Repository link points to real source code.
- Releases are published from a trusted repository.
- Package versions align with release tags.
- Whether packages carry provenance or registry signatures where supported by the ecosystem.
- Whether maintainers and publish permissions look reasonable.

When registries support signatures/provenance, use registry or package manager verification features. Never treat provenance as a substitute for code review or vulnerability scanning.

## 7. Vetting Backstage Plugins Before Installation

### 7.1. Building a Plugin Dossier

Before adding packages to `packages/app` or `packages/backend`, document a dossier:

| Item | Information to record |
| --- | --- |
| Name and packages | Frontend, backend, common, module |
| Version | Installed version and latest supported version |
| Source repository | Repository URL and corresponding commit/release |
| Maintainer | Responsible organization/individuals |
| Release history | Release cadence, changelog, and Backstage compatibility |
| Dependencies | Direct/transitive packages and CVEs |
| License | SPDX identifier or undetermined status |
| Backend permissions | Endpoints, authentication policy, permission checks |
| Secrets | Credentials read by the plugin and storage locations |
| Data access | Catalog, database, external APIs, filesystem, or cache |
| Network | Outbound hosts/endpoints called by the plugin |
| Data handling | Outbound data, logging, and retention |
| Internal owner | Approving team responsible for upgrades |

### 7.2. Checking the Plugin Directory

Use the Backstage Plugin Directory to discover plugins by Security, Catalog, CI/CD, Infrastructure, or other categories.

Once a plugin is identified:

1. Open the source code repository.
2. Inspect `package.json` and the dependency graph.
3. Read the README, security policy, and changelog.
4. Check recent releases and compatibility ranges.
5. Search for security advisories, open issues, and stale PRs.
6. Verify the license.
7. Check which repository publishes the package.
8. Run scanners over the plugin's dependencies.
9. Read the backend code and API integrations.
10. Record the approve/reject decision along with its rationale.

The Plugin Directory distinguishes active and inactive plugins based on package update activity per their audit process. Active does not mean it passed a security review; inactive does not automatically mean it is vulnerable. Treat this as a maintenance signal prompting deeper investigation.

### 7.3. Reviewing Frontend Plugins

Frontend plugins run inside the user's browser context. Review:

- Does the plugin place secrets into the frontend bundle or local storage?
- Do API requests send data to external hosts?
- Does it process user-supplied URLs, HTML, Markdown, or data?
- Does it render unsanitized content?
- Does it rely on packages prone to XSS or prototype pollution?
- Does it request API permissions users do not need?
- Does it persist tokens or sensitive data longer than necessary?

Frontend bundles are downloaded to the browser; never place backend API keys, private tokens, or confidential data in frontend code.

### 7.4. Reviewing Backend Plugins

Backend plugins demand rigorous vetting because they can access:

- Backend configuration and secrets.
- Database services.
- Internal networks and external APIs.
- Filesystems, caches, and other services.
- Credentials used to access SCM, cloud, or registries.

Check:

- Do routes have appropriate authentication policies?
- Which endpoints truly require unauthenticated access?
- Is the permission framework used to restrict actions?
- Do requests validate inputs and cap payload sizes?
- Are there SSRF risks when accepting URLs from Catalog entities or users?
- Are outbound hosts and timeouts restricted?
- Do logs redact tokens and sensitive data?
- Are database queries authorized and validated?

Recent Backstage versions shifted backend plugins to a secure-by-default model, yet plugins still must declare proper policies. Never assume every plugin route is safe merely because the framework enforces default authentication.

### 7.5. Reviewing Privileges and Data Exposure

Plugins may display data from GitHub, cloud, CI/CD, vulnerability scanners, or secret managers. Determine:

- Is data read using a service token or a user token?
- Does the service token have broader privileges than the user?
- Does the backend filter results by identity/ownership?
- Are permission policies enforced at the API rather than just hiding UI buttons?
- Is data cached per user or per team?
- Is there risk of returning one team's data to another team?

Hiding a tab or navigation item is not authorization. Permissions must be enforced on the backend/API and at source systems where appropriate.

### 7.6. Deciding to Install, Fork, or Reject

| Review outcome | Next step |
| --- | --- |
| Clear source, trusted maintainer, clean dependencies, minimal privileges | Approve via internal governance process |
| Useful plugin lacking permission features or having minor bugs | Fork/patch internally, review, and track upstream |
| Plugin incompatible with Backstage or unmaintained | Find alternative plugin or build a scoped custom integration |
| Plugin demands overly broad credentials or calls unknown hosts | Reject or require redesign |
| Source, license, or publisher cannot be verified | Block from production until clarified |

When forking a plugin, assign an internal owner, maintain a process to merge upstream security fixes, and schedule dependency updates. Forking does not remove maintenance obligations.

## 8. Auditing Container Images

Container images package the application, runtime, OS packages, and configuration. Images can carry vulnerabilities even when source code is clean.

### 8.1. Choosing Trusted Base Images

Prefer:

- Official images or images from verified publishers.
- Minimal base images with clear support lifecycles.
- Images receiving regular security patches.
- Runtime images containing only required components.
- Images matching target CPU architectures and deployment environments.

Avoid images from unknown publishers or end-of-life images. Smaller images reduce attack surface yet are not automatically secure; they must still be scanned and updated.

### 8.2. Pinning Images by Digest

Image tags are mutable. When reproducible builds and auditability are needed, pin digests:

~~~dockerfile
# Illustrative fragment pinning separate build and runtime base images.
FROM node:22-bookworm-slim@sha256:APPROVED_BUILD_DIGEST AS build
# Install dependencies, run tests, and build the app in this stage.

FROM node:22-bookworm-slim@sha256:APPROVED_RUNTIME_DIGEST AS runtime
# Copy only built artifacts and production dependencies per application packaging.
USER node
~~~

This is an illustrative fragment, not a complete Dockerfile. For Backstage, copy the exact backend bundle, production dependencies, and runtime files required by your application's packaging workflow.

The digest strings above are placeholders; replace them with verified digests from the registry. Never copy placeholders verbatim into production Dockerfiles.

Digest pinning improves reproducibility yet can hold an older image after new security patches arrive. Pair digest pinning with Dependabot or a scheduled base-image update workflow with reviews and re-scans.

### 8.3. Using Multi-Stage Builds

Separate build stages from runtime stages:

- The build stage contains compilers, package managers, test tools, and build dependencies.
- The runtime stage holds only built artifacts and runtime dependencies.
- Never copy dev `node_modules` or unnecessary toolchains into production.
- Never leave `.npmrc`, tokens, or credentials in image layers.
- Use `.dockerignore` to exclude `.git`, caches, local secrets, test outputs, and unneeded files.
- Run processes as a non-root user if supported by the application.
- Minimize additional packages installed in the image.
- Use exec form for `ENTRYPOINT`/`CMD` where appropriate.

### 8.4. Never Bake Secrets into Dockerfiles or Image Layers

Never pass build credentials via `ARG`/`ENV` if values could persist in image metadata or layers.

Use BuildKit secret mounts or your build platform's secret injection mechanism. After building, inspect image configs and layers to ensure no tokens, private keys, `.npmrc` files, or sensitive configs remain.

### 8.5. Rebuild Images Regularly

An image is a snapshot of its base image and dependencies at build time. When security patches are released, existing images do not update automatically.

Ensure you:

- Monitor base image updates.
- Open PRs updating digests.
- Rebuild images after OS package updates.
- Scan newly built images.
- Record new digests in release metadata.
- Redeploy according to rollout policies.

Do not scan images only at initial build time. Running images must be re-evaluated whenever vulnerability databases or advisories change.

## 9. Scanning Libraries and Images with Trivy

Trivy supports scanning filesystems, container images, dependencies, misconfigurations, secrets, licenses, and generating SBOMs.

### 9.1. Scanning a Repository

~~~bash
trivy fs \
  --scanners vuln,misconfig,secret,license \
  --include-dev-deps \
  --severity HIGH,CRITICAL \
  --exit-code 1 \
  .
~~~

This command illustrates scanning dependencies and configuration files in a repository. `--include-dev-deps` includes development dependencies in supported ecosystems. If the project uses ignore files, review them carefully so real findings are not masked.

### 9.2. Scanning Container Images

~~~bash
trivy image \
  --scanners vuln,secret \
  --image-config-scanners misconfig,secret \
  --severity HIGH,CRITICAL \
  --exit-code 1 \
  IMAGE_REF
~~~

Replace `IMAGE_REF` with the image name and tag or digest. In release pipelines, prefer scanning built and pushed images by digest.

### 9.3. Generating a CycloneDX SBOM

~~~bash
trivy image \
  --format cyclonedx \
  --output image.sbom.cdx.json \
  IMAGE_REF
~~~

Trivy can generate SBOMs for container images in SPDX or CycloneDX format. An SBOM is a component inventory at build/scan time; it is not certification that the artifact is vulnerability-free.

Store SBOMs alongside release metadata or attach them to registries/artifact stores per organizational policy. Tie SBOMs to the image digest so two builds sharing a tag cannot be confused.

### 9.4. Configuring Failure Thresholds

By default, Trivy may exit with code `0` even when issues are found. Set `--exit-code` appropriately so CI actually fails on policy violations.

Do not block every finding of every severity on day one without a triage process. Start with `HIGH`/`CRITICAL`, then tighten policies as team maturity grows.

### 9.5. Controlled Ignore Management

When suppressing a finding:

- Record the exact CVE/advisory and affected package/image digest.
- Document the false-positive justification or risk-acceptance rationale.
- Record the approving owner.
- Document compensating mitigations.
- Set an expiration date.
- Re-review when scanner databases or package versions change.

Never add CVEs to an ignore file just to make CI green. Broad ignore rules can mask new vulnerabilities.

## 10. SBOMs, Signatures, and Build Provenance

These three artifacts answer different questions.

| Evidence | Question answered | What it does NOT prove |
| --- | --- | --- |
| SBOM | Which packages/components are inside the artifact? | Does not prove the artifact is clean or safe |
| Signature | Does the artifact match its digest and was it signed by a trusted identity? | Does not prove the code lacks vulnerabilities |
| Provenance | Which source, inputs, and build process produced the artifact? | Does not automatically prove every dependency is safe |

### 10.1. Verifying Signatures with Cosign

For images signed keylessly via OIDC, verify signatures against expected identity and issuer:

~~~bash
cosign verify \
  IMAGE_REF \
  --certificate-identity EXPECTED_CERTIFICATE_IDENTITY \
  --certificate-oidc-issuer EXPECTED_OIDC_ISSUER
~~~

`EXPECTED_CERTIFICATE_IDENTITY` and `EXPECTED_OIDC_ISSUER` must be organization-trusted values, such as the identity of a controlled release workflow. Never use wildcard identities just to make verification pass.

Cosign verifies the signature and the image's digest claim. If the image digest changes, the old signature no longer validates the new image.

### 10.2. Verifying Provenance

Build provenance describes which source, build type, inputs, and builder produced an artifact. SLSA v1.2 organizes requirements into Build Track and Source Track.

At a high level:

- Build L1 requires provenance to exist.
- Build L2 requires a hosted build platform to generate and sign provenance, verifiable by consumers.
- Build L3 adds hardening so build runs cannot interfere with one another and provenance signing secrets are protected from user-controlled build steps.

Choose SLSA targets matching your build platform's capabilities. Never claim compliance with a level simply because a pipeline emits a provenance file; all requirements of that level must be met.

### 10.3. Verifying Artifacts by Digest

Avoid deploying images by mutable tags such as `latest` when auditability is required. Release records should preserve:

- Image repository.
- Immutable digest.
- SBOM reference and SBOM digest.
- Scan report and scan timestamp.
- Signature identity/issuer.
- Provenance reference.
- Source commit.
- Build run ID.
- Releasing user or workflow.

Deployments should reference the exact digest that was scanned, signed, and approved. If a tag resolves to a different digest after checks, re-run policies.

## 11. Controlling GitHub Actions and Build Pipelines

Workflows are part of the supply chain. A third-party action can access the repository and secrets granted to its job.

### 11.1. Pinning GitHub Actions

Prefer workflow dependency lockfiles if adopted by your organization. Otherwise, pin actions to verified full-length commit SHAs from official repositories:

~~~yaml
steps:
  - name: Checkout source
    uses: actions/checkout@VERIFIED_FULL_COMMIT_SHA

  - name: Set up Node
    uses: actions/setup-node@VERIFIED_FULL_COMMIT_SHA
    with:
      node-version: 22
~~~

`VERIFIED_FULL_COMMIT_SHA` is a placeholder. Replace it with the full SHA verified in the upstream repository. Never treat short tags or the `main` branch as proof of immutability.

### 11.2. Scoping Permissions

Grant GitHub Actions only the permissions needed by each job. Example:

~~~yaml
permissions:
  contents: read
~~~

Release jobs may require additional rights to write packages or create attestations. Grant those rights strictly to the specific job needing them rather than applying broad write permissions workflow-wide.

### 11.3. Separating Test, Scan, and Publish Jobs

A pipeline should progress through stages:

1. Check out source and install dependencies via lockfile.
2. Run tests, lint, and build.
3. Audit dependencies and licenses.
4. Scan secrets, Dockerfiles, and IaC.
5. Build image.
6. Scan image by digest.
7. Generate SBOM and provenance.
8. Sign image.
9. Publish artifact.
10. Deploy after policy verification succeeds.

Release jobs must never run on pull requests from forks when signing secrets or registry write rights are exposed. Separate privileges by event and environment.

### 11.4. Example Dependency Review Job

~~~yaml
name: supply-chain-review

on:
  pull_request:

permissions:
  contents: read

jobs:
  dependency-review:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@VERIFIED_FULL_COMMIT_SHA

      - name: Install dependencies
        run: yarn install --immutable

      - name: Audit all workspaces and transitive dependencies
        run: yarn npm audit --all --recursive --severity high

      - name: Scan repository
        run: |
          trivy fs \
            --scanners vuln,misconfig,secret,license \
            --include-dev-deps \
            --severity HIGH,CRITICAL \
            --exit-code 1 \
            .
~~~

This skeleton illustrates the verification sequence. Pin all actions by verified SHA, install Trivy from a trusted source, configure database/update policies, and use a Yarn version matching the repository.

GitHub Dependency Review Action can be added to check added or updated dependencies in Pull Requests. Dependency Review surfaces dependency changes, vulnerabilities, and licenses. Enable branch protection to require this check to pass before merging.

## 12. Bringing Security Evidence into the Software Catalog

The Software Catalog connects security findings with service owners. It does not replace scanners or policy engines.

### 12.1. Assigning Accurate Owners

Every Component needs an owner:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  title: Payments API
  annotations:
    github.com/project-slug: acme/payments-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
~~~

Ownership identifies which team remediates vulnerabilities, upgrades dependencies, or updates base images. Never use one generic group for all services when the organization has distinct team ownership.

### 12.2. Linking Reports and Artifacts

Use `metadata.links` or custom internal annotations to link:

- Dependency graphs.
- SBOMs.
- Vulnerability reports.
- Container registries.
- Signature verification reports.
- Provenance.
- Security exception records.

Example custom annotations:

~~~yaml
metadata:
  annotations:
    acme.example.com/security-report: https://security.example.internal/reports/payments-api
    acme.example.com/sbom: https://artifacts.example.internal/payments-api/sbom.cdx.json
    acme.example.com/image-digest: sha256:RELEASE_IMAGE_DIGEST
    acme.example.com/provenance: https://artifacts.example.internal/payments-api/provenance.json
~~~

`acme.example.com` annotations are organizational conventions, not standard Backstage annotations. Define schemas, owners, formats, and update mechanisms in providers or pipelines. Never put tokens, passwords, or authentication secrets in annotations.

### 12.3. Displaying Point-in-Time Status

If scanner results are surfaced on entity pages, display:

- Severity and finding counts by level.
- Scanned image digest or commit.
- Scan timestamp.
- Scanner/database version if required for auditing.
- Policy pass/fail status.
- Links to detailed findings.
- Owner and remediation status.

Never present stale scan metrics as current status. If a report is outdated or no longer matches the deployed digest, mark it stale.

### 12.4. Do Not Turn the Catalog into Confidential Data Storage

Catalog entities may be accessible to many developers. Store only controlled identifiers and links. Detailed reports can reside in a security platform with separate authorization.

If a backend plugin fetches reports from an external system using a service token, enforce permissions on the backend and avoid returning data exceeding the user's privileges.

## 13. Using Scaffolder to Create Services with Secure Baselines

Software Templates can bake supply chain standards into newly created repositories from day one.

A standard template for DEVOPS_BACKSTAGE should generate:

- `catalog-info.yaml` with owner, lifecycle, and metadata.
- Package manifest and lockfile.
- Dockerfile using an approved base image.
- CI workflow with dependency audits and secret scanning.
- Dependency Review and branch protection guidance.
- Trivy filesystem/image scans.
- SBOM generation and artifact storage.
- Image digest and provenance metadata.
- `CODEOWNERS` or review ownership.
- TechDocs guidance on handling findings.

### 13.1. Controlling Template Inputs

Do not allow users to enter arbitrary:

- Unapproved image registries.
- Base images from unknown sources.
- Disallowed package registries.
- Arbitrary build script URLs.
- Secrets directly in forms.
- Scaffolder actions with unnecessary broad write rights.

Use allowlist selections and validation in templates or backend actions. Because Scaffolder actions run in the backend, review them like plugins.

### 13.2. Templates Do Not Replace CI Enforcement

Repositories created from templates can have their Dockerfiles edited or workflows deleted later. Therefore:

- Enforce branch protection and required checks.
- Use organization rulesets to mandate security workflows.
- Validate images at registry/admission stages.
- Track drift between template baselines and live repositories.
- Update templates and open upgrade PRs for existing repositories when policies evolve.

## 14. Release-Blocking Policies and Exceptions

Policies must clarify which findings block merges, which block image publishing, and which block production deployments.

### 14.1. Example Staged Policy

| Control | Pull Request | Release image | Production deploy |
| --- | --- | --- | --- |
| Dependency vulnerability | Block newly introduced High/Critical | Audit full dependency graph | Never deploy artifacts with findings exceeding policy thresholds |
| License | Block denylisted licenses | Generate license report | Retain evidence and re-check on dependency changes |
| Plugin | Install only allowlisted packages | Scan plugin dependencies | Verify permissions and backend auth |
| Image vulnerability | Scan candidate image | Block High/Critical per policy | Re-scan by digest and updated advisories |
| SBOM | Optional early generation | Mandatory SBOM bound to digest | Verify SBOM matches artifact |
| Signature | Not required at PR | Sign release artifact | Verify signature identity/issuer |
| Provenance | Optional at build | Store provenance | Verify source/builder per policy |

### 14.2. Exceptions Must Be Bounded

An exception record should include:

- Finding ID/CVE.
- Affected package or image digest.
- Service and owner.
- Rationale why remediation is not yet feasible.
- Risk severity and exploitation conditions.
- Mitigations in place.
- Approver.
- Expiration date.
- Closure criteria.

Never apply indefinite ignore rules across an entire package or repository. Re-evaluate exceptions whenever packages are upgraded or image digests change.

### 14.3. Do Not Mistake Passing Scans for Absolute Safety

Scanners detect only issues present in their databases/rule sets and components they can parse. A clean scan does not prove:

- Zero-days do not exist.
- Undetected malware is absent.
- Application logic flaws are absent.
- Runtime configuration vulnerabilities are absent.
- The build platform is uncompromised.
- The deployed artifact is the exact artifact that was scanned.

Combine scanning with code reviews, testing, threat modeling, signatures/provenance, and runtime controls.

## 15. Operations and Incident Response Upon Risk Detection

### 15.1. Metrics to Track

| Area | Metrics |
| --- | --- |
| Dependency | Findings by severity, finding age, percentage of packages with lockfiles |
| Plugin | Approved plugins, inactive plugins, dependencies with CVEs, last review date |
| Image | Running image digests, findings by severity, base image age |
| SBOM | Percentage of releases with SBOMs, SBOMs bound to exact digests |
| Signature | Percentage of images with valid signatures |
| Provenance | Percentage of releases with provenance and verification level |
| Remediation | Mean time to remediate, findings past SLA, expiring exceptions |
| Ownership | Components missing owners or missing security evidence |

### 15.2. When a New CVE Affects Production

1. Identify affected packages/image digests.
2. Locate the Component and owner in the Catalog.
3. Review the advisory, exploit status, and fixed version.
4. Determine whether services execute the vulnerable code.
5. Assess exposure and potentially impacted data.
6. Choose upgrade, rebuild, feature disablement, or temporary mitigation.
7. Build new images and re-run scanners.
8. Generate new SBOM/provenance and sign the artifact.
9. Deploy the verified digest.
10. Close the finding and update evidence in the Catalog.

### 15.3. When a Plugin Exhibits Anomalous Behavior

- Halt rollouts of the new plugin or version.
- Identify hosts/backends and credentials accessible to the plugin.
- Inspect outbound network traffic, logs, databases, and secret accesses.
- Revoke or rotate potentially exposed credentials.
- Remove or isolate the plugin per change procedures.
- Determine what data was read or exfiltrated.
- Review sibling plugins sharing the same host or database.
- Record package version, integrity, and incident timeline.

Because plugins can run with high privileges inside the Backstage host, incident response must cover secrets and shared resources reachable by that host.

## 16. Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `yarn npm audit` misses transitive dependencies | Missing `--recursive` flag or auditing only current workspace | Use `--all --recursive` and check lockfile |
| CVE appears in undeclared package | Transitive dependency | Run `yarn why` to trace parent package |
| Audit fails without a fixed version | Upstream has not released a fix | Mitigate, replace package, or file time-bound exception |
| Dependency review hides a package | Dependency graph snapshot missing or unsupported ecosystem | Check manifests/lockfiles and dependency submission |
| Plugin Directory marks active yet review fails | Active reflects update cadence, not security approval | Review source, permissions, dependencies, and licenses |
| Backend plugin demands admin token | Overly broad integration design | Create read-only service account or replace integration |
| Backend plugin accesses other teams' data | Missing backend permission/authorization checks | Add permission checks and identity filtering |
| Trivy misses packages inside image | Package manager/format unsupported or multi-stage layout differs | Inspect SBOM, filesystem, and final image |
| Trivy reports numerous OS CVEs | Old base image or unpatched OS packages | Update digest, rebuild, and re-scan |
| Image scan passes yet runtime still shows findings | Deployed image digest differs or scanner DB changed | Compare digests and scan the actual running artifact |
| SBOM does not match image | SBOM built from different run or mutable tag | Bind SBOM to image digest and regenerate evidence |
| Cosign verify fails | Wrong identity/issuer, missing signature, or digest mismatch | Verify signer identity, OIDC issuer, and registry artifact |
| Provenance verification fails | Build platform lacks provenance or policy doesn't trust builder | Check builder identity, predicates, and verification policy |
| Docker digest pinning blocks patches | Digest never updated | Use Dependabot or scheduled base image updates |
| Workflow uses mutable action tags | Non-immutable action reference | Pin full-length commit SHAs or use workflow lockfiles |
| CI passes despite Trivy findings | Missing non-zero `--exit-code` or overly broad ignore rules | Check CLI flags, config, and ignore policy |
| Findings ignored indefinitely | Exceptions lack expiry or owner | Enforce owner, deadline, and periodic reviews |

## 17. Hands-On Exercise for DEVOPS_BACKSTAGE

The Platform team wants to standardize the supply chain for Component `payments-api`. The repository uses Yarn workspaces, includes an internal Backstage integration plugin, and builds into a container image.

Execute in staging:

1. Inventory manifests and lockfiles across root, `packages/app`, `packages/backend`, and the internal plugin.
2. Run `yarn npm audit --all --recursive` and classify direct/transitive dependencies.
3. Run `yarn why` to trace at least one finding.
4. Review license, maintainer, source repository, and install scripts of a new package.
5. Document a dossier for the internal plugin: permissions, endpoints, secrets, network, and data access.
6. Verify the backend plugin enforces authentication and authorization properly.
7. Review the Dockerfile, base image, multi-stage build, user, and secret handling.
8. Pin base images by verified digests and establish a digest update workflow.
9. Scan the repository with Trivy filesystem scanner.
10. Build the image, scan it by digest, and generate a CycloneDX SBOM.
11. Sign the image with Cosign and verify identity/issuer.
12. Generate or collect build provenance and verify builder/source.
13. Update the Catalog entity with owner and links to SBOM, scan report, image digest, and provenance.
14. Create a new Scaffolder template including dependency audits, baseline Dockerfile, and security workflows.
15. Configure required checks to block merges/releases on policy failures.
16. Create a time-bound exception for an unfixable finding and assign an approver.
17. Swap an image tag while keeping old metadata; verify policies catch the digest mismatch.
18. Record remediation times and evidence statuses in the Catalog.

**Verification hints:**

- Lockfiles are key to determining actual resolved dependency versions.
- Audits must span workspaces and transitive dependencies.
- Backstage plugins must be reviewed like high-privilege source packages.
- Plugin Directory `active` status is not a security certification.
- Images should use trusted, minimal, regularly rebuilt base images.
- Digest pinning aids reproducibility but requires a scheduled patch update workflow.
- SBOMs are inventories, not security guarantees.
- Signatures verify artifact/digest and signer identity; provenance describes source and build process.
- Backstage Catalog links findings to owners; CI/CD and deployment platforms enforce policies.

## 18. Production Checklist

### Dependencies and Libraries

- [ ] All workspaces have managed manifests and lockfiles.
- [ ] CI uses immutable installs.
- [ ] Audits cover direct and transitive dependencies.
- [ ] Dependencies with findings are traced to parent packages.
- [ ] Package update and testing workflows exist.
- [ ] Licenses are reviewed against organizational policy.
- [ ] New packages have verified sources, publishers, and maintainers.
- [ ] Install scripts and registries are controlled.
- [ ] GitHub Actions are pinned by full SHA or workflow lockfile.
- [ ] Exceptions have owners, rationales, and expirations.

### Backstage Plugins

- [ ] Plugins have clear source repositories and release histories.
- [ ] Maintainers and maintenance health are reviewed.
- [ ] Dependency graphs are scanned.
- [ ] Licenses are verified.
- [ ] Frontend/backend packages and modules are inventoried.
- [ ] Backend endpoints enforce proper authentication policies.
- [ ] Permissions are checked on the backend/API.
- [ ] Secrets are kept out of frontend bundles and logs.
- [ ] Outbound network and data access scopes are clear.
- [ ] Plugins have internal owners and upgrade plans.
- [ ] High-risk plugins are isolated where needed.

### Container Images and Artifacts

- [ ] Base images come from trusted publishers and remain supported.
- [ ] Base images are pinned by digest.
- [ ] Automated or scheduled digest update processes exist.
- [ ] Dockerfiles use multi-stage builds where appropriate.
- [ ] Runtime images exclude unneeded toolchains.
- [ ] Containers run non-root when supported by the app.
- [ ] No secrets appear in Dockerfiles, layers, or image configs.
- [ ] Images are scanned for vulnerabilities, misconfigurations, and secrets.
- [ ] SBOMs are generated and bound to image digests.
- [ ] Images are signed and signatures verified.
- [ ] Provenance is stored and verified per policy.
- [ ] Deployments use exact scanned and approved digests.

### Backstage Governance and Operations

- [ ] Catalog entities have accurate owners.
- [ ] Security evidence includes links and timestamps.
- [ ] Findings have owners, SLAs, and remediation statuses.
- [ ] Scaffolder templates establish secure baselines.
- [ ] Required checks are protected by branch rules.
- [ ] Exceptions have expirations and reviews.
- [ ] Alerts exist for new findings and stale images.
- [ ] Incident response workflows exist for compromised packages/plugins.
- [ ] Audit trails exist for plugin and dependency approve/reject decisions.

## 19. Key Takeaways

- Software supply chains span source, dependencies, plugins, build tools, images, registries, and deployments.
- Lockfiles determine exact resolved dependencies; audits must include transitive dependencies.
- CVSS is not the sole prioritization signal; assess exploitability, reachability, and exposure.
- Backstage plugins run in a high-privilege environment and are not sandboxed like untrusted code.
- Plugin Directory aids discovery; `active` status is not security certification.
- Base images must be trusted, minimal, and kept updated.
- Digest pinning pinpoints exact artifacts but requires a scheduled patching cadence.
- Trivy scans dependencies, images, misconfigurations, secrets, and licenses.
- SBOMs describe composition; signatures verify digest/signer; provenance describes source and build process.
- Catalog ties findings to owners and evidence; CI/CD and deployment policies enforce decisions.
- Scaffolder establishes secure baselines, while branch protection and runtime policies sustain standards.
- Every exception needs an owner, mitigations, and an expiration date.

## References

1. [Backstage — Threat Model](https://backstage.io/docs/overview/threat-model/) — trust model, operator responsibilities, unsandboxed plugins, and dependency management.
2. [Backstage — Plugin Directory](https://backstage.io/plugins/) — discovering plugins and caveats that community plugins are not fully vetted by the core team.
3. [Backstage — Plugin Directory Audit](https://backstage.io/docs/next/plugins/plugin-directory-audit/) — active/inactive process based on package update activity.
4. [Backstage — Permissions Overview](https://backstage.io/docs/permissions/overview/) — integrating permissions and authorization for plugins.
5. [Backstage — Backend Plugins](https://backstage.io/docs/plugins/backend-plugin/) — secure-by-default, auth policies, and dependency injection in backend plugins.
6. [Yarn — npm audit](https://yarnpkg.com/cli/npm/audit) — auditing workspaces, transitive dependencies, severity, and JSON reports.
7. [Yarn — Security](https://yarnpkg.com/features/security) — auditing, postinstall scripts, and Yarn security mechanisms.
8. [GitHub — Dependency Review](https://docs.github.com/en/code-security/concepts/supply-chain-security/dependency-review) — reviewing dependency changes, vulnerabilities, and licenses in Pull Requests.
9. [GitHub — Dependabot Alerts](https://docs.github.com/en/code-security/concepts/supply-chain-security/about-dependabot-alerts) — detecting vulnerable dependencies and alert limitations.
10. [GitHub — Secure Use Reference](https://docs.github.com/en/actions/reference/security/secure-use) — pinning GitHub Actions by full-length commit SHA and hardening workflows.
11. [Docker — Building Best Practices](https://docs.docker.com/build/building/best-practices/) — trusted base images, multi-stage builds, rebuilding, digest pinning, and Dockerfile hygiene.
12. [Trivy — Filesystem Scanning](https://trivy.dev/docs/latest/guide/target/filesystem/) — scanning dependencies, misconfigurations, secrets, and licenses.
13. [Trivy — Container Image Scanning](https://trivy.dev/docs/latest/guide/target/container_image/) — scanning images and SBOMs.
14. [Trivy — SBOM](https://trivy.dev/docs/latest/guide/supply-chain/sbom/) — generating and using SPDX/CycloneDX SBOMs.
15. [Sigstore — Verifying Signatures](https://docs.sigstore.dev/cosign/verifying/verify/) — verifying image signatures and identity/issuer.
16. [Sigstore — Signing Containers](https://docs.sigstore.dev/cosign/signing/signing_with_containers/) — signing images and creating attestations.
17. [SLSA v1.2 — Build Track Basics](https://slsa.dev/spec/v1.2/build-track-basics) — build provenance assurance levels.
18. [SLSA v1.2 — Build Provenance](https://slsa.dev/spec/v1.2/build-provenance) — provenance structure and input, builder, and output artifact metadata.
