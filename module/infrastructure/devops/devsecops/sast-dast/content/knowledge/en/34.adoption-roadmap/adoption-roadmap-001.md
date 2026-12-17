# Assessing the Current State of Source Code, Applications, Pipelines, and Workforce

## 1. Why Assess Before Deploying SAST and DAST?

An organization looking to introduce **SAST** and **DAST** into its development process often starts by asking: should we install **Semgrep, CodeQL, or OWASP ZAP**? That question is not enough. Without knowing where the source code lives, which applications are running, which APIs hold sensitive data, which pipelines actually release software, who owns each service, and how much capacity the team has to handle findings, buying or enabling scanners can generate massive alert volume without reducing risk.

**Current-state assessment** helps an organization understand accurately:

- **Source code:** which repositories, languages, frameworks, build systems, dependencies, and development branches need protection.
- **Applications:** which web apps, APIs, services, runtime environments, authentication flows, tenants, and business operations exist.
- **Pipelines:** how code is reviewed, built, tested, and deployed; where SAST/DAST can be integrated; and where artifacts, reports, and approvals are stored.
- **Workforce and process:** who owns code/apps/platforms, who triages findings, who has authority to approve risk, and who handles incidents.
- **Measurement capability:** what the organization currently knows about coverage, false positives, confirmation time, remediation time, and backlog status.

The lesson **"Assessing the Current State of Source Code, Applications, Pipelines, and Workforce"** belongs to the **Adoption Roadmap** chapter of the **DEVSECOPS_SAST_DAST** module. The module focuses on distinguishing **SAST** from **DAST**, verifying results, and integrating **Semgrep, CodeQL, and OWASP ZAP** into **CI/CD** and real-world operations. Therefore, the assessment results must help the organization select a **feasible pilot scope**, define **safety conditions**, and establish a scaling plan with clear ownership.

**Principle:** Assess to make evidence-based decisions, not to grade individuals or produce a shopping list of tools to buy.

## 2. Learning Outcomes

After this lesson, learners will be able to:

1. Define the assessment scope, stakeholders, assets, and evidence sources.
2. Build an inventory of repositories, languages, frameworks, builds, dependencies, and owners.
3. Build an inventory of applications, APIs, origins, runtime environments, authentication, data sensitivity, and external integrations.
4. Analyze current CI/CD: source control, pull requests, build/test, artifact registry, deployment, and release gates.
5. Evaluate existing SAST/DAST tools, configurations, coverage, results, limitations, and operational costs.
6. Assess team capabilities: secure coding, code review, triage, remediation, test automation, and incident response.
7. Collect baseline metrics with clear denominators, avoiding raw alert counts.
8. Build a maturity/gap assessment with evidence, confidence, and owners.
9. Prioritize pilots based on business risk, readiness, and side-effect controllability.
10. Propose a phased roadmap with milestones, RACI, KPIs, and expansion criteria.
11. Design quality gates that do not fail open when a scanner errors, lacks coverage, or has invalid authentication.
12. Present assessment findings as a living dossier that can be updated after each cycle.

## 3. Assessment Scope: Products, Organization, and Release Lifecycle

An assessment is not limited to source repositories. The minimum scope includes:

| Domain | What Needs to Be Known | Decision Question |
|---|---|---|
| **Source code** | Repositories, languages, frameworks, owners, branches | Can SAST analyze the source/build accurately? |
| **Dependencies** | Package managers, lockfiles, SBOM, private registries | Is there supply-chain and version provenance? |
| **Applications** | Web apps, APIs, services, mobile/backend surfaces | Which DAST targets and routes are critical? |
| **Architecture** | Ingress, service-to-service, queues, databases, identity | Where are data flows and trust boundaries? |
| **Environments** | Local, dev, test, staging, pre-prod, production | Is there a safe and representative DAST environment? |
| **CI/CD** | PR, build, test, artifact, deploy, approvals | Where are suitable integration/gate points? |
| **Security process** | Threat modeling, findings, risk acceptance, incident | Who confirms and owns remediation? |
| **People** | Developers, AppSec, QA, platform, SRE, product | What are the current skills and available capacity? |
| **Governance** | Policies, compliance, data retention, vendors | Who holds approval authority and obligations? |
| **Metrics** | Coverage, scan health, time-to-triage/fix, backlog | How do we know the program is improving? |

**Do not automatically scan every asset just because it appears in an inventory.** An inventory helps identify owners and permission boundaries; every DAST activity still requires **authorization, target identity, and side-effect review**.

## 4. Evidence-Based Assessment Principles

Every key finding needs **evidence, timestamp, source, owner, and confidence level**:

| Evidence Level | Example | How to Use |
|---|---|---|
| **Verified** | Repository inventory export; pipeline run; deployed image digest; route list from OpenAPI and runtime | Can be used for decisions within the verified scope |
| **Corroborated** | Owner interview + CI config + consistent sample run | Can be used with clearly stated limitations |
| **Self-reported** | Team states "every repo is scanned" without reports/manifests | Requires sample verification |
| **Assumed/unknown** | Unknown whether staging uses a real mail provider | Do not treat as safe; record as a gap |

An assessment entry should contain: **ID, domain, observation, evidence reference, observed_at, confidence, owner, impact, next action**. Do not store raw secrets, access tokens, customer data, or broad source snippets just for the sake of "completeness."

### 4.1. Avoid Confusing Configuration with Actual Results

- Having a workflow file **does not prove the pipeline ran successfully**.
- Having a scanner license **does not prove repositories have coverage**.
- Having a ZAP report **does not prove authenticated routes were reached**.
- Having a staging URL **does not prove backend integrations are isolated from production**.
- Having training attendance **does not prove developers know how to resolve a finding**.
- Having a ticket in Closed status **does not prove the fix was verified on the running artifact**.

## 5. Organizing the Assessment: Stakeholders and Decision Rights

| Role | Responsibility in the Assessment | Evidence Typically Provided |
|---|---|---|
| **Sponsor / Engineering leader** | Goals, scope, budget, priorities | Strategy, product/service priorities |
| **AppSec / Security champion** | Security requirements, rules, triage, risk model | Policies, threat models, finding workflow |
| **Repository owner / Tech lead** | Source inventory, build, code ownership, fix capacity | Repos, manifests, PR history |
| **Application/API owner** | Routes, actors, data, dependencies, side effects | OpenAPI, architecture, runbooks |
| **Platform/CI owner** | Runners, pipelines, secrets, artifact provenance | Workflow config, runner metrics, logs |
| **QA / Test automation** | Test fixtures, regression coverage, environment resets | Test suites, synthetic datasets |
| **SRE / Operations** | Runtime health, deployment, monitoring, incident response | Observability, release and recovery records |
| **Data/privacy owner** | Classification, retention, access, PII controls | Data catalog, privacy policies |
| **Procurement/vendor manager** | Contracts, support, licensing, data processing | Vendor terms and cost models |

**Do not assume AppSec owns every finding.** Development teams usually own remediation in code; platform owns pipelines/runners; SRE owns deployment/runtime; AppSec guides triage and policy. It must be clear **who decides risk acceptance** and what the review period is.

## 6. Assessing Along the Value Chain from Commit to Runtime

```mermaid
flowchart LR
    A["Developer / source change"] --> B["Repository + PR review"]
    B --> C["Build + tests + SAST"]
    C --> D["Artifact registry + provenance"]
    D --> E["Deploy isolated test environment"]
    E --> F["DAST / API security tests"]
    F --> G["Findings triage + remediation"]
    G --> H["Release approval + production"]
    H --> I["Runtime monitoring + feedback"]
    I --> A
```

At each step, ask **what inputs exist, what evidence is produced, who owns it, and how failures are handled**. For example, if SAST runs on PRs without recording the source SHA in the report, reconciliation becomes difficult; if DAST runs on staging without knowing the image digest, it is hard to prove which release a finding belongs to.

## 7. Defining Organizational and Product Scope Before Collecting Inventory

Before asking teams to submit data, align on:

1. Which **business units / product groups** are included in this assessment cycle?
2. Which **critical** services handle identity, payment, health, financial, or sensitive data?
3. Which repositories belong to products, tooling, infrastructure-as-code, or shared libraries?
4. Which assets are managed by vendors/third parties, and what are the testing permissions?
5. Are there environments approved for **passive DAST, authenticated testing, or active testing**?
6. Which systems are **strictly off-limits** during the assessment phase?
7. Does the observation window cover a full release, incident, and maintenance cycle?
8. Who approves access, evidence retention, and conclusions?

**Explicitly document exclusions** so no one interprets an "assessment module" as permission to scan every domain, account, or vendor. For any out-of-scope asset, record **external/third-party—owner and authorization required**, and do not add it to any automated target list.

## 8. Data Sources to Assess

| Source | Information Collected | Verification Method |
|---|---|---|
| Git provider | Repositories, branches, owners, activity | Read-only export/API |
| Build systems | Languages, build jobs, dependencies | Sample successful/failed runs |
| Artifact registry | Image/package versions, digests | Trace artifact back to commit |
| CI/CD config | SAST/DAST steps, secrets, gates | Review workflow definitions |
| API catalog | OpenAPI, GraphQL schemas, route owners | Compare against runtime routes |
| Service catalog | Service dependencies, criticality, owners | Architecture review |
| Runtime platform | Deployments, ingress, environments | Verify live identity and config |
| Identity platform | Auth methods, roles, service accounts | Access model review |
| Ticketing/security platform | Findings, dispositions, aging | Sample case lifecycle |
| Observability | Errors, latency, queue, egress logs | Verify data coverage and retention |
| HR/training or team records | Role and skill coverage | Use aggregate/approved data |
| Vendor records | Licenses, terms, support, data processing | Procurement/legal review |

Prioritize **automated/read-only exports** to reduce manual work, but check data freshness, missing repos, pagination, archived projects, and permission boundaries. A stale export cannot represent the current inventory.

## 9. Repository Inventory: Where Does the Source Code Live?

At minimum, record:

| Field | Example | Why It Is Needed |
|---|---|---|
| Repository ID/URL | `orders-service` | Source identification |
| Product/service | `orders-api` | Links to runtime asset |
| Owner/team | `commerce-platform` | Team handling findings |
| Criticality | Critical/High/Medium/Low per policy | Prioritization |
| Primary languages | Java, TypeScript | Analyzer selection |
| Framework/build | Spring Boot, Gradle | Required for build context |
| Default branches | `main`, release branches | Coverage definition |
| Activity | Most recent commit/PR | Detect stale repos |
| Repository type | App, library, IaC, tool | Rule scope selection |
| Visibility | Private/internal/public | Access and data risk |
| Security config | Semgrep/CodeQL config | Baseline assessment |
| Last successful scan | Timestamp + run ID | Actual coverage assessment |
| Exclusions | Paths/rules with rationale | False-negative assessment |
| Artifact link | Image/package digest | Links source to runtime |

### 9.1. Commonly Missed Cases

- **Archived repositories** may still have packages/containers actively deployed or used by consumers.
- **Forks/templates** may contain secrets or unmaintained source code.
- **Monorepos** contain multiple products and different owners; one scan pass does not mean every module is covered.
- **Generated code/vendor directories** may be legitimately excluded, but this must be documented explicitly.
- **Infrastructure-as-code, build scripts, and deployment manifests** also affect security posture.
- **Private submodules** or package sources may be inaccessible to the scanner/build runner.
- **Inactive repositories** may still supply deployed libraries; do not automatically exclude them from scope.

## 10. Classifying Languages, Frameworks, and Build Context

SAST depends on its ability to parse/analyze code and how the project builds. Record in detail:

| Group | Assessment Information | Implications for Deployment |
|---|---|---|
| Java/Spring | Gradle/Maven, modules, bytecode, Spring security | CodeQL database build, Semgrep rules, framework models |
| JavaScript/TypeScript | npm/pnpm/yarn, monorepo, frontend/backend | Paths, generated bundles, framework-aware rules |
| Python | Poetry/pip, runtime, frameworks | Dependency/build context, source paths |
| .NET | SDK, solutions, build configuration | Build-based analysis and runner setup |
| Go | Modules, generated code, build tags | Package/module coverage |
| C/C++ | Build system, compilation database | Extraction/configuration complexity |
| IaC | Terraform, Kubernetes, Helm | Policy/config scanning separate from app code |
| Shell/CI | Scripts, workflow definitions | Secret and command-injection review |

**Do not record "Java covered" just because a Java repository has a report.** You need to know **which modules, which sources, which generated files, which queries/rulesets ran, and whether there were build/extraction errors**. For CodeQL, database extraction/query completion is part of the evidence; for Semgrep, you need to know skipped files, parse errors, and rule selection.

## 11. Dependency and Supply-Chain Context

A SAST assessment does not replace a dependency inventory:

- Package managers, manifests, and lockfiles.
- Internal/private registries and mirror configurations.
- Direct/transitive dependencies and version pinning.
- Build plugins, code generators, base images, and runtime libraries.
- SBOM/provenance, artifact signing, and release process if present.
- Dependency update ownership, patch cadence, and exception policy.

**Semgrep/CodeQL** can help analyze source patterns/dataflow; dependency/SCA and container/IaC scanning have their own scope. Do not call a single SAST tool a complete AppSec program. Identify **which controls already exist, which are missing, and in which pipelines they reside**.

## 12. Linking Repositories to Running Applications

A common gap is knowing the repositories without knowing where they are deployed. Build a mapping:

```mermaid
flowchart TD
    R["Repository + commit SHA"] --> B["Build job"]
    B --> A["Artifact digest"]
    A --> D1["Development deployment"]
    A --> D2["Staging deployment"]
    A --> D3["Production deployment"]
    D2 --> T["DAST run + target identity"]
    R --> S["SAST run + ruleset/query pack"]
    S --> F["Findings"]
    T --> F
    F --> O["Owner + remediation ticket"]
```

If you cannot trace **commit → build → digest → deployment → DAST run**, findings may be attributed to the wrong version. The assessment should uncover manual steps/mutable tags like `latest`, rebuilds from different sources, config drift, and deployments without provenance.

## 13. Application Inventory: Which Systems Actually Exist?

For each application/service, record:

- **Service ID, name, product, owner, criticality**.
- **Business purpose**, user populations, internal/external exposure.
- **Origins, hostnames, ports, environments**, ingress/gateway.
- **Runtime artifact/image digest, source SHA, config revision**.
- **APIs, routes, methods, protocols**, OpenAPI/GraphQL/async interfaces.
- **Authentication and authorization**: anonymous, user, admin, service-to-service, tenant.
- **Data classification**: public, internal, confidential, regulated/PII per policy.
- **Downstream dependencies**: DB, cache, queue, mail, payment, webhook, identity.
- **Side effects**: create/update/delete, notifications, exports, external calls.
- **Monitoring/incident owner**, backup/recovery, and test environment readiness.

### 13.1. A URL Is Not an Application Inventory

An SPA application might have a single hostname but hundreds of API operations, multiple roles, GraphQL mutations, WebSockets, and background jobs. An API gateway may route to dozens of microservices. A DAST inventory must capture **origin + route/operation + method + actor + environment**, not just hostnames.

## 14. API and Attack-Surface Inventory

For each API group, assess:

| Field | Content |
|---|---|
| **API identity** | Service, base path, version, owner |
| **Exposure** | Public, partner, internal, admin-only |
| **Protocol** | REST, GraphQL, SOAP, gRPC, WebSocket |
| **Specification** | OpenAPI/schema, version, last updated |
| **Operations** | Path, method, operation ID, query/mutation |
| **Actors** | Anonymous, user, tenant admin, service account |
| **Authorization** | Role, object ownership, field-level, tenant boundaries |
| **Data** | Public/internal/PII/payment or other classification |
| **Side effects** | DB writes, events, emails, payments, callbacks |
| **Rate and limits** | Quotas, throttles, lockout, and retry behavior |
| **Test readiness** | Synthetic fixtures, credentials, reset, audit logs |
| **Out-of-scope** | Vendor endpoints, destructive operations, sensitive routes |

OpenAPI is a good starting point, but it can be **outdated or missing internal routes**. Reconcile the schema against gateway configs, runtime route catalogs, code annotations, and owner interviews. Every mismatch needs an owner and a decision: update the schema, add the route, or confirm the endpoint is retired.

## 15. Data Flow and Trust Boundaries

Assess a few critical data flows rather than trying to diagram every detail at once:

```mermaid
flowchart LR
    U["Browser / mobile / partner"] --> G["API gateway / WAF"]
    G --> A["Application service"]
    A --> DB["Database"]
    A --> Q["Queue / event bus"]
    Q --> W["Background workers"]
    W --> P["Payment / mail / webhook provider"]
    A --> I["Identity provider"]
    A --> O["Object storage"]
    A --> L["Logs / telemetry"]
```

Mark **trust boundaries**—where data enters the system from users/partners, where services switch identities, where queues transfer context, and where data leaves the organization. These paths help:

- Identify data sources and sinks for SAST/CodeQL.
- Select routes/actors requiring authenticated DAST.
- Spot integrations needing mocks or egress controls.
- Evaluate secrets, PII, token propagation, and log redaction.
- Identify the owner for each boundary and remediation.

## 16. Authentication and Authorization Readiness

An authenticated DAST scan is only useful if the test identity is representative and verifiable:

| Item | Assessment Question | Evidence |
|---|---|---|
| Login flow | Form, OAuth/OIDC, SAML, MFA, client certificate? | Auth design/approved test flow |
| Session | Cookie, bearer token, refresh, expiry, rotation? | Redacted session behavior |
| Roles | User, support, admin, service identity? | Role matrix |
| Tenants | Is there isolation by tenant/organization? | Synthetic tenant fixtures |
| Object authorization | Where are ownership/relationship checks enforced? | API authorization tests |
| CSRF | Do cookie-based state changes have protection? | Security config/tests |
| Logout/expiry | Do token invalidation and session expiry work? | Test evidence |
| Test credentials | Who provisions, scopes, expires, rotates, revokes? | Secret manager record |
| Lockout/rate limit | Will login scanning lock out test users? | Auth telemetry and limits |
| SSO/third party | Are out-of-scope hosts involved in login flows? | Identity owner approval |

**Do not use production admin accounts as default scan identities.** Prefer **least-privilege synthetic accounts**, approved permissions, dedicated tenants, and revocability. If no safe test identity exists, authenticated DAST readiness is a **gap**, not a reason to use real credentials.

## 17. Sensitive Data and Privacy Constraints

Classify data according to organizational policy, at minimum reviewing:

- PII and account information.
- Credentials, session cookies, API keys, signing keys.
- Financial/payment data.
- Health/regulated data if applicable.
- Source snippets, stack traces, and internal hostnames.
- Request/response bodies that may contain customer payloads.
- Test exports, screenshots, SARIF, ZAP/Burp projects, and CI artifacts.

For each category, define **data minimization, redaction, access, retention, encryption, residency, and deletion**. A scanner report can inadvertently contain raw secrets or PII. The assessment must identify where reports are stored, who can read them, and whether they get posted into pull requests or public logs.

## 18. Side-Effect Inventory and DAST Safety Readiness

DAST target readiness requires assessing not just routes, but also **downstream impact**:

| Item | Question | Signs of Unreadiness |
|---|---|---|
| Database | Dedicated test schema/tenant? Snapshot/reset available? | Shared production DB |
| Queue/event bus | Dedicated staging topic/consumer? | Worker sharing production topic |
| Email/SMS | Sink/mock or real provider? | Production API key mounted |
| Payment | Sandbox credentials, test account, spend cap? | Real payment credentials |
| Webhook | Owned test receiver, egress allowlist? | Arbitrary URL callbacks |
| Object storage | Dedicated test bucket, lifecycle/cleanup? | Shared customer bucket |
| Identity | Synthetic actors, lockout monitoring? | Unrestricted admin credentials |
| Rate limits | Request budget, RPS/in-flight controls? | No throttling/monitoring |
| Recovery | Owner and rollback/reset procedure? | Unknown how to restore data |
| Observability | Audit, trace, egress logs, sentinels? | Unable to verify side effects |

**Do not label a staging environment as "safe for active DAST" without verifying these points.** An environment may be sufficient for passive observation but not for broad spidering or active scanning; readiness should be tied to **specific activity types**.

## 19. Environment Tiering and Permitted Testing Types

| Environment | SAST | DAST passive/manual | Authenticated API tests | Active DAST |
|---|---|---|---|---|
| Developer local | Yes, per code policy | Yes on local app | Yes with synthetic data | Only in controlled labs |
| Shared development | Yes | Per scope/owner | With dedicated test identities | Not by default |
| Isolated test | Yes | Yes after preflight | Yes with fixtures/reset | Possible after approval |
| Staging/pre-prod | Yes | Yes within change window | Yes with least privilege | Per risk approval/guardrails |
| Production | Source/build SAST still applies | Only when approved | Only approved tests | Not by default; usually strictly restricted |

This table is a **reference framework**, not a substitute for organizational policy or asset-owner agreements. Production DAST requires a separate evaluation of traffic, data, rates, business hours, monitoring, and emergency stop controls; authorization cannot be inferred merely from having access to a URL.

## 20. Assessing CI/CD: Commit, Build, Test, and Deploy

For each pipeline family, record:

- Source provider, branch/PR rules, and required reviews.
- Build commands, language versions, dependency resolution, and test stages.
- Runner type, network access, CPU/RAM, concurrency, and queue behavior.
- Secrets injection, permissions, token scopes, and fork PR behavior.
- Artifact creation, signing, digest, provenance, and registry.
- Deploy mechanisms, approvals, rollback, and environment promotion.
- Existing security checks, scan schedules, and report destinations.
- Gate behavior when a tool times out, a report is missing, or findings appear.
- Exception process, owners, expiry, and audit trail.

### 20.1. Finding SAST Integration Points

Common points include:

| Point | Benefit | What to Assess |
|---|---|---|
| Developer IDE/local | Early feedback | Developer workflow and rule noise |
| Pre-commit | Catches simple bugs before commit | Latency and bypass behavior |
| Pull request | Review before merge | Incremental/full scan semantics |
| Main branch | Broad coverage, baseline | Schedule, runner capacity |
| Release build | Verifies artifact about to ship | Source/artifact provenance |

**Do not choose PR scans alone.** Full scheduled scans can uncover issues in paths/modules untouched by a PR; release checks confirm the exact source/artifact. Avoid excessive redundant runs without clear objectives.

## 21. Finding DAST Integration Points

DAST requires a **running application**, so assess:

1. Is there automated deployment to an ephemeral/isolated test environment?
2. Can **image digest/config revision** be pinned to know the exact scanned version?
3. Are test data/tenants created and reset automatically?
4. Are test credentials available for anonymous/user/admin roles with secret rotation?
5. Are API specs/route inventories sufficiently up to date?
6. Can HTTP requests, target health, DB writes, queue events, and egress be monitored?
7. Are test windows, rate/concurrency limits, and stop conditions defined?
8. Is there a cleanup and incident escalation procedure?

If no safe environment exists yet, start with **API regression tests on local/isolated fixtures** and tightly scoped passive/manual DAST. Do not force active scanners into shared staging just to meet a KPI.

## 22. CI/CD Capability Matrix

A capability table for each pipeline helps surface operational gaps:

| Capability | Absent | Partial | Established |
|---|---|---|---|
| Repository inventory | No owner map | Partial across teams | ID/owner/criticality with refresh |
| SAST | Manual/none | Some repos/rules | Required scope, reports, triage |
| DAST | Ad hoc runs | Some staging targets | Approved targets, identities, health checks |
| Artifact provenance | Mutable tags | SHA in some steps | Commit→build→digest→deploy trace |
| Secrets | Hardcoded/manual | Some secret stores | Least privilege, rotation, audit |
| Findings workflow | Email/spreadsheets | Unstandardized ticketing | Dedup, owners, SLA/risk, verify |
| Quality gates | None | Blocks only some findings | Fail closed, exception audit |
| Telemetry | Not tracked | Fragmented logs | Metrics/traces/egress/scan health |
| Recovery | Manual/unclear | Partial runbooks | Tested reset/rollback and incident path |

The "Established" level must be backed by **sample evidence and actual operations**, not merely declarative configurations.

## 23. Assessing Semgrep: From Installation to Actionable Results

For Semgrep, check:

- Repository and language coverage.
- Ruleset: built-in, organization rules, custom rules, version/revision.
- Config mode and how rules are selected per repo.
- Paths/includes/excludes, generated code, and test code policy.
- Parse errors, skipped files, timeouts, and scan exit behavior.
- PR comments/SARIF/JSON integration and report retention.
- Whether baselines/ignores/suppressions have owners, rationale, and expiry.
- Whether findings link source SHA, rule ID, file/line, and ticket.
- Whether developers can validate source-to-sink paths and write regression tests.

**Metrics should not stop at "Semgrep installed."** Sample a repository, inspect files/rules evaluated, report health, duplicate findings, false-positive dispositions, and handling time.

## 24. Assessing CodeQL: Build/Extraction and Query Coverage

For CodeQL, check:

- Supported languages and repositories under the current setup.
- Build mode, build scripts, dependency access, and runner requirements.
- Database extraction success, missing modules, and generated code.
- Query suites, query pack versions, and customization.
- Query timeouts, resource use, and incomplete analysis.
- SARIF upload/processing status, alert state, and source revision.
- Private repositories, forks, monorepos, and branch coverage.
- Whether personnel can read dataflow/path explanations and validate source/sink.

**A CodeQL run completing with a report does not mean every query/module was analyzed successfully.** Record database extraction, query evaluation, report publication, and alert ingestion separately.

## 25. Assessing OWASP ZAP: Runtime, Context, and Scan Safety

For ZAP, check:

- Version, add-ons, rules, and scan policies.
- Target origins, contexts, include/exclude patterns, and redirect behavior.
- Where passive, spider, AJAX spider, active scan, and API import are used.
- Authentication/session management, test users, roles, token refresh/expiry.
- Route/method coverage and authenticated positive controls.
- Passive queue completion, timeouts, alerts, and report export.
- Rate limits, concurrency, maximum URLs/runtime, and stop conditions.
- Data mutations, queues, mail/payment/webhook adapters, and network egress.
- Raw HTTP evidence redaction, report storage, and access control.

**ZAP being able to run does not mean the target is safe to crawl/active scan.** Assess readiness by **mode**, route set, and side effects. A staging environment might only be ready for passive checks on safe-read routes.

## 26. Tool Overlap and Gaps No Tool Solves Alone

| Need | SAST | DAST | Additional Need |
|---|---|---|---|
| Source-to-sink path | Semgrep/CodeQL suited | Cannot see source path directly | Code review, dataflow models |
| Runtime header/cookie | May find config/source | ZAP observes response | Browser/API tests |
| Authentication/authorization | Can review guards | Needs actor/route requests | Role/tenant matrix, manual review |
| Business workflow abuse | Source analysis assists | DAST/API tests with fixtures | Threat modeling/business logic tests |
| External egress | May find HTTP client/config | ZAP misses backend calls | Network policy, egress telemetry |
| Dependency vulnerabilities | Some capability depending on tool/config | Insufficient to assess packages | SCA/SBOM/container scanning |
| Cloud/IaC misconfiguration | Some rules can assist | Limited runtime view | IaC/cloud posture controls |
| Production incident | Not a scanner function | Not a scanner function | Monitoring, IR, audit |

The assessment must record **tool capability gaps** so no one expects a single scanner to solve every class of risk. SAST, DAST, SCA, IaC, secrets, container scanning, threat modeling, and incident response complement one another.

## 27. Assessing Finding Lifecycle and Remediation Capacity

Follow several representative findings to trace:

1. Where is the alert created and which source/target version is it tied to?
2. Who triages? Are there a risk model and evidence criteria?
3. How are duplicates/fingerprints handled?
4. Do false positives require rationale, reviewer, and expiry?
5. Does risk acceptance have an owner, scope, expiry, and compensating controls?
6. Does the ticket have a team/individual owner, deadline, and escalation?
7. Does the fix include a regression test and security retest?
8. Is deployment verified on the exact artifact?
9. Are reopened findings tracked, or do they create new tickets and reset the clock?
10. Do metrics show open cases, backlog age, and scan completeness?

**Do not use a single MTTR number to assess maturity.** Separate signal→ingest, ingest→triage, confirm→fix, fix→verified deployment, and expose open/unclosed cases.

## 28. Assessing Workforce: Who Can Use and Act on Results?

Evaluate capabilities by **actual roles and tasks**, not just job titles:

| Group | Required Capabilities | Appropriate Evidence |
|---|---|---|
| Developer | Secure coding, reading findings, fixing root causes, writing regression tests | PR samples, fix reviews |
| Tech lead | Threat modeling, design review, risk trade-offs | Design decisions, review records |
| AppSec | Rule tuning, source-to-sink validation, triage, risk model | Finding dispositions, custom rules |
| QA/security testing | API tests, auth/session, fixtures, negative controls | Test suites, coverage matrix |
| Platform/CI | Runner hardening, secret scope, artifact provenance, gate reliability | Workflow reviews, pipeline evidence |
| SRE/Operations | Monitoring, stop conditions, incident response, recovery | Runbooks, drills |
| Product owner | Business impact, release prioritization, risk acceptance | Risk decisions, exception records |
| Management | Sponsorship, staffing, metrics governance | Roadmap decisions, capacity commitments |

### 28.1. SAST Skills

Assess whether the team can:

- Read rule IDs, source locations, and dataflow/source-to-sink traces.
- Distinguish dangerous patterns from exploitability/reachability in context.
- Locate validation, sanitization, authorization guards, and trust boundaries.
- Recognize generated code, framework behaviors, and false positives.
- Write regression tests to prove fixes and prevent recurrence.
- Review suppressions/exclusions with rationale, owner, and expiry.

### 28.2. DAST Skills

Assess whether the team can:

- Define target, scope, methods, actors, and test windows.
- Use proxy/HTTP history to inspect requests/responses.
- Verify the session is valid and represents the right actor.
- Design positive/negative authorization controls.
- Recognize crawler/active scan side effects and external egress.
- Triage risk/confidence/evidence and distinguish incomplete scans.
- Stop scans, preserve evidence, handle incidents, and clean up fixtures.

**If no one has the skills to supervise active DAST, do not expand active scanning yet.** Invest in training, supervised guidance, and start with safe passive/API regression tests.

## 29. Capacity and Throughput for Handling Findings

A program can generate more findings than remediation capacity allows. Assess:

- Number of developers/teams and percentage of time available for security work.
- AppSec capacity for triage, rule tuning, architecture review, and coaching.
- Average findings per repo/service and by severity/risk.
- Percentage of findings with owners, triage wait time, and backlog aging.
- Ability to fix frameworks/shared libraries to resolve root causes at scale.
- Release cadence, change freezes, and wait times for production deployment.
- QA capacity for security regression and test data reset.
- On-call/incident capacity during scan windows.

### 29.1. Calculating Capacity by Workload Rather Than Simple Headcount

For example, suppose a month produces 400 alert occurrences, which correlate down to 120 logical cases; 30% require manual investigation averaging 25 minutes per case. That is an **illustrative estimate**, excluding remediation, false-positive tuning, retests, and incident work. Measure actual workload during the pilot before committing to organization-wide SLAs/coverage.

Do not turn every finding into a separate ticket if they share the same root cause; conversely, do not merge findings with different owners/remediations just to shrink numbers. **Deduplication logic and case ownership** directly affect required capacity.

## 30. Development Process and Security Culture

Interview teams and observe several PRs/releases to learn:

| Topic | Question |
|---|---|
| Security requirements | Where are security acceptance criteria documented? |
| Design review | When does threat modeling/architecture review occur? |
| Code review | Is there a checklist for input, authz, secrets, logging? |
| PR feedback | Where do developers see scanner results and who helps resolve them? |
| Risk decisions | Who holds risk acceptance authority and for how long? |
| Learning loop | Are findings/incidents turned into rules/tests/training? |
| Release pressure | Is there a process for blocking security findings near deadlines? |
| Blameless improvement | Are metrics used to improve workflows or to evaluate individuals? |

**Maturity is not just tool adoption.** If findings are closed to hit quotas, developers do not understand the evidence, or the security team lacks authority to support owners, the pipeline may have many scanners but low effectiveness.

## 31. Assessing Governance, Policy, and Risk Acceptance

Check whether documentation and approvers exist for:

- Secure development policy and minimum security requirements.
- SAST/DAST scope, frequency, rule/query packs, and version management.
- Severity/risk classification, triage deadlines, and escalation.
- False-positive dispositions and suppressions.
- Risk acceptance, compensating controls, expiry, and re-review.
- DAST authorization, target allowlists, and active scan approval.
- Secrets, scanner tokens, test identities, and report retention.
- Incident response when a scanner causes mutations or external egress.
- Vendor/third-party assessment, licensing, and data processing terms.
- Quality gate exceptions and audit trails.

**Policy must distinguish "scan required" from "scan permitted."** An application may require DAST, yet the target is not currently safe for active scanning; in that case, an environment preparation plan and an appropriate interim test type are needed.

## 32. Baseline Metrics: What Data Should Be Collected Before the Pilot?

A practical baseline:

| Group | Metric | Denominator / Definition |
|---|---|---|
| Inventory | Repositories mapped to owner | Total repos in source provider within scope |
| Inventory | Applications mapped to runtime | Total applications/services within scope |
| SAST coverage | Required repos/modules scanned successfully | Total required repos/modules |
| SAST health | Incomplete/failed scans | Total required scan runs |
| DAST coverage | Required route×actor×method assertions verified | Total assertions in approved inventory |
| DAST health | Runs completed with target identity/queue complete | Total required runs |
| Findings | Unique confirmed findings by risk | Logical cases after correlation |
| Quality | False-positive disposition rate | Adjudicated unique alerts |
| Workflow | Time to triage / confirm / fix / verify | Event definitions and cohorts |
| Backlog | Open cases by age and risk | Open cases at snapshot |
| Operations | Unexpected mutations/egress during DAST | Runs with sufficient telemetry |
| Adoption | Teams using workflow with owner support | Teams within pilot/rollout scope |

**Do not treat a drop in finding counts as evidence of better security** if scan coverage, rulesets, route inventory, or authentication coverage also dropped. Keep denominators and scan health alongside quality metrics.

## 33. Maturity Assessment: A 5-Level Reference Model

A simple model for discussion:

| Level | Name | Indicators |
|---:|---|---|
| **1** | Ad hoc | Manual scans, no inventory, fragmented findings |
| **2** | Repeatable | Basic tools/configs, some repos/pipelines, inconsistent ticketing |
| **3** | Integrated | SAST in PR/build, scoped DAST in test env, clear owners/gates/metrics |
| **4** | Managed | Measured coverage, managed rules/auth/fixtures, audited exceptions and operations |
| **5** | Optimized | Feedback loops, risk-based automation, root-cause trends, continuous improvement |

Maturity should be assessed **by domain**, rather than assigning one label to the entire organization. For example, SAST might be at level 3 while DAST is at level 1 due to the lack of an authenticated staging environment; workforce triage might be at level 2 even though pipeline tools are integrated.

### 33.1. Do Not Use Maturity Levels as Compliance Certification

This is an **illustrative internal governance model**, not a certification standard, audit framework, or universal scale. If the organization must comply with a specific standard, map controls/evidence to recognized requirements and have them evaluated by an authorized assessor.

## 34. Scoring: Evaluating Each Control with Evidence

Each control can be scored on a scale:

| Score | Interpretation |
|---:|---|
| **0** | Absent or unknown |
| **1** | Performed manually / inconsistently |
| **2** | Process/config exists for part of the scope |
| **3** | Repeatable application with owner and evidence |
| **4** | Measured effectiveness, managed exceptions |
| **5** | Feedback loop and data-driven improvement |

Every score must include an **evidence reference, confidence, and scope**. If no evidence exists, record **unknown/0 per internal rubric**—do not inflate scores based on promises. **N/A** may be used if a control genuinely does not apply, accompanied by rationale and an approver.

### 34.1. Do Not Let Averages Hide a Critical Control

A service with a high average score but lacking network egress isolation for active DAST may still be **ineligible for active scanning**. Therefore, **hard blockers** are needed alongside maturity scores. Do not use an arithmetic average to compensate for an unmet mandatory control.

## 35. Example Assessment Matrix

All scores below are **hypothetical for a fictional organization**, used to illustrate how results are recorded:

| Domain | Hypothetical Score | Evidence | Gap / Next Action |
|---|---:|---|---|
| Repo inventory | 3/5 | Git export + owner map | Add archived/shared repos |
| Java SAST | 2/5 | Some PR scans | Standardize modules and CodeQL extraction |
| JS SAST | 3/5 | Semgrep PR reports | Review generated files/exclusions |
| API inventory | 2/5 | Inconsistent OpenAPI | Reconcile runtime routes |
| DAST staging | 1/5 | Ad hoc ZAP runs | Isolate environment, auth identities |
| Side-effect isolation | 0/5 | Mailer uses unverified config | BLOCK active DAST until isolated |
| CI artifact provenance | 2/5 | Build IDs exist but tags mutable | Attach immutable digests |
| Finding triage | 2/5 | Tickets exist but owners missing | Standardize dispositions and ownership |
| Workforce | 2/5 | One security champion | Hands-on triage training |
| Metrics | 1/5 | Only counts alerts | Add coverage/time/backlog |

**Reasonable conclusion:** you can pilot SAST more broadly on authorized repos with owners; DAST should only run against local/isolated targets with test fixtures until side-effect isolation meets minimum requirements. Do not use a low DAST score as a reason to force scans on an unsafe staging environment.

## 36. Distinguishing Risk, Readiness, and Feasibility When Selecting a Pilot

A good pilot is not necessarily the service with the highest or lowest score. Consider three axes:

| Axis | Question | Example |
|---|---|---|
| **Business risk** | If a vulnerability exists, what is the impact/exposure? | Account/payment management API |
| **Readiness** | Are owner, build, environment, fixtures, and telemetry in place? | Team has isolated staging and test identities |
| **Feasibility** | Can it be completed within available time and resources? | One Java repo, one API with OpenAPI |

Prioritize **high risk where readiness can be established during the pilot**, or choose an architecturally representative service with a controllable blast radius. For unready critical systems, start with inventory, threat modeling, SAST, and environment preparation; do not force active DAST immediately.

### 36.1. Illustrative Pilot Selection Matrix

| Candidate | Risk | Readiness | Feasibility | Suggested Decision |
|---|---|---|---|---|
| Shared Java library | High reach via consumers | High | High | SAST pilot first |
| Orders API staging | High business impact | Medium | Medium | Passive/safe API DAST after isolation |
| Legacy admin portal | High exposure | Low | Low | Inventory + remediation prep |
| Internal docs app | Low/Medium | High | High | Use as workflow-learning pilot |

These are examples; actual decisions require owner approval and evidence. Do not prioritize solely because a tool supports the easiest language if the service has no business owner or deployment identity.

## 37. Gap Analysis: From Observation to Action

Every gap should be documented using this structure:

1. **Observation:** what was currently observed.
2. **Expected state:** requirement or target capability.
3. **Evidence:** source, timestamp, confidence.
4. **Risk/impact:** what happens if left unaddressed?
5. **Root cause:** process, people, technology, ownership, or governance.
6. **Action:** concrete change and deliverable.
7. **Owner:** one accountable owner and contributors.
8. **Priority/dependency:** priority level and prerequisites.
9. **Due/review date:** target milestone and re-evaluation date.
10. **Acceptance evidence:** evidence required to close the gap.

### 37.1. Example of a Strong vs. Weak Gap

**Weak:** "Need to improve DAST and raise awareness."

**Actionable:** "Orders API staging currently uses an unverified mailer adapter; egress telemetry and a dedicated test tenant are missing. Owner: Orders + Platform. Action: replace provider with a stub, isolate queue/topic, enforce deny-by-default egress, and add canary/side-effect sentinels. Only enable authenticated crawling after negative egress tests and a recovery drill have evidence."

## 38. Prioritizing the Assessment Backlog and Roadmap

Gaps can be categorized as:

- **P0 — Blocker:** unclear testing authorization, production secrets in staging, shared production data/queues, no stop/incident owner.
- **P1 — High:** missing repo/service owner, untraceable artifact identity, SAST not scanning critical modules, unverifiable auth coverage.
- **P2 — Medium:** unstandardized report/triage workflow, high false positives, metrics lacking denominators, missing training.
- **P3 — Improvement:** dashboards, rule customization, optimization automation, advanced DAST scenarios.

**Priority is not just vulnerability severity.** A platform gap can affect many services; an authorization gap can block the entire DAST program. Attach impact, scope, dependencies, and owners to sequence the work.

## 39. Defining a Measurable Target State

A reasonable target state for an SAST/DAST program includes:

| Domain | Target Capability |
|---|---|
| Inventory | Every repo/app/service in scope has an owner, criticality, and source of truth |
| SAST | Required repositories/modules scanned per policy, with health/provenance |
| DAST | Approved targets, identity/route/side effects covered by a test plan |
| CI/CD | Scan stages tied to PR/build/artifact/deploy and quality gates |
| Findings | Logical cases have evidence, owner, risk, disposition, and verification |
| Environments | Test data, auth identities, queues, and egress are isolated |
| People | Developers, AppSec, QA, platform have role-appropriate capabilities |
| Metrics | Coverage, scan health, backlog, time metrics, and reopen rate |
| Governance | Policies/versions/exceptions/approvals are audited |
| Improvement | Findings and incident lessons update rules/tests/training |

The target state must have **acceptance criteria**, not just "tool deployed." For example, "90% of in-scope repos scan successfully" is only meaningful when **scope/denominator and excluded repos** are defined, scan health is checked, and reports bind to source SHAs.

## 40. Phased Roadmap: Discover → Prepare → Pilot → Integrate → Scale

```mermaid
flowchart LR
    A["Discover: inventory + evidence"] --> B["Prepare: ownership + policies + environments"]
    B --> C["Pilot: bounded SAST/DAST"]
    C --> D["Integrate: CI/CD + triage + gates"]
    D --> E["Scale: coverage + metrics + feedback"]
    E --> F["Optimize: reduce noise + improve root causes"]
    F --> A
```

**There is no single 30/60/90-day schedule that fits every organization.** Duration depends on team count, repo count, release cadence, tool access, regulatory obligations, and environment readiness. Plan milestones by deliverables and exit criteria first, then estimate timelines.

## 41. Phase 1 — Discover: Building the Current-State Picture

**Goal:** produce a reliable enough inventory and baseline to decide the pilot scope.

**Activities:**

1. Collect repository/service inventory and owner mapping.
2. Classify languages/frameworks/builds/dependencies.
3. Map source → artifact → deployment.
4. Build application/API/actor/data/dependency inventories.
5. Interview AppSec, developers, QA, platform, SRE, and product owners.
6. Collect sample pipeline runs, scanner reports, tickets, and release records.
7. Assess DAST safety: synthetic data, queues, egress, credentials, telemetry.
8. Identify gaps, unknowns, and hard blockers.

**Deliverables:** owner-mapped inventory; architecture/data-flow views; baseline metrics; assessment matrix; gap backlog; pilot candidates.

**Exit criteria:** every candidate has an owner, criticality, source/runtime identity, and authorization status; unknowns have assigned owners. Do not start active DAST just to finish the Discover phase.

## 42. Phase 2 — Prepare: Standardizing Foundations and Safety Conditions

**Goal:** make the pilot executable, repeatable, and recoverable.

**Activities:**

- Finalize scope, owners, risk policy, target authorization, and data classification.
- Standardize runner access, secrets, tool versions, and rules/query packs.
- Create CI templates and access-controlled report storage.
- Provision isolated staging/local environments, synthetic tenants, and test identities.
- Isolate databases, queues, mail/payment/webhook adapters; enforce egress policies.
- Design finding workflow, severity/business risk mapping, exceptions, and audit.
- Prepare monitoring, stop conditions, incident contacts, and recovery drills.
- Deliver foundational training on reading SAST findings, HTTP history, auth/session, and triage.

**Deliverables:** approved scope; pipeline templates; environment readiness evidence; secret policy; finding workflow; training plan; incident/recovery runbooks.

**Exit criteria:** ability to run the **SAST pilot** on approved source scope; ability to run a **specific DAST mode** on an owner-confirmed target, with identity, coverage, egress, and stop controls passing requirements. If only passive/safe routes are ready, document this explicitly and do not enable active scanning yet.

## 43. Phase 3 — Pilot: Start Small but Representative

A pilot should validate the entire lifecycle rather than just proving a scanner executes:

1. Select **one or a few repositories** representative of the language/framework and with committed owners.
2. Select **one application/API** with isolated staging, routes/actors, and test fixtures.
3. Run baseline SAST using Semgrep/CodeQL appropriate to the codebase.
4. Verify report completeness, source SHA, parse/extraction, and rule/query coverage.
5. Triage a batch of findings: confirmed, false positive, duplicate, needs review.
6. Fix at least one meaningful finding and write a regression test.
7. Deploy the exact artifact to the test environment; record image digest/config revision.
8. Run narrow DAST: public routes, authenticated actor, and scoped API assertions.
9. Verify side-effect sentinels, egress, passive queue, health, and reports.
10. Measure workload, scan latency, triage/fix/verify times, and developer feedback.

### 43.1. Pilot Selection Criteria

| Criterion | Why It Is Needed |
|---|---|
| Owner with committed time | Findings are not abandoned |
| Representative language/framework | Rule/query fit is tested in practice |
| Reproducible build | SAST has source/build context |
| Artifact provenance | DAST tests the exact version |
| Adequate API inventory | Route/actor coverage can be measured |
| Safe test data and environment | No customer/production impact |
| Monitoring and recovery | Ability to stop/restore |
| Business value | Pilot informs real rollout decisions |

Do not pick a pilot just because it is the smallest repo or easiest to install tools on; balance **representativeness, risk, and readiness**.

## 44. Designing an SAST Pilot with Semgrep and CodeQL

An SAST pilot can be broken down into steps:

| Step | Semgrep | CodeQL |
|---|---|---|
| Scope | Repo/path/language/ruleset | Repo/language/build/database/query suite |
| Baseline | Run approved ruleset | Create DB and run query suite |
| Health | Exit status, parse/skipped files, report | Extraction, query completion, resource/errors |
| Findings | Rule ID, location, evidence, metadata | Query ID, path/dataflow, alert metadata |
| Triage | Validate pattern and code context | Validate source/sink, reachability, framework context |
| Fix | PR + regression test | PR + regression test |
| Retest | Same ruleset on new source SHA | Database/query run on new source SHA |
| Gate | Policy severity/confidence + exceptions | Policy severity/confidence + exceptions |

**The two tools do not need to produce the same findings.** They have different coverage and rules; examining overlap helps understand complementary value and operational cost. Avoid adding occurrences from both tools into a logical vulnerability count without deduplication.

## 45. Designing a DAST Pilot with OWASP ZAP

A DAST pilot should start with **narrow scope and clear evidence**:

1. Confirm target origin, artifact digest, and environment owner.
2. Select public routes/safe methods, then test authentication with synthetic actors.
3. Verify positive controls and negative authorization controls.
4. Use ZAP Proxy/History to confirm traffic, then run passive analysis.
5. Enable the crawler only after reviewing route inventory, GET semantics, and side effects.
6. Enable Active Scan only when approved, with a sandbox, rate budget, and recovery.
7. Monitor app health, DB/queue, egress, and scan queue.
8. Triage alerts, verifying with raw HTTP and business context.
9. Link findings to source/runtime owners and tickets.
10. Re-run after fixes against the exact new artifact.

### 45.1. A DAST Pilot Should Not Target "Finding as Many Bugs as Possible"

The primary goal is to prove **accurate scope, valid authentication, measurable coverage, no unintended side effects, owned findings, and verified fixes**. Expand route coverage or add active checks only after the workflow stabilizes.

## 46. Phase 4 — Integrate: Embedding Controls into CI/CD

**Goal:** deliver fast feedback, consistent quality gates, and traceable evidence.

A reference flow:

```mermaid
flowchart TD
    A["Pull request + source SHA"] --> B["Semgrep SAST"]
    A --> C["CodeQL build/extract + queries"]
    B --> D["Normalize findings + scan health"]
    C --> D
    D --> E{"Required SAST scope complete?"}
    E -- "No" --> X["BLOCKED"]
    E -- "Yes" --> F["Review findings + PR gate"]
    F --> G["Build immutable artifact + provenance"]
    G --> H["Deploy isolated staging"]
    H --> I["ZAP/API tests with approved scope"]
    I --> J["Target identity + route/auth/side-effect checks"]
    J --> K{"DAST complete and operationally safe?"}
    K -- "No" --> X
    K -- "Yes" --> L["Triage + release decision"]
    L --> M["Deploy/verify + monitoring"]
```

### 46.1. Splitting Gates Across the Lifecycle

| Gate | Timing | Minimum Conditions |
|---|---|---|
| PR SAST | Before merge | Correct source identity, scan complete, blocking findings per policy |
| Main/release SAST | Build/release | Required modules/queries/rules complete |
| Artifact gate | Before deploy | Provenance/digest and policy checks |
| DAST preflight | Before scan | Scope, environment, identities, egress, monitoring, stop controls |
| DAST result | After scan | Queue/report complete, route/auth coverage, findings triage policy |
| Release gate | Before production | Blocking issues resolved/approved exceptions, verification evidence |
| Post-deploy | After rollout | Artifact/runtime identity, smoke/security checks, and monitoring |

**Do not conflate scanner errors with vulnerability findings.** A missing report, failed CodeQL extraction, or failed ZAP auth setup is typically **BLOCKED/INCOMPLETE**, not PASS due to zero alerts.

## 47. Quality Gates: PASS, FAIL, NEEDS_REVIEW, and BLOCKED

| Status | Meaning | Action |
|---|---|---|
| **PASS** | Required scope complete, no blocking findings per policy, valid evidence | Proceed to next step |
| **FAIL** | Confirmed finding exceeds policy or security assertion failed | Remediate or apply valid exception |
| **NEEDS_REVIEW** | Alert lacks sufficient evidence/risk classification | AppSec/owner review before decision |
| **BLOCKED** | Scanner error, missing coverage, wrong target/auth identity, unsafe environment | Fix condition and re-run |
| **EXCEPTION_APPROVED** | Risk accepted by authorized approver within scope/duration | Track controls, expiry, and re-review |

A pipeline should not **fail open** when a scanner errors. Yet it should not **fail closed on every raw alert** without a risk model and exception process; that creates noise and invites bypasses. Policy must define finding severity, confidence, exploitability/context, asset criticality, and remediation deadlines.

### 47.1. Exceptions Are Not Permanent Gate-Off Switches

Every exception needs a **case ID, owner, reason, affected scope, compensating controls, approver, expiry/review date, and audit trail**. Do not use unlimited wildcard suppressions or reclassify false positives just to turn a PR green.

## 48. Phase 5 — Scale: Expanding in Waves

Expand in cohorts sharing similar characteristics:

- **Wave 1:** repositories with the same languages/builds and teams that joined the pilot.
- **Wave 2:** shared libraries, critical services, and pipelines with provenance.
- **Wave 3:** APIs with authenticated flows/tenant models, once test environments are ready.
- **Wave 4:** legacy applications, complex integrations, and high-risk services after remediation/preparation.
- **Wave 5:** standardized organization-wide policies, dashboards, and exception reviews.

For each wave:

1. Reconfirm owners, inventory, and authorization.
2. Reuse templates while reviewing language/framework/architecture differences.
3. Measure coverage/scan health before tightening gate strictness.
4. Train champions and allocate triage capacity.
5. Gather team feedback, resolve false positives, and reduce pipeline friction.
6. Advance to the next wave only when exit criteria are met and signed off.

**Do not scale by enabling one org-wide configuration all at once** without checking resource limits, rule noise, permissions, and team readiness.

## 49. Phase 6 — Optimize: Continuous Improvement

Once coverage is stable, prioritize:

- Reducing noise via test-fixture-backed and reviewed rule tuning.
- Adding rules based on root causes and incident trends.
- Expanding CodeQL models/queries and owned Semgrep custom rules.
- Increasing authenticated DAST coverage and business-logic/API regression tests.
- Automating test data lifecycles, egress guardrails, and evidence collection.
- Shortening triage/remediation bottlenecks through ownership/feedback.
- Re-evaluating scanner versions, rulesets, CI runner capacity, and licensing.
- Revisiting the risk model, SLAs/SLOs, exceptions, and target inventory.
- Using lessons learned to update developer training and threat models.

**Optimization does not mean increasing scan frequency or concurrency without limit.** Quality is measured by meaningful coverage, accurate findings, reduced exposure duration, and operational stability.

## 50. RACI: Who Is Accountable for Each Activity?

The RACI below is a template; organizations must adapt it to their actual structure and approval authorities:

| Activity | Sponsor | AppSec | Dev owner | Platform/CI | QA | SRE |
|---|---|---|---|---|---|---|
| Approve roadmap/budget | A | R | C | C | C | C |
| Repo/source inventory | I | C | A/R | C | I | I |
| App/API inventory | I | C | A/R | C | C | C |
| SAST rules/policy | I | A/R | C | C | I | I |
| SAST pipeline | I | C | R | A/R | I | C |
| DAST scope/authorization | I | R | A | C | C | C |
| DAST environment safety | I | C | R | C | C | A/R |
| Test fixtures/auth actors | I | C | R | C | A/R | C |
| Finding remediation | I | C | A/R | C | C | C |
| Risk acceptance | A* | R/C | C | I | I | C |
| Incident/recovery | I | C | R | C | C | A/R |
| Metrics/dashboard | A | R | C | R | C | C |

**R = Responsible, A = Accountable, C = Consulted, I = Informed.** The asterisk * indicates that risk acceptance may belong to the CISO, product, or a risk committee depending on policy; do not assume the Sponsor always holds legal authority. Each activity should have **one clear accountable owner**.

## 51. KPIs/OKRs: Measuring Coverage, Quality, and Operational Effectiveness

A roadmap dashboard should include these groups:

| Group | Metric | Interpretation |
|---|---|---|
| Inventory | % repos/apps with owner + criticality | Denominator is the finalized in-scope inventory |
| SAST coverage | % required repos/modules with complete scans | Count module/file/query health, not just run counts |
| DAST coverage | % route×actor×method assertions verified | Count only valid scope/actors |
| Scan reliability | % complete runs; failure/incomplete rate | Separate tool failures from zero findings |
| Finding quality | Confirmed/FP/duplicate/needs-review mix | By logical cases and dispositions |
| Remediation | Median/p90 confirm→fix→verified | Separate code fix from deployment verification |
| Backlog | Open cases by risk/age | Do not look only at resolved cases |
| Operations | Unexpected mutations/egress during DAST | Track side-effect safety |
| Adoption | Teams using supported workflow | With actual owner, triage, and feedback |
| Learning | Regression tests/rules added from root causes | Measures iterative improvement |

### 51.1. Sample Formulas with Denominators

\[
\text{SAST coverage} =
\frac{\text{Required repositories/modules with valid completed scans}}
{\text{Total required repositories/modules}}
\times 100\%
\]

\[
\text{Authenticated DAST coverage} =
\frac{\text{Required actor-route assertions with valid response oracles}}
{\text{Total approved authenticated assertions}}
\times 100\%
\]

Denominators must exclude **approved N/A** items while keeping **NOT_ASSESSED, BLOCKED, and missing** clearly visible. Do not drop difficult applications or routes lacking credentials just to make percentages look better.

### 51.2. Do Not Optimize KPIs by Shrinking Scope

If coverage jumps from 60% to 90% because the team removed legacy repos from the inventory, that is not an improvement. Any change to denominators, exclusions, rulesets, or target scope requires **versioning, rationale, and approval**. Report both current coverage and the count of excluded/pending assets.

## 52. Budget and Total Cost of Ownership

Assess costs across:

- Scanner licenses/editions, add-ons, support, and vendor terms.
- CI runners, compute, storage, network traffic, and artifact retention.
- Build/database extraction overhead and pipeline duration.
- AppSec engineering, developer triage/remediation, and QA test maintenance.
- DAST environments, synthetic data, mock services, monitoring, and recovery.
- Training, onboarding, rule maintenance, and custom integrations.
- False-positive handling and time spent on exceptions.
- Audit/compliance, privacy, data residency, and legal review.

**Do not compare tools solely on license price or feature count.** Calculate full-lifecycle costs and the organization's capacity to use them. A cheap scanner requiring many hours of tuning/triage can cost more; a powerful tool without owners or skills creates no value.

## 53. Implementation Risks and Mitigations

| Risk | Early Signal | Mitigation |
|---|---|---|
| Excessive tool noise | PRs spammed, duplicate findings | Pilot rulesets, dedup, test-backed tuning |
| Illusion of SAST coverage | Reports exist but modules skipped | Scan health gates, source/build manifests |
| DAST side effects | Data/queue/egress altered | Isolated fixtures, route inventory, stop controls |
| Invalid auth scan | Protected routes all return 401 | Positive controls, actor/session verification |
| CI too slow | PR queue grows, runners saturated | Incremental vs full scan strategy, capacity planning |
| Developers bypass gates | Suppressions/overrides increase | Triage SLA, coaching, exception audit |
| Unowned findings | Unassigned tickets | RACI, service catalog, escalation |
| Perpetual risk acceptance | Expired exceptions | Expiry/review and compensating controls |
| Reports leak secrets/PII | Overly broad raw request artifact access | Redaction, RBAC, retention |
| Metric manipulation | Premature ticket closure, dropped backlog | Balanced metrics, open-age, and coverage |
| Vendor/tool lock-in | Hard-to-migrate rules/reports | Data export, standard formats, exit plan |
| Loss of provenance | DAST target deploy drift | Immutable digest/config revision |

## 54. Building a Deliverable-Based Timeline Instead of a Rigid Schedule

A reference roadmap can be organized by **milestones**:

| Milestone | Deliverable | Transition Criteria |
|---|---|---|
| M0 — Scope approved | Scope, stakeholders, access, and exclusions | Sponsor/owners agree |
| M1 — Inventory baseline | Repo/app/API/pipeline/people inventory | Sufficient owners and evidence |
| M2 — Readiness gaps | Risk, maturity, DAST safety, capacity | Hard blockers have actions/owners |
| M3 — Pilot ready | Tools, runners, environments, identities, fixtures | Preflight PASS |
| M4 — Pilot evidence | SAST/DAST reports, findings, fixes, metrics | Coverage/health and review PASS |
| M5 — CI integration | Templates, quality gates, finding workflow | Fail-closed/exception tests PASS |
| M6 — First rollout wave | Teams/repositories onboarded | Sufficient capacity/support |
| M7 — Scale review | Coverage, backlog, cost, feedback | Sponsor approves next wave |
| M8 — Continuous improvement | Rules, training, metrics, process changes | Periodic review |

**Do not attach fixed calendar dates** before understanding scale and dependencies. If the organization wants a 30/60/90-day plan, estimate dates after M0/M1 complete and owners confirm capacity.

## 55. Interview Questions for Repository Owners

Keep questions short and ask for evidence:

1. Which repo produces which artifact/service? Who is the owner?
2. What are the primary languages, frameworks, build commands, and modules?
3. Which tests/scans currently run on PR/main/release pipelines?
4. Which scanners are enabled? What is the latest report and source SHA?
5. Which files/modules/rules are excluded? Why, and who approved?
6. Where do findings go? Who triages and resolves them?
7. Are there custom rules, suppressions, or baselines?
8. How was a recent finding fixed and retested?
9. What secrets/private registries/dependencies does the build use?
10. Can you provide one successful pipeline run and one failed run for inspection?

## 56. Interview Questions for Application/API Owners

1. What business function does the app/service perform, and what is its policy criticality?
2. What are the public/internal origins and environments?
3. Where is the API spec/route inventory located, and when was it last updated?
4. What authentication/roles/tenants and test identities exist?
5. Which routes/methods read, write, delete, or trigger workflows?
6. Which endpoints handle payments, email, SMS, webhooks, exports, or resets?
7. What are the backend dependencies and external providers?
8. Does staging isolate DBs/queues/credentials from production?
9. Are egress policies, audit logs, tracing, and side-effect sentinels in place?
10. Can synthetic data be reset and recovered after testing?
11. What DAST activities have been authorized, by whom, and within what time window?
12. Who stops testing and responds if impact occurs?

## 57. Interview Questions for Platform/CI Owners

1. How many pipeline families and runner types exist?
2. What are the token/secret scopes for PR jobs, forks, and deploy jobs?
3. Are artifacts identified by mutable tags or immutable digests?
4. Is commit→build→artifact→deployment traceable?
5. Do SAST jobs run on PR, main, or release? How are failures handled?
6. Where does the DAST runner have network egress access?
7. Can ephemeral staging be spun up and fixtures reset?
8. Where are reports stored, and what are the retention and access controls?
9. Do scan jobs have timeouts, retries, concurrency limits, and request budgets?
10. Do quality gates fail open when a tool/report fails?
11. Are there metrics for runner capacity, queues, and scan duration?
12. Who maintains templates, integrations, and version upgrades?

## 58. Interview Questions for AppSec, QA, and Developers

| Group | Core Questions |
|---|---|
| AppSec | Rule/query governance, triage evidence, risk model, exceptions, and audit? |
| QA | Test data/actor matrix, API regression, reset/cleanup, coverage oracle? |
| Developers | Reading findings, validating root causes, fixing, and writing regression tests? |
| Security champions | Do they have allocated time, training, and escalation paths? |
| SRE | Health metrics, incident owner, egress logs, recovery drills? |
| Product | Business impact, release constraints, and risk acceptance authority? |

Do not collect personal data or use questions to rank individuals. The goal is to identify **capability support needs, process gaps, and resourcing**.

## 59. Template: Repository Assessment Record

The YAML below is an **illustrative internal schema**, not a Semgrep/CodeQL config file:

```yaml
repository:
  id: "orders-service"
  product: "commerce"
  owner: "commerce-platform"
  criticality: "high"
  languages: ["java"]
  framework: "spring"
  build: "gradle"
  default_branch: "main"
  repository_type: "application"
  runtime_service: "orders-api"
  artifact_provenance:
    source_sha_available: true
    image_digest_available: true
security:
  semgrep:
    enabled: true
    last_valid_run: "<UTC_TIMESTAMP>"
    ruleset_revision: "<REVISION>"
    skipped_files_known: true
  codeql:
    enabled: true
    database_extraction_complete: false
    query_suite_revision: "<REVISION>"
    last_valid_run: null
  finding_owner: "commerce-platform"
  triage_workflow: "central-security-ticketing"
evidence:
  repo_inventory_ref: "<SECURE_REFERENCE>"
  pipeline_run_ref: "<SECURE_REFERENCE>"
  last_report_ref: "<SECURE_REFERENCE>"
assessment:
  confidence: "corroborated"
  gaps:
    - "CodeQL extraction needs investigation"
  next_action_owner: "platform-security"
```

Do not put tokens, source code, or raw reports into shared records. Boolean `true/false` fields in examples require evidence; an actual record should capture timestamps and source references.

## 60. Template: Application and DAST Readiness Record

```yaml
application:
  id: "orders-api"
  owner: "commerce-platform"
  criticality: "high"
  environment: "isolated-staging"
  source_sha: "<FULL_SHA>"
  artifact_digest: "sha256:<SYNTHETIC_DIGEST>"
  config_revision: "<REVISION>"
  origins:
    - "https://orders-staging.example.test"
  api_inventory_ref: "<SECURE_REFERENCE>"
  authentication:
    test_actors_available: true
    role_tenant_matrix_available: true
    session_positive_control: true
  data:
    synthetic_dataset: true
    customer_data_present: false
  side_effects:
    database_isolated: true
    queue_isolated: false
    mailer_stubbed: true
    payment_sandbox: true
    webhook_egress_allowlisted: false
  observability:
    request_correlation: true
    database_audit: true
    queue_audit: false
    egress_telemetry: false
  dast_readiness:
    passive_safe_routes: "conditional"
    authenticated_crawl: "blocked"
    active_scan: "blocked"
  blockers:
    - "Queue is not isolated"
    - "Egress telemetry is missing"
  owner_approval_ref: "<APPROVAL_REFERENCE>"
```

In this example, even with a synthetic dataset and stubbed mailer, **the queue is not isolated and egress telemetry is missing**, so authenticated crawling and active scanning remain blocked by policy. Do not infer PASS readiness from a handful of `true` fields.

## 61. Template: Gap/Action Register

| Gap ID | Observation | Risk | Priority | Owner | Action | Acceptance Evidence | Due/Review |
|---|---|---|---|---|---|---|---|
| GAP-01 | Repo has no owner | Findings go unhandled | P1 | Engineering lead | Assign code owner | Ownership record | Date |
| GAP-02 | CodeQL extraction fails | Missing source coverage | P1 | Build owner | Fix build/dependency access | Valid DB/query report | Date |
| GAP-03 | Staging mailer provider unclear | DAST side effects | P0 | App/platform | Stub + egress isolation | Deny/allow test evidence | Date |
| GAP-04 | ZAP lacks test identity | Private routes unassessed | P1 | App owner | Least-privilege synthetic users | Positive control + role matrix | Date |
| GAP-05 | Tickets lack verify event | Unreliable MTTR | P2 | AppSec/process owner | Standardize lifecycle | Sample verified case | Date |

This is **sample data** and must be replaced with real observations and confirmed owners. Do not record a completion date without acceptance evidence.

## 62. Case Study: Fictional Organization BlueRiver Implementing SAST/DAST

BlueRiver has 35 repositories, 12 web/API applications, two Java/Spring and TypeScript development teams, one CI platform team, and a small AppSec team. These numbers are **purely illustrative context** to demonstrate how to use an assessment:

- 20 repositories run Semgrep on some PRs, but with different rulesets and no unified report health checks.
- 6 repositories run CodeQL, some with incomplete build extraction.
- 3 applications have manual ZAP reports; there is no route×actor coverage tracking.
- One staging environment shares an event bus and has an unverified mailer config.
- Finding tickets exist, but owners are missing on some services; metrics only count alerts.

### 62.1. Analysis and Decisions

1. **SAST:** standardize Semgrep rulesets and scan health for pilot repos; fix CodeQL extraction before setting gates.
2. **DAST:** do not enable active scanning on shared-queue staging; create an isolated environment/fixtures and stub the mailer.
3. **Inventory:** map source→artifact→deployment and route/actor ownership.
4. **People:** train tech leads on reading findings and QA on designing positive/negative API assertions.
5. **Process:** standardize triage, exceptions, verified remediation, and reopening.
6. **Metrics:** add coverage denominators, incomplete runs, open backlog, and side-effect events.

### 62.2. Decision Roadmap

| Phase | Hypothetical BlueRiver Deliverable | Exit Condition |
|---|---|---|
| Discover | 35 repos/12 apps mapped, owners assigned | Critical unknowns have actions |
| Prepare | SAST templates, isolated DAST target, mock dependencies | Preflight and safety controls pass |
| Pilot | 3 repos + 1 API service | Findings triaged, fix verified, no unexpected impact |
| Integrate | PR SAST + staging DAST stages | Quality gates fail closed |
| Scale | Waves by language/service ownership | Sufficient capacity/metrics |
| Optimize | Rule tuning, auth coverage, feedback loop | Reassess maturity and risk |

**Do not conclude the organization is mature** simply because 2 scanners are installed; decisions rest on coverage, correctness, ownership, remediation, and environment safety.

## 63. Exercise A: Finding Gaps in a Repository Inventory

A team reports having 10 repositories. An export shows 8 active repos, 1 archived repo still providing a deployed shared library, and 1 fork containing pipeline config. Only 5 repos have recent SAST reports.

**Questions:**

1. Which denominator should be used for coverage?
2. Can the archived repo be excluded from scope?
3. Does the fork need to be assessed?
4. What evidence is needed to know whether the 5 reports reflect valid scans?
5. Who decides exclusions?

### 63.1. Suggested Answers

Do not pick a denominator just to achieve a high percentage. Define a **scope policy**: the archived repo still supplies a deployed artifact/dependency so it may still require scanning; the fork needs review for ownership/exposure and may contain workflows/secrets. For the 5 reports, check source SHA, required languages/modules, ruleset, scan health, skipped files, and owner. Exclusions require **rationale + approver + review date**.

## 64. Exercise B: Staging Not Ready for DAST

The application owner confirms staging has a test login, but:

- The DB shares a schema with another environment.
- The mailer uses a secret from a shared secret store, and it is unknown whether the key is sandbox or real.
- The queue consumer runs on a shared cluster.
- No egress logs exist.
- OpenAPI is only partially updated.

**Task:** rate readiness, identify hard blockers, select activities that can start immediately, and list deliverables needed to unlock authenticated/active DAST.

### 64.1. Suggested Answers

Assign **BLOCKED_ENVIRONMENT** for authenticated crawling/active DAST until data/queues/credentials/egress are isolated and observable. You can proceed with **read-only architecture review, source SAST, API inventory reconciliation, and a local test harness**. To unlock scanning, you need DB/queue isolation, verified test secrets, stub adapters, egress policy/telemetry, route inventory, owner approval, recovery, and canary evidence.

## 65. Exercise C: Selecting a Quality Gate for the Pilot

A PR has a complete Semgrep report with one High finding needing review. CodeQL extraction failed. The staging DAST report shows 0 alerts, but ZAP auth preflight failed to verify the actor; the image digest was also not recorded.

**Questions:** Should the PR/release be PASS, FAIL, NEEDS_REVIEW, or BLOCKED? What are the next actions?

### 65.1. Suggested Answers

- The High Semgrep finding requires disposition per policy: **NEEDS_REVIEW** if unverified, or **FAIL** if confirmed/blocking.
- Failed CodeQL extraction means required SAST scope is incomplete: **BLOCKED** if CodeQL is a mandatory control.
- ZAP 0 alerts is insufficient because auth preflight failed and target artifact is unidentified: **BLOCKED_DAST_AUTH/IDENTITY**.
- Do not PASS the overall gate just because one scanner reported no alerts. Fix extraction, verify actor and artifact, and re-run.

## 66. Sample 2–4 Week Assessment Plan

This is a **reference schedule**, applicable only when the organization is small and stakeholders are available; it is not a universal timeline commitment:

| Week | Activities | Deliverable |
|---|---|---|
| 1 | Kickoff, scope, stakeholder interviews, repo/app exports | Scope register + preliminary inventories |
| 2 | Pipeline/tool review, runtime/API/data-flow review | CI/CD matrix + DAST readiness |
| 3 | Findings/workforce/governance review, evidence sampling | Baseline metrics + maturity/gap matrix |
| 4 | Pilot selection, risk workshop, roadmap readout | Prioritized backlog + approved pilot charter |

If the asset count is large or data is scattered, extend the timeline and assess in waves. Do not shorten it by **skipping owner/authorization verification or ignoring environment side effects**.

## 67. Pilot Charter: Aligning Before Starting

A concise charter should contain:

| Field | Content |
|---|---|
| Business objective | Risk/capability to improve |
| Scope | Repo, app, APIs, environments, branches |
| Exclusions | Vendor/third party, destructive operations, unknown assets |
| Owners | Sponsor, AppSec, dev, QA, platform, SRE |
| Tools | Semgrep/CodeQL/ZAP versions, rule/query packs |
| Test model | SAST stages, DAST modes, actors, route matrix |
| Safety | Synthetic data, egress, queues, rate budgets, stop conditions |
| Findings workflow | Severity/risk, triage, owner, exceptions, verify |
| Success criteria | Coverage, scan health, fix loop, developer feedback |
| Time/capacity | Team commitment and support window |
| Evidence | Reports, manifests, artifacts, metrics, approvals |
| Exit decision | Expand, revise, pause, or stop and why |

**The pilot charter must be approved by owners before scanning.** It defines boundaries of authority and accountability, not just a presentation document.

## 68. Running an Effective Assessment Workshop

A 60–90 minute workshop can be structured as:

1. **10 min — goals and scope:** products, owners, exclusions.
2. **15 min — source/build:** repos, languages, PRs, artifacts, scan samples.
3. **15 min — app/runtime:** routes, roles, data, dependencies, side effects.
4. **15 min — pipeline/tooling:** Semgrep/CodeQL/ZAP, reports, gates, runner constraints.
5. **10 min — people/process:** triage, remediation, training, escalation.
6. **10 min — gaps/decisions:** unknowns, blockers, owners, due/review dates.

Do not try to solve every issue in the workshop. Keep a **parking lot** for questions requiring evidence/technical follow-up and assign someone to provide the answer.

### 68.1. Follow-Up Questions Better Than Yes/No Questions

Instead of asking "Do you run CodeQL?", ask:

- What source SHA did the latest run belong to?
- Did database extraction and the query suite finish completely?
- Were any modules skipped or timed out?
- When was the report uploaded and ingested?
- Who reviewed the most recent finding and where was the fix verified?

Instead of asking "Is staging safe for DAST?", ask:

- Which DBs/queues/credentials are shared?
- Which routes perform mutations and external calls?
- Can you prove backend egress is blocked?
- If an unplanned event occurs, who stops the worker and restores state?

## 69. Inventory Quality: Checking Freshness and Completeness

An inventory needs **last-updated date, source, and verification status**. Check:

- Repo counts in exports versus project/team catalogs.
- Archived/fork/monorepo/submodule and low-activity repositories.
- Service deployments without repo mappings or repos with unknown runtime consumers.
- API specs missing operations or mismatched against runtime.
- Changing origins, DNS/gateway aliases, and legacy hosts.
- Owners leaving teams, stale service ownership, or ambiguous shared ownership.
- Unrecorded or decommissioned environments/credentials.
- Changed tool configs where assessments were not refreshed.

Set a **refresh cadence based on churn and criticality**, such as before each pilot/wave, when service ownership/deployments change, and during periodic reviews. Do not rely on a static spreadsheet as the source of truth if automated service catalogs/APIs are available.

## 70. Anti-Patterns in Assessing and Roadmapping

| Anti-Pattern | Why It Is Harmful | Replacement |
|---|---|---|
| Starting by buying tools | Coverage/fit/owners unknown | Inventory and pilot objectives first |
| Assessing only active repos | Misses deployed shared libraries/artifacts | Trace consumers/deployments |
| Counting scan runs | Hides skipped modules/paths | Coverage + health + source identity |
| Counting URLs visited | Hides untested actors/methods/states | Route×actor×method×oracle |
| Enabling active DAST on shared staging | Risk of mutations/external egress | Isolated environment + preflight |
| Using production admin credentials | High blast radius and audit risk | Least-privilege synthetic identities |
| Assigning all findings to AppSec | Bottleneck, dev owners lose accountability | RACI and service ownership |
| Blocking all raw alerts | Noise, bypasses, and loss of trust | Risk-based gates + dispositions |
| Accepting suppressions without expiry | Long-lived blind spots | Reviewed exceptions + expiry |
| KPI measuring only MTTR | Encourages premature ticket closure | Coverage, open age, verified remediation |
| Using maturity average to hide blockers | A critical gap still exists | Hard blockers + domain scores |
| Immediate org-wide rollout | Unchecked noise/resources/capacity | Pilots and waves with exit criteria |

## 71. Assessment Report Format

A practical governance report can include:

1. **Executive summary:** goals, scope, key risks, decisions needed.
2. **Scope and exclusions:** products, repos, apps, environments, third parties.
3. **Inventory:** source/runtime/API/pipeline/people with owners.
4. **Evidence and confidence:** verified/corroborated/self-reported/unknown.
5. **Current capabilities:** Semgrep/CodeQL/ZAP and adjacent controls.
6. **Readiness:** build, artifact provenance, DAST environment, auth, egress, fixtures.
7. **People/process:** skill/capacity, triage, remediation, governance.
8. **Baseline metrics:** denominators, scan health, backlog, timing, and data quality.
9. **Maturity/gap analysis:** per-domain scores, blockers, and limitations.
10. **Pilot recommendation:** candidate, objectives, owners, safety, and exit criteria.
11. **Roadmap:** phases, waves, dependencies, budget/capacity, and RACI.
12. **Appendix:** interview notes, sanitized evidence refs, assessment records.

**Do not put secrets, raw HTTP sessions, or sensitive source snippets into an executive report.** Provide access-controlled secure evidence references instead.

## 72. Pre-Roadmap Approval Checklist

### 72.1. Scope and Inventory

- [ ] Business scope, products, owners, and exclusions approved.
- [ ] Repository inventory includes languages, frameworks, builds, and owners.
- [ ] Archived/shared/fork/monorepo/IaC sources evaluated.
- [ ] Application/service inventory linked to source, artifacts, and deployments.
- [ ] API inventory includes paths, methods, operations, actors, and owners.
- [ ] Data classification and trust boundaries documented.
- [ ] Third-party/vendor assets with testing permission identified.
- [ ] Inventory includes evidence source, timestamp, confidence, and refresh plan.

### 72.2. Pipelines and Tooling

- [ ] CI/CD pipeline families, runners, secrets, and permissions assessed.
- [ ] Commit→build→artifact digest→deployment trace evaluated.
- [ ] Semgrep rules/configs/exclusions/scan health sample-checked.
- [ ] CodeQL extraction/query completion/runner capacity sample-checked.
- [ ] ZAP contexts/auth/route coverage/queues/scan modes sample-checked.
- [ ] Report storage, retention, redaction, and access controls defined.
- [ ] Gate behavior on scanner failure, missing reports, or invalid auth is known.
- [ ] Tool overlap and control gaps documented; no assumption one tool covers all.

### 72.3. DAST Safety and Runtime Readiness

- [ ] DAST target owner/authorization and scan windows confirmed.
- [ ] Staging/local environments have source/artifact/config identity.
- [ ] Synthetic test data, actors, tenants, and reset procedures ready.
- [ ] Databases, queues, mail/payment/webhook integrations isolated.
- [ ] Backend egress and scanner-runner egress controlled separately.
- [ ] Safe routes/mutating routes/destructive operations classified.
- [ ] Redirects, callbacks, DNS/proxy paths, and external dependencies reviewed.
- [ ] Request rate, concurrency, total budget, timeout, and retry limits approved.
- [ ] Monitoring, sentinels, kill switch, incident owner, and recovery have evidence.

### 72.4. Workforce, Process, and Measurement

- [ ] Developers/QA/AppSec/Platform/SRE have defined roles and target capabilities.
- [ ] Triage owners, severity/risk model, and remediation workflow exist.
- [ ] False-positive, duplicate, risk acceptance, and suppression have audit/expiry.
- [ ] Regression/verification performed on the exact source/artifact.
- [ ] Baseline metrics include denominators, cohorts, and open backlog.
- [ ] Maturity scores paired with evidence/confidence and hard blockers.
- [ ] Pilot selected by risk/readiness/feasibility and backed by a charter.
- [ ] Roadmap includes deliverables, exit criteria, capacity, budget, and RACI.
- [ ] Plans exist for training, support, exception reviews, and continuous improvement.

## 73. Summary

**Assessing the current state of source code, applications, pipelines, and workforce** is the foundation for deploying SAST/DAST effectively. An organization must know **which source produces which artifact, where that artifact runs, which APIs/actors/data/dependencies are in scope, where controls fit in the pipeline, and who will handle results**. Inventories must rest on timestamped evidence with clear owners, confidence levels, and exclusions; tool configurations or self-reported claims cannot replace verified operational outcomes.

A practical roadmap starts with **Discover** to build inventory/baselines, **Prepare** to standardize policies/ownership/environments, **Pilot** to validate the full lifecycle, **Integrate** to embed SAST/DAST into CI/CD, and then **Scale and Optimize** in waves. Choose pilots by **business risk, readiness, and feasibility**; enforce hard blockers for missing authorization, missing artifact identity, shared production data/queues, or uncontrolled egress. Never expand DAST merely to inflate scan counts.

In **DEVSECOPS_SAST_DAST**, **Semgrep and CodeQL** support source/build analysis; **OWASP ZAP** inspects runtime behavior on authorized targets. Value emerges only when findings have **evidence, owners, risk ratings, triage, remediation, and verification**; CI/CD distinguishes **PASS, FAIL, NEEDS_REVIEW, and BLOCKED**; and metrics track coverage/health/backlog rather than raw alert counts. **A good assessment concludes with an accountable rollout decision, safety conditions, and acceptance criteria—not a checklist of enabled tools.**
