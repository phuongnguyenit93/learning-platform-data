# Protected environments and role-based approval steps

A pipeline can automatically test and deploy an application, but the production environment usually needs controls over who is allowed to release and who must review before changes take effect. GitLab provides **Protected environments** to restrict who has permission to deploy to an environment, along with **Deployment approvals** to require one or more approvers before the deployment job can run.

This lesson belongs to the **Deployment Environments** chapter of the **Hands-on GitLab CI/CD Pipeline Design with .gitlab-ci.yml** module. Learners will create a deployment job bound to an environment, protect the environment with permission lists, configure approval rules by user/group/role, understand how GitLab handles self-approval, and perform the step to run the job once sufficient approvals are met. Protected environments and Deployment approvals are currently available in GitLab Premium and Ultimate.

## 1. What problem do Protected environments solve?

A GitLab environment represents a place where an application is deployed, for example:

- `development`: development environment.
- `staging`: pre-release testing environment.
- `production`: environment serving real users.
- `review/<branch-slug>`: temporary review environment for a branch or merge request.

Without permission restrictions, many team members can trigger jobs deploying to the same environment. For production, this can introduce risks such as untested deployments, off-schedule changes, or deploying the wrong artifact.

Protected environments let you define who is allowed to deploy to a specific environment. Only granted users, groups, or roles can execute deployments into a protected environment. GitLab administrators can access all environments, including protected environments.

Protected environments are a permission control layer on the deployment target. They differ from protected branches:

| Mechanism | What does it protect? | Question answered |
|---|---|---|
| Protected branch/tag | Branches or tags in the repository | Who is allowed to push, merge, or create release refs? |
| Protected environment | Deployment target | Who is allowed to deploy to staging/production? |
| Deployment approval | Pre-deployment approval process | Who must consent before the deployment can run? |
| `when: manual` | Action to start a job | Who can click to run the job given existing job/runner permissions? |

These mechanisms can work together. For example, a protected branch restricts who can change code on `main`; a protected environment restricts who can deploy to production; approval rules require both the Security and Release teams to approve.

## 2. Requirements and required permissions

Protected environments and Deployment approvals are supported on GitLab Premium and Ultimate, including GitLab.com, Self-Managed, and Dedicated. The project must have CI/CD enabled; if CI/CD is disabled, Protected environments are unavailable in the UI and the API may return `403 Forbidden`.

Key permissions:

- To protect or unprotect an environment, at least the Maintainer role is required.
- To update protected environment attributes such as URL, tier, or description, the user must also be in the `Allowed to deploy` list.
- Current Deployment approvals documentation requires Maintainer or Owner permissions to update environments.
- To add multiple approval rules, GitLab documentation requires the Developer role in the project; Maintainers and Owners also have this permission.
- GitLab administrators can use any environment, including protected environments.

On GitLab Free, protected branches, manual jobs, and review workflows can be used to reduce risk, but they are not equivalent to Protected environments and Deployment approvals. Check your instance's GitLab tier and version before designing workflows that depend on approval rules.

## 3. Creating a deployment job bound to an environment

GitLab can only protect an environment that has been declared in CI/CD configuration and created in the project. The deployment job must declare `environment.name` matching the name of the environment to be protected.

Example:

```yaml
stages:
  - verify
  - deploy

verify_release:
  stage: verify
  image: alpine:3.21
  script:
    - echo "Release checks passed"

deploy_production:
  stage: deploy
  image: alpine:3.21
  script:
    - ./scripts/deploy.sh production
  environment:
    name: production
    url: https://app.example.com
  resource_group: production
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

In the example:

- `environment.name: production` binds the job to the environment named `production`.
- `environment.url` provides a link to the application after deployment.
- `resource_group: production` serializes jobs using the same resource group, preventing two deployments from running concurrently.
- `rules` restricts which pipelines include the job in the graph; it does not replace Protected environment permissions.

A job does not need to declare `when: manual` for GitLab to enforce Deployment approvals. When an environment is protected and has approval rules, deployment jobs targeting that environment are blocked until sufficient approvals are obtained. Once approvals are met, GitLab still requires an authorized deployer to manually perform the **Run job** action. This is a separate step in the approval workflow.

If the job already declares `when: manual`, users will also have the job's configured manual condition. Distinguish this job execution condition from the protected environment's approval rules.

## 4. Protecting an environment in the GitLab UI

After a project has a deployment job that creates the environment, an authorized user can protect the environment:

1. Open the project in GitLab.
2. Select **Settings → CI/CD**.
3. Expand the **Protected environments** section.
4. Select **Protect an environment**.
5. Choose the environment to protect, such as `production`.
6. Under **Allowed to deploy**, select the roles, users, or groups permitted to deploy.
7. Under **Approvers**, select the roles, users, or groups permitted to approve.
8. Under **Approval rules**, set the required number of approvals for each rule.
9. Select **Protect** to save the configuration.

If the environment does not appear in the list yet, verify that the job declares the right `environment.name` and that a pipeline has created that environment. The environment name in the job must match the protected environment; if the job deploys to a different name, the `production` environment rules will not apply to that other name.

## 5. Allowed to deploy: who is permitted to deploy?

`Allowed to deploy` defines who is permitted to perform deployments to the environment. GitLab allows choosing roles, specific users, or groups invited to the project.

| Option | Permission scope |
|---|---|
| Maintainers | All project members with the Maintainer role |
| Developers + Maintainers | Members with the Developer or Maintainer role |
| Specific User | Users with the Developer, Maintainer, or Owner role in the project |
| Group invited to the project | Group members granted access according to group sharing settings |
| Reporter Group | Can grant deployment-only access without granting branch push/merge permissions |

Selected groups must be invited to the project. A group invited with the Reporter role can appear in the list to grant dedicated deployment access. This is useful when operations teams need to deploy to production without needing permission to modify source code or merge into the deployed branch.

By default, group permissions apply only to direct members of the group. To include members from inherited groups as well, enable the **Enable group inheritance** option when configuring or use the API with the corresponding inheritance setting.

Deploy permission does not imply permission to edit protection settings. Maintainers can update the Allowed to deploy list and approval rules; users with deploy permission are only allowed to execute deployments according to the configured administration rules.

## 6. Approvers and Approval rules

`Approvers` defines who can approve deployments. Roles, users, or groups can be selected. Approver groups must be invited to the project; specific users need the Developer, Maintainer, or Owner role to appear in the list. Group permissions default to direct members unless group inheritance is enabled.

An approval rule defines:

- The entity allowed to approve: user, group, or role.
- The number of approvals required from that entity.
- The condition for the deployment to be allowed to proceed.

If an environment has multiple approval rules, every rule must reach its required number of approvals before the deployment is unlocked. For example:

| Approval rule | Selected user/group | Required approvals |
|---|---|---:|
| Security review | Security group | 1 |
| Release review | Release Managers group | 1 |
| Product acceptance | QA Leads group | 1 |

With this example, each production deployment requires one approval from Security, one approval from Release Managers, and one approval from QA Leads. These are concurrent requirements, not merely any single person across the three groups agreeing.

When configuring, ensure the required number of approvals does not exceed the number of eligible members in the rule and that enough users have deploy permissions. GitLab documentation recommends that the required number of approvals be fewer than the number of users allowed to deploy. Account for members taking leave or leaving the team so deployments do not get stuck due to a lack of approvers.

One person can provide only one approval per deployment, even if that person belongs to multiple approver groups. If the same person is in both the Security and Release Managers groups, their approval does not count as two separate approvals. Design approver groups with enough distinct members to meet the desired total approvals.

## 7. Preventing the pipeline triggerer from self-approving

By default, the person who triggers a deployment pipeline cannot self-approve the deployment job of that same pipeline. This mechanism supports separation of duties: the person proposing the deployment does not complete the approval step themselves.

If your organization's workflow permits self-approval, GitLab provides an option:

1. Open **Settings → CI/CD**.
2. Expand **Protected environments**.
3. Select **Approval options**.
4. Enable **Allow pipeline triggerer to approve deployment**.

Enable this option only when internal control policies allow it. For production, keep the default so someone else reviews and approves. GitLab administrators can approve or reject any deployment.

Distinguish the person who triggers the pipeline from the person who runs the deployment job after sufficient approvals are met. Running the job after approval is the deployment execution step; it does not create an additional approval.

## 8. Approval workflow from pipeline creation to deployment

A deployment to a protected environment with approval rules typically proceeds as follows:

```mermaid
flowchart TD
    A[Pipeline is created] --> B[Deployment job targets production]
    B --> C[GitLab checks Protected environment]
    C --> D[Deployment is blocked awaiting approvals]
    D --> E{All approval rules satisfied?}
    E -- Not yet --> F[Wait for approvers or rejected]
    F --> D
    E -- Satisfied --> G[Authorized user selects Run job]
    G --> H[Runner executes deployment]
    H --> I[Environment is updated]
```

Actual steps:

1. The pipeline creates a deployment job with `environment.name` matching the protected environment.
2. GitLab recognizes the protected environment and applies the approval rules.
3. The deployment is blocked until every rule reaches its required approval count.
4. Approvers open the deployment page, review details, and select **Approve** or **Reject**; they may add an explanatory comment.
5. Once all approvals have been granted, an authorized deployer selects **Run job** to start the deployment.
6. The Runner executes the script; if the job succeeds, GitLab records a new deployment in the environment.

Approving does not automatically start the deployment job. If a deployment is rejected, do not try to rerun the same job with different permissions to bypass the decision; address the rejection reason, create a new deployment following the workflow, and request approval again.

## 9. Approving deployments in the UI and viewing history

Users with approve or deploy permissions can inspect deployments in the UI:

1. Open **Operate → Environments**.
2. Select an environment, such as `production`.
3. Locate the pending deployment and select the deployment's status badge.
4. View the list of eligible approvers, approvals received, and approvals remaining.
5. Inspect who has approved and the approve/reject history.
6. Select **Approve** or **Reject**, optionally adding a comment stating the reason.

A deployment labeled **blocked** is awaiting approvals or related protection conditions. Approval details help operators see which rules are still unmet and who can act on them.

If a user or group who is the sole approver in a rule is permanently deleted, GitLab automatically transfers the rule so Maintainers or higher of the project or group can approve; this transfer is recorded as an audit event. If a group is merely removed or unshared, the rule may still reference the old approver. When staffing or groups change, update approval rules so approval permissions accurately reflect the current organization.

## 10. Combining protected environments with protected branches, secrets, and deploy jobs

Protected environments control the deployment target. For a safe production workflow, combine them with additional mechanisms:

- **Protected branch/tag:** restrict who can modify code and which refs are permitted to release.
- **Approval rules:** require independent teams to review before deployment.
- **Protected CI/CD variables:** provide production credentials only to pipelines running on protected refs.
- **Environment-scoped variables:** restrict variables to the matching environment when appropriate for the project structure.
- **Runner tags:** select runners with the networking and tooling required for production.
- **`resource_group`:** serialize deployments to the same environment.
- **Artifacts/images by commit SHA:** ensure deployments use the exact version that was tested and approved.

Example pipeline:

```yaml
stages:
  - test
  - package
  - deploy

unit_tests:
  stage: test
  image: node:22-alpine
  script:
    - npm ci
    - npm test

package_release:
  stage: package
  image: alpine:3.21
  script:
    - ./scripts/package-release.sh
  artifacts:
    paths:
      - dist/
    expire_in: 1 week

deploy_production:
  stage: deploy
  image: alpine:3.21
  tags:
    - production-deploy
  resource_group: production
  script:
    - ./scripts/deploy.sh production dist/
  environment:
    name: production
    url: https://app.example.com
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

In the example, `rules` includes the deploy job only in pipelines on the default branch. The protected environment still enforces deploy permissions and approval rules when the job targets `production`. Runner tags select a runner capable of deploying, while `resource_group` prevents overlapping deployments.

Do not place passwords, private keys, or deploy tokens inside YAML or artifacts. Store secrets in protected CI/CD variables or an appropriate secret manager; grant them only to the jobs and environments that need them. Approvals do not replace secret controls: the user authorized to run the deployment job still needs properly scoped credentials.

## 11. Managing Protected environments via API

Beyond the UI, GitLab provides a Protected environments API to create, list, and update environment permissions. The API requires CI/CD to be enabled in the project and requires Premium/Ultimate.

A request to create a protected environment looks like:

```bash
curl --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{
    "name": "production",
    "deploy_access_levels": [
      { "access_level": 40 },
      { "group_id": 12345 }
    ],
    "approval_rules": [
      {
        "group_id": 67890,
        "required_approvals": 1
      }
    ]
  }' \
  "https://gitlab.example.com/api/v4/projects/PROJECT_ID/protected_environments"
```

In the example:

- `name` is the name of the environment to protect.
- `deploy_access_levels` contains roles or groups allowed to deploy.
- `access_level: 40` represents Maintainer access.
- `group_id` is the ID of a group invited to the project.
- `approval_rules` contains approver groups and required approval counts.

Common access levels in the Protected environments API are `30` for Developer, `40` for Maintainer, and `60` for Admin. When using the API to update or delete an existing entry, pass the corresponding entry ID; deletion uses `_destroy: true` per the API schema. Do not store personal tokens directly in the repository; pass tokens through secure environment variables and grant only the minimal required API permissions.

## 12. Common issues and troubleshooting

| Symptom | Possible cause | How to check |
|---|---|---|
| Environment not visible in Protected environments | Job has not created the environment or environment name is incorrect | Check `environment.name` and pipeline history |
| User cannot deploy | Not listed in Allowed to deploy or group has not been invited to the project | Check role, user/group membership, and group sharing |
| Approver does not appear in list | User lacks required role or group has not been invited | Check project permissions and invited groups list |
| Inherited group member cannot approve | Group inheritance is not enabled | Check Enable group inheritance |
| Deployment stays blocked after one approval | Another approval rule has not met its required count | Inspect each rule's status and remaining approvals needed |
| One person cannot provide two approvals | GitLab allows only one approval per user per deployment | Assign distinct approvers across groups |
| Pipeline triggerer cannot approve | Self-approval is disabled by default | Check the triggerer and Approval options |
| Job still does not run after sufficient approvals | Approval does not automatically start the deployment job | An authorized user must select Run job |
| Job deploying to another environment still runs | Environment name in job does not match the protected environment | Compare `environment.name` exact spelling |
| API returns `403 Forbidden` | CI/CD is disabled or token/caller lacks permissions | Check project CI/CD setting and API permissions |
| Cannot protect/unprotect environment | Operator does not have Maintainer or Owner role | Check project role |

When troubleshooting, check in order: does the job declare the right environment, is the environment protected, does the user have deploy permission, is the approver eligible, has each approval rule been satisfied, and finally has the job been manually started by an authorized user.

## 13. Lab exercise: protecting production with approval rules

Perform this on a test project or a staging environment before applying it to production.

**Step 1 — Create the deployment job.**

Add the `deploy_production` job to `.gitlab-ci.yml`, declaring `environment.name: production`. Run the pipeline so GitLab creates the environment.

**Step 2 — Protect the environment.**

Open **Settings → CI/CD → Protected environments** and select **Protect an environment**. Choose `production` and set **Allowed to deploy** to the Release Managers group or Maintainers.

**Step 3 — Add approvers.**

Invite the Security and QA groups to the project. Add both groups under **Approvers** and create approval rules requiring one approval from each group.

**Step 4 — Test group permissions.**

Use a direct member and an inherited member of a group to verify permissions. Observe the results before and after enabling group inheritance.

**Step 5 — Create a deployment pipeline.**

Run a pipeline on an allowed branch. Confirm that the deployment job is blocked and displays the approval rules that must be completed.

**Step 6 — Test self-approval.**

Trigger a pipeline using an approver account. Confirm that the account cannot self-approve by default. Test the **Allow pipeline triggerer to approve deployment** option in the sandbox project.

**Step 7 — Approve and run the job.**

Sign in as different approvers, approve each rule, and leave comments. Once enough approvals are met, use an account with deploy permission to select **Run job**. Confirm the deployment finishes.

**Step 8 — Test rejection.**

Create another deployment and reject it from one approver. Observe the blocked/rejected status and record the reason. Then create a new deployment following the corrected workflow.

**Step 9 — Inspect history.**

Open the deployment status badge and check eligible approvers, approval counts, who approved, and the decision history.

Upon completion, learners should be able to explain:

1. How does a protected environment differ from a protected branch in protection scope?
2. How does `Allowed to deploy` differ from `Approvers`?
3. Why must the deployment job declare the exact `environment.name`?
4. How does GitLab evaluate multiple approval rules?
5. Why can the same person not provide two approvals for the same deployment?
6. Why can the pipeline triggerer not self-approve by default?
7. After sufficient approvals are met, why is the **Run job** action still required?
8. Why do approvals not replace protected variables, runner restrictions, and branch protection?

## 14. Design principles

Clearly define the production environment, groups allowed to deploy, and groups authorized to approve. Keep approver lists large enough so deployments are not stuck when members are absent. When using multiple approval rules, choose groups with sufficiently independent members and set required approval counts appropriate for the number of people who can actually approve.

Use protected branches/tags to control source code, protected environments to control the deployment target, and approval rules to separate deployers from approvers. Protect secrets, choose suitable runners, serialize deployments, and record approval justifications. Test the workflow on staging before applying it to production.

## 15. Conclusion

Protected environments restrict who is allowed to deploy to a specific environment. Deployment approvals add an approval step by role, user, or group; every configured approval rule must be satisfied before the deployment can proceed.

The workflow also includes a **Run job** step after sufficient approvals are met; approving does not automatically start the deployment. Combining deploy permissions, approvers, protected branches, secrets, and runners makes the release process auditable, enforces separation of duties, and aligns with organizational policies.

## References

- [GitLab Docs: Protected environments](https://docs.gitlab.com/ci/environments/protected_environments/)
- [GitLab Docs: Deployment approvals](https://docs.gitlab.com/ci/environments/deployment_approvals/)
- [GitLab Docs: Protected environments API](https://docs.gitlab.com/api/protected_environments/)
- [GitLab Docs: Environments](https://docs.gitlab.com/ci/environments/)
- [GitLab Docs: CI/CD variables](https://docs.gitlab.com/ci/variables/)
