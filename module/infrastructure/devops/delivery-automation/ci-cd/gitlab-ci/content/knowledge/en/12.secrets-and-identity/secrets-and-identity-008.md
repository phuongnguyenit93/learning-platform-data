# Rotation, Revocation, and Incident Response When Secrets Are Exposed

## Objectives

After this lesson, you will be able to plan scheduled credential rotation, revoke credentials when they are no longer needed, and respond when a secret is exposed in a CI/CD workflow. You will know how to assess the blast radius, disable old credentials, issue and verify replacements, clean up traces in GitLab, and reduce the likelihood of repeat incidents.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, where you practice designing GitLab CI/CD pipelines using `.gitlab-ci.yml`. Pipelines may use registry tokens, SSH keys, database passwords, cloud access keys, and deployment service credentials. Managing these secrets is part of operating secure pipelines: you must know who owns each credential, which jobs are allowed to use it, and how to respond when a credential changes or is compromised.

## Lifecycle of a Secret

Every secret needs an owner, an intended purpose, a permission scope, a storage location, and a revocation path. A credential should never remain active indefinitely simply because pipelines keep running.

The core lifecycle consists of:

1. **Provisioning:** create the credential in the target system with least privilege and an appropriate lifetime.
2. **Storage:** place the secret in GitLab CI/CD variables or an organization-approved secret manager; never write it directly into the repository.
3. **Usage:** provide the secret only to the jobs and environments that require it.
4. **Tracking:** record the owner, creation date, purpose, last usage, and scheduled rotation date.
5. **Rotation:** issue a new credential, migrate consumers to it, verify functionality, and then revoke the old credential.
6. **Revocation:** disable the credential when it expires, is no longer needed, or shows signs of exposure.

Credentials may be personal access tokens, project/group access tokens, deploy tokens, cloud access keys, database passwords, SSH keys, or tokens issued by external systems. Each type has its own revocation interface and procedure; revocation must happen at the issuing system, followed by syncing updates wherever CI/CD consumes the secret.

## Planned Credential Rotation

Periodic rotation reduces the window during which a stolen credential can be abused. Rotation schedules should reflect sensitivity, provider-enforced lifetimes, organizational policy, and the cutover capabilities of consuming systems.

A standard rotation workflow follows these steps:

1. **Inventory consumers:** identify projects, groups, pipelines, environments, services, and operators using the credential.
2. **Issue a new credential:** generate new credentials with equivalent or narrower permissions, restricting resources and lifetime.
3. **Update storage:** replace the CI/CD variable value or secret manager reference; keep the variable name used by pipelines if appropriate.
4. **Verify consumers:** run a test job on an authorized ref/environment to confirm connections or required operations succeed.
5. **Complete cutover:** confirm no remaining consumers rely on the old credential.
6. **Revoke the old credential:** disable it at the issuing system and confirm the old credential is no longer accepted.
7. **Record:** update the owner, rotation timestamp, scope, and verification results.

During a planned rotation, target systems sometimes allow two credentials to stay active concurrently for a short window. This lets consumers transition without downtime. However, keep the old credential active only as long as necessary, restrict its permissions, and revoke it immediately once cutover is complete.

Not every system supports concurrent credentials. For a database with a single password per account, you may need to create a new account, switch the application to that account, and then disable the old account. Design your workflow around the target system's capabilities rather than assuming all secrets rotate the same way.

## Revoking When a Credential Is No Longer Needed

Revocation disables the credential at the system that issued it. Deleting the value from a GitLab variable or renaming the variable does not revoke the token at a registry, cloud provider, database, or SSH host.

Examples by credential type:

| Credential type | Where to revoke or replace | Post-revocation check |
| --- | --- | --- |
| Personal/project access token | GitLab's token management page or API, depending on token type. | Calling the API with the old token must be rejected. |
| Deploy token or registry credential | Project/group or registry that issued the token. | Attempting pull/push with the old credential must fail per revoked permissions. |
| Cloud access key | Cloud provider's IAM or identity management system. | Confirm the old key is inactive/deleted and audit logs show no successful calls. |
| Database password | Database administration or user management system. | Connections using the old password are rejected; consumers using the new one connect cleanly. |
| SSH key | Remove the public key from `authorized_keys` or the SSH access manager; revoke certificates if using an SSH CA. | Confirm the old key/certificate can no longer authenticate. |
| Signing key or certificate | Issuing/managing CA, KMS, or signing service. | Verify revocation status and key/trust replacement across consumers. |

Revocation must include dependency checks. An expired token can cause deployment or package-publishing pipelines to fail; that is a signal to confirm consumers migrated to the new credential, not a reason to keep the old credential alive indefinitely.

## When Secret Exposure Is Detected: Prioritize Containment

Treat any secret that has appeared where unauthorized parties can access it as a potentially compromised credential. Do not wait for proof of abuse before starting response actions.

Response priority order:

1. **Report the incident:** notify via your designated internal incident/security channel. Never paste the raw secret into tickets, chats, or emails.
2. **Identify type and owner:** record the credential type, issuing system, affected projects/jobs/environments, discovery time, and the person responsible for revocation.
3. **Prevent further use:** pause jobs or pipelines that could keep spreading or using the secret if needed; lock or restrict related access during remediation.
4. **Revoke or disable the exposed credential:** execute this at the target system. If possible, disable it immediately and issue replacement credentials via an emergency workflow.
5. **Check for signs of abuse:** review audit logs, API activity, logins, permission changes, registry/cloud/database access, and deployments during the exposure window.
6. **Replace in CI/CD:** update variables or secret manager references with the new credential, narrow its scope, and verify required jobs.
7. **Clean up exposure locations:** remediate commits, logs, artifacts, caches, traces, issues, or copies containing the secret after the old credential has been disabled.
8. **Monitor and close the incident:** re-run checks, confirm the old credential fails, watch for anomalous activity, and document root cause and preventive actions.

For broad-privilege or production credentials, coordinate immediately with the target system owner and security team. If the permission scope is unclear, assume the credential can access everything its current privileges allow until audits and policies prove otherwise.

## Where Secrets Can Still Persist

Removing a line from `.gitlab-ci.yml` or changing a project variable does not erase every copy already created. During investigation, list all locations that could have stored the secret:

| Location | What to check |
| --- | --- |
| Repository and Git history | Current commits, old commits, branches, tags, merge request diffs, and forks may contain the value. |
| Job traces and logs | Output from `echo`, debug commands, stack traces, verbose tools, or printed environment variables. |
| Artifacts and reports | Dotenv files, build configs, test reports, packages, or uploaded archives. |
| Cache | Cached directories or files may contain configs, credentials, or job-generated data. |
| Container images and layers | Secrets may be baked into Docker build contexts, layers, image configs, or pushed images. |
| Runners and workspaces | Temporary files, shell history, process environments, shared directories, or host logs. |
| Systems outside GitLab | Registries, cloud logs, deployment logs, tickets, chats, or downloaded copies. |

Cleaning up traces reduces the chance of someone finding the secret later, but it does not replace credential revocation. If a secret was committed, deleting the file in a newer commit does not remove it from older Git history. If history must be rewritten, coordinate with repository owners, notify users with clones/forks, and handle copies per organizational policy. Rewriting history can affect commit SHAs, merge requests, and existing clones.

Do not pass secrets into search commands, shell commands, output, or incident documents in ways that re-expose them in logs. Use approved secret scanning and incident response tools to find traces, while restricting access to scan results.

## Example: Handling a Token Committed to a Repository

Suppose a developer accidentally commits a deploy token into a configuration file. The token has permission to publish packages for the project.

**Step 1 — Revoke the old token at the issuer.** Open the project's deploy token management page or ask a Maintainer to do so. Disable the exposed token; do not just delete the line from the file.

**Step 2 — Issue a new token with least privilege.** If the job only needs to publish packages, grant only that required permission and an appropriate expiration date. Avoid granting project administration privileges.

**Step 3 — Update the CI/CD variable.** Store the new token in a project/group CI/CD variable or secret manager per policy. Use the variable name already referenced by the job, such as `PACKAGE_PUBLISH_TOKEN`, and restrict it to protected refs/environments where appropriate.

```yaml
publish_package:
  stage: publish
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - package-tool login --token "$PACKAGE_PUBLISH_TOKEN"
    - package-tool publish
```

This example only illustrates using the variable in a job. Real tools may support safer ways to accept tokens via stdin or files; prefer methods that avoid placing secrets in process arguments when available. Do not enable debug tracing on jobs handling secrets and do not print variables to logs.

**Step 4 — Verify functionality with the new token.** Run the pipeline on an authorized ref and confirm publishing succeeds. Then verify the old token is rejected in a manner that does not re-expose the value.

**Step 5 — Clean up history and copies.** Fix the config file so it contains no token, remediate commits/history per organizational procedures, and inspect job traces, artifacts, caches, forks, or downloaded copies. Notify anyone with clones if history rewriting requires them to re-sync the repository.

**Step 6 — Review permissions and root cause.** Check who can create tokens, who can run publish jobs, how the secret got committed, and how to add secret scanning or review rules to prevent recurrence.

## Configuring GitLab CI/CD to Reduce Exposure Risk

### Storage and scope restriction

Place secrets in CI/CD variables or a secret manager, never inside `.gitlab-ci.yml`. For sensitive variables, configure `masked` and `hidden` where supported by GitLab, `protected` if used only on protected refs, and environment scopes if a secret serves only one environment. These attributes lower exposure risk, though they do not protect a secret from malicious scripts authorized to use it.

Grant secrets only to jobs that genuinely need them. Restrict who can edit pipelines, run pipelines on protected refs, use protected environments, and manage CI/CD variables. Do not share one broad-privilege token across all projects when per-project or per-workload credentials can be created.

### Avoiding secrets in logs and artifacts

- Do not use `echo "$SECRET"`, `env`, `printenv`, or debug commands to dump the full environment in jobs holding secrets.
- Do not enable `CI_DEBUG_TRACE` for jobs containing secrets unless approved for incident response with output protections in place.
- Do not write secrets into dotenv reports, artifact files, caches, or image layers.
- Avoid passing secrets as command-line arguments if tools support stdin, file-type variables, or safer secret integrations.
- Do not assume masking catches every transformation, encoding, or split string. Scripts can still intentionally exfiltrate secrets even when logs are masked.

### Scanning and preventing recurrence

Enable secret detection or secret scanning appropriate for your GitLab version and project license policy. You can add pre-commit hooks and merge request checks, though client-side checks do not replace server-side enforcement. When a secret is detected, revoke the credential first before cleaning history.

Establish review processes that reject tokens, private keys, passwords, or credential-bearing config files from entering repositories. Use secret-free configuration templates such as `.env.example`, supplying real values through secret management mechanisms.

## Distinguishing Scheduled Rotation from Incident Response

| Aspect | Scheduled rotation | Exposure response |
| --- | --- | --- |
| Goal | Replace credentials before expiration or per governance cycle. | Stop exposed credentials from continuing to be used. |
| Old credential | May stay active for a brief overlap window if supported and no compromise is suspected. | Revoke/disable early; do not keep an overlap merely for cutover convenience. |
| Verification | Test consumers with the new credential before revoking the old one. | Contain, revoke, and then verify replacement credentials and consumers. |
| Traces | Update inventory and change logs. | Preserve necessary evidence, review audit logs, and then clean exposed locations. |
| Communication | Notify owners and operations teams on schedule. | Report via incident/security process, avoiding re-sharing the secret. |

Never delay revoking a credential suspected of compromise just to guarantee zero-downtime cutover. If service continuity is needed, issue replacement credentials and migrate consumers urgently while coordinating with owners to minimize disruption.

## Hands-On Exercise

1. Build an inventory entry for a test token: owner, issuing system, permissions, consuming projects/jobs, storage location, and next rotation date.
2. Generate a new credential with least privilege; update the CI/CD variable and run a test job to confirm the consumer works.
3. Revoke the old credential at the issuing system; verify the old credential is rejected while the job continues working with the new credential.
4. Simulate a fake secret (do not use real credentials) committed into a test repository; practice the incident reporting workflow and list all places that must be checked.
5. List the commits/history, job logs, artifacts, caches, runner workspaces, and image layers that might hold the fake secret.
6. Add appropriate secret scanning or review rules; confirm the pipeline configuration neither prints secrets nor puts secrets into artifacts.

Once finished, you will be able to operate the credential lifecycle from provisioning to revocation, rotate with minimal disruption, and respond methodically when a secret is exposed. Remember that deleting traces in a repository or GitLab only cleans up storage locations; revoking at the issuing system is what stops the old credential from continuing to work.
