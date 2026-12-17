# Evaluating Ownership, Release Origin, and Required Permission Scope

CI/CD pipelines frequently use many third-party components: actions, reusable workflows, packages, plugins, container images, compilers, build scripts, and analysis services. Each component can introduce code into the build environment, read data, or use credentials granted to the job. Therefore, selecting a component is not just about checking features or popularity. It requires identifying who is responsible, where the code is released from, how releases are verified, and which permissions the component actually needs at runtime.

Within the **Third-Party Components** section of the `DEVSECOPS_PIPELINE_SECURITY` module, this lesson focuses on **evaluating ownership, release origin, and required permission scope**. The module's scope is securing the entire CI/CD pipeline from source code and workflow definitions to runners, dependencies, secrets, and released artifacts. Consequently, every component brought into the pipeline must have an identifiable origin, an accountable person or organization, a reproducible version, appropriate integrity evidence, and access permissions scoped strictly to its task.

## 1. Where Do Third-Party Components Reside in the Pipeline?

A third-party component is software, code, or a service developed or operated by another party and used by the pipeline. It can execute directly within a job or indirectly influence build outputs.

| Component Type | Examples | Potential Impact |
|---|---|---|
| CI action or plugin | Checkout action, upload artifact, scanner, CI server plugin | Runs code in the job, reads tokens and environment variables available to the job |
| Reusable workflow or template | Shared build/test/deploy workflow | Defines jobs, permissions, triggers, and artifact transfer paths |
| Package dependency | npm, PyPI, Maven, NuGet, Go module libraries | Code compiled, packaged, or executed in the application/build |
| Container image | Base image, image scanner, image build tool | Provides the filesystem, binaries, and runtime for the job |
| Compiler and build tool | SDK, compiler, package manager, build plugin | Transforms source into binaries or release artifacts |
| Externally downloaded script and binary | Install script, CLI, release binary | Can run with job permissions and access the environment |
| External service | SaaS scanner, signing service, artifact registry | Receives source/metadata or issues evidence and credentials |

A component does not need administrative privileges to pose a risk. An action running in a job with only `contents: read` can still read source code and other data present in the process. If the job holds secrets or `id-token: write`, code running in the job can attempt to use those permissions. Installing packages with lifecycle scripts can execute code during installation. Build images can contain unexpected binaries or entrypoints.

An inventory must cover both direct dependencies and transitive components. A workflow may declare only one action, yet that action invokes scripts, downloads binaries, or installs other packages. Evaluating only the top-level component name misses underlying executable dependencies.

## 2. Identifying Ownership and Accountability

Display names, icons, download counts, or star counts do not prove publisher identity. Before using a component, determine who is accountable and which channels are used for releases.

Questions to answer:

- **Who is the owner?** An individual account, maintainer team, company, open-source project, or internal organization?
- **Is ownership verified?** Do the repository, package namespace, and documentation links align consistently? Have there been recent ownership transfers?
- **Who has release permissions?** Are there multiple authorized maintainers, review processes, and branch/tag protection?
- **Is the project actively maintained?** Are there security patches, release cadences, changelogs, issue trackers, and clear support policies?
- **Is there a security channel?** Is there a security policy, vulnerability reporting process, and patch disclosure mechanism?
- **Is there single-person dependency risk?** Does a single account hold full publish or release-signing permissions? Is there a succession plan if a maintainer leaves?
- **Are there naming or origin conflicts?** Could the package/action name be confused with another project or official namespace?

For packages, verify the official namespace and registry—for example, the organization owning an npm scope or Maven group/artifact. For actions, inspect the source repository, publishing organization, and action documentation. For images, identify the registry, repository, maintainers, and how digests are published. For binary download tools, use official release pages or registries and verify signatures/checksums according to publisher instructions.

If ownership was recently transferred, a maintainer account was compromised, or the project lacks a reliable release channel, increase review scrutiny and consider deferring adoption. Popularity does not compensate for uncertainty about who can push new code into a component.

## 3. Verifying Release Origin and Integrity

Release origin answers two questions: where is the component fetched from, and how do we verify the received data matches what the owner published?

Distinguish among types of evidence:

- **Official source:** Repository, registry, or release page confirmed by the owner.
- **Immutable version:** Fixed tag or version; even better, a commit SHA or content digest reference.
- **Checksum:** Hash of the downloaded file to detect content differing from a value published through a trusted channel.
- **Signature:** Proof that content was signed by a specific key or identity. Both signer identity and trust policy must be verified.
- **Provenance/attestation:** Evidence describing the source, builder, workflow, and build process for the artifact.
- **SBOM:** Inventory of components contained in an artifact, supporting dependency evaluation and investigation.

Not all evidence answers the same question. A checksum only proves a file matches the retrieved checksum; if both file and checksum came from a compromised channel, matching does not prove a valid publisher. A signature proves content is bound to a trusted signing identity, but does not by itself prove the code is vulnerability-free or non-malicious. Provenance aids build traceability, but requires verifying the builder and attestation generation conditions.

### Minimum Verification Workflow

1. Locate the official source from documentation or owner-verified channels.
2. Confirm the exact namespace, repository, and package/image name to avoid typosquatting or dependency confusion.
3. Select a specific version; prefer commit SHAs or immutable digests for components executed in the pipeline.
4. Compare checksums/signatures against values published via a trusted channel.
5. If provenance exists, verify source repository, commit, builder identity, workflow, and build parameters against organizational policy.
6. Store verified metadata in the inventory or approval record so future upgrades can be compared.

```mermaid
flowchart TD
    A["Propose new component"] --> B["Identify owner and official source"]
    B --> C{"Is source verifiable?"}
    C -->|No| X["Reject or isolate"]
    C -->|Yes| D["Select immutable version"]
    D --> E["Verify checksum, signature, and provenance"]
    E --> F{"Does evidence meet policy?"}
    F -->|No| X
    F -->|Yes| G["Review code, dependencies, and permissions"]
    G --> H{"Is risk acceptable?"}
    H -->|No| X
    H -->|Yes| I["Approve, record in inventory, and use"]
```

## 4. Pinning Versions to Control Change

A mutable reference causes the same workflow file to run different code over time. For example, using the `v3` tag for an action or `latest` for a container image allows the publisher to update content without changing anything in the consuming repository's pull request.

For executable components in the pipeline:

- GitHub Actions: prefer pinning to a reviewed full commit SHA. Keep a comment indicating the human-readable version, while the SHA serves as the fixed reference.
- Container images: use `sha256:...` digests instead of mutable tags.
- Packages: use lockfiles and locked versions; enable integrity/hash verification if supported by the ecosystem.
- Binary releases: pin versions and verify checksums/signatures; do not download binaries from URLs pointing to the latest release in release jobs.
- Reusable workflows: reference a specific repository and commit SHA; review permissions and secrets requested by the called workflow.
- Build tools/SDKs: lock versions and record them in build metadata for reproducibility.

Pinning makes inputs stable and reviewable, but does not replace security updates. A pinned version can still contain vulnerabilities or later be discovered to be malicious. Maintain a process to monitor advisories, evaluate patches, and update pins in a controlled manner.

## 5. Evaluating Permissions the Component Actually Needs

Every component running in a job can inherit that job's capabilities. Therefore, when evaluating an action, plugin, or script, map permissions by actual operations rather than relying on marketing descriptions.

| Component Need | Potentially Required Permissions | Ways to Narrow Scope |
|---|---|---|
| Checkout source | `contents: read` | Grant only to the checkout job; disable credential persistence if unneeded |
| Read private package/registry | Read access to exact namespace | Use read-only tokens scoped to specific packages/projects |
| Publish package | `packages: write` or corresponding registry credential | Separate publish jobs from test jobs; issue token just before publish command |
| Upload SARIF | `security-events: write` and necessary read access | Grant only to the result upload job |
| Call cloud API | OIDC and scoped role | Grant `id-token: write` only to deploy jobs; trust policy scoped by repository/ref/environment |
| Sign artifacts | Permission to request a signing identity | Use a policy-enforced, audited signing service; do not distribute long-lived private keys to all jobs |
| Download external data | Network egress to required endpoints | Allowlist endpoints, verify checksums/signatures, and avoid unpinned code downloads |

If an action requests `contents: write` just to read a repository, investigate why and consider alternatives. If a scanner needs to upload results while also receiving production secrets, separate the functions or split jobs to reduce permissions. If a tool can run in an untrusted job, do not pass unnecessary tokens or credentials.

### Action Permissions Are Not Separate from Job Permissions

In GitHub Actions, composite actions or JavaScript actions run within the job context and can access `GITHUB_TOKEN`, environment variables, the filesystem, and the network allowed to the job. Calling an action in a separate step does not create an independent security sandbox. When permission separation is required, split into separate jobs with appropriate `permissions` and secrets, and pass only verified artifacts between jobs.

For CI server plugins, inspect the service account permissions used by the plugin, as well as access to controllers, credential stores, and agents. For build tools, check whether plugins or extensions execute code inside the build process and can read environment variables.

## 6. Analyzing Transitive Dependencies and Release Chains

A direct package can pull in many transitive dependencies. An action can download binaries at runtime. A build image can rely on another base image. Thus, evaluation must inspect the full dependency tree and release chain.

Useful checks:

- Generate an SBOM or dependency graph to identify direct and transitive components.
- Use lockfiles to freeze versions and verify integrity.
- Scan advisories/CVEs and assess exploitability in actual usage context.
- Monitor changes in maintainers, publish rights, namespaces, and registries.
- Verify base images, build tools, and dependent actions.
- Inspect install scripts/lifecycle hooks to see if they execute code or fetch additional resources.
- Record origins and digests of components included in final artifacts.

A dependency may be safe at approval time but later get hijacked or have a malicious version published. Accordingly, the inventory must retain version, origin, approval date, owner, and consuming artifacts so blast radius can be determined when new advisories emerge.

### Dependency Confusion and Typosquatting

Dependency confusion happens when a package tool mistakenly selects a similarly named package from a public registry instead of an internal registry due to ambiguous source precedence. Typosquatting exploits package names resembling official ones to trick users into installing the wrong package. Reduce risk by:

- Using dedicated namespaces/scopes for internal packages.
- Configuring registries per scope or repository rather than mixing sources indiscriminately.
- Locking package sources and versions in lockfiles.
- Blocking or reviewing new packages not yet on the allowlist where appropriate.
- Checking publishers, release history, and metadata before adding dependencies.
- Avoiding names similar to well-known packages without verifying ownership.

## 7. Evaluating Project Health and Maintainability

A valid source and signature are still insufficient. A project might release legitimately from its official repository yet lack patch maintainers, drop support for the version in use, or have a weak release process.

Project health assessment should include:

- Release frequency and vulnerability remediation turnaround.
- Changelogs, release notes, and version support policies.
- Security policy and private vulnerability reporting channel.
- Branch protection rules, mandatory reviews, and maintainer access management if observable.
- Transparency of dependencies, builds, and release workflows.
- Number of maintainers authorized to release and continuity plans.
- History of security incidents, ownership changes, and project responsiveness.
- Feasibility of moving to an internal fork or alternative component if upstream stops support.

Do not use commit counts or star counts as sole indicators. A low-release project can be stable, while a frequently updated project may still have weak release controls. Base evaluation on component criticality, exposure to sensitive permissions, and the organization's ability to remediate if upstream becomes unresponsive.

## 8. Risk Classification and Acceptance Decisions

Components can be classified by impact level and the privilege level they receive:

| Level | Characteristics | Examples | Pre-Use Requirements |
|---|---|---|---|
| Low | Executes no code, receives no sensitive data, has no write permissions | Static documentation or metadata files from verified sources | Basic origin and license check |
| Medium | Runs in restricted jobs, only reads source or dependencies | Formatters, linters, scanners in jobs without secrets | Verify publisher, pin version, review dependencies and permissions |
| High | Can read secrets, request OIDC, write packages, or affect release artifacts | Publish/sign/deploy actions, privileged build plugins | Deep code review, immutable pinning, provenance/signatures, least privilege, approval, and audit |
| Very High | Controls runners, admin credentials, signing keys, or production | CI controller plugins, provisioning tools, runner management agents | Architecture review, separation of duties, testing, change control, and enhanced monitoring |

An acceptance decision must explicitly record:

- Component and version/digest.
- Verified owner and release origin.
- Specific task in the pipeline.
- Permissions, secrets, network, and data accessible to the component.
- Checked checksum/signature/provenance evidence.
- Vulnerability and dependency review results.
- Approver, approval date, and next review date.
- Revocation or replacement conditions if owner, source, or release process changes.

If the release origin cannot be verified or required permissions cannot be bounded, do not place the component in release jobs. Isolate it for further evaluation or choose another component meeting the same functionality with lower risk.

## 9. Example: Pinning Actions and Scoping Permissions per Job

The GitHub Actions example below separates verification from publishing. Actions use full placeholder SHAs; replace them with reviewed commit SHAs before actual use. Script names merely illustrate project workflow steps.

```yaml
name: package

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<40_HEX_COMMIT_SHA>
        with:
          persist-credentials: false

      - name: Install locked dependencies
        run: ./ci/install-locked-dependencies.sh

      - name: Test and scan
        run: ./ci/test-and-scan.sh

      - name: Build package
        run: ./ci/build-package.sh

      - name: Upload candidate
        uses: actions/upload-artifact@<40_HEX_COMMIT_SHA>
        with:
          name: candidate
          path: dist/

  publish:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: verify
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write
    steps:
      - uses: actions/download-artifact@<40_HEX_COMMIT_SHA>
        with:
          name: candidate
          path: dist/

      - name: Verify candidate digest and provenance
        run: ./ci/verify-candidate.sh dist/

      - name: Publish approved package
        run: ./ci/publish-package.sh dist/
```

Points to review:

1. Checkout, upload, and download actions are pinned to inspected commit SHAs. SHAs must be verified against the source repository and expected version.
2. The `verify` job has only `contents: read`. It runs dependency installation, testing, scanning, and building without package write permissions.
3. The `publish` job runs only after `verify` succeeds and on pushes to `main`. Branch protection and workflow review must be configured separately; the `if` condition is not the sole security boundary.
4. Only the `publish` job receives `packages: write`. If the registry uses separate credentials, pass them only to the publish command.
5. Candidate artifacts undergo digest and provenance verification before publishing. Production workflows must ensure downloaded artifacts originate from the approved repository, run, and commit.
6. Placeholder SHAs and scripts are illustrative; before adoption, review the code, release origin, dependencies, and actual permissions of each action/script.

This example demonstrates combining component evaluation with job permissions. A pinned action can still contain malicious code; least privilege reduces blast radius if a component is compromised. A job with package write permissions still requires environment protection, approvals, and audit logging.

## 10. Managing Component Changes and Updates

Pinning establishes exact inputs but creates responsibility for monitoring and updating. Do not automatically upgrade all dependencies to the latest version in release jobs without review.

A controlled update process:

1. Monitor security advisories, upstream announcements, and ownership changes.
2. Identify affected components, versions, and artifacts using inventory/SBOMs.
3. Evaluate the new release: publisher, source, changelog, dependencies, signatures, and provenance.
4. Create a pull request updating pins/lockfiles; require review for high-privilege actions, plugins, and tools.
5. Run tests, scanners, license checks, and provenance verification on the new inputs.
6. Approve and update the pin in the repository; record justification and evidence.
7. If a malicious version is detected, block or revoke the version, purge from allowlists/caches as needed, and rebuild affected artifacts.

For high-privilege components, consider using an allowlist of approved versions and a cooling-off period before adopting new releases. For critical vulnerabilities, emergency procedures should shorten review timelines while keeping origin verification and evidence intact.

## 11. Auditing and Responding When a Component Is Compromised

When an action, package, plugin, or image is found to be compromised, quickly determine where it was used and which artifacts were affected. The inventory should record:

- Name, type, version, digest/commit SHA, and namespace.
- Owner/publisher, source repository, and release registry.
- Workflows/jobs using the component and granted permissions.
- Transitive dependencies, base images, or downloaded binaries.
- Onboarding date, approver, and verification evidence.
- Associated artifacts, releases, and deployment environments.

During an incident:

1. Block the affected version or release source from new workflows.
2. Identify runs that downloaded or executed the component, along with permissions and secrets held by those jobs.
3. Inspect logs, artifact digests, provenance, registries, and executed actions.
4. Revoke potentially accessed tokens/credentials; inspect cloud/API audit logs.
5. Delete or quarantine affected artifacts; rebuild from verified sources and dependencies.
6. Re-run security gates, generate new provenance, and release only after approval.
7. Update allowlists, pins, policies, and review processes to prevent recurrence.

Do not assume an artifact is clean just because the build succeeded. If a component capable of modifying outputs ran in a job, artifacts produced during the exposure window must be re-evaluated using digests and provenance.

## 12. Third-Party Component Approval Checklist

- **Owner:** Are the owner, maintainers, and security contact channel identified?
- **Source:** Are the repository, registry, namespace, and download source official channels?
- **Release:** Is the version immutable? Are checksums/signatures/provenance present and signer/builder identities verified?
- **Maintenance:** Are changelogs, patches, a security policy, and responsiveness present?
- **Dependencies:** Have direct/transitive dependencies, install scripts, and externally downloaded binaries been inspected?
- **Permissions:** Which read, write, secret, OIDC, network, and filesystem permissions does the component truly require?
- **Isolation:** Does it run in a separate job with least privilege and an appropriate runner?
- **Pinning:** Are actions pinned by SHA, images by digest, and packages locked by version/hash?
- **Admission:** Are reviews, allowlists, and approvers enforced for high-privilege components?
- **Audit:** Does the inventory link owners, versions, digests, workflows, jobs, and artifacts?
- **Updates:** Is there a process for monitoring advisories, upgrading pins, and revoking compromised versions?

Security gates should reject components with unverifiable origin, publisher, or version; missing integrity evidence per policy; excessive permission requests; or unaccepted vulnerabilities. Exceptions must state the owner, justification, scope, compensating controls, and re-evaluation deadline.

## Conclusion

Evaluating third-party components connects three questions: who is accountable, where does the release come from, and what permissions does that code need when running in the pipeline. Verifying owners and official sources, pinning immutable versions, checking signatures/provenance, inspecting transitive dependencies, and scoping permissions per job reduce risk from hijacked or tampered components. Inventories, update reviews, and artifact audits enable the organization to know which components participated in producing a release and respond when upstream changes or is compromised.
