# `on_stop` and `auto_stop_in` for managing temporary environments

This lesson belongs to the **Deployment Environments** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module guides you through designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely.

Temporary environments such as Review Apps, preview environments, or per-branch test environments help reviewers and testers inspect applications under conditions close to production. However, each environment usually creates external resources such as containers, namespaces, databases, domains, or cloud services. If not reclaimed after work finishes, these resources can continue incurring costs and cause confusion between versions.

GitLab CI/CD provides two coordinated attributes for managing environment lifecycles: `environment:on_stop` links an environment to a stop/cleanup job, while `environment:auto_stop_in` sets an automatic stop deadline. Using the right pair of deploy/stop jobs allows teams to stop environments manually, on expiration schedules, or when a merge request is closed, while executing cleanup scripts against actual resources in the deployment system.

## 1. Distinguishing GitLab environments from deployment resources

A GitLab Environment is an object that tracks an environment within a project. It stores the name, URL, status, and related deployments so users can see which environments are active.

Actual resources may live in other systems, for example:

- A Kubernetes namespace containing a Deployment, Service, and Ingress.
- A Helm release or a Docker Compose stack.
- A preview application on a cloud platform.
- A dedicated database or bucket per merge request.
- A temporary domain or DNS record.

GitLab manages the Environment status and orchestrates the stop job. The script inside the stop job performs the actual reclamation of external resources. Therefore, transitioning an Environment to the stopped state does not automatically delete namespaces, databases, or cloud services unless the stop script calls the corresponding API or command.

For example, `environment:name: review/feature-login` is the name of the environment object in GitLab. If the actual application is deployed to Kubernetes namespace `review-feature-login`, the stop job must invoke the command or API to delete that namespace.

## 2. Role of `on_stop`

`environment:on_stop` specifies the name of the job used to stop the environment. The value must exactly match the name of the stop job declared in the same pipeline.

Example:

```yaml
deploy_review:
  stage: deploy
  script:
    - ./scripts/deploy-review.sh
  environment:
    name: review/$CI_COMMIT_REF_SLUG
    on_stop: stop_review

stop_review:
  stage: deploy
  script:
    - ./scripts/stop-review.sh
  environment:
    name: review/$CI_COMMIT_REF_SLUG
    action: stop
  when: manual
  allow_failure: true
```

In the example:

- `deploy_review` creates or updates an environment named `review/$CI_COMMIT_REF_SLUG`.
- `on_stop: stop_review` links that environment to the `stop_review` job.
- `stop_review` declares the same environment name and `action: stop` so GitLab recognizes it as an environment stop job.
- `when: manual` allows authorized users to trigger a manual stop; `allow_failure: true` prevents this manual job from blocking the pipeline if it has not been run.

The job name referenced in `on_stop` must exist. If you rename `stop_review`, update the `on_stop` value as well. The stop job must also use the same Environment name as the deploy job so GitLab links the correct environment.

## 3. Key requirements for the deploy/stop job pair

To keep stop actions working reliably, maintain the following conditions:

1. **Same environment name:** deploy and stop jobs must use the same name expression, including prefixes and dynamic variables like `CI_COMMIT_REF_SLUG`.
2. **Exact job name:** the `on_stop` value must match the stop job name.
3. **Same pipeline:** the stop job must be created in the same pipeline as the job that deployed the environment.
4. **Matching rules:** the stop job needs `rules` conditions compatible with the deploy job so both appear in the pipeline. If the deploy job is created but the stop job is excluded, GitLab has no linked job to perform cleanup.
5. **Appropriate stage:** place the stop job in the same stage as the deploy job or a later stage so the stop job can be created in the pipeline.
6. **Stop action:** the cleanup job must declare `environment: action: stop`.

Example of two jobs with identical creation conditions:

```yaml
deploy_review:
  stage: deploy
  script:
    - ./scripts/deploy-review.sh
  environment:
    name: review/$CI_COMMIT_REF_SLUG
    on_stop: stop_review
  rules:
    - if: '$CI_MERGE_REQUEST_ID'

stop_review:
  stage: deploy
  script:
    - ./scripts/stop-review.sh
  environment:
    name: review/$CI_COMMIT_REF_SLUG
    action: stop
  rules:
    - if: '$CI_MERGE_REQUEST_ID'
  when: manual
  allow_failure: true
```

Both jobs are added together to merge request pipelines. If the stop job's `rules` differ from the deploy job's, an environment can be created without a corresponding stop job in that pipeline.

## 4. Role of `auto_stop_in`

`environment:auto_stop_in` sets how long GitLab keeps an environment active before automatically stopping it. Durations such as `1 day`, `3 days`, `1 week`, or `2 weeks` can be used.

```yaml
deploy_review:
  stage: deploy
  script:
    - ./scripts/deploy-review.sh
  environment:
    name: review/$CI_COMMIT_REF_SLUG
    on_stop: stop_review
    auto_stop_in: 3 days
```

With this configuration, GitLab sets an automatic stop deadline for the review environment three days after the latest deployment. Each new successful deployment to the same environment refreshes the deadline according to the configured `auto_stop_in` value.

`auto_stop_in` is not a job timeout. Job `timeout` limits how long a job is allowed to run; `auto_stop_in` manages the lifetime of the Environment after deployment. Nor is it `artifacts:expire_in`, which defines the retention period for artifact files.

If the environment has no linked stop action or the stop job is not created properly, the team may fail to reclaim external resources as intended. Therefore, configure `on_stop` alongside `auto_stop_in` and verify that the stop job actually runs.

## 5. Complete example: Review App per merge request

The following example deploys a dedicated Review App for each merge request, allows manual stopping, and automatically stops after three days:

```yaml
stages:
  - deploy

deploy_review:
  stage: deploy
  image: alpine:3.20
  variables:
    REVIEW_ENVIRONMENT: "review/$CI_COMMIT_REF_SLUG"
  script:
    - ./scripts/deploy-review.sh "$REVIEW_ENVIRONMENT" "$CI_COMMIT_SHA"
  environment:
    name: review/$CI_COMMIT_REF_SLUG
    url: https://$CI_COMMIT_REF_SLUG.review.example.com
    on_stop: stop_review
    auto_stop_in: 3 days
  resource_group: "review/$CI_COMMIT_REF_SLUG"
  rules:
    - if: '$CI_MERGE_REQUEST_ID'

stop_review:
  stage: deploy
  image: alpine:3.20
  variables:
    REVIEW_ENVIRONMENT: "review/$CI_COMMIT_REF_SLUG"
  script:
    - ./scripts/stop-review.sh "$REVIEW_ENVIRONMENT"
  environment:
    name: review/$CI_COMMIT_REF_SLUG
    action: stop
  resource_group: "review/$CI_COMMIT_REF_SLUG"
  rules:
    - if: '$CI_MERGE_REQUEST_ID'
  when: manual
  allow_failure: true
```

Sequence of events:

1. When a merge request pipeline runs, `deploy_review` is created.
2. The script deploys the application using the environment name tied to the branch slug and current commit.
3. GitLab registers the Environment with the review URL, links the stop job, and sets a three-day deadline.
4. Reviewers can open the URL to inspect the application and can manually trigger the stop job when the environment is no longer needed.
5. If the environment remains active until expiration, GitLab runs the configured automatic stop process.
6. `resource_group` serializes deploy/stop jobs sharing the same environment name to prevent two operations from modifying a resource simultaneously.

In the example, the scripts must know how to create and delete actual resources. GitLab does not automatically infer namespaces or Helm releases from the Environment name. Ensure `deploy-review.sh` and `stop-review.sh` use the same identifier convention.

## 6. Stopping environments when a merge request is closed

A Review App typically only needs to exist while the merge request is under review. When the merge request is merged or closed, the review environment is no longer needed and should be stopped.

GitLab can use the stop job linked via `on_stop` to stop the Review App when the merge request closes. For this to work:

- The deploy job and stop job must be created in the pipeline under corresponding conditions.
- The stop job must reference the exact environment name that was deployed.
- The stop job must use `environment: action: stop`.
- The stop script must reclaim actual resources.
- Do not make the stop job depend on a condition that is only true while the merge request is open if that condition prevents GitLab from creating the stop job in the relevant pipeline.

Some workflows use `rules: if: $CI_MERGE_REQUEST_ID` for both deploy and stop jobs. Verify the behavior for your project's merge request pipeline type and GitLab version, especially when using merge trains, merged results pipelines, or custom workflow configurations.

`auto_stop_in` remains useful as a fallback time limit if a merge request is abandoned or a close event is not handled as expected. Do not rely solely on users remembering to click Stop.

## 7. Writing stop scripts that can be safely re-run

The stop job can be triggered manually, by an automatic schedule, or during the merge request close workflow. Therefore, the script should tolerate resources having already been deleted or stopped beforehand.

Example Kubernetes namespace cleanup script:

```bash
#!/usr/bin/env bash
set -euo pipefail

namespace="$1"

if kubectl get namespace "$namespace" >/dev/null 2>&1; then
  kubectl delete namespace "$namespace" --wait=true
else
  echo "Namespace $namespace was already cleaned up"
fi
```

The script checks whether the namespace exists before deleting it. If the resource has already been reclaimed, the job completes successfully instead of reporting an unnecessary error. In real systems, handle Kubernetes permissions, deletion timeouts, finalizers, and temporary API server unavailability.

For Helm, check for the release inside the namespace and run `helm uninstall`; for cloud resources, query resource state before calling the delete API. Do not pass the environment name into arbitrary shell command strings; sanitize or validate input before passing it to scripts.

## 8. Naming temporary environments uniquely

Each merge request or branch needs a stable environment name that does not collide with other environments. GitLab provides `CI_COMMIT_REF_SLUG` and `CI_MERGE_REQUEST_IID` for constructing names.

Example:

```yaml
environment:
  name: review/$CI_COMMIT_REF_SLUG
```

`CI_COMMIT_REF_SLUG` normalizes the ref name to make it more suitable for URLs or resource names. If you want names tied directly to the merge request, you can use `review/mr-$CI_MERGE_REQUEST_IID` in merge request pipelines.

Deploy and stop names must be constructed using the exact same rule. If the deploy job uses `review/$CI_COMMIT_REF_SLUG` while the stop job uses `review/$CI_COMMIT_REF_NAME`, they can point to two different Environments, especially when branch names contain `/` or characters that get normalized.

For Kubernetes, namespace names have format and length restrictions. Check the normalized slug and ensure it does not exceed target platform limits. If necessary, use a function that generates a short, stable name from the merge request IID or a hash.

## 9. `resource_group` to prevent deploy and stop from colliding

An environment can be redeployed while a user is stopping it. If both jobs run concurrently, the stop job might delete resources that were just deployed, or the deploy job might recreate resources after stop completes.

`resource_group` serializes jobs operating on the same resource:

```yaml
deploy_review:
  resource_group: "review/$CI_COMMIT_REF_SLUG"
  # Other deploy attributes

stop_review:
  resource_group: "review/$CI_COMMIT_REF_SLUG"
  # Other stop attributes
```

Two jobs using the same resource group will not run concurrently. This reduces race conditions between deployment and cleanup. However, `resource_group` does not replace status checks or script idempotency; you still need to handle partially created or partially deleted resources.

## 10. What happens if the stop job fails?

If the stop job fails to delete resources, the Environment may not be cleaned up as expected. Common causes include expired credentials, missing delete permissions, cloud/Kubernetes API errors, resources still in use, or incomplete finalizers.

When the stop job fails:

1. Inspect the stop job logs to identify which command or API failed.
2. Check the Environment in GitLab and the actual resources in the deployment system.
3. Verify that credentials and cleanup permissions are still valid.
4. Retry the stop job if the operation is safe and the error is recoverable.
5. If necessary, manually clean up resources following operational procedures and then verify the Environment state.
6. Investigate why auto-stop did not complete to prevent recurring resource costs.

Do not assume a stopped Environment means all cloud resources have been deleted. Check both the state in GitLab and the state of the infrastructure.

## 11. Distinguishing `on_stop`, `auto_stop_in`, and other expiration mechanisms

| Mechanism | Controls | Scope |
| --- | --- | --- |
| `environment:on_stop` | Selects the job executing the stop action | Environment lifecycle and linked cleanup operation |
| `environment:auto_stop_in` | Sets the duration before automatically stopping the Environment | Active lifetime of the environment after deployment |
| Job `timeout` | Limits how long a job is allowed to run | A single job execution |
| `artifacts:expire_in` | Sets retention duration for artifacts | Job output files |
| Cache expiration/policy | Manages cache reusability | Pipeline/job cache data |

These mechanisms do not replace one another. For example, `auto_stop_in: 3 days` does not mean the deploy job can run for up to three days, nor does it mean artifacts are automatically deleted after three days. It manages the environment's lifetime; the stop job must handle actual resources.

## 12. Protecting credentials and cleanup permissions

Stop jobs often require resource deletion permissions. These permissions can be broader than typical deployment permissions, so their scope should be restricted:

- Grant cleanup permissions only within the namespace/project dedicated to temporary environments.
- Do not use production credentials with broad deletion rights for Review Apps.
- Use protected CI/CD variables or a secret manager; do not hardcode tokens into scripts or artifacts.
- Ensure pipelines from forks or untrusted sources do not receive cleanup secrets.
- Validate the environment name and resource identifier before running delete commands.
- Log resource IDs and cleanup results without printing credentials.
- Retain an audit trail to know which job created and stopped the environment.

If the stop script receives a namespace or cloud resource name from a CI variable, validate that the value falls within the allowed scope. A string concatenation bug can cause cleanup to target the wrong environment.

## 13. Common issues and troubleshooting

| Symptom | Possible cause | Check/Resolution |
| --- | --- | --- |
| Stop action does not appear in Environment | Missing `on_stop`, mismatched job name, or stop job not created | Check job name, `environment.name`, and rules of both jobs |
| Clicking Stop leaves Environment active | Stop script failed or did not reclaim external resources | Inspect job logs and actual resource state |
| Auto-stop expires but resources remain | Stop job not linked or cleanup script does not delete resources | Check `on_stop`, ensure job is created in same pipeline, and check cleanup logs |
| Stop job does not appear in pipeline | Rules differ from deploy job or stage is unsuitable | Use matching conditions and a stage at or after deploy |
| Wrong Environment stopped | Deploy and stop generate different names | Use the same `environment.name` expression and a stable slug |
| Deploy runs again after stop | Two jobs ran concurrently on the same resource | Use the same `resource_group` and check state in the script |
| MR closes but Review App still exists | Stop job missing from related pipeline or cleanup did not succeed | Check `on_stop`, rules, and logs; keep `auto_stop_in` as a fallback deadline |
| Auto-stop occurs too early or too late | Inappropriate `auto_stop_in` or timer refreshed by a new deployment | Check the latest deployment and adjust the duration |
| Namespace cannot be deleted | Missing permissions, finalizers, or resources still in use | Check RBAC, finalizers, API, and cleanup timeout |

## 14. Self-check scenarios

**Scenario 1:** A deploy job declares `on_stop: stop_review`. What minimal conditions are needed for GitLab to link the stop action?

**Answer:** There must be a job named `stop_review` in the same pipeline, declaring the same `environment.name` and using `environment: action: stop`. The stop job's rules must match so it is created in the same pipeline as deploy.

**Scenario 2:** `auto_stop_in: 3 days` is set on a Review App. What happens when the environment is redeployed before expiration?

**Answer:** The automatic stop deadline is refreshed based on the new deployment and the currently configured `auto_stop_in` value.

**Scenario 3:** GitLab marks the Environment as stopped, yet the Kubernetes namespace still remains. Which parts should be checked?

**Answer:** Check the stop job and cleanup script. Environment status in GitLab does not automatically delete the namespace if the script does not perform that action or if the action failed.

**Scenario 4:** The deploy job uses `review/$CI_COMMIT_REF_SLUG`, while the stop job uses `review/$CI_COMMIT_REF_NAME`. Why is this configuration risky?

**Answer:** The two variables can produce different names, especially when the branch contains characters that get normalized. Deploy and stop must use the exact same environment name expression.

**Scenario 5:** A reviewer clicks Stop while a job redeploying the same Review App is running. Which mechanism prevents both operations from modifying the resource at the same time?

**Answer:** Use the same `resource_group` for both the deploy job and the stop job so GitLab serializes operations on the same environment. Scripts must still be idempotent and check resource state.

## Conclusion

`on_stop` links an Environment to a stop job, while `auto_stop_in` sets an automatic stop deadline after the most recent deployment. Deploy and stop jobs need the same environment name, same pipeline, and matching rules; the stop job must use `environment: action: stop` and actually reclaim external resources. For Review Apps, combining manual stopping, automatic expiration, idempotent cleanup scripts, and `resource_group` helps prevent abandoned environments, reduce costs, and avoid conflicts between deploy and stop.
