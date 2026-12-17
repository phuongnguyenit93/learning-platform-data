# Components: Source Repository, Orchestrator, Runner, and Target System

In `DEVSECOPS_PIPELINE_SECURITY`, securing a CI/CD pipeline starts with understanding which component holds the source code, which component decides what work runs, where commands execute, and which system receives the release. Each component has different permissions and levels of trust. A pipeline is only secure when those permissions are bounded at each boundary, data crossing the boundary is verified, and every critical action has audit evidence.

A **trust boundary** is the point where code, data, identity, or execution privilege moves from one control domain to another. A boundary can sit between two systems, between two jobs, between workflows controlled by different users, or between a test environment and a production environment. Product names or the fact that a step resides in the same pipeline file do not remove that boundary.

## 1. The Four Primary Components and Their Responsibilities

| Component | Responsibility | Inputs to treat as untrusted | Assets and permissions to protect |
|---|---|---|---|
| Source repository | Stores application code, build configuration, workflow definitions, branches, tags, and change history. | Pull requests, commits, new or modified workflows, dependency manifests, build scripts, and content from forks. | Release branch integrity, change history, code write permissions, and pipeline modification permissions. |
| Pipeline orchestrator | Receives events, evaluates conditions, creates jobs, selects runners, issues identities or credentials, and manages approvals. | Trigger events, input parameters, commit metadata, conditional expressions, and workflow definitions. | Job invocation permissions, tokens, secrets, permission configurations, environment policies, and deployment decisions. |
| Runner/agent | Executes checkout, build, test, scan, packaging, and deployment commands for assigned jobs. | Source code, scripts, dependencies, actions/plugins, build images, and artifacts produced by prior jobs. | Workspaces, caches, tokens, secrets, registry credentials, network permissions, and host access permissions. |
| Target system | Receives and operates software, such as a registry, cluster, server, cloud account, or production environment. | Artifacts, deployment manifests, deploy commands, runtime configuration, and state-change requests. | Operational data, cloud resources, running workloads, administrative privileges, and service availability. |

Supporting systems such as artifact repositories, container registries, secret management services, identity providers, and log storage systems also form distinct trust domains. They typically connect multiple components together and should therefore be included in data flow diagrams and threat models, even though they are not one of the four primary components above.

### Source Repository: Where Both the Application and Execution Instructions Live

A repository does not only contain application code. Workflow YAML, build scripts, configuration files, and references to actions or plugins can all determine which commands run and which permissions are used. Therefore, anyone with permission to modify workflows can directly affect the pipeline even if they lack production access.

Commonly needed controls include release branch protection, independent review requirements for sensitive changes, restricted write permissions, mandatory pre-merge checks, and preserved change history. Review rules must cover workflow directories, build scripts, dependency files, and deployment configurations. If only application code is protected while pipeline configuration is left unguarded, an attacker can alter how testing or releasing works without changing application functionality.

Not every commit carries the same level of trust. For example, a pull request from a fork or an unreviewed change may contain code and workflows controlled by an external party. The system must identify the origin of the change before granting write permissions, secrets, or runners with connectivity to the internal network.

### Pipeline Orchestrator: The Decision Point for Who Runs What

The orchestrator interprets events such as push, pull request, release tag, or deployment request. It decides which workflows and jobs run, which runners receive the work, which tokens are issued, and whether environment approvals are required. A flaw in trigger conditions or permission configuration can turn a low-trust event into a privileged action.

Restrict default token permissions to the minimum required, grant permissions per job where the platform supports it, bind write permissions to appropriate branches or environments, and separate build permissions from deploy permissions. Actions, plugins, or extensions should be pinned to immutable versions or verified references; automatically pulling the latest version allows pipeline behavior to change without a corresponding change in the repository.

Trigger conditions must also be treated as part of the security policy. A deploy job should not run merely because a workflow was triggered from an arbitrary branch. Event source, branch or tag, requester identity, check status, and environment approval should all be verified before granting deployment permissions.

### Runner: Where Code Can Exercise Granted Permissions

Runners execute code and scripts and must therefore be treated as a domain that can be compromised while processing untrusted inputs. While a job runs, malicious code can read the workspace, environment variables, tokens visible to the job, cache data, and network resources reachable from the runner. Runner permissions should therefore be no broader than what the job actually requires.

Prefer ephemeral runners or execution environments rebuilt clean after each job. If long-lived runners are necessary, segregate jobs by trust level, purge workspaces and credentials after execution, control machine administration access, and monitor for anomalous changes. Do not share runners that have production permissions with untrusted pull requests. Network access, privileged container execution, container engine sockets, and access to cloud metadata services must also be restricted.

Caches and workspaces are data that can persist across multiple runs. If a low-trust job can write data that a trusted release job reads back, that data becomes a path for malicious code across the boundary. Caches must be isolated by branch or trust domain, read/write permissions must be controlled, and workspaces must not be reused across jobs with different privilege levels.

### Target System: Accept Only Substantiated Releases

A target system can be an image registry, Kubernetes cluster, application server, cloud account, or production environment. This is where the impact of a compromised pipeline becomes an actual operational change. The target system must independently authenticate the deployment identity and verify acceptance conditions; it should not trust a request by default simply because it originates from a runner belonging to the same organization.

Use dedicated deployment identities per environment, limit resource scope and credential lifetime, and prefer federated identities or short-lived credentials whenever possible. Production should have appropriate approval steps, artifact and configuration verification policies, and logs recording the requester, execution identity, deployed version, and outcome. Separating permission to create artifacts from permission to push artifacts to production reduces the chance that a compromised build job can self-release.

## 2. Viewing the Pipeline as Sequential Trust Domains

The diagram below illustrates a common flow. Connecting lines represent transfers of data or privilege; each transfer requires corresponding authentication and verification mechanisms.

```mermaid
flowchart LR
    Dev[Developer / Pull request] -->|Commit and workflow| Repo[Source repository]
    Repo -->|Event and job definition| Orch[Pipeline orchestrator]
    Orch -->|Job, scoped token| Build[Build and test runner]
    Build -->|Artifact by digest| Registry[Artifact registry]
    Orch -->|Approved deploy job| Deploy[Deployment runner]
    Registry -->|Verified artifact| Deploy
    Deploy -->|Authenticated deploy request| Target[Target system]
    Orch -.-> Audit[Audit logs and evidence]
    Build -.-> Audit
    Deploy -.-> Audit
```

In real deployments, the build runner and deployment runner may be the same pool of machines or different pools. If shared, it must be proven that workspaces, credentials, network permissions, and machine state are cleaned between jobs. Separating runners by function and environment generally helps limit the blast radius when a job is compromised.

## 3. Boundary Crossings That Require Control

| Transfer flow | Primary risk | Controls to place at the boundary |
|---|---|---|
| Source repository → Orchestrator | Workflow or trigger conditions are modified to run unintended commands; events from untrusted sources receive excessive permissions. | Review workflow changes; check event source and ref; least-privilege tokens; restrict secrets and runners by event type. |
| Orchestrator → Runner | Job receives unnecessary tokens, secrets, or network access; runner is selected from the wrong pool. | Runner labels and selection policies; short-lived identities; per-job permissions; isolate untrusted jobs; log permission grants. |
| Runner → Registry | Artifact is replaced, pushed to the wrong tag, or overwrites an already released version. | Write permissions per repository and environment; immutable tags where appropriate; identify artifacts by digest; verify origin before use. |
| Registry → Deployment runner | Deploy job pulls the wrong artifact or an artifact lacking trustworthy build evidence. | Pull artifacts by digest; verify signatures and provenance; enforce policy checks prior to deployment. |
| Deployment runner → Target system | Credentials are exposed or the job can modify resources outside the approved scope. | Per-environment identities; least-privilege resource permissions; approvals; admission/policy checks; audit logs and rollback capability. |
| Components → Logging system | Evidence is missing, altered, or contains secrets. | Ship logs centrally with restricted write permissions; protect integrity and retention; redact sensitive data; correlate identities and run IDs. |

Every boundary should be able to answer five questions: **Who initiated the transfer?** How is that identity authenticated? **Which permissions are carried across?** How is the data or artifact verified? **What evidence** allows reconstructing the decision and outcome? If any question cannot be answered, that boundary does not yet have sufficiently clear controls.

## 4. Example: An Untrusted Pull Request Entering the Pipeline

Suppose a pull request from a fork proposes a code change and adds a script execution step. If the orchestrator runs the workflow with a token that has repository write access, supplies deployment secrets, and schedules the job on an internal runner, the code in the pull request can exercise those permissions. The problem lies in the transfer chain: externally controlled data has passed through the orchestrator and executed in a privileged environment.

A safer approach is to classify the event source immediately upon intake. The pull request check job receives only necessary read permissions, gets no access to secrets, and runs on an isolated runner with no path to the internal network. Steps requiring write or deployment permissions run only after the change has been reviewed and meets branch, check, identity, and environment approval conditions. If the platform provides a separate workflow mechanism for pull request events from forks, you must understand exactly which tokens and secrets are granted under that mechanism rather than relying on the event name.

## 5. Example: Protecting the Path from Build to Production

A build runner produces an image and pushes it to a registry. If the deployment job only pulls a tag such as `latest`, a tag can be overwritten or pointed to a different image after the build. The target system then has no firm basis to know that the running image is actually the tested artifact.

The pipeline should record the artifact digest upon creation, store the artifact in the registry with appropriate write permissions, and generate provenance evidence tied to the build run, commit ID, workflow, and execution identity. The deploy job pulls the exact digest, verifies signatures or attestations against policy, and then uses an identity scoped only to the approved target environment. Logs must link run ID, digest, approver, and deployment outcome so that a running workload can be traced back to the commit that produced it.

## 6. How to Map Boundaries for a Pipeline

When surveying a specific pipeline, map it in the following order:

1. **List components and owners.** Document the repository, orchestrator, runner pools, registry, secret store, identity provider, logging system, and each target environment. Identify which group can modify configurations or grant permissions for each component.
2. **Trace code, data, and identity flows.** Follow commits, workflows, parameters, secrets, tokens, caches, artifacts, and deploy requests. Mark where data is created, stored, read back, and where permissions are granted.
3. **Classify input sources.** Separate reviewed changes from unreviewed changes, release branches from experimental branches, and verified artifacts from artifacts lacking provenance. Document trust assumptions and state-transition conditions.
4. **Reconcile permissions at each boundary.** Audit repository write permissions, orchestration permissions, runner permissions, registry permissions, and target system permissions. Confirm that each job receives only the permissions it needs and that credentials do not outlive their intended use.
5. **Verify evidence.** Ensure you can connect the source event, commit, workflow definition, runner identity, artifact digest, approvals, and actions on the target system through verifiable logs or attestations.
6. **Test failure scenarios.** Test untrusted pull requests, reused runners, mismatched artifact digests, expired credentials, and deploy requests outside allowed environments. Confirm that the pipeline rejects at the right point and produces sufficient evidence for investigation.

A good boundary map clearly shows which point trusts whom, for what reason, and within what scope. From there, security gates can be placed exactly where permissions are granted or data is accepted, while keeping the entire path from code change to running software auditable.
