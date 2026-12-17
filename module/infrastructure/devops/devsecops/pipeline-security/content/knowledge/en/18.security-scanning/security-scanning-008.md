# Protecting Credentials Used by Scanning Tools

Security scanning tools in pipelines may need access to private repositories, dependency registries, vulnerability management platforms, or SaaS analysis services. To do so, jobs may use code-read tokens, package download credentials, result submission API keys, license keys, or workload identities. These credentials can leak through logs, command-line arguments, configuration files, scan reports, or untrusted code running inside the same job.

Within **DEVSECOPS_PIPELINE_SECURITY**, **credentials used by scanning tools** must be protected under least privilege and narrow operational scope. Scanner credentials should be granted only to the exact job/step, target service, and required action—never shared with application deployment secrets. Control workflow triggers, secret injection, network permissions, output data, rotation, and auditing. Scan results themselves may contain source code, internal paths, and sensitive findings, and therefore must be protected as security data.

## 1. Identifying Which Credentials Scanning Tools Use

Not every scanner requires credentials. Before issuing any credential, pinpoint the exact service the tool must access and the required operations.

| Purpose | Possible Credential Needed | Recommended Permissions |
|---|---|---|
| Check out private repository | Source-read token or deploy key | Read-only access to the exact repository and revision being scanned |
| Download private dependencies for analysis | Registry/package feed token | Read-only access to approved packages/namespaces |
| Submit results to finding management platform | Scanner SaaS API token | Upload results solely to the designated project/repository |
| Fetch private configurations/rule packs | Token to read rule repository or policy service | Read-only access to approved rule sets |
| Authenticate scanner license | License key or service identity | Only license validation/check rights required |
| Read images to scan | Registry pull credential | Pull-only access for specific repositories/images |
| Fetch cloud metadata for configuration checks | Workload identity or read role | Read-only access to resources and metadata within scan scope |
| Post results to pull requests | Check/status update token | Write checks/status only; no merge or repository admin rights |

Maintain a credential inventory listing reference name, owner, purpose, target service, permission scope, consuming job/step, expiry, and revocation process. If you cannot explain why a scanner needs a credential or specific privilege, do not grant it until the need is verified.

## 2. Separating Scanner Credentials from Application Secrets

Credentials used for code analysis serve a distinct purpose from credentials used by applications at runtime. Scanners typically need to read source, download dependencies, or submit results. They do not need production databases, deploy tokens, artifact signing private keys, or cloud admin rights.

- Use dedicated scanner service identities/accounts rather than developer or deployment accounts.
- Separate repository-read tokens, package-read tokens, and finding-upload tokens; never combine them into a single multi-purpose token.
- Never pass application runtime secrets into scanners just to run tests or analyze source.
- When analyzing cloud configurations, use a dedicated read-only role scoped to project/account/region/resources.
- Separate permissions to read scan data from permissions to modify finding states, close issues, or bypass gates.
- Never share one organization-wide credential across every repository when platforms support per-project or per-repository credentials.

For example, a SAST job needs to read source and upload SARIF. It may need repository read access plus scan-result upload rights. It does not need registry write tokens, cloud deployment roles, or application secrets. If a scanner is compromised, credential separation limits blast radius to only the data and services it was authorized to reach.

## 3. Least Privilege and Scope Restriction

Assign permissions by exact operation rather than broad user roles. Inspect both API permissions and effective permissions in the target service.

- Checkout tokens grant read-only access to required repository contents.
- Registry tokens only read packages/images under analysis; never grant publish, delete, or admin permissions.
- Upload API tokens may submit results only to the corresponding scanner project; never allow modifying policies or managing users.
- Pull request update tokens may create required checks/statuses or comments; avoid source write and merge rights.
- Cloud scanner roles only read configurations under inspection; never permit modifying resources.
- License credentials must not double as API tokens when vendors separate the two functions.
- Bound validity duration, audience, repository, workflow, and environment whenever the auth mechanism supports them.

Periodically audit granted permissions and usage logs. Permissions unused for extended periods should be reviewed and revoked if no longer required.

## 4. Preferring Workload Identity and Short-Lived Credentials

Where CI platforms and scanner services support OIDC or workload federation, prefer exchanging short-lived identities over storing static long-lived API keys in repository settings.

Target service trust policies should constrain:

- Exact issuer of the CI platform.
- Audience dedicated to the scanner service or target API.
- Specific repository/project.
- Authorized workflow file or workflow identity.
- Valid branches, tags, or environments.
- Subject claims and supplementary claims supported by the platform.
- Short token lifetimes and read/upload-only permissions for the exact task.

Never grant ID-token request rights to every job. Only jobs connecting to federated services should receive that permission. Remember an OIDC token acts as a bearer token during its validity window; any process reading it can attempt exchange. Thus, never run untrusted pull request code inside a job authorized to request scanner tokens.

If a service lacks federation support, use a secret manager to provision short-lived tokens or dedicated narrowly scoped tokens. Define explicit rotation schedules, owners, and revocation workflows.

## 5. Storing Credentials in a Secret Manager

Store credentials inside a secret manager or CI platform-protected secret store. Never commit real values into repositories, workflow files, Dockerfiles, scripts, manifests, or documentation.

Required practices:

- Scope secrets per project/repository/environment with restricted access controls.
- Enable auditing for secret creation, reads, updates, and revocations.
- Restrict who can view raw values; prefer granting usage rights over direct read access.
- Separate staging and production secrets; routine scanners do not need production secrets.
- Never reuse the same token value across development, testing, and release environments.
- Record owner, purpose, creation date, expiry, rotation schedule, and incident contact.
- Never place secrets into artifacts, caches, image layers, or scan reports.

Secret managers protect storage only. Once injected into a process, credentials can be read by scripts or actions sharing that privilege context. Constrain jobs/steps and runners to minimize the processes with access.

## 6. Injecting Secrets at Step Scope

When platforms support step-level secret mapping, inject secrets solely into the exact step that needs them. Avoid exporting tokens workflow-wide or job-wide if only a single result-upload command consumes them.

Conceptual configuration example:

```yaml
steps:
  - name: Checkout and scan source
    run: run-sast --source .

  - name: Upload scan report
    env:
      SCANNER_UPLOAD_TOKEN: secret-reference-for-this-project
    run: upload-scan-result --input report.sarif

  - name: Publish sanitized summary
    run: publish-summary
```

Field names and secret syntax depend on the CI platform. This example expresses the intent to confine credentials to the upload step. Verify that processes, shells, and subsequent steps cannot recover the token from environments, temp files, shell history, or the workspace. Where steps share a process context or runner, consider splitting uploads into a dedicated job.

Avoid passing tokens via command-line arguments whenever possible. Operating systems, runners, or monitoring tools can expose command-line arguments in process listings or diagnostic logs. Prefer environment injection, file descriptors, or vendor-recommended mechanisms; if using temp files, restrict read permissions and securely delete them post-use.

## 7. Protecting Workflows Triggered by Pull Requests and Untrusted Code

Pull requests from forks or untrusted contributors may modify workflows, build scripts, scanner config files, or code executed by scanners/plugins. Never grant credentials to a job simply because its purpose is security scanning.

- Never grant broad-write scanner API tokens to workflows processing fork pull requests.
- Do not expose private package read tokens or cloud roles to jobs running unreviewed code without strong isolation and clear justification.
- Separate scanning untrusted code from credentialed result upload; save temporary reports and upload via a trusted job after verifying origin.
- Control workflow definitions and actions/plugins allowed inside jobs holding secrets.
- Enforce protected branches/environments and approvals when provisioning sensitive credentials.
- Never use trusted-context triggers to check out and arbitrarily execute pull request code.
- Never run fork jobs on self-hosted runners with internal network access or shared secrets.

When fork pull request results must be uploaded, design a trusted step receiving validated report artifacts that uploads only required data without executing pull request scripts in the token-holding job. Validate report formats because files may hold content crafted by untrusted code.

## 8. Controlling Data Sent to SaaS Scanners

SaaS scanners may receive source code, dependency metadata, internal paths, code snippets, findings, or binaries. Before connecting, establish precisely which data is transmitted, where it is stored, who can read it, and its retention period.

- Verify the vendor, API endpoints, and authentication mechanisms.
- Send only the repositories/projects requiring analysis; avoid uploading entire workspaces or unrelated files.
- Review data policies, storage locations, retention, deletion, and audit export capabilities.
- Use project-specific API tokens; never put tenant-admin tokens into pipelines.
- Restrict outbound network egress to required endpoints.
- Never transmit secrets, environment files, credential caches, or production data in reports.
- Evaluate code snippets, stack traces, paths, and internal metadata included in findings.
- Log request ID, project ID, scan ID, and upload status without logging tokens.

If scanners include telemetry or diagnostic uploads, verify configs and restrict transmitted data per organizational policy. Never assume scanned data stays solely inside the runner.

## 9. Protecting Scanner Credentials on Runners

Runners form the credential execution environment. On shared or persistent runners, other processes, leftover workspaces, caches, or users may access residual data.

- Prefer ephemeral runners for jobs holding credentials.
- Run as non-root users with restricted filesystem/network access.
- Never mount the Docker socket, host root, or credential-bearing home directories into scanner containers.
- Separate runner pools for untrusted pull requests and token-holding upload jobs.
- Clean up processes, temp files, credential helpers, workspaces, and home directories after jobs finish.
- Never share writable caches between untrusted and trusted jobs.
- Restrict network egress so scanners cannot exfiltrate tokens or source to arbitrary hosts.
- Control debug/trace settings that could print environment variables or request headers.

With self-hosted runners, verify cleanup behavior on job failures, cancellations, or runner disconnects. If clean state cannot be guaranteed, never reuse that runner for sensitive credentials.

## 10. Preventing Credential Leaks via Logs and Command Output

CI masking hides some declared secret strings, yet is never a sufficient lone defense. Secrets can be transformed, encoded, split into substrings, or printed in formats masking misses.

Avoid these practices:

- Running `echo`, `print`, or dumping the full environment in credentialed jobs.
- Enabling shell tracing or debug modes that expose commands after variable expansion.
- Printing request headers, HTTP client debug output, authorization responses, or full scanner configs.
- Placing tokens in URL queries, commit messages, annotations, pull request comments, or artifact names.
- Writing tokens into config files uploaded as artifacts or caches.
- Exposing command lines containing tokens in logs/process monitors.
- Attaching secrets to exceptions, stack traces, or telemetry.

When diagnosing issues, log variable names or configured status rather than values. Use dummy tokens to test log masking and verify no real values appear in logs/artifacts. If a token appears in broadly readable logs, treat it as exposed and rotate/revoke it.

## 11. Protecting Scan Reports and Finding Data

Scanner outputs can expose source structure, repository names, file paths, code snippets, internal endpoints, secret locations, or unpatched vulnerabilities. Upload API tokens are only part of the attack surface; destination data requires protection too.

- Restrict report read access by responsible project/team.
- Never expose SARIF or unresolved findings publicly if doing so leaks unpatched flaws to unauthorized parties.
- Inspect code snippets and metadata prior to upload; strip secrets or sensitive data.
- Set retention and deletion schedules for reports, logs, and copies.
- Encrypt data in transit and at rest per service capabilities.
- Use explicit project ID/repository mappings to avoid misrouting results to wrong tenants/projects.
- Guard webhooks, notifications, and ticket integrations against leaking tokens or sensitive payloads.
- Audit report downloads, exports, shares, and deletions.

When scan results are uploaded from jobs processing untrusted code, validate report files as untrusted inputs before processing or rendering them in downstream systems.

## 12. Scanner Credentials for Private Dependencies and Images

Some scanners must pull packages or images to check vulnerabilities. Separate read rights from publish rights:

- Provision read-only tokens scoped to registry repositories or namespaces.
- Never use Docker/registry tokens with push or delete privileges.
- Inject tokens solely during dependency/image fetch steps; avoid holding them across the entire job if unneeded.
- Restrict read access on sensitive images by project and environment.
- When using credential helpers, store configs in isolated temp directories and delete them post-scan.
- Never upload registry config files holding tokens into artifacts or caches.
- Monitor pull audit logs to spot anomalous package/image fetches.

If a scanner runs offline, pull images/packages in a separate prep job, verify digests, and pass verified inputs via internal artifacts. Never grant broad network access to a scanner merely because one dependency requires authentication.

## 13. Rotation, Revocation, and Compromised Credential Response

Every credential needs an owner and explicit lifecycle. Long-lived tokens shared across repositories expand blast radius on exposure and complicate revocation.

Rotation workflow:

1. Identify the token, owner, target service, permissions, consuming jobs, and repositories.
2. Issue a replacement credential with minimal scope and appropriate expiry.
3. Update the secret manager or trust policy and verify jobs succeed with the new credential.
4. Revoke the old credential post-cutover; do not leave both active indefinitely.
5. Check audit logs to confirm the old credential is no longer used.
6. Update inventory, rotation date, and next scheduled rotation.

Upon suspected leakage:

1. Revoke tokens or invalidate sessions immediately; do not wait to confirm exact readers.
2. Pause jobs or workflows that may continue using the exposed credential.
3. Inspect logs in the secret manager, CI, SaaS scanner, registry, and target APIs for anomalous activity.
4. Search for copies in logs, artifacts, caches, workspaces, image layers, reports, and tickets/comments.
5. Assess other data/secrets reachable by the token; rotate related credentials if warranted.
6. Issue a narrower-scoped replacement token, update workflows, and verify operation.
7. Document root cause, blast radius, timeline, and preventive controls.

Removing a token from current files does not scrub it from Git history, logs, or artifacts. If a token was recorded anywhere unauthorized parties could read, treat it as compromised until revoked or replaced.

## 14. Inspecting Scanners and Plugins Before Granting Credentials

Scanners are third-party software executing code inside runners. Verify the tool itself before granting credentials:

- Official release source, publisher, and repository.
- Pinned version/digest; checksums, signatures, or provenance where available.
- Filesystem, network, and process permissions requested by the scanner.
- Additional plugins, rule packs, and extensions loaded.
- Whether the scanner sends telemetry or uploads source outside declared endpoints.
- Whether it can run sandboxed using read-only tokens and test data.
- How the scanner handles secrets inside code snippets, debug logs, and reports.
- Update, revocation, and incident response processes if the scanner is compromised.

Never grant upload tokens or broad source read rights to a binary just fetched from an unverified URL. Pinning locks contents, yet still requires source verification and behavioral review. When upgrading scanners/plugins, review permission and endpoint changes before rollout.

## 15. Example Separating Scan and Upload Jobs

```mermaid
flowchart TD
    A[Untrusted pull request] --> B[Isolated scan job]
    B --> C[Read source only; no scanner API token]
    C --> D[Generate scan report]
    D --> E[Validate and sanitize report]
    E --> F[Trusted upload job]
    F --> G[Inject project-scoped upload credential]
    G --> H[Upload report to approved scanner project]
    H --> I[Record scan ID and gate result]
```

This diagram illustrates one approach when scanning untrusted code while storing results in a centralized service. The upload job must treat the report strictly as data, never checking out or running pull request scripts. Verify reports cannot trigger command execution, arbitrary file reads, or requests outside approved endpoints in the uploader.

Conceptual configuration example:

```yaml
jobs:
  scan_untrusted_source:
    permissions:
      source: read
    secrets: none
    steps:
      - checkout-requested-revision
      - run-pinned-scanner
      - generate-report

  upload_report:
    needs: scan_untrusted_source
    permissions:
      report: read
    steps:
      - download-and-validate-report
      - name: Upload result
        env:
          SCANNER_UPLOAD_TOKEN: project-scoped-secret
        run: upload-report-to-approved-project
```

This YAML illustrates structure, not directly runnable schema. In real deployments, configure inter-job artifact permissions, trust boundaries, report validation, and secret injection per your CI platform. If jobs cannot be split, use ephemeral runners, restrict permissions, and inject upload tokens only after untrusted code execution finishes.

## 16. Scanner Credential Protection Checklist

- [ ] Inventory exists for all tokens/API keys/licenses/identities used by scanners, with owners and purposes.
- [ ] Scanner credentials are separated from application runtime, deploy, and signing secrets.
- [ ] Every token has minimal scope, target project/repository, and explicit expiry.
- [ ] OIDC/workload identity or short-lived tokens are preferred where supported.
- [ ] Trust policies constrain issuer, audience, repository, workflow, branch, and environment.
- [ ] Secrets are stored in secret managers/CI secret stores; never committed to code or config files.
- [ ] Credentials are injected solely into jobs/steps that truly require them.
- [ ] Fork/untrusted PR workflows receive no unnecessary upload, registry, or cloud tokens.
- [ ] SaaS scanner endpoints, telemetry, outbound data, and retention are evaluated.
- [ ] Registry tokens are read-only; upload tokens write results only to approved projects.
- [ ] Runners are isolated, cleaned post-run, and restricted in outbound network egress.
- [ ] Logs, process arguments, artifacts, caches, and reports contain no secret values.
- [ ] Reports/SARIF carry appropriate read permissions, retention, and auditing.
- [ ] Scanners, plugins, and rule packs are pinned and source-verified before receiving credentials.
- [ ] Rotation, revocation, auditing, and exposure-response playbooks exist.
- [ ] Dummy credential tests verify masking and non-leakage.

## 17. Records to Retain for Audits

For each scanner credential, retain records excluding secret values:

1. **Identity:** secret reference, credential type, owner, target service/tenant/project, and purpose.
2. **Scope:** repository, workflow/job/step, API scope, registry namespace, audience, and environment.
3. **Lifecycle:** creation date, expiry, rotations, revocations, exceptions, and approvers.
4. **Provisioning:** secret manager reference, OIDC trust policy, runner identity, and injection method.
5. **Tooling:** scanner/version/digest, plugins/rule packs, release source, and requested permissions.
6. **Usage:** workflow run ID, job/step, request/scan ID, target project, and audit events.
7. **Data:** report/SARIF, retention, read/export permissions, and secret-scrubbing checks.
8. **Incidents:** affected tokens, revocation timestamp, investigation logs, blast radius, and remediations.

Re-review whenever changing scanners, adding plugins, switching SaaS projects, altering triggers, expanding repository permissions, or changing runners. Credentials should exist only within the scope needed for a scanner to complete a specific task; outputs and evidence must be protected at the same level as the data the tool read.
