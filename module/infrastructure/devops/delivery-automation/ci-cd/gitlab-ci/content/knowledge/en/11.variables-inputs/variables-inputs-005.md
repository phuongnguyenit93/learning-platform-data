# Protected, Masked Variables, and Environment Scope

GitLab CI/CD variables pass configuration and authentication credentials into jobs without hardcoding values into commands in `.gitlab-ci.yml`. For pipelines with multiple branches, merge requests, and deployment environments, you need clear control over which jobs receive a variable, which values are obscured in logs, and which variables apply only to a specific environment.

Three attributes commonly used for this purpose are **protected**, **masked**, and **environment scope**. They solve different problems: protected restricts which refs are allowed to receive a variable; masked obscures the value when GitLab writes logs; environment scope restricts variables to jobs matching an environment name. Combining these attributes properly helps reduce the risk of leaking secrets and prevents accidentally using staging configuration in production, or vice versa.

## 1. Distinguishing the three mechanisms

| Mechanism | Question answered | Example |
| --- | --- | --- |
| Protected variable | Pipelines on which refs are allowed to receive the variable? | Only pipelines on protected branches or protected tags receive `PROD_DEPLOY_TOKEN`. |
| Masked variable | Is the value obscured when it appears in job logs? | GitLab masks the intact token string when detected in logs. |
| Environment scope | Jobs deploying to which environment receive the variable? | `STAGING_API_TOKEN` applies only to the `staging` environment. |

All three mechanisms can be enabled together. For example, a production deployment token should be marked protected, masked, and given an environment scope of `production`. GitLab then controls which refs can receive the variable, masks its value in logs, and provides it only to jobs associated with the matching production environment.

These attributes do not replace one another. A masked variable can still be read by an untrusted job if that job is granted the variable. A protected variable is not automatically masked in logs unless masking is enabled. Nor does environment scope protect an environment or restrict who is allowed to trigger a deployment.

## 2. Creating and configuring a CI/CD variable

Variables can be created in the GitLab UI under **Settings > CI/CD > Variables** at the project level, or at the group/instance level with appropriate permissions. When adding a variable, GitLab allows configuring fields such as:

| Field | Meaning |
| --- | --- |
| Key | Variable name referenced by jobs, e.g. `PROD_DEPLOY_TOKEN`. |
| Value | Configuration value or secret. |
| Type | Variable type, typically `Variable` or `File`. |
| Environment scope | Environments allowed to receive the variable, e.g. `production`, `staging`, or `review/*`. |
| Protect variable | Provides the variable only to pipelines meeting protected ref conditions and related policies. |
| Mask variable | Masks the value when GitLab writes job logs if the value meets masking requirements. |

Example configuration of a production token in the UI:

| Attribute | Example Value |
| --- | --- |
| Key | `PROD_DEPLOY_TOKEN` |
| Type | `Variable` |
| Environment scope | `production` |
| Protect variable | Enabled |
| Mask variable | Enabled |

The actual token value is entered directly into the Value field in GitLab. Never put real tokens in documentation, examples, commits, issues, or messages.

In `.gitlab-ci.yml`, jobs reference the variable by name:

~~~yaml
deploy-production:
  stage: deploy
  environment:
    name: production
  script:
    - ./scripts/deploy.sh
~~~

GitLab provides `PROD_DEPLOY_TOKEN` to the job if the pipeline, protected ref, and environment scope all satisfy the configured policies. The script can read the variable in the execution environment without writing the secret value into YAML.

## 3. Protected variables restrict which refs can receive variables

When **Protect variable** is enabled, GitLab only supplies the variable to pipelines running on protected branches or protected tags, subject to project policy and GitLab version. Protected branches/tags are managed separately in repository settings; branch names like `main` or `release` do not automatically become protected just because of their names.

For example, a project might mark `PROD_DEPLOY_TOKEN` as protected and only permit deployments from protected release tags or a protected production branch. Pipelines from ordinary experimental branches will not receive this variable.

~~~yaml
deploy-production:
  stage: deploy
  environment:
    name: production
  rules:
    - if: '$CI_COMMIT_TAG'
  script:
    - ./scripts/deploy.sh
~~~

The YAML snippet only illustrates running on a tag condition. For the protected variable to be provided, that tag must also be covered by protected tag settings in GitLab and the job must match the environment scope. `rules` do not by themselves make a tag protected.

### Protected variables in merge request pipelines

By default, do not assume merge request pipelines can read protected variables. GitLab provides mechanisms allowing merge request pipelines to access protected variables and protected runners under limited conditions; this capability depends on the GitLab version and project settings.

Before enabling this access, check the conditions in the GitLab documentation for your version. Common conditions include running the pipeline in the same project, having both source and target branches protected, and the initiator having appropriate permissions. Pipelines from forks should never be granted production secrets.

If a merge request job needs to run checks, use test data or low-privilege, narrowly scoped secrets. Do not enable access to protected variables simply to make a test pipeline pass.

## 4. Masked variables obscure values in job logs

When **Mask variable** is enabled, GitLab attempts to replace the variable's value with a mask placeholder whenever the intact value appears in job logs. This reduces the risk of log viewers accidentally reading a token or password.

For example, avoid printing variable values:

~~~yaml
deploy:
  stage: deploy
  script:
    - ./scripts/deploy.sh
    - echo "Deployment command completed"
~~~

Do not write commands such as `echo "$PROD_DEPLOY_TOKEN"` or `printenv`, as those commands actively write credentials into logs. Masking is an additional risk-reduction layer, not a reason to print secrets.

GitLab only permits masking when the value meets formatting and length requirements defined by the platform version. Multi-line values, values containing spaces, or values with unsupported characters may be rejected in masked mode. Check the validation messages in the UI when creating a variable.

### Masking does not stop malicious code from reading secrets

A masked variable is not a sandbox or access control mechanism. A script with access to the variable can still exfiltrate the value over the network, write it to an artifact, or encode or transform the string to bypass log masking. Masking primarily addresses cases where the raw value appears directly in logs; it does not protect against a job intentionally leaking data.

Therefore:

- Do not grant secrets to jobs running code from untrusted sources.
- Do not print secret variables, even when masking is enabled.
- Do not place secrets in artifacts, caches, debug files, or error messages.
- Restrict token permissions to only the necessary operations and lifetime.
- Rotate or revoke a secret immediately if exposure is suspected.

### Using File variables for multi-line data

For certificates, private keys, or multi-line configurations, consider using a **File**-type variable instead of trying to mask a multi-line value. GitLab writes the variable content to a temporary file in the job environment; the environment variable of that name holds the path to the file.

~~~yaml
sign-package:
  stage: package
  script:
    - test -f "$SIGNING_KEY_FILE"
    - ./scripts/sign-package.sh "$SIGNING_KEY_FILE"
~~~

In this example, `SIGNING_KEY_FILE` is the name of a File variable created in GitLab. The script receives the file path to use the key. Do not print the file contents, do not include the file in artifacts/caches, and ensure cleanup procedures do not leave copies behind.

## 5. Environment scope restricts variables by environment

Environment scope determines which jobs receive a variable based on a matching environment name. A job's environment name is declared using the `environment:name` attribute.

For example, a project has two independent tokens:

| Key | Environment scope | Protect | Mask |
| --- | --- | --- | --- |
| `STAGING_API_TOKEN` | `staging` | Policy-dependent | Enabled |
| `PROD_API_TOKEN` | `production` | Enabled | Enabled |

Staging job:

~~~yaml
deploy-staging:
  stage: deploy
  environment:
    name: staging
  script:
    - ./scripts/deploy-staging.sh
~~~

Production job:

~~~yaml
deploy-production:
  stage: deploy
  environment:
    name: production
  script:
    - ./scripts/deploy-production.sh
~~~

The `deploy-staging` job matches the `staging` scope; the `deploy-production` job matches the `production` scope. A variable with scope `*` applies to all environments. You can use wildcards for a group of environments, such as `review/*` for environment names starting with `review/`.

~~~yaml
deploy-review:
  stage: deploy
  environment:
    name: review/$CI_COMMIT_REF_SLUG
  script:
    - ./scripts/deploy-review.sh
~~~

The job's actual environment name takes the form `review/<branch-slug>`, so the `review/*` scope can match. Keep naming conventions consistent to avoid variables not being provided due to name or wildcard mismatches.

If a job does not declare an environment or the environment name does not match the scope, variables with a specific scope will not be provided to that job. Do not confuse environment scope with `environment:url`: the URL is only the environment's display/link address, whereas `environment:name` is what matches the scope.

## 6. Environment scope does not mean protected environment

These two settings have different purposes:

- **Environment-scoped variable** determines which variables are provided to jobs associated with the corresponding environment name.
- **Protected environment** determines who is allowed to deploy to that environment according to GitLab policy.

For example, the `production` scope restricts `PROD_API_TOKEN` to jobs with the `production` environment. To restrict who can deploy, you must configure a protected environment and the list of users/groups permitted to deploy in the environments management settings. Setting the `production` scope alone does not stop someone with permission to edit the pipeline from creating a production job.

For production environments, combine:

1. Protected branches/tags to control which code sources are permitted to release.
2. Protected variables to restrict which refs can receive secrets.
3. Environment scope `production` to restrict which jobs receive the variable.
4. Protected environments to restrict who is allowed to deploy.
5. Least-privilege token permissions and appropriate approval workflows.

## 7. Project, group, and instance scopes

GitLab lets you manage CI/CD variables at multiple levels:

| Level | Common usage scope |
| --- | --- |
| Instance | Shared across projects in the GitLab instance according to permissions and configuration. |
| Group | Used for projects belonging to a group and its associated subgroups. |
| Project | Used exclusively by the current repository. |

For example, a group might define a non-sensitive `REGISTRY_HOST` variable shared across multiple projects. Each project can keep its own token with access limited to that project's registry. A secret serving only one application should be placed at the narrowest scope possible.

If the same key is defined at multiple levels or simultaneously across multiple variable sources, GitLab applies CI/CD variable precedence rules. Precedence has multiple cases and may vary by feature or version; do not rely on a variable "seeming" to come from a group or project. Avoid declaring duplicate keys without a clear reason, and consult current precedence documentation when an override is needed.

Environment scope can also be configured on variables at the project/group/instance levels if the UI and permissions at that level support it. When using multiple levels, check both the variable source and its scope to determine why a job receives or does not receive an expected value.

## 8. Where to store secrets and how to reference them safely

Sensitive values should be created in the CI/CD variables management UI or retrieved from an integrated secret manager/external secrets provider. Never commit tokens, passwords, private keys, or private certificates to the repository.

Do not place secret values directly in YAML:

~~~yaml
# Do not follow this pattern:
variables:
  PROD_API_TOKEN: "actual-production-token"
~~~

YAML in the repository is generally readable by anyone with source code access and remains in Git history. Instead, create `PROD_API_TOKEN` in GitLab, enable protected and masked, set environment scope `production`, and reference it in the job:

~~~yaml
deploy-production:
  stage: deploy
  environment:
    name: production
  rules:
    - if: '$CI_COMMIT_TAG'
  script:
    - ./scripts/deploy-production.sh
~~~

The deployment script reads the variable from the job environment by its configured name. Avoid passing secrets as command-line arguments if tools might record command lines; prefer reading from environment variables or secure files supported by the tool.

If your organization uses an external secrets provider, prefer issuing short-lived credentials based on job identity rather than storing long-lived credentials across many projects. Regardless of the mechanism, restrict which jobs can retrieve secrets and inspect logs/artifacts/caches to prevent recording sensitive data.

## 9. Common reasons a variable does not appear

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Job receives an empty or missing variable | Job runs on an unprotected branch/tag while variable has protected enabled | Check the ref's protected status and variable settings. |
| Production job does not receive token | Environment name does not match environment scope | Compare `environment:name` against the scope, including `/` and wildcards. |
| Merge request pipeline does not receive protected variable | MR protected variables policy does not permit the current pipeline | Check GitLab version, project settings, and source/target protection conditions. |
| Masked variable fails to save | Value does not meet masking format requirements | Read the validation message; consider a File variable for multi-line data. |
| Job receives the wrong value | Same key is declared at multiple levels or sources | Check variable precedence and remove unnecessary duplicate declarations. |
| Job cannot see environment-scoped variable in `rules` | `rules` are evaluated before the job creates the environment | Do not use environment-scoped variables in `rules:if`; use variables appropriate for the pipeline creation stage. |
| Variable appears in logs | Script actively prints the variable or transforms the value before printing | Remove debug print statements, audit logs, and rotate the secret if needed. |

In particular, environment-scoped variables should not be used in `rules:if` or `include` conditions to decide pipeline configuration. Those conditions are processed when GitLab creates the pipeline, before jobs are associated with specific environments. Use appropriate predefined variables or pipeline variables for job creation decisions.

## 10. Checklist before using variables for production

- Secrets are stored in GitLab CI/CD variables or a secret manager, not in the repository.
- Keys have clear names and are not unnecessarily duplicated across multiple levels.
- Variables are marked protected and granted only to required protected refs.
- Masking is enabled when values meet requirements; scripts do not print variables.
- Environment scope matches `environment:name` exactly.
- Protected environments restrict who is permitted to deploy.
- Tokens have least-privilege permissions, appropriate lifetimes, and a rotation/revocation process.
- Jobs running untrusted code do not receive production secrets.
- Secrets are not written into artifacts, caches, debug files, or logs.
- Pipelines are tested on regular branches, protected branches/tags, and applicable merge requests.

## 11. Practice

Create two variables in GitLab CI/CD settings: `STAGING_API_TOKEN` with scope `staging`, and `PROD_API_TOKEN` with scope `production`. Enable masking for both; enable protected for the production variable. Use test values that have no access to real systems.

Create two jobs, `deploy-staging` and `deploy-production`, each declaring the corresponding `environment:name`. In the scripts, check only whether the variable is provided using a safe condition—do not print the values. Run pipelines on a regular branch and a protected branch/tag to observe the behavior difference for protected variables.

Next, change one job's environment name to something that does not match the scope and observe that the variable is no longer supplied. Try a wildcard scope `review/*` with environment name `review/<branch-slug>`. Finally, create a multi-line variable in a lab environment and compare how GitLab handles Variable versus File types; verify that temporary files and secret contents are not included in artifacts or logs.

## References

- [GitLab Docs: CI/CD variables](https://docs.gitlab.com/ci/variables/)
- [GitLab Docs: Define CI/CD variables](https://docs.gitlab.com/ci/variables/#define-a-cicd-variable-in-the-ui)
- [GitLab Docs: Protected variables](https://docs.gitlab.com/ci/variables/#protect-a-cicd-variable)
- [GitLab Docs: Mask a CI/CD variable](https://docs.gitlab.com/ci/variables/#mask-a-cicd-variable)
- [GitLab Docs: Environment scope](https://docs.gitlab.com/ci/variables/#define-a-cicd-variable-in-the-ui)
