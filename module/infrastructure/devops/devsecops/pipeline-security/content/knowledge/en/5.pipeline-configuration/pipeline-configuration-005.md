# Repository Scripts Share the Same Trust Boundary as Checked-Out Source

CI/CD pipelines commonly invoke scripts located inside the repository to install dependencies, run tests, compile, package, or deploy. These scripts are executable code. When a runner checks out a revision, scripts in that revision may be controlled by contributors and can perform any action the job is permitted to perform. Storing a workflow in the main repository, running on a trusted CI platform, or being triggered by a valid event does not automatically make scripts inside the workspace trustworthy.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, checked-out scripts, Makefiles, task runners, installation hooks, Dockerfiles, build configurations, and local actions must be treated as part of the input source code. A script's trust boundary depends on the checked-out revision, how the script is invoked, job permissions, runner, credentials, and network resources reachable by the process. The goal is to ensure unvetted code runs only in least-privilege environments, while privileged tasks use controlled logic and verified input sources.

## 1. Why repository scripts are executable code

A seemingly simple command in a workflow can invoke multiple layers of code. For instance, a test command may trigger shell scripts, Makefiles, npm lifecycle hooks, build plugins, test code, Docker build instructions, or tools provided by dependencies. All of these components can run within the same job and inherit the parent process's permissions.

Common script forms:

- Shell or PowerShell scripts in ci, scripts, build, or ops directories.
- Makefiles, Gradle tasks, Maven plugins, npm scripts, package lifecycle hooks, and task runners.
- Scripts invoked from test, lint, migration, or packaging tools.
- Dockerfiles and build contexts capable of executing commands during image creation.
- Local actions, composite actions, or reusable workflows sourced from the repository.
- Scripts downloaded from other repositories, package registries, URLs, or artifacts.
- Deployment, migration, or rollback scripts with permissions affecting target environments.

A file named test.sh does not necessarily only run tests. It can read environment variables, call APIs, spawn child processes, access the filesystem, or send data over the network. Consequently, decisions to execute scripts must be based on source provenance and job permissions, not filenames or directory names.

## 2. Trusted workflows do not make workspaces trusted

A pipeline contains at least two distinct types of content that must be evaluated separately:

1. **Orchestration definition:** the workflow or configuration used by the CI platform to determine triggers, jobs, runners, permissions, and steps.
2. **Checked-out code:** the application, scripts, tests, build configuration, local actions, and other files that the job retrieves from a repository revision.

These two types of content can originate from different revisions or trust contexts. A workflow may be selected by the platform based on event rules, yet subsequently check out code from a pull request and execute scripts from that pull request. In that case, the workflow may be governed in one context while the executed scripts remain controlled by the contributor.

~~~mermaid
flowchart TD
    A["CI Event / Pull Request"] --> B["Platform selects workflow"]
    B --> C["Workflow defines permissions and runner"]
    C --> D["Checkout a revision"]
    D --> E["Scripts, tests, build config, and local actions"]
    E --> F["Process runs with job permissions"]
    F --> G["Filesystem / Secrets / Network / Artifacts"]
~~~

When evaluating an execution step, determine:

- Which workflow started and which workflow revision is being used?
- Which branch, merge commit, or commit SHA did the checkout action fetch?
- Do invoked scripts come from that checkout or from another source?
- Do scripts invoke further package hooks, plugins, local actions, or sub-scripts?
- Which tokens, secrets, OS permissions, and network access are granted to the job?
- To which logs, caches, artifacts, or systems are script results written?

Do not infer a script's trust level solely from where the workflow is stored. Trace down to the exact executed file and every component it calls.

## 3. Paths through which untrusted scripts enter a job

| Input path | Example | Why it must be treated as unvetted |
|---|---|---|
| Pull request | Contributor modifies ci/test.sh or package.json | Submitter can alter script contents and commands called by the workflow |
| Dependency changes | Adding a package with lifecycle hooks | Installing packages can run package code inside the job |
| Build configuration | Modifying Makefile, Gradle plugin, Dockerfile | Builds can execute new commands or fetch additional tools |
| Local actions | Workflow invokes an action path inside the workspace | Action contents come from the checked-out revision |
| Externally fetched scripts | Fetching a script via URL or another branch | Contents can change or the source can be compromised |
| Artifacts or caches | Restoring executable files from another job | Producer may be untrusted or data may have been altered |
| User inputs | Environment names, paths, or parameters passed to scripts | Data can alter how scripts select commands or resources |

The risk often lies not in a single script invocation but in the dependency chain. For example, a package installation command can run a hook; the hook can invoke a build script; the build script can download another binary. Threat models must trace the execution chain all the way to where sensitive permissions or data exist.

## 4. How malicious code can abuse job permissions

When a malicious script runs, it typically inherits the permissions of the runner process. Depending on configuration, it can:

- Read environment variables, configuration files, or credentials attached to the job.
- Use tokens stored in Git configuration or provided by the checkout action.
- Read private source code and files in the workspace.
- Call APIs using the workload identity or OIDC tokens if the job is permitted to request tokens.
- Write data to logs, artifacts, caches, or registries to which the job has write access.
- Access internal services over the runner's network.
- Modify files used in later steps or install persistent tools on shared runners.

Typical attack chain:

1. A contributor introduces a change to a script or dependency.
2. The workflow runs that code in a test or build job.
3. The job holds higher privileges than necessary, such as release secrets or repository write tokens.
4. The script reads credentials or uses the job's permissions directly.
5. Credentials or data are exfiltrated via network, logs, artifacts, caches, or permitted APIs.
6. The attacker uses the compromised permissions to read data, alter code, publish packages, or impact deployment environments.

~~~mermaid
flowchart TD
    A["Pull request modifies script or dependency"] --> B["Workflow checks out revision"]
    B --> C["Job runs script"]
    C --> D{"Does job have sensitive permissions?"}
    D -->|No| E["Impact bounded by runner and job permissions"]
    D -->|Yes| F["Read secrets or use tokens"]
    F --> G["Access network / APIs / artifacts"]
    G --> H["Data exposure or resource modification"]
~~~

This explains why masking secrets in logs is insufficient. Code running in the job can read secrets before the platform filters logs, or transmit data over non-log channels.

## 5. Controls before invoking scripts

Before each script execution step, identify the script's origin and revision. If a script comes from a pull request or unapproved external source, run it only in jobs designed for untrusted code.

### 5.1. Classify steps by privilege level

| Step type | Examples | Recommended permissions |
|---|---|---|
| Pull request code checks | Unit tests, lint, static analysis | Read source; no release secrets; isolated runner |
| Candidate build | Compile, trial packaging | Read dependencies and write temporary artifacts in restricted namespace |
| Publish | Push verified packages or images | Registry write token only in publish job and only for target packages |
| Sign artifacts | Sign packages, images, or attestations | Dedicated signing identity, granted only after verifying inputs and builder |
| Deploy | Update staging or production | Dedicated workload identity, environment approval, and permissions on exact targets |
| Migration or rollback | Alter schema or environment state | Specialized identity, narrow resource scope, and full auditing |

Do not grant secrets or write tokens at the workflow level if only one job needs them. Jobs testing unvetted code must never share permissions with publish or deploy jobs.

### 5.2. Pin revisions and verify checkout

Checking out by branch can retrieve different contents across runs. For releases or privileged operations, record and verify the commit SHA used. If scripts from a trusted revision must run, check out that protected revision into a separate path and verify the SHA before execution.

Do not use branch or tag names as sole proof. References can move; commit SHAs and artifact digests identify specific content. For scripts from external repositories, pin commit SHAs or immutable versions, inspect origins, and review changes before upgrading.

### 5.3. Do not execute untrusted code in jobs with secrets

For pull requests from forks or unvetted sources:

- Do not reference release secrets, signing keys, cloud credentials, or real environment passwords.
- Grant only necessary read permissions for source code.
- Disable credential persistence on checkout if the job does not need authenticated Git operations afterward.
- Use ephemeral runners or clean environments per job.
- Restrict network access and do not grant access to internal systems.
- Never transfer caches, artifacts, or outputs produced by the job to privileged jobs without verifying origin and contents.

Exercise particular caution with pull_request_target or equivalent events that run workflows in the target repository's context. Do not check out and execute scripts from the pull request head inside a job holding target repository permissions or secrets.

## 6. Example separating unvetted code testing from privileged tasks

The example below illustrates a pull request test job with read-only permissions and no persisted checkout credentials. Test scripts remain untrusted code, so the runner must be isolated.

~~~yaml
name: pull-request-validation

on:
  pull_request:

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout proposed source
        uses: actions/checkout@<reviewed-full-commit-SHA>
        with:
          persist-credentials: false
      - name: Run repository test script
        run: ./ci/test.sh
~~~

Here, the workflow passes no secrets into the job. Nevertheless, if ci/test.sh or dependencies are maliciously altered, they can still read data in the workspace and use the job's source read permissions. Therefore, confidential data must not reside in the workspace or shared caches.

A privileged task can run after changes are merged into a protected branch. That job must verify the commit and use scripts from the accepted revision. If control scripts are needed from a dedicated security repository, reference the action or script using a pinned, reviewed, and independently managed revision. Avoid fetching scripts from default branches that could change during a release.

## 7. Trusted scripts governing how untrusted code is processed

Some pipelines need control logic managed independently from pull request code. For example, a policy gate may need to evaluate artifacts or verify digests without executing scripts from a contributor's workspace.

Designs should preserve clear boundaries:

1. Obtain policies or checking tools from a managed source, pin revisions, and verify integrity.
2. Treat code or artifacts under inspection strictly as input data.
3. Pass paths, commit SHAs, or digests through validated parameters.
4. Never source, import, or evaluate files from an untrusted workspace.
5. Run validators with minimal read permissions; only subsequent steps receive publish/deploy permissions if policy passes.

Illustrative example: a validator pinned from a security governance repository receives the digest of the artifact to inspect. Action names and SHAs below are placeholders to be replaced by approved sources.

~~~yaml
steps:
  - name: Validate candidate artifact
    uses: organization/security-actions/verify-artifact@<reviewed-full-commit-SHA>
    with:
      artifact-digest: ${{ needs.build.outputs.digest }}
      source-commit: ${{ github.sha }}
~~~

Validators should not execute scripts packaged inside an artifact to verify that artifact. They should inspect metadata, signatures, provenance, digests, and policies using independent tools. If inspection requires parsing complex formats, perform it inside a least-privilege sandbox.

## 8. Controlling dependencies and build commands with side effects

Many build tools execute code during installation or compilation. For instance, package managers can run lifecycle scripts; build plugins can execute custom code; Dockerfiles can run commands in build stages; test frameworks can load plugins. Consequently, reviewing only directly invoked script files is insufficient.

Recommended controls:

- Use lockfiles and approved registries to pin dependencies.
- Review new dependencies, plugins, build extensions, and lifecycle hooks.
- Disable automatic install scripts if supported by the ecosystem and unnecessary for the project; where needed, allow via an evaluated list.
- Pin actions and build tools to immutable revisions or versions.
- Scan vulnerabilities and verify package origins before including them in release builds.
- Never grant secrets to dependency installation or unvetted build steps.
- Use network policies to restrict downloading binaries or scripts from unauthorized sources.

Checksums alone cannot confirm a package is safe. A checksum confirms downloaded content matches a reference value; both the provider of the reference value and the version review process must be trusted.

## 9. Runner isolation and managing state between steps

Scripts running on a runner can create files, spawn background processes, alter PATH, swap tools, or write to caches. If a runner is reused, that state can affect subsequent jobs.

- Prefer ephemeral runners provisioned from standard images and destroyed after the job.
- Separate runners for public pull requests, internal builds, publishing, and deployments.
- Do not share workspaces or credential directories across jobs of different trust levels.
- Control cache keys, write permissions, and cache creators; do not restore caches created by untrusted jobs into privileged jobs.
- Clean up temporary files, processes, and credentials through verifiable procedures when single-use runners are not feasible.
- Restrict OS privileges, container privileges, Docker sockets, and runner networking.

When transferring outputs between jobs, pass only essential data. For executable artifacts, verify digests, provenance, and contents before use. Never treat successful artifact upload as proof that the artifact is safe.

## 10. Reviewing scripts and changes in pull requests

Files capable of altering how a pipeline executes should be treated as sensitive paths. Use CODEOWNERS or an equivalent review mechanism for:

- ci, scripts, build, ops, and deploy directories.
- Workflows and local actions.
- Makefiles, package manifests, lockfiles, and task runner configurations.
- Dockerfiles, build contexts, image definitions, and entrypoints.
- Migration, release, signing, publishing, and rollback scripts.
- Runner configurations, secret references, and permission policies.

Reviewers should verify:

1. Does the new script read environment variables, tokens, or sensitive files?
2. Does it invoke shell commands using unvalidated input or `eval`?
3. Does it download and execute code from unpinned URLs or branches?
4. Does it alter dependencies, lifecycle hooks, plugins, or Docker build steps?
5. Does it write data to logs, artifacts, caches, or external endpoints?
6. Does it change workflow, runner, network, or environment permissions?
7. Which jobs can run the script and are those jobs granted secrets?

Reviews should inspect indirect invocation paths. An unchanged script can become dangerous if a pull request adds a new dependency or alters configuration so the script loads a different plugin.

## 11. Detecting and responding when scripts cross boundaries

### 11.1. Detection signals

- Test or pull request jobs requesting unnecessary secrets, write permissions, or OIDC tokens.
- New scripts adding commands to send data to unfamiliar domains or IP addresses.
- Unusual changes in package lifecycles, Makefiles, Dockerfiles, local actions, or task runners.
- Runners spawning background processes, altering PATH, modifying Git configs, or creating files outside the expected workspace.
- Job tokens being used after job completion or from an unusual source.
- Artifacts, caches, or logs containing configuration files, tokens, or unexpected data.
- Jobs executing scripts from a branch or revision different from the reviewed commit.

Telemetry should link event, repository, commit SHA, workflow revision, job ID, runner identity, executed script or action, token permissions, and significant network destinations. Do not record raw secrets in logs.

### 11.2. Response

1. Stop the job and isolate the associated runner; if shared, suspend subsequent jobs on that runner.
2. Revoke or rotate secrets/tokens the process may have read; review OIDC permissions and cloud sessions.
3. Preserve logs, runner metadata, workflow revisions, commits, caches, and artifacts for investigation.
4. Identify the executed scripts, dependencies, local actions, or build steps and the systems they could reach.
5. Check repositories, registries, cloud resources, and target environments for unauthorized modifications.
6. Clean or replace runners, remove affected dependencies/scripts, and fix job permissions.
7. Rebuild from verified commits and builders; verify digests/provenance before re-releasing.

If secrets may have been read, deleting the file containing the secret from the workspace does not revoke copies already taken. Revoke or rotate credentials and assess every resource those credentials could access.

## 12. Checklist for evaluating a script execution command

- [ ] Exact script file and revision containing it are identified.
- [ ] Triggering workflow and event are identified.
- [ ] Indirectly invoked scripts, hooks, plugins, and actions are reviewed.
- [ ] Input code is classified as vetted or unvetted.
- [ ] Job holds least privilege and no secrets are exposed to unvetted code.
- [ ] Checkout does not persist credentials if the job needs no subsequent Git authentication.
- [ ] Runner is clean, isolated, and shares no state with privileged jobs.
- [ ] Dependencies, actions, and externally downloaded scripts are pinned and source-verified.
- [ ] Inputs are validated and never turned into executable commands or code.
- [ ] Network, logs, caches, and artifacts are restricted to actual needs.
- [ ] Privileged jobs use control logic from independently managed sources.
- [ ] Logs exist to trace commit, workflow, job, runner, and credential actions.

## Conclusion

Repository scripts are part of the checked-out source code and must undergo the same trust evaluation as the revision containing them. A protected workflow can still run unvetted scripts if a job checks out a pull request, installs dependencies with hooks, or invokes local actions from that workspace. Securing pipelines requires identifying the exact origin and revision of each script, reviewing indirect execution chains, separating jobs by privilege, isolating runners, and withholding secrets from unvetted code. For privileged tasks, use control logic from managed sources, verify artifacts via digests and provenance, and retain audit trails to investigate boundary violations.
