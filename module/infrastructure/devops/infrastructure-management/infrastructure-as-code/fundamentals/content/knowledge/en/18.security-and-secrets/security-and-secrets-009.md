# Protecting Automated Runners and Configurations from Untrusted Sources

Infrastructure as Code (IaC) workflows commonly run in CI/CD on automated runner machines or agents. These machines can read source code, download providers and modules, access state backends, call cloud APIs, and use credentials to create or alter infrastructure. If a pull request, configuration file, or dependency from an untrusted source executes in the same environment that holds deployment privileges, the contributor may attempt to extract credentials, tamper with artifacts, or make the pipeline perform unintended actions.

Therefore, securing IaC goes beyond keeping secrets in a secret manager. You must establish trust boundaries between reviewed code and untrusted code; isolate runners; grant least-privilege identities; verify configurations and dependencies; control plans and artifacts; protect state, logs, and caches; and tear down execution environments after every job.

In the DEVOPS_IAC_FUNDAMENTALS module, these controls allow CI/CD workflows to validate changes from many sources without inadvertently granting production access to unverified code.

## 1. Defining Trust Boundaries of an IaC Pipeline

An IaC pipeline typically ingests data from multiple sources:

- Terraform or IaC tool code in the repository.
- Pull requests from internal members, forks, or external repositories.
- Variable files, workflow inputs, and environment variables.
- Providers, modules, images, scripts, and packages fetched from registries or Git.
- State backends, data sources, and platform APIs.
- Plan artifacts, caches, and outputs from prior jobs.
- Commands or scripts invoked during validate, plan, apply, and cleanup.

Not every source carries the same level of trust. A protected, reviewed branch may be permitted to run deployment pipelines per policy. A pull request from a fork or an unreviewed new module must be treated as untrusted data and code.

The most critical boundary is execution privilege. Untrusted code can execute commands on a runner if the workflow invokes repository scripts, installs dependencies, or runs tests. Once executing, that code can read files and environment variables accessible to the runner process, make network calls, or modify the workspace. If the runner holds cloud credentials, registry tokens, or state read permissions, that information is at risk of exposure.

### 1.1. Classifying Change Sources

| Source | Default Trust Level | Handling Approach |
|---|---|---|
| Pull request from verified internal branch | Not fully trusted until reviewed | Run checks in isolated runner; do not grant production apply privileges yet |
| Pull request from fork or external contributor | Untrusted | Grant no secrets or write credentials; restrict permissions, network, and artifacts |
| Commit merged into protected branch | Can be trusted per review policy | Allow deployment pipeline with appropriate identity and approval gate |
| New provider or module | Unverified | Inspect source, version, checksum or immutable ref, and changes during review |
| User-supplied variable file | Untrusted input data | Validate types, value ranges, sizes, and permitted usage |
| Artifact created by untrusted job | Untrusted | Never use directly as input to high-privilege apply jobs |

A commit residing in an internal repository does not automatically make every file inside it trustworthy. Workflows can be edited in a pull request, scripts can be altered, and dependencies can be swapped. Evaluate both the code source and the permissions of the job executing that code.

## 2. Isolating Runners and Execution Agents

A runner is the machine or environment executing a CI/CD job. If jobs of differing trust levels share a runner, leftover workspaces, background processes, caches, or credentials can create cross-access paths.

### 2.1. Prefer Ephemeral Runners

For jobs processing untrusted code, prefer ephemeral runners: spin up an environment for one job, perform the work, and destroy the environment. Each job should have its own workspace, filesystem, and identity.

Benefits of ephemeral runners:

- Reduces the risk of a subsequent job reading files or credentials from a prior job.
- Prevents background processes or injected tools from persisting long-term.
- Reduces the risk of cache poisoning across branches or repositories.
- Makes cleanup deterministic via the execution host's lifecycle.
- Supports tracing which job used which runner and what permissions were granted.

If using long-lived self-hosted runners, clean workspaces, revoke credentials, terminate processes, wipe temporary data, and inspect machine state after every job. Simply deleting the working directory is insufficient if jobs can write to shared directories, background services, or caches elsewhere.

### 2.2. Do Not Share Privileged Runners with Untrusted Code

Production deployment runners typically have permissions to write resources, read state, or access secrets. Never use the same runner or accessible pool to execute pull requests from forks or unreviewed code.

Pools can be separated into:

- Untrusted code check runners: no deployment secrets, restricted cloud permissions, controlled outbound network.
- Integration test runners: permissions scoped strictly to test accounts or projects, dedicated state, and bounded quotas.
- Deployment runners: accept commits only from protected branches or approved workflows; use short-lived identities and environment-exact permissions.

Pool separation must align with actual infrastructure and identity boundaries. Merely assigning different runner labels while sharing the same host, OS account, container socket, or credentials fails to create effective isolation.

### 2.3. Restricting Process Privileges

Runners should execute under non-administrative accounts unless required. Containers or VMs running jobs must not be granted privileged flags, access to the host's Docker socket, or mounts of directories containing sensitive data.

Common controls:

- Run as an unprivileged user.
- Enforce CPU, memory, disk space, and job duration limits.
- Never mount host home directories or credential stores into untrusted containers.
- Never enable privileged mode unless evaluated and approved for a specific need.
- Separate filesystems and namespaces across jobs.
- Restrict the ability to spawn background processes outliving the job.
- Update runner images, operating systems, and security tools on schedule.

Containers help package environments, yet they do not form a strong security boundary if host sharing is overly permissive. For higher-risk code, dedicated VMs or specialized sandboxes provide stronger isolation.

## 3. Granting Least-Privilege Identities and Credentials

IaC jobs often require authentication to read state, query providers, or modify resources. Long-lived credentials stored on runners or in environment variables magnify the impact if a job is hijacked.

### 3.1. Prefer Short-Lived Identities

Where supported by the platform, use workload identity or CI-to-cloud identity federation to acquire short-lived tokens. Runners authenticate according to permitted job identity, repository, branch, or environment; the platform issues time-bound credentials instead of long-lived static access keys.

Federation policies should check attributes such as:

- Permitted repository or project.
- Protected branch or tag.
- Workflow or deployment environment.
- Valid audience and issuer.
- Token lifetime and role scope.

Never allow any branch or any workflow in an organization to assume the same production role. If a pull request can modify a workflow and still obtain privileged credentials, the trust boundary has been broken.

### 3.2. Separating Permissions by Stage

A pipeline does not need the same permissions for every step:

| Stage | Typical Required Permissions | Permissions to Avoid |
|---|---|---|
| Checkout and static checks | Read repository and linting tools | Infrastructure write permissions or production secret reads |
| Validate and policy checks | Read configuration and approved dependencies | Apply or destroy permissions |
| Test plan | Read resources in test account; read test state backend if needed | Production write permissions |
| Review and approval | Read protected plan summary | Direct permissions to edit state or resources |
| Apply | Write permissions scoped strictly to approved environment | Account-wide admin permissions if unnecessary |
| Cleanup | Permissions to tear down resources belonging to specific test environment | Permissions to delete shared or production resources |

Providers may require read access to generate a plan, yet plan does not inherently require resource write permissions. State read access can also reveal sensitive data; therefore, read-only does not mean zero risk.

### 3.3. Never Pass Credentials via Untrusted Inputs

Never let pull-request-supplied data dictate which role, account, backend, or secret a job uses. For example, do not take a cloud role name or backend path from an arbitrary variable inside a pull request configuration file and use it directly to authenticate.

Sensitive values must come from protected workflow configurations or platform-side policies. If inputs allow selecting an environment, map choices through an allowlist and re-verify on the deployment job side.

## 4. Protecting Workflows from Pull Request Modifications

In many CI systems, workflows are defined by files in the repository. A pull request can modify both IaC code and the workflow invoking commands. If the job has secret access, modifying the workflow can cause secrets to be printed to logs or exfiltrated.

### 4.1. Separating Check Workflows and Deployment Workflows

Pull request check workflows should:

- Run required static checks and validations.
- Use no production secrets.
- Hold no state write or apply permissions.
- Run on dedicated runners for untrusted code.
- Restrict repository token permissions to read-only where possible.
- Produce only check artifacts containing no credentials.

Deployment workflows should be triggered from protected branches or approved release processes. They must use trusted workflow definitions, verify commits, and pass an approval gate before receiving write credentials.

### 4.2. Controlling Changes to Workflows and IaC Code

Workflow files, backend configurations, policies, deployment scripts, and shared modules must be protected with mandatory reviews. Use branch protection, CODEOWNERS, or equivalent rules to require owning teams to inspect sensitive changes.

Changes requiring dedicated review include:

- Workflow files or scripts running on runners.
- Role, trust policy, and cloud permission configurations.
- Backends, workspaces, or state keys.
- Provider sources, version constraints, and module sources.
- Secret or environment variable provisioning rules.
- Network configurations, runner images, and caches.
- Apply, destroy, import, or state manipulation commands.

Reviews must assess both the content of the change and its impact on execution privileges. A single line edited in a workflow can alter the entire trust boundary.

### 4.3. Least-Scope Repository Tokens

Automated CI tokens can often read or write repositories, create releases, modify pull request statuses, or download artifacts. Enable only the exact permissions required by each workflow. Code-check jobs do not need repository write permissions or tokens with administrative privileges.

If a workflow needs to update check statuses, grant strictly the permission for that operation. Avoid substituting personal tokens or broad organizational tokens for job identities.

## 5. Treating Configurations and Input Variables as Untrusted Data

IaC configuration files can be edited by contributors. Even though HCL or YAML does not automatically equate to shell scripts, configurations still control resources, providers, modules, data sources, backends, and invoked scripts.

### 5.1. Validating Types and Value Ranges

Inputs should have explicit data types, validations, and boundaries. For example, an environment variable should accept only defined values; server counts must fall within limits; CIDRs must belong to allowed ranges; resource names must follow naming conventions.

Example:

~~~hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "test", "staging"], var.environment)
    error_message = "Environment must belong to the allowed list."
  }
}

variable "instance_count" {
  type    = number
  default = 1

  validation {
    condition     = var.instance_count >= 1 && var.instance_count <= 5
    error_message = "Instance count must be between 1 and 5."
  }
}
~~~

Module validation catches bad values early. However, do not rely solely on validation that a pull request can edit itself. Critical security boundaries must be enforced additionally by policies or platform-side controls.

### 5.2. Controlling Backends and Deployment Targets

Never allow variable files from untrusted sources to choose high-privilege backends, workspaces, subscriptions, accounts, or projects. Deployment routing values must come from protected configurations and be verified before execution.

A job should safely display the target environment identifier prior to planning and confirm it matches the requested environment. If values mismatch, the pipeline must halt before reading state or calling write APIs.

### 5.3. Avoiding Shell Injection When Using Input Values

Variable values may be used in scripts, shell commands, or external tools. Concatenating user data directly into command strings allows special characters to alter how the shell parses the command.

You should:

- Pass data via properly shell-quoted arguments.
- Use schema-validated input files rather than constructing commands from untrusted strings.
- Never use `eval` or execute variable contents as code.
- Restrict choices using allowlists.
- Validate lengths, characters, and formats before handing off to other tools.
- Separate data from execution commands.

Never assume a value passing Terraform variable validation is safe to pass directly into shell, SQL, templates, or other APIs. Each context has its own escaping and validation rules.

## 6. Protecting Providers, Modules, and Dependent Tools

`terraform init` can download providers and modules, and the tool can subsequently execute provider plugins during `plan` or `apply`. Therefore, dependencies are part of the attack surface.

### 6.1. Locking Providers and Verifying Sources

The `.terraform.lock.hcl` file records provider selections and checksums so subsequent `init` runs use the same chosen versions and verify downloaded packages against stored checksums. Commit the lock file and use read-only mode in deployment pipelines where appropriate:

~~~bash
terraform init -lockfile=readonly
~~~

When upgrading providers, do so in a separate change, reviewing source, version constraint, checksums, and release notes. Never automatically run `init -upgrade` in jobs processing untrusted pull requests and then use the newly downloaded provider to access production.

Lock files do not lock module versions the way they lock providers. For modules, use fixed versions from a registry or reviewed immutable Git refs. Avoid mutable branches for critical deployment environments.

### 6.2. Inspecting External Scripts and Modules

Before using a new module or script:

- Verify the publishing organization or source.
- Inspect the repository, tag, or version.
- Review changes and transitive dependencies.
- Inspect provisioner scripts, `local-exec`, external data sources, and invoked commands.
- Determine what access permissions the module needs and what data it can read.
- Test in an isolated environment before permitting production use.

A module can invoke many child modules or other providers. Reviewing only the outer module source without inspecting transitive dependencies can miss executed code.

### 6.3. Pinning Runner Images and Tools

Runner images, Terraform CLI, linters, policy engines, and auxiliary tools must have managed versions. For container images, pin by digest to prevent mutable tags from pointing to altered contents.

Tool upgrades must be tested and reviewed like dependency changes. A new runner image can alter certificates, packages, shells, or installed tools, thereby changing pipeline behavior.

## 7. Isolating Backend and State Access Permissions

State can contain IDs, configurations, and sensitive resource values. Untrusted jobs should not have permission to read production state merely to generate a plan for a pull request.

### 7.1. Separating State by Environment

Use dedicated backends or state keys for each environment, and grant read/write permissions by role. Test environments should have their own state, dedicated accounts or projects, and bounded resources.

Terraform workspaces can logically separate state, yet if workspaces share one backend and the same broad credentials, they do not form a complete security boundary. Consider actual backend permissions, accounts, and cloud identities.

### 7.2. Controlling Read and Write Permissions

Plan jobs may need to read state and APIs. Apply jobs need permissions to write resources and state. Separating the two roles reduces the chance of a pull request gaining deployment privileges.

However, read-only state can still contain secrets. If an untrusted job can read state, code inside the job can attempt to exfiltrate that data. Therefore, never grant production state read permissions to untrusted workflows.

### 7.3. State Locking and Preventing Concurrent Operations

Backends must support locking or equivalent coordination mechanisms to prevent multiple jobs from writing state concurrently. Never share state across unrelated test jobs. Never force-unlock manually without verifying that the lock-holding process has stopped.

## 8. Protecting Plans, Artifacts, and Approval Flows

Plan files are inputs that directly govern apply operations. They can contain sensitive data and can be tampered with if artifacts are unprotected.

### 8.1. Do Not Trust an Artifact Simply Because It Was Created in CI

An artifact produced by a job running untrusted code is not automatically safe to feed into a deployment job. The source job could be modified to swap artifact contents, attach a different file, or attempt to leak data.

Apply jobs must verify:

- The artifact comes from an authorized workflow and run.
- The artifact is tied to the exact reviewed commit.
- The environment, backend, and workspace match the target.
- Terraform and provider versions align.
- The plan was not altered after review.
- The approval gate applies to that exact plan and environment.

Store artifacts in repositories with restricted access, appropriate retention periods, and traceability. If provenance and integrity of a plan cannot be proven, generate a fresh plan in a trusted workflow and re-review.

### 8.2. Never Reuse Plans Out of Context

Saved plans are tied to the configuration, state, and environment at creation time. Never use a staging plan to apply production or use a plan from an older commit after code has changed.

If state changes render a plan stale, Terraform can refuse to apply it. In that case, generate a new plan, inspect the diff, and request fresh approval. Never automatically regenerate a plan and apply it without a review step.

### 8.3. Separating Plan and Apply

In production pipelines, plans can be generated in a check job with limited read permissions, followed by an approval gate, and then applying the exact saved plan using a deployment identity. This separation is only safe when artifacts, commits, state, and workflows are all protected; if an untrusted plan job can control the artifact, the apply job must not trust its output.

## 9. Protecting Logs, Caches, and Temporary Data

Runners and pipelines frequently produce logs, caches, plan files, state backups, variable files, and check results. These locations can retain sensitive data or malicious code.

### 9.1. Logs Must Not Contain Secrets

Avoid:

- Printing all environment variables.
- Enabling shell tracing when commands may contain credentials.
- Printing response bodies or JSON containing sensitive values.
- Printing state, plan, or variable file contents to public logs.
- Writing tokens into URLs, error messages, or command-line arguments.

CI platform masking is only a supporting layer. It may fail to recognize secrets that are transformed, split, or encoded. Pipeline designs must avoid putting secrets into logs in the first place.

### 9.2. Caches Can Be Poisoned

Dependency caches speed up runs, yet if shared between trusted and untrusted jobs, one job can write malicious contents for another job to consume later.

You should:

- Separate caches by repository, trust level, branch, or runner type.
- Never allow deployment jobs to use caches writable by external pull requests.
- Verify checksums and dependency sources after restoring caches.
- Never cache credentials, state, or sensitive plans.
- Purge caches when poisoning is suspected.

### 9.3. Handling Temporary Files and Artifacts

Plans, variable files, temporary credentials, and diagnostic logs require restricted access and clear retention periods. Ephemeral runners reduce leftover data; long-lived runners require cleanup and post-job verification workflows.

Do not store state or plans in public artifacts for debugging convenience. If investigation is required, create a sanitized copy stripped of sensitive data and share via a controlled repository.

## 10. Network Restrictions and Outbound Access Controls

Code running on a runner can call network endpoints. If the runner can reach metadata services, state backends, cloud APIs, or internal systems, untrusted code can attempt to exploit those network paths.

Applicable controls include:

- Allow runners to reach only required registries and APIs.
- Block or restrict access to unrelated internal networks.
- Protect cloud metadata endpoints and block access from unauthorized containers.
- Use proxies or egress gateways with logging and allowlists.
- Never grant pull request check jobs access to production networks.
- Separate administrative endpoints from networks reachable by untrusted code.

Do not rely solely on masking environment variables. If a runner has network or metadata endpoint access to fetch credentials, code executing on the runner can attempt to query those endpoints. Protect both identities and network paths.

## 11. Security Policies for Plans and Configurations

Policy as code can inspect configurations and plans prior to apply. Appropriate rules include:

- Disallow production resources from opening administrative ports to the Internet.
- Require standard encryption for storage and databases.
- Prohibit public access outside approved exceptions.
- Constrain regions, machine types, and resource sizes.
- Require owner, environment, and cost center tags.
- Block IAM changes granting broad administrative privileges.
- Block destroying protected resources without special approval.
- Disallow selecting production backends from untrusted inputs.

Policies must be stored in a protected source with clear ownership. If a pull request can edit or disable the policy used to check that very pull request, the control is no longer independent.

One design pattern is running the policy engine from an approved version or a separate repository with higher protection than the code under test. Policy results should tie back to the plan and commit.

## 12. Reference Workflow for Untrusted Pull Requests

A safe validation flow can proceed as follows:

1. Receive the pull request event and identify source, repository, branch, and commit.
2. Run on an ephemeral runner dedicated to untrusted code.
3. Check out the commit under inspection without loading deployment credentials.
4. Run format, validate, and static checks using pinned tools.
5. Verify configurations, module sources, and provider sources against allowlists.
6. If a plan is needed, use a test account, separate state, and narrow read-only identity.
7. Run independent policy checks from a protected source.
8. Save secret-scrubbed check results; restrict artifact access permissions.
9. Destroy the runner, workspace, temporary tokens, and temporary data after the job.

Never grant production credentials, production state, or infrastructure write permissions to this flow. If tests require provisioning real resources, use an isolated sandbox environment with quotas and TTLs.

~~~mermaid
flowchart TD
    A["Pull request or external config"] --> B["Identify source and trust level"]
    B --> C["Ephemeral runner, no production secrets"]
    C --> D["Checkout and static checks"]
    D --> E["Check dependencies and protected policies"]
    E --> F{"Test plan needed?"}
    F -->|No| G["Save safe check results"]
    F -->|Yes| H["Sandbox, separate state, restricted permissions"]
    H --> I["Plan and policy review"]
    I --> G
    G --> J["Destroy runner and temporary credentials"]
    J --> K["Await review and merge"]
    K --> L["Trusted deployment workflow"]
    L --> M["Approval and environment-scoped apply"]
~~~

## 13. Deployment Workflow from Trusted Sources

Once changes are reviewed and merged into a protected branch, the deployment pipeline can:

1. Verify the commit and trigger source.
2. Use a dedicated, clean, up-to-date deployment runner.
3. Acquire a short-lived identity via workload identity.
4. Verify account, project, backend, workspace, and state key.
5. Initialize providers from the lock file in read-only mode.
6. Generate the plan and run policy checks.
7. Store the plan in a protected artifact tied to commit and environment.
8. Wait for the risk-appropriate approval gate.
9. Confirm the plan remains valid and use the exact approved artifact.
10. Apply with least-privilege permissions.
11. Verify resources, policies, and services.
12. Revoke credentials and runner; store deployment evidence per policy.

If code changes after a plan is reviewed, generate a new plan and re-review. If workflows, providers, or modules change, determine whether those changes affect approved evidence.

## 14. Responding When Runner or Credential Compromise Is Suspected

If a job is found running unfamiliar code, logs contain secrets, or a runner shows signs of tampering, contain the incident before it spreads:

1. Halt the job and isolate the runner from networks, backends, and cloud APIs.
2. Revoke or disable tokens, credentials, and sessions that may have been exposed.
3. Identify which secrets and state the job could have read.
4. Inspect audit logs across clouds, repositories, registries, secret managers, and backends.
5. Identify artifacts, caches, or images that may have been altered.
6. Destroy the runner and rebuild from a verified clean image.
7. Rotate secrets and credentials based on impact scope.
8. Inspect infrastructure resources for changes outside approved plans.
9. Regenerate plans from trusted commits after verifying state and environments.
10. Document the incident, root cause, and recurrence-prevention measures.

Do not simply clear logs or spin up a new runner and resume deploying. Determine whether credentials, state, artifacts, or resources were accessed and modified.

## 15. Checklist for Protecting Runners and Untrusted Configurations

- Do jobs processing external pull requests run on dedicated or ephemeral runners?
- Do runners share workspaces, caches, sockets, or credentials with privileged jobs?
- Can untrusted jobs read production secrets or state?
- Are cloud identities short-lived with least-privilege scopes?
- Are assumed roles bound to repository, branch, workflow, and environment?
- Are workflows, backends, policies, and deployment scripts protected by mandatory review?
- Do inputs have types, validations, allowlists, and sensible limits?
- Are input values properly quoted and passed safely to shells or external tools?
- Are providers, modules, images, and tools verified for source, version, and integrity?
- Are plan artifacts tied to trusted commits, environments, and workflows?
- Are logs, caches, state, and temporary files protected with bounded retention?
- Is runner networking restricted to actual needs?
- Are runners and credentials revoked after every job?
- Is there an incident response procedure when runners or credentials are compromised?

## Conclusion

Protecting automated IaC workflows starts with classifying change sources and defining what privileges code can exercise when executed. Untrusted pull requests or configurations must be validated in isolated runners, with no production credentials and minimal permissions. Providers, modules, images, workflows, backends, and artifacts must also be verified because each can affect the commands runners execute and the resources pipelines manage.

A secure pipeline separates validation flows from deployment flows, uses short-lived identities, protects state and plans, restricts networking, logs, and caches, enforces policies from protected sources, and tears down runners after jobs. Once changes are reviewed, the deployment workflow applies only plans bound to the exact approved commit and environment. These boundaries let teams accept contributions from multiple sources while maintaining control over access, integrity, and infrastructure lifecycles.
