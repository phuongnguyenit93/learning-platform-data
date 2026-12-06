# Limitations of Masking When Code Runs in Untrusted Jobs

GitLab CI/CD can mask the value of a CI/CD variable marked **Masked** when that value appears in job logs. This mechanism reduces the risk of accidentally exposing passwords or tokens in logs, but it does not prevent programs running inside the job from reading the variable. If a job executes untrusted code, that code can extract the secret from the environment, transform its value, or exfiltrate the data through another channel.

This lesson belongs to the **Secrets and Identity** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module guides you through designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying; while managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery securely. This lesson explains the limitations of masking and how to protect secrets when pipelines run code from untrusted merge requests, branches, or dependencies.

## Objectives

After this lesson, you will be able to:

- Distinguish masking from encryption, access control, and secret protection.
- Explain why code inside a job can still read injected variables even when they are masked.
- Identify ways a secret can leak outside logs, artifacts, caches, or over the network.
- Distinguish `Masked`, `Hidden`, `Protected`, and environment scope.
- Design pipelines so untrusted jobs do not receive release secrets.
- Choose secret managers, short-lived tokens, and identity federation when appropriate.

## 1. What Does Masking Protect?

When a CI/CD variable is marked **Masked**, GitLab attempts to replace the variable's value with a mask placeholder in the job log if the value appears in a form the masking mechanism recognizes. For example, if the `DEPLOY_TOKEN` variable holds a secret value and a command in the job accidentally prints that value directly, the job trace can display `[MASKED]` instead of the secret string.

```yaml
diagnostic:
  script:
    - echo "Starting deployment"
    - echo "$DEPLOY_TOKEN"
```

If `DEPLOY_TOKEN` is configured as Masked and the log content matches the protected value, GitLab can mask that string in the log. This is a mitigation layer for leaks caused by debug commands or errors accidentally printing variables to stdout.

Masking does **not**:

- Encrypt the variable inside the job's environment.
- Prevent the shell or child processes from reading the variable.
- Prevent code in the job from sending the secret over the network.
- Prevent the job from writing the secret to files, artifacts, caches, or reports.
- Guarantee that encoded, split, or transformed forms of the secret will be masked.
- Prevent users with permission to view variable settings or administer runners from accessing data according to their privileges.

Therefore, masking is a log output protection measure, not a security boundary between a secret and the code running in a job.

## 2. Why Can Code in the Job Still Read the Secret?

GitLab injects eligible CI/CD variables into the job's execution environment. Scripts and child processes can generally read them like normal environment variables. Masking acts on the job log output after commands execute; it does not alter the value that programs receive.

For example, a script can read the variable in the shell:

```yaml
show_variable:
  script:
    - test -n "$DEPLOY_TOKEN"
    - echo "Token is available to this job"
```

The `test` command checks whether the variable has a value. A program does not need to print a secret to the log in order to use it. If malicious code is introduced into a script or dependency, it can read the variable, use it to authenticate to another service, or exfiltrate the value if the environment allows.

Treat a job as an execution domain: any code run by the job can use the data and permissions granted to that job. If a job does not need production credentials, the right solution is not to grant those credentials to the job.

## 3. Ways a Secret Can Bypass Log Masking

Masking cannot recognize every representation a program might give a secret. Common scenarios include:

| Scenario | Why masking is insufficient | Control measure |
| --- | --- | --- |
| Script reads the variable and sends it over HTTP/DNS | The secret never needs to appear in the job log | Do not grant secrets to untrusted jobs; restrict network egress |
| Script encodes or transforms the value before printing | The output string no longer matches the original secret value | Do not rely on masking; control what code runs and what data the job receives |
| Script splits the secret into multiple parts | Individual parts may not match the masked value | Do not allow untrusted code to access secrets |
| Secret is written to a file | Log masking does not mask file contents | Do not write secrets to the workspace/artifacts; restrict file permissions and clean up data |
| Secret is included in an artifact or cache | Anyone with permission to download artifacts/caches can read the data | Do not package secrets; restrict paths and access permissions |
| Secret appears in messages or logs from external tools | Output may be transformed or not processed like standard job traces | Configure tools not to print credentials; check outputs and access permissions |

For example, a command that prints `$DEPLOY_TOKEN` directly may be masked. However, if a program transforms the value before writing it to the log, the resulting string may no longer match the original secret. You should not test masking behavior to conclude that a specific transformation will always be masked or always leak; behavior depends on value formatting and log processing mechanisms. The security rule remains: never grant secrets to untrusted code.

GitLab also enforces formatting constraints on values marked Masked, such as length and character requirements depending on the version and configuration. If a value does not meet those requirements, GitLab may refuse to save the Masked setting. Do not lower entropy or weaken a credential just to pass the masking check; keep secrets strong and protect them by restricting where they are provided.

## 4. Distinguishing Masked, Hidden, and Protected

These three attributes solve different problems. They can be combined, but they do not replace one another.

| Attribute | Purpose | Does not protect against |
| --- | --- | --- |
| Masked | Masks the value when it appears in job logs under masking rules | Code in the job reading, transforming, or exfiltrating the secret |
| Hidden | Hides the value in the UI after saving, if the feature is supported and applied | Jobs reading the variable; users with permission to use the secret at runtime |
| Protected | Restricts variable injection to pipelines running on protected branches/tags per GitLab rules | Malicious code running inside a protected pipeline that receives the variable |
| Environment scope | Restricts the variable to environments with a matching name or pattern | Code inside a job belonging to that environment reading the variable |

For example, a production variable can be configured simultaneously as Masked, Hidden, and Protected, with an environment scope of `production`. This configuration reduces visibility of the value in the UI/logs and limits which pipelines receive the variable. However, the deploy job that receives the variable can still read and use it. If that deploy job runs an untrusted script, the secret is still at risk of being extracted.

### Protected variable does not mean trusted code

Protected variables are generally supplied only to pipelines on protected branches or tags. However, you should verify your GitLab policies and project pipeline types. Some merge request pipeline configurations may allow access to protected resources when specific conditions regarding source/target branches, project, and user permissions are met.

Do not assume that all merge requests are incapable of receiving protected variables or that every pipeline on a protected branch is safe. Check the settings allowing merge request pipelines to access protected variables/runners, branch/tag protections, merge permissions, and who can run pipelines. When instance behavior has not been verified, design test jobs so they do not require secrets.

## 5. Where Can Untrusted Code Come From?

Risk does not only come from merge requests submitted by strangers. Untrusted code can enter through:

- Merge requests from forks or untrusted internal contributors.
- Changes to `.gitlab-ci.yml`, shell scripts, Makefiles, or build configuration files.
- Dependencies with lifecycle hooks or plugins that execute code during installation.
- Modified or compromised container images or external actions/tools.
- Artifacts/caches generated by an untrusted pipeline and then consumed as inputs by a release job.
- Pipelines running on experimental branches that have access to project- or group-level variables.

Jobs running `npm ci`, `mvn test`, `docker build`, or test scripts can all execute code from dependencies or the repository. Therefore, do not treat a test job as safe simply because its purpose is testing.

### Merge requests from forks vs. within the same project

Merge request pipelines from forks typically run in the fork project and do not receive the target project's CI/CD variables by default. However, if a user with permissions in the target project actively runs a fork's pipeline in the context of the target project, code from the fork can execute with the permissions and variables allowed for that pipeline.

Merge requests from internal branches also need to be evaluated based on contributor permissions and the changes introduced. Someone could modify a test script, dependency manifest, or `.gitlab-ci.yml` to change which commands execute when the pipeline starts. Do not grant secrets solely because the source branch belongs to the same project.

## 6. Separating Untrusted Jobs from Jobs with Secrets

A secure design divides the pipeline into zones with different privilege levels:

| Job | Code source | Secrets | Runner |
| --- | --- | --- | --- |
| Lint/unit tests for merge requests | Unapproved code | No production secrets | Untrusted runner, no access to sensitive networks |
| Build/scan after review | Code that passed checks and review | Only credentials needed for registry/build | Trusted runner with least privilege |
| Production deployment | Protected branch/tag and approved release process | Scoped production credentials | Dedicated protected runner |

Illustrative configuration example:

```yaml
stages:
  - test
  - deploy

merge_request_tests:
  stage: test
  image: node:22-alpine
  tags:
    - untrusted-ci
  variables:
    NODE_ENV: "test"
  script:
    - npm ci
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

deploy_production:
  stage: deploy
  image: alpine:3.21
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

YAML only selects jobs and requests tags. To establish a real security boundary, configure GitLab and the runners accordingly:

- `untrusted-ci` must belong to runners that do not receive production secrets, do not mount the Docker socket or sensitive host paths, and have no access to production networks.
- `protected-deploy` must belong to dedicated runners, restricted to authorized projects and configured as protected as appropriate.
- The default branch must be protected; merge permissions and pipeline change reviews must be enforced.
- Deploy variables must be protected, scoped by environment, and granted only to jobs that genuinely need them.
- The production environment should have approval gates and restrict who is allowed to deploy.

Do not place `DEPLOY_TOKEN` at the instance level or a broad group level if only one release job in one project needs it. Do not add secrets to top-level `variables` in `.gitlab-ci.yml`; YAML is part of the repository and can be modified via a merge request.

## 7. Protecting Runners and Execution Environments

Even if a job does not receive a secret directly, the runner can expose paths to sensitive data if configured too permissively.

**Shell executor:** jobs run directly on the host under the runner account. Malicious code can access files, processes, or credentials readable by that account. Do not share Shell runners between untrusted code and high-privilege release jobs.

**Docker executor:** containers provide a useful execution boundary but are not an absolute sandbox. Disable privileged mode unless required, do not mount the Docker socket, do not mount directories containing credentials, and restrict host networking/capabilities.

**Kubernetes executor:** use least-privilege namespaces and service accounts, and restrict RBAC, `hostPath`, privileged pods, and networking. Apply `NetworkPolicy` so untrusted jobs can reach only required endpoints.

For untrusted workloads, prefer ephemeral runners or workers that are recreated after each job. Separating runners by tag alone is not enough if those runners still share the same host, socket, volumes, credentials, or similarly privileged network.

## 8. Managing Secrets Inside a Job

When a job genuinely requires a credential, minimize its scope and lifetime:

1. **Least privilege:** the token should have permission for only the single action needed, such as pushing an image to a specific registry.
2. **Short lifetime:** prefer short-lived tokens or per-job credentials over long-lived static secrets.
3. **Narrow scope:** define variables at the appropriate project or environment level; do not share broadly if unnecessary.
4. **Do not print to logs:** avoid `echo`, `env`, `printenv`, shell tracing, and debug output when a job holds secrets.
5. **Do not store in artifacts/caches:** package only required output files; exclude `.env` files, keys, and config files containing credentials.
6. **Revoke and rotate:** replace tokens when exposure is suspected or when a user/process no longer needs access.
7. **Monitor usage:** review access logs on target systems and revoke anomalous credentials.

### File-type variables are still secrets

GitLab can provide file-type variables by creating a temporary file and setting the variable to that file's path. This is useful for tools requiring certificates or configs via files, but it does not make the content safe from code running in the job. Any process with permission to read the file can read its contents; therefore, you must still restrict which jobs receive the variable and avoid including the file in artifacts or caches.

## 9. Using Secret Managers and Identity Federation

Where supported, you can avoid storing long-lived credentials directly in CI/CD variables. GitLab CI/CD supports integrating external secrets providers and OIDC ID tokens so jobs can prove their identity to external systems.

General flow:

1. The job requests an OIDC ID token with a specified audience.
2. The job sends the token to the identity provider or cloud provider.
3. The system verifies the issuer, audience, project, namespace, ref, or configured claims.
4. If the identity and conditions are valid, the system issues a short-lived credential with limited permissions.
5. The job uses the credential for as long as needed; the credential expires according to policy.

Example of declaring an ID token in GitLab CI:

```yaml
deploy_production:
  stage: deploy
  id_tokens:
    CLOUD_ID_TOKEN:
      aud: https://cloud.example.internal
  script:
    - ./scripts/authenticate-with-oidc.sh
    - ./scripts/deploy-production.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: false
```

This example only illustrates requesting a token. The target system must configure a trust relationship to verify the appropriate issuer, audience, and project/ref claims. Do not use a single broad audience for all workloads. An ID token is also a credential while valid; if an untrusted job receives the token and can use it to obtain credentials, the risk remains.

A secret manager does not automatically make a job secure. You must restrict which jobs can request secrets, which policies permit credential issuance, and what permissions the issued credentials carry.

## 10. Checking Leak Vectors Through Logs, Artifacts, and Caches

Before enabling secrets for a job, inspect every output the job can produce:

| Output | Leak example | Mitigation |
| --- | --- | --- |
| Job log | `env`, debug commands, stack traces containing URLs/credentials | Do not print the environment; disable unnecessary debug output; restrict who can view logs |
| Artifact | `.env`, cloud config files, private keys, reports containing auth headers | Declare only required paths in `artifacts:paths`; audit files before upload |
| Cache | Home directory, package configs, credential helpers, or temporary files | Cache only dependency directories; never cache home/config directories containing secrets |
| Dotenv report | Sensitive variables exported and passed to downstream jobs | Export only non-sensitive data; restrict which jobs receive reports |
| Container image | Secrets copied into layers or passed as build arguments | Do not put secrets into images/layers; use appropriate secret mounts/build secrets |
| External service | Tokens sent in URLs, telemetry, or debug requests | Use secure headers/credential channels; restrict egress and inspect service logs |

When using `artifacts: when: always`, remember that artifacts may be uploaded even when a job fails. Ensure scripts do not leave secrets in report files or the workspace before the upload step runs. Do not rely on `after_script` as the sole cleanup mechanism for deleting secrets; jobs can be canceled or runners may fail to finish cleanup.

## 11. Responding When a Secret Is Suspected of Exposure

If you discover a secret in logs, artifacts, caches, or external systems:

1. Revoke or disable the credential immediately at the target system; do not merely delete log lines.
2. Issue a new credential with appropriate permissions and lifetime.
3. Identify which jobs, pipelines, commits, runners, and projects had access to read the secret.
4. Inspect job traces, artifacts, caches, target system logs, and network activity during the relevant window.
5. Restrict access to logs/artifacts and purge exposed data according to your organization's retention procedures.
6. Find the root cause: overly broad variable scope, shared runners, fork pipelines, dependencies, debug traces, or output files.
7. Fix the secret scope, runner permissions, network policies, and review process before re-running pipelines.

Masking can help obscure strings in job traces, but it does not revoke a credential that has already been extracted. Whenever a leak is suspected, remediate the secret at the authentication system it protects.

## Completion Checklist

- [ ] Explain that masking obscures logs but does not stop code in the job from reading variables.
- [ ] Identify leaks through transformation, networking, files, artifacts, caches, and logs.
- [ ] Distinguish Masked, Hidden, Protected, and environment scope.
- [ ] Understand why merge requests and dependencies can be sources of untrusted code.
- [ ] Separate test runners from release runners and restrict network/volume access.
- [ ] Never grant production secrets to jobs that do not need them.
- [ ] Limit token permissions and lifetimes, and use file variables properly.
- [ ] Understand that OIDC/secret managers reduce static credentials but still require trust policies.
- [ ] Know how to revoke and rotate credentials when exposure is suspected.

By treating masking as a log-leak reduction layer and job-level access control as the primary boundary, you can design pipelines where untrusted code is still tested without receiving release secrets.
