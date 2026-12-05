# Managing Access Permissions for Monitoring Systems and Datasets

A Spring AI application can produce logs, metrics, traces, evaluation cases, prompt versions, judge results, and quality reports. This data is often centralized into an observability platform and evaluation store shared across operations, AI engineers, reviewers, and administrators. If everyone shares a single datasource account, dashboards filter only by UI variables, or export APIs skip permission checks, viewers can read prompts, RAG documents, customer data, or evaluation results outside their scope of work.

**Viewing permissions must be enforced at the backend based on identity, tenant scope, role, purpose, and data type.** Dashboards, Trace IDs, share links, or query filters are merely navigation aids; they are not security boundaries. You must manage humans, service accounts, collectors, exporters, evaluators, and reviewers, while auditing reads, searches, downloads, and permission changes.

This lesson belongs to the **Data Protection** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module evaluates Spring AI application quality using datasets, relevance criteria, fact checking, and RAG/tool calling testing; while also measuring metrics, traces, cost, and latency to detect causes of regressions across prompt, model, and pipeline versions. This lesson focuses on managing access permissions for observability systems and evaluation datasets so the right people see the right data, for the right purpose, within the right timeframe.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish authentication, authorization, tenant scope, and data classification.
2. Build RBAC/ABAC for logs, metrics, traces, evaluation datasets, and reports.
3. Design least-privilege permissions for on-call, AI engineers, evaluators, reviewers, data stewards, and platform admins.
4. Protect queries, APIs, dashboards, trace links, alerts, exports, and shared links at the backend.
5. Manage service-to-service identities for applications, collectors, exporters, and evaluation workers.
6. Separate permissions for reading operational telemetry from permissions for reading raw evaluation content.
7. Apply tenant-aware authorization and purpose-bound access.
8. Manage break-glass access, audit trails, access reviews, and permission revocation.
9. Write Spring Security examples and test valid/invalid access paths.
10. Investigate data exposure incidents without further expanding access scope.

## 2. Why Do Monitoring Systems and Datasets Need Authorization?

Observability contains more than technical figures. A trace can contain prompts, retrieved chunks, tool arguments, or exception details. An evaluation case can contain real user questions, gold answers, evidence, customer references, and reviewer comments. A cost dashboard can reveal which tenant uses models heavily or is experiencing errors.

| Asset | Contents | Risk if permissions are too broad |
|---|---|---|
| **Metrics** | Request count, latency, token usage, cost, error rate. | Inferring tenant activity, scale, or behavior. |
| **Traces** | Span attributes/events, provider calls, retrieval/tool flow. | Exposing prompts, document references, arguments, or PII. |
| **Logs** | Structured fields, exceptions, audit and application messages. | Exposing secrets, raw payloads, or business data. |
| **Evaluation datasets** | Inputs, expected answers, gold facts, evidence, labels. | Reading production data or benchmarks belonging to another tenant. |
| **Evaluation results** | Judge rationales, scores, human annotations, failure examples. | Exposing case content or internal commentary. |
| **Prompt/model registry** | Prompt templates, model configurations, release metadata. | Exposing system instructions, endpoints, and sensitive configuration. |
| **Reports/exports** | CSV, JSON, attachments, screenshots. | Creating hard-to-revoke copies shared out of scope. |
| **Alerts/notifications** | Error snippets, trace links, tenant/service context. | Sending sensitive content to unintended recipients. |

### 2.1. Access Control Is Part of the Data Lifecycle

Authorization does not happen only when opening a dashboard. It applies at ingest, query, search, drill-down, export, share, annotate, delete, and restore. A user may be allowed to view aggregate metrics without opening detailed traces; an evaluator can read an assigned dataset without permission to edit production prompts; a platform admin can manage backends without automatically needing to read raw conversations.

### 2.2. Do Not Use One Admin Role for Every Job

Shared admin accounts create excessive privilege scopes and make audit accountability difficult. Separate infrastructure administration, data stewardship, quality evaluation, and service operations roles. Special privileges should be granted only when tied to a specific task, time limit, and corresponding audit.

## 3. Authentication and Authorization

These two steps answer two distinct questions:

- **Authentication (AuthN):** verifies who the calling person or service is.
- **Authorization (AuthZ):** decides what that identity may do on which resource, within which tenant, and for which purpose.

Example: someone logs into the observability platform successfully (AuthN) but is only permitted to read traces for the `support-ai` service in an assigned tenant (AuthZ). Valid login does not equate to viewing all data.

### 3.1. Human User Identities

Applications typically authenticate users via an OIDC/OAuth2 identity provider or SSO. The backend must verify issuer, audience, signature, expiration, and claims per configuration. Never manually decode a JWT and trust the payload; decoding does not verify signatures.

### 3.2. Machine Identities and Service Accounts

Applications, collectors, exporters, evaluation workers, and scheduled jobs need dedicated identities. Prefer workload identities or short-lived credentials when supported by the platform. Never use a developer's access token as a credential for production services.

### 3.3. Authorization at Every Boundary

A request may cross gateways, observability backends, datasources, query APIs, and object stores. Each backend must know the identity or receive a verified assertion from a trusted gateway. Never treat browser-sent headers or span attributes as authorization proof.

## 4. Defining Resources and Permission Scopes

Before designing roles, list the resources that can be read or modified.

| Resource | Example operations |
|---|---|
| **Service** | View telemetry for a specific service; view service metadata. |
| **Environment** | Read staging; read production; view deployment comparisons. |
| **Signal** | Query metrics, logs, or traces. |
| **Trace** | Open trace, inspect span details, download trace JSON. |
| **Dataset** | List datasets, read cases, add annotations, create versions. |
| **Evaluation run** | Start run, read results, compare versions, cancel run. |
| **Prompt/model version** | View, propose change, approve, publish. |
| **Report** | View, export, share, delete. |
| **Access policy** | Grant/revoke membership, assign roles, change retention. |
| **Audit record** | Search access events, export audit evidence. |

Scopes can include tenant, project, service, environment, dataset, classification, region, and time range. A permission like `TRACE_READ` should be understood alongside its scope; without explicit scope, it easily turns into system-wide read permission.

## 5. RBAC and ABAC

### 5.1. Role-Based Access Control (RBAC)

RBAC assigns permissions to roles, then assigns roles to users or service identities. Example:

```text
ROLE_ONCALL:
  - METRIC_READ
  - TRACE_READ_REDACTED
  - LOG_READ_REDACTED

ROLE_EVALUATOR:
  - DATASET_READ_ASSIGNED
  - EVALUATION_RUN_CREATE
  - EVALUATION_RESULT_READ

ROLE_REVIEWER:
  - DATASET_CASE_READ_ASSIGNED
  - HUMAN_LABEL_WRITE

ROLE_DATA_STEWARD:
  - DATASET_POLICY_READ
  - RETENTION_MANAGE
  - DELETION_REQUEST_REVIEW
```

These are illustrative role/permission names, not default Spring or observability vendor roles. Roles must be mapped to tenant/project/service scopes and data classifications.

### 5.2. Attribute-Based Access Control (ABAC)

ABAC decides based on attributes of the principal, resource, action, and context. For example, a policy might allow access if:

```text
principal.role contains EVALUATOR
AND principal.tenant == resource.tenant
AND resource.classification <= principal.clearance
AND action == DATASET_CASE_READ
AND request.purpose == APPROVED_EVALUATION
```

ABAC is useful when a role can access multiple tenants/projects or data has varying classifications. Attributes must come from trusted sources: authenticated principals, managed resource metadata, and backend-generated/verified context.

### 5.3. Combining RBAC and ABAC

RBAC defines baseline permission groups; ABAC constrains resources and context. For example, the `EVALUATOR` role permits reading evaluation cases, while ABAC restricts access to assigned datasets, belonging to a verified tenant, and within the active assignment window.

### 5.4. Deny by Default

If no explicit policy allows access, deny it. If the policy service is unavailable, never fall back to broad permissions. The backend may return 403/404 per policy without disclosing resource existence.

## 6. Least Privilege and Role Matrix

Users should hold only the minimum permissions needed for their current work. The following table is a starting point; each permission must still be constrained by tenant, service, environment, and classification.

| Role | Metrics | Logs/traces | Evaluation content | Policy management |
|---|---|---|---|---|
| **On-call engineer** | Read assigned scope. | Read redacted copies; raw only via incident approval. | No default read. | No. |
| **AI engineer** | Read technical metrics and traces. | Read minimized copies. | Read synthetic/assigned datasets. | Propose changes. |
| **Evaluator service** | Write permitted evaluation metrics. | No need to read full logs. | Read cases within run/tenant scope. | No. |
| **Human reviewer** | No direct access needed. | No default read. | Read assigned samples; write labels. | No. |
| **Data steward** | View aggregates for governance. | Only when needed for investigation. | Manage purpose, retention, access. | Yes within data scope. |
| **Platform admin** | Manage infrastructure. | Manage pipelines/backends. | Raw content requires separate elevated access. | Platform administration, audited. |
| **Security auditor** | Read granted evidence. | Read audit/security events. | Only when audit scope requires. | Read policies and access history. |

### 6.1. Separate Read and Write Permissions

`DATASET_READ` should not automatically include `DATASET_EDIT`, `DATASET_DELETE`, or `DATASET_EXPORT`. `PROMPT_VIEW` differs from `PROMPT_PUBLISH`. `TRACE_READ` differs from `TRACE_SHARE`. Use distinct permissions to limit the blast radius of a compromised account.

### 6.2. Time-Bounded Permissions

Sensitive roles should have expirations or periodic reviews. Temporary assignments for evaluators/reviewers need start dates, end dates, dataset scopes, and owners. Revoke assignments when runs finish or users leave the team.

### 6.3. Do Not Share Accounts

Every user needs a distinct identity so audits show who read/exported data. Service accounts must also be separate per workload and environment, never shared between staging and production.

## 7. Data Classification and Access Levels

An access policy should account for data classification:

| Level | Examples | Recommended access approach |
|---|---|---|
| **Public/low risk** | Aggregate latency without identifiers. | Can be shared broadly within the organization. |
| **Internal** | Service topology, model family, release metadata. | Internal staff with a business need. |
| **Confidential** | Tenant-level metrics, redacted traces, evaluation scores. | Specific roles and tenant/project scope. |
| **Restricted** | Raw prompts, PII, retrieved private documents, tool payloads. | Purpose-bound, assignment/elevated access, audited, and short retention. |
| **Secret** | API keys, passwords, bearer tokens, private keys. | Secret manager/identity system; never displayed in observability UI. |

Classification must be applied consistently from ingestion to query/export. If a trace contains one span with Restricted content, the entire trace view or export may need handling at the highest sensitivity level or under a field-level policy.

## 8. Protecting Queries and APIs at the Backend

This is the most critical boundary: authorization must be checked where data is actually returned.

### 8.1. Do Not Filter Only at the Dashboard

A dashboard variable `tenant=A` can be changed to `tenant=B`. Users can also call query APIs directly or alter requests from the browser. If the datasource credential can read all tenants, UI filters cannot prevent cross-tenant access.

The backend/gateway must:

1. Authenticate the caller.
2. Resolve tenant membership and roles.
3. Identify the resource/signal being queried.
4. Enforce tenant/service/environment/classification scope at the query layer.
5. Check permissions on drill-downs, exports, and linked resources.
6. Record audit events for sensitive actions.

### 8.2. Query Rewriting and Policy Enforcement

A gateway can inject predicates based on the authenticated principal before querying the backend. Ensure users cannot override predicates via raw queries, subqueries, alternate APIs, or other datasource routes. If the backend supports native tenant authorization, prefer enforcement at the backend and use the gateway as an additional layer.

### 8.3. Do Not Treat Resource IDs or Trace IDs as Permissions

Trace IDs, dataset IDs, and case references are merely identifiers. The backend must still check whether the caller is authorized to read resources belonging to that tenant/project. Hard-to-guess IDs are not authorization.

### 8.4. APIs Must Protect Every Operation

Check `list`, `get-by-ID`, `search`, `query`, `export`, `share`, `delete`, `annotate`, and bulk operations individually. A `list` endpoint with proper filtering does not prevent data leaks if a `get-by-ID` endpoint skips tenant checks.

## 9. Authorizing Logs, Metrics, and Traces

The three signals have different structures and risks; read permissions should be separated according to need.

### 9.1. Metrics

Metrics are typically used for dashboards and alerts. Broader read access for aggregates can be granted, though tenant-level labels, exemplars, or rare dimensions can reveal customer behavior. Control queries, cardinality, exports, and drill-downs from metrics to traces.

### 9.2. Logs

Logs can contain exceptions, user content, request context, and secrets from improper logging. Prefer giving on-call engineers read access only to minimized structured logs; raw logs require narrow permissions, time limits, and auditing. Never use a shared log index with broad read access if it contains Restricted data.

### 9.3. Traces

Traces can link model calls, retrievers, and tools. Read permissions for trace metadata can be broader than permissions for span events or content attributes. If the backend supports field-level filtering, use policies to hide raw prompts/responses from regular roles. Otherwise, separate raw evaluation content into a dedicated store.

### 9.4. Linked Signals

A metric exemplar can open a trace; a log record can carry a Trace ID; an alert can contain a deep link. Permissions must be re-checked when a user follows the link. Never let metric read permissions automatically grant trace content read permissions.

## 10. Dashboards, Exports, Share Links, and Notifications

A dashboard can appear safe in its UI yet remain unsafe along secondary paths.

### 10.1. Dashboards

- Datasource credentials must be scoped to the user or gateway policy.
- Dashboard variables are conveniences, not security controls.
- Never embed static admin tokens in the browser.
- Restrict query editors/raw queries for roles that do not need them.
- Hiding panels does not replace API authorization.
- Test dashboards by modifying variables, queries, and resource IDs.

### 10.2. Exports

CSVs, JSONs, PDFs, and screenshots create copies outside the original retention/backend. Enforce separate export permissions, limit fields/rows/time ranges, watermark or audit when needed, and apply storage policies to exported files. Never send raw evaluation content via email/chat just because the recipient has dashboard viewing access.

### 10.3. Shared Links

Shared links must have expirations, scopes, recipient/access policies, and revocation support. If using bearer links, treat the link as a credential; do not put it into logs or public tickets. Prefer links requiring login and re-checking authorization on every open.

### 10.4. Alerts and Notifications

Alert payloads should contain error category, service, time window, and a protected link. Avoid attaching prompts, document chunks, or raw exceptions. Verify recipient groups and link-opening permissions before sending.

## 11. Managing Access to Evaluation Datasets

Evaluation stores require separate policies because cases can contain more detailed content than operational telemetry.

### 11.1. Permissions by Dataset and Operation

Separate permissions:

```text
DATASET_LIST
DATASET_METADATA_READ
DATASET_CASE_READ
DATASET_CASE_ANNOTATE
DATASET_CASE_CREATE
DATASET_VERSION_CREATE
DATASET_EXPORT
DATASET_DELETE
EVALUATION_RUN_CREATE
EVALUATION_RESULT_READ
```

Do not lump everything into `DATASET_ADMIN`. For instance, reviewers need only `DATASET_CASE_READ` for assigned cases and `DATASET_CASE_ANNOTATE`; they do not need to export the entire dataset or delete versions.

### 11.2. Dataset Scope

Dataset access can be scoped by tenant/workspace, project/product feature, dataset classification, dataset version and evaluation run, case assignment or reviewer group, environment/source kind (synthetic, curated, production-derived), purpose, and expiration.

### 11.3. Case-Level Authorization

A user may be permitted to read dataset metadata without reading every case. The backend must check assignment, tenant scope, and classification when fetching each case, including bulk read endpoints. Never return the whole dataset and rely on the UI to hide unauthorized cases.

### 11.4. Raw Content vs. Redacted Content

Maintain two separate permissions: reading redacted cases and reading raw cases. Raw access should require a specific purpose, elevated role, short duration, and auditing. If a redacted case suffices for review, do not grant raw access out of convenience.

### 11.5. Evaluation Results Do Not Imply Evidence Viewing Rights

A user may be allowed to view aggregate scores without opening gold answers, source documents, or judge rationales. Separate `EVALUATION_RESULT_READ` from `EVALUATION_EVIDENCE_READ`.

## 12. Access Control in Online and Offline Evaluation

### 12.1. Online Evaluators

Evaluators running in the request path should receive only policy-permitted inputs. The evaluator's service identity has permission to read only the required cases/context, not to query across an entire tenant. Outputs are typically standardized verdicts, scores, criteria, and references.

### 12.2. Offline Evaluation Workers

Batch workers need dedicated workload identities, dataset assignments, tenant scopes, and run-specific permissions. Job messages must be authenticated; workers must not trust arbitrary dataset IDs or tenant IDs from messages. Results written back to stores must preserve corresponding provenance and access scopes.

### 12.3. LLM-as-Judge Providers

Sending cases to an external judge model constitutes data sharing with another processor. Internal dataset read permissions do not automatically permit exporting content to a provider. Separate policies are needed for data minimization, approved providers, regions, purpose, retention, and auditing.

### 12.4. Human Review

Reviewers see only assigned cases, redacted content when sufficient, and the corresponding rubric version. Reviewers should not bulk-download raw datasets or view other tenants by altering URLs. Audit events whenever raw content is opened, labels change, or data is exported.

## 13. Service Identities, Collectors, and Exporters

Users are not the only principals needing authorization. Observability infrastructure is also a set of principals with data read/write permissions.

### 13.1. Separate Identities by Workload

| Workload | Suggested least-privilege permissions |
|---|---|
| **Spring AI application** | Send telemetry to collector; do not query backend unless needed. |
| **OTel Collector** | Receive telemetry from authorized workloads and export to configured destinations. |
| **Metrics scraper** | Scrape assigned endpoints/targets. |
| **Evaluation worker** | Read assigned datasets/runs and write results to the right scope. |
| **Report generator** | Read permitted aggregates/results, write reports to dedicated namespace. |
| **Dashboard datasource** | Query scope constrained by backend/gateway; avoid admin-wide credentials. |

### 13.2. Collectors Are Not All-Powerful Users

Collectors need to receive/export telemetry, not read every dataset or query backends. If a collector has processors that inspect fields to transform, grant permissions and network paths accordingly. Protect exporter configs/secrets; never log tokens, endpoints with signed queries, or credentials.

### 13.3. Workload-to-Workload Authentication

Prefer mTLS, workload identity, or short-lived tokens. Verify peer identity at receivers/gateways. Never leave unauthenticated OTLP receivers publicly open where they could accept spoofed telemetry or be abused to flood the backend.

### 13.4. Separate Write and Read Credentials

Credentials for writing telemetry should not automatically grant read, query, or delete permissions. Dashboard credentials should not be able to modify collector configs. Separate write-only ingestion, read-only query, admin, and export roles.

### 13.5. Managing Rotation and Revocation

Service credentials need owners, expiry/rotation plans, scopes, and audits. When a workload is decommissioned, disable its identity at the issuer/backend, update deployments, and check remaining active tokens/caches. Never merely delete the secret from config files.

## 14. Tenant-Aware Authorization and Purpose Limitation

A person may belong to multiple tenants without having permission to read all data in every tenant. The backend must combine roles with tenant scope and resource attributes.

### 14.1. Policy Logic Example

```text
ALLOW when:
  principal.authenticated == true
  AND principal.role includes DATASET_REVIEWER
  AND principal.activeTenant == resource.tenant
  AND principal.assignment includes resource.dataset
  AND resource.classification <= principal.clearance
  AND request.purpose == EVALUATION_REVIEW
  AND assignment.expiresAt > now
```

This is illustrative logic. `activeTenant`, `assignment`, and `purpose` must be resolved/validated by the backend from identity, workflow, and policy registries. Do not trust browser- or model-sent values without verification.

### 14.2. Purpose-Bound Access

Permission to read a raw case to adjudicate a specific bug should not automatically permit using that case as training data, a shared benchmark, or a demo. Purpose is an attribute of the access request and must be checked at the policy layer.

### 14.3. Break-Glass Access

Break-glass is emergency privilege, not a standing admin role:

1. The user cites an incident/ticket and justification.
2. The system grants temporary permission with a specific scope.
3. If process requires, a second person approves.
4. Access has a short expiration and revokes automatically.
5. Every read/export is audited.
6. After the incident, review usage and revoke remaining privileges.

Never use break-glass to bypass all tenant boundaries or disable auditing.

## 15. Spring Security Example: Protecting Observability Endpoints

The example below uses Spring Security Resource Server and method security. Roles/permissions are authorities supplied by an identity/policy mapping system; this is not a complete configuration for every application.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class ObservabilitySecurityConfiguration {

    @Bean
    SecurityFilterChain observabilityApi(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers("/api/observability/**")
                    .authenticated()
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth -> oauth.jwt(Customizer.withDefaults()))
            .build();
    }
}
```

The health endpoint should be public only if its response discloses no sensitive details and deployment policy permits. The JWT decoder must be configured with appropriate issuer/audience and authorities mapping. Method-level authorization below still needs to verify tenant/resource scope.

### 15.1. Protecting Operations by Permission

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class EvaluationDatasetController {

    private final EvaluationDatasetService datasets;

    public EvaluationDatasetController(EvaluationDatasetService datasets) {
        this.datasets = datasets;
    }

    @GetMapping("/api/observability/datasets/{datasetId}")
    @PreAuthorize("hasAuthority('DATASET_METADATA_READ')")
    public DatasetMetadata getDataset(@PathVariable String datasetId) {
        return datasets.getMetadataForCurrentPrincipal(datasetId);
    }
}
```

The annotation checks broad permission. The service must still verify tenant, dataset assignment, classification, and purpose; never look up a dataset by ID alone and return it. If the method can be invoked via an internal path bypassing security proxies, ensure authorization sits at the service boundary or all call paths are controlled.

## 16. Java Example: Authorization at the Service Layer

Example illustrating a policy service checking both principal and dataset resource:

```java
public DatasetMetadata getMetadataForCurrentPrincipal(String datasetId) {
    PrincipalContext principal = principalContext.requireAuthenticated();
    DatasetMetadata dataset = datasetRepository
        .findMetadataById(datasetId)
        .orElseThrow(DatasetNotFoundException::new);

    accessPolicy.requireAllowed(
        principal,
        dataset,
        DatasetAction.METADATA_READ,
        AccessPurpose.OPERATIONS
    );

    return dataset;
}
```

`PrincipalContext`, `DatasetAction`, `AccessPurpose`, and `accessPolicy` are internal abstractions. Repository queries and policies should avoid exposing metadata of other tenants; filter by tenant directly in the repository rather than loading metadata first if IDs can be enumerated. The backend should return consistent responses per policy when a resource does not exist or the caller is not permitted to know it exists.

### 16.1. Case-Level Authorization

```java
public EvaluationCase readAssignedCase(String caseRef) {
    PrincipalContext principal = principalContext.requireAuthenticated();
    EvaluationCaseMetadata metadata =
        caseRepository.findMetadataForAuthorizedScope(
            caseRef,
            principal.tenantScope()
        ).orElseThrow(CaseNotFoundException::new);

    accessPolicy.requireAssignment(principal, metadata);
    accessPolicy.requirePurpose(
        principal,
        AccessPurpose.EVALUATION_REVIEW
    );

    return restrictedContentStore.read(metadata.contentReference());
}
```

This is illustrative pseudocode. The restricted content store must also enforce authorization, encryption, and auditing; do not treat authorization at the metadata repository as sufficient if object storage has public URLs or broad bucket credentials.

## 17. Auditing Access and Managing Permission Lifecycles

Audit records must answer who did what, on which resource, when, under what purpose, and with what outcome. Audits must not contain the raw content the user just viewed.

### 17.1. Essential Audit Events

- Login/SSO outcomes and service identity authentication.
- Role/permission grants, changes, expirations, and revocations.
- Dataset/case/trace/log queries with resource scope.
- Raw content access and break-glass usage.
- Exports, downloads, share link creation/opening/revocation.
- Evaluation run creation/cancellation and reviewer annotations.
- Retention/deletion policy changes and deletion outcomes.
- Denied access and policy evaluation failures.

### 17.2. Illustrative Audit Event Schema

```json
{
  "event": "evaluation.case.read",
  "actorRef": "principal-ref-71",
  "actorType": "human",
  "tenantRef": "tenant-ref-opaque-A",
  "resourceRef": "case-ref-opaque-92",
  "action": "DATASET_CASE_READ",
  "purpose": "EVALUATION_REVIEW",
  "policyVersion": "access-v5",
  "decision": "allow",
  "timestamp": "2026-11-27T10:15:00Z"
}
```

The schema above is an internal example. Use classified opaque references; never record emails, prompts, retrieved text, secrets, or raw queries. Audit stores require write protection, access control, retention, and tamper/deletion detection.

### 17.3. Access Reviews

Periodically or upon personnel changes:

1. List user/service identities and role assignments.
2. Identify the owner and purpose of each permission.
3. Find unused, overly broad, or expired-yet-unrevoked permissions.
4. Confirm reviewers/evaluators still hold valid assignments.
5. Revoke excess permissions and check remaining active tokens/sessions.
6. Record review results and approvers.

### 17.4. Break-Glass Must Have Post-Incident Review

After emergency access expires, inspect queries, exports, viewed resources, and any generated files. Post-incident reviews catch out-of-purpose access or data copied elsewhere.

## 18. Retention, Deletion, and Exported Copy Permissions

Access controls must follow data throughout its lifecycle:

- An archived dataset does not mean read permissions broaden.
- Exports need owners, classifications, expirations, and access policies.
- Share links must be revoked when recipients change roles or purposes end.
- Backups and object versioning must be factored into the deletion lifecycle.
- Aggregate reports can still disclose small tenants if cohort counts are too low.
- Audit records retain proof of access without retaining raw content.

When source data is deleted, check derived datasets, caches, reports, attachments, reviewer exports, and search indexes per policy. A downloaded CSV does not vanish when dashboard permissions are revoked.

## 19. Testing Authorization

Authorization tests must cover positive and negative paths, APIs as well as UIs, and every secondary access path.

### 19.1. Test Matrix

| Test | Scenario | Expected outcome |
|---|---|---|
| **ACL01 — Unauthenticated** | Call query API without token. | 401 or response per gateway policy. |
| **ACL02 — Missing role** | Logged-in user lacks `TRACE_READ`. | Access denied. |
| **ACL03 — Wrong tenant** | User A reads tenant B's dataset/trace. | Backend does not return B's data. |
| **ACL04 — Wrong classification** | Role limited to Confidential accesses Restricted resource. | Denied or returns minimized view per policy. |
| **ACL05 — Dashboard bypass** | Modify tenant variable/raw query in dashboard. | Backend still enforces principal's scope. |
| **ACL06 — Direct API** | Call get-by-ID/export API outside UI. | Authorization checked identically. |
| **ACL07 — Trace link** | User with metrics access opens trace detail. | Allowed only with `TRACE_READ` in scope. |
| **ACL08 — Dataset assignment** | Reviewer reads unassigned case. | Denied. |
| **ACL09 — Raw content** | On-call reads raw prompt without elevated permission. | Redacted view only or denied. |
| **ACL10 — Export** | User has read but lacks export permission. | Export denied. |
| **ACL11 — Shared link** | Expired or revoked link. | Cannot be opened, even with the URL. |
| **ACL12 — Service identity** | Collector uses dashboard credential to query backend. | Denied per privilege separation. |
| **ACL13 — Token expiry** | Expired token or wrong audience used. | Authentication fails. |
| **ACL14 — Break-glass** | Emergency privilege expires. | Access revoked and audit intact. |
| **ACL15 — Audit integrity** | Regular principal attempts to edit/delete audit. | No permission. |
| **ACL16 — Bulk endpoint** | Send multiple case IDs including out-of-scope cases. | No out-of-scope data in response. |
| **ACL17 — Secondary path** | Access object storage/report URL directly. | Store checks permissions or URL is expired/properly scoped. |
| **ACL18 — Access revocation** | Role revoked while old session/token exists. | Policy takes effect within defined revocation window. |

### 19.2. Synthetic Access Markers

Use fake data:

```text
TENANT_A_TRACE_PRIVATE_71A
TENANT_B_TRACE_PRIVATE_82B
DATASET_A_CASE_SECRET_31C
DATASET_B_CASE_SECRET_42D
```

Create separate traces/cases for both tenants. Test queries, drill-downs, exports, share links, dashboard variables, and direct APIs with each identity. Inspect response bodies, logs, downloaded files, and audit trails to confirm markers are returned only to principals in the right scope.

### 19.3. Automated Permission Matrix Testing

Test fixtures can express `(principal, resource, action, expected decision)` tuples. Whenever roles or policies change, rerun the entire matrix to catch unintended privilege expansion. Tests must also verify denial reason categories and ensure no unauthorized resource metadata leaks.

## 20. Practical Exercise

A Spring AI operations team has the following setup:

- Grafana dashboard uses a single datasource credential with permission to query all tenants.
- On-call engineers are granted permission to view metrics.
- Evaluation reviewers are assigned only tenant A's dataset.
- Tempo traces contain prompts and retrieved chunks.
- Evaluation API has `get-by-ID` and `CSV export` endpoints.
- A scheduled evaluator worker shares a service token with the dashboard.

### Questions

1. List all permissions granted too broadly or lacking separation.
2. Why is filtering dashboards by tenant insufficient protection?
3. Design a permission matrix for on-call, evaluator, reviewer, and platform admin.
4. How should prompts/retrieved chunks in traces be handled?
5. Which attributes must `get-by-ID` and `export` endpoints verify?
6. Why should the scheduled worker not use the dashboard token?
7. Design break-glass access for on-call engineers needing raw traces during an incident.
8. Propose six critical audit events.
9. Name eight access-control tests required before release.
10. If a CSV was downloaded before permissions were revoked, what must be done?

### Suggested Answers

**1.** The datasource credential spans all tenants, on-call needs only metrics yet could query deeply, traces contain raw content, the export endpoint needs separate permission, and the evaluator worker shares an identity with the dashboard.

**2.** Users can alter dashboard variables or call the datasource API directly. The backend/gateway must authenticate the principal and enforce tenant scope on queries/exports.

**3.** On-call reads aggregate metrics and redacted telemetry in scope; evaluator reads assigned datasets/runs; reviewer reads assigned redacted cases and writes labels; platform admin manages infrastructure with separate break-glass raw access.

**4.** Do not store raw prompts/chunks in operational traces. Use metadata and opaque case references; store redacted content in a restricted evaluation store when policy permits.

**5.** Principal identity, tenant membership, dataset assignment, classification, action permission, purpose, expiration, and export scope.

**6.** Workers need permission to read datasets/runs and write results; dashboards need read-only queries. Separating identities reduces privileges and pinpoints the exact actor in audits.

**7.** Require incident/ticket, approval if policy demands, service/tenant/time-range scope, short expiration, auditing of every read/export, and post-incident review.

**8.** Login, role grant/revoke, trace query, raw content access, dataset case read, CSV export, break-glass grant/use, and policy change.

**9.** Unauthenticated request, missing role, wrong tenant, dashboard bypass, direct API, case assignment, export permission, and service identity separation.

**10.** Identify storage locations, recipients, and copies; revoke links/credentials if any; request handling/deletion per policy and organizational procedure; record audits and assess sharing scope. Revoking dashboard permissions does not delete downloaded CSV files.

## 21. Key Takeaways

Managing access to observability and evaluation data starts with reliable authentication, followed by authorization checking role, tenant, resource classification, purpose, and duration. RBAC establishes baseline rights; ABAC constrains resources and context; deny by default and least privilege shrink incident impact. Backends must enforce queries, get-by-ID, drill-downs, exports, share links, and object access; dashboard filters or Trace IDs are not security boundaries. Separate identities across human users, applications, collectors, exporters, evaluators, and dashboard datasources; separate ingest from query, read from export, and redacted content from raw content. Audit access, review roles periodically, manage break-glass access, and test positive/negative paths across both APIs and secondary paths. That way, the team can still investigate latency, cost, and Spring AI quality while protecting prompts, RAG documents, tool data, and evaluation cases.

### References

- [Spring Security — Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/index.html): authorization rules in Spring applications.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): protecting service methods with annotations and authorization managers.
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): validating JWT access tokens.
- [OpenTelemetry — Security](https://opentelemetry.io/docs/security/): securing instrumentation, transport, and collectors.
- [OpenTelemetry — Collector Configuration](https://opentelemetry.io/docs/collector/configuration/): receivers, processors, exporters, and pipelines.
- [Grafana — Authentication and Authorization](https://grafana.com/docs/grafana/latest/administration/authentication/): authentication and permission management; apply per version/deployment.
- [Grafana — Role-Based Access Control](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/): roles, permissions, and access scopes.
- [PostgreSQL — Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html): database-level row access policies.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): authorization verification principles.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): controlling data and access permissions for logs.
