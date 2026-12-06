# Connecting Secret Managers Based on GitLab and Target System Capabilities

CI/CD pipelines often need tokens to access registries, passwords to run migrations, package signing keys, or credentials to deploy. Putting these values in the repository or writing them directly inside `.gitlab-ci.yml` exposes them in Git history, logs, and configuration copies. A secrets manager centralizes storage, authorization, auditing, and credential rotation.

GitLab CI/CD can retrieve secrets from external providers using the `secrets` keyword. Official integrations support HashiCorp Vault, AWS Secrets Manager, Azure Key Vault, and Google Cloud Secret Manager. These integrations use OpenID Connect (OIDC) ID tokens to authenticate jobs. For other systems that support OIDC, a job can use an ID token directly to exchange for short-lived access via the provider's API or CLI.

This lesson guides you on selecting an integration model based on existing infrastructure, configuring least-privilege permissions, and verifying that secrets are delivered only to the jobs that need them.

## 1. Distinguishing CI/CD Variables from External Secret Manager Secrets

A CI/CD variable is supplied to a job by GitLab based on project, group, or instance settings. It can hold ordinary configuration or a secret. An external secret is stored in a dedicated vault system and must be explicitly requested by a job via the `secrets` keyword.

| Criterion | CI/CD variable | External secret |
| --- | --- | --- |
| Where value is stored | GitLab CI/CD settings | Vault or a cloud provider's secrets management service |
| How a job receives it | Provided by GitLab per variable scope and conditions | Job declares the required secret under `secrets` |
| Authentication | Per GitLab permissions and policies | Typically uses an OIDC ID token or IAM role/workload identity |
| Authorization | Protected, masked, environment scope, and variable management permissions | Policies, roles, IAM, and identity claim conditions |
| Audit and lifecycle | Per GitLab's variable management capabilities | Per the secret manager's audit, versioning, rotation, and policy features |

Not every variable needs to move to a secrets manager. Non-sensitive values such as registry names, environment names, or feature flags can remain CI/CD variables. Passwords, private keys, access tokens, and credentials with system access should be stored in an appropriate secrets manager.

## 2. How GitLab Fetches Secrets Using OIDC

OIDC lets a job prove its identity to the target system without storing a long-lived password inside GitLab. General flow:

1. The job declares `id_tokens` and specifies an audience (`aud`) for the target service.
2. GitLab issues a short-lived JSON Web Token (JWT) ID token to the job.
3. The job or GitLab Runner sends the token to the target service according to the integration mechanism.
4. The target service checks the issuer, signature, audience, lifetime, and claims bound in its trust policy.
5. If the identity is valid, the service grants temporary access or credentials per its role/policy.
6. GitLab Runner uses that authorization to fetch only the secrets requested by the job.
7. The secret is provided to the job as a file or variable value depending on configuration.

~~~mermaid
sequenceDiagram
    participant J as GitLab Job
    participant G as GitLab CI/CD
    participant R as GitLab Runner
    participant S as Secrets Manager
    J->>G: Declare id_tokens and secrets
    G->>J: Issue ID token with audience
    R->>S: Authenticate using ID token
    S->>S: Verify issuer, aud, and claims
    S-->>R: Grant short-lived access
    R->>S: Read secret per policy
    S-->>R: Return secret value
    R-->>J: Provide file or variable to job
~~~

Crucially, the secrets manager must trust GitLab's exact identity and restrict permissions for that identity. Checking only the issuer is not enough. You should also constrain project or namespace, protected ref, deployment environment, and audience so a token from another pipeline cannot assume the same role.

## 3. The `secrets` Keyword and How GitLab Delivers Values

`secrets` is a job-level keyword. Each subkey is the variable name the job will use, while the nested configuration specifies the provider and the secret to fetch.

General example:

~~~yaml
deploy:
  stage: deploy
  id_tokens:
    DEPLOY_ID_TOKEN:
      aud: https://secrets.example.com
  secrets:
    DEPLOY_CONFIG:
      # Provider-specific configuration goes here.
      file: true
  script:
    - ./scripts/deploy.sh
~~~

This illustrates the structure, not a complete configuration for a specific provider. Provider names and required fields differ across Vault, AWS, Azure, and GCP.

### Secrets are delivered as files by default

By default, `secrets:file` is `true`. GitLab Runner writes the secret value to a temporary file; the environment variable named under `secrets` holds the path to that file. For instance, if a secret is named `DATABASE_PASSWORD`, the script receives `$DATABASE_PASSWORD` as a file path, not the raw password string.

~~~yaml
database-migration:
  stage: deploy
  secrets:
    DATABASE_PASSWORD:
      # Provider block is configured in an actual job.
      file: true
  script:
    - ./scripts/migrate.sh --password-file "$DATABASE_PASSWORD"
~~~

If software needs the value directly in an environment variable, set `file: false` inside the secret's configuration:

~~~yaml
secrets:
  DATABASE_PASSWORD:
    # Provider block is configured in an actual job.
    file: false
~~~

Prefer file delivery when tools accept paths to certificates, private keys, or configuration files. Use `file: false` only when a program strictly requires the direct value. Regardless of format, never print secret contents to logs.

### Only jobs that need a secret should request it

There is no need to declare secrets globally for the entire pipeline. Place `secrets` inside the exact job that uses it. A build job that does not need a production password should not receive it. Explicit per-job declarations shrink the access surface and help reviewers see which jobs handle sensitive data.

GitLab documentation currently lists official external secret integrations under the Premium and Ultimate tiers; OIDC ID tokens have broader availability. Check your tier, GitLab version, and Runner version before choosing an integration. The built-in AWS Secrets Manager integration requires GitLab Runner 18.3 or later.

## 4. Choosing a Secret Manager Based on Target Infrastructure

| Target platform | Suitable secret manager | Typical identity mechanism |
| --- | --- | --- |
| Self-managed or multi-cloud infrastructure | HashiCorp Vault | JWT/OIDC auth, Vault roles and policies |
| AWS | AWS Secrets Manager | Runner IAM role or OIDC role assumption |
| Microsoft Azure | Azure Key Vault | Federated identity credential via OIDC |
| Google Cloud | Google Cloud Secret Manager | Workload Identity Federation |
| Other systems with OIDC | Provider's secrets manager or API | Job exchanges ID token directly for short-lived access |

Prefer a secret manager your organization already operates with established authorization, auditing, backup, and rotation processes. Avoid standing up a new system solely to store one token if an existing platform already meets your needs. If the target system does not support OIDC, evaluate short-lived credentials, an intermediary broker, or a managed integration mechanism; do not default to storing long-lived credentials in YAML.

## 5. Connecting HashiCorp Vault

Vault fits well when an organization needs centralized secrets management, path-based authorization, and multi-environment sharing. GitLab integrates with Vault via JWT authentication. Before declaring jobs, a Vault administrator must configure the auth method, policies, and roles.

### Preparing Vault

Conceptually, the Vault-side setup requires:

- Enabling the JWT auth method.
- Configuring the OIDC discovery URL pointing to your GitLab instance so Vault can verify tokens.
- Creating a policy permitting reads only on necessary paths, such as an application's staging secrets.
- Creating a role binding the policy and constraining claims such as project, namespace, protected ref, or environment.
- Providing the GitLab job with connection details such as the Vault URL and allowed role.

Example policy granting read-only access to a KV v2 secret subtree:

~~~hcl
path "ops/data/myapp/staging/*" {
  capabilities = ["read"]
}
~~~

Do not grant read access to the entire vault if a job only needs a few secrets. Production roles should be separated from staging roles so an experimental pipeline cannot read production credentials.

### Declaring a job to read secrets from Vault

~~~yaml
variables:
  VAULT_SERVER_URL: https://vault.example.com
  VAULT_AUTH_ROLE: myapp-staging
  VAULT_AUTH_PATH: jwt

deploy-staging:
  stage: deploy
  environment:
    name: staging
  id_tokens:
    VAULT_ID_TOKEN:
      aud: https://vault.example.com
  secrets:
    DATABASE_PASSWORD:
      vault: myapp/staging/database/password@ops
      token: $VAULT_ID_TOKEN
      file: true
  script:
    - ./scripts/migrate.sh --password-file "$DATABASE_PASSWORD"
    - ./scripts/deploy-staging.sh
~~~

In the shorthand `path/field@mount`:

- `myapp/staging/database` is the secret path.
- `password` is the field holding the value.
- `ops` is the mount path of the secrets engine.
- If no engine is specified, GitLab Runner defaults to KV version 2.

`VAULT_SERVER_URL`, `VAULT_AUTH_ROLE`, and `VAULT_AUTH_PATH` are routing/role-selection values, not secrets. The ID token is issued with an audience matching Vault's trust configuration. If using Vault Enterprise or HCP Vault, you may also need to configure a namespace.

## 6. Connecting AWS Secrets Manager

AWS Secrets Manager stores secrets by name or ARN, holding either a single string or a multi-field JSON payload. GitLab integrates with AWS using the Runner's IAM role or OIDC to assume a temporary role. With OIDC, the IAM role's trust policy must trust the GitLab issuer and constrain the audience and appropriate project/ref claims.

Example using OIDC:

~~~yaml
variables:
  AWS_REGION: us-east-1
  AWS_ROLE_ARN: arn:aws:iam::123456789012:role/gitlab-secrets-role

database-migration:
  stage: deploy
  id_tokens:
    AWS_ID_TOKEN:
      aud: sts.amazonaws.com
  secrets:
    DATABASE_PASSWORD:
      aws_secrets_manager:
        secret_id: myapp/staging/database
        field: password
      file: true
  script:
    - ./scripts/migrate.sh --password-file "$DATABASE_PASSWORD"
~~~

`AWS_REGION` specifies the region holding the secret; `AWS_ROLE_ARN` is the IAM role to assume. `secret_id` names the secret to read, while `field` picks an inner field if stored as JSON. When no version is specified, the integration fetches the current version by AWS default; you can specify a version stage or version ID when releases require a pinned version.

AWS Secrets Manager can also use an IAM role attached to the GitLab Runner. For Kubernetes executors or autoscaling setups, verify the role is attached to the Runner manager per GitLab's instructions; attaching a role only to the job execution pod may not suffice because secret resolution is handled by the Runner manager.

## 7. Connecting Azure Key Vault

Azure Key Vault fits organizations using Microsoft Entra ID and Azure. Configuration typically requires:

- Key Vault URL.
- Client ID of the associated application or managed identity.
- Tenant ID.
- A federated identity credential trusting the issuer and audience of the GitLab ID token.
- Appropriate secret-read permissions on the Key Vault.

Example:

~~~yaml
variables:
  AZURE_KEY_VAULT_SERVER_URL: https://my-vault.vault.azure.net
  AZURE_CLIENT_ID: 11111111-2222-3333-4444-555555555555
  AZURE_TENANT_ID: aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee

deploy-staging:
  stage: deploy
  id_tokens:
    AZURE_JWT:
      aud: https://gitlab.com
  secrets:
    DATABASE_PASSWORD:
      token: $AZURE_JWT
      azure_key_vault:
        name: DATABASE-PASSWORD
        version: 00000000000000000000000000000000
      file: true
  script:
    - ./scripts/deploy.sh --password-file "$DATABASE_PASSWORD"
~~~

The audience in this example is an illustrative value for GitLab.com. For GitLab Self-Managed or custom federated credential setups, the audience must match the exact value registered in Azure. `name` is the secret name in Key Vault; `version` is the Azure-issued version ID. You can omit `version` if your workflow wants the current version and the integration supports that invocation.

## 8. Connecting Google Cloud Secret Manager

Google Cloud uses Workload Identity Federation (WIF) to trust GitLab ID tokens and exchange them for short-lived access tokens. This avoids storing long-lived service account keys in GitLab.

Google Cloud configuration steps:

1. Create a Workload Identity Pool and an OIDC Provider accepting tokens from your GitLab instance.
2. Configure the issuer and allowed audience matching your ID tokens.
3. Map GitLab claims to Google principal attributes, such as `project_id`.
4. Add attribute conditions so only authorized projects or refs can assume the identity.
5. Grant the Secret Manager Secret Accessor role to the principal on the exact secret to be read.

Example declaration in GitLab:

~~~yaml
variables:
  GCP_PROJECT_NUMBER: "123456789012"
  GCP_WORKLOAD_IDENTITY_FEDERATION_POOL_ID: gitlab-pool
  GCP_WORKLOAD_IDENTITY_FEDERATION_PROVIDER_ID: gitlab-provider

deploy-staging:
  stage: deploy
  id_tokens:
    GCP_ID_TOKEN:
      aud: https://iam.googleapis.com/projects/$GCP_PROJECT_NUMBER/locations/global/workloadIdentityPools/$GCP_WORKLOAD_IDENTITY_FEDERATION_POOL_ID/providers/$GCP_WORKLOAD_IDENTITY_FEDERATION_PROVIDER_ID
  secrets:
    DATABASE_PASSWORD:
      gcp_secret_manager:
        name: myapp-staging-db-password
        version: 1
      token: $GCP_ID_TOKEN
      file: true
  script:
    - ./scripts/deploy.sh --password-file "$DATABASE_PASSWORD"
~~~

`GCP_PROJECT_NUMBER` is the project number, not the project ID. Pool ID and provider ID must match the WIF configuration. `version` can be a specific version number or `latest` to fetch the current version. Grant principal access on the specific secret; avoid granting read access to all secrets in a project if the job needs only one.

## 9. Using ID Tokens with Systems Without Built-In Integrations

If a target system supports OIDC/JWT but lacks a built-in resolver in GitLab, the job can declare an ID token and use the provider's CLI or API to exchange the token for temporary access.

~~~yaml
fetch-external-config:
  stage: deploy
  id_tokens:
    EXTERNAL_SECRETS_TOKEN:
      aud: https://secrets.example.com
  script:
    - ./ci/fetch-secret.sh
    - ./ci/deploy.sh
~~~

The `fetch-secret.sh` script reads `EXTERNAL_SECRETS_TOKEN` from the environment, sends it to the provider's authentication endpoint per its protocol, and retrieves the needed secret. Do not write the token to log files, do not pass it via command-line arguments if tools might log command lines, and do not save temporary access tokens into caches or artifacts.

This approach requires the team to implement and maintain token-exchange logic, audience/claim checks, secret reading, and cleanup. If the provider does not support OIDC, you need another securely managed authentication mechanism; do not assume `secrets` can natively connect to every product.

## 10. Selecting the Right Secret Version and Managing Rotation

Secret managers typically store multiple versions of the same secret. Version selection impacts reproducibility and credential rotation:

| Selection strategy | When appropriate | What to control |
| --- | --- | --- |
| Current version or `latest` | When pipelines should automatically pick up new secrets after rotation | Test compatibility before advancing the current version. |
| Specific version ID | When releases must use a fixed, tested value | Update configuration when approving a new version. |
| Version stage/label | When the provider supports labels like `current` or `pending` | Define clearly when labels shift to a new version. |

A rotation workflow should follow these steps: generate a new credential, authorize it on the target system, add the new version in the secrets manager, run pipeline tests, switch the current alias/version, and revoke the old credential once stability is confirmed. Do not delete an old version before running jobs or rollback workflows no longer need it.

## 11. Protection Principles When Jobs Receive Secrets

- **Grant least privilege:** each role reads only the exact secrets and paths needed for the job.
- **Bind identity:** restrict issuer, audience, project, namespace, protected ref, and environment in trust policies.
- **Separate environments:** use separate roles and secrets for development, staging, and production.
- **Use short-lived tokens:** prefer OIDC or workload identity over long-lived access keys.
- **Request only in jobs that need them:** do not declare secrets in unrelated build/test jobs.
- **Keep file delivery default where appropriate:** use `file: true` for certificates, private keys, and data passed by file path.
- **Never write to logs:** avoid `echo`, `printenv`, shell tracing (`set -x`), and debug modes that might print variables.
- **Never store in artifacts/caches:** verify output directories, reports, and caches contain no secrets.
- **Restrict untrusted pipelines:** do not grant production access to jobs running code from forks or uncontrolled branches.
- **Monitor audit logs:** check secret read history, role identities, and rotation timestamps on the target system.

Masked variables or log masking cannot stop a script authorized to read a secret from exfiltrating the data. The real security boundary lies in which jobs receive secrets, which claims tokens carry, and what operations the target system's policies allow.

## 12. Diagnosing Secret Resolution Failures

Secrets are typically resolved before commands in `script` begin. If a job fails during secret retrieval, the log may stop at the **Resolving secrets** step. Check in this order:

1. **Provider and version:** is the integration supported by your current GitLab tier, GitLab version, and Runner version?
2. **Secret name and version:** are the path, mount, field, secret ID, key name, and version correct?
3. **Audience:** does `aud` in the ID token match the audience trusted by the provider?
4. **Issuer and signature:** does the provider recognize the right GitLab URL and OIDC discovery/JWKS endpoint?
5. **Claims and trust policy:** do the project, namespace, branch/tag, protected ref, or environment satisfy the conditions?
6. **Access permissions:** does the Vault policy, AWS IAM role, Azure role, or GCP IAM binding grant read access to that exact secret?
7. **Network connectivity:** can the Runner manager reach the provider endpoint, and are DNS and TLS certificates valid?
8. **Data format:** does the script know whether the variable holds a file path or the secret value itself?

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| `The secrets provider can not be found` | Missing provider config variables or Runner lacks resolver support | Check required configuration variables and Runner version. |
| Token rejected | Mismatched audience, issuer, lifetime, or claims | Compare `aud`, GitLab URL, and trust policy; do not print the token to debug. |
| `permission denied` or `access denied` | Role/policy lacks secret read permission or wrong path | Check permissions on the exact secret and the role used by the job. |
| Secret not found | Wrong name, path, mount, field, or version | Cross-check names in the secrets manager and provider syntax. |
| AWS reports missing role from metadata | Runner manager lacks an IAM role in instance-role setups | Attach the role to the Runner manager per AWS/GitLab docs. |
| Azure reports invalid JWT | Federated credential or audience mismatch; possibly Runner version | Check audience/issuer, Runner version, and GitLab troubleshooting docs. |
| Script fails to read password | Variable contains a file path while script treats it as a direct value | Use a file flag or set `file: false` if the app strictly requires the value. |

Never troubleshoot by printing ID tokens or secrets to logs. For diagnostics, print only provider names, role names, non-sensitive secret names, error codes, and config status; mask all tokens and credentials.

## 13. Hands-On Exercise

Pick a lab environment with Vault, AWS Secrets Manager, Azure Key Vault, or GCP Secret Manager. Create a test secret with no access to production. Configure the OIDC provider and a role allowing only one specific project/ref to read that secret.

Create a `read-staging-secret` job with `id_tokens` carrying the right audience and declare the secret under `secrets`. Keep the default `file: true`, then have the script verify the file exists and pass its path into a test program. Run the pipeline on an allowed ref and confirm the job reads the secret without printing its contents.

Next, alter one trust policy condition—such as audience or project claim—and re-run to observe the provider rejecting the token. Restore the valid condition and test restricting the role to a different path to observe a permission error. Finally, create a new version of the test secret, switch the current alias/version, and verify the pipeline receives the new version per your chosen policy.

Document the following in your team's runbook: provider, audience, role, bound claims, readable paths/secrets, version policy, required Runner network access, owner, and rotation procedure. Never write secret values or tokens into documentation.

## References

- [GitLab Docs: Use external secrets in CI/CD](https://docs.gitlab.com/ci/secrets/)
- [GitLab Docs: OIDC authentication using ID tokens](https://docs.gitlab.com/ci/secrets/id_token_authentication/)
- [GitLab Docs: HashiCorp Vault](https://docs.gitlab.com/ci/secrets/hashicorp_vault/)
- [GitLab Docs: AWS Secrets Manager](https://docs.gitlab.com/ci/secrets/aws_secrets_manager/)
- [GitLab Docs: Azure Key Vault](https://docs.gitlab.com/ci/secrets/azure_key_vault/)
- [GitLab Docs: Google Cloud Secret Manager](https://docs.gitlab.com/ci/secrets/gcp_secret_manager/)
- [GitLab Docs: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/)
