# Container build

## Learning objectives

After this lesson, you can:

- Explain container builds and identify the components forming the build process attack surface.
- Inventory Dockerfiles, build contexts, base images, packages, build tools, plugins, caches, runners, and registries.
- Reduce the risk of embedding secrets, sensitive source files, or unnecessary artifacts into image layers.
- Select base images and dependencies with clear provenance, versions, and support lifecycles.
- Design multi-stage builds, non-root runtimes, and least-privilege build runners.
- Protect build arguments, environments, build secrets, caches, and network access.
- Control pipelines when processing pull requests or untrusted sources.
- Produce traceable artifacts using digests, SBOMs, provenance, and signatures.
- Apply image checks, policy gates, promotions, and release verification.
- Test container builds within an approved scope and investigate when artifacts show signs of tampering.

## 1. What is a container build?

A **container build** is the process of transforming source code, dependencies, build configurations, and base images into a container image capable of running on a container runtime. The process is typically defined by a Dockerfile or other build specification and executed by Docker BuildKit, Buildah, Kaniko, Podman/Buildah, Buildpacks, or platform build services.

Generated images may contain application binaries, runtimes, system libraries, packages, scripts, and metadata. Images are then pushed to registries, scanned, signed, promoted across environments, and deployed to servers or Kubernetes.

Container builds are a critical part of the **development and CI/CD attack surface**. Build systems typically access source repositories, package registries, signing services, cloud identities, and artifact registries. If Dockerfiles, dependencies, build runners, or pipelines are controlled, attackers can inject code into images and distribute it across multiple environments.

### 1.1. Why are build pipelines targets?

A trusted image can run with substantial privileges and network access in production. Attackers do not necessarily need to breach production directly; they can seek to alter source, dependencies, build scripts, base images, caches, or artifacts before the image is released.

Common risks include:

- Secrets embedded into image layers or build logs.
- Dependencies or base images substituted.
- Build caches poisoned or shared across untrusted pipelines.
- Build runners compromised and used as stepping stones.
- Artifacts tampered with after testing.
- Images containing unnecessary tools, packages, or files.
- Images built from unreviewed sources or untrusted pull requests.
- Registries allowing tag pushes/overwrites outside policy.
- Release pipelines deploying an image different from the tested image.

### 1.2. Build artifacts are trust boundaries

A container image is not merely an output file. It is an artifact carrying code, dependencies, and configurations into runtime. Images must trace back to source commits, build processes, builder identities, base images, dependencies, and check results.

## 2. Container build flow and trust boundaries

A build flow typically involves these components:

~~~text
Developer / Pull request
          |
          v
Source repository
          |
          v
CI workflow + build definition
          |
          v
Isolated build runner
    |       |        |
    |       |        +--> Secret provider
    |       +-----------> Package registries
    +-------------------> Base image registry
          |
          v
Container builder / cache
          |
          v
Image artifact
          |
          v
Scan + SBOM + provenance + signature
          |
          v
Trusted container registry
          |
          v
Deployment pipeline / runtime
~~~

### 2.1. Trust boundaries to identify

- Developer workstations and source repositories.
- Pull requests from internal or external contributors.
- Branch protections, reviewers, and CI workflows.
- Build runners and container builders.
- Base image registries and package registries.
- Secret managers and signing services.
- Build caches and intermediate layers.
- Artifact registries and image promotion.
- Deployment pipelines and runtime clusters.

### 2.2. Threat modeling questions

- Who can modify Dockerfiles, build scripts, or pipelines?
- With which secrets or cloud credentials does the build run?
- Do runners have access to Docker sockets, host filesystems, or metadata endpoints?
- Does the build context contain `.env`, keys, credentials, or unnecessary local files?
- Where are base images and packages fetched from?
- Are caches shared across branches/repositories/tenants?
- Are artifacts bound to digests and provenance?
- Can tags be overwritten after scanning?
- Do production deployments verify the exact approved digest?

## 3. Inventorying build systems and dependencies

Securing container builds begins with knowing which components can influence images.

### 3.1. Components to inventory

- Dockerfiles and build specifications.
- Build contexts and `.dockerignore`.
- Base images and image digests.
- OS package managers and package sources.
- Language runtimes and dependency managers.
- Compilers, linkers, build tools, and plugins.
- BuildKit/Buildah/Kaniko or other builders.
- CI runners, agents, and runner images.
- Build caches and intermediate artifacts.
- Secret providers and workload identities.
- Image registries, signing keys, and attestation services.
- SBOMs, vulnerability scanners, and policy gates.

### 3.2. Minimum inventory

For each build pipeline, record:

- Repository, owner, and branch/environment.
- Build workflow and Dockerfile path.
- Builder/tool versions.
- Runner type, isolation mode, and privileges.
- Base image name, version, and digest.
- Dependency lockfiles and package registries.
- Granted secrets/identities and scopes.
- Cache backend and sharing policy.
- Output image name, tags, and digests.
- Scan/SBOM/provenance/signature status.
- Registry destination and promotion policy.
- Deployment consumers and runtime environments.

### 3.3. Do not overlook builds outside primary CI

Some images are created on laptops, self-managed runners, release scripts, notebooks, or vendor systems. If such artifacts reach production, they belong to the same supply chain and must be inventoried. Prohibit out-of-process build paths lacking owners and equivalent evidence.

## 4. Build contexts and `.dockerignore`

The build context is the set of files accessible to the builder during a build. Overly broad contexts can send sensitive data to the builder, raise secret exposure risk, and hinder build reproducibility.

### 4.1. Limiting the context

Include only files needed for building. Exclude:

- `.env` and local configuration files.
- Private keys, certificate private material, and credentials.
- `.git` if not needed for building.
- Logs, dumps, backups, and temporary files.
- Unnecessary local caches and dependency caches.
- Test data containing PII or production data.
- Artifacts built locally on developer machines.
- Unrelated editor/OS files.

Example `.dockerignore`:

~~~text
.git
.env
.env.*
*.pem
*.key
*.p12
*.pfx
secrets/
credentials/
*.log
*.dump
coverage/
node_modules/
.venv/
__pycache__/
~~~

Adjust the list per project. Do not exclude lockfiles or required source solely to shrink the context.

### 4.2. Build contexts from repositories

Prefer cleanly checked-out contexts from identified commits. Avoid building from full workstation directories that may hold secrets or unreviewed files.

### 4.3. Remote build contexts

If the builder fetches source from remote URLs or repositories, verify the repository, ref/commit, and access source. Do not let untrusted requests or parameters dictate arbitrary contexts.

### 4.4. Inspecting the context

CI can inspect the list of files in the build context and block sensitive patterns. Secret scanning should run prior to building as well as on artifacts where appropriate. `.dockerignore` is a mitigation layer, not a substitute for secret controls at source and pipelines.

## 5. Dockerfiles and build instructions

A Dockerfile is code executed during building. An instruction can download files, run shells, install packages, write artifacts, or access networks.

### 5.1. Reviewing each instruction

Inspect:

- **FROM:** base image origin and digest.
- **COPY/ADD:** which files enter layers.
- **RUN:** commands, scripts, and package sources.
- **ARG/ENV:** values that may persist or leak.
- **USER:** process privileges during build/runtime.
- **WORKDIR:** paths and filesystem permissions.
- **EXPOSE:** port metadata, not a firewall.
- **ENTRYPOINT/CMD:** runtime executables and arguments.
- **ONBUILD:** instructions that may execute in downstream images.

### 5.2. Restricting shells and remote scripts

Avoid downloading unverified scripts and executing them directly. When downloading artifacts, use approved sources, pin versions, verify checksums or signatures, and review scripts. Never interpolate inputs from pull requests into shell commands.

### 5.3. Purposeful build instructions

Clean up package manager caches and temporary files within the same layer when needed to reduce size and residual data. However, deleting files in a subsequent layer does not remove data from prior layers. Never place secrets into a layer and attempt to delete them in a later instruction.

### 5.4. Do not use builds to mutate production state

Builds should produce reproducible artifacts. Do not let Dockerfiles alter production databases, grant cloud permissions, or perform operational actions outside build scope. Those actions require dedicated pipelines and identities.

## 6. Base images and image provenance

Base images dictate many foundational components of final images: OS packages, libc, shells, runtimes, certificate stores, and system tools.

### 6.1. Selecting base images

- Use images from organization-approved publishers/registries.
- Prefer minimal images suited to the application.
- Check support lifecycles and security update cadence.
- Avoid images lacking clear owners or release schedules.
- Never use the `latest` tag as a production reference.
- Pin digests to fix input image contents.
- Verify platform/architecture and variants.

### 6.2. Tags and digests

Tags are mutable reference names. Digests identify exact image contents. Using digests ensures builds and deployments reference the exact inspected artifact.

Syntax example:

~~~dockerfile
FROM registry.example.internal/runtime:1.2@sha256:<APPROVED_DIGEST>
~~~

The digest in the example is a placeholder. Obtain real digests from verified registries and promotion workflows; never copy illustrative values into production.

### 6.3. Updating base images

Digest pinning aids reproducibility but can retain outdated images. Track advisories and rebuild when patches arrive. Maintain processes to update base images, test compatibility, and roll out changes.

### 6.4. Distroless and minimal images

Minimal images reduce unnecessary packages and tools that could be abused, yet do not eliminate vulnerabilities inside runtimes or application dependencies. Ensure safe observation and debugging mechanisms without adding shells/tools into production images.

## 7. Dependencies and package supply chain

Builds typically fetch dependencies from external registries or repositories. Substituted dependencies or hijacked packages can introduce malware into images.

### 7.1. Lockfiles and version pinning

- Use lockfiles for supported package managers.
- Review dependency tree modifications.
- Pin versions or digests per ecosystem.
- Avoid overly broad version ranges in production builds.
- Do not adopt dependencies of unclear origin solely because names look suitable.
- Check for package typosquatting and dependency confusion.
- Track EOL or abandoned packages.

### 7.2. Package registries

Prefer managed internal registries/proxies. Control namespaces, upstreams, credentials, and publish permissions. Restrict builds from fetching packages directly from unverified URLs.

### 7.3. Integrity verification

Use ecosystem-provided checksums, signatures, or integrity metadata. Verify downloaded artifacts match approved versions. Do not treat checksums obtained from the same untrusted source as independent proof.

### 7.4. Native dependencies

Inventory OS packages, shared libraries, codecs, and native extensions. Dependencies may exist inside images even without appearing in language manifests. SBOMs and image scans must cover these components.

### 7.5. Build reproducibility

Builds may depend on timestamps, networks, locales, environments, or mutable packages. Record builder versions, dependencies, base digests, and build parameters to support reproducibility and forensics.

## 8. Secrets during the build process

Builds may need credentials to fetch private dependencies, sign artifacts, or push images. Secrets can persist inside layers, caches, logs, or intermediate artifacts.

### 8.1. Do not use `ARG` or `ENV` to pass secrets

Build arguments and environment variables can appear in metadata, image history, logs, or build state depending on tooling. Never use them as channels for persistent secrets.

### 8.2. BuildKit secret mounts

With builders supporting BuildKit, temporary secrets can be provisioned to a single instruction:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM approved-builder-image@sha256:<APPROVED_DIGEST>

RUN --mount=type=secret,id=package_token \
    package-manager-command --config-auth-from /run/secrets/package_token
~~~

This is an illustrative pattern; commands and paths depend on the package manager. Secret mounts do not guarantee safety if the command prints the secret, copies it into a layer, or writes it to caches/outputs.

### 8.3. SSH mounts

When cloning private repositories is needed, use SSH agent forwarding or builder-supported temporary credential mounts. Never `COPY` private keys into images or contexts.

### 8.4. Secret scoping

- Provision secrets only to jobs requiring them.
- Do not grant production secrets to untrusted pull requests.
- Separate credentials for reading packages from credentials for pushing images.
- Use short-lived tokens and read-only permissions where appropriate.
- Redact logs and disable shell tracing when handling secrets.
- Revoke/rotate if secrets may have been exposed.

### 8.5. Inspecting layers and caches

If a secret was ever written to a layer, deleting it in a subsequent layer does not remove the prior copy. Publish a new image and rotate the secret. Inspect build caches, intermediate images, artifacts, and logs; purge copies per retention policies without treating cleanup as a substitute for credential revocation.

## 9. Multi-stage builds and image minimization

Multi-stage builds separate compile/test environments from runtime. This prevents shipping compilers, package managers, and build credentials into the final image unnecessarily.

### 9.1. Multi-stage example

~~~dockerfile
FROM approved-builder@sha256:<BUILDER_DIGEST> AS build
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM approved-runtime@sha256:<RUNTIME_DIGEST>
WORKDIR /app
COPY --from=build /src/dist ./dist
USER 10001:10001
ENTRYPOINT ["./dist/server"]
~~~

The example uses placeholder digests and illustrative commands. Projects must choose suitable runtimes, dependencies, and users. Never `COPY` entire build directories containing source, test fixtures, credentials, or unnecessary artifacts.

### 9.2. Minimizing runtime

- Retain only required runtime dependencies.
- Omit compilers, debuggers, and package managers when unnecessary.
- Exclude test keys, sample credentials, or local configs.
- Minimize executables and writable paths.
- Copy only files needed by the application.
- Run under a non-root user.
- Use read-only root filesystems where supported by the application.

### 9.3. Build artifact promotion

Build once and promote the identical image digest through staging and production. Never rebuild separately for production using different dependencies or base images. Environment configurations should be injected at deploy time via managed mechanisms rather than baked into images.

## 10. Build runners and builder isolation

Build runners execute code from repositories, dependencies, and scripts. Therefore, runners must be treated as environments susceptible to compromise.

### 10.1. Runner privileges

- Avoid privileged runners when unnecessary.
- Never mount the host Docker socket into untrusted jobs.
- Avoid broad host filesystem or host namespace privileges.
- Use rootless builders or builder isolation where appropriate.
- Separate production runners from runners processing pull requests/forks.
- Restrict cloud roles and registry credentials.
- Recycle runners after jobs where required by the model.

### 10.2. Runner isolation

Use ephemeral runners or isolated build environments. Prevent untrusted jobs from reading other jobs' workspaces, caches, tokens, or processes. Control runner registration tokens and permissions to edit runner configurations.

### 10.3. Build service accounts

Each pipeline/job needs its own identity. Build jobs typically need only to pull dependencies and push artifacts to specific repositories. Never grant `cluster-admin` or production runtime permissions merely because a pipeline builds images.

### 10.4. Metadata endpoints

Runners executing on cloud VMs may reach instance metadata. Restrict instance role privileges, block unnecessary metadata access, and prefer workload identities for registries/signing. Prevent untrusted build scripts from obtaining node credentials.

### 10.5. Build daemons and sockets

Docker sockets can grant high-level control over the daemon/host. Do not treat sockets as harmless utility files. If a builder service is needed, use dedicated endpoints and identities, restricting privileges, networks, and workloads allowed to submit builds.

## 11. Pull requests and untrusted sources

Pull requests from forks or external contributors can alter Dockerfiles, scripts, and pipelines. Running them with production secrets poses severe risk.

### 11.1. Separating pipelines by trust level

- Untrusted pull requests: run lint/test/build without sensitive secrets.
- Reviewed branches: may use restricted credentials to fetch dependencies.
- Protected branches: build release artifacts per policy.
- Production promotion: requires approval and artifact verification.

### 11.2. Workflow permissions

Scope CI token permissions per job. Do not grant repository write, deploy, or secret access to workflows needing only to run tests. Control trigger events, reusable workflows, and actions/plugins used.

### 11.3. Pipeline definitions

Review changes to workflows, Dockerfiles, and scripts. Protect branches using CODEOWNERS or equivalent approval mechanisms for build and release files. Prevent pull requests from modifying policy gates and running with elevated privileges.

### 11.4. Caches across trust boundaries

Do not share writable caches between untrusted pull requests and release builds. Caches can contain substituted artifacts or sensitive data. Separate cache namespaces, read/write permissions, and lifecycles.

## 12. Network access during builds

Builds often need network access to fetch base images, packages, and source. Overly broad networks increase exfiltration risk or loading malicious dependencies.

### 12.1. Egress allowlists

Allow only necessary registries, package sources, and services. Use managed proxies or mirrors where appropriate. Prevent build jobs from arbitrarily accessing production control planes or internal admin services.

### 12.2. DNS and package sources

Protect DNS resolvers, registry endpoints, and TLS validation. Do not disable certificate verification to work around temporary failures. Verify redirects and download hostnames.

### 12.3. Do not download arbitrary scripts

Avoid piping `curl` to shell or downloading unpinned scripts. If scripts are necessary, retrieve them from approved repositories/registries, review contents, and verify integrity prior to execution.

### 12.4. Reproducible network inputs

Pin package versions and base digests. For builds requiring high reproducibility, use controlled dependency mirrors or archived artifacts instead of relying on mutable remote sources.

## 13. Build caches and intermediate artifacts

Build caches accelerate builds, but can store source, dependencies, outputs, or sensitive data.

### 13.1. Cache poisoning

If an untrusted pipeline can write caches read by trusted release pipelines, attackers can try injecting bad artifacts into subsequent builds. Separate caches by repository, branch, and trust level; protect write permissions and verify contents upon restore.

### 13.2. Cache confidentiality

Caches can contain private packages, source, or intermediate outputs. Restrict access and retention; never share caches containing secrets across tenants/jobs.

### 13.3. Intermediate images/layers

Intermediate stages can hold compilers, source, or sensitive files. Never push intermediate images publicly or grant broad read access. Verify builder cleanup and retention.

### 13.4. Cache busting is not integrity

Changing cache keys or forcing rebuilds does not prove dependencies are trustworthy. Verify origins and digests of used artifacts.

## 14. Non-root, filesystems, and runtime boundaries

Container builds must produce images with secure runtime configurations. Build-time users and runtime users can differ.

### 14.1. Non-root users

Specify `USER` with an unprivileged UID/GID for application processes whenever possible. Check file ownership and writable directories so the application still operates properly. Do not rely on fixed UIDs if platforms require arbitrary UIDs without testing.

### 14.2. Filesystem permissions

- Restrict writable files.
- Keep secrets out of the image filesystem.
- Use appropriately permissioned temporary directories.
- Protect executables and entrypoints.
- Prevent applications from overwriting immutable binaries or configs.
- Use read-only root filesystems where supported.

### 14.3. Linux capabilities and privileges

Images do not dictate all runtime privileges, yet can support non-root execution and avoid requesting unnecessary capabilities. Deployment policies should drop capabilities, disallow privileged mode, and restrict host namespaces.

### 14.4. Healthchecks and entrypoints

Review healthchecks/entrypoints to avoid leaking information, running unnecessary shells, or causing side effects on container startup. Never embed credentials directly in command lines.

## 15. SBOMs, provenance, and image signing

Images require evidence of composition and origin for pre-release verification.

### 15.1. SBOMs

Software Bill of Materials lists packages and dependencies within an image. SBOMs help identify affected images when new advisories emerge.

- Generate SBOMs bound to image digests.
- Cover OS packages and application dependencies.
- Record SBOM format/version and generating tool.
- Store alongside release artifacts or in artifact metadata systems.
- Update when images are rebuilt.

SBOMs do not prove images are safe; they provide an inventory for risk management.

### 15.2. Build provenance

Provenance records source repository/commit, builder, build parameters, dependencies, and artifact creation processes. Use attestations conforming to appropriate standards such as SLSA provenance or equivalent formats.

Protect signers and attestation identities. Never let untrusted jobs issue provenance treated as trusted releases.

### 15.3. Image signing

Sign images or digests using organization-approved mechanisms. Signing keys must be protected in KMS/HSM or appropriate signing services; pipelines may only request signing for policy-compliant artifacts.

### 15.4. Pre-deploy verification

Deployment pipelines must verify:

- Image digest matches the approved artifact.
- Signature is valid and signer is trusted.
- Provenance indicates an allowed source/branch/builder.
- SBOM and vulnerability policies meet baseline.
- Artifact was not modified after scanning/signing.

Do not verify tags alone. Tags can be updated to point to different digests.

## 16. Vulnerability scanning and policy gates

### 16.1. Multi-layer scanning

- Base images and OS packages.
- Application dependencies.
- Native libraries and runtimes.
- Secrets inside layers.
- Malware or anomalous artifacts using appropriate tools.
- Dockerfiles/misconfigurations.
- SBOMs and provenance.

### 16.2. Prioritizing findings

Do not rely solely on CVSS. Assess whether the image is deployed, packages are reachable, exploits exist, services are publicly exposed, and processes hold high privileges.

### 16.3. Policy gates

Define release-blocking criteria, such as vulnerabilities above threshold, secret findings, unsigned images, or missing provenance. Exceptions require owners, justifications, scopes, expiries, and mitigations.

### 16.4. Scans are not absolute guarantees

Scanners can miss coverage or yield false positives. Combine with inventories, patch management, code reviews, runtime controls, and verification. Never use "scan passed" as sole proof an image is vulnerability-free.

## 17. Registries, tags, and artifact promotion

Registries store and distribute images. Push/pull permissions and tag policies directly affect release integrity.

### 17.1. Registry access

- Separate push, pull, delete, and admin permissions.
- Restrict repositories by team/service.
- Enable authentication and TLS.
- Prohibit anonymous pushes to internal repositories.
- Protect robot accounts and deploy tokens.
- Audit tag, manifest, and delete operations.

### 17.2. Immutable tags and digests

Enable tag immutability if supported by the registry. Release deployments should reference digests. Do not use tags like `stable` or `latest` as proof of immutability.

### 17.3. Promotion

Promote identical digests from build to staging then production. Each environment enforces its own approval policy, while the artifact is never rebuilt or silently altered.

### 17.4. Retention and deletion

Manage retention around releases, rollbacks, and compliance. Do not delete images needed for incident response or rollbacks until verified replacements exist. Deleting old artifacts requires auditing and scoping.

## 18. Reproducibility, provenance, and release governance

### 18.1. Reproducible builds

Fix base digests, dependencies, builder versions, locales, timezones, and build parameters where possible. Limit fetching mutable dependencies and unnecessary timestamps. Record input sources.

### 18.2. Build manifests

Each release should record metadata:

- Source commit and repository.
- Dockerfile/build definition digest.
- Base image digest.
- Dependency lockfile digest.
- Builder/tool versions.
- Build run ID and identity.
- Output image digest.
- SBOM, provenance, and signature references.
- Scan/policy results.
- Approval and promotion events.

### 18.3. Release approvals

Production releases require clear policies: who approves, which artifact, which environment, and what validity window. Approvals bind to exact digests and evidence; never approve a mutable tag.

### 18.4. Rollbacks

Retain known-good image digests alongside provenance. Rollbacks must verify images remain trusted and compatible with current schemas/data. Never roll back by pulling unverified old tags.

## 19. Logging, monitoring, and incident response

### 19.1. Events to record

- Source commit, repository, and workflow run.
- Actor, runner identity, and builder version.
- Base image and dependency digests.
- Secret access events (without recording values).
- Build start/end, status, and artifact digest.
- Cache sources/namespaces and restore events.
- Scan, SBOM, provenance, and signature results.
- Registry pushes, tag updates, deletions, and promotions.
- Policy exceptions and approvals.
- Deployment digests and runtime observations.

### 19.2. Alertable indicators

- Build runners running privileged or with Docker sockets outside policy.
- Untrusted pull requests receiving secrets.
- Unusual changes to base images or dependency sources.
- Caches shared across trust boundaries.
- Images pushed by identities outside release pipelines.
- Production tags overwritten.
- Artifacts missing SBOMs/provenance/signatures.
- Build outputs containing secrets.
- Production deploy digests differing from scanned artifacts.
- Changes to workflows or branch protections.

### 19.3. Responding to suspected image compromise

1. Identify image digest, tags, repository, and active deployments.
2. Halt promotion/deployment of affected images.
3. Preserve redacted build logs, provenance, SBOMs, and registry audits.
4. Identify input source commit, workflow, runner, and dependencies.
5. Revoke secrets/tokens potentially accessed by the job.
6. Inspect caches, intermediate artifacts, and image layers.
7. Rebuild from verified source/base/dependencies on clean runners.
8. Sign and publish new digests per policy.
9. Identify workloads that ran suspected images and assess impact.
10. Revoke tags/digests from deployment channels per procedure, retaining needed evidence.
11. Fix pipeline, runner isolation, or registry policies causing the incident.
12. Verify deployments use only approved digests.

## 20. Scoped container build testing

Testing must define repositories, workflows, builders, registries, images, and environments. Use mock secrets and test artifacts; never deliberately expose production credentials or alter production images out-of-plan.

| Category | Verification cases | Expected outcomes |
|---|---|---|
| Build context | `.env`, keys, logs, or local files present in context | Excluded or build blocked |
| Dockerfile | Instructions downloading/running unverified scripts | Flagged in review or blocked by policy |
| Base image | Mutable tags or unapproved digests | Release build blocked |
| Dependencies | Lockfile/package source changes | Diff reviewed and integrity verified |
| Secrets | Build needs private package credentials | Temporarily mounted; absent from layers/logs |
| Layers | Mock secret injected into a layer | Scanner detects; promotion blocked |
| Multi-stage | Unneeded compilers/test artifacts at runtime | Absent from final image |
| Runners | Untrusted job accesses host socket/secrets | Prevented |
| Pull requests | Fork workflow requests production secrets | Denied |
| Caches | Untrusted job writes release cache | Segregated or rejected |
| Networking | Build contacts non-allowlisted destinations | Blocked |
| User/permissions | Runtime image runs as root outside policy | Policy gate warns/blocks |
| SBOMs | Image missing dependency inventory | Release fails baseline |
| Provenance | Source/builder outside trust policy | Attestation rejected |
| Signing | Unsigned image or untrusted signer | Deployment blocked |
| Registry | Release tag overwritten | Blocked/audit alerted |
| Promotion | Staging and production use different digests | Promotion rejected |
| Vulnerabilities | Findings exceed policy | Promotion blocked or exception required |
| Reproducibility | Builds from same source show unexpected input/output differences | Evidence available for investigation |
| Incidents | Revoked image | Deploy pipeline rejects that digest |

### 20.1. Post-change testing

Re-evaluate when:

- Changing Dockerfiles, build contexts, or `.dockerignore`.
- Changing base images, runtimes, package managers, or builders.
- Changing dependency lockfiles or registries.
- Changing secret providers or build secret mechanisms.
- Changing CI runners, workflow permissions, or triggers.
- Changing cache backends or cache namespaces.
- Changing registries, tag policies, signing keys, or provenance.
- Changing scan policies or deployment verification.
- Changing platforms/architectures or multi-stage outputs.

Bind every finding to repository, commit, workflow, runner, image digest, dependencies, policy, evidence, and retest results.

## 21. Example: building an API service image

An API team needs to build images from a repository, fetch private packages, run tests, and publish images for Kubernetes deployment.

### 21.1. Risky design

- Build context is the entire workstation directory, including `.env`.
- Dockerfile uses a base image with a mutable tag.
- Private package token is passed via `ARG`.
- Build runner uses privileged mode and mounts the host Docker socket.
- Fork pull requests run workflows authorized to read secrets.
- Caches are shared between PRs and releases.
- Final image retains compilers, test source, and package managers.
- Images deploy via the `latest` tag.
- No SBOM, provenance, or signatures exist.

A controlled pull request or dependency can expose tokens, swap images, or produce untrusted artifacts.

### 21.2. More secure design

- Check out identified commits and constrain build contexts via `.dockerignore`.
- Use approved base images, pin digests, and update on schedule.
- Use lockfiles and managed package registries.
- Provision temporary package tokens via secret mounts solely for the build step.
- Separate untrusted PR workflows from release workflows holding secrets.
- Use appropriate ephemeral/rootless builders without mounting host Docker sockets.
- Separate caches by trust level.
- Multi-stage builds copy only required runtime artifacts.
- Run final images under a non-root user.
- Generate SBOMs, provenance, and sign digests.
- Enforce scans and policy gates prior to promotion.
- Promote the exact same digest across staging and production.
- Deployments verify signatures/provenance and use digests.

### 21.3. Reference flow

~~~text
Protected source commit
         |
         v
Context + secret scan
         |
         v
Isolated builder
         |
         +--> Approved base image digest
         +--> Locked dependencies
         +--> Ephemeral build secret
         |
         v
Multi-stage final image
         |
         v
Image scan + SBOM + provenance
         |
         v
Sign image digest
         |
         v
Trusted registry
         |
         v
Verify + promote same digest
         |
         v
Deployment
~~~

### 21.4. Layered controls

| Layer | Controls |
|---|---|
| Source | Protected branches, Dockerfile/workflow reviews |
| Context | `.dockerignore`, secret scans, and clean checkouts |
| Dependencies | Lockfiles, registries, and digests/integrity |
| Secrets | Ephemeral secret mounts, scoping, and rotation |
| Runners | Ephemeral/rootless isolation, no host sockets |
| Images | Multi-stage, minimal runtime, non-root |
| Evidence | SBOMs, provenance, signatures, and scans |
| Registry | RBAC, immutable tags, and auditing |
| Release | Approvals, digest verification, and promotion |

## 22. Common mistakes

- **Scanning only final images:** misses secrets in build logs, caches, or intermediate artifacts.
- **Using `.dockerignore` as the sole defense:** secrets can still enter via source, `ARG`, `ENV`, or commands.
- **Passing secrets via `ARG`/`ENV`:** leaves traces in metadata or layers.
- **Deleting secrets in subsequent layers:** fails to remove copies from prior layers.
- **Using `latest`:** base image contents can change unpredictably.
- **Pinning digests without updating:** retains known vulnerabilities.
- **Building from workstations:** contexts can include unreviewed local files.
- **Running untrusted PRs with secrets:** opens pipeline credential theft paths.
- **Using host Docker sockets:** grants build jobs control over daemons/hosts.
- **Sharing caches across trust levels:** permits cache poisoning or data leaks.
- **Combining build and runtime in one stage:** ships excess tools and dependencies into production.
- **Relying solely on registry tags:** tags can be overwritten after scans.
- **Treating SBOMs as safety certifications:** SBOMs only inventory components.
- **Treating scan passes as sufficient:** scanners have gaps and do not prove provenance.
- **Failing to verify images at deploy time:** production may run digests different from approved artifacts.
- **Failing to protect signing keys:** attackers can sign forged artifacts.
- **Failing to check multi-architecture:** manifests may point to different per-platform images.

## 23. Container build review checklist

- [ ] Dockerfiles, build workflows, runners, builders, and registries are inventoried.
- [ ] Build contexts include only required files and `.dockerignore` is reviewed.
- [ ] No `.env`, private keys, credentials, backups, or sensitive data exist in contexts.
- [ ] Base images originate from approved publishers/registries and pin digests.
- [ ] Base images have owners, versions, support lifecycles, and update workflows.
- [ ] Dependencies are locked/pinned and fetched from managed package sources.
- [ ] Native/OS dependencies are inventoried and scanned.
- [ ] Dockerfile instructions, scripts, and remote downloads are reviewed.
- [ ] Secrets are not passed via `ARG`/`ENV` or command lines.
- [ ] Build secrets are temporarily provisioned, job-scoped, and absent from layers/caches/logs.
- [ ] Build runners are isolated, preferring ephemeral/rootless where appropriate.
- [ ] Untrusted build jobs lack production secrets or privileged host access.
- [ ] Docker sockets, hostPath, and metadata endpoints are protected.
- [ ] Caches are separated by repository/branch/trust level with access controls.
- [ ] Multi-stage builds strip unnecessary compilers/tools and files from runtime images.
- [ ] Runtime images use non-root users and appropriate filesystem permissions.
- [ ] Images contain no secrets, test data, debug tools, or excess artifacts.
- [ ] SBOMs bind to image digests and cover OS/application dependencies.
- [ ] Provenance identifies trusted sources, builders, and build parameters.
- [ ] Image digests are signed and signatures verified prior to deploy.
- [ ] Registries enforce RBAC, TLS, auditing, and appropriate tag immutability.
- [ ] Staging/production promote identical scanned and approved digests.
- [ ] Policy gates enforce exception owners, scopes, and expiries.
- [ ] Logs/attestations contain no secrets or sensitive data.
- [ ] Procedures exist to revoke credentials, quarantine images, and rebuild upon compromise.
- [ ] Tests run within approved scope and after modifications.

## Conclusion

Container building is a critical control point in the software supply chain because it turns source, dependencies, and configurations into artifacts that run in live environments. Protections must cover build contexts, Dockerfiles, base images, package registries, secrets, caches, runners, artifact registries, and release pipelines. Multi-stage builds, non-root runtimes, and minimal images eliminate excess components; isolation, workload identities, and secret mounts constrain build job privileges; and SBOMs, provenance, signatures, and digest verification enable artifact traceability and verification. When the exact same image digest is verified and promoted across environments, organizations reduce the risk of tampered builds and untrusted images spreading.
