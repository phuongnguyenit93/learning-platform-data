# Scoping Out Third-Party Services, External Domains, and Unscannable Resources

## Lesson Objectives

A modern system rarely consists solely of source code and servers managed by a single team. Applications call payment gateways, identity providers, CDNs, partner APIs, storage services, SaaS platforms, and numerous vendor-operated domains. When running **SAST** or **DAST**, defining scope accurately is just as critical as picking tools: scanning the wrong asset can breach agreements, disrupt third-party services, or expose data; omitting organization-controlled assets leaves security blind spots.

This lesson explains how to isolate **third-party services, external domains, and resources that are unauthorized or unsuitable to scan**. After this lesson, you will be able to:

- Distinguish assets under organizational control from services merely integrated or leased.
- Build explicit inclusion and exclusion scopes for SAST and DAST.
- Verify owners, testing authorization, environments, paths, accounts, and technical limits before running scans.
- Handle redirects, CNAMEs, CDNs, shared APIs, subdomains, and external dependencies without accidentally expanding scope.
- Record exceptions, approvals, evidence, and expiration dates so scope stays auditable.

## 1. Why Define Boundaries Before Scanning?

SAST typically analyzes repositories, workspaces, code packages, or configurations fed into the tool. DAST sends requests to a running application. The two techniques have different boundaries:

- For **SAST**, boundaries are typically repositories, branches/commits, directories, packages, submodules, generated code, vendored libraries, and analyzed file types. A repository containing a vendor URL does not grant the organization permission to scan the server at that URL.
- For **DAST**, boundaries are authorized network targets and behaviors: scheme, hostname, port, path, method, environment, account, traffic origin, and test type. A page may redirect to another domain; tools must never automatically follow redirects outside approved scope.

A domain appearing in DNS configs, frontend code, config files, or integration lists only indicates a technical link. It **does not prove ownership or testing permission**. Similarly, admin access to a SaaS account does not authorize penetration testing against the provider's shared infrastructure.

### Risks of Unclear Scope

1. **Impact on third parties:** high-load tests, fuzzing, or malformed inputs can disrupt partner APIs or multi-tenant systems.
2. **Breach of terms and agreements:** providers may restrict testing, require advance notice, specify test windows, or demand written authorization.
3. **Data leakage:** reports may capture tokens, cookies, customer info, internal URLs, payloads, or responses belonging to another tenant.
4. **Skewed results:** WAFs, CDNs, reverse proxies, sandboxes, and mocks respond differently from real apps; scanners may misattribute findings to your own system.
5. **Testing blind spots:** overly broad exclusions drop endpoints the organization actually controls, especially when deployed behind shared platforms or domains.

The core principle is: **only scan assets with an identified owner, clear testing authorization, and explicitly documented technical scope**. When unverified, keep the asset pending clarification and seek safe alternative evaluation methods.

## 2. Classifying Assets by Control and Testing Authorization

Do not classify solely by whether a domain belongs to the company. Evaluate ownership, administrative control, operations, contracts, and permitted scope together.

| Asset Group | Example | Default Handling |
| --- | --- | --- |
| Organization-owned and operated assets | App repositories, internal APIs, team-managed staging | Can enter scope once owner confirms and environment is specified |
| Leased infrastructure with org-managed workloads | VMs, containers, clusters, or buckets in the org's cloud account | Scan only specific approved resources; check cloud policies and shared boundaries |
| Third-party SaaS / managed services | Payment gateways, CRM, IdP, email, analytics | Do not run active DAST on provider infrastructure by default; use assurance docs, sandbox APIs, or test agreements |
| Partner-owned APIs / domains | Shipping APIs, partner webhooks, external auth domains | Exclude from DAST targets unless written permission covers exact hostnames, actions, and timing |
| Shared or unowned/unclear resources | Multi-tenant CDNs, shared cloud IPs, unknown hostnames | Do not scan until ownership and authorization are verified |
| Decommissioned or transferred resources | Legacy domains, retired endpoints, predecessor-unit environments | Verify status, ownership, and takeover risks before including or excluding |

**Access rights do not equal testing rights.** You may hold an API key to integrate a service without permission to send SQL injection probes to the provider's endpoint. You may manage DNS for a domain where one hostname points to vendor-operated infrastructure. Each case requires specific authorization.

### Questions to Answer for Every Asset

- Who owns the asset and who holds technical responsibility?
- Who operates the system, and is infrastructure shared with other customers?
- Under which contract, vendor policy, or approval record does the organization hold scan permission?
- Which domains, IP addresses, ports, and paths are permitted?
- Which check types are allowed: passive, authenticated, active scanning, fuzzing, or load testing?
- Which environment and time window are approved? Is there an incident contact?
- Which test data may be used and where are reports stored?

If you cannot answer the questions establishing testing authorization, the asset is not ready for DAST.

## 3. Scoping for SAST: Repositories and Dependent Source Code

SAST does not generate traffic to external domains merely by scanning code, yet source scope still requires governance. Repositories may contain partner code, third-party libraries, auto-generated builds, sample code, or vendor-supplied copies.

### Components Typically Included

- Application code developed and maintained by the organization.
- Security configs, IaC, and deployment manifests in project scope, if the tool is configured to analyze those formats.
- Build scripts, pipelines, and glue code connecting to external services.
- Adapters, wrappers, clients, and callback/webhook handlers written by the team.
- Relevant routing, authentication, authorization, and secret-management configuration files.

### Components Requiring Separate Handling Decisions

| Component | Questions to Consider | Appropriate Practice |
| --- | --- | --- |
| Third-party libraries in package managers | Are versions and provenance clear? | Manage via SCA/SBOM and dependency updates; SAST still analyzes how app code calls libraries |
| Vendored code copied into repository | Is modification/scanning permitted and who updates it? | Clearly mark source; apply suitable rules, track versions and vendor security advisories |
| Generated code | Can code be regenerated from schemas or generators? | Prefer scanning source templates and generator configs; exclude generated output only with reproducible justification |
| Test fixtures, samples, mocks | Are they packaged or deployed into production? | Controlled exclusion from certain rules if excluded from artifacts; keep checks preventing unsafe patterns from reaching runtime |
| Submodules or nested repositories | Same organization and same access rights? | Record exact repo, commit, and owner; never expand automatically to external sources |
| Build artifacts, minified files | Is original source available to analyze? | Prefer source; if scanning artifacts, configure separately and avoid noisy duplicate reports |

Directory exclusions must not become a way to artificially clean up reports. Before adding `vendor/`, `generated/`, `examples/`, or `test/` to an ignore list, check whether their contents can be built, packaged, or executed in production. Code labeled “test-only” remains dangerous if accidentally shipped in a release image.

### External URLs in Source Code

When partner hostnames appear in source:

1. Determine why the code uses the hostname: API call, OAuth/OIDC redirect, webhook, CDN, telemetry, or script loading.
2. Identify organization-owned adapters and data handlers; these need thorough SAST.
3. Inspect authentication, TLS verification, webhook signature checks, redirect URI validation, timeouts, and error handling.
4. Never copy a hostname into DAST targets solely because it appears in source.
5. If the partner service needs evaluation, rely on sandboxes, security docs, assurance reports, or agreed testing procedures.

## 4. Scoping for DAST: Domains, Hosts, Endpoints, and Redirects

DAST scope must be specific enough for the tool to know exactly which targets may receive requests. Entering a root domain and enabling unbounded crawling is unsafe for applications with multiple subdomains and external integrations.

### Multi-Layer Scope Definition

| Layer | Details to Record | Example |
| --- | --- | --- |
| Protocol | Permitted scheme | https |
| Hostname | Exact FQDN or approved wildcard | staging-api.example.internal |
| Port | Permitted ports | 443 |
| Path | In-scope prefixes or endpoints | /api/v1/, /account/ |
| Method | Permitted GET, POST, PUT, etc. | GET/POST on test data |
| Environment | Dev, test, staging, or production | Isolated staging |
| Identity | Test accounts/roles and tenants | security-test-user, dedicated tenant |
| Intensity | Crawl, passive scan, active scan, and rate limits | Bounded crawl; active scan per approved profile |
| Timing | Execution window and on-call contact | Per change window |
| Scan origin | Permitted runner, egress IP, or agent | CI runner with static IP |

Root domains, subdomains, hostnames, and IPs are not interchangeable. `example.com`, `api.example.com`, and a CDN-serving IP address can have different owners or policies. Wildcards like `*.example.com` might cover hostnames leased to third parties; use wildcards only after verifying the entire subset and testing rights.

### Redirects and Cross-Domain Navigation

A login endpoint may redirect users to an identity provider; a checkout page may redirect to a partner gateway; the frontend may load JavaScript from a CDN. Scanners can discover these URLs in HTML or follow HTTP redirects.

Handling rules:

- Restrict redirects to approved hostnames; when redirecting externally, log the target URL as a dependency and stop crawling at the boundary.
- Never auto-add a destination hostname to the allowlist just because the app redirects there.
- Verify OAuth/OIDC redirect URIs and callbacks match valid configured allowlists.
- Test organization-owned app logic before and after redirects: building requests, passing parameters, verifying state/nonce, handling callbacks, and storing sessions.
- If a partner provides a dedicated sandbox with written permission, define an independent scope with its own hostname, accounts, data, and limits.

### DNS, CNAME, CDN, and IP Addresses

Hostnames can point via CNAME to CDNs, WAFs, hosting providers, or SaaS platforms. DNS returning an IP does not prove the organization owns that IP. One IP can serve multiple customers, and the same hostname can resolve to different IPs by region or time.

Before scanning:

1. Cross-check DNS records against the asset inventory and vendor records.
2. Verify who controls the origin, CDN distribution, WAF, and routing rules.
3. Check whether the target shares an IP/tenant with other customers.
4. Approve the exact hostname as target; never expand scans across an entire IP range or co-hosted virtual hosts.
5. If a CNAME points to a third-party service, stop at the verified-authority hostname; obtain provider approval before deeper testing.

Never rely on a single DNS lookup or DNS cache to infer ownership. DNS is routing metadata, not a testing authorization.

## 5. Resources to Exclude from DAST or Gate Behind Separate Approval

Some resources should be excluded by default because they cause side effects or cross authority limits. “Exclusion” must state exact scope and reason; avoid broad rules that gut application coverage.

| Resource / Behavior | Why Restrict | How to Handle |
| --- | --- | --- |
| Partner-owned APIs, domains, and IPs | No testing rights or shared infrastructure | Exclude from targets; assess via sandbox/separate agreement |
| Real payment and transaction pages | May place orders, charge money, or issue refunds | Use sandbox and synthetic data; exclude real transactions |
| Email/SMS/push sending functions | May send real messages or incur costs | Internal mock/sink; restrict test recipient accounts |
| Account deletion, data deletion, order cancellation | Hard-to-reverse actions | Block in DAST; test via fixtures or isolated environments |
| Global logout, password reset, account lockout | Can disrupt shared users and accounts | Dedicated test accounts, bounded sessions, approved test cases |
| Infrastructure admin APIs or control planes | Broad blast radius, high privileges | Controlled testing with dedicated owner approval |
| Health check / metrics / debug endpoints | Can cause load, leak ops data, or contain secrets | Passive checks only or per agreed profile |
| File uploads, import/export, queue processing | May store payloads, trigger background jobs, or consume resources | Cap file sizes, use benign data, clean up post-test |
| Production systems with live data | Availability and data integrity risks | Prefer staging; if mandatory, require approval and safe profile |
| Unowned subdomains or legacy hostnames | May be transferred or hijacked externally | Do not scan until ownership and status are verified |

Excluding a path from active scanning does not mean skipping all security checks. For example, real payment endpoints must not receive active payloads, yet can still be reviewed via SAST code inspection, configs, authorization checks, and sandboxes. The goal is maintaining risk coverage via suitable methods.

## 6. Process for Creating, Approving, and Maintaining Scope

~~~mermaid
flowchart TD
    A["Build app and dependency inventory"] --> B["Assign owners, environments, and vendors"]
    B --> C["Verify testing rights and terms"]
    C --> D{"Rights and targets clear?"}
    D -->|No| E["Keep out of scope, request verification or sandbox"]
    D -->|Yes| F["Create allowlist and exclusion list"]
    F --> G["Assess impact, limits, and scan window"]
    G --> H["Owner + Security + Ops approve"]
    H --> I["Configure scanner and validate targets"]
    I --> J["Run controlled pilot"]
    J --> K{"Exceeded scope or caused impact?"}
    K -->|Yes| L["Halt scan, preserve logs, notify contacts"]
    K -->|No| M["Run per plan and store results"]
    M --> N["Review changes, expirations, and update scope"]
    N --> A
~~~

### Step 1 — Build the Inventory

Gather hostnames, endpoints, repositories, environments, cloud accounts, integrated APIs, and owners from organization-managed sources. Record data sources and update timestamps. Never infer assets from a random list of scraped URLs and treat them all as valid targets.

### Step 2 — Verify Vendor Rights and Conditions

Read terms of service, vulnerability disclosure / penetration testing policies, contracts, and vendor guidelines. If advance notice, source IP registration, scheduling, or approval tickets are required, complete them prior to running. Store approval evidence under access control.

### Step 3 — Write Allowlists and Exclusions

The allowlist specifies exact permitted targets; exclusions specify resources or actions to avoid. Each exclusion entry should have:

- Asset/hostname/path name or narrow pattern.
- Owner and exclusion rationale.
- Verification source (contract, ticket, vendor doc, or internal approval).
- Alternative evaluation method if the risk still needs assessment.
- Approver, start date, and review expiration date.

### Step 4 — Approve and Validate Configuration

The app owner confirms assets; Security confirms targets, rules, and test depth; Ops confirms environment, scan origin, accounts, limits, and kill switches. Validate configs with a bounded crawl or probe request confirming the scanner touches only intended targets.

### Step 5 — Run and Monitor

Watch redirects, newly encountered hostnames, response codes, traffic volume, service errors, and signs of out-of-scope hits. Maintain an on-call responder or contact able to stop the job. If an unapproved target is touched, stop at the boundary and investigate how it entered the crawl.

### Step 6 — Review Periodically and Upon Changes

Revisit scope when adding domains, switching CDNs, changing vendors, opening new APIs, altering tenants, migrating clouds, updating contracts, or transferring ownership. Never keep exclusions permanent solely due to an old approval. Expired entries must be reviewed, renewed with justification, or removed.

## 7. Example Testing Scope Manifest

A manifest keeps Dev, Security, Ops, and CI/CD aligned on one definition. The structure below is an **illustrative template** that must be translated into schemas and enforcement mechanisms suited to your organization's scanners.

~~~yaml
scope:
  id: checkout-staging-2026-01
  application: checkout
  environment: staging
  owner: checkout-platform
  approval:
    ticket: SEC-APPROVAL-142
    approved_by: application-owner-and-security
    valid_until: 2026-12-31

dast:
  allowed_targets:
    - scheme: https
      host: staging-checkout.example.internal
      ports: [443]
      paths:
        - /api/v1/
        - /account/
      methods: [GET, POST]
      test_identity: checkout-security-test
      profile: staging-safe-active
  excluded_targets:
    - target: pay.partner.example
      reason: third-party payment provider
      alternative: provider-sandbox-and-assurance-report
      approval_reference: vendor-policy-review
    - target: /api/v1/orders/real-payment
      reason: creates real financial transactions
      alternative: isolated-payment-sandbox
    - target: /admin/production/
      reason: production administration outside this test
  limits:
    max_requests_per_second: 2
    follow_redirects_outside_allowlist: false
    stop_on_unexpected_host: true
    use_synthetic_data_only: true

sast:
  repositories:
    - name: checkout-api
      ref: release-candidate
      commit: approved-commit
  include:
    - src/
    - config/
    - infrastructure/
  review_separately:
    - vendor/
    - generated/
  exclusions:
    - path: test/fixtures/large-synthetic-data/
      reason: generated test data; no executable application code
      expires: 2026-12-31
~~~

Hostnames, tickets, commits, and dates above are illustrative only. Never copy the template straight into a live pipeline without replacing them with real assets and approvals.

A manifest works only when the scanner or orchestration layer **actually enforces** it. Depending on the tool, configure target URLs, contexts, includes/excludes, authentication, crawl depth, policies, and rate limits. Never assume an arbitrary YAML file is automatically understood by Semgrep, CodeQL, or ZAP. Inspect the final effective configuration and logs of targets the job actually accessed.

## 8. Enforcing Boundaries in CI/CD and Tools

### Semgrep and CodeQL

- Run against defined repositories, commits, and paths. Bind results to commits so findings trace to exact versions.
- Manage submodules, monorepos, and external repos as distinct owned sources. Check out/scan only with clear access rights and objectives.
- Keep ignores/excludes narrow, justified, and reviewed; avoid skipping an entire application directory just because a few generated or vendor files live inside.
- Track third-party dependencies via appropriate SCA/SBOM workflows. SAST evaluates how app code uses dependencies; it does not replace version and advisory tracking.
- Never put real secrets in fixtures, examples, or scan artifacts. Restrict read access to reports and logs.

### OWASP ZAP

- Configure contexts containing only approved hostnames and URLs; craft include/exclude regexes carefully so they don't match unintended hosts.
- Inspect redirect policies and out-of-context URL handling. Confirm actual behavior in logs or request reports, not just UI settings.
- Use dedicated least-privilege test accounts sufficient for target features; isolate tenants and test data from real users.
- Pick scan profiles, request caps, and schedules by environment. Passive scans carry lower impact; active scans send payloads and require dedicated approval and controls.
- Never treat the spider missing an endpoint as proof the endpoint doesn't exist. Supplement URLs from API docs and verify coverage by role/workflow.

### Distinguishing Scope Errors from Scanner Outcomes

| Situation | Interpretation | How to Handle |
| --- | --- | --- |
| Job succeeds, targets accurate, zero findings | No issues detected within executed scope and coverage | Record scope/coverage; do not conclude whole system is safe |
| Job cannot reach target due to DNS, TLS, or auth | Scan incomplete or coverage missing | Fix config/permissions and re-run; never report security PASS |
| Scanner follows redirect to partner domain | Scope-breach risk | Stop/restrict redirects, audit logs and context configuration |
| Wildcard hostname resolves to another tenant | Scope too wide or ownership unclear | Narrow targets, verify hostnames and authorization |
| Endpoint excluded because it mutates real data | Active scan has limits | Test via sandbox/mock or code and config review |
| Report misses part of repo because submodule wasn't checked out | Incomplete SAST coverage | Document unscanned portion, grant proper access or assess separately |

## 9. Responding When a Scanner Hits Out-of-Scope Targets

If logs show the scanner sent requests to an unapproved hostname, IP, or function:

1. **Halt the job or block further requests** using the prepared kill switch.
2. Record timestamp, target, necessary request metadata, job ID, scanner config, and operator; protect logs from leaking cookies, tokens, or PII.
3. Notify the application owner, Security, Ops, and the vendor contact if policy requires.
4. Assess impact: were data modified, transactions created, accounts locked, load spiked, or another tenant's data accessed?
5. Execute recovery/incident actions per org runbooks and vendor agreements; never keep probing “to see what happens.”
6. Fix allowlists, redirect policies, auth, crawler settings, or request limits; validate against a safe target before the next run.
7. Capture lessons learned and update manifests, runbooks, and config checks to prevent recurrence.

If signs of unauthorized access, data exposure, or service disruption appear, escalate to incident response. Scanner reports do not replace incident assessment and handling.

## 10. Pre-Launch Checklist

**Authorization and Ownership**

- [ ] Technical owner exists for every repository, hostname, and environment.
- [ ] Testing authorization evidence exists for org assets and separate approval for third-party services if needed.
- [ ] Vendor terms, notice requirements, testing windows, and contacts have been checked.
- [ ] Shared assets, wildcards, CNAMEs, CDNs, and uncontrolled IPs are identified.

**Technical Scope**

- [ ] SAST specifies repositories, commits, submodules, and clear includes/excludes.
- [ ] DAST specifies scheme, hostname, port, path, method, environment, account, and scan origin.
- [ ] External redirects are blocked; unverified hostnames are never crawled automatically.
- [ ] Resources creating transactions, sending notifications, deleting data, or impacting production are handled separately.
- [ ] Rate limits, execution windows, profiles, and kill switches are defined.

**Data and Operations**

- [ ] Only appropriate test accounts, tenants, and synthetic data are used.
- [ ] Logs and reports are protected; secrets and PII are minimized/redacted.
- [ ] An operator monitors the job and knows how to halt it on scope breach.
- [ ] Alternative assessment plans exist for unscanned assets.
- [ ] Allowlists/exclusions carry approvers, rationales, and review dates.

## 11. Applied Exercise

An e-commerce application consists of:

- `shop.example.com`: company-managed frontend behind a CDN.
- `api.shop.example.com`: API operated by internal team inside company cloud account.
- `login.identity-vendor.com`: login page hosted by identity provider.
- `pay.partner-payments.com`: partner payment gateway.
- `legacy.shop.example.com`: legacy hostname whose CNAME points to a hosting platform with unknown owner.
- Repository `shop-web` containing frontend code, OAuth adapter, payment client, and `vendor/` directory.

Define SAST and DAST scope for a staging test cycle. A sound approach:

| Component | SAST | DAST |
| --- | --- | --- |
| `shop-web` and OAuth adapter | Scan internal code, focusing on state/nonce checks, redirect URIs, and callback handling | Test company staging frontend and callbacks; do not crawl into IdP domain |
| `api.shop.example.com` | Scan API repo and team-owned configs | Add staging API to allowlist after verifying hostname, authorization, accounts, and test data |
| `login.identity-vendor.com` | Do not scan vendor code/infra without permission; review internal integration | Exclude from default targets; rely on sandbox or vendor assurance evidence |
| `pay.partner-payments.com` | Scan company-written payment client/adapter | Exclude from default targets; test partner sandbox only with approval |
| `legacy.shop.example.com` | Does not affect current code scope unless relevant source remains | Do not scan until ownership and DNS/CNAME state are verified |
| `vendor/` | Classify provenance and responsibility; use SCA for dependencies, SAST per project policy | Not a DAST target merely because it resides in the repository |

Before launch, verify the frontend CDN and origin are in authorized scope, staging holds no real transaction data, external redirects are blocked, and the legacy hostname stays out of scope until verified. Even if the identity or payment services cannot be scanned directly, the organization's own integration code and callback flows can still be thoroughly assessed.

## Key Takeaways

Testing scope is a decision about **authorization, assets, and technical boundaries**. SAST must clearly identify repositories and analyzed code components; DAST must clearly specify hostnames, paths, environments, identities, and allowed behaviors. Third-party services, external domains, shared resources, and side-effecting features must be excluded or separately approved. Every exception needs rationale, evidence, an accountable owner, and a review date. Only when scanners strictly obey approved allowlists and exclusions can scan results be trusted.
