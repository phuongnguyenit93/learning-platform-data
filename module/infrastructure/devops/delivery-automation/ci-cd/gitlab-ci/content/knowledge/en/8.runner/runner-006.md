# Protected Runners and Execution Boundaries for Source Code

This lesson belongs to the **Runner** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module guides learners in designing GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely.

GitLab Runner executes the commands declared in a job. Because pipelines can run code contributed by multiple people, teams need to control which source code is allowed to run on runners that have access to internal networks, deployment resources, or sensitive credentials. **Protected runner** is a mechanism that restricts a runner to only picking up jobs from protected refs according to GitLab policies. This mechanism helps establish a boundary between trusted pipelines and pipelines coming from untrusted branches or sources.

## 1. Why Are Protected Runners Needed?

Imagine a project with two types of work:

- Test jobs running on code from feature branches or merge requests. The code may come from multiple contributors and should be treated as untrusted input until reviewed.
- Production release jobs needing access to internal registries, production clusters, or deployment credentials. Only approved code merged into a protected ref should be allowed to perform this work.

If both types of jobs can use the same privileged runner, an unreviewed change could modify `.gitlab-ci.yml` or scripts to attempt reading CI/CD variables, calling internal services, or impacting resources accessible to the runner. Even when the pipeline author has no malicious intent, test code from dependencies or build scripts can still be exploited.

A protected runner limits the set of jobs permitted to run on that runner. Teams can dedicate this runner to protected refs while jobs from regular branches use runners with lower privilege scopes.

## 2. What Does a Protected Runner Control?

When the **Protected** option is enabled on a runner, GitLab restricts that runner to jobs running on a protected branch or protected tag according to the rules of the GitLab version in use. A job from an unprotected feature branch will not become eligible for a protected runner merely because `.gitlab-ci.yml` declares the runner's tags.

A protected runner controls whether a job is eligible to be assigned to the runner. It does not inspect script contents for safety, does not perform code review, does not replace branch/tag protection permissions, and does not automatically restrict every permission a job holds once executed.

| Mechanism | Question answered | Role |
| --- | --- | --- |
| Protected branch | Who can push or merge into the branch? | Controls how critical refs are modified. |
| Protected tag | Who can create tags matching a protected pattern? | Controls tag-based release refs. |
| Protected runner | Jobs from which refs are allowed to use the runner? | Restricts where pipeline code is executed. |
| Protected CI/CD variable | Jobs on which refs receive the protected variable? | Restricts secret delivery to pipelines. |
| Protected environment | Who is allowed to deploy to the environment? | Controls release permissions to sensitive environments. |

These mechanisms complement one another. For example, a protected runner limits where a job can run, while a protected environment limits who has permission to deploy to production. No single mechanism should be treated as the entire CI/CD security policy.

## 3. Trust Boundaries of Source Code

When designing pipelines, classify code sources by trust level and the permissions jobs require:

| Code source or event | Typical trust level | Runner and permission layout |
| --- | --- | --- |
| Push to an unprotected feature branch | Not yet fully reviewed | Use standard runners with limited permissions and no production secrets. |
| Merge request from a fork | External input to the project | Use isolated runners; deny access to secrets or sensitive internal networks. |
| Merge request within the same project | Depends on contributors and review policy | Handle cautiously by default; grant protected resources only when protection rules and GitLab permissions are met. |
| Push to a protected branch | Controlled by branch policies and member permissions | Can be eligible for protected runners and protected variables. |
| Push of a protected release tag | Controlled by tag policies | Can use release runners if the tag and tag creation permissions meet policy. |

Code from forks should be treated as untrusted because the author controls commit contents and pipeline configuration inside the fork. If a project member explicitly runs a fork merge request pipeline in the context of the target project, the pipeline may use the target project's resources and configuration differently from a pipeline running in the fork. Only do this after reviewing the code and clearly understanding the runner permissions, variables, and environments the pipeline will receive.

GitLab has specific rules for accessing protected resources in merge request pipelines; these rules depend on version and configuration, such as the relationship between source and target projects, protection status of both branches, and permissions of the user running the pipeline. Do not assume all merge request pipelines can or cannot use protected runners. Check the documentation for your exact GitLab version and test with a sample project before enabling this access.

## 4. Distinguishing Runner Scope, Tags, and the Protected Attribute

A runner can be registered at the instance, group, or project scope:

- **Instance runner** can be used by multiple projects per instance configuration. This is a broad scope, so tags, permissions, and executors must be carefully controlled.
- **Group runner** is shared within a group and its permitted projects.
- **Project runner** is tied to a specific project, suitable when jobs need that project's dedicated environment or permissions.

Runner tags select a runner suitable for a job. If a job declares multiple tags, the runner must have all matching tags to pick up the job. Tags like `linux`, `docker`, or `production-deploy` describe capabilities or job categories; tags themselves are not a security boundary. A job does not become trusted simply because a YAML author sets a tag named `protected`.

The **Protected** attribute is what actually restricts a runner to protected refs. For a release runner to be selected properly, all three elements must work together:

1. The runner has the right scope, has Protected enabled, and carries tags dedicated to release work.
2. The job declares tags matching the runner.
3. The pipeline runs on a protected branch or protected tag satisfying GitLab's policy.

If the runner allows jobs without tags (*Run untagged jobs*), consider disabling this option on privileged runners. Otherwise, untagged jobs could be scheduled onto the runner when other conditions match, reducing clarity in workload routing.

## 5. Configuring a Protected Runner in GitLab

General configuration workflow:

1. Choose an appropriate runner scope. Use a project runner if the runner serves only one project; use group or instance runners when governed sharing is needed.
2. Register the runner and select an executor matching isolation requirements. Avoid host administrator privileges or sensitive mounts unless required by the job.
3. Attach clear tags, such as `linux-ci` for test runners and `linux-prod`, `production-deploy` for release runners.
4. In the runner management section of the project/group/instance, edit the runner and enable **Protected**.
5. For privileged runners, consider disabling **Run untagged jobs** so every job targeting the runner must declare explicit tags.
6. Protect release branches and tags. Grant push, merge, or protected tag creation rights only to necessary roles.
7. Ensure sensitive CI/CD variables are marked **Protected** and scoped only as broadly as needed.
8. Test one job on a feature branch and one job on a protected branch/tag to confirm the runner is selected strictly per policy.

Menu names and locations may vary by GitLab version and runner management scope. Look for **Settings → CI/CD → Runners** in the project or corresponding admin page, then check the runner's Protected attribute.

## 6. Example: Allowing Release Jobs Only on Protected Refs

Suppose a project has a release runner with tags `linux-prod` and `production-deploy`, with Protected enabled. Standard test runners use a separate tag `linux-ci`. The default branch `main` and release tags matching `v*` are protected. The job below appears only for pushes to the default branch or pushes of protected release tags:

```yaml
stages:
  - test
  - deploy

unit_tests:
  stage: test
  tags:
    - linux-ci
  script:
    - npm ci
    - npm test

deploy_production:
  stage: deploy
  tags:
    - linux-prod
    - production-deploy
  environment:
    name: production
  resource_group: production
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
    - if: '$CI_COMMIT_REF_PROTECTED == "true" && $CI_COMMIT_TAG'
      when: manual
    - when: never
  script:
    - ./scripts/deploy-production.sh
```

In this example:

- `unit_tests` uses the test runner with tag `linux-ci`, isolated from the release runner.
- `deploy_production` requires both `linux-prod` and `production-deploy` tags. A runner must have both tags to pick up the job.
- `CI_COMMIT_REF_PROTECTED` lets the rule check whether the current ref is marked protected by GitLab. This condition is a job-filtering layer in the pipeline; it does not replace the Protected attribute on the runner.
- `when: manual` creates a release confirmation step. Permission to trigger the job should be further controlled with a protected `production` environment.
- `resource_group: production` prevents concurrent deployment jobs against the same environment.

The example assumes the default branch and release tags are already protected in GitLab. If using tags, configure specific protected tag patterns and restrict who can create those tags. A tag named like `v1.2.3` that is not protected does not satisfy this boundary.

## 7. Verifying Runner Behavior Across Pipeline Sources

After configuration, test the following cases and observe whether the job is picked up by the runner:

| Test case | Expected result with protected runner |
| --- | --- |
| Push to an unprotected feature branch, job has release runner tags | Runner does not pick up the job because the ref is unprotected. The job may stay pending or be picked up by another runner if configured. |
| Push to a protected branch, job has all tags | Runner is eligible to pick up the job if scope and other conditions match. |
| Push of a protected release tag, job has all tags | Runner is eligible to pick up the job per protected tag policy. |
| Push of an unprotected tag, job has release tags | Runner does not pick up the job because the ref is unprotected. |
| Untagged job while privileged runner disables Run untagged jobs | Job is not picked up by that runner. |
| Merge request from a fork | Does not receive protected runners by default; verify pipeline context, GitLab version, and protected resource rules. |

If a job stays pending, check in order: job tags, runner tags, online/paused status, runner scope, untagged job option, ref protected status, and concurrency limits. Do not remove the Protected attribute just to unblock a pending job; fix the rules or choose a runner with privileges matching the code source.

## 8. Security Limitations to Understand Clearly

**A protected runner is not a sandbox.** Once a runner picks up a job, code in the job can still use the permissions of the executor and the account granted to it. If the runner uses privileged Docker, mounts the Docker socket, or mounts host directories, jobs can gain broader impact than intended. Minimize executor privileges, isolate privileged runners, and avoid sharing hosts with untrusted workloads.

**Tags are not an authorization mechanism.** Authors can edit `.gitlab-ci.yml` to add tags to a job. Whether a job is picked up by a runner must rely on the Protected attribute, scope, and protected refs—not on tag names.

**Protected branches require proper policies.** If too many people can push directly to a protected branch, the trust boundary narrows. Use merge requests, mandatory reviews, status checks, and strict push/merge permissions to control changes entering critical refs.

**Protected variables must be configured separately.** Enabling Protected on a runner does not automatically mark all CI/CD variables as protected. Deployment secrets must be marked Protected, scoped to environments where appropriate, kept out of logs, and excluded from artifacts.

**Protected environments control deployment permissions.** If production requires approval, configure a protected environment and the list of users allowed to deploy. `when: manual` provides a button, but by itself does not fully determine who is authorized to click it.

**Shared runners must be governed as shared infrastructure.** For instance/group runners, consider which projects are allowed to use them, which tags are assigned, whether the executor shares filesystems or credentials, and how the runner is updated. For sensitive jobs, ephemeral runners or isolated project runners are generally easier to bound.

## 9. Self-Check Scenarios

**Scenario 1:** A job on branch `feature/search` declares tags `linux` and `production-deploy`. A runner has both tags, but Protected is enabled. Why does the runner not pick up the job?

**Answer:** The feature branch is not protected, so the job is ineligible for the protected runner. Tags only select runners by capability; they do not bypass the protected ref requirement.

**Scenario 2:** A job on branch `main` declares tag `production-deploy`, while the runner has two tags `linux` and `production-deploy`. Will the job be picked up by the runner?

**Answer:** Not if the job is missing the `linux` tag, because the job must match all tags required by the runner. Besides tags, the runner must also be online, in the right scope, and permitted to run on the protected ref.

**Scenario 3:** A team enables Protected on the release runner but leaves the CI/CD variable `PROD_TOKEN` unprotected. Is the policy complete?

**Answer:** No. Runners and variables are separate mechanisms. Secrets must be marked Protected, scoped narrowly, and kept away from untrusted jobs that might read or exfiltrate those values.

**Scenario 4:** A merge request from a fork needs to run integration tests. Should that job run on the production runner just because it needs cluster access?

**Answer:** Not by default. Use an isolated test environment with least privilege. If considering running the pipeline in the target project, review the code first and verify the exact rules for protected resource access and the permissions the pipeline will receive.

**Scenario 5:** A release job has `when: manual` and runs on a protected runner. Who is permitted to click the deploy production button?

**Answer:** A protected environment must be configured to restrict who is allowed to deploy. A protected runner controls which runner picks up the job; it does not replace environment approval permissions.

## Conclusion

A protected runner restricts job execution on a runner based on branch or tag protection status. To establish a trusted code boundary, combine runner scope, tags, the Protected attribute, protected branches/tags, protected variables, and protected environments. Code from feature branches or forks should run in isolated environments with least privilege. Even a protected runner is not a sandbox, so executors, credentials, and resource access permissions must be restricted and audited regularly.
