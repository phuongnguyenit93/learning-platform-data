# Building an Isolated Testing Environment with Representative Configuration

In DevSecOps, security testing depends not only on the quality of scan rules but also on **where the checks are executed**. An application running locally with authentication disabled can behave completely differently from a real system with a reverse proxy, JWTs, multiple tenants, and authorization policies. Conversely, sending active test requests to an environment using real data can modify records, trigger emails, or disrupt services. Therefore, you need an environment that both **isolates impact** and **represents the security conditions under test**.

This lesson belongs to the **Safe Testing Environments** chapter of the **DEVSECOPS_SAST_DAST** module. It guides the design, setup, and verification of a testing environment for **SAST (Semgrep, CodeQL)**, **DAST (OWASP ZAP)**, and context-aware API testing, enabling appropriate checks to be integrated into CI/CD without depending on production data or services.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what **isolation** and **representative configuration** mean, and why both must be balanced.
2. Identify the network, identity, data, secret, and external dependency boundaries that must be controlled when building a security test lab.
3. Design a reproducible deployment model using containers or ephemeral infrastructure, with synthetic data and accounts holding different permissions.
4. Choose where to run Semgrep/CodeQL, ZAP passive scan, ZAP active scan, and API authorization tests.
5. Define environment verification criteria, collect evidence, avoid false alerts, and clean up after each CI/CD run.

## 2. Two Parallel Requirements: Isolation and Representation

### 2.1. Isolation to Limit Blast Radius

An **isolated environment** is structured so that scanning activities, test data, and application faults **have no unintended path of impact** on real assets. Isolation is more than renaming a host to `staging`: you must inspect network paths, credentials, databases, cloud accounts, webhooks, email, queues, and mutable resources.

Key boundaries include:

- **Network:** scanners send requests only to approved test targets; the test application cannot arbitrarily call production endpoints or unrelated internal networks.
- **Data:** use synthetic data or properly processed and approved data; prefer fully synthetic data whose state can be reset.
- **Identities and secrets:** use accounts, signing keys, tokens, passwords, and permissions dedicated to the test environment; never reuse production secrets.
- **External dependencies:** payments, email, SMS, object storage, webhooks, and third-party APIs are replaced by simulations (*stubs/mocks*) or dedicated sandboxes authorized by the provider.
- **Resources and time:** cap CPU, memory, runtime, and request intensity; ensure the test environment can be stopped and torn down without affecting other services.

Do not assume that “Docker container,” “separate namespace,” or “same internal network” automatically guarantees full isolation. For example, a container can still reach the Internet if outbound routing is allowed, see secrets via environment variables, or touch the host if the Docker socket is mounted. **Boundaries must be configured and verified.**

### 2.2. Representing Real Exploitation Conditions

A **representative configuration** does not need the exact scale or full dataset of production. What matters is preserving **the properties that can alter test conclusions**:

| Aspect | Properties to Represent | Consequence of Diverging Too Far |
| --- | --- | --- |
| **Software version** | Source code/commit, libraries, runtime, container structure, DB schema matching the build under test | Scanning a build lacking actual code paths or failing to reproduce bugs |
| **HTTP path** | Relevant API routes, reverse proxy, TLS, redirects, headers, HTTP methods | Scanner observes different behavior or bypasses expected boundaries |
| **Authentication** | Same session/token type, signature verification, expiration, identity issuance mechanism | Misjudging login flaws or skipping critical protection layers |
| **Authorization** | Roles, tenants, ownership, deny-by-default policies, resource states | Unable to test BOLA/IDOR, BFLA, or tenant isolation |
| **Data and state** | Schema, constraints, record types, order states, subject relationships | Tests fail to trigger the intended business branches |
| **Security settings** | Feature flags, cookies, CORS, security headers, caching, timeouts, size and rate limits | Causes false positives or false negatives due to config mismatch |
| **External dependencies** | API contracts, response shapes, errors, latency, retries, idempotency in stubs/sandboxes | Misses bugs in webhook handling, retries, or transaction states |
| **Observability and logging** | Logs/audit trails, correlation IDs, redaction levels, metrics, and error details | Cannot tell what test requests affected or why they were rejected |

For example, you may only need **two tenants and five synthetic records** to test multi-tenant authorization. However, that test cannot be considered representative if staging **disables tenant checks** or makes every account an administrator. A representative configuration must preserve **security semantics** even with smaller data volumes.

### 2.3. Environment Tiers to Distinguish

| Environment | Purpose | Typical Limitations | Suitable Checks |
| --- | --- | --- | --- |
| **Code checks on PR** | Early feedback on code changes | Does not require a running app; may lack deployment context | Semgrep, CodeQL, policy unit tests |
| **Local lab / Ephemeral CI** | Reproducible defect testing with synthetic data | May simplify proxy/SSO or cloud infrastructure | API tests, ZAP baseline, bounded active tests |
| **Production-like staging** | Verify deployment paths and critical security configurations | Requires stronger control of accounts, resources, and impact | DAST, authorization tests, multi-step flows, operational monitoring |
| **Production** | Live system serving real users | Direct risk to service availability and live data | Monitoring, config checks, and explicitly approved activities; minimize state-changing tests |

This lesson focuses on building a **local/ephemeral CI lab** and ensuring it provides meaningful results compared to staging. For tests requiring higher fidelity (such as TLS, WAF, IAM, or cloud network policies), use a protected staging environment deployed under its own governance process.

## 3. Designing the Model Before Deployment

Suppose a commerce application has an `Order API`, PostgreSQL database, token authentication, order management features, and payment webhooks. The goal is to test risks: SQL injection, reading other users’ orders, missing API authorization, and accepting invalid webhooks.

### 3.1. Component and Boundary Diagram

```mermaid
flowchart TB
    subgraph CI[Controlled CI runner / developer machine]
        SAST[Semgrep / CodeQL on source code]
        ORCH[Orchestrator: create, seed, verify, clean lab]
    end
    subgraph LAB[Isolated per-run lab network]
        TEST[API tests with synthetic users A / B / admin]
        ZAP[ZAP: HTTP observation and testing]
        APP[Order API - build under verification]
        DB[(PostgreSQL - synthetic data)]
        MOCK[Mock payment / email / webhook]
        TEST -->|Internal HTTP| APP
        ZAP -->|Scoped internal HTTP| APP
        APP -->|SQL| DB
        APP -->|Internal API| MOCK
    end
    ORCH -->|provision and orchestrate| LAB
    SAST -.->|results at same commit| ORCH
    PROD[(Production services and data)]
    LAB -.->|No granted access path| PROD
```

The dashed line to production **depicts a policy requirement**, not an automatic feature of the diagram. The team must verify networking, accounts, and configuration to ensure requests from both ZAP **and the target application** cannot escape to live systems. If a feature needs to call an external provider, that connection must be restricted to a specific sandbox/allowlist; never let production URLs leak into lab config.

### 3.2. Threat Model for the Testing Environment Itself

A test lab also has an attack surface. Before granting permission for active scanning, document:

| Asset to Protect | Unwanted Scenario | Design Measure and Check |
| --- | --- | --- |
| Production database | Lab accidentally uses live `DATABASE_URL` | Use dedicated DB with dedicated secrets; verify host/instance name and block external lab connections |
| Payment/email systems | Test data triggers real charges or notifications | Use mocks/sandboxes, restrict outbound traffic, verify target URLs from runtime config |
| CI runner or host | Privileged container, mounted Docker socket or sensitive dirs | Never mount socket/host secrets into app or scanner; run with least privilege |
| Keys, tokens, and test data | Secrets logged or written to ZAP reports | Use short-lived secrets, redact logs, restrict report access, set retention policy |
| Other test environments | Scanner accidentally targets another team’s container/project | Dedicated namespace/project/network and data per job; fixed target host |
| CI resources | Aggressive scanning exhausts CPU/memory or hangs job | Set timeouts, resource limits, schedules, request caps, and stop mechanisms |

Verifying “cannot reach production” must be done **without sending risky test load** to production: inspect/verify routes, DNS, firewall rules, egress controls, and run non-disruptive connectivity checks against a controlled endpoint owned by the team. Never test isolation by firing attack payloads at live servers.

## 4. Preparing Reproducible, Representative Configurations

### 4.1. Pin Versions and Map Configurations

Every run must record which **application commit**, **artifact/container image**, **DB migration**, **SAST rules**, **ZAP version**, and **test suite** were used. Use the same verified artifact to deploy to staging when the release process allows, avoiding rebuilds that yield different results.

Maintain a list of properties kept identical versus intentional differences:

```text
Property           Production                 Security lab
Code/runtime       Release under review       Same commit and matching runtime
DB schema          Migration version N        Same migration N, small synthetic data
Authentication     Verified token/session     Same checks, test keys & test accounts
Authorization      Real roles/tenants         Same policy, synthetic subjects/tenants
Reverse proxy      TLS + headers + routing    Equivalent proxy when test requires it
Payments/email     Real providers             Mock/sandbox, no real accounts
Secrets            Production secrets         Independent, short-lived test secrets
Network            External services allowed  Outbound restricted or blocked
```

For example, if a test targets cookie protections (`Secure`, `SameSite`) or header forwarding through a reverse proxy, the lab **must run behind a representative HTTPS/proxy layer**. Results from scanning `http://app:8080` directly cannot prove production compliance for controls that only apply across TLS/proxy boundaries.

### 4.2. Preserve Security Controls Instead of Disabling Protections

Shortcuts that produce misleading conclusions include `AUTH_DISABLED=true`, `ALLOW_ALL_ROLES=true`, `SKIP_SIGNATURE_CHECK=true`, disabling tenant filters, or using an `admin` account for every request. Disabling these controls speeds up development but destroys your ability to verify the very security behavior under test.

If tests need synthetic identities, use a **dedicated test identity provider**, test keypairs, or fixtures issued through an authentication flow **matching production**. For external OAuth/OIDC, a mock provider helps validate issuer, audience, scopes, and signatures, though real integration assumptions still need verification in production-like staging.

### 4.3. Purposeful Synthetic Data

A minimal seed for testing order permissions:

| Subject | Tenant | Role | Synthetic Resource |
| --- | --- | --- | --- |
| `customer_a` | `tenant_1` | Customer | `order_a` owned by A |
| `customer_b` | `tenant_1` | Customer | `order_b` owned by B |
| `customer_c` | `tenant_2` | Customer | `order_c` owned by C |
| `support_1` | `tenant_1` | Support with assigned scope | Can view only assigned orders |
| `finance_1` | `tenant_1` | Finance with limited rights | Can process synthetic transactions per policy |

Add orders in `new`, `paid`, `shipped`, and `cancelled` states, duplicate webhook deliveries, and a non-existent resource ID. A small dataset with explicit ownership relationships tests **allow / deny**, same-tenant / cross-tenant, valid / invalid state transitions, and replay handling.

**Do not copy raw production data** just to make it look “realistic.” Partially masked personal data can still be sensitive and requires formal data governance. For this lesson’s goals, prefer synthetic data generated from fixture scripts and deleted after testing.

## 5. Example Lab Deployment with Docker Compose

The example below illustrates placing **the application, PostgreSQL, and ZAP on a private network**, without publishing application or DB ports to the host. This is a **template framework that must be adapted to the real application**: application image, DB config variables, health checks, seed data, and report paths must match your project. Run these steps on a dedicated testing runner/machine, never on a production host.

```yaml
# compose.security-lab.yml (illustrates environment structure)
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: lab
      POSTGRES_USER: lab
      POSTGRES_PASSWORD: ${LAB_DB_PASSWORD:?Provide a lab-only password}
    tmpfs:
      - /var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U lab -d lab"]
      interval: 5s
      timeout: 3s
      retries: 12
    networks: [security_lab]

  app:
    image: ${APP_IMAGE:?Provide the application image for this commit}
    environment:
      APP_ENV: security-test
      DB_HOST: db
      DB_NAME: lab
      DB_USER: lab
      DB_PASSWORD: ${LAB_DB_PASSWORD:?Provide a lab-only password}
    depends_on:
      db:
        condition: service_healthy
    # No ports declared: only containers inside the lab call it directly.
    networks: [security_lab]

  zap:
    image: ghcr.io/zaproxy/zaproxy:stable
    profiles: [scan]
    command:
      - zap-baseline.py
      - -t
      - http://app:8080
      - -J
      - /zap/wrk/zap-baseline.json
    volumes:
      - ./scan-reports:/zap/wrk
    depends_on: [app]
    networks: [security_lab]

networks:
  security_lab:
    internal: true
```

In this Compose file, `security_lab` with `internal: true` helps isolate the container network from external networks as supported by Docker. **Do not treat this as a complete security boundary in every environment**: verify other networks attached to containers, Docker daemon/CI permissions, host mounts, secrets, and firewall rules. Also restrict DNS scope, outbound connections, and network permissions at the runner or infrastructure level when strict isolation is required.

`postgres:16-alpine` and `ghcr.io/zaproxy/zaproxy:stable` are readable examples; in strictly reproducible pipelines, **pin vetted versions or digests** and record versions in the report. `APP_IMAGE` must reference the artifact tied to the commit/build under test. Never use an arbitrary image merely because it shares the application name.

### 5.1. Items to Adjust Before Running

1. **Does the application actually listen on port 8080?** `http://app:8080` is only a sample address. If the app listens on another port or enforces HTTPS, adjust the target and proxy/certificate config accordingly.
2. **How does the application read DB variables?** `DB_HOST`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` are illustrative names, not universal standards. Use the application’s actual configuration mechanism.
3. **Is the application ready when ZAP starts?** `depends_on` `app` does not automatically wait for the application to be ready to serve HTTP. Add an appropriate health/readiness check or bounded wait step before scanning.
4. **Are schema and fixtures applied?** Run migrations and seed synthetic data via repeatable tasks before sending scanner requests.
5. **Can reports be written?** Prepare the `scan-reports` directory with proper write permissions, configure artifact protection, and redact sensitive fields in reports.
6. **Do you need to test TLS, SSO, or reverse proxy behavior?** If yes, add the corresponding components **inside the lab** and scan through the defined entry point.

A typical run follows this sequence:

```text
1. Create a dedicated project/network/namespace for the current CI run
2. Set lab-only secrets and select image by commit
3. Start DB and application; apply migrations and seed synthetic data
4. Wait for readiness, verify no unauthorized outbound paths/targets
5. Run API tests covering authentication, authorization, and state transitions
6. Run ZAP passive/baseline; separate active scan only when authorized
7. Collect versioned results and inspect alerts needing verification
8. Destroy ephemeral resources and delete test data/secrets per policy
```

Note: `zap-baseline.py` is an illustrative choice for a **baseline scan primarily using the spider and passive analysis**, not equivalent to a full active scan. Image paths, flags, and capabilities must be verified against the pinned ZAP version. When active testing is needed, use a **separate job** with approved URL scope, methods, intensity, and runtime; do not simply switch to active scan without reviewing impact.

### 5.2. Starting and Tearing Down a Test Run

Assuming a valid application image, fixtures, and test environment variables exist, the illustrative commands below use the Compose file above:

```bash
# Run from the directory containing compose.security-lab.yml.
docker compose -f compose.security-lab.yml config --quiet
docker compose -f compose.security-lab.yml up -d db app

# After readiness, migration, and fixture seeding tasks complete:
docker compose -f compose.security-lab.yml --profile scan run --rm zap

# Clean up containers, networks, and volumes belonging to this job's lab project.
docker compose -f compose.security-lab.yml down --volumes --remove-orphans
```

These commands **do not supply secrets, images, migrations, fixtures, or readiness checks on their own**; they only illustrate execution order. In practice, add data setup, health verification, and ensure `down` is called **even when tests fail** (such as `finally` in a CI script). Assign a **unique Compose project name per job** to prevent collisions between parallel runs; before cleaning up, verify the project targets only lab resources.

In environments using TLS, use lab-issued and lab-trusted test certificates; do not disable TLS verification by default and treat transport validation tests as valid. If a specific test requires an exception, explicitly document which checks are **no longer representative** of production.

## 6. Controlling Network, Secrets, and Scanner Permissions

### 6.1. Restrict Targets Accurately

The list of scanned targets must be declared explicitly: for example, only `http://app:8080` in the lab namespace, without wildcard production domains or internal corporate networks. When the application uses redirects, API links, or sitemaps, ensure the scanner **does not follow links outside scope**. Both spider and active scan modes need corresponding scope and policy settings.

To control the network surface:

- Do not publish DB or API ports on all host interfaces if internal test runners can reach them over the container network.
- Do not attach the scanner to production networks or use corporate VPN/credentials as an implicit bridge to other assets.
- If ports must be opened for manual testers, bind only to loopback or a protected gateway, and close immediately after the session.
- Restrict outbound traffic for **both the scanner and the application**. An SSRF bug in the test app can still send outbound requests even when ZAP calls only an internal URL.
- On cloud/Kubernetes, layer namespaces, network policies, security groups/egress policies, and dedicated service accounts; do not rely on a namespace alone as network isolation.

### 6.2. Separate Identities and Secrets

Scanning accounts need enough permissions to cover target flows without permission to touch real data. For example: customer A, customer B, and a test staff account with scoped permissions on synthetic tenants. For BOLA testing, **at least two subjects** and resources with known owners are required; if the scanner always runs as `admin`, it can miss the very authorization checks you want to measure.

Operational principles: issue secrets via a CI secret manager, never commit them to a shared `.env`; keep secrets valid only in the lab; grant least privilege and revoke after the session; redact cookies, `Authorization`, API keys, PII, and webhook signatures from logs/reports. Restrict who can read scan artifacts because they often contain URLs, parameters, API structures, and response data valuable to attackers.

### 6.3. Sandboxes for External Dependencies

An application integrating with a payment provider must not set `PAYMENT_API_URL` to the production endpoint and simply tag orders as “test.” Simulate valid responses, invalid signatures, timeouts, retries, and duplicate events; or use an **official sandbox** if authorized and backed by isolated test accounts.

Mocks must preserve **security-critical interface contracts**: payloads, signature verification algorithms, headers, latency, and idempotency rules. If the mock skips signature verification while production enforces it, lab tests cannot be used to claim webhook validation is secure. Conversely, if the goal is solely to test Order API authorization flows, a simple payment mock may suffice as long as scope limits are documented.

## 7. Selecting and Running SAST/DAST in the Appropriate Environment

**SAST** inspects source code or program analysis representations; it typically runs on pull requests **without starting the application**. **DAST** sends or observes requests against a running application; thus result accuracy depends heavily on environment, data, state, network path, and identity.

| Check | Where to Run | Preconditions | Impact to Manage |
| --- | --- | --- | --- |
| **Semgrep** | Pull request CI, developer workstation | Repository/commit, relevant rules and config | Primarily reads code; control code and result access |
| **CodeQL** | CI suited for code analysis/builds | Supported language and valid analysis database build | CPU/time resources, code and artifact access |
| **ZAP passive/baseline** | Authorized lab or staging | Running app and valid HTTP URLs/flows | Spider/discovery requests may hit side-effect endpoints; requires scope |
| **ZAP active scan** | Dedicated lab/staging with synthetic data | Scope, intensity, time window, accounts, and emergency stop set | May send state-changing payloads, generate load, or trigger side workflows |
| **API authorization tests** | Lab/staging with multi-identity fixtures | Accounts A/B/tenants, roles, and known synthetic resources | Track data before/after; reset fixtures |
| **Performance/load testing** | Dedicated environment with resource limits | Approved load scenarios and stop thresholds | Resource consumption, availability; keep separate from normal active scans |

### 7.1. Coordinating in a High-Value Sequence

A CI run can start with Semgrep/CodeQL to locate unsafe SQL string concatenation from untrusted input, check policies, and scan for secrets in code. Next, build the same commit, deploy to the lab, run functional and authorization tests against fixtures first; run ZAP baseline to inspect requests/responses; and route findings needing verification into a bounded active scan or manual staging review.

For example, if Semgrep flags a potentially unsafe SQL string construction but ZAP sees no signal on an endpoint, that **does not automatically prove a false positive**: the route may not have been covered, lacked a valid session, or only triggers under specific data states. Conversely, a `500` error during ZAP scanning does not prove SQL injection without verifying cause and impact.

### 7.2. Do Not Trade Away Representative Configuration to Increase Finding Counts

Changes like disabling WAF, turning off authentication, skipping CSRF, allowing all origins, or using an over-privileged DB account may let the scanner reach more code, but **distort exploitation context**. You can run a **separate scan profile** when comparing app responses before and after a protective layer, provided you clearly report the two results under **two distinct configurations**. Never merge them into a claim that “production is exploitable” without verification.

## 8. Confirming Environment Readiness Before Scanning

A meaningful scan begins with **environment checks**. At minimum, distinguish **PASS**, **FAIL**, and **NOT TESTED** for these checks:

| Check ID | Safe Verification Method | Expected Outcome |
| --- | --- | --- |
| `ENV-01` | Record app version, commit, image digest, migration, and scanner version | Same configuration and data are reproducible |
| `ENV-02` | Inspect network routes, DNS, and egress policy in the lab job | No route/access to production assets; scanner URLs match allowlist |
| `ENV-03` | Inspect config secret sources and lab account permissions | No production secrets; least privilege only |
| `ENV-04` | Verify migrations, tenant/role counts, and fixture records | A, B, and distinct tenants have deterministic data |
| `ENV-05` | Log in and call endpoints using valid and invalid accounts | Authentication is actually enforced; invalid/expired tokens are rejected |
| `ENV-06` | A reads A’s resource; B attempts to read A’s resource | Positive test succeeds; negative test is denied per policy |
| `ENV-07` | Send one valid mock webhook event and one invalid-signature event | Behavior matches policy; no real transactions triggered |
| `ENV-08` | Check readiness of app, DB, and report output path | Services pass health/readiness; runner can write artifacts |
| `ENV-09` | Verify stop and teardown mechanisms, including cleanup on failure | Lab torn down for the exact project; no leftover data or secrets violating policy |

Do not start an active scan before completing **environment boundaries, permitted targets, and synthetic data** checks. If `ENV-06` cannot run because account B is missing, the accurate conclusion is **authorization test coverage gap**, not “no vulnerabilities.”

### 8.1. Distinguishing Environment Errors from Security Findings

| Symptom | Causes to Investigate | How to Avoid Wrong Conclusions |
| --- | --- | --- |
| ZAP receives repeated `401` | Expired token, misconfigured login, or genuine rejection | Verify one authorized request with the test account before evaluating coverage |
| Many `403` responses | Correct authorization policy, WAF, proxy, or missing scanner role | Compare requests against expected policy; do not assume `403` is a bug |
| ZAP misses internal endpoints | API not reached via crawl, requires token/state, OpenAPI not imported | Supply API definitions and authorized access scripts; measure coverage |
| SAST flags SQL injection but DAST fails to reproduce | Dead/undeployed code, input never reaches sink, route untested | Trace source→sink flow, verify commit and runtime preconditions |
| Scanner reports missing security headers | Lab scans app directly while production adds headers at reverse proxy | If testing headers, scan through an equivalent proxy or note the limitation |
| Authorization test returns `404` for all accounts | Bad fixture, missing ID, failed migration | Verify the legitimate owner can read the exact same synthetic resource |
| Webhook test “passes” even though mock skips signature verification | Over-simplified mock diverging from real contract | Add signature model or change conclusion to `NOT TESTED` |

## 9. Integrating CI/CD Around Environment Lifecycle

The goal is not to create a permanent staging server and forget to update it. For every pull request or release candidate, the pipeline must know **when to stand up the lab, when to scan, and when to tear down**:

```mermaid
flowchart TD
    PR[Pull request: specific commit] --> SCAN[SAST: Semgrep / CodeQL]
    SCAN --> BUILD[Build artifact and lock test config]
    BUILD --> LAB[Create ephemeral lab/network/secrets]
    LAB --> SEED[Migrate DB, seed fixtures, prepare accounts]
    SEED --> GATE{Isolation + readiness + auth check PASS?}
    GATE -->|No| STOP[Mark ENV FAIL; skip active scan]
    GATE -->|Yes| TEST[API tests and ZAP passive/baseline]
    TEST --> ACTIVE{Active scan scope and approval present?}
    ACTIVE -->|Yes| DAST[Bounded ZAP active scan]
    ACTIVE -->|No| REPORT[Aggregate results and coverage gaps]
    DAST --> REPORT
    REPORT --> CLEAN[Redact data, save artifacts, destroy lab]
    STOP --> CLEAN
```

**Operational practices:**

1. Assign each run a unique ID and project/namespace to avoid sharing DBs, secrets, or networks.
2. Pin images and rulesets, and run repeatable migrations/fixtures. Set timeouts on seed, readiness, and scan steps; unready jobs must fail explicitly.
3. Run **minimal functional and authorization assertions** before DAST to prove the app actually works in its representative configuration.
4. Separate ZAP passive/baseline from active scan; run active scan only with approved scope and limits.
5. Attach redacted logs and reports with commit/build metadata, lab URL, endpoint list, synthetic accounts/roles, and test timestamps.
6. Always run cleanup on success, failure, or cancellation; record cleanup failures, enforce TTLs, and sweep orphaned resources.

Quality gates can block builds on **broken isolation configuration**, **critical authorization test failure**, or **confirmed severe findings**. Unverified SAST/DAST alerts should enter triage with evidence and an owner. Never use total ZAP alert count alone to decide whether a release is safe.

### 9.1. Minimum Report Metadata

```text
Run ID: PR-123-security-lab
Commit / build / schema: <commit> / <image digest> / <migration>
Environment: CI isolated lab, dedicated project namespace
Target scope: http://app:8080 + permitted API endpoints
External dependencies: mock payment, fake email, no production routes
Test identities: A / B / C / support (synthetic accounts, no tokens stored)
Scanners: Semgrep rule set, CodeQL database/query set, ZAP version/policy
Isolation / readiness: PASS | FAIL | NOT TESTED (with evidence)
Coverage: endpoints, roles, states, passive/active scans executed
Findings: severity, confidence, affected path, evidence, owner, triage
Disposition: confirmed | suspected | false positive | accepted risk
Retest: fix commit, rerun reference, related regression tests
Cleanup: lab/secrets/fixtures destroyed per policy
```

**Distinguish three types of evidence:** scanner results show what tools observed; API test results show how application policy behaved; isolation check records show **within what safe boundaries** the tests occurred. A finding is only meaningful alongside its environment context and observed preconditions.

## 10. Hands-On Exercise: Designing a Security Lab for a Multi-Tenant API

A team is building a document management app with `GET /documents/{id}`, `POST /documents`, and `PATCH /documents/{id}`. Data belongs to two tenants; staff can view documents in assigned projects. Production uses HTTPS behind a reverse proxy, JWTs, and PostgreSQL. CI can run containers but **must not use production data or accounts**.

**Task:** propose a lab design capable of testing (1) unauthorized cross-user/cross-tenant document reads, (2) SQL injection risk in search input, (3) web header configuration, and (4) allowing updates only to authorized fields. Specify test types, fixtures, level of representation, and stop conditions.

### 10.1. Reference Solution

**Architecture:** replace Order API with Document API at the exact commit; DB uses production-matching schema with synthetic data; HTTPS test proxy mirrors header configuration; JWTs are signed with test keys; ZAP and the API test runner share the lab network; networks and secrets are separated from production.

| Threat | Fixture and Test | Appropriate Technique | Expected Evidence |
| --- | --- | --- | --- |
| Reading another user’s / tenant’s document | A owns `DOC-A`, B is same tenant, C is different tenant; all three call `GET DOC-A` | Multi-session API tests; SAST policy review; context-aware session DAST | A is allowed; B/C are denied without leaking content |
| SQL injection in search parameter | Trace HTTP → SQL data flow, test safe inputs in staging | Semgrep/CodeQL first; ZAP or API tests to confirm runtime | Parameterized queries; input never interpreted as unauthorized SQL |
| Misconfigured headers/cookies | Test TLS proxy with representative config, inspect responses at HTTPS entry | ZAP passive and manual HTTP inspection | Header/cookie policies match requirements through proxy |
| Modifying sensitive fields | A edits `title` and attempts to inject `ownerId`, `tenantId`, `isPublic` | Negative API tests; SAST mass-assignment checks | Only valid fields change; protected fields cannot be overwritten |

**Stop conditions:** production URL/secret found in lab; scanner redirected outside scope; missing outbound controls; resource limits exceeded; real data detected; proxy/app fails readiness; or fixture loss rendering results unverifiable. After fixing environment issues, rerun tests to separate real defects from setup errors.

### 10.2. Self-Check Questions

1. **Why is an isolated environment not necessarily representative?** A lab may have no Internet access yet disable authentication, lack tenants, or use a different schema; authorization and DAST results then fail to reflect the system under test.
2. **Why is a representative environment not necessarily safe?** A production-like staging server might still use real webhooks or secrets, have production network access, and hold sensitive data; active scanning could cause unintended impact.
3. **Why does Semgrep not require a DAST environment?** Semgrep analyzes code and rules at a commit; ZAP requires a running application along with appropriate HTTP, session, and state conditions.
4. **If ZAP baseline reports no alerts, does it guarantee there is no SQL injection or BOLA?** No; it depends on discovery scope, observability, check types, and business context.
5. **How do you confirm a `403` test isn’t just due to a wrong ID?** First have the rightful owner successfully read the same synthetic resource, then test with an unauthorized subject for comparison.

## 11. Checklist Before Approving a Security Testing Environment

- [ ] Objectives, commit, version, and **endpoint scope** are defined with an accountable owner.
- [ ] Dedicated **network, permissions, accounts, and secrets** are in place, with no unauthorized route to production.
- [ ] Data consists of **synthetic fixtures** with owners, tenants, roles, and business states needed for testing.
- [ ] Authentication, authorization, schema, feature flags, proxy/TLS, and headers **preserve the security semantics being evaluated**.
- [ ] All external dependencies are mocked/sandboxed or destination-restricted per approved policy.
- [ ] Scanners and applications have restricted egress; no host sockets/volumes/secrets mounted beyond necessity.
- [ ] **Readiness** and positive/negative control checks pass before active scanning.
- [ ] Scope, schedule, resource limits, and stop mechanisms are in place for active tests.
- [ ] Semgrep, CodeQL, ZAP, API tests, and fixtures are bound to the same build under verification.
- [ ] Scan results are stored with metadata, sensitive fields redacted, and coverage gaps noted.
- [ ] Processes exist for triaging false positives, verifying vulnerabilities, and running regression tests.
- [ ] Automatic cleanup runs on both pass and fail, with detection for orphaned resources.

**Key takeaway:** a good security testing environment must answer two questions simultaneously: **“Can we contain the impact of tests within authorized boundaries?”** and **“Do the test conditions represent the system we need to protect?”** SAST catches code issues directly in CI; DAST and API tests require a running application with proper data, identities, and policies. Only when both criteria are met do Semgrep, CodeQL, and ZAP outputs serve as reliable evidence for security and release decisions.
