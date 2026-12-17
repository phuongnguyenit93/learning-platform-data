# Enumerating Input Entry Points and Code Execution Locations

To build a threat model for a CI/CD pipeline, you must first know where data, events, and identities enter the system, and then identify which components process them and which execute code or commands. A pipeline may be described in a few steps such as checking code, building, and deploying, but behind each step lie multiple entry points and multiple execution environments: webhooks, workflows, runners, actions/plugins, package managers, container builds, caches, artifact registries, and deployment systems.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, this enumeration helps identify trust boundaries from source code and workflow definitions through runners, dependencies, secrets, and release artifacts. The inventory needs to show where inputs originate, who controls them, where they are interpreted, under what identity they run, and what resources they can affect. If a single link is missed, the team may overlook an untrusted code execution path or grant overly broad permissions to a component in the chain.

## 1. Distinguishing input entry points from code execution locations

An **input entry point** is a place where an event, data, configuration, artifact, or request can enter the pipeline and influence how the pipeline operates. Inputs may be user-created, come from a repository, be sent by an external service, or be fetched from a dependent system. An entry point does not necessarily run code directly; for example, a manual workflow dispatch button may accept parameters and later pass those parameters to a shell execution step.

A **code execution location** is a component capable of interpreting or running code, commands, scripts, plugins, or configurations with executable behavior. Examples include the shell on a runner, actions/plugins, test scripts, package installation hooks, `RUN` instructions in a Dockerfile, IaC tools, and remote deployment commands. Some execution locations are isolated environments; others share the same permissions, filesystem, or network namespace as the main job.

The two concepts connect through a path of data and privileges:

1. A source generates an input, such as a pull request, webhook, manual run parameter, or package.
2. An orchestration component receives and interprets the input, selecting a workflow, job, runner, or dependency.
3. One or more execution environments run code based on that input.
4. The executed code reads secrets, writes caches, builds artifacts, calls external services, or requests deployment.
5. The output crosses another trust boundary to reach a registry, staging, or production environment.

When modeling, record both direct entry points and indirect entry points. A workflow may not receive unfamiliar code directly, yet still load third-party actions, install packages with lifecycle scripts, or extract artifacts created by another job. All of these sources can introduce executable content into the runner.

## 2. Defining scope and components to inventory

For each pipeline, identify the repositories, workflows, environments, runner types, and release targets under examination. Gather relevant configurations such as workflow definitions, build/test/deploy scripts, dependency lockfiles, Dockerfiles, deployment manifests, runner configurations, action/plugin lists, token permissions, secret policies, and artifact/cache settings. Collect from managed files and live systems; do not rely solely on outdated architecture diagrams.

Inventory scope typically includes:

- **Code and configuration sources:** repositories, branches, tags, pull requests, workflow YAML, shell scripts, Makefiles, build files, Dockerfiles, IaC, and environment configuration files.
- **Control surfaces:** webhooks, APIs, scheduled triggers, manual dispatch buttons, branch/tag rules, reusable workflows, approval policies, and configuration edit permissions.
- **Dependency sources:** package registries, container registries, actions/plugins, IaC modules, base images, scripts downloaded from the Internet, and internal mirrors.
- **Execution infrastructure:** CI-managed runners, self-hosted runners, VMs, containers, Kubernetes pods, build services, dedicated build machines, and deployment agents.
- **Data and privileges:** secrets, tokens, workload identities, signing keys, environment variables, caches, artifacts, logs, registry credentials, and target environment access permissions.
- **Output destinations:** artifact registries, package repositories, image registries, release systems, clusters, hosts, cloud APIs, and services receiving deployment commands.

Not every component in the list is an independent entry point. The goal is to identify where data or privileges can enter, change, be interpreted, or be used to create impact.

## 3. Enumerating input entry points

The table below serves as a starting catalog. When applying it to a specific system, document the actual endpoints, repositories, workflows, owners, authentication mechanisms, and data types.

| Entry point | Controllable or influenceable inputs | Questions to ask |
|---|---|---|
| Push, pull request, fork, and merge | Source code, branch names, commit metadata, PR titles/descriptions, workflow files, and scripts modified by contributors. | Who can create changes? Does code from forks run with secrets or write tokens? Are approval conditions checked before privileged jobs? |
| Tags, releases, and scheduled triggers | Tag names, revisions, release metadata, execution timing, and selected workflows. | Who can create or move tags? Do tags point to reviewed revisions? What current configuration and permissions do scheduled triggers use? |
| CI system webhooks and APIs | Event payloads, integration identities, API call parameters, and launch directives. | Are signatures or authentication mechanisms verified? Are replay protection, rate limiting, and per-repository authorization enforced? |
| Manual workflow dispatch | Operator-supplied parameters, target environment, revision, artifact name, and build options. | Are inputs validated for type, range, and allowed values? Does the initiator have permission to select production or bypass gates? |
| Reusable workflows and templates | Passed-in parameters, referenced workflows, template versions, and inherited permissions. | Are referenced workflows pinned to immutable revisions? Do callers inadvertently grant secrets or broad permissions to reused workflows? |
| Actions, plugins, and extensions | Third-party code, action versions, input configurations, tokens, and job data. | Are the vendor and release source trustworthy? Are versions immutable? Which environment variables, filesystems, or tokens can the component read? |
| Packages, modules, and images | Direct/transitive dependencies, package metadata, base images, tags, digests, and install scripts. | Are download sources approved? Are lockfiles, checksums/digests, and signature verification used when supported? Do hooks run during installation or build? |
| Secrets and workload identities | Injected secrets, OIDC tokens, cloud credentials, signing keys, and service permissions. | Which identity requests credentials? How long do credentials live, what is their scope, and in which jobs are they issued? Can untrusted code read or use them? |
| Runners and runner control systems | Runner labels, runner images, bootstrap scripts, network configurations, runner registration, and admin commands. | Who has permission to register, modify, or orchestrate runners? Do runners accept jobs from different repositories or trust tiers? |
| Caches and artifacts | Cache keys, restored cache data, artifact files, manifests, digests, and build metadata. | Who can write and read? Is the creating source identified? Can caches/artifacts used in privileged steps be substituted or poisoned? |
| Approvals and deployment requests | Approvers, target environments, release parameters, rollback commands, and artifact references. | Are requesters and approvers separated when needed? Can artifacts be swapped after approval? Are deployment permissions scoped strictly to the target environment? |

### 3.1. Inputs from contributed code

Pull requests and forks are critical inputs because contributors can control repository contents, including build scripts, tests, and some workflow files depending on platform configuration. Do not evaluate trust levels merely because a pull request appears in an internal UI. Check who owns the source branch, which workflows are triggered, job token permissions, and secret issuance rules.

Pull request metadata is also untrusted data. Titles, branch names, file names, commit messages, and user-supplied values can contain special characters. If a workflow directly interpolates those values into shell command strings or code-generating expressions, the data can be interpreted as executable syntax. Trace how data is passed into statements, not just whether it appears in a workflow.

### 3.2. Inputs from third parties and dependent systems

Actions/plugins, packages, base images, IaC modules, and scripts downloaded over the network all extend the trust boundary outside the repository. A component can be updated without any change to application code. Record the source, version/digest, approver, granted permissions, and update path for each component. Pay attention to transitive dependencies and scripts that run automatically when installing packages or initializing tools.

### 3.3. Inputs from control systems

APIs, webhooks, manual trigger interfaces, and runner orchestrators can decide which workflow runs, on which runner, with what parameters, and under which identity. These are high-impact entry points because they can alter execution paths without modifying source code. Check authentication, authorization, replay protection, rate limiting, change control, and administrative logs.

## 4. Enumerating code and command execution locations

After identifying input sources, trace every place capable of interpreting or executing content. Do not merely write down the runner machine name. A single runner can contain multiple execution layers, and each layer has different permissions, filesystems, networks, and isolation levels.

| Execution location | Typical activities | Details to record |
|---|---|---|
| Workflow orchestrator | Parsing configuration, evaluating conditions, selecting jobs, runners, and called workflows. | Who can edit workflows? Which expressions use external data? What permissions are assigned or inherited? |
| Shell on runner | Running `run` commands, shell scripts, PowerShell, batch, Makefiles, or custom commands. | Which shell is used, execution account, environment variables, working directory, filesystem and network permissions. |
| Actions, plugins, or extension tasks | Executing integration component code in the job context. | Where code is loaded from, whether versions are pinned, token permissions, and what job data is accessible. |
| Job containers and service containers | Running build/test steps inside containers, starting support services, or executing commands inside images. | Image/digest, container user, capabilities, volume mounts, networks, sockets, and host control permissions. |
| Build tools and package managers | Compiling, resolving dependencies, running plugins, install hooks, and code generation scripts. | Compiler/toolchain, config files, plugins, lifecycle hooks, dependency sources, and child process permissions. |
| Dockerfiles and image builds | Executing build instructions, pulling base images, running commands, and packaging filesystems. | Where do Dockerfile/context come from? What sockets, secrets, or caches can the build engine access? Are base images verified? |
| Testing and analysis | Running unit/integration tests, test fixtures, browser automation, scanners, and custom rules. | Can test code be modified by pull requests? Do tests access networks, secrets, services, or live data? Do scanners have custom plugins/scripts? |
| Runner initialization hooks and scripts | Installing tools, configuring environments, downloading bootstrap scripts, starting agents, and cleaning workspaces. | Who controls runner images and init scripts? With what permissions do hooks run? Does data from prior jobs remain? |
| Cache restoration and artifact extraction | Reading archives, restoring files, symlinks, or metadata into workspaces; later steps may execute restored files. | Artifact/cache source, digest checks, write permissions, extraction paths, and risk of overwriting critical files. |
| IaC and deployment tools | Running Terraform/providers/plugins, Helm hooks, deploy scripts, cloud commands, or commands on target hosts. | Who controls configs and plugins? Which credentials are used? Which resources or environments can be affected? |
| Runtime or deployment target system | Starting images, migrations, entrypoints, init containers, hooks, or post-release scripts. | Which artifact actually runs? Does the digest match the approved release? What are runtime identities and access permissions? |

Some operations appear to be mere data processing but can lead to code execution. Examples include: installing dependencies with lifecycle scripts; loading plugins; running tests contributed by pull requests; extracting an artifact and then invoking a script inside it; building an image from an untrusted Dockerfile; or restoring a cache containing executable tools. Follow the flow all the way to the final execution point rather than stopping at download or extraction.

## 5. Tracing paths from input to impact

To avoid missing links, map a concrete path for each trigger type. A reference chain:

1. **Trigger:** push, pull request, tag, schedule, webhook, or manual dispatch.
2. **Orchestration definition:** selected workflow, conditional expressions, reusable workflows, parameters, and job permissions.
3. **Environment selection:** runner group, runner labels, image, container, and bootstrap scripts.
4. **Input preparation:** code checkout, dependency download, cache restoration, secret retrieval, and artifact download.
5. **Execution:** actions/plugins, shell, compiler, tests, Docker build, scanner, or IaC.
6. **Output generation:** logs, reports, SBOMs, artifacts, images, signatures, and provenance.
7. **Release:** registry write, approval, artifact verification, and deployment to target environment.

For each step, record at least the following attributes:

- **Source and controlling actor:** who or what system creates the input; can it be controlled by external actors or other repositories?
- **Interpretation method:** how is data parsed into YAML, expressions, shell, scripts, templates, commands, archives, or configurations?
- **Execution identity:** which OS account, runner identity, CI token, service account, or cloud role is active?
- **Permissions and scope:** repository read/write, secrets, filesystem, network, registry, and target environment permissions.
- **Trust boundary:** does input cross from an untrusted domain to a privileged job or system?
- **Output and impact:** what files, artifacts, tokens, infrastructure changes, or remote commands can be produced?
- **Evidence:** what logs, workflow revisions, runner images, digests, check results, and audit events prove that path?

### 5.1. Sample inventory matrix

| Trigger/source | Untrusted input | Execution location | Identity/permissions | Boundary to inspect |
|---|---|---|---|---|
| Pull request from fork | Code, workflows, tests, and PR metadata | Validation runner, shell, package manager, actions | Read token, no release secrets | Contributed code entering runner; dependencies entering test processes |
| Push to protected branch | Reviewed revision, build files, lockfiles | Build runner, compiler, Docker build | Build identity, candidate artifact write permission | Reviewed code entering builder; builder writing to registry |
| Manual dispatch | Revision, parameters, target environment | Workflow, shell, and deploy job | Initiator, workload identity, environment permissions | User parameters entering commands; selected artifact entering production |
| Dependency update | New packages, actions, images, or modules | Package manager, plugin loader, container builder | Registry read permissions and build permissions | External sources entering build environment |
| Artifact deployment | Digest, manifest, configuration, and approval | Deploy tools, cloud APIs, clusters, or target hosts | Service account with only required deployment permissions | Registry entering runtime environment; CI credentials crossing cloud boundary |

This matrix is an example of information structure, not a conclusion that every pipeline has identical triggers or permissions. Replace the sample rows with actual configurations and add rows for each distinct execution path.

## 6. Describing trust boundaries with flow diagrams

The diagram below illustrates a pipeline with a validation job for contributed code, a build job from a reviewed branch, and a deployment job. Dashed lines represent inputs or permissions that must be inspected at boundaries. In real systems, there may be more runners, registries, and orchestration systems.

```mermaid
flowchart TD
    A[Pull request / fork] -.-> B[CI control plane]
    C[Protected branch] --> B
    D[Manual dispatch / API] -.-> B
    B --> E[Validation runner]
    E --> F[Shell / tests / package hooks]
    F --> G[Validation results]
    B --> H[Build runner]
    C --> H
    H --> I[Compiler / Docker build]
    I --> J[Artifact + provenance]
    J --> K[Artifact registry]
    L[Approval + deploy request] -.-> M[Deploy job]
    K --> M
    M --> N[Cloud API / cluster / host]
    N --> O[Running release]
```

When drawing diagrams for your own system, mark untrusted zones, orchestration zones, runners, registries, and individual environments. Draw data flows and permission flows separately if they follow different paths. For example, artifacts travel from the registry to the deploy job, whereas credentials may be issued by the identity provider directly to that job.

## 7. Execution paths requiring close inspection

### PR data entering shell commands

A contributor-controlled value can enter workflow expressions, shell strings, file generation commands, or templates. If the value is concatenated into command syntax, special characters can be interpreted as syntax instead of data. Inspect every point taking data from branch names, PR titles, tag names, commit messages, file names, and manual parameters. Prefer passing data as properly quoted arguments or environment variables, validating values against allowed formats, and avoiding dynamic command construction from untrusted strings.

### Dependencies and actions running in the runner

Package installation commands can trigger install scripts; plugins or actions can run code within the same job. Record transitive dependencies and actual resolved versions. Pin actions/plugins to immutable revisions or digests where supported by the platform, restrict tokens, restrict networks, and separate jobs that do not need secrets from jobs that hold secrets.

### Shared and self-hosted runners

Self-hosted runners can persist longer than a single job, retaining workspaces, caches, credentials, or background processes. If a runner accepts jobs from different trust sources, one job can leave data or modifications affecting subsequent jobs. Check runner registration permissions, runner groups, labels, job dispatch mechanisms, OS permissions, network access capabilities, and cleanup methods. For untrusted jobs, prefer ephemeral runners created from controlled images and destroyed after execution.

### Caches and artifacts entering privileged steps

Caches speed up builds, but cache contents can be written by other jobs or lower-trust sources. Artifacts can also be substituted if the registry allows overwrites or if deployment steps only reference mutable tags. Determine who has write permissions, which keys or namespaces are shared, how digests are verified, and whether privileged jobs execute files from caches/artifacts.

### Deployment jobs calling external systems

Deploy commands may use cloud CLIs, IaC providers, Helm hooks, scripts from the repository, or remote commands. Record credentials, API endpoints, target environments, resource modification permissions, and rollback capabilities. Ensure deploy jobs verify the exact built and approved artifact while receiving permissions solely for the target environment.

## 8. Prioritizing items to address in the threat model

Not all entry points carry the same level of risk. Prioritize paths that can feed untrusted data into privileged execution locations or alter release artifacts. Evaluate using these factors:

- **Exposure level:** can the entry point be invoked from the Internet, forks, broad users, or only a restricted operations group?
- **Source controllability:** can the sender alter content, parameters, workflows, dependencies, or artifacts?
- **Executability:** is input merely stored/displayed or interpreted into shells, scripts, plugins, templates, or active configurations?
- **Privileges:** can the process read secrets, write to repositories/registries, sign artifacts, access cloud resources, or deploy to production?
- **Blast radius and persistence:** is impact contained within one job or can it persist across runners, caches, artifacts, or shared environments?
- **Detectability and traceability:** are there reliable logs linking source, revision, identity, runner, digest, and action?

A path requires priority review when code from untrusted sources can run in a self-hosted runner with broad permissions, when third-party actions can read secrets, when unverified-source caches/artifacts enter release jobs, or when manual parameters can arbitrarily choose the production environment. Document both existing controls and verification evidence; do not mark a risk as mitigated just because documentation mentions an intended measure.

## 9. Enumeration workflow

1. **Select a specific release path.** Start from the trigger and final artifact; document the repository, workflow, environment, and owner.
2. **List all triggers and data sources.** Include push, pull request/fork, tag, schedule, webhook, API, manual dispatch, reusable workflows, and external dependencies.
3. **Read workflows and invoked scripts.** Trace `run`, actions/plugins, referenced scripts, package managers, Dockerfiles, IaC, tests, and deploy commands. Continue tracing generated or downloaded files that are subsequently executed.
4. **Map the execution environment.** Record runner type, image, user, container, volumes, networks, caches, workspaces, and cleanup mechanisms.
5. **Attach identities and permissions to each step.** Record tokens, secrets, workload identities, registry permissions, cloud permissions, and accessible environments.
6. **Mark boundaries and data paths.** Identify which inputs cross from untrusted zones into privileged zones, where data is interpreted, and where results are consumed.
7. **Verify against configurations and operational evidence.** Cross-check effective permissions, job logs, runner inventories, audit events, digests, and approval policies.
8. **Document risks and remediation owners.** Each finding needs a concrete path, exploitation conditions, impact, existing controls, evidence, and an accountable owner.

When updating the inventory, record the workflow version and survey timestamp. Re-run the exercise when changing runners, actions/plugins, token permissions, dependencies, triggers, release processes, or CI platforms. A small change in a workflow file can open a new execution path.

## 10. Review checklist

- [ ] Enumerated push, pull request, fork, tag, release, schedule, webhook, API, and manual triggers.
- [ ] Recorded input values controlled by users or external systems.
- [ ] Enumerated reusable workflows, actions/plugins, packages, images, modules, and externally downloaded scripts.
- [ ] Traced all shell commands, scripts, package hooks, tests, Dockerfiles, IaC, and deployment commands.
- [ ] Identified runners, containers, users, volumes, networks, caches, and post-job cleanup methods.
- [ ] Attached identities, tokens, secrets, and permissions to each privileged job or step.
- [ ] Identified where inputs are interpreted into executable commands or code.
- [ ] Marked boundaries between untrusted code, builders, registries, and deployment environments.
- [ ] Determined who can write caches/artifacts and how contents are verified before use.
- [ ] Saved evidence for triggers, workflow revisions, runners, artifact digests, approvals, and deployment actions.
- [ ] Assigned owners and remediation deadlines for high-risk paths.

## 11. Expected outputs after enumeration

A good inventory produces three interconnected deliverables:

1. **Entry point catalog:** entry point name, input type, source/controlling actor, authentication mechanism, and affected workflows.
2. **Code execution catalog:** execution component, code/command type, identity, permissions, environment, filesystem/network, and source of executed content.
3. **Path and boundary map:** linking input sources to execution locations, outputs, potentially affected resources, existing controls, and audit evidence.

These three deliverables form the foundation for the next threat modeling step to identify assets, actors, attack paths, and mitigations. Only when the DevSecOps team can pinpoint exactly which input reaches which process, under which identity and permissions, do they have the basis to assess the risk of the entire CI/CD pipeline.
