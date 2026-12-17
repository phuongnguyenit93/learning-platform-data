# Defining Protection Goals and Adversary Assumptions

Threat modeling is a systematic way to describe what needs to be protected, who or what can cause harm, what attack paths can occur, and the level of loss if an incident succeeds. For a CI/CD pipeline, this model must consider the entire chain from source code and workflow definitions to runners, dependencies, secrets, artifacts, and deployment environments. Merely listing scanning tools or known vulnerabilities does not indicate whether an attacker can use build job permissions to steal credentials, substitute artifacts, or push unapproved code into production.

This lesson focuses on two foundational decisions: defining protection goals and explicitly stating assumptions about the capabilities of potentially harmful actors. Protection goals specify what must be kept secure. Adversary assumptions specify what capabilities the model needs to defend against, under what conditions, and based on which trust boundaries. These two decisions help teams choose the scope, analyze attack paths, and evaluate whether current controls are sufficient.

Within the scope of DEVSECOPS_PIPELINE_SECURITY, the threat model must cover trust boundaries, least privilege, build provenance, security gates, and deployment auditing. The results need to be usable in pipeline design, configuration, operations, and review, while clearly indicating what has not yet been verified.

## 1. What questions does a threat model answer?

A quality threat model must answer the following questions:

- **What is of value that needs protection?** For example: source code, workflows, secrets, artifact integrity, production deployment permissions, and audit evidence.
- **What outcomes are unacceptable?** For example: unreviewed code being released, an artifact being substituted without detection, production credentials being leaked, or a deployment that cannot be traced back.
- **Who or what component can cause that outcome?** For example: a contributor from a fork, a compromised maintainer account, a malicious dependency, a compromised third-party action, a controlled runner, or an insider abusing permissions.
- **What capabilities and permissions does that actor have?** Can they modify workflows, submit pull requests, run scripts in a job, read environment variables, access the network, write to a registry, or approve deployments?
- **What path connects those capabilities to the assets?** For example: a pull request runs on a runner with a repository write token, and the token is then used to modify workflows or publish artifacts.
- **What controls prevent, detect, or limit the impact?** For example: runner isolation, short-lived tokens, per-job permissions, provenance verification, independent approvals, and tamper-resistant logs.
- **What is being assumed but not yet verified?** For example: that runners are actually destroyed after each job, that only protected workflows receive production credentials, or that audit logs are stored in an independent permission domain.

A threat model is not a list of every imaginable scenario. It is a scoped, evidence-backed, updatable description focused on attack paths that can significantly affect protection goals.

## 2. Defining system scope and boundaries

Before analyzing adversaries, it is necessary to determine which pipelines and which parts of the supply chain are in scope. If the scope is too vague, teams easily miss intermediate components or mistake an assumption for a fact.

A typical scope includes:

| Component | Content to define |
|---|---|
| Source code repository | Repositories, branches, review rules, write permissions, and admin permissions |
| Pipeline definitions | Workflows, shared templates, build scripts, trigger configurations, and job permissions |
| CI/CD platform | Orchestration service, workload identities, platform-issued tokens, and protection settings |
| Runners | Managed or self-hosted runners, isolation method, lifecycle, and host permissions |
| Dependencies and tools | Packages, container images, actions, plugins, compilers, and source registries |
| Secrets and identities | Secret manager, tokens, OIDC, cloud roles, lifetimes, and permission scopes |
| Artifacts | Release packages, images, SBOMs, provenance, signatures, and registries |
| Deployment | Target environments, deploy accounts, approvals, rollout configurations, and rollbacks |
| Audit and monitoring | Log sources, read/write permissions, retention periods, alerts, and investigation procedures |

It is necessary to map data and permission flows between components while marking trust boundaries. For example, code from a pull request is low-trust input; the runner is the execution environment; the secret manager is the credential issuer; the registry is where artifacts are stored; and production is a high-impact environment.

The simple diagram below illustrates a common flow and the boundaries that need evaluation:

~~~mermaid
flowchart LR
    A["Contributors and source code"] --> B["Repository and workflow"]
    B --> C["CI/CD platform"]
    C --> D["Isolated runner"]
    D --> E["Dependencies and tools"]
    D --> F["Secrets or workload identity"]
    D --> G["Artifacts, SBOM, and provenance"]
    G --> H["Release registry"]
    H --> I["Verification and approval job"]
    I --> J["Deployment environment"]
    J --> K["Audit and monitoring"]
    classDef untrusted fill:#fff1f0,stroke:#b42318,color:#7a271a
    classDef managed fill:#ecfdf3,stroke:#027a48,color:#05603a
    class A,E untrusted
    class H,I,J,K managed
~~~

The colors in the diagram only illustrate a classification approach. In practice, trust levels depend on source, identity, policy, and verification evidence. An internal registry can still be compromised; a vendor-managed runner still needs to be evaluated based on configuration and the shared responsibility model.

When a component is outside the team's direct administrative control, it does not mean that component can be ignored. Document which parts the provider is responsible for, which parts the organization is responsible for, and what evidence is used to confirm those commitments.

## 3. Identifying assets to protect

Assets are data, permissions, services, or evidence that have value to the organization. For a CI/CD pipeline, assets are not just source code. Some critical assets reside in the very mechanisms that turn code into releases.

| Asset group | Examples | Impact if compromised |
|---|---|---|
| Code and configuration | Source, workflows, build scripts, pipeline templates | Injecting unauthorized changes, bypassing checks, or controlling output |
| Identities and credentials | Repository tokens, OIDC roles, cloud keys, signing identities | Accessing resources beyond authorized scope, spoofing jobs, or unauthorized publishing |
| Execution environment | Runners, workspaces, caches, build images | Stealing data, modifying output, maintaining persistence, or affecting other jobs |
| Build inputs | Dependencies, base images, actions, plugins, compilers | Executing malicious code or producing trojanized output |
| Release artifacts | Packages, container images, binaries, manifests | Altering distributed or deployed software |
| Provenance evidence | SBOMs, provenance, attestations, signatures | Losing the ability to verify the source and creation process of artifacts |
| Deployment permissions | Production roles, approvals, deployment tokens | Pushing unauthorized versions or configurations into live environments |
| Operational evidence | Audit logs, approval history, gate results | Concealing actions, hindering investigations and accountability |
| Availability | CI service, registry, runner pool, release process | Delaying builds, releases, or service recovery |

Not all assets carry the same level of criticality. Assess value based on business impact, sensitivity, recoverability, blast radius, and legal or contractual requirements. For example, a read-only source code token may have lower impact than credentials with production deploy permissions; however, a source read token can still expose proprietary code or sensitive information.

Indirect assets also need to be identified. A cache is not necessarily a release artifact, but if a writable cache is reused in a high-privilege job, it can become an input that affects the artifact. Logs may not contain application code, but if logs record tokens or approval decisions, they are assets that need protection.

## 4. Translating protection goals into verifiable requirements

Protection goals must describe the desired state and how to verify it. Statements like "the pipeline must be secure" are too vague for selecting controls. Translate them into observable and testable requirements.

### 4.1 Integrity of code and workflows

Only reviewed and authorized changes may enter protected branches or release processes. Workflow definitions, build scripts, and shared templates must have controlled write permissions. Changes that weaken security gates or elevate job permissions must be identified and reviewed proportionately.

Evidence can include review history, branch protection rules, CODEOWNERS permissions or equivalent mechanisms, workflow change audits, and policy check results.

### 4.2 Integrity of the build process

Builds must use specified commits and inputs. Runners, tools, dependencies, and configurations that affect output must be managed. One job must not be allowed to modify the inputs or results of another job outside the defined scope.

Evidence can include commit IDs, lockfiles, dependency digests, runner image versions, job configurations, build logs, and execution environment details.

### 4.3 Integrity and provenance of artifacts

Release artifacts must be tied to a deterministic digest and have evidence indicating which source, builder, and workflow produced them. Consuming systems must verify signatures or attestations against policy before deployment.

Evidence can include digests, SBOMs, provenance, signer identities, verification results, and links between artifacts and build runs.

### 4.4 Confidentiality of secrets and identities

Only jobs with a legitimate need should receive credentials, with minimal scope and lifetime. Untrusted code must not access release secrets or deployment permissions. Credentials must not be written into logs, caches, or artifacts.

Evidence can include job permission configurations, OIDC conditions, secret manager policies, credential issuance history, and log review results.

### 4.5 Separation of privileges and deployment control

Build, publish, approve, and deploy permissions must be separated by trust level. Artifacts should only be deployed to the designated environment after verification and meeting approval conditions.

Evidence can include separate per-environment roles, approval policies, deploy identities, approval history, deployed digests, and deployment logs.

### 4.6 Auditability and investigation capability

A release must be traceable from the running environment back to the artifact, digest, commit, workflow run, builder, gate results, and approving person or workload. Logs must be tamper-resistant with controlled access permissions.

Evidence can include centralized audit logs, event correlations, timestamps, log access permissions, retention periods, and traceability tests for a deployment.

### 4.7 Availability and recoverability

Pipelines, registries, and release mechanisms must be resilient against failures, resource exhaustion, or sabotage. Integrity protections should not eliminate the ability to release emergency fixes through a controlled process.

Evidence can include resource limits, contingency plans, rollback procedures, recovery testing, and recovery time metrics.

## 5. Identifying potentially harmful actors by capability

In threat modeling, an adversary is not necessarily a specific individual. An adversary can be a person, group, compromised account, malware, dependency, service, or compromised infrastructure component. What needs to be described are the capabilities and permissions that the actor can exercise.

A reference list of adversaries for CI/CD pipelines:

| Adversary group | Possible capabilities | Assets or targets commonly aimed at |
|---|---|---|
| Untrusted contributor | Submitting pull requests, modifying source, or triggering jobs that process code | Runners, job tokens, caches, workflows |
| Compromised maintainer account | Reviewing or merging changes, modifying configurations, accessing secrets depending on permissions | Source code, workflows, release permissions |
| Insider abusing permissions | Using legitimate permissions outside intended purpose, altering approvals, or deleting traces if permitted | Artifacts, registries, production, audit |
| Compromised dependency or supplier | Distributing modified packages, actions, images, or tools | Build inputs, runners, artifacts |
| Compromised third-party account or service | Accessing integrations, webhooks, app tokens, or registries per granted permissions | Repositories, pipelines, artifacts |
| Attacker who compromised a runner | Reading workspace, processes, environment variables, tokens, and cache data within access scope | Secrets, build outputs, related jobs |
| Attacker with cloud or registry credentials | Calling APIs, reading/writing resources per exposed role or token | Artifacts, deployment environments, data |
| Attacker targeting the CI/CD platform | Affecting the control plane or orchestration service within compromise scope | Workflows, runners, workload identities, logs |
| Disruptive attacker | Exhausting runners, quotas, registries, or dependent services | Build and release availability |

Do not assume all adversaries have the same capabilities. Someone submitting a pull request from a fork normally lacks repository administrative permissions. However, if the pipeline grants overly broad secrets or tokens to the job running that code, the submitter can exploit the permissions granted to the job. A compromised dependency might lack repository access, yet its install script can run inside the runner and use permissions present at installation time.

Clearly distinguish:

- **Identity:** who or what component is performing the action.
- **Capability:** what technical action can be performed.
- **Permission:** what the system allows that identity to do.
- **Opportunity:** what conditions make the capability usable.
- **Target:** what asset or outcome the action can affect.

A good model does not assign definitive motives to an adversary without evidence. Hypothesized motives such as financial gain, sabotage, or intellectual property theft can be noted, but control prioritization should primarily rely on capabilities, attack paths, and impact.

## 6. Explicitly stating adversary assumptions

An assumption is something accepted as a basis for analysis that may not hold true in all situations. Without stating assumptions explicitly, teams may inadvertently rely on nonexistent conditions, such as assuming runners are always clean, secrets are always masked in logs, or approver accounts cannot be compromised.

Each assumption should state its content, rationale, existing evidence, confidence level, verification owner, and impact if the assumption is false.

Examples:

| Assumption | Evidence to seek | If assumption is false |
|---|---|---|
| Jobs processing pull requests from forks do not receive release secrets | Workflow configuration, job permissions, and secret access tests | Untrusted code can extract credentials and expand privileges |
| Runners for untrusted jobs are isolated and destroyed after execution | Runner configuration, lifecycle logs, consecutive job tests | Malicious code or data can persist and affect subsequent jobs |
| CI tokens have short lifetimes and narrow scopes | Token configuration, roles, and credential issuance logs | Leaked tokens can be used to access multiple resources |
| Only verified artifacts are deployed | Deploy policies and verification results in logs | Substituted or unknown-origin artifacts can enter production |
| Workflow modifiers cannot unilaterally bypass all gates | Review rules, branch protection, independent approvals | A compromised account can alter workflows and disable controls |
| Audit logs are protected independently of deploy permissions | Storage configuration, deletion permissions, and retention periods | A deployer can conceal actions |
| CI/CD provider protects the control plane per agreed commitments | Security documentation, certifications, SLAs, and incident information | Analysis may miss platform risks or organizational responsibilities |

Do not treat a general provider commitment as proof that every specific configuration is safe. For example, a platform may support ephemeral runners while the organization still configures long-lived runners; a platform may support OIDC while the role trust policy remains overly broad.

Assumptions should be classified by confidence level:

- **Verified:** supported by configuration, logs, or testing.
- **Substantiated but not fully verified:** supported by documentation or commitments, but not tested in the live environment.
- **Unknown:** lacking information or unable to confirm.
- **Not applicable:** proven that the component or path does not exist within scope.

High-impact assumptions that remain unverified must become concrete work items. Assign an owner, verification deadline, and interim measures to reduce risk.

## 7. Defining adversary capability and permission levels

To avoid generic analysis, describe the capability levels an adversary might achieve. A reference model:

| Level | Assumed capability | Pipeline example |
|---|---|---|
| A. Untrusted input | Controls submitted content without repository permissions | Submitting malicious pull requests, packages, or build data |
| B. Execution in restricted job | Can run code in a job with low permissions only | Executing test scripts or dependency hooks on a runner |
| C. Runner or job token access | Reads data within runner scope and uses present credentials | Reading workspace, environment variables, or job tokens |
| D. Repository or registry write permissions | Modifies workflows, source code, or artifacts per granted permissions | Altering pipelines or overwriting packages |
| E. Publish or deploy permissions | Pushes artifacts to release repositories or target environments | Releasing unauthorized versions or altering production |
| F. Platform component control | Affects orchestration platform, identities, or runners at infrastructure level | Forging job results or impacting multiple repositories |

These levels are a way to organize thinking, not a rigid scale, and do not imply every adversary escalates sequentially. An account with deploy permissions can cause direct impact without compromising a runner; a malicious dependency can execute code during build without having a repository account.

For each level, answer: what permissions are actually granted, what permissions can be inherited, what data can be read, what APIs can be called, what networks can be accessed, and what is the maximum blast radius. This turns adversary descriptions into testable scenarios.

## 8. Using goals and assumptions to build threat scenarios

A threat scenario should describe a causal chain specific enough to test. You can use the structure:

**Threat source → capability or permission → entry point → boundary crossed → affected asset → consequence → existing controls.**

Examples:

| Scenario | Impact chain | Threatened goal |
|---|---|---|
| Malicious pull request steals token | Untrusted code runs in a job with a repository write token; token is read and used | Repository and workflow integrity |
| Compromised dependency | Malicious package runs install script on runner; reads credentials or modifies output | Secrets and artifact integrity |
| Reused runner is infected | Prior job leaves files or processes; subsequent higher-privilege job is affected | Job isolation and release permissions |
| Workflow is modified | Account with workflow edit rights adds a step to bypass gates or exfiltrate secrets | Source code, check policies, and credentials |
| Artifact is substituted | Registry write token is leaked; artifact with same name is overwritten or tag moved | Artifact integrity and provenance |
| Untrusted provenance | Unauthorized job cannot create attestation but can use signing identity | Provenance verification capability |
| Approval is abused | Approver account is compromised or process fails to separate creator and approver | Production deployment control |
| Audit is deleted | Deploy identity has permission to modify logs of the deployment itself | Investigation capability and accountability |
| Denial of service attack | Runners or quotas are exhausted, registry becomes unreachable | CI/CD availability |

Each scenario must be tested with questions: are the prerequisites real; what permissions does the adversary need; which controls block the path; if a control fails, where is it detected; how far can the impact spread.

Do not treat a scenario as feasible solely because it is theoretically possible. Inspect actual configurations, effective permissions, trigger events, network paths, and how the platform handles identities. At the same time, do not dismiss a scenario just because it has never happened; a lack of past incidents does not prove an attack path does not exist.

## 9. Applying STRIDE to CI/CD pipelines

STRIDE is a threat classification method across six categories. It is a tool supporting structured review; not every category is equally important on every component.

| Category | Meaning | Pipeline example |
|---|---|---|
| Spoofing | Impersonating a trusted person, service, or workload | Spoofing builder identity or using a stolen token |
| Tampering | Altering data, configurations, or results | Modifying workflows, dependencies, caches, or artifacts |
| Repudiation | Inability to prove who performed an action | Lacking audit trails on approvers or deployments |
| Information Disclosure | Sensitive data is read or exfiltrated | Secrets written to logs or extracted from runners |
| Denial of Service | Preventing the system from operating normally | Exhausting runners, quotas, or registries |
| Elevation of Privilege | Obtaining permissions beyond allowed scope | Build job using a token with publish or deploy permissions |

For example, with runners:

- Spoofing: an unauthorized workload uses the identity of a trusted runner.
- Tampering: processes or files from a previous job affect a subsequent job.
- Repudiation: no logs link the job to the runner identity and image.
- Information Disclosure: code running in the job reads credentials or workspace data.
- Denial of Service: a job holds the runner or exhausts resources.
- Elevation of Privilege: a build process accesses the host or administrative rights beyond its needs.

STRIDE helps avoid missing impact types, but it must be combined with pipeline understanding and documented assumptions. For instance, spoofing a builder identity is only a realistic risk if there is a path to create or use that identity without meeting trust conditions.

## 10. Prioritizing risks by impact and likelihood

After building scenarios, teams need to determine remediation order. A qualitative model can be used consisting of:

- **Impact:** severity of damage to confidentiality, integrity, availability, compliance, and business operations.
- **Likelihood:** ease of access, number of prerequisites, prevalence of the weakness, exposure level, and required capability.
- **Blast radius:** a single job, a single repository, multiple projects, a shared registry, or production.
- **Detectability:** whether monitoring controls recognize the behavior and generate evidence in time.
- **Recoverability:** whether credentials can be revoked, artifacts replaced, runners restored, and rollbacks executed safely.

Example qualitative prioritization table:

| Scenario | Potential impact | Likelihood considerations | Suggested priority |
|---|---|---|---|
| Fork job has production secrets | Very high | High if current config grants secrets | Urgent |
| Build token has shared registry write access | High | Depends on runner and token exposure | High |
| Unpartitioned cache between trusted and untrusted jobs | High | Depends on how cache is written and restored | High |
| Missing log for a non-sensitive metadata field | Low to medium | May be common | Planned |
| Outdated runner that is isolated with no credentials | Context-dependent | Depends on exploitability and access path | Needs assessment |

This table only illustrates a way of thinking, not assessment results for a specific system. A final risk level cannot be assigned without configuration, evidence, and operational context.

A simple scoring approach can use low, medium, and high scales for impact and likelihood. If an organization uses numeric formulas, clearly define scoring criteria, priority thresholds, and risk acceptors. Scores do not replace expert judgment: a low-likelihood scenario that could cause loss of control over the entire release process may still need priority handling.

## 11. Evaluating controls and residual risk

Each scenario should be linked to one or more controls. Controls can prevent, detect, limit impact, or support recovery.

| Goal | Preventive controls | Detective or recovery controls |
|---|---|---|
| Protect workflows | Mandatory reviews, restricted edit rights, policy checks | Change audits, alerts on permission or gate changes |
| Isolate untrusted code | Ephemeral runners, no secrets granted, restricted network egress | Runner behavior monitoring, runner destruction, and token revocation |
| Protect dependencies | Lockfiles, version pinning, source verification, controlled registries | SCA, monitoring yanked packages, and dependency replacement procedures |
| Protect secrets | Short-lived OIDC, least privilege, per-environment secrets | Access audits, anomaly detection, and credential revocation |
| Protect artifacts | Digests, restricted write permissions, signing, and provenance | Verification at deploy, digest drift detection, and release revocation |
| Protect deployments | Approvals, separate roles, environment policies | Independent audits, health checks, and rollbacks |
| Protect audits | Separated write permissions, tamper-resistant storage | Completeness checks, log loss alerts, and traceability tests |

Controls must not be evaluated merely by whether a feature is turned on. For example, having signatures does not prove artifacts are protected if the deploy step does not verify them; having approvals does not prove independent approval if the creator and approver can be the same account; having ephemeral runners does not prove jobs are isolated if they still share credentials or writable caches.

Residual risk is the risk that remains after controls are applied. Document which controls are active, latest evidence, limitations, risk owner, and handling decision. If a control depends on an unverified assumption, the risk should not be recorded as fully mitigated.

## 12. End-to-end example: protecting the path from pull request to production

Suppose a repository has a pipeline that runs tests on pull requests, builds packages after merge, publishes to a registry, and deploys to production.

**Protection goals:**

1. Unreviewed code cannot produce a production release.
2. Pull request check jobs cannot obtain release secrets or write to the registry.
3. Deployed artifacts must match the digest and provenance of an authorized build.
4. Every approval and deployment must have traceable audit records.

**Assumptions to verify:**

- Jobs from forks run with read permissions and receive no release secrets.
- Runners for untrusted jobs are destroyed after execution and do not share writable caches with release jobs.
- Publish jobs only run after commits are merged into a protected branch.
- OIDC identities are only granted roles scoped to specific repositories, workflows, refs, and environments.
- Deploy jobs verify digest, signer, builder, and provenance before deploying.
- Audit logs are stored where the deploy identity cannot delete them itself.

**Potentially harmful actors:**

- A pull request submitter seeking to inject malicious code into the build process.
- A maintainer whose account is compromised and who has workflow edit permissions.
- A compromised third-party dependency or action.
- An attacker who gains access on a runner or obtains a job token.
- Someone with deployment permissions abusing approvals or attempting to conceal changes.

**An attack path to check:**

1. A pull request contains a script executed during dependency installation or test execution.
2. The job runs the script on a runner that holds tokens or secrets.
3. The script attempts to read credentials or exfiltrate data.
4. The credentials have write permissions to the repository or registry.
5. The attacker uses the credentials to alter workflows or artifacts.
6. If deployment only trusts tags or job success status, a substituted artifact can be pushed into production.

To assess this path, the team must check effective permission configurations, whether secrets are provided at runtime, what endpoints the runner can reach, what permissions tokens hold, and whether the registry allows overwrites. Then test the controls: untrusted jobs receive no secrets; tokens cannot write to the registry; runners are destroyed; artifacts are verified by digest and provenance; deployments are blocked if the signer or builder fails policy.

If an assumption proves false, update the model and re-evaluate risk. For example, if runners cannot be destroyed immediately after every job, consider additional isolation, workspace wiping, credential revocation, and separating runner pools by trust tier.

## 13. Documenting the threat model as an operational artifact

A threat model should be concise enough for the team to maintain yet specific enough for engineers and auditors to use. It can be organized into the following sections:

| Section | Minimum content |
|---|---|
| Context and scope | Repositories, pipelines, environments, related systems, and out-of-scope items |
| System diagram | Components, data flows, identities, and trust boundaries |
| Assets | Assets, value, owners, and impact when compromised |
| Protection goals | Desired secure state and verifiable evidence |
| Adversaries | Adversary groups, capabilities, permissions, and access opportunities |
| Assumptions | Content, rationale, confidence, owner, and verification deadline |
| Threat scenarios | Entry points, attack paths, affected assets, and consequences |
| Risk assessment | Impact, likelihood, blast radius, and priority level |
| Controls | Prevention, detection, recovery, and evidence |
| Residual risk | Limitations, acceptance decisions, or remediation plans |
| Update history | Who changed it, reason, timestamp, and new evidence |

A scenario record can use the following structure:

~~~text
ID:
Scenario name:
Related components and boundaries:
Affected assets:
Violated protection goal:
Potentially harmful actor:
Required capabilities and permissions:
Assumptions and prerequisites:
Impact chain:
Impact and blast radius:
Preventive controls:
Detective controls:
Recovery plan:
Verification evidence:
Residual risk:
Owner and review date:
~~~

Documentation must reflect actual configuration. If a workflow changes, a new runner is added, cloud roles expand, or a registry is replaced, the model must be reviewed. Threat model documentation must not be created once during design and then divorced from operations.

## 14. When does the model need updating?

The threat model must be reviewed periodically and upon significant changes. Common triggers include:

- Adding new repositories, reusable workflows, runner pools, or CI/CD platforms.
- Changing authentication methods, OIDC trust policies, secret managers, or cloud permissions.
- Adding new registries, dependency sources, actions, plugins, or build tools.
- Changing signing, provenance generation, artifact verification, or SBOM processes.
- Changing approvals, deploy environments, production permissions, or rollback procedures.
- Discovering leaked secrets, compromised runners, malicious dependencies, or unknown-origin artifacts.
- Major changes in compliance requirements, sensitivity levels, or operating models.

During reviews, confirm critical assumptions with fresh evidence. An assumption that once held true can become false after a team adds jobs, changes default permissions, or reuses workflows. Each change must be evaluated for its impact on assets, trust boundaries, and attack paths.

## 15. Common mistakes when defining goals and assumptions

- **Treating only source code as an asset:** ignoring workflows, runners, credentials, artifacts, and provenance evidence.
- **Describing adversaries too vaguely:** using terms like "hacker" without specifying capabilities, permissions, entry points, and realistic opportunities.
- **Equating authentication with trust:** a valid token may have been stolen or granted overly broad permissions.
- **Treating the provider as an absolute trust zone:** ignoring configuration responsibilities, integration permissions, and evidence about the control plane.
- **Assuming clean runners without verification:** failing to inspect persistent caches, workspaces, processes, and credentials.
- **Treating build success status as proof of security:** ignoring commit origin, builder, artifact digest, and security gates.
- **Checking only signatures without checking identity:** accepting artifacts created by unauthorized signers.
- **Ignoring abuse of legitimate permissions:** failing to consider insider accounts or compromised maintainers.
- **Failing to document residual risk:** leading operators to believe all scenarios have been resolved.
- **Failing to update after changes:** causing the model to drift away from actual architecture and permissions.

## 16. Completion criteria for a goal and assumption definition cycle

A modeling cycle can be considered sufficient to proceed to detailed analysis when the team can confirm:

1. Pipeline scope, components, data flows, and trust boundaries are defined.
2. Critical assets have owners and compromise impacts documented.
3. Protection goals are written as verifiable requirements.
4. Adversary groups are described with concrete capabilities, permissions, and opportunities.
5. Key assumptions have rationale, verification status, and owners.
6. Major threat scenarios link adversaries, entry points, assets, and consequences.
7. Existing controls have operational evidence; residual risks are documented.
8. A schedule or trigger event is established for the next review.

If data on effective permissions, runner configurations, trust policies, or audits is missing, explicitly document the unknowns and create verification tasks. Gaps must not be filled with convenient assumptions.

## 17. Frameworks and reference materials

The following references can support defining goals and assumptions:

- **NIST SP 800-154 (Draft), Guide to Data-Centric System Threat Modeling:** draft guidance on a data-centric and system-focused approach to threat modeling.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** secure software development practices across the software lifecycle.
- **OWASP Threat Modeling:** methodology for identifying assets, actors, threats, controls, and risks.
- **OWASP CI/CD Security Cheat Sheet:** risks and controls specific to CI/CD pipelines.
- **SLSA:** framework for strengthening assurance of build processes and artifact provenance.
- **in-toto:** method for describing and verifying steps in the software supply chain.

Reference documents provide methodology and terminology. The final model must still be grounded in the architecture, permissions, configuration, and evidence of the operating pipeline.
