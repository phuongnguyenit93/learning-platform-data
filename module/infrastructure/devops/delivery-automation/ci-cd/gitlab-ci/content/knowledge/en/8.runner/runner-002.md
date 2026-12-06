# Instance, Group, and Project Runner Scopes

GitLab Runner is the component that picks up jobs from GitLab and executes the commands declared in `.gitlab-ci.yml`. Before a runner receives a job, GitLab must determine whether that runner is permitted to serve the project containing the pipeline. Runner scope answers this question: whether the runner is available across the entire GitLab instance, within a group, or for specific projects.

This lesson belongs to the **Runner** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module guides learners in designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying; as well as managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely. Choosing the right runner scope enables sensible infrastructure sharing, execution permission control, and risk isolation between projects.

## Objectives

After this lesson, you can:

- Distinguish between instance runners, group runners, and project runners.
- Identify which projects can use each type of runner.
- Choose a scope suitable for sharing level, isolation needs, and administrative permissions.
- Distinguish runner scope from executor, tags, and protected status.
- Register a runner at the appropriate level and verify its eligibility to pick up jobs.
- Troubleshoot situations where a runner does not appear, does not pick up jobs, or is shared too broadly.

## 1. Runner Scope and Job Eligibility

A runner has two distinct aspects:

- **Scope** determines which projects or groups of projects are allowed to use the runner.
- **Execution configuration** determines how the runner executes jobs, such as the Docker executor or Shell executor.

Scope does not decide whether a job runs inside a container or on a host machine. Likewise, a runner being permitted to serve a project does not mean it will pick up every job in that project. Jobs must also satisfy conditions such as tags, untagged job settings, runner status, concurrency limits, and protected configuration.

GitLab provides three common scopes:

| Runner type | Serving scope | Typical administrator |
| --- | --- | --- |
| Instance runner | Can serve projects across the entire GitLab instance, subject to enable/disable policies or administrator restrictions | GitLab instance administrator |
| Group runner | Serves projects in the assigned group and its subgroups | Group manager with appropriate permissions |
| Project runner | Assigned to a specific project; may also be assigned to other projects if configuration and permissions allow | Project manager with appropriate permissions |

Think of scope as an infrastructure sharing boundary. The broader the scope, the more projects can use the runner; therefore, controlling who can introduce code into jobs running on that runner becomes increasingly important.

## 2. Instance Runner

An instance runner is managed at the GitLab instance level. When enabled and not further restricted, it can pick up jobs from many projects across the instance, including projects in different groups. This is a suitable option when an organization has a centralized CI operations team and wants to provide shared job execution capacity.

For example, an organization has groups `platform`, `payments`, and `web-apps`. Administrators operate an instance runner pool for lint, unit test, or documentation check jobs with similar environment requirements. Projects permitted to use instance runners can dispatch jobs to this pool.

**Advantages:**

- Centralizes installation, upgrades, monitoring, and runner capacity management.
- Reuses resources across multiple projects, reducing the number of runner machines to operate.
- Simplifies standardizing images, tools, and execution policies for common tasks.

**Controls to consider:**

- A broadly scoped runner can execute code from multiple projects with varying trust levels.
- One project can consume resources and increase queue wait times for other projects if pool capacity is insufficient.
- Misconfiguration or overly broad access permissions can create execution paths across multiple teams.

Therefore, instance runners should be used for workloads with matching trust and security requirements. For jobs accessing sensitive environments or release secrets, consider dedicated runners, restricting allowed projects, and configuring protected settings appropriately.

## 3. Group Runner

A group runner is attached to a GitLab group. The runner can serve projects within that group and its direct or nested subgroups, according to policies and enabled settings. This strikes a balance between centralized administration and limiting scope to a business unit, product, or development team.

For example, the `payments` group contains projects `checkout-api`, `billing-worker`, and a subgroup `fraud` with project `risk-engine`. A group runner dedicated to the payments ecosystem can be shared by projects in this group and its subgroup without exposing it to the entire instance.

**Advantages:**

- Shares runners across multiple projects with common tool and environment requirements.
- Restricts serving scope to a single group, making permission and cost management easier by team.
- Standardizes build/test configurations across repositories belonging to the same product.

**Controls to consider:**

- Projects and subgroups within the same scope must share a compatible trust level.
- Changing runner configuration can affect multiple projects in the group.
- Concurrency and resource consumption must be monitored across sharing projects.

Group runners are appropriate when multiple repositories under one organizational unit need to share an execution environment without sharing runners across the entire GitLab instance.

## 4. Project Runner

A project runner is assigned to a specific project. This is the right choice when a project has specific requirements for operating system, tools, hardware, internal network access, or isolation. In some configurations, an existing runner can be assigned to multiple projects; therefore, check the list of permitted projects before placing sensitive workloads on the runner.

For example, the `mobile-app` project requires macOS to sign and build an iOS app. The team can run a runner on a macOS machine and assign it only to the project requiring that environment. Another project that does not need macOS will not automatically use that runner.

**Advantages:**

- Precisely controls which projects can submit jobs.
- Simplifies configuring specialized tools, dependencies, and resources.
- Isolates workloads with distinct security or performance requirements.

**Controls to consider:**

- Having many dedicated project runners increases installation, patching, and monitoring overhead.
- A runner may sit idle if it only serves a single low-volume project.
- If a runner is assigned to multiple projects, the effective trust boundary expands to include all those projects.

Project runners are typically suitable for projects with specialized environment needs, sensitive workloads, or strict runner access control requirements.

## 5. Comparing and Selecting the Right Scope

| Criterion | Instance runner | Group runner | Project runner |
| --- | --- | --- | --- |
| Sharing unit | Entire GitLab instance per policy | A group and its subgroups | Assigned project(s) |
| Suitable for | Organization-wide shared tasks | Multiple projects in the same team/product | A single project with specific requirements |
| Administration | Centralized at instance level | Per group | Per project or designated runner admin team |
| Sharing breadth | Broadest | Medium | Narrowest when assigned to one project |
| Risks to watch | Code and workloads from many teams | Code across projects within the group | Access permissions and configuration of assigned projects |

You can apply the following selection guidelines:

- Choose an **instance runner** when the organization wants to provide a shared pool with clear governance and workload controls.
- Choose a **group runner** when multiple projects in the same unit need to share common tools or execution environments.
- Choose a **project runner** when a project requires a dedicated environment, dedicated hardware, special network connectivity, or a narrow access boundary.

An organization does not need to rely on only one type of runner. A project can be permitted to use instance or group runners for routine tasks while also having a dedicated project runner for deployment jobs or specialized hardware builds. Configure tags and security policies so jobs are routed to the correct runner.

## 6. Scope Does Not Replace Tags, Executors, and Protected Runners

The following attributes address different concerns:

| Attribute | Question answered | Example |
| --- | --- | --- |
| Scope | Which projects are permitted to use the runner? | Group runner for `payments` |
| Executor | Which environment executes the job? | Docker, Shell, Kubernetes |
| Tag | Which type of runner does the job require? | `linux`, `docker`, `macos` |
| Run untagged jobs | Does the runner accept jobs without declared tags? | Enabled for jobs without `tags` |
| Protected | Is the runner restricted to protected branches/tags? | Runner only serves protected release workloads |
| Paused/online | Is the runner currently ready to accept jobs? | Runner is active and connected to GitLab |

For example, a runner belongs to the `payments` group, has tags `docker` and `linux`, and uses the Docker executor. A job must declare the matching tags:

```yaml
unit_tests:
  stage: test
  tags:
    - docker
    - linux
  image: node:22-alpine
  script:
    - npm ci
    - npm test
```

The runner is only selected if the project falls within the runner's scope, the runner is active, the job's tags are satisfied by the runner, and other protection conditions allow it. Declaring `image` in a job does not change the runner's scope; `image` is only used when the executor supports container environments such as Docker or Kubernetes.

## 7. Creating and Registering a Runner at the Right Level

Exact procedures may vary by GitLab version and organizational policy, but the main steps are typically:

1. **Determine the scope:** decide whether the runner serves the entire instance, a group, or a specific project based on workload and trust boundaries.
2. **Create the runner in GitLab:** open the runner management page at the corresponding level. Configure description, tags, untagged job option, and protected status according to intended use.
3. **Prepare the runner host:** install GitLab Runner on the appropriate server or runtime environment. Install Docker if using the Docker executor; install required tools directly if using the Shell executor.
4. **Register the runner:** use the organization's GitLab URL and the runner authentication token generated for that runner to register the runner manager.
5. **Verify availability:** return to the management page and check that the runner is online, has the right scope and tags, and is enabled for the target project.
6. **Test with a simple job:** create a job that checks the environment, then inspect the logs to confirm the runner picks up and executes the job properly.

Example registering a runner using the Docker executor on GitLab.com:

```sh
gitlab-runner register \
  --url "https://gitlab.com" \
  --token "glrt-REPLACE_WITH_RUNNER_AUTH_TOKEN" \
  --executor "docker" \
  --docker-image "alpine:3.21" \
  --description "payments-group-docker-runner"
```

For GitLab Self-Managed, replace the URL with the internal instance address. The illustrative command assumes GitLab Runner is already installed on the machine and the token is a runner authentication token issued by GitLab. Choose the executor and image according to your actual environment.

Do not place runner authentication tokens in repositories, `.gitlab-ci.yml`, logs, or public documentation. This token allows a runner manager to authenticate with GitLab; protect the token in the runner configuration and restrict who has access to the runner machine. Do not use legacy registration tokens if the instance has moved to runner authentication tokens; GitLab's modern registration workflow uses authentication tokens bound to the runner.

## 8. Managing Runner Usage Permissions

Runner scope is one access control layer, but it must be combined with other settings:

- **Enable/disable runners at the project level:** verify whether a project is permitted to use the corresponding instance runners, group runners, or project runners.
- **Limit assigned projects:** for runners that can be assigned to multiple projects, review the project list and remove projects that no longer need access.
- **Tags:** use tags to route jobs to the appropriate runner type. Avoid reusing generic tags across runners with different trust levels or access privileges.
- **Protected runner:** restrict runners to protected branches/tags when jobs access secrets or release environments. Ensure branches/tags are protected per policy.
- **Run untagged jobs:** enable only if you want the runner to pick up jobs without `tags`; otherwise, require jobs to declare tags explicitly.
- **Permissions and executor:** restrict OS privileges, Docker socket access, internal network access, and volume mounts. A runner should not have higher privileges than needed to execute its jobs.

Runners execute code provided by repositories. For projects accepting changes from untrusted contributors or merge requests, consider a separate runner and do not grant those jobs access to sensitive secrets or internal networks. Having a matching runner scope does not automatically make all code running on that runner trustworthy.

## 9. Practical Selection Scenarios

| Scenario | Scope to consider | Reason |
| --- | --- | --- |
| Many projects across the organization run lint and unit tests with the same standard image | Instance runner | Leverages a shared pool and centralized administration |
| Repositories belonging to one product need the same build toolchain | Group runner | Shared across the group and subgroups, scoped to the unit |
| One project needs a macOS machine to sign applications | Project runner | Specialized hardware environment, no need for broad sharing |
| Deployment job needs access to a system's private network | Project runner or dedicated runner restricted by project | Limits access scope and network permissions |
| A team has multiple projects but wants to isolate runners from other teams | Group runner | Establishes a team-level sharing boundary |

For example, an organization may use a group runner for builds and tests in the `payments` group, while the `payments-production` project uses a dedicated runner for deployment. The deploy job can require a dedicated tag such as `payments-prod` and run only on appropriate protected branches/tags. This keeps routine tasks and release-privileged tasks in separate operational scopes.

## 10. Troubleshooting a Runner Not Picking Up Jobs

When a job is in the `pending` state, check in the following order:

1. Is the project permitted to use a runner in the chosen scope?
2. Is the runner online, active, and not paused?
3. Does the runner have all tags declared by the job? If the job has no tags, does the runner allow untagged jobs?
4. Is the job running on a protected branch/tag as required by the runner?
5. Has the runner reached its concurrency limit or is it busy with other jobs?
6. Is the executor working and able to pull images or access required tools?

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Project cannot see group runner | Runner is not attached to an ancestor group or project is outside that group/subgroup | Check the owning group of the runner and the project's location |
| Project cannot use instance runner | Instance runners are disabled or restricted to other projects/groups | Ask an administrator to check instance runner policy |
| Project runner does not pick up job | Runner is not assigned to the project, is paused/offline, or tags do not match | Check assignment, status, and tags |
| Job stays `pending` even though runner is online | Job requests tags the runner lacks, untagged jobs are disabled, or runner is protected | Compare tags, untagged job configuration, and protected status |
| Job runs on an unintended runner | Shared tags are too broad or multiple runners match the criteria | Use more specific tags and review scope/assignment |
| Shared runner is overloaded | Multiple projects compete for capacity or concurrency is low | Increase capacity appropriately, split pools by group or workload |

After changing scope or assignment, rerun a test job and verify the actual runner used in the job log. Do not rely solely on the runner appearing in the list; the runner must satisfy all routing and protection conditions to pick up the job.

## Completion Checklist

- [ ] Can distinguish instance runners, group runners, and project runners.
- [ ] Can identify which projects fall within each runner type's scope.
- [ ] Can select a scope based on sharing level, isolation, and environment requirements.
- [ ] Can distinguish scope from executor, tags, run untagged, and protected settings.
- [ ] Know the workflow to create, register, and verify a runner at the appropriate level.
- [ ] Protect runner authentication tokens and restrict execution permissions.
- [ ] Know how to check scope, status, tags, protected settings, and concurrency when a job is pending.

When runners are selected and managed at the right scope, teams can reuse CI/CD infrastructure in a controlled manner while limiting execution privileges to match each project's trust level and needs.
