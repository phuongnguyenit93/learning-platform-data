# Risk of Spoofing, Substituting, or Modifying Software Packages

## Why software packages are a trust boundary

An application rarely consists only of code written by the development team. The build process also downloads direct and transitive libraries, compilers, plugins, CI actions, base images, and packages distributed through registries or mirrors. Every component can introduce code into the build process or the final product. If a package is spoofed, substituted with a malicious version, or modified after team inspection, an attacker can introduce their own code into the software without modifying the application repository.

Within the scope of `DEVSECOPS_PIPELINE_SECURITY`, securing the CI/CD pipeline includes controlling source code and workflows, runners, dependencies, secrets, release artifacts, security gates, and deployment operations. This lesson focuses on a specific question: **how can a software package or artifact be spoofed, substituted, or modified along the path from supplier to runtime environment, and how can those attack paths be detected and prevented?**

A software package is not trustworthy merely because it has a familiar name, comes from a commonly used registry, or carries a seemingly valid version. Package names and versions are lookup labels; they do not by themselves prove publisher identity or downloaded byte contents. Conversely, a matching digest only proves that current contents match the contents identified by that digest. A digest does not by itself prove that the original content is safe. Source identity, integrity, provenance, signatures, acceptance policies, and verification at the point of consumption must be combined.

After this lesson, readers can:

- Identify assets, actors, trust boundaries, and package/artifact paths in a pipeline.
- Distinguish dependency confusion, typosquatting, publisher compromise, registry poisoning, cache poisoning, and artifact substitution.
- Analyze package spoofing or tampering risks under a verifiable threat model.
- Select appropriate controls across dependency declaration, package download, build, storage, signing, and deployment.
- Design security gates verifying source identity, digests, signatures, provenance, and SBOMs.
- Build an incident response plan when a package or artifact is found to be compromised.

## 1. Distinguishing spoofing, substitution, and modification of packages

These terms are related but describe distinct attack patterns. Distinguishing them helps determine what evidence to collect and where to place controls.

| Threat type | What happens | Common indicators |
|---|---|---|
| Spoofing | An attacker makes a package or download source look like a legitimate component | Similar name, wrong namespace, fake repository, unexpected maintainer or signature identity |
| Substitution | A different package/artifact is supplied in place of the content the pipeline intended to use | Tag points to a different digest, version overwritten, dependency resolved from an unexpected registry |
| Tampering | Package or artifact content is altered during storage, transit, or processing | Checksum mismatch, signature error, content differs across downloads, files inside archive added or replaced |
| Supply-chain compromise | Upstream account, build machine, registry, tool, or dependency is compromised | Release shows anomalous behavior, multiple downstream consumers affected, provenance or release process changed |
| Publisher compromise | Maintainer account, publish token, or signing key is stolen | New version published outside process or signed by an abused identity |
| Cache poisoning | Untrusted data is placed in a cache and later consumed by another job | Build results vary with cache, artifacts/caches shared across jobs of different trust tiers |

A single attack can combine multiple types. For example, an attacker compromises a maintainer account to publish a malicious version (publisher compromise), uses a familiar name and version to deceive users (spoofing), and the pipeline automatically downloads that version (substitution from the consumer's perspective). If a cache stores the malicious content and reuses it for later builds, the incident also spreads via the cache.

Distinguish **package dependencies** from **pipeline-produced artifacts**. Dependencies are build inputs. Artifacts are stored or deployed outputs, such as binaries, container images, application packages, charts, or frontend bundles. Attackers can target either, or tamper with dependencies to trojanize the final artifact. Therefore, checking dependencies at download time does not replace verifying artifacts prior to deployment.

## 2. Identifying assets, actors, and trust scope

Threat modeling begins by identifying what needs protection and where changes can occur. Do not start with a list of tools; describe the project's actual flow.

### Assets to protect

- **Dependency identity:** name, namespace/scope, version, source URL, revision, checksum, and package resolution rules.
- **Package content:** files in archives, binaries, install scripts, metadata, manifests, and transitive dependencies.
- **Publisher identity:** maintainer accounts, publish tokens, signing keys, workload identities, and attestation credentials.
- **Package delivery systems:** public registries, internal registries, proxies, mirrors, source repositories, and artifact storage systems.
- **Build process:** workflows, runners, toolchains, caches, environment variables, build arguments, and network access permissions.
- **Provenance evidence:** lockfiles, checksums, signatures, SBOMs, provenance, attestations, scan results, and approvals.
- **Runtime consumption environment:** release registries, deploy systems, clusters, hosts, applications, and data accessible to the package at runtime.

### Actors and capabilities

| Actor | Possible capabilities | Commonly targeted objectives |
|---|---|---|
| Untrusted contributor | Creating pull requests, modifying manifests, install scripts, or workflow parameters | Causing the pipeline to download/run dependencies or code they control |
| Maintainer account hijacker | Publishing versions, altering metadata, modifying repositories, or managing releases | Injecting malicious releases into a legitimate supply channel |
| Intermediary package/registry controller | Altering responses, poisoning mirrors/caches, intercepting or redirecting downloads | Serving content different from the source expected by the team |
| CI/runner intruder | Reading tokens, modifying workspace files, swapping binaries post-build, or tampering with scan results | Producing malicious artifacts or forging evidence |
| Artifact registry intruder | Overwriting tags, swapping objects, modifying metadata, or abusing delete/write rights | Replacing an approved artifact with different content |
| Abused internal account | Using legitimate permissions to bypass reviews, publish, or deploy | Circumventing control processes and concealing origin |

The model must state capability assumptions explicitly. For example: "the attacker can publish public packages but does not control the internal registry"; or "the build runner can be compromised after executing dependency scripts". Concrete assumptions help evaluate whether a measure truly blocks an attack path or only defends against a weaker adversary.

### Data flow and boundary diagram

A common flow can be described as follows:

```mermaid
flowchart LR
    A[Manifests and lockfiles in repository] --> B[Package manager]
    B --> C[Registry, proxy, or mirror]
    C --> D[Runner downloads and extracts dependencies]
    D --> E[Build and testing]
    E --> F[Artifact]
    F --> G[Artifact registry]
    G --> H[Verification security gate]
    H --> I[Deployment]
    I --> J[Runtime environment]
    K[Maintainers, tokens, and signing keys] --> C
    L[Workflows, runners, and caches] --> D
    M[SBOM, provenance, and signatures] --> H
```

At each arrow, record what data is transferred, which protocol is used, which identity is authenticated, which permissions are exercised, and which party can alter data. An internal registry can reduce dependence on public services, yet it remains a boundary requiring protection: write permissions, synchronization mechanisms, caches, admin accounts, and registry logs can all be attacked.

## 3. Common attack paths

### Dependency confusion and namespace confusion

Dependency confusion occurs when a package manager resolves an internal package name from a public or unintended source. For example, a team has an internal package named `billing-utils`, but registry configuration fails to lock namespaces or source ordering. An attacker publishes a public package with the same name and a higher version or metadata causing the package manager to pick the wrong source.

Namespace confusion extends beyond simple name collisions. An ecosystem may distinguish packages by scope, group, repository, registry, or precedence rules. If configuration fails to bind namespaces to trusted registries, a similar package can be resolved from elsewhere.

Controls:

- Reserve dedicated namespaces/scopes for internal packages and configure package managers to fetch those namespaces solely from approved internal registries.
- Establish source rules per package group; avoid relying on implicit search order.
- Use registry proxies with allowlist policies, log upstream sources, and block internal packages from being overridden by public sources.
- Inspect actual resolved sources in build logs or lockfile metadata; do not inspect only names and versions.
- Register/reserve critical namespaces on relevant registries where the ecosystem supports it.

### Typosquatting and spoofed packages

Attackers publish packages with names closely resembling popular packages, differing by a character, hyphen, spelling, or namespace. Developers may mistype names; install scripts may reference the wrong name; or fake documentation may instruct installing the wrong package. Fake packages may also copy the README and metadata of real projects to look legitimate.

Controls:

- Maintain an approved dependency list for sensitive projects; review manifest and lockfile changes.
- Verify source repositories, owning organizations, release history, and maintainers before adding new dependencies.
- Use tools to detect lookalike package names or metadata anomalies, while requiring human review for risky changes.
- Avoid installing packages directly from unverified instructions; never use package names supplied via untrusted issues/comments.
- Prefer packages with clear release histories, maintenance practices, and distribution channels; these are evaluation signals, not absolute proof of safety.

### Compromising maintainer accounts or publish tokens

Maintainer accounts with package publishing permissions are attractive targets. Attackers can steal passwords, CI tokens, publish tokens, or signing keys to release new versions. Such a release can come from the right namespace, match the version pattern, and arrive from a valid registry, so checking package names alone will not detect it.

Controls:

- Enable phishing-resistant MFA for accounts with publish permissions; manage role-based permissions and review membership periodically.
- Use short-lived, narrow-scoped, revocable publish tokens; avoid long-lived personal tokens in workflows.
- Prefer trusted publishing/workload identity where registries support it, conditioned on repository, workflow, branch/tag, and environment.
- Protect release workflows with reviews, CODEOWNERS, tag protection, and isolated release execution permissions.
- Require approval workflows or two-person control for high-impact packages or especially sensitive releases.
- Monitor changes in maintainer permissions, new tokens, off-schedule releases, and unusual metadata changes.

### Poisoned registries, proxies, and mirrors

Registries or proxies can be misconfigured, administratively compromised, or serve altered content due to mis-caching. Improperly synced mirrors can retain stale versions, serve new metadata with old content, or distribute substituted packages. If a pipeline relies solely on downloading over HTTPS without verifying content and identity, it can still receive unintended packages from a legitimate-looking yet compromised endpoint.

Controls:

- Restrict who can publish, delete, overwrite, or alter proxies/mirrors; separate registry administration rights from production deploy rights.
- Use TLS to protect transport while verifying digests/signatures at the package or artifact level.
- Enable audit logs for publish, delete, retag, upstream config changes, and permission management operations.
- Synchronize mirrors under control, recording upstreams, sync timestamps, and digests; establish procedures for when upstreams yank or flag malicious packages.
- Configure appropriate retention and immutability policies for published versions; control deletion and re-publication of the same version.
- Test registry recovery from trusted sources and re-verify contents after recovery.

### Version replacement or tag overwriting

A manifest may specify a version such as `1.4.2`, yet a registry or repository may still allow content at that version to be replaced. For containers, tags like `stable` or `latest` can move to point to a new digest. For source dependencies, Git branches or tags can be moved. Consequently, a version string is not always an immutable content identifier.

Controls:

- Lock specific versions and commits/revisions; where supported by package managers, record content checksums or hashes in lockfiles.
- Use digests for container images and artifacts at deployment instead of tags alone.
- Enable policies preventing overwriting published versions; control retagging and deletion.
- Compare approved digests with actual digests at deploy time.
- When updating dependencies, submit manifest/lockfile changes through pull requests and review them like source code changes.

### Cache poisoning and untrusted build data

Package caches, build caches, action caches, and workspaces can carry data from prior runs into subsequent runs. If an untrusted pull request job can write to a cache that a privileged release job reads, malicious data can cross job boundaries. Caches restored from overly broad keys or not bound to lockfiles can also inject old or wrong dependencies into builds.

Controls:

- Partition caches by repository, branch, and trust tier; untrusted jobs must not write caches consumed by release jobs.
- Include lockfile hashes, toolchain versions, and critical parameters in cache keys.
- Never treat caches as a source of truth; verify integrity or re-fetch from trusted registries during release builds.
- Restrict cache read/write permissions and log the source of restored caches.
- Purge or isolate caches upon signs of compromise; do not reuse suspect caches during investigations.

### Tampering on the runner or after check steps

A package can be downloaded and scanned properly, yet a subsequently compromised runner can modify workspace files, replace binaries, alter scan results, or generate a different artifact. If the deploy step merely trusts a "scan passed" status passed via variables or artifacts controlled by the same runner, that evidence can be forged.

Controls:

- Isolate runners, use ephemeral environments, and restrict OS privileges and network egress.
- Separate build, signing/attestation, and deploy jobs; issue distinct identities and credentials for each job.
- Generate provenance from a verifiable builder, bound to the actual digest of the artifact.
- Sign or attest artifacts using constrained workload identities; never let untrusted build code access signing keys.
- Verify signatures, signers, provenance, and digests in an independent consuming system before deployment.
- Protect logs and gate results from modification by the job under inspection.

## 4. Using STRIDE to classify threats

STRIDE suggests threat categories across components or data flows. Do not force every category onto every system; use it to check whether the model misses any risk type.

| STRIDE category | Questions in package/artifact context | Examples |
|---|---|---|
| Spoofing | Can a component impersonate a package, namespace, maintainer, or builder? | Lookalike spoofed package; workflow impersonating a trusted build source |
| Tampering | Who can alter package contents, metadata, lockfiles, caches, or artifacts? | Version overwriting; replacing binary after scan; altering manifest in registry |
| Repudiation | Can we determine who published, downloaded, signed, approved, and deployed? | Registry lacking audit logs; shared signing key untraceable to an identity |
| Information disclosure | Can packages/scripts read secrets or internal data during build? | Lifecycle script reading registry tokens or environment variables |
| Denial of service | Can an attacker block dependency downloads, break caches, or make registries unavailable? | Deleting key packages; corrupting mirrors; creating versions that break resolvers |
| Elevation of privilege | Can packages or jobs exercise runner/deployer permissions beyond needed levels? | Install script stealing cloud credentials; build dependency running in job with production rights |

STRIDE does not replace data-flow analysis or risk assessment. A good threat model connects each threat to assets, exploitation conditions, impact, existing measures, evidence, and accountable owners.

## 5. Analyzing attack paths from source to runtime

Describe the sequence of events an attacker needs to achieve. The following is a hypothetical attack path:

1. An attacker controls an upstream package or creates a spoofed package resembling an internal dependency.
2. Resolver, namespace, or manifest configuration causes the pipeline to pick that package.
3. The runner downloads the package and runs its install script or dependency code during build/test.
4. Malicious code reads tokens, alters workspaces, modifies outputs, or creates artifacts with hidden behavior.
5. The pipeline builds an artifact and stores it in the registry without attaching or verifying provenance.
6. The deploy job uses a mutable tag or trusts gate results generated by the same runner.
7. The malicious artifact enters staging/production and can access resources with the application's privileges.

At each step, look for an independent blocking point. For example: namespace binding blocks step 2; lockfile/hashes and source verification reduce package substitution; runners without secrets reduce step 3 impact; builder/provenance and signatures expose tampering in steps 4–5; deployment digest checks and policies block steps 6–7.

Not every control blocks every attack path. Lockfile hashes detect content differing from locked content, yet if an attacker modifies both manifest and lockfile in a merged pull request, the new hash may be technically valid. Therefore, lockfile changes require review, dependency sources must be inspected, and policies must evaluate new packages. Signatures authenticate signing identities, but do not protect if signing keys or publishing accounts are abused. SBOMs show which components are present, but do not by themselves stop malicious packages from running.

## 6. Risk assessment and remediation prioritization

Risk assessment should examine at least four factors:

- **Exploitability:** how easily can an attacker publish packages, hijack accounts, alter registries, or influence runners?
- **Reach:** is the package used by one experimental job or hundreds of applications; is it installed automatically or only upon user action?
- **Execution privileges:** does dependency code run in a secret-free sandbox or in a job holding registry write, cloud token, or deployment permissions?
- **Impact:** to what extent can the package tamper with artifacts, steal credentials, access data, alter infrastructure, or disrupt releases?

A qualitative matrix can align priority order. Levels must be defined in organizational policy; this table only illustrates the reasoning.

| Likelihood | Impact | Suggested remediation priority |
|---|---|---|
| High | High | Urgent: isolate download/execution paths, revoke related credentials, and verify affected artifacts |
| High | Medium | High: add gates or restrict permissions before the next release |
| Medium | High | High: source controls, signatures/provenance, and independent approvals |
| Low | High | Investigate assumptions, reduce blast radius, and prepare detection/response |
| Low | Low | Monitor and handle within the normal dependency management cycle |

Do not judge a package solely by CVE count. A package with zero CVEs can still be malicious or spoofed; a package with CVEs also requires evaluating exploitability, call paths, and usage scope. For packages running install scripts or used inside build tools, runner privileges often significantly alter the impact level.

## 7. Designing controls across pipeline stages

### Before a dependency is accepted

- Use repository-managed manifests and lockfiles; review additions, removals, and version upgrades.
- Verify names, namespaces, registries, source repositories, and publisher identities.
- Establish policies for new dependencies: owner, purpose, license, maintenance level, release practices, and replaceability.
- Inspect both direct and transitive dependencies; store dependency graphs or SBOMs to know which packages enter the product.
- Use governed allowlists/denylists; exceptions require rationale, approvers, and expiration dates.

### When downloading and extracting packages

- Use TLS and approved registries; validate endpoints and explicit namespace configurations.
- Verify checksums/integrity or signatures per ecosystem capabilities.
- For package managers supporting hash locking, keep hashes in lockfiles and require resolvers to verify contents.
- Control install scripts, plugins, and dynamic download tools; execute inside isolated runners with least privilege.
- Log package source, version, digest, download timestamp, and pipeline run ID.

### During the build

- Pin toolchains and build images to approved versions/digests.
- Never use privileged runners for untrusted pull request code.
- Partition caches by trust domain; verify cache keys and data sources.
- Restrict egress so dependency scripts cannot arbitrarily exfiltrate data externally.
- Run SCA, malware scanning, or appropriate policy checks; store results with build identifiers.
- Never issue signing keys, production secrets, or deploy permissions to jobs responsible only for compilation.

### When packaging and storing artifacts

- Build artifacts from reviewed commits and record commit SHA, workflow, builder, toolchain, and dependencies.
- Compute artifact digests post-build; all SBOMs, scan reports, and attestations must bind to that digest.
- Use registries with clear write/read/delete permissions; restrict overwriting published versions or tags.
- Sign artifacts or provenance using verifiable identities; signing keys must not be accessible to dependency code.
- Store artifacts and evidence in areas with access control, retention, and audit logging.

### Before deployment

- Use immutable digests to select artifacts; do not rely solely on tag names or versions.
- Verify signatures, signer identities, provenance, source commits, builders, and release policies.
- Reconcile SBOMs with dependency policies and the latest relevant vulnerability intelligence.
- Verify the deployed artifact is the exact artifact that passed tests/gates, without rebuilding or re-fetching uncontrolled packages.
- Require risk-appropriate approvals for production; record approvers and exception rationales.
- Log actual deployed digests and link them to pipeline runs, environments, and deployment events.

## 8. What do hashes, signatures, SBOMs, and provenance prove?

These pieces of evidence complement one another. Understanding the limits of each avoids creating a false sense of security.

| Evidence | Can help verify | Does not by itself prove |
|---|---|---|
| Version/lockfile | Intended dependency, selected version or revision | That the publisher is trustworthy or the lockfile was not modified unauthorizedly |
| Hash/digest | Received content matches a known digest | That the content is safe or the digest came from a trusted source |
| Signature | Content/statement was signed by the corresponding key/identity and unchanged after signing | That the signer was not compromised, the package is benign, or release practices meet standards |
| SBOM | Declared components, versions, and dependency relationships in the artifact | That the SBOM is complete/accurate if its generation process was flawed or tampered with |
| Provenance | Claimed source, builder, process, and parameters for the artifact | That the builder was completely secure if builder identity or infrastructure was compromised |
| Attestation | Structured statement bound to a subject/digest and creating identity | That the claim is truthful if the producer is untrusted or the consumer skips policy checks |
| Audit log | Who performed an action and when, if logs are protected | That no actions occurred outside the logging system or that logs were not tampered with |

A meaningful verification chain typically works as follows: the lockfile specifies expected dependencies; the resolver downloads from approved sources; hashes/signatures confirm content; the builder produces the artifact; provenance records source and process; the SBOM describes components; the signer creates attestations; and deployment verifies all evidence against policy and uses the exact digest.

Standards and tools such as SLSA provenance, in-toto attestations, Sigstore/cosign, or SPDX/CycloneDX SBOM formats can support parts of this chain. Simply invoking a standard or tool name creates no assurance on its own. Inspect signer configs, identity sources, builders, predicate contents, evidence storage, and deployment-side verifier policies.

## 9. Example dependency and artifact controls

The example below is **policy pseudocode**, not configuration for direct use in a specific package manager or CI platform:

```yaml
dependency_policy:
  allowed_registries:
    - internal_registry
    - approved_public_proxy
  internal_namespaces:
    - "@company/*"
  require:
    - reviewed_manifest_and_lockfile
    - pinned_version_or_revision
    - integrity_hash_when_supported
    - source_recorded
  reject:
    - unapproved_registry
    - mutable_reference_for_release
    - unknown_package_namespace

build_policy:
  runner:
    trust_pool: isolated_release
    ephemeral: true
    production_secrets: false
  cache:
    share_with_untrusted_jobs: false
    key_includes_lockfile_hash: true
  outputs:
    - artifact_digest
    - sbom
    - build_provenance
    - signed_attestation

deployment_policy:
  require:
    - immutable_artifact_digest
    - signature_valid
    - signer_identity_approved
    - provenance_matches_source_and_builder
    - sbom_policy_passed
    - security_gate_passed
    - environment_approval
  deploy_by_digest: true
```

This model enforces checks at three points: when dependencies are resolved, when artifacts are built, and when artifacts are consumed. A useful policy must be enforced where actions can be rejected. If it only generates reports while the registry/deployer still accepts anything, the policy creates no barrier.

### Example lockfile with hashes

Some ecosystems support lockfiles storing checksums or hashes so the package manager verifies downloaded contents. Conceptual example:

```text
package: example-library
version: 2.4.1
source: approved-registry
integrity: sha512-<expected-content-digest>
```

Upon downloading a package, the tool compares content against the locked hash. If they differ, installation must fail or require explicit investigation. Never blindly update hashes just to make a build pass without verifying the root cause. Hashes must be reviewed alongside lockfile changes and obtained from a trusted process. Field structure and hashing methods depend on the package manager; the example above illustrates the concept only.

### Example digest-based artifact verification

For container images, readable tags help operations, yet deployments should reference immutable digests after verification. Illustrative workflow:

1. Build image from a reviewed commit.
2. Compute image digest and store the artifact in the registry.
3. Generate SBOM, provenance, and signature bound to the digest.
4. Security gate checks digest, signature, signer, source, and policy.
5. Deployment system pulls the exact digest that passed the gate.
6. Audit record logs the actual digest running in the environment.

If the tag is updated after step 4, digest-based deployment still retrieves the exact verified content. Deploying by tag alone risks receiving different content than what passed the gate.

## 10. Security gates for packages and artifacts

Security gates should produce clear outcomes: pass, fail, or manual review required. "Unable to scan", "no data", or "unknown source" do not equate to pass.

| Gate | Check conditions | On failure |
|---|---|---|
| Dependency intake | Namespace, registry, version, repository, and owner approved | Block adding dependency; require source verification |
| Lockfile review | Manifest/lockfile changes reviewed; hashes/revisions valid | Block merge or require justification |
| Package integrity | Hash/signature matches; download source complies with policy | Stop build, quarantine package, and save evidence |
| Build environment | Runner, toolchain, cache, and permissions meet baseline | Do not release artifacts from that build |
| Artifact provenance | Digest, commit, builder, and workflow linked | Reject signing or release |
| Release verification | Signature and signer approved; SBOM/provenance pass policy | Do not promote artifact |
| Deployment | Digest matches, policy passes, and approval valid | Reject deployment, generate audit event |

To keep gates trustworthy:

- Clearly designate policy owners and exception approvers.
- Record policy versions, scanner versions, advisory data, and check outcomes.
- Never allow build jobs to alter gate results or grant themselves gate bypasses.
- Use independent verifiers at the registry or deployment point whenever possible.
- Exceptions must have scope, rationale, expiration, and a remediation plan.
- Periodically test that gates actually block artifacts with bad digests, invalid signers, or missing provenance.

## 11. Analysis scenario: internal package replaced by public package

Suppose a development team has an internal dependency `@company/payment-rules`. A package manager configuration change detaches the `@company` namespace from being exclusive to the internal registry. On the next build, the resolver can look up the package from a public registry. An external party registers a package with the same name or claims an unreserved name, then publishes a version selected by the resolver.

**Threatened assets:** code execution in the build, tokens accessible from the runner, application artifacts, and production data processed by the application.

**Attack path:** source config relaxed → resolver picks wrong registry → runner downloads unexpected package → install script or package code executes → artifact contains malicious changes → gate fails to check source/digest → deployment accepts artifact.

**Indicators to look for:** lockfile or resolver logs showing a different registry source; altered package metadata/repository; unusual new version appearing; new install scripts; mismatched package digest; unexpected egress connections from runner; missing artifact provenance or wrong builder recorded.

**Preventive controls:** bind internal namespaces to internal registries; review package manager configurations; lock versions and hashes; use allowlisted proxies; withhold secrets during dependency installation; separate build jobs from deploy; generate provenance and verify artifacts at deploy.

**Response if already occurred:** halt related releases; identify affected timeframe and pipeline runs; quarantine package and caches; revoke/rotate potentially exposed tokens; determine which artifacts were built from that package; block affected digests; rebuild from verified commits and dependencies; inspect environments that received affected artifacts; notify application owners and preserve investigative evidence.

Deleting the package from manifests or removing the version from the registry is insufficient if artifacts were already built and deployed. Trace digests from builds to runtime environments to determine the exact blast radius.

## 12. Responding when a package or artifact is suspected compromised

When anomalies appear, prioritize preserving evidence and limiting spread. A procedure may include:

1. **Halt release flows:** temporarily block promotion/deployment of affected artifacts; lock write or retag rights if registry abuse is suspected.
2. **Determine scope:** identify package name, namespace, version, digest, source, pipeline runs, commits, builders, and consuming applications.
3. **Quarantine sources:** block suspect packages or registry endpoints; isolate caches; retain copies of packages and metadata for investigation.
4. **Protect identities:** revoke publish tokens, registry credentials, keys, or workload identities potentially abused; rotate readable secrets.
5. **Inspect artifacts:** compare digests, signatures, provenance, and SBOMs; determine which dependencies produced which artifacts and where they were deployed.
6. **Clean and re-release:** build from verified sources on clean runners using trusted dependencies/registries and generate fresh evidence.
7. **Controlled recovery:** deploy verified digests, monitor behavior, and keep rollback ready.
8. **Lessons learned:** identify root causes, add gates, update threat models, and audit other projects sharing dependencies or runners.

Do not delete logs, caches, or suspect packages before collecting necessary evidence. If a package must be removed from a registry to stop new downloads, preserve copies, digests, and metadata per investigative procedures. Coordinate with registry providers or upstream maintainers when the incident extends beyond internal control.

## 13. False assumptions that weaken threat models

- **"HTTPS is enough."** TLS protects the channel to an authenticated endpoint; it does not prove the endpoint or package inside was not compromised.
- **"Matching name and version is enough."** Packages can be overwritten, resolved from a different registry, or published by a hijacked account.
- **"Lockfiles always protect content."** Lockfiles work only according to package manager mechanics and are trustworthy only if lockfile changes are controlled; attackers can modify lockfiles too.
- **"Having a signature means it is safe."** Signatures must bind to trusted identities and policies; signing keys or publishing accounts can be abused.
- **"Having an SBOM means dependencies are controlled."** An SBOM is an inventory, not a preventive control; it can be incomplete or inaccurate if its generation process is untrusted.
- **"Internal registries cannot be attacked."** Internal registries still have administrative permissions, upstreams, proxies, caches, and credentials to protect.
- **"Scan pass means the artifact was inspected."** Confirm scan results bind to the exact deployed digest, not a different artifact.
- **"Rebuilding will fix it."** Rebuilding from the same compromised source or cache can reproduce the malicious artifact. Clean the environment, verify sources, and rebuild with a trusted builder.

## 14. Threat model checklist

When reviewing a pipeline or new package, verify:

- [ ] Enumerated direct packages, transitive dependencies, toolchains, actions/plugins, and base images.
- [ ] Defined valid registries/namespaces for each package group.
- [ ] New dependencies and lockfile changes have owners, reviews, and rationale.
- [ ] Resolvers cannot silently fetch internal packages from public sources outside policy.
- [ ] Versions/revisions are pinned; hashes or integrity are verified where supported by the ecosystem.
- [ ] Registries/proxies/mirrors have appropriate authorization, audit logs, and anti-overwrite policies.
- [ ] Maintainer accounts, publish tokens, and signing keys are protected, scoped, and revocable.
- [ ] Runners downloading/installing dependencies are isolated with no unnecessary secrets or deploy permissions.
- [ ] Caches are partitioned by trust tier and do not pass data from untrusted jobs to privileged jobs.
- [ ] Artifacts have immutable digests, SBOMs, and provenance bound to exact contents.
- [ ] Signatures are verified against signer identity and policy at the point of consumption.
- [ ] Deployments use gate-passed digests and log actual running artifacts.
- [ ] Affected packages can be traced to pipeline runs and environments that received artifacts.
- [ ] Procedures exist to halt releases, revoke credentials, quarantine caches, and rebuild from trusted sources.

## Conclusion

The risk of spoofing, substituting, or modifying software packages appears at many points: dependency names and namespaces, maintainer accounts, registries/proxies, lockfiles, caches, runners, artifact registries, and deployment steps. The threat model must connect those points into a flow with clear assets, actors, permissions, boundaries, and evidence.

A pipeline can manage this risk when it knows where packages come from, what content is downloaded, which builder created the artifact, and which digest is actually deployed. Lockfiles, hashes, signatures, SBOMs, provenance, and audit logs answer different questions; security gates must enforce them against policy where acceptance or rejection authority resides. When a piece of evidence is missing, invalid, or mismatched, the release must stop for verification.
