# Managing Configuration, Accounts, and Scope for Security Testing

Security testing is only valuable when the team knows clearly **which system is being tested, with which configuration, under which identity, and within which authorized limits**. A technically sound test suite targeting the wrong environment, using real accounts, or exceeding approved scope can disrupt services, expose data, or produce unexplainable results.

In test organization and operations, configuration, accounts, and scope are inputs that must be managed as part of the test plan. They must have owners, versions, validity windows, and approval evidence. This lesson focuses on preparing and operating authorized security checks on systems owned by the organization or approved for assessment.

## 1. Three components that must be defined before running

| Component | Question to answer | Evidence to store |
| --- | --- | --- |
| Test configuration | Which suite runs, with what version and parameters? | Reviewed configuration file, tool version, runner config, and checksum if needed |
| Test accounts | Which identities are used, what permissions do they have, and who manages them? | Non-sensitive account ID, role, environment, owner, expiration, and authorization status |
| Test scope | Which hosts, APIs, applications, repositories, or environments are permitted for testing? | List of allowed targets, excluded targets, time window, and approval |

These three components are interconnected. An account that only has permissions on staging must not be used to infer permissions on production. A DAST configuration with a valid host list can still cause impact if concurrency or request rate is too high. A SAST suite running on the right repository but using a different rule set than the previous run can also yield different results.

Before execution, the operator must confirm that the configuration, identities, and scope belong to the same identified test engagement. If any of the three components changes, re-examine approvals and result comparability.

## 2. Defining scope and rules of engagement

Scope must be specific enough for a runner to decide which targets are allowed and which must be skipped. Depending on the test type, scope can be:

- Repositories, branches, commits, or pull requests for SAST and dependency checks.
- Image digests, packages, or build manifests for container and supply chain checks.
- Domains, applications, API base URLs, or environments for DAST and API checks.
- Accounts, tenants, workspaces, or synthetic datasets for authorization checks.
- Configuration files and infrastructure modules in a repository for IaC checks.

Do not use vague descriptions like "test the entire system." List specific targets, technical owners, environments, permitted time windows, and permitted action types. For network or application testing, also explicitly state excluded targets, such as third-party services, real payment gateways, shared identity systems, or regions containing customer data.

### Allowlist and denylist

An allowlist defines targets permitted for testing. A denylist defines targets that must be excluded even if they are linked or discovered during crawling. If the two lists conflict, the safety rule should prioritize exclusion and stop for the scope owner to resolve the conflict.

Illustrative scope configuration example:

```yaml
scope:
  engagement_id: SEC-TEST-2026-014
  environment: staging
  approved_by: application-owner
  valid_from: "2026-12-11T09:00:00+07:00"
  valid_until: "2026-12-11T17:00:00+07:00"

  allowed_targets:
    - "https://staging.example.test"
    - "https://api.staging.example.test"

  excluded_targets:
    - "https://payments.example.test"
    - "https://identity.example.test"

  allowed_test_categories:
    - authentication
    - authorization
    - input-validation

  prohibited_actions:
    - destructive-data-change
    - denial-of-service
    - persistence
```

The `.test` domains, engagement ID, and timestamps in the example are dummy data. In real configurations, use targets confirmed by the system owner. If the tool supports redirects or automatic link discovery, configure it not to automatically expand to hosts outside the allowlist. Do not treat the reachability of a host as evidence that it is in scope.

### Rules of Engagement

Rules of Engagement state how testing is conducted and impact limits. At a minimum, specify:

- Approvers, operators, incident contacts, and target owners.
- Start/end dates and times, timezone, and how to extend scope.
- Permitted check types, level of automation, and prohibited actions.
- Rate limits, concurrency, timeouts, payload sizes, and retry counts.
- Notification procedures, stop conditions, and how to verify service stability.
- Data handling rules, evidence storage, finding reporting, and temporary data deletion.

If targets change, the testing window expires, or the point of contact is no longer responsible, pause and re-confirm before continuing.

## 3. Creating dedicated test accounts following least privilege

Test accounts must represent the business roles being evaluated while limiting impact if credentials leak or tests misfire. Do not use employees' personal accounts, shared admin accounts, or production credentials in a routine run.

### Designing identities by role

Create dedicated identities for each purpose and environment. For example, an application might need:

| Test account | Simulated role | Purpose |
| --- | --- | --- |
| `sec-test-viewer` | Viewer | Verify read permissions and access limits |
| `sec-test-editor` | Editor | Verify permitted update operations |
| `sec-test-admin` | Scoped test admin | Test administrative functions in the test environment |
| `sec-test-no-role` | No business role | Verify default-deny behavior |

The names above are illustrative identifiers. Each account must belong to a dedicated test tenant or synthetic dataset. A test admin account should not have infrastructure administration rights, real account management permissions, or access to data outside the application under assessment.

### Permission matrix and checks

Before running, establish a permission matrix to know which actions are expected to succeed or be denied:

| Role | View own data | Edit own data | View other tenant data | Manage users |
| --- | --- | --- | --- | --- |
| Viewer | Allow | Deny | Deny | Deny |
| Editor | Allow | Allow | Deny | Deny |
| Scoped test admin | Allow | Allow | Within test tenant scope | Within test tenant scope |
| No role | Deny | Deny | Deny | Deny |

The matrix must reflect the actual product policy. If business rules allow admins to access multiple tenants, explicitly document that permission boundary and use synthetic tenants. An authorization test must verify both allowed and denied cases; checking only that an admin can access does not prove lower roles are properly restricted.

For API testing, each test should specify the identity, synthetic resource, action, and expected outcome. Use test-created data, such as two tenants `tenant-a` and `tenant-b`, to verify a user in tenant A cannot read or modify tenant B's private resources. Do not use real customer IDs or data to perform this check.

### Account lifecycle

Manage accounts through an auditable lifecycle:

1. Application owner requests accounts, roles, tenants, and usage duration.
2. Authorized approver grants the minimum required permissions.
3. Create accounts in the right environment and clearly label them as test accounts.
4. Provision credentials through a secret manager or secure CI mechanism.
5. Verify actual permissions before running the suite.
6. Revoke sessions, tokens, and permissions after completion or upon expiration.
7. Retain provisioning/revocation evidence without storing passwords or tokens.

Long-lived accounts require an owner, review schedule, and credential rotation mechanism. Temporary accounts should auto-expire or be revoked by a monitored cleanup step. Do not allow tests to create unbounded numbers of accounts without limits or cleanup steps.

## 4. Managing secrets and authentication in CI

Test credentials are secrets. Never place passwords, API tokens, private keys, cookies, or session tokens directly in Markdown files, committed YAML configs, command lines, logs, or artifact names. Store secrets in the CI secret manager or an organization-approved secrets management system.

Example configuration referencing only secret names:

```yaml
test_identity:
  username: "${{ secrets.SEC_TEST_VIEWER_USERNAME }}"
  password: "${{ secrets.SEC_TEST_VIEWER_PASSWORD }}"
  tenant: "tenant-a-test"
```

This is illustrative syntax; secret reference syntax depends on the CI platform. If a tool does not support safe variable substitution, use the secret injection mechanism recommended by the platform's documentation. Never print variable values to logs to inspect them.

Principles to apply:

- Issue separate secrets per repository, environment, and pipeline needing them; avoid sharing credentials across multiple applications.
- Restrict secret read permissions to the authorized jobs and branches/environments.
- Prefer short-lived credentials or short-lived tokens; rotate and revoke if exposure is suspected.
- Do not pass secrets in command-line arguments if the OS or runner may log command lines.
- Mask or strip credentials from reports, exceptions, HTTP traces, and artifacts.
- Use multi-factor authentication for interactive accounts when appropriate; for automated workloads, use platform-supported workload identity or short-lived tokens.
- Verify secret access before running and stop if missing or wrong environment, rather than falling back to personal accounts.

When tests must verify MFA flows, use a test method approved by the application owner, such as sandbox accounts or simulated verification mechanisms. Do not disable MFA on real accounts just to make automated tests convenient.

## 5. Configuring check suites by test type

Each test type requires its own configuration because inputs and impact levels differ:

| Test type | Inputs to pin | Limits to watch |
| --- | --- | --- |
| SAST | Repository, commit, rule set, analyzer version, reviewed exclusions | Do not ignore directories or critical rules just to reduce alerts |
| SCA | Lockfile, manifest, advisory source, scanner version | Distinguish direct/indirect dependencies and vulnerability DB update timestamp |
| DAST | Base URL, allowlist, test accounts, path scope, and check categories | Limit rate, concurrency, request body, and data-mutating actions |
| API security test | OpenAPI/spec version, endpoint allowlist, role matrix, test dataset | Do not call out-of-scope endpoints or act on real data |
| IaC/container scan | Commit, config files, image digest, policy/rule set | Distinguish config warnings from actually deployed resources |
| Secret scanning | Repository and commit, rule set, report storage location | Do not copy discovered secrets into reports or tickets |

Record tool versions and rule sets because they affect results. When upgrading a scanner or changing rules, run a trial on a representative set, compare newly added/missing findings, and review changes before updating the main pipeline.

### Example bounded DAST configuration

```yaml
scanner:
  name: approved-web-check
  mode: non-destructive
  base_url: "https://staging.example.test"
  allowed_hosts:
    - "staging.example.test"
  excluded_paths:
    - "/logout"
    - "/admin/production-data"
  limits:
    requests_per_second: 2
    concurrency: 1
    timeout_seconds: 10
    max_retries: 1
  stop_conditions:
    - elevated_error_rate
    - service_health_degraded
    - scope_violation
```

This is an illustrative configuration structure, not values suitable for every system. Application owners must select limits based on staging capacity and approval. Path exclusions in the example only matter if the tool actually supports and enforces exclusion rules; check reports or logs to verify excluded paths were not called.

Do not use deep scans, high concurrency, or data-mutating checks as defaults. Start with low-impact modes, observe service health, and expand actions only with explicit approval and a recovery plan.

## 6. Safety controls during execution

Right before launch, the pipeline or operator should run a preflight check:

- Confirm engagement ID, approver, time window, and target owner.
- Confirm URL/repository/image/commit is in the allowlist and not in the denylist.
- Verify accounts belong to the right environment, tenant, and role; credentials are valid and revocable.
- Confirm secrets are fetched from the secret store and do not appear in logs or public config files.
- Verify scanner version, rule set, rate limits, concurrency, timeout, and retries.
- Verify test data is synthetic or approved.
- Confirm communication channels and how to stop the job immediately upon unexpected impact.

During execution, monitor error rate, latency, CPU/RAM, request count, and service health. Stop testing if signs of service health degradation, out-of-scope access, unexpected data changes, or suspected credential exposure appear. Do not retry infinitely when endpoints fail; retries can amplify load and obscure incident signals.

For tests that can mutate data, use dedicated tenants and records, establish before/after state, cap operation counts, and have a recovery plan. Actions risking data deletion, denial of service, real config changes, or persistence should be excluded from routine suites and considered only in dedicated engagements with explicit approval.

## 7. Integrating configuration into CI/CD

Pipelines should separate non-sensitive configuration from secrets. Configuration files in the repository can hold scope IDs, environment names, allowlists, and limit thresholds. Credentials are loaded at runtime from the secret manager. Do not place secrets into artifacts or caches.

A CI flow can be organized as follows:

```mermaid
flowchart TD
    A[Pull request or scheduled run] --> B[Read reviewed configuration]
    B --> C[Preflight scope and validity window]
    C --> D[Check secrets and roles]
    D --> E[Run checks within limits]
    E --> F[Collect sanitized reports and logs]
    F --> G[Revoke sessions and cleanup]
    G --> H[Aggregate findings and evidence]
    C -->|Invalid| X[Stop job]
    D -->|Invalid| X
    E -->|Stop condition| X
```

Jobs must fail closed: if scope, accounts, or environment cannot be verified, do not continue with a broader default configuration. For sensitive environments, require an approval gate before the job fetches secrets or starts checks. Every run must record config revision, commit, scanner version, scope ID, and test run ID.

Example metadata for a run:

```yaml
security_test_run:
  run_id: "sec-run-8421"
  scope_revision: "scope-14"
  config_revision: "security-checks-v7"
  source_commit: "a1b2c3d4e5f6"
  scanner_version: "4.8.2"
  environment: "staging"
  identity_refs:
    - "sec-test-viewer"
    - "sec-test-editor"
  result_bundle: "reports/sec-run-8421/"
```

This metadata stores only account reference names and identifiers, never credentials. Evidence must allow tracing back the exact configuration and permissions used without disclosing secrets.

## 8. Collecting evidence and handling findings

A security finding needs sufficient information for the team to verify and remediate it. Reports should include:

- Finding ID, severity, and verification status.
- Component, endpoint, or file within approved scope.
- Scanner/rule version and configuration revision.
- Test run ID, commit or artifact digest, and environment.
- Participating account/role as a non-sensitive reference.
- Safe reproduction steps, synthetic data, and expected/actual results.
- Sanitized evidence such as truncated logs, request IDs, redacted screenshots, or scanner reports.
- Assignee, remediation SLA, and retest results.

Never put passwords, tokens, cookies, private keys, personal data, or full sensitive records into tickets. If a scanner detects a secret, record only secret type, location, commit, and revocation status; store sensitive evidence via a dedicated security workflow.

Distinguish true findings, false positives, accepted risks, and unverified items. Do not close a finding just because a scanner did not detect it again in another run if the configuration, rule set, or scope changed. When verifying a fix, use the same scope and equivalent configuration or document differences so results remain comparable.

## 9. Cleanup and revocation after testing

Ending a suite requires cleanup whether tests pass or fail:

1. Log out or revoke created sessions/tokens.
2. Revoke or disable temporary accounts per the defined expiration.
3. Delete synthetic data, temporary files, test tenants, or dedicated resources; retain necessary evidence data per policy.
4. Stop temporary containers, services, or runners and release locks/resources.
5. Confirm the environment returned to a stable state with no leftover background jobs.
6. Record cleanup results, cleanup errors, and the person responsible for handling remaining items.

Cleanup should sit in an always-run pipeline mechanism (e.g., a `finally` step or equivalent condition), yet an independent reconciliation process is still needed because runners can be killed abruptly. For accounts and resources that may persist after a job loses connectivity, set TTLs or automatic revocation schedules.

## 10. Completion criteria

A security test run is prepared and operated under control when:

- Specific scope, allowlist, denylist, validity window, and owner approval are in place.
- Check types, scanner versions, rule sets, and limit configurations are recorded.
- Test accounts are dedicated, match the right role/tenant/environment, and have usage expirations.
- Secrets are provisioned securely and never appear in source, logs, or reports.
- Preflight verifies scope, identities, credentials, and limits before running; when unverifiable, the job stops.
- Rate limits, concurrency, retries, and stop conditions suit the environment.
- Reports link to commit/artifact, config revision, scope ID, and test run ID; evidence is sanitized.
- Sessions, temporary credentials, and test data are revoked/cleaned up with verified results.

Rehearse a test run on staging using synthetic data: confirm allowed targets, log in with each role, verify both granted and denied permissions, collect reports, and then revoke accounts. Once the entire chain is repeatable and traceable, the team has a solid basis to expand checks to other components within approved scope.
