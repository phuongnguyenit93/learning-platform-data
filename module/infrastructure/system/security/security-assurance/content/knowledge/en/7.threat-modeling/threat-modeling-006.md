# Attack Surface – Identifying and Verifying the Attack Surface

## Learning Objectives

After this lesson, you can:

- Explain the **attack surface** and distinguish it from assets, weaknesses, attack paths, threat models, and risk levels.
- Identify entry points, interfaces, identities, data flows, and trust boundaries that a threat actor could act upon in Java applications, cloud services, and development pipelines.
- Build an **attack surface inventory** and **data flow diagram (DFD)** with owners, scope, and timestamps, including internal, non-public, and third-party surfaces.
- Combine discovery methods across design, source code, running assets, configurations, and testing to uncover overlooked surfaces.
- Translate identification results into threat scenarios, security requirements, security controls, test cases, evidence records, and mitigation plans.
- Maintain **continuous** attack surface assessment across releases, IAM changes, network configurations, dependencies, and operational events.

## 1. What Is an Attack Surface?

An **attack surface** is the set of points, interfaces, capabilities, or interaction paths through which a threat actor can attempt to affect the system's assets, data, behavior, or privileges. Interaction points may be an Internet-facing API, an internal endpoint, an administrative account, a webhook, a file import, a message queue, an update-delivery component, or a human-facing interface.

Part of an attack surface is **intentionally provided** to legitimate users. For example, a payment feature must accept requests. The goal is not to eliminate all surfaces, but to **know precisely where they exist, why they are needed, who is allowed to use them, how they are controlled, and what evidence supports that conclusion**.

In the **SECURITY_SECURITY_ASSURANCE** module, attack surface identification helps turn risk analysis into objectives, requirements, security controls, tests, audits, and remediation activities. An assurance program can report "every endpoint was checked for authorization" only when it has a basis for **which endpoints actually exist** and what scope is covered. An endpoint forgotten in the inventory undermines the conclusion, even if all existing tests pass.

### Terminology Distinctions

| Concept | Primary Question | Illustration |
| --- | --- | --- |
| **Asset** | What has value and needs protection? | Customer reports, signing keys, order data. |
| **Attack surface** | From where can an actor affect the system? | `/api/reports/{id}/export`, ingress, IAM roles, admin interface. |
| **Entry point** | Through which specific interface does interaction begin? | Request to an export endpoint, a message sent to a queue. |
| **Trust boundary** | Where do data/privileges cross zones with different trust assumptions? | Internet → API; tenant A → tenant B's data; app → cloud IAM. |
| **Vulnerability** | Which control or implementation flaw can be exploited? | Export endpoint fails to check permissions on report ID. |
| **Attack vector** | Which technique or interaction method is used? | Changing object IDs, uploading malicious files, abusing tokens. |
| **Attack path** | Which steps and conditions connect the entry point to the target? | Leaked token → over-privileged worker → retrieve storage data. |
| **Risk scenario** | What conditions produce what consequences for which asset? | Tenant A user exports B's report leading to information disclosure. |
| **Attack surface management** | Who manages state, changes, and remediation priorities? | Discovering new endpoints, assigning owners, checking exposure, tracking fixes. |

**Having an attack surface does not mean having a vulnerability.** A properly designed public API is still an attack surface. Conversely, a severe weakness in a feature callable only internally can still matter if an attacker compromises a workload or internal privileges.

**Reducing open ports does not automatically reduce risk.** Closing an unused test port helps; moving all high-risk functions onto port 443 still leaves business and identity attack surfaces intact.

## 2. Scope Boundaries: External, Internal, and Supply Paths

A threat modeling exercise must clarify **who is assumed to be a potential threat actor**. Do not consider only strangers on the Internet; logged-in users, other tenants, privileged staff, compromised workloads, providers, or compromised pipelines can all impact the system at different levels.

### Attack Surface Categories

| Category | Typical Interaction Points | Questions to Ask |
| --- | --- | --- |
| **Public Web/APIs** | Websites, REST, GraphQL, uploads, callbacks, websockets | Who calls them; are authN/authZ, rate limiting, and validation present? |
| **Internal APIs and infrastructure** | Service-to-service, gRPC, queues, internal ingress, database ports | Is the internal network treated as unconditionally trusted; how is workload identity verified? |
| **Identities and permissions** | Accounts, sessions, tokens, IAM roles, service accounts, SSO, keys | Does anyone hold overly broad privileges, shared keys, or stale unrevoked accounts? |
| **Data and storage** | Databases, object storage, backups, exports, caches, search indexes | Are there direct read paths, signed URLs, data copies, or side access permissions? |
| **Administration and observability** | Admin UI, Actuator, metrics, tracing, dashboards, debug interfaces | Could configurations, sensitive info, or privileged actions be exposed? |
| **Platform and network** | Ingress, DNS, CDN, load balancers, Kubernetes API, hosts, container runtimes | What are the inbound/outbound rules, segmentation, policies, and running configs? |
| **Supply chain and CI/CD** | Repositories, build runners, artifact registries, package mirrors, pipeline secrets | Who can alter code, builds, dependencies, artifacts, and deployments? |
| **People/processes** | Support channels, change approvals, file sharing, incident handling | Are there paths exploitable to grant privileges, alter data, or bypass controls? |
| **Third parties** | Webhook/payment providers, email services, identity providers, SaaS integrations | What data and permissions are given to partners; are contracts and controls appropriate? |

Not every category needs the same depth. Assessment scope depends on **critical assets, security objectives, environments, adversary types, and consequence scenarios**. However, excluding a category must be recorded as a limitation, not implicitly treated as non-existent.

### Attack Surface Differs from Internet Accessibility

For example, `export-worker` runs in a private subnet with no public IP. The worker still receives messages from a queue, reads data via IAM, writes to object storage, and pulls images from a registry. If the queue is manipulated by an unauthorized sender or the IAM role is exposed, the worker remains part of the attack surface to assess.

A private network, VPN, or service mesh can reduce exposure to certain actors, yet does not replace **workload identity authentication, resource-level authorization, and runtime control monitoring**.

## 3. From Assets and Data Flows to the Attack Surface

Consider a multi-tenant report export platform. Users access a Java/Spring Boot API through a gateway. The API creates jobs; a worker fetches data from the database and writes files to storage; users receive a download path.

~~~mermaid
flowchart TD
    U["Internet Users"] --> GW["DNS / CDN / API Gateway"]
    GW --> API["Spring Boot report-api"]
    IAM["Identity Provider"] --> API
    API --> Q["Message Queue"]
    Q --> W["Export Worker"]
    W --> DB[("Multi-tenant Database")]
    W --> ST[("Object Storage / CSV")]
    API --> ST
    ST --> U
    CI["CI/CD + Artifact Registry"] --> API
    CI --> W
    API --> LOG["Audit / Log Collector"]
    W --> LOG
~~~

**Trust boundaries** to mark when analyzing the diagram: Internet and gateway; client and API; tenant A and tenant B; API and queue; workloads and IAM privileges; processing system and storage; CI/CD and production; logging system and evidence store.

A DFD is useful when each **node and flow** specifies:
- Assets/data processed, sensitivity level, and purpose.
- Sending/receiving principals and trusted identities.
- Protocol, endpoint, port, queue/topic, or message type.
- Authentication, authorization, encryption, and size/rate limit policies.
- Privileges to affect resources and network zones.
- Owner; where to verify configurations and evidence.
- Exact environment and version of the diagram, plus unverified assumptions.

### Building an Entry Point List from the DFD

| ID | Entry Point / Interaction Path | Possible Actor | Affected Asset | Control to Verify |
| --- | --- | --- | --- | --- |
| AS-01 | `GET /api/reports/{id}` | Logged-in user from another tenant | Report contents | Object/tenant-level authorization |
| AS-02 | `POST /api/exports` | User or client with abused token | Export jobs, CPU, data | Authentication, job creation rights, quotas, and validation |
| AS-03 | Message queue: `export.requests` | Mis-privileged producer or compromised API | Worker behavior | Producer ACLs, message validation, job ownership |
| AS-04 | Worker → object storage | Abused workload | CSVs and customer data | Least-privilege IAM, bucket policies, URL expiration |
| AS-05 | `/actuator/**` and admin endpoints | Anyone reaching internal/admin network | Configurations, control operations | Network boundary, endpoint exposure, authN/authZ |
| AS-06 | CI pipeline and artifact registry | Anyone with repo permissions or CI tokens | Production images | Write/deploy permissions, reviews, provenance, secret handling |
| AS-07 | Central log pipeline | Workload or admin authorized to alter logs | Evidence and detection | Write/delete rights, end-to-end checks, log-loss alerts |

The list above represents **model assumptions**, not proof that each point is open in production. It must be reconciled against actual endpoints, policies, and running configurations.

## 4. How to Discover the Attack Surface Systematically

A workshop relying solely on architecture diagrams can miss "shadow APIs," legacy services, forgotten resources, or post-release configuration changes. **Reconcile multiple independent sources.**

### Step 1 — Define Scope and Assumptions

List environments, domains/accounts/clusters, namespaces, services, tenants, versions, data, and owners. Distinguish whether the assessment covers **design, staging, or production**, and whether actors reside on the **Internet, internal network, other tenants, or admin**.

### Step 2 — Read Designs and Interface Definitions

Data sources may include API contracts/OpenAPI, data flow diagrams, service catalogs, cloud architecture, IAM models, ingress configs, routes, event/topic schemas, dependency maps, CI/CD workflows, upload/export policies, and runbooks. These show how the system is **intended** to behave.

### Step 3 — Reconcile Against Running Configurations and Assets

Within authorized scope, verify DNS, ingress, load balancers, API gateways, cloud resources, cluster services, network policies, IAM, exposed management endpoints, object storage policies, and actual deployments. Also look for **ownerless** assets, old versions still serving traffic, or endpoints exposed only via feature flags.

When using discovery/scanning tools, obtain authorization and tune rates appropriately to avoid impacting production. Scan results represent one view at a **given time, access account, source network, and scope**—not proof that every asset has been discovered.

### Step 4 — Inspect Source Code and Application Behavior

Cross-check routes/controllers, admin endpoints, callbacks, serializers, file parsers, message consumers, job schedulers, and storage access mechanisms. Interaction paths may appear only under specific headers, roles, or feature flags. In Spring Boot, inspect actuator routes, health, metrics, static resources, debug/error responses, and integrated libraries.

### Step 5 — Map Trust Boundaries and Impact Paths

For each entry point, trace data to target assets and privileges that a request can trigger. Check whether a low-privilege actor can drive a privileged action—for example, sending `reportId` into a queue causing a high-privilege worker to execute without re-verifying **job owner and tenant**.

### Step 6 — Consolidate, Deduplicate, and Assign Owners

Normalize asset names, routes, environments, identities, and discovery sources. Two scanners may report the same endpoint; do not double-count. Conversely, a single route may involve **multiple communication styles and actors**, requiring separate scenarios.

### Step 7 — Review with Contextual Stakeholders

Developers, Ops/SRE, Security/AppSec, data owners, and CI/CD owners jointly confirm data paths, permissions, impacts, and limitations. No tool independently understands the full **business meaning** of every entry point.

## 5. From Attack Surface to Threat Modeling

Attack surface answers **"where can interaction happen?"**; threat modeling answers further: **"who can do what, under what conditions, with what consequences, and which control prevents it?"**.

Example using STRIDE as a prompting framework, not an exhaustive checklist:

| STRIDE | Question on the Identified Surface | Illustrative Threat Scenario |
| --- | --- | --- |
| **Spoofing** | Can an actor or workload impersonate another? | Attacker uses a service token not bound to the right audience. |
| **Tampering** | Can inputs, messages, or artifacts be altered without authorization? | Consumer trusts a `tenantId` field sent by an untrusted message producer. |
| **Repudiation** | Do critical events have enough evidence for tracing? | Modifying an IAM role without an audit event linking actor and change. |
| **Information disclosure** | Is there any path reading unauthorized data? | Exporting another tenant's report via API or storage URL. |
| **Denial of service** | Can the interface be abused to exhaust resources? | Export API allows unbounded job creation, clogging worker queues. |
| **Elevation of privilege** | Can low privilege lead to high-privilege actions? | Workload uses a service account permitted to read multiple out-of-scope buckets. |

No need to apply every STRIDE row to every endpoint. Focus on scenarios with **feasible conditions and notable consequences**, documenting assumptions and information sources.

### Example Threat Scenario Description

**RISK-AS-01:** an authenticated tenant A user submits an export request with tenant B's report ID; if the API/worker only checks a general role and fails to verify object-level authorization, the worker could generate tenant B's CSV, causing data disclosure.

- **Entry points:** `POST /api/exports` and message `export.requests`.
- **Trust boundaries:** user A → API; API → privileged worker; worker → tenant B data.
- **Preconditions:** attacker holds valid credentials and knows or can select a report ID they do not own.
- **Asset and impact:** sensitive report contents; confidentiality and privacy.
- **Expected security controls:** object-level authorization at job creation and consumption; least-privilege IAM; resource- and time-bound download links; audit logging.
- **Limitations:** ID predictability, link policies, and actual configuration must be verified before concluding likelihood.

In design, **abuse cases** can be added: user A changes `reportId`; invokes export through another endpoint; reuses an old job ID after permissions are revoked; uses a link created by another user; submits bulk requests. These cases translate into tests with concrete inputs and expected results.

## 6. Assessing and Prioritizing Attack Surfaces by Risk

Not all surfaces share the same priority. A public `/health` endpoint returning minimal status likely carries lower risk than an internal admin API allowing full data export.

Evaluate simultaneously:

| Factor | Question | Supporting Data |
| --- | --- | --- |
| **Exposure** | Internet, internal network, VPN, other tenants, or admin-only? | Network policies, ingress, test results from the relevant vantage point |
| **Required privileges** | Anonymous, user, operator, CI workload, or privileged account? | Effective IAM permissions, role mappings, negative tests |
| **Asset sensitivity** | Which data or actions can be impacted? | Data classification, assets, business owners |
| **Exploitability** | Are there realistic conditions enabling an actor to exploit a weakness? | Threat model, tests, relevant incident/advisory data |
| **Blast radius** | One object, one tenant, multiple tenants, or entire system? | Dependency graph, IAM scope, business impact |
| **Control effectiveness** | Are preventive/detective/response layers actually working? | Tests, runtime configs, logs, reviews |
| **Exposure duration** | How long has the interaction point existed, and has it changed? | Change history, deployments, inventories, scans |
| **Assessment confidence** | What remains unknown, unscanned, or unverified? | Gap list, coverage, and evidence limitations |

A 5×5 likelihood × impact rubric can be used if approved by the organization. However, 1–5 scores are **ordinal scales**, not equivalent to probabilities or monetary loss. Nor should `number of public endpoints × max CVSS` be treated as a universally valid risk formula.

Two example findings:

| Finding | Initial Conclusion | Next Steps |
| --- | --- | --- |
| An internal endpoint returning sanitized telemetry, with network restrictions and tested auth | Has an attack surface to track, insufficient basis to rate high risk | Reconcile actual permissions and scope, keep evidence current |
| Public export API missing tenant check, accessing sensitive reports | Clear data disclosure scenario; prioritize triage and mitigation | Safely reproduce, determine scope, fix control, retest, and verify deployment |

If an entry point lacks a known owner, version, or data type, mark it **unassessed/low confidence**; do not default to a low risk rating.

## 7. Security Controls to Reduce the Attack Surface

Some measures **reduce the number of interaction points**, while others **reduce exploitability or impact** on surfaces that must remain. Both types matter and must be evaluated separately.

### 7.1. Removing or Restricting Unnecessary Entry Points

- Remove or disable unused test endpoints, debug features, and retired admin interfaces.
- Expose only strictly required ingress rules, routes, listeners, and ports; check both IPv4/IPv6 and supported deployment regions.
- Disallow public access to storage, databases, queues, or admin APIs without an approved need.
- Separate development/staging/production environments, restricting real data and high-privilege accounts in non-production.
- Disable unused accounts, secrets, certificates, or integrations; reduce paths via stale credentials.
- Restrict network and IAM permissions between services to what is needed, rather than relying solely on being "inside the network."

Successful surface reduction must have **evidence of actual state**. Deleting a route in code does not guarantee old deployments, DNS, or load balancers stopped serving that route.

### 7.2. Hardening Entry Points That Must Remain

- **Authentication and authorization:** user/workload identity; resource/action/tenant checks; default-deny where appropriate.
- **Input validation:** size, format, valid allowlists, parser handling; avoid trusting queue/webhook data just because the channel looks internal.
- **Outbound flow protection:** prevent services from freely accessing destinations unrelated to business logic; mitigate user-supplied URL request risks.
- **Rate limiting and quotas:** reduce abuse on resource-heavy APIs, calibrated for legitimate users and distributed conditions.
- **Secret and key management:** keep secrets out of code, images, and logs; rotate/revoke per process, use short-lived identities where suitable.
- **Encryption and data protection:** TLS, encryption at rest as needed, minimizing copies and restricting export read rights.
- **Monitoring:** log useful events, test alert paths and pipeline health; monitor exposure and IAM changes.
- **Dependency/artifact management:** govern package sources and release rights, verify deployed artifacts, review CI permissions.

A WAF rule may reduce certain malicious request patterns, yet does not automatically fix authorization logic, overly broad IAM permissions, or direct storage read paths. Verify the **specific harm path** after applying controls.

## 8. Java/Spring Boot Example: Controlling HTTP and Admin Surfaces

Suppose a service receives external requests via `/api/**`, has admin features under `/api/admin/**`, and needs a health endpoint for monitoring. Other actuator endpoints do not need to be exposed over HTTP.

Illustrative Spring Boot configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      show-details: never
~~~

This configuration limits **actuator endpoints exposed over the web** in the example. In real environments, network paths and endpoint behaviors can vary with configuration, Spring Boot version, and infrastructure. Limiting HTTP exposure does not replace IAM, firewall, or authentication controls for other management interfaces.

Illustration of Spring Security 6 / Spring Boot 3 request authorization for an API app using JWT bearer tokens and permitting only the health endpoint publicly:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfiguration {
    @Bean
    SecurityFilterChain apiFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers("/actuator/**").denyAll()
                .requestMatchers("/api/admin/**").hasAuthority("SCOPE_admin")
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2.jwt(jwt -> {}))
            .build();
    }
}
~~~

This is a **partial illustrative configuration**: a real application must also configure the JWT decoder/issuer/audience, authority model, session/CSRF policies per client type, business authorization mechanisms, and endpoint protections at the gateway or management port as appropriate. The `authenticated()` rule on `/api/**` is **insufficient to protect per-tenant data**; object-level permissions must still be checked in controllers/services.

### Why Runtime Verification Is Required

Discrepancies can emerge between intended and actual configurations:

- Deployments use a different Spring profile, altering exposure settings.
- An older instance or stale gateway route still serves `/actuator/**`.
- Admin APIs are routed via public ingress.
- Monitoring tools call health with different parameters or addresses than designed.
- A new API bypasses service authorization by calling repository paths directly.

Therefore, Developers provide configurations, PRs, and tests; Ops/SRE verify running routes and ingress; Security/assessors reconcile criteria and evidence scope.

### Reference Test Case Suite

| Test ID | Check | Expected Result per Example Policy |
| --- | --- | --- |
| AS-T01 | Call `/actuator/health` without token, from permitted network path | Receives only minimal approved health content |
| AS-T02 | Call `/actuator/env` from an unprivileged client | Endpoint not exposed or request denied |
| AS-T03 | Regular user calls `/api/admin/jobs` | Denied |
| AS-T04 | Valid tenant A user reads/exports tenant B's data | No unauthorized data returned |
| AS-T05 | Unauthenticated call to protected API | Denied per API policy |
| AS-T06 | Old routes, secondary profiles, or stale deployments potentially exposing management endpoints | No access paths remain outside approved scope |
| AS-T07 | Service attempts to read an out-of-scope bucket | IAM or policy denies the action |
| AS-T08 | Trigger test route/IAM change event within authorized scope | Event logged, alert fires when criteria match |

Expected results must align with **actual policy and infrastructure**; for example, gateways may translate application HTTP statuses into different responses. Tests must verify **no data disclosure**, not just a status code.

## 9. Attack Surface Inventory and Auditable Evidence

An attack surface inventory should not be only "URL + open/closed." Each record must support traceability to **risk scenarios, controls, and tests**.

| Field | Meaning |
| --- | --- |
| Surface ID, name | Unique identifier, avoiding duplicate counting |
| Entry point type | API, network, IAM, queue, storage, admin, supply chain, etc. |
| Asset/service/environment | System, asset, environment, region/tenant |
| Actor and trust boundary | Who can interact, across which boundary |
| Interface/permission | Route, method, topic, role, network rule, or integration |
| Data/action impact | Data or operations sitting behind the interface |
| Exposure status | Public/internal/restricted/unknown, how verified |
| Control IDs | Preventive, detective, and response mechanisms |
| Risk/requirement IDs | Risk scenarios and verification objectives/criteria |
| Owner and reviewer | Operational/accountable owner and assessor |
| Evidence and timestamp | Verification source, version, outcome, timestamp |
| Residual exposure/limitations | Untested parts, assumptions, and remaining risk |
| Review trigger | Release, IAM change, route change, incident, periodic review |

### Sample Inventory Record

Values inside `<...>` are placeholders, not observed artifacts. Values describing the scenario are illustrative only:

~~~yaml
surface_id: AS-EXPORT-001
module: SECURITY_SECURITY_ASSURANCE
type: api
service: report-api
environment: production
interface:
  method: POST
  path: /api/exports
actor: authenticated-user
trust_boundary: "Client -> API -> Queue -> Worker"
asset: customer-reports
data_classification: confidential
exposure: "<PUBLIC_INTERNAL_RESTRICTED_WITH_EVIDENCE>"
owner: "<SERVICE_OWNER>"
risk_ids:
  - RISK-AS-01
requirement_ids:
  - REQ-AS-AUTHZ-01
control_ids:
  - CTRL-AUTHZ-01
  - CTRL-IAM-01
  - CTRL-AUDIT-01
evidence_refs:
  - "<API_ROUTE_AND_INGRESS_INVENTORY>"
  - "<NEGATIVE_AUTHORIZATION_TEST>"
  - "<IAM_POLICY_RUNTIME_SNAPSHOT>"
  - "<CI_RUN_AND_ARTIFACT_DIGEST>"
  - "<DEPLOYMENT_AND_LOG_VERIFICATION>"
last_verified_at: "<ISO_8601_UTC>"
reviewer: "<ASSESSOR>"
result: "<PASS_FAIL_INCONCLUSIVE>"
limitations: "<UNTESTED_ENDPOINTS_IDENTITIES_OR_PATHS>"
reassessment_trigger: "New endpoint, IAM policy or export flow change"
~~~

**A fully populated record does not by itself prove controls pass.** Quality evidence must verify: source, collection method, scope, version/environment, accountable owner, timestamp, pass/fail state, and limitations.

### Example: Claim–Control–Evidence Mapping

| Component | Content |
| --- | --- |
| **RISK-AS-01** | Tenant A user can obtain tenant B's report via export or storage path. |
| **OBJ-CONF-01** | Protect customer data confidentiality across tenants. |
| **REQ-AS-01** | All report read and export paths permit only actors authorized for the respective object. |
| **CTRL-AUTHZ-01** | API and worker enforce object-level authorization by actor, tenant, and job. |
| **CTRL-IAM-01** | Workload holds least-privilege storage access; download links scoped to exact resource and TTL. |
| **TEST-AS-01** | Create cross-tenant jobs, swap job IDs, attempt direct download, and test authorization. |
| **EV-AS-01** | Test reports, IAM snapshots, bucket configuration, image digests, and runtime verification. |
| **FIND-AS-01** | If download links bypass permission checks, log finding and verify after remediation. |

During assessment, a finding in `CTRL-IAM-01` can render the overall claim **insufficiently substantiated** even if `CTRL-AUTHZ-01` passed. Conclusions must state evidence scope and untested paths.

## 10. How Does the Attack Surface Change Over Time?

The attack surface is a **continuously changing state**. Events that typically alter interaction points include:

- Adding routes, HTTP methods, GraphQL mutations, gRPC methods, or webhooks.
- Enabling feature flags, adding tenants or deployment regions, exposing services on public ingress.
- Changing security groups, network policies, WAF, or API gateway routes.
- Granting new workload permissions, sharing secrets, creating service accounts, or break-glass privileges.
- Adding queues/topics, message consumers, callbacks to third parties, or export/storage URLs.
- Changing dependencies, base images, build plugins, CI runners, artifact registries, or providers.
- Changing log pipelines, data query methods, and backup permissions.
- Retiring services while leaving DNS, old routes, credentials, or storage accessible.

~~~mermaid
flowchart TD
    A["Update asset and attack surface inventory"] --> B["Detect changes via commit/deploy/config"]
    B --> C["Reconcile entry points, owners, trust boundaries"]
    C --> D{"Risk or control changed?"}
    D -- "Yes" --> E["Update threat scenarios and requirements"]
    E --> F["Implement controls, test, and review"]
    F --> G["Verify runtime state and store evidence"]
    D -- "No" --> G
    G --> H["Evaluate validity, findings, and triggers"]
    H --> A
~~~

**Source code cannot prove everything in production**; ingress, IAM, DNS, bucket policies, and some runtime flags change independently of source. Aggregate results from pipelines and operational platforms, comparing **desired state** against **actual state**.

### Reference Tracking Metrics

| Metric | Meaning | Interpretation Risk |
| --- | --- | --- |
| Percentage of endpoints/assets with owners | Inventory governance level | High score does not prove routes are controlled |
| Number of entry points with unclassified exposure | Knowledge gaps needing action | May rise initially due to better discovery |
| Percentage of critical entry points with valid security tests | Scoped evidence coverage | Superficial tests may miss real harm paths |
| Time from off-inventory route detection to triage | Responsiveness to change | Fast triage does not imply thorough remediation |
| Number of out-of-process IAM/ingress changes detected | Drift signal | Zero detections could indicate missing logs |
| Percentage of findings retested on real deployments | Ability to prove remediation | One-time retest does not prevent regressions |

Do not set a goal to **"reduce endpoint count at all costs."** A service with many well-governed entry points can be less risky than a service with one entry point holding unrestricted administrative power. Metrics must pair with asset sensitivity, exposure, exploitability, and evidence reliability.

## 11. Responsibility Boundaries When Assessing Attack Surfaces

| Role | Practical Responsibility | Evidence They Can Provide |
| --- | --- | --- |
| **Developer / Tech Lead** | Describes routes, authorization logic, message consumers, file handlers, dependencies, and behavior | API specs, source/reviews, test suites, change records |
| **Ops / SRE / Platform** | Verifies actual ingress, DNS, network, IAM, deployments, storage, and management endpoints | Runtime inventories, config snapshots, effective IAM permissions |
| **Security / AppSec** | Facilitates threat models, helps identify attack paths, establishes criteria, and reviews controls | Threat scenarios, test plans, assessment findings |
| **SOC / Incident Response** | Evaluates detection, logs, event sources, and incident impact | End-to-end alert tests, incident records, telemetry gaps |
| **Risk / Service Owner** | Confirms assets and impacts; decides priorities, plans, and exceptions within authority | Risk register, approvals, acceptance conditions |
| **Assessor / Audit** | Reconciles evidence and scope; confirms conclusions per independence requirements | Review trail, sampling, gap analysis, and findings |

Identify who is **Accountable** for each asset/attack surface, who is **Responsible** for performing checks, and who holds authority to **accept residual risk**. Whoever discovers an entry point is not automatically authorized to fix or close all related risks.

An approved exception only reflects a decision to accept risk under specified conditions, scope, and duration; it does not turn an endpoint lacking authorization into "secure."

## 12. Case Study: An Overlooked Export Path

### Context

The reporting team published report-view and report-download APIs with tenant authorization. Later, another team added an asynchronous CSV export feature. The API creates a job, a worker writes the file to storage, and returns a signed download link. A scan of public routes saw only `POST /api/exports` and `GET /api/exports/{jobId}`; the scan report stated "no dangerous endpoints detected."

During a design review, an assessor observed:
- The job-creation endpoint authenticated callers yet accepted client-supplied `reportId`.
- Because the queue received messages only from the API, the worker implicitly trusted `tenantId` in messages.
- The worker's workload role had permissions to read data across multiple tenants.
- The signed download link had an expiration, yet proper permission checks at file creation time were uncertain.
- Logging captured job-creation events but lacked successful file-download events.

### Analysis

**Entry points are not just two HTTP routes.** The full path encompasses API, queue, worker identity, database, storage, and download link. The key trust boundary is **a low-privilege user's request driving actions by a privileged worker**. Review authentication, job creation permissions, report read rights at processing time, and file download from storage.

| Scenario | Control to Check | Evidence to Require |
| --- | --- | --- |
| User A supplies tenant B's `reportId` | Object-level authorization prior to creating job | Negative integration tests with two tenants, real API path |
| User A swaps in user B's `jobId` | Job owner binding when reading status/results | Tests accessing another user's job |
| Altered message or unauthorized producer sends job | Producer ACLs, validation, and worker authorization | Queue policies, wrong-privilege message tests, and worker behavior |
| Worker reads out-of-scope data | Least-privilege IAM; tenant boundaries and storage-layer policies | Effective IAM snapshot and permission-denial test |
| Download link shared/guessed or valid too long | Resource/time-scoped URL; issuance to proper actor | Expiry, download permission, URL scope, and storage policy tests |
| CSV generated without download tracking | Download events and appropriate detection | Test events, collector ID, alerts, or monitoring results |
| Fix exists only on a branch | Deployment controls and runtime verification | Commit/build, artifact digest, and running deployment |

### From Finding to Remediation

1. **Log scoped finding:** route/job/actor/asset and reproduction steps using test data, without excerpting real customer data.
2. **Assess impact:** determine accessible dataset, exploitation conditions, how long the feature existed, and log limitations.
3. **Design root-cause fix:** enforce object-level permissions in both API and job context; restrict worker privileges; bind links to exact object and timeframe; add telemetry.
4. **Regression testing:** verify legitimate users still export, cross-tenant actors are denied, swapped job IDs cannot download, workers cannot exceed scope, and expired links stop working.
5. **Verify deployment:** reconcile commit, CI, image digest, IAM/storage configs, and target deployment; check whether old instances remain active.
6. **Close finding with basis:** reviewer re-verifies, records residual risk, exceptions if any, and reassessment triggers.

Merely closing the API ticket once it returns HTTP 403 is insufficient if the worker or direct storage still provides a data retrieval path. Remediation evidence must cover the **harm path within the claim's scope**, not just the modified code snippet.

## 13. Practical Exercise

**Scenario:** A Java/Spring Boot internal document management app was recently migrated to Kubernetes. The dev team states "we have gateway authentication" and "no ports open other than 443." A runtime report notes:

- New ingress exposes `/api/documents/import` accepting user-uploaded files.
- `/actuator/health` is public, while a metrics endpoint uses internal ingress.
- The file-processing worker has permissions to read multiple buckets and call internal APIs.
- The CI runner has permission to update both production images and deployments.
- An ownerless legacy service still has a DNS record and internal route.
- Logs for the import endpoint show gaps after a collector change.

### Tasks

1. List at least **six attack surfaces** and identify actors, entry points, trust boundaries, and affected assets.
2. Select **three risk scenarios** from those entry points. Clearly state conditions and consequences, avoiding asserting confirmed vulnerabilities without evidence.
3. Identify **preventive**, **detective**, and **responsive** controls for the file import feature.
4. Write at least four security acceptance criteria covering both allowed and denied cases.
5. Propose evidence confirming the legacy service is no longer called and import logging is actually operational.
6. Identify who is accountable for implementation, assurance review, and approving partial residual risk acceptance.

### Solution Hints

| Entry Point | Concerns to Verify | Appropriate Evidence |
| --- | --- | --- |
| `/api/documents/import` | File type/size controls, user permissions, parsers, and processing resources | API contract, input tests, quota tests, event logs |
| File-processing worker | Untrusted content entering a privileged process, outbound path abuse risks | Actual identity and IAM, policy test results, and test file processing |
| Internal metrics | Still covered by network policies and auth, or unintended routes? | Ingress/service mapping, access tests from representative network zones |
| CI/CD runner | Can a pipeline compromise release out-of-scope artifacts/deployments? | Runner permissions, workflow reviews, artifact digests, deploy audits |
| Legacy service and DNS | Are there old paths bypassing new controls, ownerless assets? | DNS, ingress, inventory, traffic data, and decommission decision |
| Import logging | Is abuse detection and action traceability lost? | Test event → collector → rule/alert → responder |

**Example acceptance criteria:**

- Unauthorized or unauthenticated actors **cannot** create import jobs.
- Oversized, malformed, or policy-violating files are rejected gracefully without leaking confidential details in errors.
- Files are processed within required privilege scope; workloads **lack permissions** to access out-of-policy buckets or network destinations.
- Import runs include correlation IDs, status, and audit events; a test event is traceable to the collector within an approved threshold.
- Upon decommissioning the legacy service, related routes/DNS/credentials are managed and re-verified; do not rely solely on deleting the repository.

To verify, use **authorized test data**, accounts, and environments. All criteria must state version, network scope, identities, and evidence limits.

## 14. Common Mistakes

| Unsubstantiated Claim | Why It Is Wrong | How to Improve |
| --- | --- | --- |
| "Just list open ports." | Misses API logic, permissions, storage, queues, CI, and users | Assess data flows, identities, privileges, and impact paths |
| "Internal APIs have no attack surface." | Internal actors or compromised workloads can still interact | Inspect trust boundaries, mTLS/workload identity, and authorization |
| "We have authentication so all requests are safe." | Valid users can still read/modify resources they do not own | Test object-level and business-level authorization |
| "Not seen by the scanner means it doesn't exist." | Scanners are limited by network vantage, roles, timing, and hidden logic | Cross-check source, contracts, runtime inventory, gateways, and logs |
| "Closing ports eliminates all risk." | Same impact paths can shift over HTTP 443 or credentials | Verify harm paths, permissions, and assets after changes |
| "Green CI proves production has only the tested routes." | Runtime config, stale deployments, feature flags, and ingress may differ | Verify artifacts, configs, and exposure in the target environment |
| "CMDB export evidence is always accurate." | Inventories can miss assets and owners | Check coverage via independent sources, record unknowns |
| "Just reduce endpoint count for a low risk score." | Impact and exploit conditions can be high on a single endpoint | Use scenarios, likelihood/impact, and evidence |
| "Merged PR closes the finding." | Old routes or IAM changes remain undeployed/unverified | Retest, review, verify runtime, and maintain audit trail |
| "Exception accepted means the control passed." | Risk acceptance differs from technical remediation | Keep control status, residual risk, authority, and review deadline separate |

## Key Takeaways

- **Attack surface** covers every interaction point where an actor can affect the system; it spans APIs, workloads, IAM, data, administration, humans, CI/CD, and third parties.
- **Every entry point must be tied to specific assets, actors, trust boundaries, data/actions, owners, and environments**; unverified points must be explicitly recorded.
- Attack surface mapping drives **threat scenarios → requirements → security controls → tests → evidence → findings → remediation/retest**.
- **Surface reduction and risk reduction are related but not identical**: merely reducing port or API counts does not prove the remaining surface is safe.
- Trustworthy evidence must **reconcile design, code, and runtime state**, with version, timestamp, scope, method, and limitations.
- **Attack surfaces change continuously** as releases, configurations, permissions, assets, or providers change; security assurance programs must detect changes, re-evaluate, and re-verify.
