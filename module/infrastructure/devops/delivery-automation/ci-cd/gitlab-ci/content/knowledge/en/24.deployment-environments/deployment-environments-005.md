# Environment-scoped variables and deployment credentials

An application is often deployed across multiple environments such as development, testing, staging, and production. These environments may share the same workflow but differ in server addresses, namespace names, deployment accounts, certificates, or cloud access credentials. Placing all values in `.gitlab-ci.yml` easily exposes sensitive information and risks a job accidentally using credentials from the wrong environment.

GitLab CI/CD allows declaring CI/CD variables with an environment scope. Each variable is provided only to jobs bound to an environment whose name matches the configured scope. By combining environment-scoped variables with protected variables, file variables, protected environments, and short-lived credential issuance mechanisms, teams can keep a single pipeline while separating configuration and access permissions per environment.

This lesson belongs to the hands-on module for designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. In the Deployment Environments chapter, learners will declare environments, bind variables by environment scope, manage deployment credentials, and control which jobs have permission to release to each environment.

## Learning objectives

After this lesson, learners can:

- Explain the role of environments and environment scopes in GitLab CI/CD.
- Declare environments for deployment jobs using `environment:name`.
- Configure variables sharing the same name with different values across development, staging, and production.
- Distinguish between environment-scoped variables, protected variables, and protected environments.
- Use file-type variables for SSH keys, certificates, or configuration files.
- Choose between CI/CD variables, secret managers, or OIDC depending on credential type.
- Restrict deployment permissions by branch, tag, user, and environment.
- Prevent secret exposure through logs, artifacts, caches, Docker images, and untrusted source code.

## Environments in GitLab CI/CD

An environment represents a deployment target tracked by GitLab. A job declares `environment:name` so GitLab knows which environment the job is deploying to or operating on. GitLab can display deployment history, status, and links for the environment in the Deployments/Environments UI.

Example:

~~~yaml
deploy_staging:
  stage: deploy
  script:
    - ./ci/deploy.sh staging
  environment:
    name: staging
    deployment_tier: staging
~~~

This job links the deployment to the environment named `staging`. `deployment_tier` classifies the purpose of the environment, such as `development`, `testing`, `staging`, `production`, or `other`. The tier helps GitLab and integrations recognize the environment type; it does not grant permissions or select credentials on its own.

The environment name is the key used to match against variable environment scopes. If a job declares `environment:name` as `staging` while a variable is configured with scope `production`, the production variable will not be supplied to the staging job just because the two variables share the same name.

### Static and dynamic environments

Static environments usually have stable names such as `development`, `staging`, and `production`. Dynamic environments are typically created per branch or merge request, such as `review/feature-login` or `review/merge-request-42`.

Example creating a review environment by branch:

~~~yaml
deploy_review:
  stage: deploy
  script:
    - ./ci/deploy-review.sh "$CI_COMMIT_REF_SLUG"
  environment:
    name: "review/$CI_COMMIT_REF_SLUG"
    deployment_tier: development
    on_stop: stop_review
    auto_stop_in: 3 days
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

stop_review:
  stage: deploy
  script:
    - ./ci/remove-review.sh "$CI_COMMIT_REF_SLUG"
  environment:
    name: "review/$CI_COMMIT_REF_SLUG"
    action: stop
  when: manual
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
~~~

`on_stop` links the deployment job to the environment stop job. `auto_stop_in` sets an automatic expiration period for the review environment depending on the GitLab instance's capabilities and configuration. The stop job uses the same environment name and `action: stop` so GitLab records the stop action. In real pipelines, ensure the stop job can access the right review resources and has appropriate execution rules.

## Environment scope of CI/CD variables

Environment scope restricts where a CI/CD variable is made available. Scopes are configured in the GitLab UI under **Settings > CI/CD > Variables** or via the variables management API. It is not a field written directly inside the job YAML.

Common scopes:

| Environment scope | Jobs with matching environment name | Example use |
|---|---|---|
| `*` | All environments | Non-sensitive shared configuration |
| `development` | `development` environment | Development host or namespace |
| `staging` | `staging` environment | Staging host or account |
| `production` | `production` environment | Production credentials |
| `review/*` | Environments starting with `review/` | Review app endpoint or configuration |

The `*` scope is the default scope commonly used when no environment restriction is needed. Specific or wildcard scopes ensure a variable only appears in the appropriate deployment jobs. For dynamic environments, patterns like `review/*` can cover many different review names.

### Using the same variable name across multiple environments

Suppose the deploy script always reads `DEPLOY_HOST`. You can create three CI/CD variables with the same name but different environment scopes:

| Key | Example value | Environment scope |
|---|---|---|
| `DEPLOY_HOST` | dev.example.internal | development |
| `DEPLOY_HOST` | staging.example.internal | staging |
| `DEPLOY_HOST` | prod.example.internal | production |

The job does not need to change variable names per environment:

~~~yaml
deploy:
  stage: deploy
  script:
    - ./ci/deploy.sh "$DEPLOY_HOST"
  environment:
    name: staging
    deployment_tier: staging
~~~

When the job is bound to the `staging` environment, GitLab supplies the `DEPLOY_HOST` value with the matching scope. When deploying to production, the job declares the `production` environment and receives the value in the `production` scope.

This gives scripts a stable interface. Keep keys consistent across environments and verify that values are set for every scope used. If a variable is missing in the matching scope, the job may receive an empty value or another variable with a broader scope depending on configuration; do not let a pipeline silently deploy with an unsafe default value.

### Environment scope must match the environment name

The scope is matched against the environment name declared by the job, not the stage name or job name. For example:

- A `deploy` stage does not automatically cause `production`-scoped variables to appear.
- A job named `deploy_production` without `environment:name` set to `production` will not automatically receive `production`-scoped variables.
- Environment `review/feature-a` can match scope `review/*`.
- Environment `staging/eu` does not match scope `staging` unless the scope is designed to cover that name.

Establish a consistent environment naming convention before creating variables. When renaming an environment, review all environment-scoped variables and related jobs.

### Limitations when using environment-scoped variables

Environment-scoped variables are supplied to jobs bound to the corresponding environment. They are not suitable for controlling pipeline creation or deciding `rules` during pipeline creation, because these variables are not available while GitLab evaluates pipeline configuration. Do not use scoped variables to write conditions such as:

~~~yaml
deploy:
  rules:
    - if: '$PRODUCTION_DEPLOY_ALLOWED == "true"'
  environment:
    name: production
  script:
    - ./ci/deploy.sh
~~~

If `PRODUCTION_DEPLOY_ALLOWED` is declared only with the `production` scope, do not rely on it to decide whether a rule creates the job. Use `rules` based on predefined variables such as branch, tag, and pipeline source; then use environment-scoped variables inside the job to configure connections. Production permissions should also be controlled with protected environments and user permissions.

## Protected variables and protected environments

These two features protect two different layers:

| Mechanism | What does it protect? | How it works |
|---|---|---|
| Environment scope | Which job receives the variable | Supplies the variable only to environment names matching the scope |
| Protected variable | Which ref can receive the variable | Supplies the variable only to pipelines running on protected branches/tags per GitLab configuration |
| Protected environment | Who can deploy to the environment | Restricts deployment permissions and can require approvals depending on configuration |
| Masked/hidden variable | Value visibility in logs/UI | Reduces accidental value exposure, though it does not stop job code from reading the secret |

For example, `PROD_DEPLOY_TOKEN` can be given environment scope `production` and have **Protect variable** enabled. The job must then be bound to the `production` environment and the pipeline must run on an eligible protected ref to receive the variable under GitLab policy.

Protected environments are configured per environment, such as `production`. Allowed users or groups can be restricted; deployment approvals can require one or more approvers before the job executes. Protected variables do not replace protected environments: a protected variable does not restrict who has permission to click the deploy button, and a protected environment does not automatically hide every variable a job can read.

Do not assume merge request pipelines always receive protected variables. Whether variables are provided in certain MR pipeline types also depends on protected source/target branch conditions, user permissions, and project security settings. For code from forks or untrusted contributors, never provide credentials that can write to production.

## Storing credentials in CI/CD variables

CI/CD variables are suitable for configuration values and certain credentials with a clear management lifecycle. For example:

- Hostname, username, or project/namespace name.
- Access tokens with restricted scope and short expiration.
- Passwords used for a deployment service when dynamic token issuance is not yet available.
- Fingerprints or paths to separately managed certificates.

Do not place secret values directly inside `.gitlab-ci.yml`, committed `.env` files, or scripts. Create variables in **Settings > CI/CD > Variables**, restrict the environment scope, and enable appropriate protection flags:

- **Masked:** GitLab attempts to mask the value in job logs when masking requirements are met. Masking does not prevent scripts from reading or exfiltrating the value.
- **Hidden:** Hides the value after creation if supported by the GitLab instance and the variable meets requirements. Hidden does not replace access restrictions.
- **Protected:** Provides the variable only to pipelines running on protected branches/tags per policy.
- **Environment scope:** Restricts jobs by environment name.
- **Type:** Choose `Variable` or `File` depending on how the program consumes the data.

These attributes can be combined. For example, a production token can be variable-type, masked, protected, and scoped to `production`.

### File-type variables

Some credentials are file contents rather than a single string, such as SSH private keys, certificates, kubeconfigs, or cloud configuration files. With variable type `File`, GitLab writes the content into a temporary file in the job environment and sets the variable's value to the path of that file.

Example configuration in GitLab:

| Key | Type | Environment scope | Purpose |
|---|---|---|---|
| `SSH_PRIVATE_KEY` | File | staging | Private key to connect to the staging host |
| `SSH_KNOWN_HOSTS` | File | staging | Verified host keys list |
| `SSH_PRIVATE_KEY` | File | production | Dedicated private key for production |
| `SSH_KNOWN_HOSTS` | File | production | Verified host keys for production |

The job can use the paths provided by the variables:

~~~yaml
deploy_staging:
  stage: deploy
  image: alpine:3.20
  environment:
    name: staging
    deployment_tier: staging
  before_script:
    - apk add --no-cache openssh-client
    - chmod 400 "$SSH_PRIVATE_KEY"
    - mkdir -p "$HOME/.ssh"
    - cp "$SSH_KNOWN_HOSTS" "$HOME/.ssh/known_hosts"
    - chmod 600 "$HOME/.ssh/known_hosts"
  script:
    - >
      ssh -i "$SSH_PRIVATE_KEY"
      "$DEPLOY_USER@$DEPLOY_HOST"
      "deploy-release $RELEASE_VERSION"
~~~

In the example, `SSH_PRIVATE_KEY` and `SSH_KNOWN_HOSTS` are paths to temporary files. Do not run `echo "$SSH_PRIVATE_KEY"` because the variable's value is not the private key content but the filename. Do not print file contents or enable shell tracing (`set -x`) while handling credentials.

`known_hosts` should contain host keys verified through a trusted channel. Do not fetch unverified host keys on the fly inside the job and trust the connection, as doing so defeats server authentication and can open the door to man-in-the-middle attacks.

## Using secret managers and OIDC

For high-privilege credentials or those requiring frequent rotation, storing long-lived tokens in CI/CD variables can create operational overhead. If the target service supports workload identity, GitLab ID tokens can be used for OIDC authentication to exchange for short-lived per-job tokens.

Example ID token configuration skeleton:

~~~yaml
deploy_production:
  stage: deploy
  image: alpine:3.20
  id_tokens:
    CLOUD_ID_TOKEN:
      aud: https://identity.example.com
  environment:
    name: production
    deployment_tier: production
  script:
    - ./ci/exchange-oidc-token.sh "$CLOUD_ID_TOKEN"
    - ./ci/deploy-production.sh
~~~

The job receives a JWT in the `CLOUD_ID_TOKEN` variable. The identity service verifies the signature, issuer, audience, subject, and matching claims against the trust policy; if valid, the service issues temporary credentials for the job. Endpoints, audiences, and trust policies must be configured consistently on the cloud provider or secret manager side.

Do not write ID tokens or temporary tokens to logs, artifacts, or caches. Restrict audience and subject by project, ref, environment, or conditions supported by the provider. Do not accept any token with the same issuer if other workloads could obtain tokens with broader permissions.

When using external secrets integration, the job declares requests to fetch secrets according to the provider and granted identity. Retrieve only the exact secrets needed for deployment, keep credential lifetimes short, and do not store long-lived copies in the workspace.

## Separating credentials by environment

Do not reuse the same administrative account across development, staging, and production. Each environment should have its own identity and least-privilege permissions:

| Environment | Deployment identity | Suggested permissions |
|---|---|---|
| Development | ci-deploy-dev | Update development resources only |
| Staging | ci-deploy-staging | Deploy to staging and read necessary logs only |
| Production | ci-deploy-prod or dedicated OIDC role | Update designated production resources only, with auditing and approval |

Separating credentials limits blast radius if a token is exposed. Staging tokens should not have access to production. Production credentials should not be granted to test, lint, or fork pipelines.

If a project has multiple deployment teams, variables can be managed at the group or project level following ownership models. Check variable inheritance and scope to ensure child projects do not receive credentials exceeding their needs.

## Multi-environment deployment pipeline example

A pipeline can share the same script and variable keys across staging and production. Actual values are selected based on the environment scopes configured in GitLab:

~~~yaml
stages:
  - test
  - deploy

unit_test:
  stage: test
  script:
    - ./ci/test.sh

deploy_staging:
  stage: deploy
  environment:
    name: staging
    deployment_tier: staging
  script:
    - ./ci/deploy.sh "$DEPLOY_HOST" "$DEPLOY_USER"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

deploy_production:
  stage: deploy
  environment:
    name: production
    deployment_tier: production
  script:
    - ./ci/deploy.sh "$DEPLOY_HOST" "$DEPLOY_USER"
  rules:
    - if: '$CI_COMMIT_TAG'
      when: manual
    - when: never
  resource_group: production
~~~

In GitLab Settings, configure `DEPLOY_HOST`, `DEPLOY_USER`, and corresponding credentials for the `staging` and `production` environment scopes. The staging job receives only the staging value set; the production job receives the production value set. `resource_group: production` serializes production deployments within the same project to avoid two jobs modifying the environment simultaneously.

This example only illustrates branch/tag conditions. To deploy safely to production, protect release tags, restrict deploy permissions on the protected environment, and enable approvals if required by workflow policy. `when: manual` introduces a manual action, but on its own it does not guarantee that the person clicking the button has production authorization.

## Controlling deployment conditions and permissions

A deployment job should be controlled across multiple layers:

1. **Pipeline rules:** create jobs only on permitted branches, tags, or pipeline sources.
2. **Protected refs:** restrict who can push or create tags used for releases.
3. **Environment scope:** supply matching variables only for the job's environment.
4. **Protected variables:** restrict credentials to protected refs.
5. **Protected environments:** restrict who is allowed to deploy and require approvals if needed.
6. **Runners:** use dedicated runners or runners with a trust level matching the credentials the job receives.
7. **Secret manager/OIDC:** issue short-lived permissions restricted by workload claims.
8. **Audit:** record commit, pipeline, deployer, environment, and artifact version.

Do not treat `rules` as the sole security boundary. Code in a job can be modified in the same repository and can read every variable supplied to the job. Permissions must be enforced at the project, protected refs, environment, Runner, and target system levels.

## Common risks and prevention

### Environment name does not match scope

The job declares `environment:name` as `prod` while the variable has scope `production`, so the variable is not supplied as expected. Standardize environment names and check wildcard scopes before deploying.

### Production variable has `*` scope

Production credentials given scope `*` can be supplied to many jobs that do not require production access. Change the scope to `production`, enable protected, and check where variables are inherited.

### Using environment-scoped variables in rules

Environment-scoped variables are unavailable during the phase when GitLab evaluates `rules`. Use predefined variables to select jobs; use environment scope to supply configuration when the job runs.

### Enabling only masked and assuming secrets are safe

Masking only reduces accidental exposure in logs. Malicious scripts can still read and exfiltrate secrets. Do not supply sensitive credentials to pipelines from untrusted code; restrict Runners and token permissions.

### Using the same key across all environments

If values are not separated by environment scope, jobs may receive the wrong host or credentials. Use specific scopes for each environment and verify with a test job that does not print secrets.

### Private keys exposed through logs or artifacts

Do not print file variables or file contents, do not save `.ssh` directories into artifacts, do not cache directories containing credentials, and disable shell tracing while handling secrets. If exposed, revoke or rotate the key and audit where copies were stored.

### Untrusted runners receiving production credentials

Shared runners can serve multiple projects and workloads. Use dedicated runners, restrict projects/tags, and limit network access; do not mount host sockets or sensitive mounts for jobs that may execute untrusted code.

### Production jobs running concurrently

Two parallel deployments can overwrite state or deploy out of order. Use `resource_group` per environment and review the project's auto-cancel/concurrency policies.

### Long-lived tokens not being rotated

Prefer OIDC or a secret manager to issue short-lived tokens. If forced to use tokens stored in CI/CD variables, restrict scope, set expiration dates, schedule rotation, and revoke immediately when owners or usage change.

## Process for setting up variables and credentials

When adding a new deployment environment, follow this order:

1. Define a clear environment name and deployment tier in `.gitlab-ci.yml`.
2. Identify non-sensitive configuration variables and required credentials for the environment.
3. Create CI/CD variables with an environment scope matching the exact environment name.
4. Use File type for private keys, certificates, or file-based configurations.
5. Enable `protected` for credentials used only on protected refs; enable `masked`/`hidden` if appropriate for the value type and GitLab version.
6. Configure the protected environment, allowed deployers, and approvals.
7. Choose OIDC/secret manager if short-lived credentials can be issued.
8. Verify Runners, network policies, and permissions on the target system.
9. Test with limited-privilege credentials; confirm the job receives the right scope without printing secrets.
10. Test failure cases: wrong environment, unprotected ref, and unauthorized user.
11. Document ownership, expiration, and rotation/revocation procedures for credentials.

## Key takeaways

- `environment:name` links a job to an environment and serves as the basis for GitLab to apply environment-scoped variables.
- Environment scope limits which jobs receive a variable; scopes can be `*`, an exact name, or a wildcard such as `review/*`.
- Environment-scoped variables are unavailable when GitLab evaluates `rules` during pipeline creation.
- Protected variables restrict which refs can receive credentials; protected environments restrict who can deploy.
- Masked/hidden flags reduce the risk of displaying secrets but do not prevent scripts from reading or sending secrets out.
- File-type variables provide paths to temporary files; do not treat the variable value as the file content itself.
- Prefer separate identities per environment and short-lived credentials via OIDC/secret managers.
- Use `resource_group` to serialize deployments to the same environment.
- Never grant production credentials to pipelines from forks or untrusted code.

## Self-check questions

1. Which job attribute is environment scope matched against, and how does it differ from stage name?
2. Why should production credentials not be placed under scope `*`?
3. Which two different layers do protected variables and protected environments protect?
4. When using a File-type variable for an SSH private key, does the variable's value in the job contain the key contents or a file path?
5. Why are environment-scoped variables unsuitable for controlling `rules`?
6. A production job uses a long-lived token in CI/CD variables. Which measures help reduce exposure duration and blast radius if the token is leaked?
