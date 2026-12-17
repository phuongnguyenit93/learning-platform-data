# Actions, Plugins, Templates, and Shared Libraries Are Executable Code

CI/CD pipelines frequently use actions, plugins, templates, reusable workflows, container images, and libraries developed by other teams. These components help standardize builds, testing, security scanning, artifact signing, and deployment. However, when invoked in a pipeline, they can execute code with the job's permissions, read environment variables, access the workspace, use tokens, and make network connections. Therefore, a third-party component must be evaluated as executable code within the software supply chain.

An action cannot be assumed safe simply because it is popular, has many downloads, is listed in a marketplace, or is published by a well-known organization. Maintainer accounts can be compromised, repositories can change ownership, tags can be moved, transitive dependencies can be replaced, and an update can introduce new behavior. Risk depends on origin, content, effective permissions, version pinning, execution environment, and change detection capabilities.

The overarching principle is that **every component brought into a pipeline must have a trusted source, an immutable version, a clear purpose, least-privilege permissions, and a controlled update process**. Sharing templates or workflows does not reduce inspection requirements; if a shared component holds broad permissions, it can become a propagation point of risk across multiple repositories.

## 1. Identifying Third-Party Components in the Pipeline

A third-party component is not just a `uses:` line in a workflow. It includes any code, image, configuration, or service downloaded, invoked, or executed by the pipeline.

| Component Type | Examples | Primary Risks |
|---|---|---|
| CI action/task | Checkout action, upload artifact, scan, release | Action code can read tokens, secrets, and workspace |
| Plugin/extension | CI system plugin, runner extension, or build IDE extension | May run in privileged processes or expand the administrative surface |
| Reusable workflow | Central build, scan, or deploy workflow | Callers may inherit the behavior and permissions of the called workflow |
| Template | Pipeline template, project starter, buildpack, scaffolding | Weak default configurations may be copied across many projects |
| Container image | Runner, scanner, builder, or deploy tool image | Image may contain malicious code, outdated packages, or default credentials |
| Libraries and packages | Package manager dependencies, SDKs, compiler plugins | Direct/transitive dependencies can execute scripts or code at runtime |
| Remotely downloaded scripts | Install scripts, shell bootstraps, binary releases | Content can change without the workflow noticing |
| Integrated SaaS services | Scanners, release services, artifact repositories | Tokens/APIs and source data are transferred to a different administrative domain |

Each type has a different pinning and verification mechanism. Git actions can be pinned by commit SHA; container images by digest; packages by version and lockfile with checksums; plugins may require a version, signature, and distribution source; SaaS requires managing integrated apps, token scopes, and audit logs. A blanket rule such as "pin everything by SHA" does not apply to every component type.

### What Can a Third-Party Component Do?

Depending on the platform and configuration, an invoked component can:

- Read files in the workspace, environment variables, and step inputs.
- Read tokens provided by the runner or secrets passed into the job.
- Spawn child processes, install packages, and modify files in the workspace.
- Access the network to download dependencies or send data to external endpoints.
- Write artifacts, caches, outputs, or deployment state.
- Use permissions of the service account, cloud role, or workload identity held by the job.

Not every action automatically receives all repository secrets; access depends on how the workflow passes secrets and the execution environment. However, if a component runs in a job holding secrets or tokens, assume that the component's code can read whatever data that process has access to. Design jobs so that components are only present in environments with the permissions they actually need.

## 2. Establishing an Inventory and Ownership

Risk cannot be managed if the organization does not know which components the pipeline uses. Create an inventory that can be reconciled against actual configurations.

At a minimum, the inventory should record:

- Component name, type, publisher, and source repository/registry.
- Version, commit SHA, or image digest currently in use.
- Critical direct and transitive dependencies, if collectible.
- Repositories, projects, workflows, and jobs invoking the component.
- Token, secret, runner, network, and resource permissions accessible to the component.
- Intended purpose, criticality level, data processed, and internal owner.
- Provenance/signature source, security check results, and last review date.
- Security advisory channel, update schedule, and replacement/deprecation process.

| Inventory Field | Example Value | Reason to Record |
|---|---|---|
| Component | `vendor/security-scan-action` | Uniquely identify the component |
| Source | Official repository or registry | Distinguish official source from mirrors |
| Immutable reference | Commit SHA or image digest | Identify exact executable content |
| Consumer | `payments-api` / `security.yml` | Determine blast radius |
| Permissions | `contents: read`, no secrets | Assess blast radius |
| Owner | Platform Security | Responsible for review and updates |
| Verification | Signature/provenance/policy result | Evidence of origin and integrity |
| Review date | Review date | Track freshness of evaluation |

The inventory should be generated automatically from workflows, lockfiles, manifests, image references, and SBOMs whenever possible. However, automated data must be reconciled with runtime reality: a script may download additional binaries or packages that do not appear in initial declaration files.

### Classifying Criticality

Not all components carry the same risk. Prioritize deep evaluation for components that:

- Run before source code is tested or run on untrusted pull requests.
- Receive tokens to write to repositories, publish packages, sign artifacts, or deploy to production.
- Have access to cloud environments, internal networks, the Docker socket, or the runner host.
- Are invoked by multiple repositories or organization-wide reusable workflows.
- Process private source code, secrets, unreleased artifacts, or customer data.
- Can alter build contents, scan results, or security gate statuses.

A scanner with permission to write scan results but without permission to modify source generally has a smaller blast radius than a release action with package-write and production OIDC permissions. Evaluate based on actual permissions and position in the pipeline flow, not merely by labels like "security tool" or "official action".

## 3. Verifying Release Sources and Maintainer Identity

A repository name or publishing organization is a signal, not standalone proof. Before accepting a new component, verify the source and how the publisher manages releases.

Verification steps:

1. Locate the official project page and links to the repository/registry published by the vendor/maintainer.
2. Check the namespace, owner, repository history, maintainers, and recent ownership changes.
3. Confirm packages/images are pulled from an approved registry or registry mirror.
4. Review release notes, associated commits, dependency changes, and release workflow files.
5. Verify signatures, provenance, or attestations if provided by the publisher.
6. Cross-check artifact digests/checksums against metadata from an independent trusted channel.
7. Record the reference source and evidence used for approval.

Avoid downloading scripts via unpinned URLs and executing them directly, such as `curl ... | sh`. If a bootstrap script must be used, download it from an allowlisted source, verify its checksum/signature, pin the version, and review its content before running. TLS protects transport but does not prove the content at the URL is an approved release.

### Namespace and Dependency Confusion Risks

Similar package names, lookalike namespaces, or misconfigured registry precedence can cause pipelines to pull the wrong package. Package manager configurations should explicitly specify scopes/namespaces and registries; do not allow internal packages to resolve from a public registry merely due to fallback settings. Use a registry proxy or allowlist where appropriate, lock versions, and verify checksums.

For container images, avoid ambiguous short names like `scanner:latest` if they could resolve from another registry. Use full registry paths, explicit repositories, and immutable digests. For packages, distinguish internal from public packages, and check owners, publish sources, and signatures where supported by the ecosystem.

## 4. Pinning Immutable Versions

A tag or version name can point to different content in the future. Immutable pinning ensures subsequent runs execute the exact content that was reviewed.

| Component | Preferred Reference Method | Riskier Reference Method |
|---|---|---|
| GitHub Action | Full commit SHA | `@main`, `@v2`, or mutable tags |
| Reusable workflow | Full commit SHA of the source repository | Mutable branch or tag |
| Container image | Digest `sha256:...` | `latest` or mutable tag |
| Package | Locked version in lockfile with integrity/checksum | Broad version range or installing latest at runtime |
| Binary release | Fixed version and verified checksum/signature | Downloading a "latest" URL without verification |
| CI plugin | Specific version and verified distribution source | Auto-updating plugins without review |
| Template | Immutable commit/version and source history | Copying the latest template without tracking changes |

### Example: Pinning Actions by Commit SHA

```yaml
steps:
  - name: Checkout source
    uses: actions/checkout@<FULL_COMMIT_SHA>

  - name: Upload test report
    uses: actions/upload-artifact@<FULL_COMMIT_SHA>
    with:
      name: test-report
      path: reports/
```

`<FULL_COMMIT_SHA>` is a placeholder. Before use, replace it with the full commit SHA of the inspected release. Note the human-readable version in a comment or inventory, while keeping the execution reference an immutable SHA. When updating, review the diff between the old commit and the new commit.

### Example: Pinning Container Images by Digest

```yaml
jobs:
  scan:
    runs-on: ubuntu-latest
    container:
      image: registry.example.internal/security/scanner@sha256:<IMAGE_DIGEST>
    steps:
      - run: scanner --version
      - run: scanner scan ./src
```

The digest in the example is a placeholder. Obtain the digest from a trusted registry, verify provenance/signatures, and record it in the inventory. Digest pinning ensures the image content is uniquely identified, but does not prove the image is safe; the image, its dependencies, and its runtime permissions still must be evaluated.

### Lockfiles and Transitive Dependencies

With package managers, commit the lockfile and enable reproducible install modes, such as `npm ci` instead of commands that may unintentionally update the lockfile. Verify package checksums/integrity, registry sources, and lifecycle scripts. Lockfiles fix versions but do not prevent malicious packages that are already locked; scanning, review, and an update process remain necessary.

## 5. Verifying Signatures, Checksums, and Provenance

Version pinning answers "what content is invoked?". Signatures and provenance add evidence for "who published it, where was it built, and from what source?".

### Checksums

Checksums detect when downloaded content does not match the expected value. However, if both the checksum and the binary are fetched from the same compromised source, an attacker can replace both. Obtain checksums from verified release metadata, an independently signed channel, or an approved internal manifest.

### Signatures

Digital signatures can prove an artifact was signed by the corresponding key or identity and has not been altered after signing. Verify the chain of trust, signer identity, issuer, validity period, and policy. Do not accept a signature merely because it "is signed"; the signer must match the trusted publisher or builder.

### Provenance/Attestation

Provenance describes how an artifact was produced: source repository/revision, builder identity, workflow, build parameters, and dependencies to the level of detail supported by the format. Attestations can bind that information to the artifact digest. When using third-party CI components, provenance helps verify where an action/image was released from and whether a built artifact actually originated from the declared source.

Before trusting provenance, check:

- Does the subject digest match the artifact being used?
- Is the builder identity on the trusted list?
- Do the source repository and revision match the intended project?
- Has the workflow/build definition been reviewed and pinned?
- Do the parameters and dependencies comply with policy?
- Is the signature/attestation verified using a managed trust root?

An SBOM describes the components inside a package/image; provenance describes origin and build process. The two forms of evidence complement each other and do not replace one another. An SBOM does not prove a binary was built by a trusted builder; provenance does not necessarily list every package if the format lacks that data.

## 6. Reviewing Component Code and Behavior

Before introducing an action, plugin, or script into a pipeline with sensitive permissions, review how it operates. Inspect the source at the exact commit to be pinned, rather than only reading the README or marketplace listing.

Areas to inspect:

- Entry points and all invoked scripts, including remotely downloaded or extracted scripts.
- Dependencies and package lifecycle hooks; installation steps can execute code.
- How inputs, environment variables, secrets, and tokens are read.
- Network calls, domains, endpoints, and outbound data payloads.
- How files, the workspace, artifacts, and caches are created/read/written.
- Required permissions and actions performed via APIs.
- Error handling, retry, logging, and telemetry mechanisms.
- How certificates, host keys, checksums, and signatures are verified.
- Ability to execute shells or dynamically downloaded binaries.

Not every component has easily readable source code. For closed-source binaries, commercial plugins, or SaaS services, require vendor disclosures, signatures, provenance, SBOMs, permission documentation, data policies, and incident notification channels. If evidence is insufficient relative to the permissions requested, restrict usage to a sandbox or choose an alternative.

### Distinguishing Actions by Implementation Type

In GitHub Actions, an action can be JavaScript, composite, or Docker:

- **JavaScript action:** Node.js code and dependencies execute within the runner process context. Inspect source, package lockfiles, and bundled dependencies.
- **Composite action:** A collection of shell steps or other actions. Review all steps, inputs, and how secrets are passed; composite actions do not create a sandbox by themselves.
- **Docker action:** Runs inside a container, but may have the workspace mounted, receive inputs/env vars, and access the network. Containers do not inherently isolate from all host resources.

The action type name does not determine safety. What matters are the tokens, secrets, volumes, network, runner access, and data the action can reach.

## 7. Least Privilege When Invoking Third-Party Components

A component should receive only the permissions required for its task. Design permissions at the workflow/job level and pass specific secrets only to the steps that require them.

Example of a scan job that only reads source:

```yaml
permissions:
  contents: read

jobs:
  scan:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      security-events: write
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - uses: vendor/security-scan-action@<FULL_COMMIT_SHA>
        with:
          config: .security/scanner.yml
```

Placeholder SHAs must be replaced with verified commits. `security-events: write` should only be granted if the action genuinely needs to upload results to the platform; if the scan only outputs a report artifact, this permission may not be necessary. Do not grant `contents: write`, `packages: write`, or `id-token: write` just because the action might need them in another configuration.

### Separating Jobs with Different Trust Levels

- Test/lint jobs running pull request code do not receive production secrets and only have read tokens.
- Publish jobs run only on protected refs, hold write permissions for the specific package namespace, and do not execute untrusted code in the same context.
- Signing jobs only receive permission to sign artifacts with verified digests; signing keys should preferably reside in KMS/HSM or a signing service.
- Deploy jobs use environment-specific identities and verify provenance before taking action.
- Actions that do not need cloud permissions must not run in jobs that already hold OIDC tokens or cloud credentials.

If multiple actions run in the same job containing secrets, every action may have an opportunity to read that data. When trust separation is needed, split jobs and do not pass sensitive secrets or intermediate artifacts over shared channels.

## 8. Controlling Secrets, Network, and Runners

Third-party components can exfiltrate data over the network, write to logs, or leave files behind. Restricting access limits impact if an action or dependency is compromised.

### Secrets

- Do not pass `secrets: inherit` to reusable workflows unless all secrets are required.
- Pass secrets explicitly and restrict them to the steps that need them.
- Use short-lived tokens, specific audiences, and narrowly scoped roles.
- Do not expose secrets to pull requests from forks or workflows running untrusted code.
- Do not treat log masking as an exfiltration control; an action can send secrets over the network.
- Do not store secrets in inputs, outputs, artifacts, caches, or uploaded configuration files.

### Network

- Identify domains/endpoints an action needs to reach and restrict egress where possible.
- Block or monitor connections to metadata services, control planes, and internal networks unless required.
- Avoid scripts downloading binaries from dynamic URLs; pin versions, checksums, and sources.
- Monitor new domains, anomalous traffic, and runner outbound data volume.
- Do not disable TLS verification to resolve connection errors.

### Runners

- Use ephemeral runners for jobs executing untrusted actions or handling sensitive secrets.
- Separate runner pools by trust level, repository, and environment.
- Do not mount the Docker socket, host filesystem, or credential directories into ordinary actions.
- Wipe workspaces, processes, temporary files, and caches after jobs; rebuild runners when residual risk exists.
- Do not run actions from pull requests on runners with internal network access or production credentials.

## 9. Governing Reusable Workflows and Shared Templates

Reusable workflows and templates have broad blast radius because a single change can affect many repositories. Central components should be managed as internal products with owners, release processes, and compatibility policies.

### Reusable Workflows

- Specify which caller repositories are allowed to invoke the workflow; do not assume all callers in an organization share the same trust level.
- Pin reusable workflows to a commit SHA or immutable ref.
- Declare inputs with schemas and constraints; avoid free-form inputs controlling runners, roles, shell commands, or environments.
- Accept only required secrets and pass them explicitly; do not use `secrets: inherit` by default.
- Set minimal permissions inside the central workflow and do not escalate beyond the caller if the platform enforces controls.
- Review both the source workflow and callers, since effective permissions depend on both sides.
- Log the caller, workflow revision, run ID, and artifact digest for investigation.

### Templates

Pipeline templates should have safe defaults: read-only tokens, immutably pinned actions/images, no secrets in test jobs, environment protection for deploys, and mandatory security gates. Each template needs versioning and a changelog so projects know when security changes occur.

Do not simply edit the upstream template and assume all repositories have updated. Maintain a consumer inventory, rollout plan, stale-version alerts, and drift detection. For templates copied into repositories, use bots or policy checks to detect configuration drift from the baseline.

### CI Platform Plugins and Extensions

Plugins may run on servers, controllers, agents, or runners with varying privileges. Before installing:

- Identify where the plugin runs and which OS/API account it uses.
- Check access to credential stores, job configurations, build logs, and networks.
- Verify the distribution source, signature, compatible versions, and vulnerability history.
- Test in staging; verify impact on controllers/agents and other plugins.
- Restrict ad-hoc admin plugin installation; log approvers and update timestamps.
- Maintain a plan to roll back, disable, and remove the plugin if compromise is detected.

## 10. Controlling Libraries, Packages, and Transitive Dependencies

Libraries used in build scripts, actions, plugins, and applications can pull in transitive dependencies. A trusted package may depend on another package that has been hijacked or had a malicious version published.

Controls to apply:

- Commit lockfiles and use reproducible install modes; never install `latest` in release pipelines.
- Specify registries and namespaces by scope; prevent dependency confusion and typosquatting.
- Verify package checksums/integrity and signatures where supported by the ecosystem.
- Scan for vulnerabilities, malware, licenses, and unmaintained dependencies.
- Review dependency graph changes, especially new packages, new maintainers, postinstall hooks, or dependencies fetched from Git URLs.
- Restrict automatic lifecycle scripts; run dependency installation in jobs without secrets or sensitive write permissions when possible.
- Generate an SBOM for released artifacts and store it alongside the digest.
- Monitor upstream advisories and identify affected repositories/artifacts.

Do not rely solely on vulnerability counts. A dependency with no CVEs can still be malicious or hijacked; a CVE may not be exploitable if the code path is unused. Combine origin, behavior, exposure, and exploitability.

## 11. Allowlisting Components

Allowlists reduce the number of sources and components a pipeline can execute. However, allowlisting solely by repository or namespace name can be too broad if every version under it is accepted.

An allowlist policy should specify:

- Specific publisher/repository/registry.
- Component type and allowed versions/digests.
- Internal owner and business justification.
- Maximum permissions and allowed runner classes.
- Signature/provenance and scanning conditions.
- Update, expiration, and exception processes.

Illustrative policy description:

```yaml
third_party_components:
  - name: vendor/security-scan-action
    type: git-action
    source: https://github.com/vendor/security-scan-action
    immutable_ref: <FULL_COMMIT_SHA>
    owner: platform-security
    max_permissions:
      contents: read
      security-events: write
    secrets: none
    runner_class: ephemeral-untrusted-safe
    review_required: true
```

This is an illustrative internal management structure, not a standard GitHub schema. Define your organization's parser and policy engine, verify actual sources/commits, and ensure `secrets: none` reflects how jobs actually pass secrets. Allowlists should be checked automatically on pull requests and reconciled periodically against active workflows.

### Exceptions

If a project needs a component not yet on the allowlist, the exception request must state the justification, owner, consuming repositories/jobs, required permissions, origin evidence, and expiration date. Exceptions must not grant org-wide access or persist indefinitely. Upon expiration, the pipeline should block usage or require re-review per policy.

## 12. Updates and Lifecycle Management

Immutable pinning enables reproducibility, but does not mean keeping versions frozen forever. Old versions may contain vulnerabilities or lose vendor support. A controlled update process is required.

An appropriate workflow:

1. Monitor upstream releases, advisories, CVEs, and compromise notices.
2. Identify all consumers of the component via the inventory.
3. Obtain the new version from a verified source and check signature/provenance/checksum.
4. Review source diffs, dependency graphs, permissions, network behavior, and release notes.
5. Run linting, tests, and security scans in a sandbox without production secrets.
6. Pilot in a representative repository; verify outputs, permissions, and compatibility.
7. Open a pull request updating the immutable reference/lockfile/digest; require owner review.
8. Roll out in consumer cohorts, monitor failures, and keep a rollback plan to the verified version.
9. Update the inventory, verification evidence, and review date.

### Emergency Updates

When upstream discloses a compromise or an exploitable vulnerability in the pipeline, assess impact based on permissions and jobs that used the component. Temporarily block the affected version/digest, disable workflows, or move to sandboxed runners. Then identify which runs executed the affected version, which credentials were present, which artifacts were produced, and which environments received the release.

Do not simply bump the version and close the investigation. If a malicious component ran with tokens or secrets, revoke credentials and inspect related access logs, artifacts, caches, repositories, and cloud resources.

## 13. Reviewing Component Changes in Pull Requests

Changes adding, removing, or upgrading actions/plugins/templates/libraries must be reviewed against actual executable content and job permissions.

Review checklist:

1. Does the repository/registry source match the legitimate publisher?
2. Is the reference immutable and matched to a verified release?
3. Are signatures, checksums, or provenance present; is the trust root valid?
4. Does the source diff alter secret reading, network calls, filesystem access, shell execution, or telemetry?
5. Have transitive dependencies changed significantly or added lifecycle scripts?
6. Have token/job permissions increased; are additional secrets being passed?
7. Have runners, containers, volumes, or network access changed?
8. Could security gates be bypassed or scan results spoofed?
9. Have artifact outputs, cache keys, or provenance changed?
10. Are owner assignment, tests, rollback, and inventory updates in place?

For actions running in high-privilege jobs, require independent review from a Platform/Security owner. CODEOWNERS helps identify reviewers; branch protection or rulesets must enforce approvals for the control to hold.

## 14. Detecting Anomalous Behavior

Even approved components require runtime monitoring. Watch for behavior deviating from declared intent:

- New domains/IPs or unusual outbound connections.
- Reading files outside the workspace or expected configuration directories.
- Accessing unnecessary environment variables/secrets.
- Downloading binaries or packages absent from the manifest.
- Spawning shell processes or unexpectedly altering runner services.
- Overwriting artifacts, modifying caches, or altering security scan results.
- Escalating token permissions or requesting OIDC from jobs outside release workflows.
- Upstream owner changes, repository visibility changes, or release artifact modifications.

Logs should correlate component references, commits/digests, workflow runs, jobs, runners, repositories, source revisions, network destinations, and output artifacts. Never log secret or token values. Network egress policies, endpoint telemetry, audit APIs, and artifact scanning can strengthen detection.

## 15. Responding When a Third-Party Component Is Compromised

When an action, plugin, template, image, or package is suspected of compromise, respond based on blast radius rather than merely removing the reference from a workflow.

1. **Block the affected version:** denylist the commit/tag/digest/package version and block new pipelines from using it.
2. **Isolate execution paths:** disable workflows/plugins or move jobs to sandboxed runners; halt releases if safe artifacts are not yet verified.
3. **Identify consumers:** use the inventory to locate repositories, workflows, jobs, and runs that executed the component.
4. **Assess runtime permissions:** determine tokens, secrets, OIDC roles, networks, and resources accessible to those jobs.
5. **Revoke credentials:** rotate secrets, revoke sessions/keys, and audit IAM/API tokens if the component could read them.
6. **Inspect outputs:** verify artifact digests, provenance, packages, caches, images, and related deployments.
7. **Investigate changes:** inspect source diffs, release metadata, audit logs, network egress, and runner behavior.
8. **Replace with a trusted version:** choose a verified version or alternative; pin immutably and re-review permissions.
9. **Strengthen controls:** update allowlists, policies, tests, and alerts to prevent recurrence.

If the component ran in a job with publish or production permissions, treat artifacts created during the exposure window as untrusted until independently verified. Upstream publishing a fix does not by itself prove older artifacts were untouched.

## 16. Example of a Component-Controlled Pipeline

The illustrative workflow below separates source verification, scanning, and deployment; actions are pinned using placeholder SHAs. Replace placeholders with verified actual commits before use.

```yaml
name: controlled-pipeline

on:
  pull_request:
    branches: [main]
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
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - name: Run tests
        run: ./ci/test.sh

  scan:
    needs: verify
    runs-on: ubuntu-latest
    permissions:
      contents: read
      security-events: write
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - uses: vendor/security-scan-action@<FULL_COMMIT_SHA>
        with:
          scan-path: ./src

  release:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: [verify, scan]
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - name: Verify release artifact provenance
        run: ./ci/verify-provenance.sh
      - name: Deploy
        run: ./ci/deploy.sh
```

This example only demonstrates permission and dependency separation; it is not a complete production workflow. Artifacts must be produced and passed across jobs by digest, provenance must be verified for the exact artifact, and environment protection plus cloud OIDC trust policies must be configured. The scanner must be evaluated and pinned; `security-events: write` should only be retained if the action needs to upload results to the platform. Runners and networks must be isolated by trust level.

## 17. Component Governance Metrics

Tracking metrics helps surface uncontrolled components:

- Percentage of actions/reusable workflows pinned by commit SHA.
- Percentage of container images referenced by digest.
- Percentage of dependencies with lockfiles and checksums/integrity hashes.
- Percentage of components with an owner, source, and review date in the inventory.
- Percentage of critical components with verified signatures/provenance.
- Number of non-allowlisted components or components using mutable versions.
- Number of third-party jobs holding excessive secrets/tokens/permissions.
- Time from advisory/compromise disclosure to consumer identification and version blocking.
- Percentage of repositories updated to baseline shared templates/workflows.
- Number of expired exceptions and runners shared across trust levels.

Metrics must be tied to evidence and risk severity. A high SHA-pinning rate does not prove safety if commits are unreviewed; a high scan rate is insufficient if scanners can be bypassed or results are not bound to released artifacts.

## 18. Pre-Onboarding Component Checklist

- [ ] The component has an internal owner and a clear intended purpose.
- [ ] The source repository/registry has been verified as the official source.
- [ ] The version is immutably pinned by SHA, digest, or appropriate lockfile.
- [ ] Checksums/signatures/provenance are verified against an approved trust root.
- [ ] Source, dependencies, release notes, and network/filesystem behavior have been reviewed.
- [ ] Token, secret, and OIDC permissions are scoped per job and resource.
- [ ] Jobs run on trust-appropriate runners without unnecessary host/network access.
- [ ] Inputs, outputs, artifacts, and caches are validated and free of unintended secrets.
- [ ] Security gates cannot be modified or have results spoofed by the component.
- [ ] Inventory, owner, update schedule, exception process, and rollback plan exist.
- [ ] Logging correlates component references with workflow runs and artifact digests.
- [ ] An incident response process exists in case upstream is compromised.

## 19. Self-Assessment Questions

1. Which actions, plugins, templates, images, and libraries is the pipeline executing, and who owns each component?
2. Are any components referenced by branch, mutable tag, or `latest`?
3. Which tokens/secrets can each component read, and to which endpoints can it send data?
4. Do shared reusable workflows restrict callers, inputs, secrets, and permissions?
5. Are transitive dependencies and install scripts controlled?
6. Is there evidence of signers, builders, source revisions, and digests for critical component artifacts?
7. When a version is compromised, can the inventory identify every affected consumer and run?
8. Can credentials be revoked, digests blocked, and deployments halted within an acceptable timeframe?
9. Have shared templates been rolled out to consuming repositories?
10. Are there tests proving components are not granted permissions beyond their approved purpose?

Actions, plugins, templates, and shared libraries are part of the executable code in a pipeline. When an organization controls their origin, versions, provenance, permissions, runners, and update lifecycle, reuse standardizes workflows while preserving trust boundaries and auditability from source to released artifact.
