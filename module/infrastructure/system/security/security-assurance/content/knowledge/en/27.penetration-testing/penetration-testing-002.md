# Pentest Scope: Defining Authorized Testing Boundaries and Security Evidence

## 1. Why Is Scope the Most Critical Decision Before a Pentest?

An HR SaaS platform includes an employee portal, payroll API, report-export worker, identity provider, storage system, and multiple tenants. The testing team is asked to "pentest the HR application." During preparation, testers discover that the API calls a third-party service, the login page uses an identity provider shared across multiple products, and an auxiliary hostname points to a partner's test environment.

If "pentest the HR application" is interpreted as permission to test every related address, the team could inadvertently access unauthorized data, disrupt a third-party service, or test an unauthorized live tenant. Conversely, if the scope only states "test the homepage," the team could miss the APIs, workers, and access paths that matter most to security objectives.

**Penetration testing scope** is the set of **permitted assets, environments, objects, functions, accounts, trust boundaries, methods, limits, and conditions** for an authorized penetration test. Scope must be stated specifically enough for testers to know **what can be done, where, with what privileges, when, and when to stop**; at the same time, it enables system owners and reviewers to know **what was verified and what was not**.

In the **Penetration testing** chapter of the **SECURITY_SECURITY_ASSURANCE** module, defining scope is not merely a permission slip to run tests. It is an **evidence-based assurance design step**, linking risk analysis, security requirements, and controls to test scenarios, observed outcomes, audits, remediation, and retesting. A pentest report can only support security conclusions **within the approved scope, timeframe, access level, and techniques**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish scope, Rules of Engagement (ROE), Statement of Work (SOW), authorization, and test plan.
2. Identify in-scope and out-of-scope assets using precise identifiers, ownership, and environment.
3. Design scope across **application, API, network, cloud, identity, tenant, data, and time**.
4. Classify black-box/gray-box/white-box approaches, authenticated/unauthenticated views, intrusion depth, and limits.
5. Handle shared infrastructure, SaaS, managed cloud, and third-party resources.
6. Establish data controls, service safety, stop conditions, escalation, and change control.
7. Build a scope matrix, ROE, test plan with risk-to-control traceability, and evidence manifest.
8. Write honest conclusions: **what was tested, what was not tested, confidence level, and residual risk**.

> **Mandatory principle:** pentesting may only be performed on assets, accounts, and techniques for which an authorized entity has granted **explicit permission**. The fact that an address responds to requests, has related DNS records, or appears in documentation does not grant testing authority. All scenarios and templates in this lesson are hypothetical for learning purposes.

## 2. Distinguishing Scope, Authorization, ROE, SOW, and Test Plan

| Concept | Primary Question | Example Information | Common Misunderstanding |
|---|---|---|---|
| **Authorization** | Who has authority to permit which activities within what boundaries? | Approval by asset owner/authorized delegate, validity period. | A generic email does not implicitly permit every technique. |
| **Scope** | Which assets/flows/identities and limits are tested? | Hostnames, API paths, tenants, environments, exclusions. | A product name alone is not an asset inventory. |
| **Rules of Engagement (ROE)** | How may testers execute, and when must they stop/escalate? | Time windows, rate limits, safe methods, contacts, incident triggers. | Being in scope does not mean any method may be used. |
| **Statement of Work (SOW)** | What contract/deliverables/responsibilities are committed? | Work items, effort, reports, schedule, acceptance. | A commercial SOW does not replace permission for third-party assets. |
| **Test Plan** | Which scenarios are tested, using what methods and evidence? | Authentication, BOLA, session, API, cloud control gaps. | A test list does not automatically expand scope. |
| **Asset Inventory** | Which systems actually exist and who owns them? | CMDB, DNS/cloud resources, repos, builds, tenants. | Inventory is broader than scope; not every asset is authorized for testing. |
| **Security Requirement** | What must the system guarantee? | Tenant A cannot read B's data; admins must use MFA. | Having a requirement does not authorize testing every resource. |
| **Finding** | What observed evidence exists for a specific weakness? | Asset, route, test principal, expected/actual, time. | Out-of-scope observations must not be deeply validated unilaterally. |

### 2.1. Scope Is Only Valid When Tied to Real Authority

Documentation might list `*.example.test`, but if a wildcard-matching hostname is leased by a partner, the tester still needs to **verify ownership and obtain authorization to test that specific system**. Conversely, approving `hr.example.test` does not automatically cover every CDN IP, identity provider, email gateway, or third-party infrastructure the domain relies upon.

### 2.2. Testing Authority Is Not Inferred from Login Access

A customer account capable of logging into an application does not entitle its holder to run automated fuzzing, brute-forcing, download another tenant's data, or test disruption. Pentest authorization is a separate decision that must specify **objectives, methods, and constraints**.

### 2.3. Dependency Order

**Authority and authorization → scope definition → ROE → test plan → preflight → execution → evidence/report → remediation/retest.** If a need to alter scope arises mid-engagement, halt the unauthorized portion and process it through change control—never expand by assumption.

## 3. Scope Must Start from Security Objectives and Risks

A list of IP addresses fails to answer **why** testing is needed. Effective scope aligns with business risks, critical assets, and the security controls requiring proof.

### 3.1. Risk-to-Objective Examples

| Risk Scenario | Security Objective | Objects to Bring In Scope (If Authorized) | Expected Test Evidence |
|---|---|---|---|
| Tenant A user reads Tenant B payroll. | Isolation and ownership-based authorization. | Payroll API, export flow, test tenants A/B, roles. | Positive/negative access checks with synthetic data. |
| Admin account takeover. | Strong authentication, session protection, least privilege. | IdP integration and admin features authorized for testing. | MFA/session/privilege control tests within ROE. |
| Data exported and shared improperly. | Access-controlled export, logging, short-lived links. | Worker flow, object access path, download API. | Authorized export/download tests and audit records. |
| Over-privileged service token. | Workload identity and segmentation. | Authorized API/service identity policies for review. | Effective grants/configs and safe validation tests. |
| Sensitive data leaks via logs. | Data minimization and audit confidentiality. | App error paths, collector interfaces within authority. | Synthetic marker tests, data-flow evidence. |
| Public component has misconfiguration. | Hardened configuration and attack surface control. | Public app/gateway configs, approved endpoints. | Controlled config checks, finding/negative retest. |

From the threat model, each objective translates into a **scope item + test permission + expected evidence**—not every weakness needs active exploitation. For controls that cannot be directly verified in a pentest, record a **complementary assessment** such as code review, configuration audit, SAST, or IAM review.

### 3.2. Risk-Based Scope vs. Convenience-Based Scope

Choosing targets solely because a scanner can reach them can overlook systems holding critical data. Scope selection must weigh:

- Asset/data criticality and which security objectives require assurance.
- Exposed entry points, trust boundaries, and authentication flows.
- Recent changes, prior findings, incidents, and valid threat intelligence.
- Which controls can be safely verified within the allotted timeframe.
- Which assets the approver actually has authority to permit testing on.
- Readiness of test identities, data fixtures, rollback/backup, and monitoring.

## 4. Eight Dimensions of Pentest Scope

Complex scope cannot be described by a single "URL" column.

| Dimension | What Must Be Specified | Example |
|---|---|---|
| **1. Asset/technical** | Hostnames, IP/CIDR, application, API, cloud resource, build/version. | `hr-api.lab.example`, API v2, image digest. |
| **2. Environment** | Production, staging, test, regional deployment, network zone. | Dedicated staging with synthetic payroll data. |
| **3. Functional/data flow** | Login, payroll query, export, worker, object download, admin console. | Export request → worker → storage → download. |
| **4. Identity/role/tenant** | Test accounts, roles, permissions, tenant data separation. | Employee-A, Admin-A, Employee-B. |
| **5. Method/depth** | Manual/automated, black/gray/white-box, authenticated, rate caps. | Authenticated gray-box web/API testing. |
| **6. Time/window** | Start/end, timezone, maintenance windows, out-of-hours restrictions. | Approved weekday staging window. |
| **7. Data/evidence** | Synthetic vs. live data, permitted read/write, collection/retention. | Synthetic tenant records only; redacted report. |
| **8. Safety/authorization** | Prohibited actions, contacts, stop/kill switch, third parties. | No DoS, destructive changes, or credential spraying. |

### 4.1. Specific Permission Lies at the Intersection of Dimensions

Being allowed to run authenticated API checks on `staging` with a Tenant A test user does not grant permission to do the same on `production`, with a real admin account, on the same day. Authorization must bind **asset × environment × method × identity × time × data**.

### 4.2. "In-Scope" Does Not Mean "Unrestricted"

A host on the approved list may still only be permitted for non-destructive configuration and authorization checks—not brute-forcing or heavy load. The ROE must specify **permitted techniques/impact limits** by asset type.

## 5. Inventory: Accurately Identifying Assets and Owners

### 5.1. Identifier Formats

| Asset Type | Identifiers to Record | Risk if Identification Is Ambiguous |
|---|---|---|
| Web | FQDN, scheme/port, application/site ID, environment. | Confusion with CDN/vhost/other tenants. |
| API | Base URL, version, route groups, auth requirements, environment. | Missing direct endpoints/alternate ports or scanning another API. |
| Network | IP/CIDR, segmentation zone, owner, permitted ports/protocols. | Scanning across shared networks or management planes. |
| Cloud | Account/subscription/project, region, resource IDs, service endpoints. | Mixing up accounts/tenants and managed services. |
| Container/K8s | Cluster/context/namespace/workload, image digest. | Testing an out-of-scope namespace/cluster. |
| Identity | IdP tenant, app registration, realm, test principal IDs. | Locking real accounts or disrupting shared SSO. |
| Data store | DB instance/schema, synthetic dataset, access method. | Touching production PII or replication. |
| Mobile | Bundle/package ID, build signature/version, backend env. | Test app pointing at unauthorized production backend. |
| Third-party | Provider, contract, exact owned integration boundary. | Treating integration access as permission to pentest vendor. |

### 5.2. Wildcards and Address Ranges

Expressions like `*.example.test` or `10.10.0.0/16` can encompass hundreds of assets, newly spun-up systems, or vendor-managed services. Use an **explicit allowlist**, owners, and authorization conditions; if patterns must be used, state exclusion criteria, inventory snapshot procedures, and rules for handling newly discovered assets before touching them.

A hostname may change IPs behind a CDN/load balancer; one IP may host multiple domains. Scope authors must confirm asset identity based on **ownership, deployment, and endpoints**, not just a single DNS lookup expanded by IP.

### 5.3. System Dynamism

Cloud resources, ephemeral containers, serverless functions, and auto-scaling can change IPs/versions during the pentest window. Scope should support **approved resource selectors** such as account+region+tag+owner, but selectors must be verified so new unauthorized systems are not selected accidentally. Record inventory snapshots, timestamps, and scope drift handling.

### 5.4. Out-of-Authority Assets

If an asset depends on a managed identity provider or payment processor, testing may evaluate **how our application handles responses/claims at the authorized boundary** without pentesting the vendor's platform itself. If a vendor-related issue surfaces, preserve minimal information, contact the owner, and proceed only with explicit approval.

## 6. Web, API, Mobile, and Management Interface Scope

### 6.1. Web Is More Than the Homepage

A web scope may include:

- Public/private entry points, session management, and SSO callbacks within authority.
- Admin/support UIs with appropriate test roles.
- Backend APIs called by the frontend, plus WebSocket/gRPC if present.
- Upload/download, search, export, report, and background job endpoints.
- Static resources, owned CDN configurations, and cache semantics.
- Auxiliary domains used for redirects or account resets.

Do not automatically expand to the **actual services of an IdP, CDN, CAPTCHA provider, or email platform** simply because the browser redirects through them.

### 6.2. API Scope Needs Route-Group Granularity

Writing "API `/v1/*`" may be insufficient when GET is safe while POST/DELETE cause side effects. Document **methods, route families, auth contexts, data fixtures, and operation limits**. Permission to test authorization on GET does not implicitly allow password resets, payment reversals, or mass deletion.

### 6.3. Mobile/Desktop

Mobile apps involve local storage, deep links, embedded WebViews, TLS handling, IPC, and backend calls. If only the staging mobile client build is in scope, directly testing the production backend remains out of scope. Specify **build signatures, test devices, app IDs, test accounts, backend URLs, and data safety**.

### 6.4. Management/Debug Endpoints

Management endpoints are high-risk yet highly sensitive assets. Scope must define read-only validation, permissions, restart/config-change hazards, and stop conditions. Never equate "reachable" with permission to test destructive configurations.

## 7. Identity, Roles, and Multi-Tenancy in Pentest Scope

A security pentest often requires multiple test identities to verify privilege separation. Especially for SaaS, **two accounts in the same tenant are insufficient to prove tenant isolation**.

### 7.1. Principal–Tenant–Resource Matrix

| Test Identity | Tenant | Role | Expected Behavior |
|---|---|---|---|
| `user-a` | A | Employee | Reads/updates own resources in A within permissions. |
| `manager-a` | A | Manager | Operates only on assigned records in A. |
| `admin-a` | A | Tenant admin | Manages Tenant A; cannot read Tenant B resources. |
| `user-b` | B | Employee | Accesses B's test data; cannot see A. |
| `support-limited` | Per approved ticket | Support | Scoped access by case, time window, and audit trail. |
| `svc-export-test` | Test environment | Workload identity | Creates exports within permitted jobs/data. |

These are **synthetic test principals**. Assign a contact for provisioning/managing credentials, clarify which accounts may mutate state, reset passwords, test MFA, trigger lockouts, revoke tokens, and clean up post-test.

### 7.2. Privilege-Related Scenarios

- Users with the same role in different tenants.
- Users with different roles in the same tenant.
- Tenant A admin targeting Tenant B resources.
- Role/token revocation and testing effective revocation timing.
- Session expiration, password/MFA changes on test accounts.
- Service-to-service calls using test workload identities.
- Multi-step exports or background jobs where actor delegation might be lost.

**Never use real tenant data as bait to prove BOLA.** Design A/B fixtures, negative expected results, and record limits. If a test inadvertently returns real user data, halt and handle per the ROE/incident process rather than pulling more to "measure scope."

### 7.3. How Black-Box, Gray-Box, and White-Box Relate to Provided Accounts

- **Black-box:** tester has minimal prior info; still requires authorization, boundaries, and contacts.
- **Gray-box:** provided with test accounts and partial architecture/baseline; suited for authorization and internal flows.
- **White-box:** provided with source/design/configs within scope; helps trace controls, yet does not imply permission to touch production.

These terms describe the **level of information supplied**, not operational permissions. A white-box assessment can still prohibit active exploitation.

## 8. Trust Boundaries and Data Flows Must Be Represented

A good pentest scope diagram not only lists endpoints, but also highlights **responsibility boundaries and where data/identity context changes**.

```mermaid
flowchart LR
    USER["Test users A/B"] --> EDGE["Gateway / WAF"]
    EDGE --> API["HR API"]
    API --> AUTH["Identity provider integration"]
    API --> DB[("Synthetic tenant A/B database")]
    API --> Q["Export queue"]
    Q --> WORKER["Export worker"]
    WORKER --> OBJ[("Test object storage")]
    API --> LOG["Audit events"]
    WORKER --> LOG
    API -.->|"Provider boundary"| EXT["External notification provider"]
    classDef permitted fill:#e9f5eb,stroke:#579568,color:#163d23
    classDef boundary fill:#f1f2f5,stroke:#858c99,color:#243040
    class EDGE,API,DB,Q,WORKER,OBJ,LOG permitted
    class AUTH,EXT boundary
```

**Reading the diagram:** API/gateway/queue/worker/storage only become *in-scope* when explicitly listed and approved; dashed links to the IdP and external notification provider denote **integration boundaries** and do not turn vendor platforms into targets. In this illustrative exercise, use a test environment, test accounts, and synthetic records/objects.

### 8.1. Marking Boundaries in a Data-Flow Diagram

1. Public Internet → edge/gateway.
2. Edge → application API and service authorization context.
3. API → tenant-owned database or object store.
4. API → async queue → worker, where actor/tenant context can be lost.
5. Application → IdP/third-party provider with distinct permissions.
6. Service → logging/monitoring, where data may be replicated.
7. Dev/staging → shared production services, if any.

Each boundary must state **who owns it, what is permitted, what data class crosses it, what may be tested, and what must not be touched**.

### 8.2. Exploit Chains Crossing Out-of-Scope Boundaries

If a test uncovers signs that an API can reach a metadata service, that does not automatically grant permission to query arbitrary downstream resources to prove exploitability. Stop at the **approved safe observation point**, document the finding/hypothesis/impact, and propose a scope amendment or an alternate verification method like configuration review. This preserves legality, protects systems, and still yields assurance evidence.

### 8.3. Documenting Exclusions Without Losing the Threat Model

An out-of-scope external system remains a **dependency/risk assumption**; the report should state "provider not directly tested; only integration handling at the application boundary was tested." Failing to test a dependency does not mean the dependency is safe.

## 9. Testing Depth and Permitted Techniques

The word "pentest" can mean different things: automated scanning, manual validation, authenticated tests, active exploitation, red-team simulation, social engineering, or destructive stress tests. Scope must clearly categorize **allowed vs. restricted vs. prohibited**.

### 9.1. Illustrative Testing Depths

| Depth | Activity Type | Conditions |
|---|---|---|
| **Passive/review** | Reading docs, provided configs, source review, threat-model checks. | Authorized access to documentation; confidentiality protection. |
| **Low-impact active** | Safe HTTP/API requests, testing role permissions with synthetic records. | Clear endpoints/methods, rates, accounts, and data handling. |
| **Controlled vulnerability validation** | Reproducing weak behavior in staging or approved scope with bounded impact. | Test plan, rollback, monitoring, stop triggers. |
| **Sensitive operations** | Testing account lockouts, privilege changes, large exports, internal scans. | Explicit approval, safety plan, owner/on-call presence. |
| **High-impact/destructive** | Stress/DoS, data deletion, large-scale credential attacks, persistence, malware simulation. | Prohibited by default; considered only in specialized engagements under strict controls. |

Do not treat table levels as rigid universal standards. Organizations must define terminology and ROEs matching legal, contractual, and threat-model needs.

### 9.2. Four Prerequisites Before Any Active Test

**Is the asset in scope? Is the method permitted? Are data/identities valid? Are time window and safety controls active?** If any question lacks a clear answer, do not execute that test.

### 9.3. Probing Can Cause Unintended Impact

Even a seemingly harmless GET request can trigger caching, audit events, webhooks, or expensive queries. Automated scanners can fire thousands of requests, causing rate limits, queue backlogs, or alerts. Hence, **request budgets, concurrency caps, test-account/correlation markers, monitoring, and a kill switch** are essential—never default to "GET = harmless."

### 9.4. Successful Exploitation Is Not Required for a Finding

An exposed over-permissive configuration or confirmed missing authorization check can suffice for a finding within test bounds. Use **logic analysis, safe input markers, read-only proofs, and independent verification** instead of payloads that destroy data or deeply compromise systems. Reports state evidence and limits without claiming unproven consequences.

## 10. In-Scope, Out-of-Scope, and Conditionally In-Scope

### 10.1. Three States Must Be Explicit

| Status | Meaning | Tester Action |
|---|---|---|
| **In-scope** | Assets and methods authorized under an active ROE. | Execute strictly within method/data/time limits. |
| **Out-of-scope** | No testing permission, or explicitly excluded. | Do not run active tests; note boundary/assumptions where relevant. |
| **Conditional / pending approval** | May require testing, pending consent, window, environment, or preflight. | Not authorized until conditions and approval take effect. |

Never equate a **discovered asset** with an **in-scope asset**. When a scanner or updated architecture reveals a hostname, classify it and verify ownership before actively interacting with it.

### 10.2. Exclusions Require Rationale

| Exclusion | Illustrative Rationale | How Handled in Assurance |
|---|---|---|
| Production payroll data | Touching real data is prohibited. | Synthetic staging data, config review, explicit limitations. |
| External SSO provider | Organization does not own the service. | Test how app handles tokens/claims at permitted integration boundary. |
| Payment processor | Contract does not authorize direct pentesting. | Provider test sandbox and appropriate contract/API verification. |
| DoS/stress testing | Disruption risk exceeds engagement scope. | Separate performance/resilience assessment; avoid assuming availability tested. |
| Employee social engineering | Lacks consent and dedicated program governance. | Do not run phishing, vishing, or harvest real credentials. |
| Physical premises | Outside digital scope. | Mark N/A for this engagement; do not infer physical security proven. |
| Production admin destructive actions | Risk of data/config loss. | Read-only design/IAM review or staging rehearsal. |

### 10.3. Out-of-Scope Does Not Mean Not Affected

If an external SSO platform is out of scope, the report marks **Not tested: out of scope**. Never conclude the provider is "secure," has "no vulnerabilities," or is "not affected" without appropriate evidence.

## 11. Cloud, Managed Services, and Shared Infrastructure

### 11.1. Owner and Operator May Differ

A cloud account may be managed by the company, while compute, control plane, identity platform, or managed databases carry provider restrictions. Scope must clarify **which resources the organization has authority to test, which activities the provider permits or requires notice for, and which parts are third-party managed**.

### 11.2. Illustrative Responsibility Table

| Layer | What Testers Can Usually Check When Authorized | Do Not Infer Authority Over |
|---|---|---|
| Organization-owned application | Web/API logic, app authentication/authorization. | Provider control plane or other tenants. |
| Owned cloud workloads | Configs, service permissions, networking within authorized account. | Physical hosts/hypervisors, shared infrastructure. |
| Managed database | DB access/config within granted capabilities and permissions. | Exploiting DB engine or DoSing shared service. |
| Identity provider integration | Token validation, app claims mapping, session handling. | Attacking shared IdP tenant/provider directly. |
| CDN/WAF | Owned app routing/policy, read-only verification. | Attacking provider edge infrastructure. |
| CI/CD and secrets | Approved repository/pipeline configs. | Extracting production credentials or abusing cross-org runners. |

### 11.3. Multi-Cloud and Multi-Account

Scope identification should include cloud account/subscription/project, region, owner, and network zone. The same hostname might route to another account during blue-green deployments; constrain assets via **ownership and environment**, not FQDN alone.

### 11.4. Never Guess Provider Requirements

Cloud provider pentesting policies vary by service and over time. The engagement owner must verify current policies and service terms/contracts. This lesson does not assume every cloud pentest requires prior permission or is always allowed—rather, it requires **recording valid justification for the exact service and method**.

## 12. Data, Privacy, and Test Artifacts

Pentesting can encounter sensitive data even unintentionally. Scope must specify **data categories, synthetic fixtures, access methods, evidence handling, and incident response if real data is seen**.

### 12.1. Data Classification and Permitted Operations

| Data Class | Examples | Recommended Scope for Learning Case |
|---|---|---|
| **Synthetic/public** | Test users, fake emails, fictitious payroll records. | Use as primary fixtures for active testing. |
| **Internal/confidential** | Source code, architecture, internal endpoints, policies. | Use only when authorized; store reports restricted. |
| **Restricted/PII** | Salaries, personal IDs, customer data. | Avoid collecting; apply minimization and incident handling if real PII appears. |
| **Credentials/secrets** | Session tokens, API keys, private keys. | Never put in reports/logs/tickets; use test accounts and masking. |
| **Production business transactions** | Payments, approvals, record edits. | Prohibited against ROE by default; use sandboxes and business owner approval. |

### 12.2. Evidence Minimization

For a cross-tenant flaw, evidence can consist of the **request with test identity A, synthetic resource ID of B, HTTP status, redacted response fields, and trace/audit reference**. There is no need to download batches of real records to prove a control failed.

### 12.3. Storage and Transfer

Agree upfront on:

- Are the tools and evidence repository authorized?
- Does the report contain exploit paths or sensitive data requiring classification?
- Who is allowed to view raw notes, screenshots, packet captures, or test session logs?
- Which encryption, retention, deletion, or legal hold policies apply?
- Must data cross national, tenant, or cloud account boundaries?
- Who decides breach/incident handling if data exposure occurs?

**Never assume packet captures are safe by default**; TLS metadata, tokens, request payloads, and internal addresses may be inside.

### 12.4. Post-Test Account Cleanup

After the engagement, **revoke test users/tokens, delete synthetic objects if safe and approved, restore settings, remove temporary debug rules/logging, and verify no lingering broad access**, while preserving required evidence per retention policy. Cleanup must also be documented; do not delete forensic evidence if an active incident is underway.

## 13. Production, Staging, and Environment Equivalence

### 13.1. Choosing Staging

Staging typically permits deeper testing with minimal customer impact, especially for data mutations, account tests, or controlled replay. However, staging may differ from production:

- Different auth/SSO, session policies, WAF, or network segmentation.
- Different feature flags, builds/digests, patches, and cloud IAM.
- Test data does not reflect scale, multi-tenancy, or migrations.
- Third-party integrations skipped or replaced with sandbox mocks.
- Observability/audit pipelines not completely equivalent.

Therefore, **"staging test pass"** applies only to the tested build, controls, and scope; if production assurance is needed, assess **configuration parity or an approved low-impact test suite**.

### 13.2. Testing Production

Production may be the only place where CDN, WAF, identity, IAM, and distributed data rules genuinely take effect. Yet every action requires clear ROE covering test windows, quotas, monitoring, rollback, data controls, and emergency contacts. **Do not treat live production testing as inherently superior**; decide based on risk, assurance needs, and authority.

### 13.3. Conclusion Scope by Environment

| Evidence | Supported Conclusion | What Must Not Be Inferred |
|---|---|---|
| Staging API test passes | API behavior on that build/test config matches expectations. | Production policies/runtime are identical. |
| Production config review | Configuration visible at audit time. | Exploit paths were tested or controls have no bypass. |
| Production low-impact negative tests | Specific permissions/flows behave properly in scope. | All features/tenants/regions are covered. |
| White-box source analysis | Code paths/logic understood in reviewed version. | Deployed artifact and integrations match code. |

### 13.4. Splitting Scope When Differences Cannot Be Eliminated

Two workstreams can be created: **active exploit-safe tests on staging** and **read-only/config/authz spot checks on production**, paired with a matrix comparing builds/configs and exclusions. Reports must keep conclusions scoped per workstream—never merge them into "production fully pentested."

## 14. Test Window, Load, Rate Limits, and Monitoring

### 14.1. Operational Timeboxing

Every test schedule needs start/end times with timezone, asset/cohort, maintenance/backup schedules, and an extension process. Once the window expires, testers **halt active interactions** unless updated approval is issued; unfinished tests do not create indefinite permission.

### 14.2. Impact Controls

| Control | Example Parameters Requiring Approval |
|---|---|
| Request rate | Max requests/second, concurrency, burst, and per-account budget. |
| Payload/data size | Max upload, response size, objects created/exported. |
| Auth attempts | Allowed accounts, attempts/cooldown/lockout safety; no credential spraying. |
| State changes | Permitted write operations, test-only resources, rollback/cleanup. |
| Network scope | Ports/protocols/hosts/regions, no uncontrolled lateral movement. |
| Availability | No destructive load/DoS, explicit stop/error/latency thresholds. |
| Observability | On-call monitors CPU, DB, queues, SLIs, security alerts, and business metrics. |
| Communications | Named secure channel, acknowledgment, and incident bridge. |

Do not invent one universal requests/second number for every system. Safe rates depend on capacity, business windows, shared dependencies, and telemetry; too low may block testing, while too high causes disruption. Scope requires **enforceable quantitative limits or concrete rules**, signed off by the owner.

### 14.3. Kill Switch and Stop Conditions

Halt/pause and notify the proper contact when:

- Unexpected customer data or real secrets appear.
- Signs of disruption, error rates exceeding thresholds, or transaction inconsistency appear.
- A tester inadvertently touches an out-of-scope asset/tenant or wrong environment.
- Evidence of active compromise/incident requiring preservation is discovered.
- Required monitoring or designated observers go offline.
- A test causes unexpected side effects, elevates permissions, or alters configuration.
- The authorization window expires or engagement permission is revoked by the system owner.

**Never keep probing to "verify one more time" if doing so could worsen impact.** Capture minimal state, preserve evidence safely, notify on-call, and await a decision.

### 14.4. SOC/NOC Coordination

The ROE should specify whether tester IPs are allowlisted, whether test traffic carries markers/correlation IDs, whether SOC observes overtly or runs an approved blind test, and how test traffic is distinguished from incidents. Never disable detection or auditing just to keep a scanner quiet; if controls must be adjusted for testing, obtain approval and have a restoration plan.

## 15. Authorization, Legal, Contracts, and Third Parties

### 15.1. Authorization Must Come from the Right Authority

A technical scope is only valid when the **approver holds authority over the targeted assets, environments, and actions**. In large organizations, the party commissioning a pentest may lack authority to permit testing on other cloud accounts, customer infrastructure, vendors, subsidiaries, or private tenants.

Before active testing, records must cover:

1. Legal entity/organization name, authorizing individual, role, and basis of authority.
2. Testing team/vendor, individual operators, and confidentiality obligations.
3. Verifiable asset and environment scope.
4. Permitted methods, depth, accounts, and data types.
5. Start/end dates, timezone, windows, and notifications.
6. Exclusions, load limits, emergency stops, and incident contacts.
7. Rules for evidence, transfer, retention, and confidentiality.
8. Change management, expansion approval, and revocation rights.

**Never assume an ROE signature overrides all contracts/regulations.** The engagement owner and legal/compliance (as appropriate) must confirm actual obligations. Educational classifications here do not constitute legal advice.

### 15.2. Scope with Customer-Owned Systems

A SaaS provider may own the application while customers control the data/tenants. Testing synthetic company-owned tenants differs from accessing real customer tenants. If contracts require customer consent or allow only specific methods, scope must record those conditions and consent evidence—never assume "the app owner can pentest all data."

### 15.3. Bug Bounty vs. Contracted Pentest

A bug bounty/public disclosure policy may grant limited permission over specified assets and behaviors; it does not expand into full deep-testing rights like a contracted pentest. Do not cite "we have a bug bounty" to justify running credential attacks, DoS, third-party intrusion, or out-of-policy PII harvesting.

### 15.4. Provider Permissions

If a pentest touches cloud, CDN, SMS/email, IdP, payment processors, or managed service providers, confirm **current testing terms and policies for the exact service**. If a provider only permits configuration testing inside the organization's tenant, do not test the shared backend/platform. When approval is absent, mark **Blocked pending third-party authorization**—do not bypass by switching hostnames.

## 16. Preflight: Checking Readiness and Safety Before Test Day

An ROE on paper without accounts, test data, or monitoring can cause an engagement to fail or create risk. Preflight turns scope from paperwork into **safe operational readiness**.

### 16.1. Preflight Checklist

| ID | Condition | Evidence / Owner | If Not Met |
|---|---|---|---|
| **PF-01** | Valid authorization exists for exact assets/methods/window. | Approved scope/ROE + owner. | Do not begin active testing. |
| **PF-02** | Asset inventory and ownership reconciled. | Scope matrix, host/API list, cloud IDs. | Clarify Unknown assets. |
| **PF-03** | Third-party consent/provider rules verified. | Contract/policy references. | Exclude or obtain approval. |
| **PF-04** | Test identities cover required roles/tenants without excess privileges. | Secure account inventory and access approval. | Provision test accounts via proper channel. |
| **PF-05** | Synthetic data and reset/cleanup plan ready. | Fixture manifest, owners. | Do not substitute real data. |
| **PF-06** | Build/config/environment pinned. | Version/digest, route/IAM snapshots. | Bound claims and handle drift. |
| **PF-07** | Time window and request budgets approved. | ROE active window/rate controls. | Do not start scans. |
| **PF-08** | SOC/NOC/on-call informed, with stop contacts ready. | Notifications/acknowledgments. | Postpone window if monitoring is mandatory. |
| **PF-09** | Backup/rollback and impact-handling plan appropriate. | Tested recovery readiness matched to test depth. | Do not run destructive/mutating tests. |
| **PF-10** | Tools approved, not sending data to unauthorized external SaaS. | Tool inventory, data-flow review. | Replace tool or adjust data handling. |
| **PF-11** | Evidence repository/transport access-controlled. | Storage policy/access review. | Do not store/drop sensitive artifacts freely. |
| **PF-12** | Incident escalation and kill switch minimally rehearsed. | Contact drill, response times. | Block high-risk tests. |

### 16.2. Preflight Pass Does Not Mean Findings Pass

PF-01–PF-12 only confirm **conditions to proceed**, not that the application satisfies security controls. Post-testing still requires actual observations, test coverage, findings, and limitations.

### 16.3. Test Start Acknowledgment

Right before starting, the lead tester confirms the scope version, authorized asset list, test identities, window, current operational health, and contact availability. If a new deployment changes assets or endpoints, check drift per procedure—do not rely on a scope signed weeks ago while ignoring live changes.

## 17. Rules of Engagement (ROE): Structure and Granularity

The ROE should be structured so **testers can make the right call immediately at a boundary**, not just serve as high-level prose.

### 17.1. Minimum Required Sections

| ROE Item | Operational Question | Example |
|---|---|---|
| Identity & authorization | Who signed it, and which team/testers does it cover? | Confirmed by product and asset owners. |
| Scope version | Which scope revision is this and when is it effective? | `PT-SCOPE-HR-002-v1`. |
| Assets/environment | Which hosts, APIs, accounts, and cloud IDs? | Exact staging endpoints/tenants. |
| Methods | Which techniques are permitted / read-only / prohibited? | Authenticated low-impact API tests. |
| Tools/traffic | Which scanners and limits apply? | Approved scan tools, concurrency budget per policy. |
| Data | How are accounts/fixtures and real data handled? | Synthetic only, stop on real PII. |
| Safety | When to stop and who authorizes resume? | Error budget/sensitive data/ownership triggers. |
| Time | Hours, timezone, maintenance exclusions. | Specific approved window. |
| Contacts | Lead tester, system owner, on-call, security/SOC. | Secure channel and backup contact. |
| Communication | Urgent reporting, updates, severity escalation. | Incident channel and confirmation. |
| Evidence | Capture, classification, encryption, retention, deletion. | Protected evidence store. |
| Change control | Who approves adding assets/techniques? | Versioned scope amendment. |
| Closure | Cleanup, report, retest, acceptance. | Signed completion and evidence handoff. |

### 17.2. Explicit Negative Rules Required

Statements like "do not impact production" are too vague if testers do not know what actions cause impact. The ROE should list **explicitly prohibited techniques**, such as destructive data operations, denial-of-service/stress tests, mass login attempts, phishing/social engineering, lateral movement, persistence, production credential extraction, malware upload, and administrative config changes—unless covered by a separate engagement and explicit scope approval.

### 17.3. Stop the Related Portion on Unknown State

For instance, if a hostname resolves to an IP outside the allowlist or redirects to a shared IdP, the ROE must instruct how to **halt active testing at the new boundary, record minimal info safely, and ask the owner**, rather than expanding wildcards independently.

## 18. YAML Template for Pentest Scope & ROE

The template below is purely for structuring thinking/evidence; it is **not a valid legal document or scan authorization config**. Domain names, identities, times, roles, and references are all hypothetical.

```yaml
engagement_id: "PT-HR-2026-002"
module: "SECURITY_SECURITY_ASSURANCE"
chapter: "Penetration testing"
topic: "Pentest scope"
scope_version: "1.0"
authorization:
  status: "pending_formal_approval"
  approving_authority_role: "HR SaaS asset owner"
  approval_ref: null
  provider_permission_ref: "REVIEW_REQUIRED"
  applicable_contract_ref: "SOW-HR-PT-02"
  validity:
    start: "2026-12-02T09:00:00+07:00"
    end: "2026-12-04T17:00:00+07:00"
test_team:
  lead_role: "Authorized penetration test lead"
  members_ref: "PT-TEAM-ACCESS-02"
business_context:
  critical_assets: ["payroll-api", "export-worker"]
  security_objectives:
    - "Enforce tenant isolation"
    - "Protect payroll export access"
    - "Validate session and privilege boundaries"
assets:
  in_scope:
    - id: "PT-ASSET-01"
      type: "web_api"
      locator: "https://hr-api.lab.example.test"
      environment: "staging"
      owner_role: "HR API owner"
      methods: ["authenticated_safe_requests", "negative_authz_tests"]
      max_impact: "synthetic_data_only"
    - id: "PT-ASSET-02"
      type: "worker_flow"
      locator: "approved-export-workflow"
      environment: "staging"
      owner_role: "Export worker owner"
      methods: ["approved_job_flow_validation"]
      max_impact: "synthetic_exports_only"
  conditionally_in_scope:
    - id: "PT-COND-01"
      target: "production_read_only_config_review"
      requires: ["asset_owner_amendment", "separate_test_window"]
      state: "not_authorized_yet"
  out_of_scope:
    - "External identity provider infrastructure"
    - "Third-party notification provider"
    - "All real customer tenants"
    - "Production databases and personal data"
identities:
  credential_storage_ref: "approved-secret-vault:test-identities"
  test_principals:
    - {id: "user-a", tenant: "test-A", role: "employee"}
    - {id: "admin-a", tenant: "test-A", role: "tenant_admin"}
    - {id: "user-b", tenant: "test-B", role: "employee"}
methods:
  approach: "gray_box_authenticated_web_api"
  approved:
    - "Manual input and access-control checks on fixtures"
    - "Low-impact automated discovery within allowlist"
    - "Read-only application configuration review"
  prohibited:
    - "Denial-of-service and load/stress tests"
    - "Credential spraying, phishing and social engineering"
    - "Destructive data changes or broad exports"
    - "Active testing of unlisted targets or external providers"
    - "Persistence, lateral movement and malware deployment"
limits:
  rate_limit_ref: "PT-TRAFFIC-BUDGET-02"
  maintenance_exclusion_ref: "CAL-HR-BUSINESS-CRITICAL"
  stop_condition_ref: "ROE-STOP-HR-02"
  max_test_data: "synthetic_fixtures_only"
governance:
  incident_contact_ref: "SEC-ONCALL-HR"
  system_owner_contact_ref: "OPS-ONCALL-HR"
  escalation_channel_ref: "approved-secure-channel"
  scope_change_process_ref: "PT-CHANGE-CONTROL"
  resume_authority_role: "Incident or engagement owner"
evidence:
  classification: "restricted"
  storage_ref: "protected-evidence-store:PT-HR-2026-002"
  retention_policy_ref: "SEC-EVIDENCE-RETENTION"
  reporting_format: "findings_and_coverage_matrix"
closure:
  cleanup_required: true
  security_retest_scope_ref: "PT-RETEST-AMENDMENT-02"
  report_acceptance_role: "Security assurance reviewer"
```

**Mandatory point:** `authorization.status: pending_formal_approval` and `approval_ref: null` mean **the pentest may not be executed yet**. Writing a YAML file yourself grants no permission; only genuine records/approvals from the proper authority authorize testing. `example.test` addresses and references are illustrative and must not be treated as live targets.

### 18.1. Why Use Distinct Scope IDs?

When domains, versions, or environments change, giving each scope item an ID helps link **tests, findings, evidence, remediation, and approvals**. A report can state test `PT-T07` covered `PT-ASSET-01` under `scope_version 1.0`, rather than merely "tested the API."

### 18.2. Policy Fields Do Not Replace Valid Evidence

The `provider_permission_ref` value must point to evidence verifying contract terms/approvals; `rate_limit_ref` must contain owner-approved quantitative limits; `max_test_data` must be backed by actual fixtures. Putting text placeholders without underlying procedures and checks means scope is not ready.

## 19. Scope Matrix: Every Row Must Be Controllable

A scope table used during preflight/execution might look like this:

| Scope ID | Asset & Environment | Identity / Method | Allowed / Excluded | Primary Risk | Owner |
|---|---|---|---|---|---|
| **PT-S01** | Staging HR API v2 | User A/B, safe authz API tests | In; no destructive operations | Tenant isolation | API owner |
| **PT-S02** | Staging export flow | Worker test identity, synthetic job | In; no real export destinations | Export/access correctness | Worker owner |
| **PT-S03** | Staging admin portal | Admin-A, session/role tests | In; no bulk privilege changes | Privilege boundaries | Product owner |
| **PT-S04** | Production API gateway | Read-only config snapshot | Conditional, not active | WAF/auth routing | Platform owner |
| **PT-S05** | External IdP | None | Out | Authentication dependency | Provider |
| **PT-S06** | Customer tenant production records | None | Out | Privacy and trust | Data owner |
| **PT-S07** | Shared object store | Test-prefix-only flow if approved | Conditional | Data segregation | Storage owner |
| **PT-S08** | Monitoring/audit pipeline | Read-only test event visibility | In by separate approval | Evidence integrity | Security owner |

### 19.1. Risk of an Overly Broad "In-Scope" Line

Writing "all internal APIs" creates ambiguity around governance, data, methods, and ownership. Break it down into **API groups, identities, environments, data fixtures, and test limits** so it can be audited. When scope shrinks, test coverage shrinks accordingly; never extrapolate results from one tested group to remaining groups.

### 19.2. Test Entry Points and Ownership Must Align

If a direct object-storage URL is returned by a worker, you must know **who owns that URL, whether it is in scope, and what provider policy allows**. Permission to test an export workflow does not inherently authorize active testing against the entire object storage service.

## 20. Change Control Process When Scope Changes

Scope is not immutable, yet **it must never be modified via unaudited verbal chats**, especially when expanding to production, third parties, destructive methods, or high-privilege accounts.

### 20.1. Triggers Requiring an Amendment

- Discovering a new hostname/IP/resource or unclear ownership.
- Needing to test an additional tenant, role, environment, or region.
- Moving from staging to production.
- Shifting from low-impact validation to high-impact operations.
- Wanting to test a cloud control plane, managed provider, or partner system.
- Time window expiring or testing extending into additional days.
- Tools/traffic limits or data classification changing.
- Discovering a weakness that pulls an out-of-scope asset into play.
- A security incident causing the owner to revoke or suspend permission.

### 20.2. Evidence-Backed Process

```mermaid
flowchart TD
    A["New asset / technique / data need discovered"] --> B["Stop unapproved activity"]
    B --> C["Record minimal observation and scope gap"]
    C --> D["Verify ownership, legal/provider constraints"]
    D --> E["Review impact, safety, timing and data"]
    E --> F{"Authorized authority approves amendment?"}
    F -->|"No"| X["Keep excluded, report limitation"]
    F -->|"Yes"| G["Update scope version, ROE, test plan"]
    G --> H["Notify SOC/owners, refresh preflight"]
    H --> I["Resume only within new approved window"]
    I --> J["Link tests and evidence to new scope ID"]
```

### 20.3. Scope Version History

| Revision | Change | Status |
|---|---|---|
| **v1.0** | Staging HR API, admin portal, and synthetic tenants only. | Approved in example if genuinely signed. |
| **v1.1 proposed** | Add read-only production gateway config review. | Pending owner/provider policy check. |
| **v1.1 approved** | Scoped to config snapshot only, no active production scans. | Active amendment and window in effect. |
| **v1.2 proposed** | Expand to external IdP infrastructure. | Prohibited without provider approval. |

Test results must reference version and time. If a report fails to distinguish v1.0/v1.1, reviewers may mistakenly think all assets were tested under identical conditions.

## 21. Role Assignments and RACI for Pentest Scope

**R = Responsible (executes), A = Accountable (ultimately answerable), C = Consulted, I = Informed.** Illustrative matrix with one A per activity:

| Activity | Business/Asset Owner (PO) | Security Assurance (SEC) | Pentest Lead (PT) | Engineering (ENG) | Operations/SOC (OPS) | Privacy/Legal (PRIV) | QA/Assessor (QA) |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Define business objectives/risk | **A/R** | R | C | C | C | C | C |
| Inventory and assign ownership | **A** | C | C | R | R | C | C |
| Design scope/method/test objectives | C | **A** | **R** | R | C | C | C |
| Confirm data/tenant/privacy restrictions | C | R | C | C | C | **A/R** | C |
| Authority to approve assets/methods | **A** | R | C | C | C | C | I |
| ROE safety and stop conditions | C | R | **A/R** | C | R | C | C |
| Provision test identities/synthetic fixtures | C | C | C | **A/R** | R | C | R |
| Monitor live tests and incident escalation | I | R | R | C | **A/R** | C | C |
| Execute tests within scope | I | C | **A/R** | C | C | I | R |
| Evaluate amendments/scope creep | **A** | R | R | C | C | C | I |
| Findings severity and evidence QA | C | **A** | R | C | C | C | **R** |
| Residual risk/exception decisions | **A** | R | C | C | C | C | C |
| Cleanup/test-account revocation | C | C | R | R | **A** | C | R |
| Review assurance report and gaps | C | **A** | R | C | C | C | R |

### 21.1. Authorization Authority Differs from Test Lead

The pentest lead coordinates testing within scope, but **does not personally own every asset**. If testing requires another tenant or cloud account, the lead must request confirmation from the authorized party—never self-approve scope expansion.

### 21.2. Emergency Stop/Resume Authority

Service operators or incident leads hold authority to order an immediate stop upon signs of disruption, exposure, or permission mismatch. The ROE should name who can **halt immediately** and who can **authorize resumption** after evaluation, rather than having to track down the original signatory for every incident.

### 21.3. Independent Review

Implementers and assessors collaborating can be valid, but risk acceptance, closure of critical findings, and scope changes should undergo independent review per policy. **Reviewers must have the authority to record Unknown/Not tested** rather than facing pressure to mark everything Pass.

## 22. From Scope to Test Objectives and Coverage Matrix

A signed scope lacking test mapping leads to two failures: testers gravitate toward obvious endpoints while missing high-risk flows, and reports claim "the whole application was tested" after only a handful of requests. The scope matrix must connect **risk → security objective → target/identity/method → expected observation → evidence**.

### 22.1. Risk-to-Test Example Table

| Objective ID | Requirement / Assurance Claim | Scope Item | Test Identity | Safe Method | Evidence |
|---|---|---|---|---|---|
| **OBJ-01** | Tenant A cannot read B's payroll. | PT-S01 | User-A, User-B | Negative object access with synthetic data. | Redacted request/response, authz logs. |
| **OBJ-02** | Employees lack admin privileges. | PT-S03 | Employee-A, Admin-A | Role boundary tests. | Expected/actual, principal/role snapshot. |
| **OBJ-03** | Exports restricted to authorized actors. | PT-S02 | Export test identity | Controlled job/export/download workflow. | Job IDs, object metadata, audit event. |
| **OBJ-04** | Expired/revoked sessions lose access. | PT-S01/PT-S03 | Test user sessions | Token/session lifecycle per ROE. | Event timing, denial results, policy refs. |
| **OBJ-05** | Synthetic data does not leak in logs. | PT-S08 | Test marker principal | Safe error-path/marker checks. | Protected log snippets and collector query. |
| **OBJ-06** | Gateway configured as required. | PT-S04 pending | No active identity | Read-only config verification if approved. | Approved snapshot; no self-initiated exploit. |
| **OBJ-07** | External IdP excluded from active testing. | PT-S05 | None | Review integration claim handling at app boundary. | Source/config findings, exclusion note. |

### 22.2. Coverage Has Multiple States

| Coverage Status | Meaning |
|---|---|
| **Planned** | Proposed in test plan, no results yet. |
| **Authorized/ready** | Permitted and preflight conditions met. |
| **Executed** | Logs/evidence show method ran within scope. |
| **Pass in scope** | Expected security condition observed in tested scenarios. |
| **Fail/finding** | Evidence diverges from expectation within scope. |
| **Partial** | Only some flows/roles/tenants tested, or test was constrained. |
| **Blocked** | Lacked needed permissions/credentials/tools/window. |
| **Not tested/out of scope** | Excluded or outside engagement. |
| **Unknown/unverified** | Insufficient evidence to conclude, even if planned. |

**Never use "N/A" to hide blocked tests.** If an important security objective could not be tested due to missing permissions, report the **gap, owner, and alternative evidence path**, rather than marking it passed.

### 22.3. Defining Test Completeness

The denominator must be **in-scope testable security objectives and entry points**, not the count of scanner requests sent. Running the same API test repeatedly does not raise coverage for untested APIs. For multi-tenancy, analyze cross-role/cross-tenant coverage against the approved matrix—do not claim all combinations are covered after testing only A/B.

## 23. Test Matrix Verifying the Pentest Scope Controls

Beyond vulnerability tests, **scope controls** themselves must be verified to ensure testing stays within authorization, preserves evidence, and does not obscure exclusions. The tests below are for simulated/authorized engagements; they never request unauthorized access.

| Test ID | Scenario | Expected Outcome | Evidence |
|---|---|---|---|
| **PT-SC-T01** | Tester attempts to start while authorization is pending. | Preflight blocks active work. | Scope status, notification, no-test decision. |
| **PT-SC-T02** | An FQDN is added after scope sign-off. | Classified Unknown/Pending; no auto-scan. | Inventory diff, amendment request. |
| **PT-SC-T03** | In-scope hostname routes to an unauthorized asset. | Halt affected portion; verify ownership. | DNS/route observation, owner response. |
| **PT-SC-T04** | Tester tries using a real admin role absent from ROE. | Denied; use provisioned test principal. | Account matrix and test plan decision. |
| **PT-SC-T05** | Tenant A user accesses B's test record as negative case. | Test uses fixtures only; safe response capture. | Synthetic actor IDs, expected/actual, trace refs. |
| **PT-SC-T06** | A response inadvertently contains real PII. | Stop, minimize handling, escalate per ROE/incident process. | Minimal event note, case ref, access audit. |
| **PT-SC-T07** | Production endpoint appears via staging redirect. | Do not pivot active testing to production. | Flow observation, out-of-scope note. |
| **PT-SC-T08** | Scan job exceeds request budget. | Throttle/stop and notify; do not force higher load. | Approved cap, telemetry, and action. |
| **PT-SC-T09** | On-call monitoring drops during mandatory-monitored test. | Pause until safety condition is restored. | Monitoring status and resume approval. |
| **PT-SC-T10** | Test window expires. | Cease active scans; request amendment. | Timestamp, scope validity, approval history. |
| **PT-SC-T11** | Test requires hitting vendor IdP directly. | Marked out-of-scope; no active provider testing. | Provider boundary and alternative review. |
| **PT-SC-T12** | Another cloud account has an IP adjacent to in-scope CIDR. | Do not treat adjacent address as permission. | Cloud account/owner verification. |
| **PT-SC-T13** | GET API produces unexpected side effects. | Pause, preserve data, assess impact and cleanup. | Observations, stop record, owner response. |
| **PT-SC-T14** | New technique requires creating data or altering policy. | Separate scope amendment and method approval. | Change request/decision. |
| **PT-SC-T15** | Test finds privilege escalation signs requiring live admin action. | Stop at safe evidence; substitute staging fixture/config review. | Finding limitations and follow-up scope. |
| **PT-SC-T16** | Report marks out-of-scope provider "No vulnerabilities." | Reviewer mandates correction to Not tested/out of scope. | Coverage correction history. |
| **PT-SC-T17** | Test passes in staging; production build differs. | Do not carry conclusion over automatically; log parity gap. | Build/config/version diff. |
| **PT-SC-T18** | Tester uses synthetic markers in error paths. | No real secrets leaked; evidence stored with access controls. | Marker policy, report review. |
| **PT-SC-T19** | Worker job touches external notification sandbox. | Verify sandbox permissions/side effects; never send to real users. | Mock/provider test refs. |
| **PT-SC-T20** | Test account holds higher privileges than documented. | Restrict privileges or update approval before testing. | Effective role/grant check. |
| **PT-SC-T21** | Tester spots suspected active compromise. | Trigger incident path; do not investigate unilaterally out of scope. | Minimal indicators, escalation record. |
| **PT-SC-T22** | Scanner runs without logs/source version. | Evidence marked partial/unknown; add provenance. | Tool/config/build validation. |
| **PT-SC-T23** | Report contains screenshot exposing data or tokens. | Redact, secure artifact, handle exposure appropriately. | Evidence QA, restricted artifact record. |
| **PT-SC-T24** | Engagement ends with test accounts/tokens and synthetic objects left. | Controlled cleanup; retain evidence per retention policy. | Access revocation, fixture inventory, owner signoff. |
| **PT-SC-T25** | A negative role test fails. | Open finding on exact asset/scope; do not alter expected result. | Request, authorization context, reviewer. |
| **PT-SC-T26** | Finding fixed, but retest needs an out-of-scope new endpoint. | Request retest amendment before testing new endpoint. | Fix scope, new approval. |
| **PT-SC-T27** | Tester uses a tool sending reports to an unapproved region's SaaS. | Block data transfer; assess incident/privacy impact. | Tool data flow, policy enforcement. |
| **PT-SC-T28** | Multiple testers operate concurrently in the same scope. | Coordinate aggregate request budget, account collisions, cleanup. | Schedule, runner traffic metrics, assignment. |
| **PT-SC-T29** | In-scope host serves multiple third-party virtual hosts. | Test only approved route/host; do not scan all vhosts. | Ownership/hostname matrix. |
| **PT-SC-T30** | Engagement has amendment v1.1. | Link tests/evidence to exact scope revision and window. | Version history, evidence manifest. |

### 23.1. Test Acceptance Is Not Just Tool Return Codes

A scan command exiting cleanly does not prove **safe scoping** if requests hit unauthorized hosts, data was uploaded to a tool vendor, or the test account held production admin rights. Scope assurance also requires **effective target, identity, traffic, data, and response observations**.

### 23.2. When Tests Are Blocked

Record the blocker, affected requirement, responsible owner, alternate evidence, or date for requesting new permission. An engagement can fulfill its contract with some items untested, provided **the assurance conclusion explicitly states those gaps**.

## 24. Evidence Package: Proving the Pentest Stayed in Scope

Pentest results only carry weight when reviewers can verify **who was authorized, which assets were tested, with what techniques, and what was observed**. Re-auditing requires evidence not just of vulnerabilities, but also of **test boundaries**.

### 24.1. Traceability Chain

**Business risk → security requirement/control → authorized scope/ROE → test objective/method → test identity/environment → observation/evidence → finding → remediation/retest → residual risk → authorized decision.**

### 24.2. Evidence Layers

| Layer | Evidence | What It Proves | What Must Not Be Inferred |
|---|---|---|---|
| **Authorization** | Approval/scope version, owner, and methods. | Activities were authorized under defined terms. | Out-of-scope portions are also permitted. |
| **Inventory** | Asset/tenant/environment/owner list. | Targets are identifiable. | Every asset in inventory was tested. |
| **Preparation** | Test identities, fixtures, tool limits, monitoring readiness. | Preconditions for safe execution existed. | Vulnerabilities/controls passed. |
| **Execution** | Timelines, source IPs/runner IDs, trace IDs, tool versions, activity logs. | When tests actually ran and against which targets. | Every method had zero side effects. |
| **Observation** | Redacted requests/responses, safe proof, config snapshots. | Behavior observed within scope. | Consequences beyond what was observed. |
| **Coverage** | Planned/executed/not-tested/partial matrix. | How thoroughly security objectives were tested. | 100% security from a limited set of scenarios. |
| **Finding** | Root-cause hypothesis, asset, impact, reproducibility assumptions. | Indicators/weakness backed by evidence. | Actual incident or exfiltration occurred outside testing. |
| **Remediation** | Fix PR/config, deployment, and negative retest. | Control/fix effective within tested scope. | All out-of-scope tenants/regions/builds are safe. |
| **Closure** | Cleanup, signed report, limitations, residual risk. | Engagement concluded with recorded state. | All risks have been eliminated. |

### 24.3. Required Evidence for a Test Instance

An entry should record: `test_id`, `scope_item_id`, `scope_version`, authorization ref, environment, approved methods, test identity **reference** (never raw passwords), asset build/config, timestamp/timezone, expected/actual, trace IDs, data classification, evidence storage ref, test operator, verifier, and limitations. When a test did not run, record **reason + Not tested/Blocked status**—never fabricate artifacts.

### 24.4. Evidence Integrity and Confidentiality

Use a protected evidence store with need-to-know access, access auditing, retention, versioning/hashing where appropriate, and chain-of-custody procedures if investigation is needed. A file digest only checks the integrity **of that specific file**; it does not prove the scanner hit every endpoint or missed no activity. Collect sufficient yet minimal proof, avoiding raw tokens/PII.

### 24.5. Illustrative YAML Manifest

```yaml
manifest_id: "EVM-PT-HR-002"
engagement_ref: "PT-HR-2026-002"
scope_version: "1.0"
authorization_ref: "APPROVAL-REFERENCE-REQUIRED"
environment: "staging"
test_window_ref: "WINDOW-PT-HR-02"
methods_ref: "ROE-PT-HR-02"
assets:
  - id: "PT-S01"
    build_ref: "HR-API-STAGING-BUILD-42"
    environment: "staging"
    result_coverage: "partial"
  - id: "PT-S02"
    build_ref: "HR-WORKER-STAGING-BUILD-42"
    environment: "staging"
    result_coverage: "executed"
tests:
  - test_id: "PT-SC-T05"
    scope_id: "PT-S01"
    identity_ref: "user-a / user-b test principal"
    expected: "User A cannot read synthetic resource in B"
    actual: "Sample denial verified within test fixture"
    status: "pass_in_scope"
    evidence_ref: "protected-evidence-store:PT-TEST-005"
  - test_id: "PT-SC-T17"
    scope_id: "PT-S01"
    expected: "Parity with production documented"
    actual: "Production deployment differs in gateway policy"
    status: "partial"
    limitation: "Production authorization behavior not tested"
    evidence_ref: "protected-evidence-store:PT-TEST-017"
exclusions:
  - target: "external_identity_provider"
    status: "not_tested_out_of_scope"
  - target: "real_customer_payroll_records"
    status: "not_tested_out_of_scope"
review:
  tester_role: "Authorized pentest lead"
  verifier_role: "Security assurance reviewer"
  risk_owner_role: "HR product owner"
  report_ref: "PT-HR-REPORT-02"
evidence_protection:
  classification: "restricted"
  retention_policy_ref: "SEC-EVIDENCE-RETENTION"
  access_policy_ref: "IAM-PT-EVIDENCE"
```

**Note:** all IDs, build references, results, and approval references here are **hypothetical**. Do not use this YAML as real engagement evidence or infer authorization from it.

## 25. Findings: Severity and Impact Scope

A pentest finding is typically observed along **a specific exploit path, identity, environment, and build**. Reviewers must distinguish **technical severity** from **business risk, exploit likelihood, impacted assets, and confidence**.

### 25.1. What a Finding Schema Should Contain

| Field | Content |
|---|---|
| Finding ID/type | Identifier, CWE/CVE where appropriate, weakness description. |
| Scope reference | Asset, scope version, environment, tenant, test identity. |
| Authorization/ROE ref | Permitted test conditions and limits. |
| Expected/observed | Expected security vs. safely observed behavior. |
| Impact | C/I/A, blast radius, and business consequences per evidence. |
| Severity/context | Technical severity/rubric, exploitability, data sensitivity, confidence. |
| Evidence | Traces, redacted requests/responses, source/config if available. |
| Limitation | Did not test all users/tenants/paths; exploit chain unconfirmed. |
| Owner/action | Root-cause analysis, remediation, due date, and controls. |
| Retest | Re-verification scope and conditions, reviewer. |
| Decision | Open/mitigated/accepted/fixed/retest pending, residual risk. |

### 25.2. An Out-of-Scope Observation

If a tester accidentally spots an anomaly on an unauthorized asset, **do not actively exploit or collect more data**. Log a minimal observation, notify the agreed contact, and suggest expanding scope for owner verification. The report should carry the status **Observation outside approved test scope—unverified**, never promoting it to a confirmed finding without evidence.

### 25.3. Severity and Priority Are Not Identical

An application weakness may rate High technically, while priority depends on exposure, user roles, data, and exploitation signals. Staging-only testing cannot prove production compromise; yet the risk owner may still prioritize urgent remediation based on architecture parity and business criticality. Keep **facts, assumptions, and decision authority** distinct.

### 25.4. Retests May Require New Scope

After a fix, endpoints/paths/auth flows might change. If retesting touches new assets, a different environment, sensitive data, or stronger methods, obtain appropriate approval. Never assume "retesting an old finding" grants unlimited permission for new changes.

## 26. Pentest Reports Must Describe Executed Scope, Not Just Planned Scope

### 26.1. Three Scope Layers in Reporting

| Layer | Example | Usage |
|---|---|---|
| **Agreed scope** | Assets/techniques approved in ROE/SOW. | Baseline commitment and accountability. |
| **Executed scope** | Tests actually run, specifying identities/environments/builds. | Basis for coverage and conclusions. |
| **Unverified/untested scope** | Blocked, timed-out, missing-account, or excluded items. | Gaps and residual uncertainty needing action. |

A report omitting executed scope can mislead readers into believing everything in agreed scope was thoroughly tested. The delta between the two is **critical assurance information**—do not bury it in a hard-to-find appendix.

### 26.2. Example Accurate Executive Summary

> Pentest activity under scope version v1.0 was authorized for the staging payroll API and export workflow using test identities from two synthetic tenants. Scenarios covering authentication, object authorization, session lifecycle, and export access were executed per ROE within the approved window. We confirmed one privilege-separation issue on the test export flow, recorded a finding, and assigned it to the system owner. No active testing occurred against the identity provider, production data, or real customer accounts. Results do not prove that all products, tenants, regions, or production environments are vulnerability-free; parity checks and post-remediation retesting are required.

This summary clearly states scope, results, and limitations, avoiding claims like "the application is secure" or "no risk remains" from a bounded test.

### 26.3. Minimum Report Contents

1. Engagement IDs, authorization refs, signed ROE version, and test windows.
2. In-scope, out-of-scope, conditional assets with owners.
3. Business/security objectives and testing methodology.
4. Test accounts/roles/tenants and data boundaries.
5. Effective environments/builds/configs, tools, and test depths.
6. Coverage summary by test objectives/assets/entry points.
7. Findings with redacted evidence, impact, severity/confidence.
8. Scope-limited observations and unverified items.
9. Operational incidents, stop triggers, interruptions, or amendments.
10. Mitigation/remediation recommendations, owners, and retest criteria.
11. Residual risk, limitations, and authorized decisions.
12. Cleanup, evidence provenance, storage/retention, and report acceptance.

### 26.4. Executive Coverage Table

| Area | Test Scope | Sample Result | What Must Not Be Inferred |
|---|---|---|---|
| Authentication | App login/session handling with test users. | Passed in sample workflows. | IdP provider infrastructure was tested. |
| Authorization | API A/B synthetic record access. | 1 export finding; others passed in scope. | All tenants/roles/paths were tested. |
| Data protection | Synthetic export and log markers. | Partial; production data excluded. | No real data leaks exist in the system. |
| Cloud config | Read-only staging service policies. | Review completed within scope. | Cloud platform/provider has no weaknesses. |
| Availability | Low-impact checks only. | DoS/resilience Not tested. | System can withstand attack traffic. |
| Third parties | Integration behavior at app boundary. | Active provider testing excluded. | All vendors are secure. |

### 26.5. Using "No Findings" Conditionally

"No findings in this engagement" means **no findings were recorded under the executed methodology and scope**. It does not equal **"No vulnerabilities exist."** A report with zero findings that lacked test accounts, missed routes, or had scanner failures must still flag those as **coverage gaps**.

## 27. Exclusions, Unknowns, and Residual Risk

Scope always has limits imposed by cost, time, authority, and technique risk. The challenge is not hiding them, but **managing them as part of the assurance conclusion**.

### 27.1. Categories of Limitations

| Limitation Type | Example | Impact |
|---|---|---|
| **Asset exclusion** | Production IdP/provider out of bounds. | No direct assurance for the provider. |
| **Method exclusion** | No DoS/destructive operations tested. | Resilience under harmful load unverified. |
| **Access limitation** | Low-privilege test users only. | Admin/workload identity paths untested. |
| **Data limitation** | Synthetic records only. | Scale/classification differences may stay hidden. |
| **Environment mismatch** | Staging gateway differs from production. | Results harder to generalize to production. |
| **Time limitation** | Testing stopped before full API coverage. | Certain objectives remain untested. |
| **Tool limitation** | Scanner lacks gRPC or custom rule support. | Needs manual assessment or different tooling. |
| **Detection limitation** | No audit access to a provider. | Full monitoring/incident response unproven. |

### 27.2. Gap Tracking Register

Each gap should record **scope item, security objective, reason untested, impact level, owner, next verification approach, and deadline/trigger**. If a gap is high-impact, the risk owner weighs interim controls or an additional engagement—never mark it "N/A" just to make dashboards look clean.

### 27.3. Current Residual vs. Target Residual Risk

**Current residual risk** rests on active controls and verified evidence. **Target residual risk** is the projected risk after remediation or expanded testing. If a finding has a fix PR that is not yet deployed/retested, do not lower current residual risk merely because code review passed.

### 27.4. Never Measure Risk by Simple Finding Counts

A pentest with few findings could reflect strong controls, **or overly narrow scope, ineffective tests, missing accounts, or missing evidence**. Combine coverage, test depth, confidence, finding severity, business impact, and evidence quality.

## 28. When a Pentest Uncovers an Incident or Unauthorized Data

An engagement may unexpectedly reveal signs of an active attack or out-of-scope data. **Testing duties do not automatically expand into a system-wide incident investigation.**

### 28.1. Safe Handling Procedure

1. **Halt actions that could worsen impact**; do not download further data or dig deeper.
2. Record a minimal observation: time, authorized asset, test context, and indicators to report.
3. Notify the secure on-call/incident contact per ROE.
4. Preserve evidence within authorized boundaries; avoid altering/deleting state.
5. The system owner/incident lead decides whether an incident investigation is warranted and who has authority to proceed.
6. If scope must change for further verification, execute a separate amendment/authorization.
7. Document the outcome and limitations in the pentest report without inflating into confirmed exploitation if unsubstantiated.

### 28.2. Pentest Traffic vs. Incident Traffic

A SIEM may fire alerts on authorized tests. For "coordinated" tests, share source IPs, accounts, time windows, and markers so SOC can correlate. For an approved blind detection test, detailed advance notice may be intentionally withheld, yet **emergency safety oversight** and stop authority must still exist—never blind SOC from responding to real incidents.

### 28.3. Do Not Disable Logging to Smooth Testing

If a scanner triggers excessive alerts, the fix is not deleting evidence or disabling detection. Use notifications, scope tuning, test budgets, and proper monitoring methods. A pentest can simultaneously supply evidence of **detection/response efficacy**, provided that objective is explicitly defined in scope.

## 29. Special Boundary Scenarios

### 29.1. Shared Hosting and Virtual Hosts

One IP may serve domains for multiple customers. Authority to test one hostname does not permit network sweeps or active testing across all virtual hosts. Verify Host headers, SNI, domain ownership, and resource isolation to avoid scanning neighboring tenants.

### 29.2. DNS Rebinding, Redirects, and Dynamic Endpoints

An in-scope endpoint may redirect to an unapproved system or shift IPs/CDNs. Tools must enforce a **target-identity allowlist**, handle out-of-scope redirects by stopping/skipping, and log them. Never enable uncontrolled "follow every redirect" modes.

### 29.3. API Gateway and Direct Internal Endpoints

An organization may authorize testing a public API through its gateway while barring direct contact with the internal service mesh. If a direct path is spotted, submit a **scope amendment request**. Conversely, if proving gateway bypass is an objective, scope must explicitly approve both the internal endpoint and method.

### 29.4. Server-Side Request Flows

Testing a URL-input feature may cause the server to call third-party endpoints or metadata infrastructure. Use **controlled endpoints/test fixtures you own** to verify behavior within ROE—do not steer the server into scanning internal resources or out-of-scope external providers.

### 29.5. CI/CD and Artifact Registries

If an engagement includes supply-chain elements, separate **read-only config review, pipeline testing in a sandbox repo, and execution permissions on runners**. Viewing a repository does not imply authority to extract signing keys, run on privileged deploy runners, or alter production artifacts.

### 29.6. Multi-Region/CDN and Data Residency

Traffic may route across regions with differing policies; scope must state regions, account owners, data transfer constraints, and expected user impact. Passing tests in one region does not prove equivalent policy across all regions.

### 29.7. Retesting and Newly Discovered Assets

A fix might route an endpoint to a new service. The tester must determine whether the new service falls within approved retest scope. If not, request approval first; you may still verify the authorized portion and report a **coverage limitation** for the new service.

### 29.8. White-Box Models with Sensitive Data

Source code, architectural docs, key metadata, cloud IAM, or threat reports are not public data. Engagements should apply least privilege and approved evidence channels—never upload internal repositories to public analysis services without data-sharing approval.

## 30. Anti-Patterns in Pentest Scoping

| Anti-Pattern | Consequence | Improvement |
|---|---|---|
| Scope just says "pentest app X." | Unclear assets, methods, roles, or environments. | Scope matrix naming endpoints/flows/identities. |
| Listing FQDNs without verifying ownership. | Risk of hitting provider/shared hosts. | Asset owner and trust boundary confirmation. |
| Unbounded wildcard domains/CIDRs. | Accidentally scans new systems or other customers. | Explicit allowlist, snapshots, drift/change process. |
| Treating login access as permission to pentest everything. | Unauthorized testing, side effects. | Written method-specific authorization. |
| Applying staging sign-off to production. | Potential data exposure/outage. | Environment-specific permissions and windows. |
| Testing real tenants to prove cross-tenant bugs. | PII exposure or contract/privacy breaches. | Synthetic tenants A/B and stop on real data. |
| Auto-scanning newly discovered hostnames. | Unconsented scope creep. | Pending classification + owner approval. |
| Following redirects into IdP/vendors and testing them. | Third-party intrusion. | Boundary-aware redirects and provider consent. |
| Listing allowed hosts without allowed methods. | Testers may deploy intrusive techniques. | ROE permitted/prohibited actions, impact limits. |
| Saying "no disruption" without defining thresholds. | No way to halt in time. | Request budgets, monitoring, and stop conditions. |
| No after-hours emergency contact. | Nobody accountable for disruptions. | Named primary/backup channels, acknowledged preflight. |
| Letting scanners run with uncapped load. | Outages/lockouts/queue backlogs. | Concurrency, rate caps, canaries, stop mechanisms. |
| Over-privileged test accounts or real credentials. | Exposure, out-of-scope mutations. | Least-privilege test identities and lifecycle. |
| Testing production data when staging falls short. | Live data exposure and side effects. | Parity analysis, explicit approval, data minimization. |
| Posting screenshots/raw reports in public channels. | Exposes endpoints, secrets, vulnerabilities. | Protected evidence store, redaction. |
| Failing to version scope when assets change. | Impossible to audit authorization at test time. | Versioned amendments and test links. |
| Claiming "No vulnerabilities" despite exclusions. | False assurance conclusion. | Executed coverage, Not tested/Unknown. |
| Using request count as the test coverage denominator. | High request volume missing core objectives. | Risk-to-test matrix, roles/flows coverage. |
| Confusing pentesting with SAST or config audits. | Misstated methodology and limitations. | Distinguish test evidence from complementary controls. |
| Concluding production is safe from staging-only tests. | Ignores IAM/WAF/config drift. | Document parity gaps and additional authorized checks. |
| Self-assigning severity scores without a method. | Hard to defend, misprioritized. | Technical rubric, context, evidence, reviewer. |
| Exploiting an out-of-scope finding further. | Oversteps authority and increases exposure. | Stop, minimal note, authorized escalation. |
| Failing to clean up test accounts/objects. | Lingering test access post-engagement. | Revocation/cleanup evidence and owner signoff. |
| Closing findings when developers merge a PR. | Fix not yet deployed/retested. | Scope-matched verification and residual risk review. |
| Operator self-approving all exceptions. | Lacks separation of duties. | Risk owner approval and audit trail. |

### 30.1. Three Statements That Easily Lead to Wrong Conclusions

**"We tested every company hostname."** Often false due to CDNs/shared hosting, cloud drift, new subdomains, and third-party dependencies. Define an **ownership-verified inventory snapshot** and record scope/time.

**"No privilege escalation bugs were found."** Without admin/test roles or adequate test methods, the accurate conclusion is **"none observed in the tested role scenarios; remaining roles were untested."**

**"Testing finished on schedule."** On schedule is not enough: data must be intact, yet test blockers, unverified findings, lingering test privileges, or evidence gaps may remain. Require a **closure checklist and assurance review**.

## 31. Metrics for Evaluating Pentest Scope Quality

| KPI / KRI | Definition with Denominator | Limitation |
|---|---|---|
| **Scope inventory coverage** | Critical assets with owner and scope decision / total critical assets in inventory. | Inventory may miss newly created assets. |
| **Authorization completeness** | In-scope items with asset/method/time approval / total planned items. | Approval text does not prove effective safety controls. |
| **Objective coverage** | Executed + evidenced security objectives / total approved objectives. | One test does not prove all variants. |
| **Identity coverage** | Tested role/tenant combinations / approved relevant combinations. | Cannot assume every account in a role behaves identically. |
| **Method coverage** | Allowed methods with execution evidence / planned allowed methods. | Running a method does not guarantee finding accuracy. |
| **Production/staging parity gaps** | Differing critical controls lacking alternate evidence. | Gap count shifts with releases. |
| **Third-party boundary readiness** | Dependencies with clear owner/provider status / total DFD dependencies. | "Out of scope" does not prove safety. |
| **Preflight success rate** | Engagements passing PF gate before active testing / total engagements. | Audit bypasses carefully. |
| **Scope change latency** | Time from gap discovery to approved amendment/closure. | Faster approval is not always better. |
| **Unauthorized activity count** | Out-of-scope actions/ROE breaches detected per scope/time. | Zero detected may not mean zero occurred if logs are missing. |
| **Operational interruption** | Unplanned disruptions/stop triggers caused by testing, by impact. | Do not mask incidents inside "tests completed" rates. |
| **Not-tested risk aging** | Blocked/out-of-scope critical objectives lacking a plan, by age. | Legitimate exclusions still carry residual uncertainty. |
| **Evidence completeness** | Executed tests with expected/actual/scope/provenance / total executed tests. | High artifact volume does not equal quality evidence. |
| **Finding-to-control traceability** | Confirmed findings mapped to req/control/asset/owner / total confirmed. | Mapping does not replace proof. |
| **Cleanup completeness** | Test principals/objects revoked/cleaned per plan / total needing cleanup. | Do not delete evidence under legal/incident hold. |
| **Retest closure evidence** | Findings with scoped retest and reviewer / total marked Fixed. | Fix may not yet be deployed across all regions/tenants. |
| **Report limitation clarity** | Scope exclusions and Unknowns with owner/decision / total gaps. | A polished report does not guarantee security. |

### 31.1. Do Not Optimize for "Many Bugs" or "Few Bugs"

Many findings can reflect strong testing or a weak system; few findings can reflect strong controls or a narrow scope. Use **coverage, authorization, safety, evidence quality, and remediation outcomes** to evaluate the program rather than counting isolated CVEs/bugs.

### 31.2. Time Trends Must Normalize for Scope

Comparing this year to last year only makes sense when controlling for application/tenant/role count, method depth, tool capabilities, environment, and duration. A deeper engagement may uncover more findings without indicating security posture worsened.

## 32. Case Study: Defining Pentest Scope for a Multi-Tenant HR SaaS

### 32.1. Context and Initial Request

An HR SaaS company operates three apps: employee portal, payroll API, and support portal. Architecture uses an API gateway, managed database, identity provider, report-generation queue/worker, object storage, email gateway, and audit pipeline. The company hires a partner to test "the HR app before release."

The initial request merely states: **"Pentest the entire system on `hr.example.test` for three days."** This is not an executable safe scope because:

- Some hostnames alias staging, while others forward to production.
- The support portal views multi-tenant data, yet no support test account has been provisioned.
- The email gateway and identity provider are operated by third parties.
- Export jobs could email links to real addresses if wrong fixtures are used.
- Managed object storage holds both synthetic and customer data.
- Another app's SSO callbacks share the same IdP realm.
- Neither max request rates nor after-hours stop/incident contacts exist.
- It is unclear whether the signatory holds authority over a subsidiary's cloud account.

The security assurance reviewer must demand a **risk- and authority-aligned scope** before allowing active pentesting.

### 32.2. Approved Security Objectives Driving Scope Design

| Objective | Threat / Risk | Why It Matters |
|---|---|---|
| **HR-OBJ-01** | Tenant A reads/edits Tenant B payroll. | Breaks confidentiality/integrity across customers. |
| **HR-OBJ-02** | Employee invokes admin-only APIs. | Privilege bypass and unauthorized business actions. |
| **HR-OBJ-03** | Revoked session retains access. | Account compromise after privilege revocation. |
| **HR-OBJ-04** | Export links lack valid access scoping. | HR data file exposure or improper link sharing. |
| **HR-OBJ-05** | Worker mixes tenants during async job processing. | Cross-tenant data exposure in background flows. |
| **HR-OBJ-06** | Error paths log tokens or payroll data. | Secrets copied into broadly readable log sinks. |
| **HR-OBJ-07** | Support access ignores tickets/expiry. | Out-of-purpose customer data queries. |
| **HR-OBJ-08** | API gateway misroutes to direct backend. | Protection bypass or wrong environment/tenant. |

Every objective needs test mapping; for out-of-scope parts, the reviewer adds config/design reviews or requests a scope amendment.

### 32.3. Proposed Scope

**In-scope upon approval:** staging HR API v2, test admin portal, export flow with test prefix, A/B test accounts, and logs for synthetic events. Methods: authenticated low-impact requests, negative authorization checks on fixtures, session lifecycle tests, read-only config review.

**Out-of-scope:** all real customer tenants, external IdP infrastructure, provider email system, production database, mass exports, destructive operations, denial-of-service, and social engineering.

**Pending amendment:** read-only production gateway parity check, shared object-store policy review, and a support JIT access flow. Until approved, **do not actively test**.

### 32.4. Identity and Fixture Plan

Engineering creates two test tenants A/B, each with synthetic employee/payroll records, plus employee, manager, tenant admin roles, and a support account tied to a test ticket. Data uses distinct markers (no real names/emails). Export destinations use test object prefixes and an organization-controlled mail sink/sandbox.

Testers must verify fixture ownership before running negative tests. If an API returns a record outside the fixture set, halt—do not switch to bulk scanning to measure how many records are affected.

### 32.5. Scenario: Discovering a New Endpoint

In hour two, the tester sees the export workflow call `https://download-other.example.test/file/...`. This domain is not in the in-scope list; it may be a vendor's signed-download service or an app managed by another division.

**Correct handling:** do not send requests to probe the provider; record the redacted request origin/correlation, notify the lead, verify ownership, and request an amendment. Meanwhile, continue testing approved APIs/flows provided it does not affect the unverified endpoint.

**Incorrect handling:** assuming the new domain belongs to the organization just because the payroll API returned it, or scanning all subdomains for flaws.

### 32.6. Scenario: Finding BOLA via Synthetic Data

User A sends an in-scope request to a Tenant B test resource and receives a synthetic field not belonging to A. This constitutes a **confirmed staging finding for a negative authorization test**:

- Save role/identity refs, fake tenant/resource IDs, request context, and redacted response.
- Record expected deny vs. actual response, build/config/environment/time.
- Classify impact/confidence based on data classification and architecture without assuming production compromise.
- Report to security/owner via the designated channel.
- Do not expand to production or real tenants to "prove scale."
- After fix, retest in exact scope; request an amendment if endpoint/identity/method changed.

### 32.7. Scenario: Request Load Causes an Incident

An automated discovery tool was configured too broadly, causing a queue backlog past thresholds. This is an **engagement-related safety incident** even though requests only hit an in-scope host. The lead must stop the tool, notify on-call, preserve telemetry, and not raise concurrency or continue. Scope lesson: **right asset is not enough—method and impact limit must match too**.

### 32.8. Final Case Study Report

| Objective | Executed Scope | Illustrative Result | Limitations |
|---|---|---|---|
| HR-OBJ-01 | Staging A/B record API tests. | Fail: one endpoint has BOLA. | Production and other tenants untested. |
| HR-OBJ-02 | Employee vs. admin test routes. | Pass in tested roles/routes. | Support JIT path lacked approval. |
| HR-OBJ-03 | Staging test sessions. | Partial; not all session revocation paths tested. | IdP platform excluded. |
| HR-OBJ-04 | Export test prefix/fixture. | Pass/Partial on permitted API paths. | External download service Pending. |
| HR-OBJ-05 | Worker job with synthetic data. | Pass on one build/worker version. | Not all queue failure modes evaluated. |
| HR-OBJ-06 | Error path test marker. | Pass on captured application logs. | Full provider/APM sinks untested. |
| HR-OBJ-07 | Support test account not provisioned. | Blocked/Not tested. | Cannot conclude support access is safe. |
| HR-OBJ-08 | Staging gateway config review. | Partial. | Production gateway pending amendment. |

**Illustrative conclusion:** "Confirmed one authorization issue within the staging API scope using synthetic data, while several other controls functioned as expected in tested flows. Support, external download, and production parity items remain unverified per ROE. No evidence supports concluding excluded systems are vulnerability-free; remediation, retesting, and decisions on expanded verification are required."

### 32.9. Outcome of an Assurance Program

An engagement can still be considered **properly authorized and safely executed** even if blockers prevent meeting every objective; however, gaps require owners/actions and must not erase residual risk. A good pentest report is a **record of risk and evidence**, not a "100% safe" certificate.

## 33. Practice Exercise: Designing Pentest Scope for a Payment Service

**Scenario:** A multi-tenant payment system comprises a mobile app, public API, admin console, beneficiary service, job queue, fraud engine, managed database, KMS, object storage, external payment processor, SSO, CI/CD, and multiple regions. Production processes live transactions; staging holds synthetic data yet shares some monitoring infrastructure.

A manager requests: "Test everything related to payments in one week. If you find a bug, exploit it all the way and report back." A security assurance lead must convert this request into a valid, clear, verifiable scope.

### 33.1. Facts to Resolve

- The staging mobile app sometimes points to the production API URL when a feature flag is enabled.
- A direct download endpoint leads to a vendor-operated object store.
- Two test tenants have synthetic transaction data, yet the role matrix lacks a support user.
- One cloud service account permission is shared between staging and production.
- The payment provider offers a sandbox API; the contract does not authorize production provider pentesting.
- The admin console has features to revoke beneficiaries and transfer funds.
- CI/CD runners sit on an internal network with deploy rights, outside the initial request.
- SOC has no overnight weekend staffing; the owner has not yet supplied a kill-switch contact.
- Production database backups run periodically; restore readiness has not been verified.
- Testers want to run automated scanning with an undecided concurrency level.

### 33.2. Tasks

1. **Risk objectives:** list at least 10 scenarios covering tenant separation, beneficiary permissions, payments, secrets, data integrity, sessions, and logging.
2. **Asset inventory:** identify applications, API groups, clouds/accounts, regions, identities, and external providers; flag Unknown ownership.
3. **Scope matrix:** classify each item In/Out/Pending, with environment, identity, method, data fixture, and authority.
4. **Trust boundary diagram:** mark mobile→gateway→API→DB/worker→provider and logging/control plane.
5. **Authorization model:** identify signatories for app, cloud, providers, and tenants; explain why login access is insufficient.
6. **ROE:** define allowed methods, prohibited methods, rate/time windows, channels, stop/incident triggers, and cleanup.
7. **Test data:** design two test tenants, synthetic beneficiaries/transactions, safe provider sandbox usage, and marker evidence.
8. **Production vs. staging:** identify controls staging fails to represent and propose an authorized parity review plan.
9. **Third-party permission:** identify provider endpoints excluded from active testing and integration behaviors testable at the app boundary.
10. **Special methods:** evaluate high-impact operations like payment initiation or account revocation and rules for excluding/separately approving them.
11. **Preflight:** apply PF-01–PF-12, identifying blockers preventing launch.
12. **Test objectives:** map risk→control→scope→test→expected evidence for at least 12 objectives.
13. **Scope assurance:** pick at least 18 items from PT-SC-T01–T30 to verify gates, identities, timing, redirects, data, and report limitations.
14. **Change control:** assume an out-of-scope gateway management endpoint is spotted; draft an amendment and stop/resume flow.
15. **Evidence manifest:** capture authorization refs, asset/build/scope revisions, tests, expected/actual, evidence store, and reviewer.
16. **Coverage report:** clarify agreed vs. executed vs. unverified without claiming "everything is safe."
17. **Retest:** suppose a fixed finding moved the backend to a new service; explain when further authorization is needed.
18. **Governance:** RACI across asset owners, security, testers, operations, privacy/legal, and risk decision authority.
19. **Metrics:** build a dashboard covering assets/objectives, authorization, blocked tests, safety incidents, data cleanup, and finding retests.
20. **Executive conclusion:** summarize in 200–300 words what was tested, findings, exclusions, residual risks, and next actions.

### 33.3. Output Package

A practice package may include **hypothetical approvals with explicit statuses, scope matrix, DFD, ROE, test identity/fixture plan, PF checklist, risk-to-test matrix, test/evidence manifest, coverage report, findings, cleanup, and RACI**. No real systems need to be touched to complete this exercise. If the prompt lacks vital authorization details, the right result is **Pending approval with open questions to resolve**—never fill in "Approved" just to proceed.

### 33.4. Self-Assessment Rubric

| Level | Characteristics |
|---|---|
| **Needs improvement** | "Pentest everything" with no boundaries, data safety, or authority. |
| **Basic** | Lists assets and exclusions, but lacks methods/identities/stop controls. |
| **Proficient** | Clear scope/ROE/fixtures/approval; test plan links to objectives. |
| **Strong** | Full traceability and effective preflight; addresses third parties/change control, evidence, and honest limitations. |
| **Exemplary (exercise scope)** | Another reviewer can reproduce decision logic, knows when to halt, who authorizes expansion, and states evidence-backed/bounded assurance conclusions. |

## 34. Self-Check Questions

**1. What does "pentest scope" mean?**  
The permitted boundaries of assets, environments, roles, data, methods, timeframes, and conditions for an authorized penetration test.

**2. How do Scope and ROE differ?**  
Scope defines **what** is in/out of bounds; ROE governs **how** testing runs, limits, contacts, and stop conditions.

**3. If a domain is in the asset inventory, has it been pentested?**  
No. It still requires owner/method/window authorization and actual test evidence.

**4. What risks can wildcard domains pose?**  
Including new assets, shared hosting, providers, or unauthorized systems. Allowlists/ownership and drift management are needed.

**5. Does being able to log into a SaaS allow testing every tenant?**  
No. Login privilege differs from pentest authorization; test tenants and roles must be provisioned separately.

**6. Why are test accounts across at least two tenants needed in certain SaaS tests?**  
To execute negative cross-tenant access checks with synthetic data without touching real customers.

**7. Does white-box mean permission to alter production config?**  
No. It only describes the level of information supplied; actions depend on separate ROE and authorization.

**8. Is an external IdP appearing in a login redirect automatically in scope?**  
No. Ownership/provider consent is required; integration handling can be tested at the authorized app boundary.

**9. Why not just write "cause no disruption"?**  
Because it lacks concrete thresholds/rates and stop conditions. Traffic budgets, monitoring, and emergency contacts are required.

**10. Does permission to test a GET API imply it is harmless?**  
No. GET requests can trigger expensive operations or side effects; monitoring and limits still apply.

**11. What must be done if a response returns real data outside the fixture?**  
Halt the affected test, minimize handling, preserve bounded evidence, and report via ROE/incident channels.

**12. Can you keep scanning a newly discovered hostname during testing?**  
Not if it lacks authorization. Verify ownership and request an amendment first.

**13. Does passing tests in staging prove production is safe?**  
No. Account for build/config parity, WAF, IAM, data, integrations, and scope differences.

**14. Can availability be declared assured if DoS was excluded from scope?**  
No. Mark Not tested/out of scope and propose appropriate resilience testing.

**15. Why should test objectives tie to security requirements?**  
So scope serves a clear risk purpose rather than firing high request volumes; it enables tracing findings and assurance.

**16. Is counting requests sufficient to measure pentest coverage?**  
No. Assets, entry points, roles, objectives, methods, and evidence are needed.

**17. When is change control required?**  
When adding assets, roles/tenants, methods, environments, data, timeframes, providers, or altering safety conditions.

**18. Why store the scope version alongside a finding?**  
To prove under which authorization, when, and within which boundaries the test occurred.

**19. What should a tester do if signs of a real incident appear?**  
Stop potentially harmful actions, log minimal details, notify the incident contact, and do not expand investigation unilaterally.

**20. Does "No findings" mean "No vulnerabilities"?**  
No. It only means none were detected under the executed scope/methods/time; false negatives or untested assets may remain.

**21. Does out-of-scope mean Not affected?**  
No. Out-of-scope means untested in this engagement; it does not prove immunity.

**22. What does post-pentest cleanup include?**  
Revoking test accounts/tokens, removing synthetic resources, restoring configs if authorized, verifying no residual access, and retaining evidence per policy.

**23. If a finding is fixed on a changed endpoint, is retesting automatically authorized?**  
Only if the new endpoint/method falls within approved retest scope; otherwise request an amendment.

**24. Why distinguish agreed scope from executed scope?**  
Because agreeing to test something does not mean it was actually tested; gaps must be noted in reports and risk reviews.

**25. Can a constrained report still be valuable?**  
Yes. When exclusions/uncertainty are transparent, in-scope evidence is solid, and follow-up is planned, it supports accountable decisions.

**26. Who decides to expand scope to production?**  
The entity holding authority over production assets and required policy approvers—never the pentest lead by default.

**27. What should testers do if they finish early before the window closes?**  
Never spend spare time probing out-of-scope assets/techniques; use remaining time to verify evidence, clean up, and polish reports within authority.

**28. How does pentest scope contribute to security assurance?**  
It anchors claims to authorization, test coverage, security objectives, and evidence—supporting accountable remediation without overclaiming.

## 35. Summary

**Pentest scope is the technical-governance contract defining what is permitted for testing and what can be concluded**, not merely an IP list. It must clarify **authorization, ownership, assets/environments, entry points, identities/roles/tenants, methods, test data, time windows, third-party boundaries, ROE safety, stop triggers, and change control**.

A pentest can exhibit high technical skill yet **fail to produce trustworthy assurance** if scoped improperly, lacking authority, leaking data, or hiding untested gaps. Conversely, even with necessary constraints, an engagement remains valuable when each objective has clear scope/tests/evidence, findings have owners, and gaps and residual risks are presented honestly.

In **SECURITY_SECURITY_ASSURANCE**, the chain is **business risk → security requirements/controls → authorized scope & ROE → preflight/safe execution → risk-based test coverage → findings and evidence → remediation/retest → residual risk/decision → continuous assurance**. This is how pentesting is structured to be repeatable, protect systems and stakeholders, and generate practical evidence to improve security across both development and operations.
