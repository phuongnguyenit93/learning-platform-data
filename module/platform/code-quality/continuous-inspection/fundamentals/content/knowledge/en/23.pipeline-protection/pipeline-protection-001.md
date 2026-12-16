# Analysis Token Management and Least Privilege

CI pipelines often require authentication credentials to check out code, download dependencies, submit analysis results to a quality service, or update pull request (PR) statuses. These credentials are typically provided as tokens, service accounts, or platform-managed credentials. If permissions are granted too broadly, tokens are stored in a repository, or code from an untrusted PR can access secrets, a build change can become a vector for information disclosure or system compromise.

Secure token management must begin with the principle of least privilege: each credential has only the permissions required for a single task, on the exact project or repository, for the duration it is needed. A token used to submit analysis reports does not need production deployment permissions; a source-read token does not need repository administration permissions; credentials used in a PR from a fork must not be automatically shared with code outside the organization.

In continuous code quality inspection, scanners, rules, quality profiles, and quality gates can only produce trustworthy results when the pipeline is properly authenticated. Tokens must be stored, transmitted, rotated, and revoked in a controlled manner; permissions for reading code, submitting results, writing PR statuses, and administering configurations must be clearly separated.

## 1. Identifying Credential Types in a Pipeline

Not all tokens in CI serve the same purpose. Before creating credentials, list the tasks the pipeline needs to perform and identify the corresponding credentials.

| Credential type | Purpose | Permissions to consider |
|---|---|---|
| Checkout or VCS token | Clone/fetch repositories, submodules, or required Git data | Read only the exact repository and ref to be checked |
| Analysis service token | Authenticate the scanner when submitting results or fetching configuration from the quality service | Analyze/submit reports to the specific project; read configuration only when needed |
| ALM/PR integration token | Create or update status checks, comments, or decorations on PRs | Write only the permitted status type on authorized repositories/PRs |
| Registry credential | Download packages or images from a private registry | Read required packages/images; publish permissions reserved only for release jobs |
| Test infrastructure credential | Connect to databases, services, or test environments | Restricted permissions on test data and environments |
| Administrative token | Create projects, modify rules/profiles, manage licenses or users | Used only in dedicated administrative tasks, never granted to regular PR pipelines |

A platform may use the same token mechanism for multiple tasks, but credentials should still be separated by purpose and scope. If a scanner token also has project administration and quality gate modification permissions, exposing that token causes a much greater impact than necessary for a single analysis run.

### Distinguishing Read Tokens and Write Tokens

A pipeline may need to read source code and submit reports, but these two actions do not necessarily use the same permissions:

- Reading a repository: requires permissions to read source code and Git history.
- Submitting a report: requires permissions to create or update analysis results in the designated project.
- Writing PR status: requires permissions to update checks/statuses or comments on the ALM platform.
- Modifying configuration: requires permissions to manage rules, profiles, gates, or projects; usually not needed for daily analysis jobs.

Do not grant source write, merge, branch deletion, or repository administration permissions to a scanner just because the scanner needs to upload results. Verify the product's permission model and select the narrowest permissions that satisfy the task.

## 2. Applying the Principle of Least Privilege

Least privilege means an identity has only the permissions necessary to complete its assigned task. When applied to CI, access should be constrained along at least four dimensions:

1. **Action:** read-only, analyze, write status, download packages, or publish artifacts?
2. **Resource:** which repository, quality project, branch, environment, or registry?
3. **Duration:** how long does the credential live, and can it be short-lived per job?
4. **Execution context:** is the job running from a trusted branch, an internal PR, or a PR from an external fork?

For example, a PR analysis job may need to read source code and submit results to a quality project. It does not need permission to write to source branches, create releases, read production secrets, or change organization configurations. An artifact release job may need publish permissions, but those permissions should be granted separately in a protected release stage.

### Separating Identities by Task

Use separate service identities or tokens for task groups with different risk levels:

- CI analysis token.
- PR/ALM integration token.
- Registry read token.
- Test environment credential.
- Publish/release credential.
- Configuration administration identity.

Separating identities limits the blast radius when a token is compromised and allows revoking a single permission without halting the entire pipeline. It is not necessary to create one token per command; separate them along actual permission boundaries and risk profiles.

### Using Project Tokens or Service Accounts When Appropriate

If the product supports project-scoped tokens or service accounts, prefer them for pipelines instead of personal tokens carrying all of an engineer's permissions. An identity used in CI should have a clear owner, purpose, expiration, and replacement process.

Personal tokens are usually tied to the lifecycle of their creator. When that person changes teams or leaves the organization, pipelines can break or permissions may persist unexpectedly. Centrally managed service identities make auditing and rotation clearer. However, service accounts must still be permission-scoped and monitored like any other credential.

## 3. Storing Tokens in the CI Secret Store

Tokens must not be placed directly in source code, build configuration files, pipeline YAML files, Dockerfiles, scripts, or documentation. Store them in the CI platform's secret management mechanism or an organization-approved secret manager.

A suitable secret store typically supports:

- Encryption at rest and in transit.
- Access control over who or which groups can create, read, and update secrets.
- Injecting secrets into jobs according to declared scopes.
- Masking values in logs at the platform level where supported.
- Audit logs for management and access operations.
- Rotation, expiry, or integration with an external secret manager.

Log masking is an additional layer of protection, not an absolute guarantee. A script can encode, slice, or transform a token so the filter does not recognize it. Therefore, the primary rule remains not printing secrets, not enabling shell tracing in sensitive steps, and not allowing untrusted jobs to receive secrets.

### Example of Passing Secrets into a Job

The example below illustrates how to reference a CI-managed secret. The `${{ secrets... }}` syntax is only illustrative of certain platforms; replace it with the corresponding syntax and secret mechanism in your actual environment.

```yaml
jobs:
  quality-analysis:
    steps:
      - name: Run analysis
        env:
          ANALYSIS_TOKEN: ${{ secrets.ANALYSIS_TOKEN }}
        run: ./gradlew qualityScan
```

The build task or scanner must be configured to read `ANALYSIS_TOKEN` via a mechanism supported by the tool. Do not write the token value into committed `build.gradle`, `pom.xml`, `gradle.properties`, or parameters printed to logs.

### Avoiding Passing Tokens via Command Line When Safer Options Exist

Some tools accept tokens via parameters such as `-Dtoken=...`. Process arguments can appear in debug logs, process lists, or diagnostic information depending on the operating system and runner. Prefer environment variables, temporary secret files with restricted read permissions, stdin, or an official credential provider mechanism if supported by the tool.

If command-line arguments must be used, check the tool and runner documentation, do not enable echo or `set -x`, avoid printing commands after variable expansion, and delete temporary files after completion. Do not assume that the secret store automatically protects everywhere a token is forwarded.

## 4. Scoping Secrets by Job and Environment

Not every job in a pipeline needs the same set of secrets. Provide secrets only when and where they are needed.

| Job | Secrets that may be needed | Secrets to avoid granting |
|---|---|---|
| Internal source checkout | Repository read token if the default token is insufficient | Administrative or publish tokens |
| Code formatting/linting | Usually no secrets needed | Analysis tokens or production credentials if there is no upload task |
| Isolated unit tests | Usually no external credentials needed | Production secrets and administrative tokens |
| Integration tests | Environment-scoped test credentials | Credentials accessing production data |
| Analysis upload | Token to submit results to the quality project | Permissions to modify source, merge, or administer the organization |
| PR decoration | Token to write PR status/comments if needed | Permissions to write source or create releases |
| Package publish | Publish token for the designated registry | Broadly scoped scanner tokens |
| Deploy | Environment-scoped and approval-gated deployment credentials | Shared analysis tokens |

If a job only runs a formatter or offline unit tests, do not grant it secrets. Reducing the number of jobs that can read a token reduces the number of places to control and investigate during an incident.

### Separating Environments

Credentials for development, staging, and production should be separated. A token used in a test environment should not have access to production. If a pipeline has a release or deployment stage, grant credentials only after required conditions are met and authorized personnel approve according to policy.

## 5. Handling PRs from Forks and Untrusted Code

PRs from forks can contain code, build scripts, or configurations controlled by someone outside the repository. If the pipeline runs those scripts in a job with secrets, the code can read environment variables, read files in the workspace, or exfiltrate data. This is a critical risk when enabling automated PR analysis.

Principles to apply:

- Do not grant sensitive secrets to jobs executing code from forks or untrusted sources.
- Do not run PR-controlled scripts, build plugins, or tests in a context with repository write or administrative permissions.
- Use read-only default permissions for steps that fetch code when supported by the platform.
- Separate PR code execution steps from steps permitted to upload reports or update trusted statuses.
- Use approval mechanisms or trusted workflows as guided by the platform if additional permissions are needed.
- Restrict network egress, runners, and filesystem permissions for jobs processing untrusted code whenever possible.

### Do Not Turn Privileged Workflows into PR Code Runners

Some platforms have workflow events or modes that run with the target repository's permissions to process PR metadata. If using this type of workflow, do not check out and execute untrusted PR code in the same context that holds secrets or write permissions. Metadata processing and status updates can run in a trusted job, while PR build/test runs in a separate job without secrets.

If analysis results from fork code must be uploaded, use a vendor-supported architecture, such as an intermediate step that receives verified artifacts and has only limited upload permissions. Do not pass secret tokens via artifacts or caches to bridge two jobs. Artifacts can be tampered with or contain content produced by untrusted jobs; verify origin, access permissions, and integrity before use.

### When the Scanner Needs a Token for PR Analysis

Determine which actions the scanner needs the token for: downloading rules, reading metadata, submitting results, or updating the PR. If the token is only needed for uploading, do not expose it to the build or test process executing PR code. If the product does not support separating these steps, evaluate an alternative secure integration mechanism or restrict which PRs are allowed to run credentialed analysis.

## 6. API Permissions and PR Status Write Permissions

Analyzing code and updating the PR interface are two distinct actions. A token that submits reports to the quality service does not necessarily need permission to write checks/statuses on the Git platform. Conversely, a token that writes statuses does not necessarily need permission to read all source code or manage analysis projects.

When configuring integrations, determine:

- The APIs to call and specific actions (read metadata, create check, update status, create comment).
- The repositories or organizations permitted for access.
- Minimum read/write permissions under the platform's scope model.
- The integration app owner and how operations are audited.
- How the token is provisioned to CI and when it expires.

If the platform supports GitHub Apps, GitLab project/group access tokens, Azure service connections, Bitbucket repository/workspace tokens, or equivalent mechanisms, choose an identity type with an appropriate scope and review the exact product's permission documentation. Scope names and permissions vary by platform; do not copy a scope set from another system.

Do not grant organization-wide `write` permissions if only updating status on a single repository is needed. If the platform only offers broader permissions than necessary, document the limitation, minimize the number of repositories where the app is installed, and consider alternative integration approaches.

## 7. Preventing Secret Leakage via Logs, Artifacts, and Caches

Secrets can leak outside source code. Commonly overlooked places include logs, generated configuration files, test reports, crash dumps, artifacts, caches, and diagnostic information.

### Logs and Shell

- Do not use `echo`, `Write-Host`, or similar commands to print tokens.
- Avoid enabling `set -x`, verbose tracing, or debug mode in steps containing secrets.
- Do not print all environment variables during error handling.
- Do not include tokens in URLs, query strings, or error messages.
- Verify that plugins/build tasks do not log credentials when launching the scanner.

### Artifacts and Caches

- Do not upload files containing tokens, `.env` files, credential helpers, or configurations with secrets.
- Do not put secrets in cache keys; cache keys can appear in logs or metadata.
- Do not store temporary secret files inside directories collected as artifacts.
- Restrict artifact download permissions and set appropriate retention periods.
- Inspect test reports and scanner logs before sharing outside the team.

### Containers and Processes

- Do not bake tokens into Docker images or build layers.
- Do not pass secrets via build arguments if they can be saved in image history or cache.
- Mount secrets at runtime with restricted read permissions.
- Delete temporary files after use and ensure the runner is cleaned up.
- Avoid sharing workspaces between jobs with different trust levels.

A token masked in logs can still be read by another process running under the same user or on the same runner. Isolate jobs by trust level and clean up runners after execution, especially for self-hosted runners.

## 8. Token Rotation, Expiry, and Revocation

Tokens should not exist indefinitely. Rotation replaces an old credential with a new one; expiry limits how long a credential remains valid; revocation withdraws usage rights when no longer needed or when compromise is suspected.

A rotation procedure can include:

1. Identify the token, owner, usage locations, permissions, and expiration date.
2. Create a new token with the same minimal scope or narrower.
3. Store the new token in the secret store and update the exact pipelines/jobs.
4. Run a test pipeline to confirm the scanner or integration works.
5. Revoke the old token after confirming no jobs still use it.
6. Check logs/audit trails to detect any usage of the old token after the cutover time.
7. Update the inventory and next rotation schedule.

Do not revoke the old token before updating and verifying the new token if doing so disrupts running pipelines, unless the old token is suspected of compromise and requires emergency revocation. During an incident, prioritize blocking further use, then restore pipelines using new credentials.

### When Is Immediate Revocation Needed?

- The token appears in Git history, logs, artifacts, or public tickets.
- The runner or machine storing the token is compromised or lost.
- The token owner leaves the organization and personal tokens are no longer permitted.
- The token has excessive permissions or was mistakenly exposed to an untrusted source.
- There are signs of anomalous access or usage from an unfamiliar environment.
- The project or integration has stopped using the credential.

Removing a token from current files is not enough if it was ever committed or appeared in logs. Revoke/rotate the token first, then handle Git history and artifacts according to the organization's incident response process.

## 9. Preferring Short-Lived Credentials and Automated Provisioning

If the CI platform and target service support it, short-lived credentials can reduce risk compared to long-lived static tokens. For example, workload identity or OIDC allows a job to prove its identity to an external service and receive time-limited credentials.

A short-lived credential provisioning flow typically includes:

1. The runner receives a workload identity from the CI provider.
2. The runner sends a signed identity token to the configured identity provider.
3. The service verifies the required issuer, audience, repository, branch, environment, or claims.
4. The service issues a short-lived credential with restricted permissions.
5. The job uses the credential as needed; the credential expires afterward.

OIDC does not automatically make every connection secure. Trust policies must restrict the exact organization, repository, branch, workflow, and audience. If a policy accepts any repository or any branch, an untrusted job can still obtain credentials. Not all scanners or quality services support workload identity; verify compatibility.

If static tokens must be used, limit their scope, set an expiry if available, store them in a secret store, track rotation dates, and do not share them across different environments or purposes.

## 10. Testing Permissions and Behavior When Tokens Are Invalid

A secure pipeline must be tested for both valid token operation and cases where tokens are missing, expired, or lack permissions.

Scenarios to test in a test environment:

- Missing token: the job must report missing configuration without printing secrets.
- Expired or revoked token: the scanner returns a clear authentication error and does not report a passing gate.
- Read-only token: report upload or status update must fail in a controlled manner.
- Token scoped to the wrong project: cannot write reports to another project.
- PR token with only status-write permissions: cannot write source code or change repository settings.
- Secret not provided to fork PR: the workflow still runs safe checks that do not require secrets and clearly shows skipped steps.

Do not turn authentication failures into non-blocking warnings and continue as if analysis completed. If the scanner fails to upload results, the accurate status is analysis incomplete or failed per project convention. A quality gate without data must not be treated as passed.

### Distinguishing Authentication Errors and Analysis Errors

| Status | Possible cause | Handling |
|---|---|---|
| Authentication failed | Wrong, expired, revoked, or unpassed token | Check secret reference and credential status without printing values |
| Authorization denied | Valid token but missing scope or resource not granted | Verify required permissions and narrow scope to the right project |
| Project not found/access denied | Wrong project key or token lacks project permission | Check mapping and project binding |
| Upload failed | Connectivity, quota, target service, or API error | Save secret-redacted logs, retry per policy, and do not assume the gate passed |
| Analysis incomplete | Scanner did not finish or report is missing | Fix the root cause and re-run on the same commit |
| Quality gate failed | Analysis completed but quality conditions were not met | Review findings and metrics; do not alter token permissions to bypass the gate |

## 11. Credential Auditing and Inventory

An organization with many repositories typically has many tokens, integration apps, and service accounts. Without an inventory, it is hard to know which credentials are still in use, who is responsible, and where to revoke them.

The inventory should record metadata, never token values:

| Field | Example information to store |
|---|---|
| Credential ID | Secret name or identifier in the secret manager |
| Purpose | Analysis upload, source checkout, PR status, or registry read |
| Owner | Responsible team and operational contact |
| Target system | Repository, quality project, registry, or environment |
| Scope/permissions | Permitted actions and resources |
| Provisioning source | CI secret store, secret manager, or OIDC trust |
| Lifecycle | Creation date, expiry, and rotation period |
| Usage location | Pipelines/jobs or environments allowed to reference it |
| Audit | Last permission review date and change history |
| Status | Active, rotation pending, revoked, or retired |

Audit logs should help determine who created, updated, read, or revoked a credential if supported by the platform. Do not record token values in inventories or tickets. Periodically review unused tokens, excessive permissions, and secrets shared across multiple repositories.

## 12. Example: Configuring a Scanner with a Scoped Token

Suppose a Java project uses Gradle and needs to submit analysis results to a quality service. The setup should ensure the token only has analysis permissions on the designated project and is retrieved from the CI secret store.

Conceptual pipeline example:

```yaml
jobs:
  static-analysis:
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: checkout-action

      - name: Run tests and analysis
        env:
          ANALYSIS_TOKEN: ${{ secrets.QUALITY_ANALYSIS_TOKEN }}
        run: |
          ./gradlew test jacocoTestReport
          ./gradlew qualityScan
```

Action names, permissions, and secret syntax are illustrative; replace them with the mechanisms of your actual CI platform and scanner. `qualityScan` must be configured to read the token from the environment or a supported credential provider. If the scanner requires the token via another parameter, do not print the command after variable expansion.

A better design may separate tests from analysis upload:

- The test job runs PR code in an environment without the analysis token.
- The upload job runs only in a trusted context, receives verified artifacts, and has a scoped token to submit results.
- The PR status update job uses a separate credential with only check/status write permissions if needed.

This separation must match how the scanner operates and ensure artifacts cannot be tampered with by untrusted jobs. If safe separation is not possible, use an official PR integration mechanism or restrict token provisioning per organizational policy.

## 13. Token Management and Least Privilege Checklist

- [ ] A list of tokens and credentials has been established per pipeline task.
- [ ] Each token has a clear owner, purpose, target resource, and lifecycle.
- [ ] The analysis token only has required permissions on the corresponding project.
- [ ] Source read, report upload, PR status write, and administration permissions are separated where possible.
- [ ] Service accounts or project tokens are used instead of personal tokens when supported by the product.
- [ ] Secrets are stored in a secret store; they do not appear in source, build files, or logs.
- [ ] Only necessary jobs receive secrets; lint/test jobs not requiring credentials are not granted them.
- [ ] PRs from forks or untrusted code cannot read secrets or use write permissions.
- [ ] Tokens are not passed via command line, URL, artifacts, or caches when safer methods exist.
- [ ] Shell tracing, debug logs, and environment dumps are controlled in sensitive steps.
- [ ] Credentials are separated across development, staging, and production environments.
- [ ] Processes exist for expiry, rotation, revocation, and incident response on token exposure.
- [ ] OIDC/workload identity or short-lived credentials have been considered where supported.
- [ ] Missing, expired, and insufficient-permission token errors are tested; analysis incomplete is not treated as gate passed.
- [ ] Inventory and audit logs are maintained without storing token values.

Analysis token management and least privilege enable pipelines to perform their exact tasks without expanding access beyond what is needed. When credentials are separated by task, stored in a secret store, scoped by repository/project, and withheld from untrusted code, teams reduce leakage risk and limit impact during incidents. Rotation, auditing, and authentication error testing complete the control loop so continuous code quality inspection operates securely and traceably.
