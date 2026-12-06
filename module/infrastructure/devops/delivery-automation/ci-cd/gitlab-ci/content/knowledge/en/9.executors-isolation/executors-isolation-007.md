# Isolating Jobs from Untrusted Code and Avoiding Shared Secrets

CI/CD pipelines frequently run code from many contributors: commits on feature branches, merge requests from forks, build/test scripts, and external dependencies. A job can execute arbitrary commands inside the repository. If that job runs on a machine with access to secrets, the Docker socket, internal networks, or files belonging to other projects, untrusted code can abuse those privileges to exfiltrate data or impact surrounding systems.

This lesson belongs to the **Executors and Isolation** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module practices designing GitLab CI/CD pipelines with `.gitlab-ci.yml`—from jobs, stages, rules, and runners to building, testing, packaging, and deploying—while managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely. This lesson focuses on isolating jobs from untrusted code and keeping secrets strictly within their intended scope.

## Objectives

After this lesson, you will be able to:

- Identify risks when jobs from merge requests or untrusted branches run on shared runners.
- Compare isolation levels across Shell, Docker, and Kubernetes executors.
- Separate untrusted workloads from runners and environments holding secrets.
- Restrict permissions of CI/CD variables, job tokens, caches, and artifacts.
- Design pipelines with a secret-free testing zone and a protected release zone.
- Audit runner configurations, network access, and data flows before allowing jobs to run.

## 1. Why Can CI Code Become a Security Risk?

GitLab Runner executes commands defined in `.gitlab-ci.yml` and scripts invoked from the repository. A change in the pipeline file, a shell script, a package lifecycle hook, or a dependency can cause a job to run unintended commands.

For example, a merge request might alter a test script to read environment variables and send them to an external server. If the merge request pipeline has access to a deployment token, malicious code can steal the token even if the variable is marked `masked`. Masking primarily hides values in job logs; it does not prevent running processes from reading the variable in the environment.

Assets that typically need protection:

- **Secrets:** deployment tokens, cloud credentials, signing keys, registry passwords, private keys, and service connection strings.
- **Runner host:** configuration files, Docker socket, mounted directories, OS credentials, and other jobs' data.
- **Internal network:** private registries, databases, administrative systems, metadata endpoints, or production-only services.
- **Pipeline data:** artifacts, caches, logs, and dotenv reports that could contain sensitive info or tampered contents.
- **Other projects:** tokens, workspaces, or resources reachable from a shared runner.

Your threat model must cover contributor-submitted source code, compromised dependencies, and modified pipeline scripts. Even an ordinary test job is executable code and must follow least privilege.

## 2. Trust Boundaries in a Pipeline

Split pipelines according to trust level and the privileges a job actually needs. A practical model consists of two zones:

| Zone | Workload Type | Privileges Allowed |
| --- | --- | --- |
| Testing untrusted code | Lint, unit tests, static analysis for merge requests or feature branches | No production secrets, no access to sensitive internal networks, isolated and reproducible runners |
| Releasing approved code | Release packaging, signing, staging/production deployment | Runs only on protected refs, dedicated runners, restricted secrets, and appropriate approvals |

Illustrative workflow:

```mermaid
flowchart TD
    A["Merge request / untrusted code"] --> B["Isolated test runner"]
    B --> C["Lint, test, scan without secrets"]
    C --> D["Review and merge into protected branch"]
    D --> E["Release pipeline"]
    E --> F["Protected runner"]
    F --> G["Minimal secrets and approvals"]
    G --> H["Deploy to protected environment"]
```

This boundary must be enforced through project permissions, runners, protected refs, CI/CD variables, and approval policies. Merely splitting jobs into two stages or naming a runner `secure` does not create a security boundary.

## 3. Understanding Isolation Levels of Each Executor

The executor defines what environment the runner uses to run jobs. Each type has specific characteristics and limitations:

| Executor | Execution Mechanism | Risks to Control |
| --- | --- | --- |
| Shell | Commands run directly on the GitLab Runner host, usually under the runner service account | Jobs can access files and processes allowed to the runner account; jobs sharing the account can affect each other |
| Docker | Jobs run inside containers | Must control privileged mode, Docker socket, host volumes, host network, container permissions, and shared kernel |
| Kubernetes | Jobs run inside pods on a cluster | Must restrict namespaces, service accounts, RBAC, pod security, network policies, volumes, and resource quotas |

### Shell Executor

The Shell executor has fewer isolation layers because jobs run directly on the host. If a malicious job can read working directories, environment variables, or files accessible to the runner account, that data can be exfiltrated. GitLab creating separate build folders does not constitute a security boundary between untrusted workloads.

Never share a single Shell runner between untrusted code and jobs holding secrets or production privileges. If using the Shell executor is unavoidable, dedicate machines to a single trust boundary, run with a low-privilege OS account, avoid sharing sensitive directories, and rebuild machines after untrusted workloads.

### Docker Executor

The Docker executor provides a separate container environment per job and generally reduces direct access to host files. However, containers are not automatically complete sandboxes. Risk rises sharply if a runner enables privileged mode, mounts sensitive host folders, attaches the Docker socket, or grants broad network and device permissions.

For jobs from untrusted merge requests:

- Disable privileged mode unless there is a vetted technical justification.
- Do not mount `/var/run/docker.sock` or host directories containing secrets.
- Do not use host networking or add unnecessary Linux capabilities.
- Use trusted, regularly updated, and properly version-pinned images.
- Use dedicated runner hosts or ephemeral workers for untrusted workloads.

### Kubernetes Executor

The Kubernetes executor typically creates one pod per job, isolating workspaces and bounding resources. Still, pods on the same cluster can share kernels and underlying infrastructure. Misconfigured service accounts, RBAC, `hostPath` mounts, or network policies can allow jobs to access resources outside their namespace.

Use least-privilege namespaces and service accounts; enforce Pod Security Standards or equivalent policies; restrict `hostPath`, host networking, and privileged containers; and configure network policies to block unnecessary traffic. Never attach a cluster-admin service account to ordinary job pods.

## 4. Isolating Runners by Trust Level

Runners are an important execution boundary. Runners handling untrusted code must have different configurations and privileges than runners handling releases.

One organizational pattern:

| Runner Group | Permitted Projects/Jobs | Characteristics |
| --- | --- | --- |
| `untrusted-ci` | Merge requests, feature branches, fork pipelines | Dedicated runner, no secrets, no production access, restricted executor |
| `trusted-build` | Builds after code approval or on protected branches | Can access needed registries with minimal read/write permissions |
| `protected-deploy` | Release jobs on protected branches/tags | Protected runner, narrow project scope, networking and secrets scoped solely to target environment |

In GitLab, configure runners at the appropriate scope, restrict permitted projects, enable `protected` on release runners where needed, and assign dedicated tags. Example:

```yaml
merge_request_tests:
  stage: test
  tags:
    - untrusted-ci
  image: node:22-alpine
  script:
    - npm ci
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH'

deploy_production:
  stage: deploy
  tags:
    - protected-deploy
  environment:
    name: production
  script:
    - ./scripts/deploy-production.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: false
```

This example only illustrates job routing and conditions. Tags are not an authorization mechanism: any project can declare any tag. Configure the runner in GitLab to serve only eligible projects and enable protected runners; the default branch must also be protected. Never expose production secrets to `merge_request_tests`.

If a project accepts merge requests from forks or external contributors, consider separating untrusted test runners from release runners at the host, namespace, or cluster level. Using two tags on the same host may not isolate enough if both runner managers still share a Docker socket, directories, credentials, or networks.

## 5. Protecting CI/CD Variables and Secrets

CI/CD variables can be defined at the project, group, or instance level. The broader the scope, the more projects can receive that variable; place secrets at the narrowest possible scope.

Attributes to understand:

- **Masked:** obscures the value in job logs when masking rules are satisfied. It does not stop a job from reading the variable or sending it externally.
- **Protected:** supplies the variable only to pipelines running on protected branches/tags per GitLab's rules and configuration. Verify protected ref policies and variable visibility in your instance's merge request pipeline types.
- **Hidden:** hides the value in the UI after saving when supported by the GitLab version and feature. It does not prevent jobs from reading the variable once injected.
- **Environment scope:** restricts variables to a specific environment, such as supplying production credentials only to the `production` environment.
- **File type variable:** provides a path to a temporary file holding the variable's content; file access permissions and proper cleanup remain necessary.

None of these attributes make malicious code safe. If a job receives a secret, scripts running inside that job can read it. Therefore:

1. Never pass production secrets to merge request test jobs.
2. Use protected variables for protected refs and only for release jobs that need them.
3. Use environment scopes to bind credentials to their specific environments.
4. Issue dedicated tokens per purpose with minimal permissions and expiration; rotate or revoke them when no longer needed.
5. Prefer a secret manager or short-lived credential issuance when supported by infrastructure.
6. Never print variables to logs, or embed secrets in command arguments, artifacts, or caches.

### Merge Requests from Forks

Merge request pipelines from forks normally run inside the fork project and do not receive the target project's CI/CD variables. However, if a member with permissions in the target project manually triggers a fork pipeline in the target project's context, code from the fork can run with the permissions and variables allowed to that pipeline. Treat this action as running untrusted code inside the target project and perform it only after evaluating risks, permissions, and runner configuration.

Internal merge requests can also come from contributors who are not yet trusted. Never assume a merge request is safe merely because its source branch lives in the same project. Review the author's permissions, changes to `.gitlab-ci.yml`, invoked scripts, and dependencies capable of executing code.

## 6. Restricting `CI_JOB_TOKEN` Permissions

`CI_JOB_TOKEN` is generated by GitLab per job with a lifetime bound to the job. It is useful when a job needs to access certain GitLab resources, but should not be treated as risk-free.

- Enable only the permissions and endpoints the pipeline requires.
- Inspect job token permissions and the project/group allowlist when accessing cross-project resources.
- Never log the token or write it to artifacts or caches.
- Do not pass the token to external scripts that do not require GitLab access.
- Never replace `CI_JOB_TOKEN` with a broadly scoped personal access token just to bypass configuring the allowlist.

When an untrusted job can read `CI_JOB_TOKEN`, code inside that job can exercise whatever permissions the token holds. Limiting token permissions and access scope is an essential part of isolation design.

## 7. Caches, Artifacts, and Logs Are Data Flows Too

Caches and artifacts speed up runs or transfer outputs between jobs. They are not secret vaults.

| Component | Risk | Protection Measure |
| --- | --- | --- |
| Cache | Can contain config files, dependencies, or data tampered with by an untrusted job | Never cache secrets; split caches by trust boundary; never feed caches from untrusted code as executable inputs to release jobs |
| Artifact | Can contain tokens, config files, sensitive logs, or tampered packages | Save only required files; limit retention and download permissions; verify artifact provenance before deploy |
| Dotenv report | Exported variables can be consumed by downstream jobs receiving the artifact | Export only non-sensitive values and restrict which jobs consume the report |
| Job log | Commands may accidentally print tokens, URLs with credentials, or user data | Avoid unnecessary debug flags; never echo secrets; restrict log viewing permissions |

A release job should not trust an artifact merely because it came from the same pipeline. Ensure artifacts are produced by trusted jobs from approved commits after mandatory checks succeed. If a pipeline shares caches between untrusted branches and release branches, separate cache keys or disable cache sharing across that boundary.

## 8. Restricting Networking and System Access

Even without secret variables, a job can cause harm if it can reach internal systems. Runners for merge requests should have no network path to production databases, control planes, metadata services, or admin endpoints unless the task strictly requires them.

Measures to consider:

- Run untrusted runners in dedicated subnets or namespaces.
- Use firewalls, security groups, or Kubernetes `NetworkPolicy` to permit only required endpoints.
- Block access to cloud metadata endpoints and management networks from untrusted workloads.
- Do not mount host folders or volumes holding credentials, SSH keys, or cloud config files.
- Restrict Linux capabilities, privileged containers, host PID/IPC/network namespaces, and attached devices.
- Use ephemeral machines or pods and destroy environments after each job when feasible.

If a job needs to download dependencies from the Internet, permit egress selectively and monitor traffic. Never open the entire internal network just so a pipeline can download packages or images.

## 9. Example of a Two-Zone Pipeline Design

The following example illustrates controlled testing for merge requests and production deployment:

```yaml
stages:
  - test
  - deploy

untrusted_tests:
  stage: test
  image: node:22-alpine
  tags:
    - untrusted-ci
  interruptible: true
  variables:
    NODE_ENV: "test"
  script:
    - npm ci
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH'

deploy_production:
  stage: deploy
  image: alpine:3.21
  tags:
    - protected-deploy
  environment:
    name: production
  resource_group: production
  script:
    - ./scripts/deploy-production.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: false
```

For this pattern to enforce the intended security boundary, configuration outside YAML is required:

- `untrusted-ci` must point to runners designated for untrusted code with no production secrets, Docker socket, or sensitive internal network access.
- `protected-deploy` must point to protected, dedicated runners serving only required projects and picking up jobs strictly from protected refs per policy.
- The default branch must be protected; deployment variables must be marked `protected`, environment-scoped, and provided only to deployment jobs.
- Configure merge permissions, CI change reviews, and environment approvals so unapproved code cannot inject arbitrary commands into the release zone.
- Verify deploy scripts, dependencies, and input artifacts. For example, do not expose `CI_JOB_TOKEN` or production credentials to test jobs.

In real projects, adjust `rules` conditions to match supported pipeline sources. If a test job should run only on merge requests and normal branches, check for duplicate pipeline triggers and the project's `workflow:rules` policy. YAML conditions select jobs; runner and secret permissions must be enforced via GitLab and infrastructure configuration.

## 10. Review Checklist Before Running Untrusted Code

Before allowing merge requests or external contributor code to run pipelines, verify:

- [ ] Test jobs do not receive production secrets or broadly scoped tokens.
- [ ] Runners for untrusted code are separated from release runners.
- [ ] Executors disable privileged mode and do not mount the Docker socket or sensitive host paths.
- [ ] Runners cannot reach internal networks, metadata endpoints, or production systems unnecessarily.
- [ ] CI/CD variables have narrow scope, `protected` flags, and proper environment scopes.
- [ ] `CI_JOB_TOKEN` has least-privilege permissions and a controlled allowlist.
- [ ] Caches, artifacts, dotenv reports, and logs contain no secrets.
- [ ] Artifacts used for deployment originate from trusted jobs and commits.
- [ ] Protected branches/tags, merge permissions, and environment approvals are configured.
- [ ] Runners or workers can be cleaned/recreated after executing untrusted code.

## Completion Checklist

- [ ] Can explain why a CI script from a merge request can read or exfiltrate any data the job is allowed to access.
- [ ] Can compare risks of Shell, Docker, and Kubernetes executors.
- [ ] Can design separate runners for untrusted code and release jobs.
- [ ] Can distinguish masking from restricting secret access.
- [ ] Know how to control protected variables, environment scopes, and `CI_JOB_TOKEN`.
- [ ] Can protect caches, artifacts, dotenv reports, and logs against leaks or poisoned inputs.
- [ ] Can restrict job network access, volumes, and OS permissions.
- [ ] Know how to combine runners, protected refs, reviews, and approvals to establish a trust boundary.

By separating untrusted code from release runners and secrets, pipelines can still validate changes early without granting jobs privileges beyond their responsibilities.
