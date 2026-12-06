# Version, Feature Tier, and Access Permissions to Verify Before Adoption

A GitLab CI/CD pipeline executes within a specific environment: the GitLab version, subscription tier, instance configuration, member roles, and GitLab Runner. As a result, the same `.gitlab-ci.yml` file may run in one project yet lack a feature or permission in another.

In module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, learners design pipelines from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Before applying those configurations, it is necessary to identify the active environment, verify features against the GitLab tier, check the Runner version, and confirm who has permission to configure or release.

## 1. Identify the Environment and GitLab Version

First, identify which service the project is running on. Three common models have different governance approaches:

| Model | Characteristics to Verify |
| --- | --- |
| GitLab.com | GitLab manages servers and update schedules. Subscription tier, usage quotas, and hosted runners depend on the organization's namespace and configuration. Projects can also use self-managed runners. |
| GitLab Self-Managed | The organization operates the instance itself, chooses upgrade timing, and manages infrastructure. Check server version, active license, administrator settings, and internal runner capacity. |
| GitLab Dedicated | GitLab manages dedicated single-tenant infrastructure for the customer. Version rollout schedules may differ from public release schedules, so confirm the actual instance version. |

Record the instance URL, deployment model, project namespace, and active subscription tier. Do not infer the subscription tier from a project name or from whether a button appears in the UI.

GitLab uses `major.minor.patch` versioning. For example, in version `18.3.2`, `18` is major, `3` is minor, and `2` is patch. Minor releases typically add backward-compatible features; patch releases typically fix bugs; major releases may contain breaking changes. Under the current release policy, GitLab ships minor releases monthly, patch releases twice a month, and major releases on an annual cycle. This schedule is subject to change, so check the policy and release notes when planning.

To determine the running version:

- On GitLab Self-Managed, open Help > Help or navigate to `/help` on the instance host if that page is enabled.
- On GitLab.com, check GitLab service information and release notes because platform updates are managed by GitLab.
- When planning to use new syntax or features, consult the release notes for the installed version and the feature's documentation page. Do not copy examples from the latest version's documentation and assume an older instance supports them.

If the project uses Self-Managed, upgrades must follow a GitLab-supported upgrade path. Some upgrades require passing through intermediate stop versions, backing up data, or performing specific preparation steps. Schedule maintenance windows and verify compatibility before changing a server actively serving pipelines.

References: [GitLab release and maintenance policy](https://docs.gitlab.com/policy/maintenance/), [GitLab release notes](https://docs.gitlab.com/releases/), [Plan your upgrade path](https://docs.gitlab.com/update/upgrade_paths/).

## 2. Check GitLab Runner and Job Execution Capability

GitLab stores pipeline configuration and orchestrates jobs; GitLab Runner picks up jobs and executes them on a configured machine or environment. A valid pipeline can still stay in a `pending` state if no eligible runner is available.

There are two main runner groups:

- **GitLab-hosted runners** operated by GitLab, typically used with GitLab.com. Users have minimal runner host maintenance, but must verify machine types, operating systems, quotas, and provided limits.
- **Self-managed runners** installed and managed by the organization. The operations team is responsible for hosts, executors, resources, networking, certificates, updates, and security.

For self-managed runners, compare the runner version against the GitLab version. GitLab recommends keeping the same `major.minor` pair as the instance and installing the latest patch releases. Older runners may still connect, yet new features might not work; outdated runners may also lack security patches. If using self-managed runners for projects on GitLab.com, update runners regularly because GitLab.com is updated continuously.

The version on a runner host can be checked with:

`gitlab-runner --version`

Before running a pipeline, inspect the following attributes in the runner management page or runner configuration:

| Attribute | Question to Answer |
| --- | --- |
| Status | Is the runner online, paused, or disabled? |
| Scope | Is the runner assigned to an instance, group, or project? Is the current project permitted to use it? |
| Tags | Does the job declare tags? Does the runner have every tag required by the job? |
| Executor type | Shell, Docker, Kubernetes, or another executor? Does the executor support the OS and packaging approach the job needs? |
| Protected | Is the runner marked protected? If so, does the ref running the pipeline satisfy protection conditions? |
| Job pickup capability | Does the runner allow untagged jobs, and does it have remaining concurrency and resources to run the job? |

Job tags must match runner tags. If a job requires the `linux-docker` tag while the runner only has `windows-shell`, GitLab cannot assign the job to that runner. Likewise, a runner that is paused, outside the project scope, or not permitted to run pipelines from the current ref cannot execute the job.

Do not check only online status. Confirm the runner has the right executor, image access, build tools, registry permissions, network reachability to dependent services, and needed storage space. For deployment jobs, verify whether the runner resides in an infrastructure zone allowed to reach the target environment.

References: [GitLab Runner](https://docs.gitlab.com/runner/), [GitLab Runner versions](https://docs.gitlab.com/runner/#gitlab-runner-versions), [Registering runners](https://docs.gitlab.com/runner/register/).

## 3. Match Features Against GitLab Tiers

GitLab offers Free, Premium, and Ultimate tiers. Availability of a feature is determined per feature, deployment offering, and sometimes by add-on or experimental status. Do not conclude that every CI/CD capability is included in every tier, or that a feature listed in documentation is automatically enabled on your project's instance.

On GitLab documentation pages, locate the feature availability section. This section typically indicates:

- **Tier:** which tiers can use the feature.
- **Offering:** whether the feature is available on GitLab.com, Self-Managed, or GitLab Dedicated.
- **Add-on:** whether purchasing or assigning an additional add-on is required.
- **Status:** whether the feature is stable, experimental, or in another state.
- **History:** the version when the feature was introduced or its availability changed.

Several examples directly relevant to pipelines:

| Requirement | Tiers Documented Currently | What to Verify |
| --- | --- | --- |
| Regular pipelines and merge request pipelines | Free, Premium, Ultimate | Configure `rules` or `workflow: rules`, pipeline execution permissions, and matching runners. |
| Merged results pipelines | Premium, Ultimate | A Maintainer or Owner must enable the feature in merge request settings; YAML must also be configured for merge request pipelines. |
| Protected environments | Premium, Ultimate | Check environment configuration permissions and the list of users or roles allowed to deploy. |
| Environment scope for group-level CI/CD variables | Premium, Ultimate | Verify the group's tier and group variable management permissions. |

The table above is an illustrative example of how to read availability details, not an exhaustive list of all features. GitLab may change tier requirements or conditions for individual features. Before incorporating a feature into a design, open the official documentation page for that feature and re-verify Tier, Offering, Add-on, Status, and version history.

Also distinguish **being entitled to a feature** from **the feature being configured to work**. A feature included in the tier may still be unusable if an administrator disabled CI/CD at the instance or project level, no runner is provisioned, usage limits have been reached, or group/project settings do not meet prerequisites.

References: [Merge request pipelines](https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/), [Merged results pipelines](https://docs.gitlab.com/ci/pipelines/merged_results_pipelines/), [Protected environments](https://docs.gitlab.com/ci/environments/protected_environments/), [CI/CD variables](https://docs.gitlab.com/ci/variables/).

## 4. Verify Member Permissions

GitLab assigns permissions based on member roles at the group and project levels. Roles determine whether a user can read source code, push commits, run pipelines, modify configuration, manage runners, or release to protected environments.

Common roles:

| Role | CI/CD-Related Capabilities |
| --- | --- |
| Guest | Primarily views and discusses accessible items. Cannot push source code. Pipeline visibility depends on project visibility settings. |
| Reporter | Can read source code and view reports as permitted, but cannot push code or manage protected branches. |
| Developer | Can push to unprotected branches, create merge requests, and run pipelines. Normally cannot change project administrative settings. |
| Maintainer | Manages many project operational settings, branches, and merge requests; can perform certain CI/CD operations requiring Maintainer, such as enabling merged results pipelines or configuring protected environments. |
| Owner | Holds the highest administrative permissions at the project or group scope. Several sensitive CI/CD permissions—such as managing project variables, project runners, and CI/CD settings—are assigned to Owner in the current permissions table. |

In addition to the roles above, GitLab may provide Minimal Access, Planner, Security Manager, and custom roles. Planner and Security Manager are specialized roles and do not inherit all permissions along the Guest, Reporter, Developer, Maintainer hierarchy. Therefore, do not infer a role's permissions solely from its name or position in a list.

Effective permissions can also be inherited from a parent group. For example, a member with Maintainer in a parent group and Developer in a child project retains the higher permissions inherited from the group. When checking whether someone can perform a specific action, inspect the Members page at both group and project levels and cross-reference the permissions table for that exact action.

Several distinctions deserve special attention:

- **Running pipelines and administering pipelines are two separate permissions.** A Developer can run pipelines without by default having permission to change all CI/CD settings.
- **Editing `.gitlab-ci.yml` does not equal permission to edit secret variables or runners.** Someone may create jobs in the repository while not being allowed to manage variables, runners, or protected environments.
- **Management permissions depend on scope.** Project-level permissions do not automatically allow managing group-level runners or variables; group permissions can inherit down into projects.
- **Certain actions have specific requirements.** For example, enabling merged results pipelines requires Maintainer or Owner; protecting or unprotecting an environment requires at least Maintainer; the current CI/CD permissions table lists managing project runners, project CI/CD variables, and CI/CD settings under Owner.

When designing workflows, separately identify who authors configurations, who manages runners and secrets, who reviews merge requests, who is allowed to deploy, and who administers the instance. Do not grant Owner to all members just so a pipeline can run; assign appropriate roles or have an authorized person perform the required configuration.

Reference: [GitLab roles and permissions](https://docs.gitlab.com/user/permissions/).

## 5. Check Secrets, Branches, and Deployment Environments

Pipelines often require tokens, passwords, registry access keys, or environment connection strings. Such data must be managed using CI/CD variables or an appropriate secrets mechanism—never written directly into the repository, images, or logs.

Before using a variable in a job, confirm:

- The variable is created in the right scope: project, group, or instance.
- The user creating and updating the variable has the corresponding permission.
- Sensitive values have appropriate protection options configured, such as Masked, Hidden, or Protected, if supported by the version and variable type.
- The variable has an environment scope matching the job's environment.
- Jobs only receive the variable when pipelines run from permitted refs and pipeline sources. In particular, check protected variable conditions for branches, tags, and merge requests.
- Script logs do not print variables or secret contents to output.

For production environments, consider using protected environments to restrict who can deploy. The Allowed to deploy list defines which users or roles can deploy; having permission to run a pipeline does not automatically grant permission to release to production. Check protected branches, protected tags, deployment permissions, and runners allowed to run deployment jobs.

Runners are also a security boundary. Jobs can execute code provided by merge requests or untrusted branches. Do not use runners that have access to production, the Docker socket, secrets, or sensitive infrastructure to run untrusted code. Separate runners by trust level and supply only the variables required by each job.

References: [CI/CD variables](https://docs.gitlab.com/ci/variables/), [Protected environments](https://docs.gitlab.com/ci/environments/protected_environments/), [GitLab Runner security](https://docs.gitlab.com/runner/security/).

## 6. Preflight Checklist Before Adoption

The following checklist can be used during project preparation or before modifying an existing pipeline:

- [ ] Record the URL, deployment model, and namespace/group containing the project.
- [ ] Confirm the Free, Premium, or Ultimate tier and active subscription/license.
- [ ] Record the GitLab version in `major.minor.patch` format; check release notes if using new syntax or features.
- [ ] For Self-Managed, confirm the upgrade path, instance CI/CD settings, and who holds administrative permissions.
- [ ] Cross-check every required feature against Tier, Offering, Add-on, Status, and version history in GitLab documentation.
- [ ] Confirm the Runner version; prefer matching `major.minor` with GitLab and installing the latest patch.
- [ ] Verify runner online status, scope, tags, executor, protected status, concurrency, and resources.
- [ ] Confirm that YAML authors have permission to push or open merge requests and run pipelines.
- [ ] Confirm that individuals configuring variables, runners, protected branches, and environments hold the right permissions.
- [ ] Confirm that secrets are absent from source code and logs; variables are supplied only to appropriate pipelines and environments.
- [ ] Test on non-production branches and environments, inspecting pipelines, artifacts, cache, and logs before enabling real releases.

If an item is unconfirmed, record the responsible person or team and its impact. For example: lacking Owner permission to configure project variables is an administrative dependency; lacking a runner with matching tags is an infrastructure dependency; lacking the tier for protected environments is a subscription limit. Clarify these dependencies before making them mandatory conditions in the pipeline.

## 7. Example: Team Wants to Test Merge Requests and Protect Production

A team using GitLab.com Free wants every merge request to run tests, verify integration results against the target branch, and allow only authorized users to release to production.

| Requirement | Preflight Result |
| --- | --- |
| Run merge request pipelines | Current documentation supports Free, Premium, and Ultimate. Configure job or workflow rules to match `merge_request_event`; triggering users need Developer, Maintainer, or Owner on the source project. |
| Run merged results pipelines | Requires Premium or Ultimate. A Maintainer or Owner must enable the feature in merge request settings, and the pipeline must be configured accordingly. |
| Protect production with a protected environment | Requires Premium or Ultimate. Maintainer or higher can protect an environment; the Allowed to deploy list restricts who can deploy. |
| Use environment scopes for group-level CI/CD variables | Requires Premium or Ultimate. Requires a user with group variable management permission to configure. |

The check shows that the team can start with merge request pipelines on their current tier, while two advanced controls—merged results pipelines and protected environments—must be verified against Premium or Ultimate tiers. The team must also identify who has permission to enable those features and manage group-level variables before incorporating them into the release workflow.

This example shows that a CI/CD requirement should be broken down into three questions: is the feature included in the active tier, do the current version and configuration support it, and do the implementers have sufficient permissions? Only when all three answers are clear can the team predict that the pipeline will work properly in the target environment.

## 8. References

- [GitLab release and maintenance policy](https://docs.gitlab.com/policy/maintenance/) — versioning scheme, release schedule, and maintenance.
- [GitLab Runner](https://docs.gitlab.com/runner/) — roles, runner types, and version compatibility.
- [GitLab roles and permissions](https://docs.gitlab.com/user/permissions/) — group/project roles and permissions, including CI/CD permissions.
- [Merge request pipelines](https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/) — conditions and permissions for running merge request pipelines.
- [Merged results pipelines](https://docs.gitlab.com/ci/pipelines/merged_results_pipelines/) — tier and permissions to enable merged results pipelines.
- [Protected environments](https://docs.gitlab.com/ci/environments/protected_environments/) — tier, configuration permissions, and deployment restrictions.
- [CI/CD variables](https://docs.gitlab.com/ci/variables/) — scopes, environment scopes, and variable management.
- [CI/CD settings for GitLab Self-Managed](https://docs.gitlab.com/administration/settings/continuous_integration/) — instance-level CI/CD settings.
- [Product availability details](https://docs.gitlab.com/development/documentation/styleguide/availability_details/) — how to read tier, offering, add-on, and feature status details in GitLab documentation.
