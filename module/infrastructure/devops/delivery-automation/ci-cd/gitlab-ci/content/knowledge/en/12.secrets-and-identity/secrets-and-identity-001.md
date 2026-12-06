# Storing Secrets Outside the Repository

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module guides learners through hands-on GitLab CI/CD pipeline design using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate the software delivery process securely.

Pipelines often require credentials to download private dependencies, access registries, connect to databases, or deploy applications. Data such as passwords, access tokens, private keys, signing keys, and private certificates are **secrets**. If stored directly in the repository, they can persist indefinitely in Git history, forks, local clones, logs, and artifacts even after being deleted from the latest version.

The core principle is to store secrets in a dedicated management system and grant them only to the jobs that need them, for the duration needed, and through a controlled identity. GitLab CI/CD supports managing CI/CD variables, file variables, and integrating with external secret managers. These mechanisms separate sensitive configuration from source code, though you still need to configure appropriate permissions for runners, refs, environments, and logs.

After this lesson, you will be able to classify sensitive data, store secrets outside the repository using CI/CD settings or a secret manager, configure protection attributes, use secrets in jobs without printing values to logs, and handle rotation/revocation when credentials are exposed or expire.

## 1. Distinguishing Secrets from Regular Configuration

Not every CI/CD variable is a secret. Classify variables by sensitivity level and the impact if their values are exposed:

| Data type | Examples | Appropriate management approach |
| --- | --- | --- |
| Public or low-sensitivity configuration | `APP_ENV=staging`, output directory name, test toggle flags | Can be declared in `.gitlab-ci.yml` or regular CI/CD variables |
| Authentication credentials | Passwords, deploy tokens, API tokens, registry credentials | Store in protected CI/CD variables or a secret manager |
| Cryptographic keys | Private SSH keys, signing keys, client private keys | Secret manager or file variable with very narrow access; prefer short-lived keys when possible |
| Certificates and connection data | Client certificates, private CA bundles, database credentials | Secret manager or file variable; manage expiration and environment scope |
| Platform-issued tokens | `CI_JOB_TOKEN`, OIDC ID tokens | Use within the scope and lifetime issued by GitLab; do not store long-lived copies |

For example, `APP_ENV=staging` can be a regular configuration variable. `DEPLOY_TOKEN` might grant write access to a registry or permission to deploy an application, so it must be protected like an authentication credential. A variable with a non-sensitive name can still hold a secret; classify by the value and the permissions it grants.

### Why shouldn't secrets be stored in the repository?

A committed secret can appear in:

- Commit history and old branches/tags, even after deleting the line containing the secret in a newer commit.
- Repository pulls/forks/clones and copies on developer machines.
- Pipeline logs, debug output, error messages, or command lines.
- Artifacts, caches, test reports, container images, or release packages.
- Copies created by code search tools, backups, or external integrations.

Removing a secret from the current file does not revoke the permissions that secret grants. If a secret has been committed or appeared in logs, treat it as compromised: revoke or rotate it first, then clean up Git history and copies according to your organization's process.

## 2. Storing Secrets with CI/CD Variables in GitLab

GitLab lets you manage CI/CD variables in project, group, or instance settings. Users with appropriate permissions can create variables with a name, value, applicable environment, and protection attributes. Values are provided to jobs as environment variables or file paths, depending on the variable type.

The UI path is typically under **Settings > CI/CD > Variables** in a project. Groups and instances can also manage variables at their respective scopes. Section names may vary slightly depending on your GitLab version and user permissions.

For example, an administrator creates the following variables in GitLab Settings without writing the actual values into `.gitlab-ci.yml`:

| Key | Example purpose | Recommended settings |
| --- | --- | --- |
| `STAGING_DEPLOY_TOKEN` | Staging deployment token | Masked, hidden if supported, environment scope `staging` |
| `PROD_DEPLOY_TOKEN` | Production deployment token | Masked, hidden, protected, environment scope `production` |
| `REGISTRY_PASSWORD` | Private registry credential | Masked, protected if used only on protected refs |
| `SSH_PRIVATE_KEY` | SSH key used for deployment | Type `File`, protected, narrow environment scope |

The job only references the variable name:

```yaml
deploy-staging:
  stage: deploy
  environment:
    name: staging
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - ./scripts/deploy.sh --environment staging
```

The script can read `STAGING_DEPLOY_TOKEN` from the environment when authentication is needed. You should never write token values into the YAML file. If a variable is missing from the job environment, check the variable scope, protected ref status, environment scope, and the permissions of the user who triggered the pipeline.

### Project, group, and instance variables

Choose the smallest scope that meets your needs:

- **Project variable** serves only a single project. This is usually the best choice when a secret is used by only one application.
- **Group variable** can be shared across projects in a group. Use it only when those projects share the same trust level and genuinely need the same credential.
- **Instance variable** has a broader scope and is controlled by instance administrators. Avoid placing high-privilege credentials at the instance level if only a few projects need them.

When multiple sources declare the same key, GitLab applies CI/CD variable precedence rules. Therefore, do not assume that a group or project variable always overrides a variable passed into the pipeline. Restrict who can pass pipeline variables and choose clear variable names to prevent unintended overrides.

## 3. Protection Attributes of CI/CD Variables

GitLab provides attributes that restrict how and where a variable is used. They solve different problems, so choose an appropriate combination.

| Attribute | Effect | Limitations to understand |
| --- | --- | --- |
| Masked | Attempts to hide the literal value in job logs | Does not stop scripts from reading or exfiltrating the secret; does not guarantee masking of transformed or split values |
| Hidden | Hides the value from being viewed again in the UI after saving, if supported by version and conditions | Does not stop jobs from receiving and using the secret; does not replace masked or protected |
| Protected | Provides the variable only in protected ref contexts per GitLab rules | Requires proper protected branch/tag configuration; does not automatically restrict all pipeline types or all environments |
| Environment scope | Restricts the variable by the job's environment name | The job must declare an environment matching the scope; scope does not replace environment access permissions |
| Variable type `File` | Stores the content in a temporary file and sets the variable to that file's path | Jobs can still read and leak the contents; you must protect the file and avoid uploading it as an artifact |

### Masked is not a complete security boundary

Masking reduces the risk of a value appearing directly in logs, but the job still receives the secret as a variable or file. Malicious code or modified scripts can send the value over the network, write it to an artifact, encode it before printing, or embed it in an error message. Thus, masking is an accidental-leak mitigation layer, not a trust boundary.

Masked values must satisfy GitLab's formatting requirements. If GitLab rejects enabling Masked, check the value's length, characters, and format for your version; do not weaken requirements just to mask an arbitrary string. For multiline secrets such as private keys, consider variable type `File` or a secret manager.

### Protected restricts by ref

Protected variables are designed for protected branches and tags. For example, production credentials should only be provided to jobs on protected release branches or tags. If a pipeline runs on an unprotected branch, the variable may not be available in the job.

Some GitLab configurations allow adjusting whether protected variables are exposed to merge request pipelines. This is a critical security decision: a merge request from a fork or untrusted code could modify the script to extract the secret. Only enable this if you fully understand the permission model, merge request sources, and code trust level.

### Environment scope

Environment scope separates credentials by environment. For instance, `STAGING_DEPLOY_TOKEN` applies only to the `staging` environment, while `PROD_DEPLOY_TOKEN` applies only to `production`. The job must declare an `environment:name` matching the scope for the variable to be injected as configured.

Scopes can use wildcards according to GitLab rules. Avoid `*` scope for production secrets if only one environment needs them. Remember that environment scope controls variable injection by environment name; who is allowed to deploy still needs to be enforced through protected environments, approvals, and project permissions.

## 4. Using File Variables for Keys and Certificates

Some secrets are multiline or required by tools as files, such as SSH private keys, certificates, or client configurations. With variable type `File`, GitLab writes the variable's contents to a temporary file inside the job and sets the variable's value to the path of that file.

For example, create the variable `SSH_PRIVATE_KEY` with type `File` in **Settings > CI/CD > Variables**. A job can use the variable path as follows:

```yaml
deploy-over-ssh:
  stage: deploy
  variables:
    GIT_STRATEGY: fetch
  script:
    - chmod 600 "$SSH_PRIVATE_KEY"
    - ssh -i "$SSH_PRIVATE_KEY" -o StrictHostKeyChecking=yes deploy@staging.example.invalid "./deploy.sh"
```

In this example, `$SSH_PRIVATE_KEY` is the path to the temporary file, not the private key content itself. `chmod 600` restricts read/write permissions to the owner on Unix systems. `StrictHostKeyChecking=yes` requires verifying a trusted host key; manage `known_hosts` via secure configuration rather than disabling host key checking just to make the SSH command succeed.

After the job finishes, GitLab/Runner manages the file lifecycle according to the execution mechanism. Do not copy secret files into the project directory, artifacts, or cache. If a script creates a copy, delete it within the same job and ensure its contents are not printed to logs. A File variable is still exposed to the job process; a malicious job can read it.

## 5. Fetching Secrets from an External Secret Manager

For larger systems, secrets are typically stored in a dedicated service such as HashiCorp Vault, a cloud secret manager, or an organization's key management platform. GitLab can integrate with supported providers so jobs fetch secrets at runtime.

Benefits of a secret manager:

- Centralized storage and access control.
- Auditing of access, versions, and secret changes.
- Policy-based rotation and revocation support.
- Issuing short-lived credentials or dynamic secrets instead of using a long-lived static token.
- Separating access permissions by project, environment, workload identity, or job identity.

### Using workload identity instead of long-lived bootstrap secrets

A secure integration approach uses OpenID Connect (OIDC) ID tokens issued by GitLab to the job. The job presents the token to the secret manager; the provider verifies the issuer, audience, and claims before deciding whether to issue the secret. When configured properly, the pipeline does not need to store a long-lived password to log into the secret manager.

```mermaid
sequenceDiagram
    participant J as GitLab job
    participant G as GitLab OIDC
    participant S as Secret manager
    participant A as Application/service
    J->>G: Request ID token with audience
    G-->>J: Issue short-lived token
    J->>S: Send token for workload authentication
    S->>S: Verify issuer, audience, and claims
    S-->>J: Issue secret or short-lived credential
    J->>A: Use secret to authenticate
```

Example of declaring an OIDC ID token in a job:

```yaml
deploy-production:
  id_tokens:
    VAULT_ID_TOKEN:
      aud: https://vault.example.invalid
  secrets:
    DEPLOY_PASSWORD:
      vault: production/deploy/password@ops
      token: $VAULT_ID_TOKEN
  script:
    - ./scripts/deploy.sh
```

This is an example of integrating GitLab with Vault; the secret path, mount/engine, policy, audience, and authentication configuration must match your actual Vault setup. By default, secrets are injected into the job as file variables in supported configurations; when a direct string is required, you can configure `file: false` if appropriate. Do not print OIDC tokens or secret contents to logs.

On the secret manager side, allow only the expected issuer/audience and bind appropriate claims such as project, namespace, ref, or environment according to platform capabilities. Do not accept a token solely because its signature is valid; restrict which workloads can access each path. If a job from an experimental branch can fetch production credentials, the secret manager policy is too broad.

## 6. Restricting Job Identity and Permissions

A secret is only safe when the job receiving it is trustworthy. A pipeline can run arbitrary scripts from the repository, so anyone with permission to edit `.gitlab-ci.yml` or called scripts can influence the secrets a job receives.

Apply the following measures:

1. Grant secrets only to the jobs that truly need them; do not place production credentials at the instance level if only one project uses them.
2. Separate staging and production credentials; use environment scopes and protected environments to restrict who can deploy.
3. Use protected variables for protected refs; carefully evaluate pipelines from forks and untrusted merge requests.
4. Restrict who can edit CI configuration, manage variables, and run pipelines with custom variables.
5. Scope the permissions of deploy tokens, registry tokens, database accounts, and cloud roles to the actions required.
6. Prefer short-lived tokens, OIDC federation, and dynamic credentials over non-expiring static credentials.
7. Separate runners with production access from runners executing untrusted code; do not share privileged runners across all pipelines.

### Pipeline variables and override risks

Users with appropriate permissions can pass pipeline variables when triggering a pipeline. GitLab applies precedence rules when multiple sources declare the same name. If a critical variable is overridden, the job may receive an unexpected value.

For selection parameters such as environment or test mode, prefer typed pipeline inputs with lists of allowed values when supported by your GitLab version. Restrict who can pass pipeline variables to the minimum appropriate role. Never use a free-form user-supplied input variable to choose credentials or bypass production controls.

### `CI_JOB_TOKEN` and GitLab-issued tokens

GitLab provides `CI_JOB_TOKEN` inside a job for certain operations authenticating against GitLab and permitted resources. This token has a lifetime tied to the job and permissions limited by GitLab policies. When using it, configure appropriate job token permissions/allowlists and grant access only to the required projects.

Do not store `CI_JOB_TOKEN` in CI/CD variables or artifacts. Do not treat this token as a credential usable across all APIs; permitted scopes and endpoints vary by version, project configuration, and operation type. Use dedicated tokens or OIDC for external integrations when appropriate, with minimal permissions and short lifetimes.

## 7. Where Secrets Can Accidentally Leak

Even when secrets are stored outside the repository, a job can still leak them. Areas to check:

| Leak vector | Examples | Mitigation |
| --- | --- | --- |
| Job logs | `echo "$DEPLOY_TOKEN"`, enabling shell trace or debug trace | Do not print values; avoid `set -x` around commands using secrets; restrict log access |
| Command line/process list | Passing a token as an argument like `--password secret` | Use file descriptors, file variables, or protected stdin/config mechanisms if supported by the tool |
| Artifacts | Copying `.env`, private keys, or configs containing passwords into artifact directories | Review `artifacts:paths`, upload only needed outputs, and exclude sensitive files |
| Cache | Caching an entire home directory containing credentials or config files | Cache only dependency directories; never cache credentials, keys, or directories containing secrets |
| Container images | Passing secrets via Dockerfile `ARG`, `ENV`, or layers during build | Use builder/registry secret mechanisms; do not bake credentials into images |
| Reports and notifications | Attaching request headers or environment variables to test reports | Redact sensitive data before generating reports |
| Network | Scripts sending secrets to untrusted endpoints | Restrict egress, verify TLS, and call only permitted services |
| Workspace | Copying secret files into the repository or shared directories | Use file variables/secret mounts and clean up temporary copies |

A safer example is using the variable in a command without printing it:

```yaml
publish-package:
  script:
    - npm config set //registry.example.invalid/:_authToken "$NPM_PUBLISH_TOKEN"
    - npm publish
    - rm -f .npmrc
```

This example still requires checking the `.npmrc` location, workspace permissions, and tool logging behavior. Even better, use a temporary configuration file with restricted permissions, ensure it is not uploaded as an artifact or cache, and delete it upon completion. Do not enable shell tracing for script sections handling secrets.

## 8. Rotation, Expiration, and Revocation

Secrets need a clear management lifecycle. A long-lived credential that is never rotated becomes a liability if copied or if staff change roles.

- **Create:** generate credentials in the target system or secret manager using the least privilege required.
- **Store:** enter them into CI/CD variables or the secret manager over a secure administrative channel; never commit them to the repository.
- **Grant:** restrict which projects, environments, refs, jobs, and runners are allowed to use them.
- **Track:** record the owner, purpose, creation date, expiration date, and where each secret is used.
- **Rotate:** create a new credential, update the distribution point, verify pipelines succeed, and then revoke the old credential following your cutover procedure.
- **Revoke:** revoke immediately when exposure is suspected, an account no longer needs access, or a security incident occurs.
- **Verify:** inspect logs, artifacts, caches, and repository history to remediate exposed copies; remember that deleting from Git does not replace revocation.

For expiring tokens, schedule replacement ahead of the expiration date and configure alerts before tokens expire. For dynamic secrets, shorten lifetimes and scope access to the job duration. Never let a deployment job depend on an individual employee's personal credential.

## 9. Diagnosing When a Job Does Not Receive a Secret

When a job reports an empty variable, missing file, or authentication failure, check in this order:

1. **Key name:** does the job reference the exact spelling and case of the variable?
2. **Scope:** was the variable created at the project, group, or instance level; is the current project within that scope?
3. **Protected:** is the pipeline running on a protected ref; is the variable marked protected?
4. **Environment scope:** does the job declare an `environment:name` that matches the variable's scope?
5. **Variable type:** is it a Variable or File; if File, does the script treat the value as a file path?
6. **Precedence:** does a pipeline variable or job-level variable override the same key?
7. **Secret manager:** do the OIDC audience, issuer, claims, policy, and secret path match; is the token still valid?
8. **Access permissions:** are the triggering user, runner, and job permitted to use the variable/secret in that context?

Do not print the variable value to "check if it's right." You can verify that a variable exists without exposing its contents:

```yaml
check-secret-presence:
  script:
    - test -n "${DEPLOY_TOKEN:-}" || { echo "DEPLOY_TOKEN is not available"; exit 1; }
    - echo "DEPLOY_TOKEN is available"
```

For a File variable, check the path and readability without printing the content:

```yaml
check-key-file:
  script:
    - test -n "${SSH_PRIVATE_KEY:-}" || { echo "SSH_PRIVATE_KEY path is missing"; exit 1; }
    - test -f "$SSH_PRIVATE_KEY" || { echo "Key file does not exist"; exit 1; }
    - test -r "$SSH_PRIVATE_KEY" || { echo "Key file is not readable"; exit 1; }
```

The examples above use POSIX-style shell; Windows runners require the corresponding check syntax. Do not use `cat`, `env`, `printenv`, or `set` to print secret contents into logs.

## 10. Pipeline Secrets Design Checklist

- Secrets are not stored in `.gitlab-ci.yml`, source code, Dockerfiles, committed `.env` files, or test fixtures.
- Each secret has a clear owner, purpose, permissions, scope, and lifecycle.
- CI/CD variables have appropriate masked/hidden/protected/environment scope settings; the limits of each attribute are understood.
- Multiline or file-based secrets are stored as File variables or in a secret manager, never copied into artifacts/caches.
- Jobs receive only the secrets they need; staging and production use separate credentials.
- Pipelines from forks/MRs and untrusted runners cannot access production secrets.
- OIDC/dynamic credentials are preferred; token permissions and lifetimes are limited.
- Logs, artifacts, caches, images, and reports do not contain secrets; debug tracing is enabled only after risk evaluation.
- A rotation/revocation process and incident response plan exist for committed or leaked secrets.

Storing secrets outside the repository is the first step in protecting credentials. A secure pipeline must also control who can modify jobs, which jobs receive secrets, which runners execute code, and what data is retained after a job finishes. When these boundaries are clearly designed, CI/CD can automate builds and deployments without turning repositories or logs into long-term credential stores.
