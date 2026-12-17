# Limiting Permissions, Lifetimes, and Provisioning Scanner Credentials

Security scanners often need access permissions to analyze code, fetch dependencies, log into applications, or send test requests. **Granting overly broad credentials or letting them live too long** can turn a security testing tool into an access-leak vector. Conversely, **granting too few permissions or letting sessions expire undetected** can make a scan report look successful even though critical parts of the system were never tested.

In the **Safe Testing Environments** section of the DevSecOps SAST/DAST module, this lesson explains how to define **who/what receives access, what it can do, for how long, on which resources, and how it is revoked**. The examples apply to Semgrep, CodeQL, OWASP ZAP, and scanners integrated into CI/CD.

After this lesson, you will be able to:

- Distinguish **scanner infrastructure access** from **application login credentials used by the scanner**.
- Design accounts and tokens with **least privilege**, explicit scope, and finite lifetimes.
- Provision credentials through a secret manager/CI in ways that limit leakage in code, commands, logs, and artifacts.
- Configure authenticated scans across multiple roles without over-provisioning privileges.
- Verify scan session validity, handle authentication errors, and rotate or revoke credentials after scanning.
- Embed safety conditions and coverage reporting into CI/CD pipelines.

## 1. Why Must Scanners Also Obey Least Privilege?

An authorized scanner can:

- Read repositories containing internal code, configs, generated files, or sensitive content.
- Read dependency metadata and occasionally require tokens to pull packages from private registries.
- Log into staging environments to test APIs, UIs, authorization, and business flows.
- Send requests with side effects: creating records, mutating state, sending emails, or triggering background tasks during active DAST.
- Write reports containing URLs, paths, requests, responses, and sometimes session details if filtering is misconfigured.
- Interact with CI systems that already hold permissions to read secrets, publish artifacts, or access networks.

Therefore, the mindset “this is a security tool so it can use an admin account” is wrong. Permissions must match the **testing objective**, **scan mode**, and **environment**.

**Core principle:** credentials should exist only within the scope, duration, and processes needed to complete the authorized scan. Higher privileges belong in separate scenarios using isolated environments and data, with test traceability and revocation controls.

### 1.1. Distinguish Four Identity Types

| Identity Type | Used For | Examples | Common Mistake |
| --- | --- | --- | --- |
| **CI/job identity** | Checking out code, uploading artifacts, publishing reports | CI system token, workload identity | Using a token with repo write or cloud admin permissions when the job only reads |
| **Scanner service identity** | Accessing scanner control/management services, sending results to platforms | Semgrep integration token or analysis service token | Exposing the token in source, logs, or across every job |
| **Target application identity** | Logging into the **application under test**, exercising role-based features | Buyer A, buyer B, test admin accounts for ZAP | Using real employee accounts or a single shared super-admin |
| **Dependency/registry identity** | Pulling packages or accessing private registries during build/SCA | Package registry read token | Using publish/delete permissions for a read-only task |

A token controlling the **ZAP API** is not a credential for logging into the **target application**. Likewise, a CodeQL job’s source-read permission does not grant user-session access inside the app.

## 2. Designing Permissions by Resource, Action, and Role

Define permissions using three components:

**Permission = allowed resource + allowed action + usage conditions.**

Example for a commerce application:

| Scan Task | Resource | Reasonable Least Privilege | Permissions to Avoid |
| --- | --- | --- | --- |
| SAST on pull request | Specified repo/commit | Read code and write reports to authorized artifacts | Repository admin; reading production secrets |
| CodeQL in CI | Source, query packs, result store | Read source; platform-scoped SARIF upload if used | Unneeded organization/cloud management permissions |
| Pull private packages | Required registry/packages | **Read-only** token scoped to packages/namespaces | Publish/delete packages, manage entire registry |
| DAST on public pages | Approved staging host | No application account required | Granting admin just to run a crawl |
| DAST verifying buyer roles | Test accounts in tenants A/B | Exact buyer permissions on test data | Reading production orders or real tenants |
| Admin permission testing | Admin account **on isolated staging only** | Test admin permissions matching approved scenario | Production admin or real operator accounts |
| Result export | Run’s artifact/report store | Write to specific job/folder; restricted viewers | Publishing raw credential-bearing requests publicly |

**Least privilege does not mean a single role.** To detect BOLA/IDOR flaws, you need multiple identities with distinct privileges and data owned by different subjects. The goal is granting the exact permissions **per scenario**, avoiding an admin account that sees everything and hides regular-user authorization defects.

### 2.1. Example Account Matrix for DAST

Suppose staging has two synthetic tenants and test orders:

| Identity | Data Scope | Expected Operations | Typical Checks |
| --- | --- | --- | --- |
| Anonymous | Public content | View catalog | Calling order APIs must be denied |
| `buyer-a@test.invalid` | Buyer A’s orders in tenant A | View/create own orders | A reads A’s order; A reading B’s order is blocked |
| `buyer-b@test.invalid` | Buyer B’s orders in tenant B | View/create own orders | B reads B’s order; B reading A’s order is blocked |
| `admin-staging@test.invalid` | Test data within admin role | In-scope admin functions | Admin authorized; buyers cannot call admin APIs |
| Dedicated read-only test account | Sample records | Read only permitted read routes | Passive/status checks, never used for write flows |

Addresses under `test.invalid` are illustrative identities, not real emails. In login tests, each account should have its **own password/token** and clear owner. Never share one token between buyers and admins.

**Note:** Assigning a “read-only” application role alone is insufficient for scan safety. A GET endpoint may be poorly implemented and trigger state changes; scanners can hit side-effect routes, or issue POSTs within granted scope. Combine **application permissions, route/method lists, isolated data, and scan limits**.

## 3. Limiting Scanner Scope Horizontally and Vertically

Permission limits must pair with **target scope limits**.

### 3.1. Spatial Boundaries

- **Hosts:** use only authorized URLs, domains, and subdomains, e.g., `https://staging.example.test`; avoid automatically following redirects to out-of-scope domains.
- **Paths and methods:** declare tested endpoints/operations; exclude real payments, real emails, or data deletion unless covered by a dedicated safe scenario.
- **Data:** use synthetic tenants, staging databases, non-routable phones/emails, and sandbox payment methods.
- **Network:** runners/scanners connect only to necessary hosts; restrict egress and block paths to out-of-scope production infrastructure.
- **Source code:** SAST only needs source and analysis inputs; never grant it access to application databases.

### 3.2. Depth Boundaries

- **Authentication levels:** run anonymous, regular user, and test admin in separate contexts.
- **Business privileges:** test accounts see only test data required for the scenario.
- **Check types:** run passive/baseline first; active scans require explicit scope, rates, conditions, and expected impact.
- **Intensity:** limit concurrency, scan duration, request counts, and stop triggers when error rates or latency exceed internal thresholds.
- **Side effects:** maintain seed data, reset methods, and an owner accountable for cleanup and findings.

```mermaid
flowchart LR
    P["Authorization to scan"] --> S["Target / route / method scope"]
    S --> I["Test identities & roles"]
    I --> T["Duration and load limits"]
    T --> D["Isolated data, side-effect controls"]
    D --> R["Filtered report, post-scan revocation"]
```

When any single layer is left unguarded, risk can rise even if the remaining layers are configured.

## 4. Designing Lifetimes: Pre-Issuance, Usage, Expiration, and Revocation

A good credential follows an explicit **lifecycle**, rather than “create once and use forever.”

```mermaid
stateDiagram-v2
    [*] --> Requested: Job needs scan
    Requested --> Approved: Valid scope, role, window
    Approved --> Issued: Provision credential
    Issued --> Active: Job starts
    Active --> Renewed: Controlled renewal if needed
    Renewed --> Active
    Active --> Revoked: Finish / cancel / incident
    Active --> Expired: TTL elapsed
    Revoked --> [*]
    Expired --> [*]
```

### 4.1. Four Time Boundaries to Align

1. **Authorized run window:** the approved timeframe for the scan, especially critical for active scans.
2. **Maximum job timeout:** execution cap in CI. The job must terminate automatically when the permitted window ends.
3. **Token/session TTL:** when credentials expire. Tokens must last long enough for the scenario with reasonable margin, rather than defaulting to months.
4. **Test account and data lifespan:** accounts are disabled/deleted or stripped of permissions upon completion; test data is cleaned per defined process.

Illustrative timing for an authorized staging DAST run:

| Milestone | Illustrative Value | Meaning |
| --- | --- | --- |
| Test window | 09:00–10:00 | Scanning may occur only within this window |
| Job timeout | 45 minutes | Job cannot exceed allotted duration |
| Access token | 20 minutes | Short-lived token; controlled re-authentication if scan runs longer |
| Token renewal | Only when genuinely needed, via approved flow | Never write refresh tokens to logs or artifacts |
| Cleanup | Post-job or on cancellation, even on failure | Revoke credentials and purge test data/sessions per system capability |

These numbers are **design examples**, not mandatory TTL standards for every scanner. If a tool does not support session refresh, issue a session sized appropriately **within the approved window**, or split work into smaller batches with dedicated credentials.

### 4.2. TTL and Revocation Are Distinct Mechanisms

- **TTL (time to live):** token expires automatically after a set interval, bounding exposure if leaked.
- **Revocation:** invalidating before TTL ends—e.g., terminating a server-side session, revoking an API key, or disabling an account.
- **Rotation:** controlled replacement of an old secret with a new one while retiring the old secret.

A self-contained JWT can remain valid until `exp` if the system **lacks a mechanism to reject issued tokens**. Design around real revocation capabilities (denylists, server-side sessions, short token TTLs, or other strategies). Never assume logging out in a UI immediately invalidates all issued tokens.

### 4.3. When Is Renewal Needed?

Before each authenticated phase, the scanner or wrapper can check:

- Is the session still valid and bound to the **right account/role**?
- Is there enough time remaining to complete the next step?
- Is the job still inside the **approved scan window**?
- Can the token issuer renew without escalating privileges?

If renewal fails, the scanner should **halt authenticated steps and log a coverage gap**, rather than treating every `401`/`403` response as proof of passing security controls.

## 5. Provisioning Credentials to Scanners: Principles and Options

### 5.1. Prefer Workload-Bound, Short-Lived Credentials

Typical order of preference, where supported:

1. **Workload identity / OIDC federation:** CI job proves identity to a provider and receives a short-lived token bound to repository/job/environment, avoiding long-lived cloud keys. Well-suited for cloud, artifact, or secret manager access when supported.
2. **Dynamic credentials via secret manager:** issues job-scoped tokens/passwords with TTLs, revoked via lease on completion.
3. **Dedicated test account with managed secret:** used when target apps do not support workload identity or dynamic tokens; restricted privileges, rotated, never used by real humans.
4. **Static token in CI secret store:** fallback only when better options lack support; enforce scope limits and rotation/revocation processes.

**Distinction:** CI OIDC helps a job authenticate to a secret manager without long-lived cloud keys. It **does not automatically replace** application login credentials for the app under scan. For DAST, the job still needs to obtain a **test account or session for the application itself** from the appropriate issuer.

### 5.2. Recommended Provisioning Sequence

```mermaid
sequenceDiagram
    autonumber
    participant C as CI job
    participant I as Identity provider
    participant V as Secret manager
    participant S as Scanner
    participant A as Staging app
    C->>I: Prove workload identity
    I-->>C: Short-lived, scoped token
    C->>V: Request test credentials with defined permissions
    V-->>C: TTL-bounded secret/token
    C->>S: Inject credentials in isolated runtime
    S->>A: Log in, verify session, run within scope
    A-->>S: Test responses
    S-->>C: Sanitized report
    C->>V: Revoke lease/token if supported
    C->>C: Purge temp files, close session, finish job
```

In practice, some applications exchange test username/password at a login endpoint for a session cookie; some accept bearer access tokens; some scanners log in via browser and maintain sessions. Match the mechanism **to the application** and **the scanner’s session handling**, rather than blindly injecting tokens into requests without target verification.

### 5.3. Where Never to Place Credentials

| Risky Location | Why It Is Dangerous | Better Alternative |
| --- | --- | --- |
| Source code, files committed to Git | Persists in history, forks, and clones | Secret manager, CI secret store, dynamic token retrieval |
| URL parameters or query strings | URLs appear in logs, history, referrers | Headers/cookies per app design, over HTTPS |
| Shell commands with token arguments | Can leak via CI logs, process lists, or shell history | Pass via secret/env channels or protected temp files per tool docs |
| Enabling `set -x` / full debug logging | Prints tokens when shell echoes commands or tool dumps requests | Disable trace around secrets; filter logs before storing |
| Artifacts holding auth/session files | Downloadable by many users or retained long-term | Exclude, redact, encrypt, and enforce access controls |
| Environment variables exported to all steps/jobs | Increases number of processes able to read secrets | Scope to only the step that needs them, isolated runners, clean after scan |
| Tickets, chat, Network screenshots | Secrets spread outside governed stores | Log redacted token ID/type; link to sanitized evidence |

Environment variables are **not an absolute vault**: privileged processes and tools sharing the execution environment can read them. They are a runtime transport mechanism within a bounded scope; pair them with isolated runners, CI permissions, masking, and non-printing practices.

## 6. Separating Permission Models for SAST and DAST

### 6.1. SAST: Primarily Needs Access to Source and Results

Semgrep or CodeQL analyze source code; they **do not need production application login accounts** just to scan code.

| SAST Task | Grant | Avoid Granting by Default |
| --- | --- | --- |
| Read pull request code | Repository read/checkout permission | Push, merge, repo admin |
| Local code analysis | Filesystem read on source, write to temp report dir | Production DB/cloud credentials |
| Pull private query/rule packs | Read token scoped to designated internal packages if needed | Broad write/delete tokens |
| Upload SARIF reports | Platform-scoped report upload permission | Full security-settings admin rights |
| Run in container | Minimal file/path mounts, non-privileged | Docker socket or broad host mounts unless required |

Example Semgrep run on checked-out code:

```bash
semgrep scan --config auto --json --output semgrep-report.json .
```

This command **does not need** target application passwords. When using a separate result/sync platform, grant the integration token only to the step that needs it, with appropriate scope and TTL.

CodeQL analyzes code via a database and queries; if a workflow uploads results, upload permissions may differ from source-read permissions. Evaluate the specific CI platform’s requirements rather than issuing an omnipotent token for the whole pipeline.

### 6.2. DAST: Requires Application Identities and Operation Controls

ZAP can run unauthenticated checks on public pages, yet evaluating private routes requires **login session management**. Minimal sequence:

1. Identify staging target, permitted URLs, and routes to test.
2. Create test accounts per role/tenant; seed test-only data.
3. Supply passwords/tokens via secret manager or CI secret store with TTLs and permission limits.
4. Configure context/session/authentication and users in ZAP; if needed, use API schemas or browser scripts to reach hard-to-discover routes.
5. Use a reliable login verification check—such as a `/api/me` endpoint returning current identity—to catch expired sessions or wrong roles.
6. Run role-specific scenarios while controlling methods/side effects and duration.
7. Sanitize reports and revoke credentials upon completion.

Never bundle every privilege into a **superuser** and use it across every endpoint. Doing so renders authorization testing meaningless for regular user paths.

**Separate two ZAP keys:** the key controlling the ZAP API (if API control is enabled) and target application credentials. Protect the ZAP control key separately and restrict control-plane access; never hard-code target credentials inside scanner config files committed to Git.

### 6.3. Report Encryption Does Not Fix Source-Side Secret Leakage

A JSON/SARIF/HTML report can capture:

- Request headers, bearer tokens, session cookies, CSRF tokens.
- Form fields, personal data, or business identifiers.
- Response bodies containing private test-account data.
- URLs holding verification codes, magic links, or tokens if the app is poorly designed.

Before uploading artifacts, apply **collection-layer redaction**, cap logged payloads, and filter exports. Even encrypted artifacts require defined viewers, retention limits, and purge rules. **Never log secrets intending to mask them later.**

## 7. CI/CD Pipeline Example: Step-Scoped Secret Provisioning

Below is an **illustrative GitHub Actions structure**, assuming a team-built `./security/run-zap-authenticated.sh` script tailored to the app’s authentication and the installed ZAP version. This is not a turnkey production workflow; secret names, URLs, and script names are examples.

```yaml
name: security-scan-staging

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  dast:
    runs-on: ubuntu-latest
    environment: security-staging
    timeout-minutes: 40
    steps:
      - name: Checkout scanner scripts
        uses: actions/checkout@v4

      - name: Authenticated scan on approved staging
        env:
          DAST_BASE_URL: https://staging.example.test
          DAST_TEST_USER: ${{ secrets.DAST_TEST_USER }}
          DAST_TEST_PASSWORD: ${{ secrets.DAST_TEST_PASSWORD }}
        run: |
          set +x
          ./security/run-zap-authenticated.sh
```

Component breakdown:

- `workflow_dispatch` provides a manual trigger appropriate for controlled active scans; organizations can attach environment approval gates per CI capabilities.
- `permissions: contents: read` restricts the job token to reading source in this example. If uploading results to another service, grant **only the additional permission** required.
- `environment: security-staging` scopes environment secrets and approval workflows **if configured on the repository**. The environment name alone does not enforce approvals or isolation.
- `timeout-minutes: 40` bounds job runtime. Credentials still require separate TTLs and revocation.
- Secrets are injected into **only the step using them**, not globally across the workflow. `set +x` suppresses shell command tracing, though it does not replace scanner-level redaction.
- `run-zap-authenticated.sh` must authenticate properly, scan only the allowlist, enforce rate limits, handle session expiry, and clean up credentials whether the job passes or fails.

**Never assume secrets are safe on every pull request.** CI systems restrict secrets on untrusted fork/PR events. Never pass sensitive credentials into processes executing arbitrary external code. For authenticated staging scans, use trusted workflows and governed environments.

### 7.1. Tool-Agnostic Illustrative Policy Config

```yaml
# Readable policy model for review; not actual ZAP schema.
scan_policy:
  id: dast-staging-orders
  target_environment: staging
  allowed_hosts:
    - staging.example.test
  excluded_paths:
    - /api/payments/real-charge
    - /admin/delete-all
  permitted_roles:
    - buyer-a-test
    - buyer-b-test
  credential_source: managed-secret-store
  max_job_minutes: 40
  require_auth_healthcheck: true
  allow_active_scan: false
  redact:
    - Authorization
    - Cookie
    - Set-Cookie
  cleanup:
    revoke_credentials: true
    reset_test_data: true
```

In practice, excluded paths must be mapped to **actual URLs and methods**; an illustrative list is not automatically enforced by ZAP. Enabling active scans requires scope review and appropriate approvers. Redaction must also be implemented inside actual tools/adapters; sample field names express intent only.

### 7.2. Job Error-Handling Flow

```mermaid
flowchart TD
    A["Start job within valid window"] --> B["Fetch short-lived secret"]
    B --> C["Log into target, verify user/role"]
    C --> D{"Login accurate and valid?"}
    D -- "No" --> X["Stop authenticated step, log coverage gap"]
    D -- "Yes" --> E["Run scan within allowlist"]
    E --> F{"Time and session still valid?"}
    F -- "No" --> X
    F -- "Yes" --> G["Generate sanitized report"]
    X --> H["Revoke credentials, clean test data"]
    G --> H
    H --> I["Finish, save scan metadata"]
```

A pipeline should flag the job as **insufficient coverage** when login fails, even if the scanner still writes a report file. Never turn an authentication failure into a “no findings” result.

## 8. Verifying the Scanner Holds the Right Role

In authenticated DAST, merely seeing a cookie attached to requests **is not enough** to prove the scanner is acting under the intended role.

### 8.1. Authentication Healthcheck

Before running scenarios, probe a safe endpoint such as staging `GET /api/me`:

```http
GET /api/me HTTP/1.1
Host: staging.example.test
Authorization: Bearer <redacted>
Accept: application/json
```

Illustrative response:

```json
{
  "id": "buyer-a-test",
  "tenant": "tenant-a-test",
  "roles": ["buyer"],
  "environment": "staging"
}
```

This is an **example format**, not a mandatory API contract. The scanner must confirm the active account matches the intended environment, role, and tenant. For apps lacking `/api/me`, use an equivalent reliable indicator without reading sensitive data.

Never print the `Authorization` header value in logs to prove session validity. Evidence needs only success status, authorized test ID, and role/tenant.

### 8.2. Distinguishing Application Flaws from Test-Session Errors

| Signal | Possible Cause | Appropriate Response |
| --- | --- | --- |
| All private routes return `401` | Expired token, failed login, cookie/session dropped | Halt conclusions on private routes; check auth setup and TTL |
| Returns `403` on admin routes | User truly lacks admin role or deny policy is working | Verify scenario uses the intended user/role; do not assume a flaw |
| Scanner gets HTML login page instead of JSON | Login redirect, lost session, wrong API scope | Inspect redirects, content type, and login state |
| Initially `200`, later `401` | Session expired mid-scan | Log uncovered scope, renew safely if still within window |
| Buyer A reads buyer B’s data | Possible object-level authorization flaw | Re-verify accounts/tenants/IDs and confirm impact on test data |
| Higher privileges observed than expected | Wrong identity provisioned or role inheritance issue | Stop scan, revoke credentials, investigate provisioning before continuing |

**Authenticated scans have two distinct metrics:** (1) routes reached and (2) routes reached **within a session holding the right role, timing, and data**. Combining them creates false confidence in coverage.

## 9. Handling Credential Leakage Incidents During Scanning

Suppose a ZAP artifact captures a test session cookie or CI logs accidentally print a registry token. Deleting lines from logs does not guarantee the secret wasn’t already viewed or copied.

Incident response steps:

1. **Reduce exposure:** restrict access to artifacts/logs and pause automated pipelines that could keep leaking secrets.
2. **Revoke or rotate:** revoke exposed tokens/sessions/API keys where supported, change test account passwords, or disable accounts.
3. **Assess blast radius:** what permissions and resources did the token cover, when did it expire, where did it appear, and who/what could read it?
4. **Check usage indicators:** correlate audit logs against the timeframe and identities per organizational incident response policy.
5. **Purge/minimize sensitive copies:** remediate artifacts, caches, temp files, and tickets per retention and deletion rules.
6. **Fix the root leak:** repair logging levels, redaction, report formats, scripts, or permissions.
7. **Retest with fresh credentials:** confirm the pipeline still functions without printing secrets.

Never paste raw credentials into investigation tickets. Use properly sanitized fingerprints, credential types, event IDs, and timestamps for correlation. Never submit tokens to unauthorized external checkers just to see if they still work.

## 10. Common Mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Using a production admin account for staging DAST | Risks hitting real assets; invalidates role testing | Test admin accounts exist solely in isolated environments |
| Sharing one API key across all scanners | Cannot attribute actions or revoke selectively | Distinct identity/token per job or purpose |
| Permanent tokens in CI secrets | Prolonged exposure if leaked; creates “orphaned” credentials | TTLs, rotation, explicit owners, periodic audits |
| Assuming a read-only role makes active scan safe | Some GET APIs have side effects or flawed checks | Scope routes/methods, synthetic data, load limits, monitoring |
| Scanner loses auth yet outputs a clean report | False negatives because private routes went untested | Pre/mid-scan healthchecks, report coverage gaps |
| Saving passwords in ZAP context files and committing | Credential leaks via Git and artifacts | Inject runtime config from secret store; never commit secrets |
| Using CI cloud tokens to log into the app | Confuses identity types and over-provisions access | Separate workload identities from target application identities |
| Exposing secrets to all build steps | Unrelated processes can read secrets | Scope secrets strictly to trusted steps/jobs |
| Deleting test accounts while forgetting session tokens | Tokens can stay valid under session/JWT designs | Enforce real revocation mechanisms and short TTLs |
| Saving every raw HTTP payload from scans | Reports may retain tokens/PII | Source-level redaction, viewer restrictions, retention limits |

## 11. Case Study Exercises

### Scenario A: Scanning Admin Flows with a Shared Account

The DevSecOps team has a `superadmin` account used across all environments. To scan staging quickly, a member plans to pass this password into ZAP.

**Analysis:** This account is over-privileged and could touch production if target config is wrong. The right approach is creating a **dedicated staging-only test admin**, locking network/host scope, using synthetic data, keeping lifetimes short, and purging credentials post-scan. Buyer tests still require separate buyer identities.

### Scenario B: Token Expires After 15 Minutes During a 35-Minute Scan

ZAP reports zero critical findings, yet the second half of the job logged numerous `401` responses.

**Analysis:** Private routes cannot be considered tested. Mark a coverage gap, inspect permissions and TTLs, split the scan into smaller runs or add controlled refresh within the approved window, then rescan the uncovered portion.

### Scenario C: Fork Pull Request Carrying Untrusted Code

A workflow runs SAST on fork PRs and also loads a token granting private registry access.

**Analysis:** PR code can alter build/script behavior if executed by the workflow. Never pass sensitive secrets into jobs running untrusted code. Separate secret-requiring steps into trusted environments/jobs, minimize permissions, and follow CI security protections. Running appropriate source-only scanners may not require private tokens on every run.

### Scenario D: Test Account Cannot Create Orders

ZAP logs in as a buyer successfully, but `POST /api/orders` always fails with `403`. The team considers granting admin rights to the buyer.

**Analysis:** First inspect the test account, role, tenant, CSRF tokens, data state, endpoint policy, and scan method. If testing buyer order creation, grant **valid buyer permissions** and required test fixtures—do not arbitrarily escalate the role to admin.

### Scenario E: Artifact Contains Partially Masked Bearer Token

The report masks only a few leading/trailing characters of a token. A reviewer believes that is safe enough.

**Analysis:** Partial masking does not guarantee a token cannot be guessed or reused, especially for predictable formats. Strip secrets completely from reports, revoke exposed credentials where warranted, inspect copies, and fix filtering at the collection source.

### Scenario F: 80 Endpoints Scanned, Anonymous Only

The report states “80 endpoints scanned, 0 critical findings.” The application has 50 private routes.

**Analysis:** Reachable endpoint counts do not prove authenticated coverage. Report operation counts separately by method and role, validate test sessions, exercise private routes with valid accounts, and explicitly disclose unassessed routes.

## 12. Pre-, During-, and Post-Scan Checklists

### Before Running

- [ ] Authorized scope covers host, routes, methods, window, and test types.
- [ ] Environment is verified, free of real customer data or governed by approved safeguards.
- [ ] Dedicated identities chosen per scanner role; permissions scoped to repo, registry, app, and role.
- [ ] Test accounts have required data and tenants to exercise authorization.
- [ ] Credentials come from trusted secret stores with explicit TTLs and revocation paths.
- [ ] CI/job has timeouts, network bounds, load limits, and an isolated runner.
- [ ] Logs, traces, proxy history, and artifacts are configured to avoid storing secrets.
- [ ] Login/role validation checks and stop rules exist if sessions become invalid.

### During Execution

- [ ] Confirm target matches environment and scanner uses the intended role.
- [ ] Monitor `401`/`403`, login redirects, session timeouts, and error rates; never ignore silently.
- [ ] Prevent scanning outside allowlists or continuing past the approved window.
- [ ] Never inadvertently print credentials into command lines, logs, or screenshots.
- [ ] Record routes/methods/roles actually covered.

### After Execution

- [ ] Revoke credentials/leases or ensure prompt expiration; disable test accounts if no longer needed.
- [ ] Remove secrets and sensitive data from temp files, contexts, reports, and artifacts.
- [ ] Restore test data; inspect side effects and staging health.
- [ ] Retain metadata: timestamps, test identity labels (not passwords), deployed version, scope, and uncovered areas.
- [ ] Triage findings with evidence; zero findings are valid only within the actually verified scope.

### Key Takeaways

- **SAST** needs code and reporting permissions, not application login credentials by default.
- **Authenticated DAST** needs application accounts with accurate roles, data, and states to execute scenarios. Test admin accounts apply only to matching targets.
- **Least privilege, approved scope, short TTLs, revocation, and redaction** are layered controls that must work together.
- **OIDC/workload identity** helps CI fetch secrets securely when supported, but does not replace target application login flows.
- **A “zero findings” scan is incomplete if credentials expired or the scanner held the wrong role.** Always report authentication coverage alongside findings.
