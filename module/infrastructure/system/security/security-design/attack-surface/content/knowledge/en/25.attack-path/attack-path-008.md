# Supply chain path

## Learning Objectives

After this lesson, you will be able to:

- Model attack paths traversing components and participants in the software supply chain.
- Identify how attackers pivot from dependencies, developer accounts, or build pipelines to artifacts and production environments.
- Distinguish entry points, preconditions, pivot steps, gained privileges, and final impacts.
- Assess paths based on reachability, privileges, control strength, and impact rather than merely counting vulnerabilities.
- Select preventive, detective, and containment controls at points capable of severing the attack path.
- Test and monitor changes that could introduce new supply chain attack paths.

## 1. What is a supply chain path?

The software supply chain consists of components, people, and services involved in creating, packaging, distributing, deploying, and operating software. This chain can include source code, developers, source code management systems, third-party libraries, build tools, CI/CD, runners, artifact stores, signing systems, container registries, SaaS providers, and deployment platforms.

A **supply chain path** is the sequence of steps an attacker can follow to turn an initial weakness or access in the supply chain into the ability to alter software, hijack build/deploy privileges, or impact runtime environments. A path may start from a malicious package, compromised maintainer account, misconfigured CI workflow permissions, compromised runner, substituted artifact, or leaked deployment credential.

Path-based analysis helps answer key questions:

- Where is the entry point and who can reach it?
- Which conditions or permissions does the attacker need to reach the next step?
- Which component trusts the output of the preceding component?
- Can the path reach secrets, signed artifacts, deployment permissions, or production data?
- Which control can block the path earliest, and which controls limit impact if earlier steps fail?

Within SECURITY_SECURITY_DESIGN_ATTACK_SURFACE, a supply chain path is a type of attack path connecting assets, identities, entry points, data flows, and trust boundaries. An individual package may have a vulnerability, yet risk increases sharply when the package is built in a runner holding secrets, artifacts are automatically trusted, and pipelines hold production deployment permissions.

## 2. Modeling the supply chain as a graph

Do not draw the supply chain merely as a list of tools. Model it as a graph of nodes and edges:

- **Nodes:** repositories, packages, maintainer accounts, workflows, runners, secret stores, artifacts, registries, signing services, deployment identities, clusters, or workloads.
- **Edges:** reading code, downloading dependencies, executing scripts, retrieving secrets, producing artifacts, signing, publishing, pulling images, deploying, or granting permissions.
- **Trust boundaries:** between the organization and upstream, between external pull requests and pipelines holding secrets, between build and signing, between registries and production, or between test and production environments.
- **Conditions:** valid tokens, write permissions, triggered workflows, accepted artifacts, or deployment-permitting policies.

An attack path commonly takes this form:

```mermaid
flowchart LR
    A[Dependency / maintainer / PR] --> B[Source repository]
    B --> C[CI workflow]
    C --> D[Build runner]
    D --> E[Secrets and build identity]
    D --> F[Artifact]
    F --> G[Signing and provenance]
    G --> H[Artifact registry]
    H --> I[Deployment pipeline]
    I --> J[Production workload]
    J --> K[Data and service identities]
```

The diagram shows a general path; not every system includes every node or follows this exact order. Add branches such as package mirrors, caches, reusable workflows, self-hosted runners, GitOps controllers, container base images, Terraform modules, and external build providers when present in the actual architecture.

### Distinguishing legitimate paths from abusable paths

A legitimate edge such as "CI reads a secret to publish an artifact" is also an abusable edge if the workflow triggers from an untrusted pull request. A service account created for deployment can become a pivot step if its token is provided to jobs broader than needed. Therefore, every edge must record actor, permissions, trigger conditions, crossing data, and controls.

## 3. Common entry points

| Entry point | How it is abused | Possible next steps |
|---|---|---|
| Dependency or package manager | Hijacked package, typosquatting, dependency confusion, malicious version, or install script. | Malicious code executes on developer machines or build runners. |
| Repository and maintainer accounts | Phished account, leaked token, overly broad write access, or weak branch protections. | Modify code, workflows, releases, or build config files. |
| Pull requests from forks or external contributors | Workflows execute untrusted code on runners holding privileges or secrets. | Read environment variables, access workspace, steal tokens, or tamper with artifacts. |
| CI/CD actions, plugins, or reusable workflows | Third-party component altered, unpinned reference, or broad workflow permissions. | Execute code inside pipelines and leverage job identities. |
| Self-hosted runners | Shared runners retaining workspaces/credentials, uncleaned, or holding broad internal network access. | Pivot to other jobs, other repositories, or internal services. |
| Artifact registries and package repositories | Exposed write credentials, mutable tags overwritable, broad publish rights, or weak origin checks. | Replace packages/images pulled by deployment environments. |
| Signing services or key management | Broad access to signing keys or signing service fails to verify build source. | Sign forged artifacts so consumers mistakenly trust them. |
| Deployment identities and GitOps | Deployment tokens holding cluster/admin rights, unseparated environments. | Alter workloads, secrets, policies, or production configurations. |
| Service providers | Third-party SaaS account or system compromised. | Alter workflows, artifacts, updates, or integration data. |

Entry points can sit outside the main repository. For instance, a base image updated from a public registry, an action referenced by a mutable tag, or a reusable workflow pulled from another repository are all dependencies influencing build output.

## 4. Representative attack paths

### 4.1 Malicious dependency reaching the build runner

A new package or updated version enters the dependency tree. During installation, the package can run install scripts or be imported during the build step. If the runner holds tokens, secrets, or internal network access, dependency code can exercise those privileges. The resulting artifact can then contain modified code.

Conditions making this path feasible typically include: packages accepted without provenance checks, lockfiles unused or unreviewed, install scripts running with broad privileges, runners holding long-lived secrets, and automatic artifact publishing.

### 4.2 Untrusted pull request entering a workflow with secrets

A workflow runs tests for a pull request from a fork. If the workflow uses an event or configuration granting access to secrets, write tokens, or self-hosted runners with internal network access, contributor-controlled code can execute in a higher-privilege context.

Points to check are the event trigger source, default token permissions, granted secrets, selected runner, checkout step, and whether the workflow can invoke other workflows. Separate untrusted-code test jobs from publish or deploy jobs holding secrets.

### 4.3 Modified third-party CI component

A workflow calls an action, plugin, or reusable workflow using a mutable tag. If that reference is hijacked or updated unexpectedly, the next build can execute new code without any corresponding change in the application repository.

When reviewing, trace all transitive actions and workflows, identify their sources, whether versions or commits are pinned, permissions granted by the job, and how changes are detected.

### 4.4 Artifact or image substituted post-build

The build produces a legitimate artifact, yet the registry allows overwriting tags or publish credentials are exposed. Deployments pull images by tags such as `latest` and can receive content differing from the tested artifact. Without verifying digest, signature, and provenance at deployment time, build controls do not protect the consumer.

### 4.5 Abused deployment credentials

A CI job holds a long-lived token with cluster-admin permissions. If a dependency, action, or runner is compromised, the token can be used to alter deployments, create new workloads, or read secrets. The path from build to production becomes short because the build identity was granted excessive privileges.

### 4.6 Compromised maintainer or upstream

An attacker compromises a maintainer account or upstream publishing rights. A new version can be released through valid upstream procedures yet contain malicious content. If the organization auto-updates without review policies or provenance checks, the change can enter builds.

## 5. Example of modeling an attack path

Suppose a web application uses third-party packages, builds via CI, and deploys to Kubernetes. The pipeline uses a self-hosted runner that fetches registry tokens and deploy credentials from a secret store. Deployment references images by tag.

| Step | Nodes and edges | Condition to proceed | Affected assets or privileges |
|---|---|---|---|
| 1 | Malicious package added to dependency tree. | Pull request merged or dependency auto-updated. | Source code and dependency manifest. |
| 2 | Install/build script runs in runner. | Runner executes scripts without sufficient isolation. | Workspace, processes, and job environment variables. |
| 3 | Malicious code reads credentials inside job. | Secrets unnecessarily exposed to build job. | Registry token or deploy token. |
| 4 | Artifact or image modified and published. | Job has registry write rights without independent verification. | Distributed artifact. |
| 5 | Deployment pulls altered tag. | Production uses mutable tags without checking digest/provenance. | Production workload. |
| 6 | Workload runs injected code. | Admission and runtime fail to verify artifacts or restrict permissions. | Data, service identities, and internal services accessed by the workload. |

```mermaid
flowchart TD
    A[Compromised package] --> B[Build runner executes script]
    B --> C{Does runner hold secrets or write rights?}
    C -- Yes --> D[Credentials exposed]
    C -- No --> X[Path blocked at build]
    D --> E[Artifact / image altered]
    E --> F{Do registry and deploy verify digest, signature, provenance?}
    F -- No --> G[Forged image deployed]
    F -- Yes --> Y[Non-compliant artifact rejected]
    G --> H[Production workload impacted]
```

This path illustrates how a dependency issue can turn into production risk when multiple conditions align. Detecting a package with a CVE is insufficient to conclude an attack path is feasible; you must determine whether the package is used in build or runtime, whether affected code executes, what permissions the runner holds, and whether the artifact reaches production.

## 6. Assessing attack paths

For each path, record the following attributes:

| Attribute | Questions to answer |
|---|---|
| Entry point | Which package, account, PR, workflow, runner, or registry does the attacker start from? |
| Reachability | Is the entry point reachable publicly, by contributors, vendors, or only internally? |
| Preconditions | Which write permissions, valid tokens, maintainer actions, workflow triggers, or specific configs are needed? |
| Execution | At which step is malicious code or data executed/consumed? |
| Privilege transition | Which privileges are elevated or transferred from one identity to another? |
| Trust transition | Which component trusts the build output, signature, artifact, or release of the previous component? |
| Persistence | Can changes persist in packages, caches, artifacts, tags, runners, or deployments? |
| Impact | Which source code, signing keys, production workloads, data, or services can be impacted? |
| Detection | Which logs, attestations, audit events, or telemetry can detect each step? |
| Breakpoints | Which controls can sever edges or constrain privileges at that point? |

### Prioritizing by likelihood and impact

Do not rank solely by CVE count or a single component's severity. Prioritize paths with easily reachable entry points, few preconditions, high privileges, wide propagation potential, and major impact. Also consider the trust systems place in the artifact or identity at the end of the path.

A qualitative evaluation approach:

- **Likelihood:** ease of reaching the entry point, execution feasibility, privilege requirements, and component prevalence.
- **Path:** number of boundaries to cross, required permissions, independent controls, and detectability at each step.
- **Impact:** affected environment, accessible data, signing/publishing rights, ability to alter software, and tenant scope.
- **Evidence confidence:** whether logs, inventories, SBOMs, provenance, and configs are sufficient to prove the path.

If it is unknown which secrets a runner can access or whether deployment checks digests, record that as an evidence gap and prioritize verification. Never assume a control exists merely because the platform supports the feature.

## 7. Controls to sever attack paths

### Protecting source code and developer identities

- Enable phishing-resistant MFA for accounts with write, release, repository admin, and CI admin permissions.
- Enforce branch protection, required reviews, CODEOWNERS, and approval rules for workflows, dependency manifests, build scripts, and release configurations.
- Scope token permissions by repository, branch, environment, and lifetime; revoke unused tokens.
- Protect release processes and maintainer privilege changes; alert when maintainers are added or protection rules change.
- Verify anomalous changes in dependency lockfiles, workflows, and build configuration files.

Commit signing can provide additional evidence of the signer and commit integrity, yet it does not prove code is benign or that the signing account wasn't compromised. Combine with reviews, identity controls, and testing.

### Managing dependencies

- Use lockfiles and pin versions; for high-reproducibility environments, verify package checksums or digests.
- Restrict allowed registries, namespaces, and package sources; control dependency confusion and typosquatting.
- Review direct and transitive dependency changes, especially new packages, new maintainers, install scripts, and publish permissions.
- Scan for vulnerabilities and malware by risk; determine whether the package is actually used by build or runtime.
- Consider disabling install scripts or running them in sandboxes when unnecessary; prevent package scripts from accessing secrets and unrelated internal networks.
- Manage authenticated mirrors/caches, retention, and procedures for handling yanked/recalled packages.

Lockfiles improve reproducibility, yet do not make packages safe. Hashes confirm content matches the pinned value; if the source generating the pinned value was already compromised, hashes do not prove trustworthy origin.

### Isolating and minimizing CI/CD privileges

- Use ephemeral runners for risky jobs; destroy workspaces and credentials after each job.
- Separate runners for untrusted PRs, internal builds, releases, and production deployments.
- Issue read-only tokens by default; enable write permissions only for jobs that genuinely need them.
- Use short-lived credentials and workload identity/OIDC scoped to repository, ref, workflow, and environment.
- Never pass secrets to workflows running code from forks or untrusted pull requests.
- Restrict runner egress and network access; prevent build runners from directly reaching all internal systems.
- Pin actions or reusable workflows to immutable commits; review updates and inventory transitive dependencies.
- Separate build steps from signing and publishing; signing requires policy verifying build source and builder identity.

### Protecting artifacts, registries, and signing

- Use immutable artifacts or reference by digest; avoid deploying to production via overwritable tags.
- Restrict push, delete, retag, and registry admin permissions; use dedicated identities per pipeline and environment.
- Sign artifacts or images using a key management service; restrict who can request signatures and which artifacts qualify.
- Generate provenance/attestations binding artifacts to repository, commit, builder, workflow, and build parameters.
- Generate SBOMs for artifacts and maintain links among SBOM, digest, and release version.
- Retain artifacts, signatures, provenance, and build logs per retention policies for investigation.

An SBOM is an inventory of declared or detected components; it does not prove an artifact was built securely. Provenance describes build origin and process; it does not inherently prove source code is benign. Signatures prove content hasn't changed since signing and the corresponding key signed it; they do not prove the signing requester was authorized if signing policies are weak.

### Controls at deployment and runtime

- Admission policies verify digests, signatures, provenance, builder identity, repository, and release conditions before allowing workloads to run.
- Reject images of unknown origin, mutable tags, or artifacts failing published policies.
- Use dedicated workload identities with least privilege; never embed long-lived credentials inside images.
- Isolate namespaces, accounts, and environments; restrict secret reads, metadata service access, and outbound network calls.
- Monitor changes to image digests, deployment manifests, service accounts, admission policies, and cluster permissions.
- Maintain rollback or artifact quarantine procedures when a compromised package or image is detected.

## 8. How artifacts, SBOMs, provenance, and signatures complement evidence

These pieces of evidence answer different questions:

| Evidence | Helps answer | Does not prove on its own |
|---|---|---|
| Digest/hash | Does the current artifact match the exact referenced content? | Who created the artifact or whether the artifact is safe. |
| Signature | Which key signed this content, and has it changed since signing? | That the key wasn't abused, the signer had proper authority, or code is benign. |
| SBOM | Which components were listed in the artifact at SBOM generation time? | No hidden components, no vulnerabilities, or trustworthy build process. |
| Provenance/attestation | Which source, builder, and process created the artifact per signed claims? | Source code is benign or builder was completely uncompromised. |
| Vulnerability scan | Which known vulnerabilities did tools detect in components? | No unknown vulnerabilities or complete accuracy of all results. |

Consumers must verify evidence against policies. For example, deployment might require artifacts to be signed by an authorized release pipeline identity, provenance to point to an approved repository and branch, the builder to belong to a standard runner pool, the digest to match the deployed image, and the SBOM to be bound to the same digest.

## 9. Practical example: severing a path from dependency to production

For the attack path in Section 5, multiple independent breakpoints can be placed:

1. Reviewing new dependencies and locking versions lowers the chance of unintended packages entering the source tree.
2. Ephemeral runners, zero secrets in routine build jobs, and restricted egress lower the chance of package scripts stealing credentials.
3. Short-lived registry tokens scoped only to the application's own repository and issued only to release jobs reduce publishing privileges.
4. Signing service signs artifacts only from approved builder identities and workflows; arbitrary build jobs cannot request signatures.
5. Registry uses immutable digests; deployments never pull mutable tags.
6. Admission controller verifies signatures and provenance before permitting images to run.
7. Production workloads use minimal service accounts, network policies, and dedicated secrets; even if an artifact slips past earlier layers, impact remains bounded.

```mermaid
flowchart TD
    A[Dependency modified] --> B{Dependency review and policy?}
    B -- Failed --> X[Reject merge]
    B -- Passed --> C[Ephemeral runner, no unnecessary secrets]
    C --> D[Build and generate provenance]
    D --> E{Builder and workflow authorized to sign?}
    E -- No --> Y[Deny signature]
    E -- Yes --> F[Sign artifact and publish digest]
    F --> G{Admission verifies signature and provenance?}
    G -- No --> Z[Reject deployment]
    G -- Yes --> H[Production workload with least privilege]
```

No single breakpoint guarantees absolute safety. Layers must be independent enough that a single flaw or compromised account does not automatically open the entire path to production.

## 10. Testing and verifying attack paths

Testing should verify both configured controls and actual behavior:

- Test unapproved dependencies or packages from external registries; confirm the pipeline rejects them per policy.
- Verify pull requests from forks receive no secrets, write tokens, or privileged internal runners.
- Verify actions and reusable workflows are pinned; unreviewed reference changes must alert or be blocked.
- Verify runners retain no credentials or workspaces post-job; PR runners cannot reach secret stores or production networks.
- Attempt publishing artifacts from unauthorized identities; registry must reject.
- Alter artifact content after signing or use a different digest; consumers must detect mismatch.
- Supply provenance with wrong repository, commit, builder, or workflow; deployment policy must reject.
- Attempt deploying images using mutable tags or missing signatures; admission policy must block.
- Verify production workloads hold no excess permissions and cannot read secrets from other environments.
- Drill revoking tokens, signing keys, packages, or artifacts and verify rollback/quarantine.

Tests must stay within approved environments and scopes. Never use real malicious packages or production credentials to prove a path; use test artifacts, dummy tokens, sandbox runners, and test policies.

## 11. Monitoring and supply chain incident response

Monitor events that may indicate an edge along the path is being abused:

- Unusual changes to maintainers, deploy keys, repository tokens, or branch protection permissions.
- New dependencies, new packages, newly published versions, or unscheduled registry source changes.
- Workflow changes to permissions, runner labels, action references, reusable workflows, or triggers.
- Runners making outbound connections to unrelated targets, anomalous secret accesses, or unexpected processes.
- Signing requests originating from unauthorized builders, repositories, refs, or workflows.
- Artifact digests, tags, SBOMs, or provenance changing between build and deploy.
- Deployments pulling mismatched digests, disabled admission policies, or service accounts granted extra permissions.

When supply chain compromise is suspected, determine the scope of affected artifacts and versions, halt relevant releases, revoke at-risk credentials, keys, or identities, isolate runners, preserve logs/provenance, and identify deployed workloads. After identifying a clean artifact, re-release from verified source and builders; do not merely retag or delete a package from the registry while overlooking copies already downloaded by consumers.

## 12. Process for mapping supply chain paths

1. **Inventory assets:** list repositories, dependencies, package registries, CI providers, runners, secret stores, signing services, artifact registries, deployment systems, and runtime environments.
2. **Identify actors:** record maintainers, developers, bots, service accounts, vendors, builder identities, and consumers.
3. **Map edges and boundaries:** document read/write rights, triggers, crossing data or secrets, trust transitions, and where artifacts are accepted.
4. **Identify entry points:** which packages, accounts, PRs, workflows, actions, runners, registries, or vendors could be controlled?
5. **Trace pivots:** from entry points through source, build, credentials, artifacts, signing, deploy, and runtime; record conditions required for each edge.
6. **Assess privileges and impact:** determine tokens, secrets, roles, environments, data, and services reachable at each step.
7. **Mark breakpoints:** choose preventive, detective, and impact-limiting controls; verify via configuration and testing.
8. **Prioritize remediation:** address paths capable of reaching production, holding high privileges, or carrying wide blast radius first; explicitly document evidence gaps.
9. **Track changes:** update the model when adding dependencies, actions, runners, registries, vendors, workflows, signing identities, or deployment permissions.

A supply chain path record should contain path ID, entry point, ordered nodes/edges, actors and permissions, preconditions, trust boundaries, involved artifacts, impact, existing evidence, breakpoints, owner, and test status. This allows teams to re-evaluate the path whenever a component or permission changes.

## 13. Common mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Scanning only dependency CVEs | Overlooks accounts, workflows, runners, registries, and deploy rights. | Analyze paths from packages to artifacts and production. |
| Trusting packages due to longevity | Maintainers or publish accounts can still be hijacked; new versions can change. | Monitor origins, versions, publish rights, and behavioral changes. |
| Giving every CI job write access and secrets | PR or dependency code can steal credentials. | Separate jobs, runners, identities, and environments; apply least privilege. |
| Trusting image tags | Tags can be overwritten or pointed to different content. | Deploy by digest and verify signatures/provenance. |
| Treating SBOMs as safety certificates | SBOMs do not prove origin or secure builds. | Combine SBOMs with provenance, signatures, scanning, and consumer policies. |
| Signing artifacts without controlling who can sign | Attackers can ask the signing service to sign untrusted artifacts. | Bind signing identity to source, builder, workflow, and release conditions. |
| Sharing runners across trust domains | Untrusted jobs can affect subsequent jobs or access leftover resources. | Use ephemeral runners, isolate domains, and clean up post-job. |
| Neglecting external workflow dependencies | Indirect actions can alter execution paths. | Inventory, pin, review, and monitor all workflow dependencies. |

## 14. Supply chain path review checklist

- [ ] Inventoried source, dependencies, workflows, runners, registries, signing, deploy, and runtime.
- [ ] Identified entry points and actors capable of altering each node.
- [ ] Documented edges for read/write, execution, publish, signing, and deployment permissions.
- [ ] Untrusted pull requests and dependencies cannot access secrets or privileged runners.
- [ ] Dependencies, actions, base images, and reusable workflows have controlled origins and versions.
- [ ] Runners are isolated, least-privileged, use short-lived credentials, and have clean workspaces.
- [ ] Signing service verifies builder, repository, workflow, and policy before signing.
- [ ] Artifacts have immutable digests, SBOMs, and provenance bound to the exact digest.
- [ ] Registries restrict push, delete, retag, and admin permissions.
- [ ] Deployment verifies signature, provenance, source, and digest prior to execution.
- [ ] Production workloads hold minimal identity, secret, network, and permission scopes.
- [ ] Logs, alerts, breakpoint tests, and revocation/rollback procedures exist.
- [ ] Model updates whenever dependencies, vendors, workflows, runners, or permissions change.

## 15. Self-check

**Scenario 1:** An image carries a valid signature, yet was signed by the identity of an experimental workflow triggered by an external pull request. Should this image be allowed to run in production?

**Suggested answer:** No, if policy permits only approved release pipelines. A signature confirms the signing identity under key mechanics, yet consumers must verify whether the builder, repository, ref, workflow, and release environment are authorized.

**Scenario 2:** An SBOM does not list a vulnerable package. Can we conclude the artifact is unaffected?

**Suggested answer:** You cannot conclude solely from the SBOM. Verify that the SBOM matches the exact digest, generation method and coverage, transitive dependencies, statically bundled or dynamically loaded packages, and whether affected code is actually used.

**Scenario 3:** A CI runner has permission to read a registry secret but lacks deployment rights. Is the attack path completely blocked?

**Suggested answer:** No. An attacker can still publish malicious artifacts if the token permits writing to the registry or modifying artifacts trusted by consumers. Determine exact token scopes, registry policies, signing, and deployment verification.

**Applied exercise:** Pick an application currently being built and deployed. Draw its supply chain path from dependencies or repository to production. For each edge, record actor, permissions, trigger conditions, crossing data/credentials, and verification evidence. Choose the three highest-impact paths, mark existing breakpoints, write at least three test cases per breakpoint, and propose a remediation order based on reachability, privilege, and impact.

## Conclusion

Supply chain paths show how a weakness in a package, account, workflow, runner, or registry can translate into modified artifacts and production impact. To reduce risk, examine the entire path, identify permissions and trust boundaries at every step, and verify artifacts where consumers accept them. Inventories, SBOMs, signatures, and provenance provide complementary evidence; protective effectiveness relies on verification policies, least privilege, isolated runners, deployment controls, and the ability to detect anomalous changes.
