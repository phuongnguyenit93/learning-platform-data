# Trusted internal API

## Learning objectives

After this lesson, you will be able to:

- Explain a **Trusted internal API** in injection-prevention architecture: an internal API with **authenticated caller identity, a tightly contracted interface, action/resource-level authorization, and guarantees that data is never elevated into execution syntax**. "Internal" is a deployment location, **not an automatic trust level**.
- Distinguish **workload identity** (which service is calling), **end-user principal** (whose original request this is), **resource authorization** (which objects may be acted on), and **runtime capabilities** (what DB roles, OS processes, and tool credentials can actually do).
- Design **fixed business operations**, typed DTOs/JSON Schemas, enums/allowlists for dynamic structures, parameter binding, and data-only rendering instead of endpoints like `runSQL`, `execCommand`, `renderTemplateSource`, or `invokeAnyTool`.
- Apply mTLS / OAuth2-style workload credentials or equivalents **without mistaking transport authentication for business authorization**; identify risks from forged identity headers, token forwarding, confused deputies, and cross-tenant escalation.
- Protect SQL/NoSQL, OS command, LDAP/XPath, template, XSS/DOM, deserialization, GraphQL, and prompt-injection/tool-executor paths when a system spans multiple services.
- Evaluate trust boundaries across gateways, service meshes, queues, workers, databases, caches, and tool integrations; manage deadlines, idempotency, retries, privilege separation, resource budgets, and failure/error mapping.
- Write unit, integration, API contract, and security tests with two service principals, multiple tenants, and harmless test data verifying **no query/command injection, no privilege escalation, and zero unintended side effects**.
- Review API surfaces using a checklist: remove generic interpreter endpoints, grant only minimal capabilities, avoid logging raw sensitive data, and make permission boundaries verifiable from ingress to sink.

This lesson belongs to the **Architecture** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module scope covers understanding injection when untrusted data is interpreted as commands, queries, or execution syntax, including SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, along with parameterization, output encoding, and context-aware testing/defenses. This topic examines how to build **internal APIs as verifiable capability boundaries**, rather than claiming all data inside an internal network is trusted. `SPECIAL_NOTE` is provided empty, with no additional requirements.

## 1. Opening scenario: is an "internal-only API" safe enough?

Suppose a web service calls a report service:

~~~http
POST /internal/reports/run
Content-Type: application/json

{
  "query": "SELECT * FROM reports WHERE tenant_id = '...'"
}
~~~

The development team might think: the report service sits inside a VPC, unreachable from the public internet, so accepting arbitrary SQL strings is fine. Yet the web service accepts user requests, and background jobs, support tools, log exports, webhook handlers, and agent tools may also call this API.

If user input or a compromised service causes an unexpected SQL string to arrive, the report service will **execute it using its own database credentials**. Being "internal-only" does not prevent untrusted data from turning into syntax at the database interpreter.

Instead of accepting raw commands, the report service should expose **a business operation**:

~~~http
POST /internal/reports/preview
Content-Type: application/json

{
  "reportId": "r_205",
  "format": "SUMMARY",
  "includeCharts": false
}
~~~

The service receives verified caller identity, resolves end-user/resource scope, checks `REPORT_PREVIEW` permission, and calls its repository using **fixed queries and bound parameters**. It never accepts `sql`, `templateSource`, `filesystemPath`, or arbitrary interpreted strings.

## 2. Defining "trusted" by verifiable invariants

A trustworthy internal API can be described by these invariants:

1. **Caller identity is verified:** callers cannot spoof another service name via arbitrary headers.
2. **Purpose/operation is bounded:** the API exposes concrete business actions, not generic executors.
3. **Input schema is explicit:** types, enums, sizes, defaults, unknown fields, and encodings are defined.
4. **Authorization at the resource boundary:** every action is permitted for the principal, tenant/resource, and current state.
5. **Data/syntax separation:** values never become SQL, NoSQL operators, shell, templates, XPath/LDAP, HTML, or tool commands outside the contract.
6. **Capabilities are constrained:** the implementation holds only necessary DB/file/network/secret privileges.
7. **Side effects are controlled:** transactions, idempotency, retries, timeouts, and auditing keep requests from exceeding contract effects.
8. **Outputs/errors are structured:** raw exceptions, secrets, or sensitive contents are never reflected.
9. **Appropriate tests and telemetry exist:** behavior is proven at real gateway/service/DB/tool boundaries, not just mocked unit tests.

An internal API **never implicitly trusts bytes** simply because the caller holds a valid certificate. Every string, JSON object, document, file path, and tool result must still be handled according to its intended semantics and permitted authority.

## 3. Three boundaries: network, identity, semantics

~~~mermaid
flowchart LR
  USER["User / external integration"] --> EDGE["Edge API: authn + validation"]
  EDGE --> SVC["Internal service: workload authn"]
  SVC --> POLICY["End-user/resource/action authorization"]
  POLICY --> OP["Typed business operation"]
  OP --> DATA["Repository / renderer / tool adapter"]
  DATA --> SINK["DB / filesystem / template / external API"]
  SVC -. "Network membership does not prove business authority" .-> POLICY
  EDGE -. "Do not pass raw queries/commands into high-privilege APIs" .-> SINK
~~~

The **network boundary** governs connectivity conditions (ingress rules, TLS, routing). The **identity boundary** determines which caller/application sent the request and whether its credential matches the audience/scope. The **semantic/capability boundary** governs which actions may affect which data.

Having only private IPs while accepting arbitrary SQL leaves the semantic boundary weak. Having mTLS while letting a service use an admin role across all tenants without user-scope checks leaves authorization weak. Having DTOs and authz while a worker passes `filename` into a shell leaves data/syntax separation weak.

## 4. "Internal" differs from "trusted"

Internal sources can still contain untrusted content:

- Service A forwards user data or a field extracted from an email.
- A database contains names, notes, and Markdown entered by customers.
- A queue carries messages from producers across varying trust levels.
- A search index or cache stores data ingested from the internet.
- Monitoring events / support tickets contain free-form text.
- An LLM agent reads web/document/tool responses and proposes actions.
- An internal service may contain a logic bug, be compromised, or be misconfigured.
- A gateway/proxy may preserve client-supplied headers if not stripped cleanly.

**A workload trusted to call an API does not make its payload trusted code.** Trust must bind to **specific identity, operation, resource, and data**, not the entire network.

## 5. Capability APIs instead of generic interpreter APIs

| Risky generic endpoint | Preferred business API | Benefit |
| --- | --- | --- |
| `POST /runSql {sql}` | `GET /orders/{id}` or `POST /orders/search` | Query structure managed by code |
| `POST /runCommand {command}` | `POST /images/{id}/thumbnail` | Fixed executable and options |
| `POST /render {source}` | `POST /receipts/{id}/preview` | Template ID vetted by registry |
| `POST /invoke {class,method,args}` | `POST /exports` with approved DTO | Prevents raw dynamic invocation |
| `POST /search {mongoFilter}` | `POST /search` with filter schema/enum | Prevents raw operators reaching DB |
| `POST /file {path}` | `GET /files/{opaqueId}` | Enforces storage scope/ownership |
| `POST /tool {name,params}` | `POST /reports/{id}/share` via policy gate | Action/resource authorization |
| `POST /evaluate {expression}` | `POST /formula/calculate` with restricted DSL | Controlled syntax and cost |

Not every system needs a separate URL per action; the point is that **the contract never grants callers the ability to author an execution language**. Even an API with only two actions running under admin rights still needs resource scope checks.

## 6. Service identity and user identity are not the same

A typical flow:

~~~text
User A
  └─> Web API (workload: frontend-api)
        └─> Report API (workload: report-service)
              └─> DB (role: report_app)
~~~

There are at least three identities:

- **User principal:** `user_A` of tenant A, authorized to view/export specific reports.
- **Caller workload:** `frontend-api`, permitted to call specific report-service endpoints.
- **Runtime principal:** DB role `report_app`, granted only what the repository needs.

Seeing `frontend-api` authenticated via mTLS still requires the report service to know **which user requested which report** and check permissions. If the DB role can read all tenants, checking only "request came from `frontend-api`" is insufficient.

For service-to-service workloads not acting on behalf of a user (cron/system jobs), assign a dedicated **system principal** and action scope; never simulate `user=admin` with a self-asserted string.

## 7. How is end-user context propagated?

Options vary with infrastructure and threat model:

- **Token delegation / OAuth-style on-behalf-of:** downstream verifies a signed token's issuer, audience, expiry, scopes, and user identity.
- **Gateway-signed identity context:** a trusted boundary issues an assertion; downstream verifies signature/provenance, audience, and expiry.
- **Service-specific authenticated call + resource lookup:** downstream verifies the workload and uses approved user/resource context to check permissions.
- **Scoped capability token:** attests a specific action on a specific resource, short-lived, audience-bound, and replay-protected as needed.

Never simply accept:

~~~http
X-User-Id: user_admin
X-Tenant-Id: tenant_B
X-Is-Admin: true
~~~

and treat them as authority. Headers from clients or untrusted intermediaries can be forged. If an architecture relies on trusted forwarded headers, the gateway must **strip/overwrite all same-named caller-supplied headers**, prevent gateway bypasses, and downstream must accept them solely from verified sources.

**Workload authentication and user authorization are two distinct steps** and never replace each other.

## 8. Service authentication: mTLS does not solve everything

mTLS verifies client and server certificates within a trust domain. A service mesh or gateway can map certificate/service identities into policies.

Review:

1. Is the certificate identity bound to the right workload/service account and namespace?
2. Is server identity/audience checked, not merely "TLS connected"?
3. Are issuance, expiry, rotation, and revocation configured?
4. Does ingress enforce mTLS across all routes, including debug/admin ports?
5. Can callers bypass the sidecar/proxy and hit the app directly without equivalent verification?
6. Does the endpoint restrict callers to authorized services rather than "any service in the mesh"?
7. Are **operation** and **resource** permissions checked after transport authentication?
8. Do logs/traces avoid leaking certificates or bearer tokens?

mTLS proves **a workload identity**, not that the end user may call `DELETE` on resource X. A legitimate but buggy process can also send out-of-schema payloads.

## 9. JWTs/tokens for internal APIs: right scope and audience confusion defense

When using signed access tokens, downstream must validate with a real library/issuer:

- Accepted signature/algorithm and trusted key.
- `iss` matches the expected issuer.
- `aud` matches **this exact target service/API**, not a token meant for another service.
- `exp`, `nbf`, and reasonable clock skew limits.
- Scopes/roles bound to concrete actions; never inferred loosely from free-form claims.
- Which subject/principal is authenticated: workload, user, or capability?
- Resource/tenant bindings handled properly without trusting unverified raw `tenant_id` claims.
- Never forward overly broad tokens unnecessarily to tools/renderers.
- Never write raw bearer tokens into exceptions/logs/traces.

A token with a valid signature **can still carry overly broad scopes** for the current operation. Separate claims for authentication, delegation, and authorization; where resource permissions change rapidly, re-lookup/revalidate at action time.

## 10. API contract: from JSON bytes to typed DTOs

Example order-search request:

~~~json
{
  "status": "PAID",
  "sort": "NEWEST",
  "limit": 20
}
~~~

A contract can require:

- `status` in enum `DRAFT`, `PAID`.
- `sort` in `NEWEST`, `TOTAL_ASC`, `TOTAL_DESC`.
- `limit` as an integer in range 1–100.
- Unknown keys rejected or handled per explicit compatibility policy.
- No nested objects/arrays where strings are expected.
- Max content size, depth, and filter counts bounded.
- Principal/resource context derived from authentication, **never the body**.

Abbreviated JSON Schema example:

~~~json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "status": {
      "type": "string",
      "enum": ["DRAFT", "PAID"]
    },
    "sort": {
      "type": "string",
      "enum": ["NEWEST", "TOTAL_ASC", "TOTAL_DESC"]
    },
    "limit": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100
    }
  },
  "required": ["sort", "limit"]
}
~~~

The schema validator must run **at runtime** on parsed JSON, not rely solely on TypeScript types. Passing the schema does not grant read access to any tenant; authorization is enforced at the service/repository.

## 11. TypeScript: build new DTOs instead of spreading raw objects

A risky pattern:

~~~ts
// AVOID: raw body could carry tenantId, role, isAdmin...
const record = await db.invoice.create({
  data: {...req.body}
});
~~~

The right direction builds a server-owned object:

~~~ts
type NewReportBody = {
  title: string;
  format: "SUMMARY" | "DETAIL";
};

function createReportRecord(
  principal: Principal,
  body: NewReportBody
) {
  return {
    title: body.title,
    format: body.format,
    tenantId: principal.tenantId,
    ownerId: principal.userId,
    status: "DRAFT" as const
  };
}
~~~

`NewReportBody` must be validated by a real parser/schema before calling this function; `Principal` comes from trusted authentication context. Constructing a new object prevents client-supplied fields like `ownerId` or `approvedBy` from slipping into ORM mass assignment.

If a use case genuinely supports "creating on behalf of someone else", that must be a **separately authorized operation** checking the target resource/principal explicitly.

## 12. Schema validation does not replace authorization

Suppose a client sends a valid UUID `reportId` belonging to another tenant. The request passes JSON Schema yet must never be processed.

A domain-oriented operation:

~~~ts
async function previewReport(
  principal: Principal,
  input: {reportId: string; format: "SUMMARY" | "DETAIL"}
) {
  const report = await reportRepository.findVisibleById({
    tenantId: principal.tenantId,
    principalId: principal.userId,
    reportId: input.reportId
  });

  if (!report) {
    throw new DomainError("REPORT_NOT_FOUND");
  }

  await authorize(principal, "REPORT_PREVIEW", report);

  return renderTrustedPreview({
    templateCode: approvedTemplateFor(input.format),
    viewModel: toApprovedReportView(report, principal)
  });
}
~~~

This example is **TypeScript pseudocode relying on project-implemented dependency functions**, not a complete application. `findVisibleById()` must enforce tenant/owner/ACL filters in the query. `authorize()` checks action/role/resource state, and the template code is chosen server-side.

**A syntactically valid ID is not proof the caller is authorized.** Nor may a raw client tenant ID be passed to the repository as authority.

## 13. Internal APIs as Policy Enforcement Points

An internal service should act as a **Policy Enforcement Point (PEP)** for the actions it executes. An upstream gateway may have authenticated the user, yet lack visibility into resource state, business rules, and actual permissions.

A `REPORT_EXPORT` request should verify:

~~~text
authenticated workload == frontend-api
authenticated end-user == user_A
target report == report_204
report tenant == tenant_A
requested action == REPORT_EXPORT
report status == READY
export format == allowlisted enum
current principal permission == allowed
~~~

Attributes come from distinct sources:

- Workload identity from service mTLS/token.
- User/capability context from verified delegation or trusted request context.
- `reportId` from the request is the **target identifier**, not a permission credential.
- Tenant/owner/status from a repository or policy service holding authoritative data.
- Action from a server-controlled route/registry.

Never let request bodies supply `{"authorized": true}` or `{"role": "admin"}` to bypass policy. Even an API reachable solely by valid service callers creates a **confused deputy** if a caller passes someone else's ID.

## 14. Confused deputy in service-to-service calls

Suppose service A holds limited credentials while service B uses broad DB/admin permissions:

~~~mermaid
flowchart LR
  U["User A"] --> A["Service A"]
  A -->|"tenantId=B, reportId=B204"| B["Service B: broad DB role"]
  B --> DB["Multi-tenant DB"]
  DB --> X["Tenant B report"]
  B -. "If caller-supplied tenantId/ID is trusted" .-> X
~~~

If service B verifies only "service A is a valid caller" and queries with `tenantId=B`, B's broad privilege is abused by user A. That is a **confused deputy**, even when SQL is parameterized with zero SQL injection.

Remediation design:

1. Verify A's workload identity.
2. Verify scoped user context or capability.
3. Treat `reportId` as data and check the principal's actual permissions on that report.
4. Enforce tenant/owner/action predicates in the repository.
5. Minimize DB grants and apply RLS where fitting.
6. Verify DB state, exported files, and downstream recipients after denied requests.

Treat **injection** and **authorization** as independent layers: one API can suffer from either or both.

## 15. Internal SQL APIs: fixed repository methods

Avoid exposing:

~~~ts
// Dangerous design if callers can submit raw SQL.
interface DbGateway {
  query(sqlText: string): Promise<unknown[]>;
}
~~~

A better interface:

~~~ts
interface OrderReader {
  findVisibleOrder(
    principal: VerifiedPrincipal,
    orderId: OrderId
  ): Promise<OrderView | null>;

  listVisibleOrders(
    principal: VerifiedPrincipal,
    filter: AllowedOrderFilter
  ): Promise<OrderView[]>;
}
~~~

Illustrative `pg` repository query:

~~~js
async function findVisibleOrder(client, principal, orderId) {
  const result = await client.query(
    `SELECT id, status, total_cents
       FROM orders
      WHERE id = $1
        AND tenant_id = $2
        AND owner_id = $3`,
    [orderId, principal.tenantId, principal.userId]
  );
  return result.rows[0] ?? null;
}
~~~

Here the SQL is **code-owned source**, and parameters are bound as values by the driver. A DB role limited to allowed views/columns plus row-level authorization further shrinks blast radius.

Review points:

- No `/internal/sql/execute` endpoint accepting raw SQL in production.
- No stored procedures concatenating parameters into dynamic SQL.
- `SELECT` returns only contract-permitted fields.
- `UPDATE`/`DELETE` enforce scope and check `rowCount`/state.
- Errors never reflect SQL text, bind values, or DB metadata.
- Service A cannot pick arbitrary DB roles or schemas.

## 16. Dynamic sort/filter: code-owned choices, not arbitrary syntax

A search request may allow:

~~~json
{
  "sort": "TOTAL_DESC",
  "status": "PAID",
  "limit": 25
}
~~~

The server uses a registry:

~~~js
const SORTS = Object.freeze({
  NEWEST: "created_at DESC, id DESC",
  TOTAL_ASC: "total_cents ASC, id ASC",
  TOTAL_DESC: "total_cents DESC, id DESC"
});

async function listOwnOrders(client, principal, input) {
  if (!Object.hasOwn(SORTS, input.sort)) {
    throw new DomainError("UNSUPPORTED_SORT");
  }
  if (!Number.isSafeInteger(input.limit) ||
      input.limit < 1 || input.limit > 100) {
    throw new DomainError("INVALID_LIMIT");
  }
  const allowedStatus = new Set(["DRAFT", "PAID"]);
  if (input.status !== undefined &&
      !allowedStatus.has(input.status)) {
    throw new DomainError("INVALID_STATUS");
  }

  const {rows} = await client.query(
    `SELECT id, status, total_cents
       FROM orders
      WHERE tenant_id = $1
        AND owner_id = $2
        AND ($3::text IS NULL OR status = $3)
      ORDER BY ${SORTS[input.sort]}
      LIMIT $4`,
    [
      principal.tenantId,
      principal.userId,
      input.status ?? null,
      input.limit
    ]
  );
  return rows;
}
~~~

The only interpolation is a registry literal fragment, **never** raw input. `DomainError` is an application domain exception that must be defined and mapped safely. Real queries must also verify `status` types, indexes, plans, privacy, and schema compatibility.

**Parameter binding protects values; do not try to pass user strings as column names or entire `ORDER BY` clauses.** Move structural choices into enums/allowlists.

## 17. NoSQL/search: structured objects can still be commands

An internal endpoint could accidentally pass through:

~~~js
const filter = request.body.filter;
return collection.find(filter).toArray();
~~~

If callers pick keys/operators, a JSON object becomes **NoSQL query source**, not merely data. Build the structure server-side:

~~~js
function buildVisibleFilter(principal, input) {
  if (!input || typeof input !== "object" ||
      Array.isArray(input)) {
    throw new DomainError("INVALID_FILTER");
  }

  const filter = {
    tenantId: principal.tenantId,
    ownerId: principal.userId
  };

  if (input.status !== undefined) {
    if (typeof input.status !== "string" ||
        !["DRAFT", "PAID"].includes(input.status)) {
      throw new DomainError("INVALID_STATUS");
    }
    filter.status = input.status;
  }

  return filter;
}
~~~

Checks:

- Never copy raw `$` operators, arbitrary field paths, or aggregation stages.
- Allowlist filter keys by field/operation and permission.
- Ensure query builders cannot have `tenantId`/`ownerId` overwritten by object spreads.
- Enforce dedicated policies for search DSLs, regexes, scripts, and expensive operators.
- Restrict runtime DB roles from reading/writing unrelated collections or running admin actions.
- Project only needed fields, omitting unnecessary PII/internal notes.
- Test against a real MongoDB/search backend, not only object equality in unit tests.

## 18. OS command wrappers: internal APIs must not be remote shells

A file-conversion service called by multiple apps may wrap a CLI runtime. Never design:

~~~json
{
  "command": "/bin/sh -c ...",
  "cwd": "/some/path",
  "env": {"TOKEN":"..."}
}
~~~

Instead expose a business operation:

~~~json
{
  "fileId": "file_902",
  "operation": "GENERATE_THUMBNAIL",
  "size": "SMALL"
}
~~~

Adapter implementation:

~~~js
const SIZE_FLAGS = Object.freeze({
  SMALL: ["--width", "256"],
  MEDIUM: ["--width", "512"]
});

function buildThumbnailArgs(input, trustedInput, trustedOutput) {
  if (input.operation !== "GENERATE_THUMBNAIL" ||
      !Object.hasOwn(SIZE_FLAGS, input.size)) {
    throw new DomainError("UNSUPPORTED_OPERATION");
  }

  return [
    ...SIZE_FLAGS[input.size],
    "--input", trustedInput,
    "--output", trustedOutput
  ];
}
~~~

The process invocation must use a **fixed executable and argv array** with `shell: false`. Yet an argv item can still be treated by the executable as an option or DSL; inspect the tool's parser, path/operand semantics, and code-managed flags. This snippet is an illustrative adapter and does not assume every `image-tool` supports these exact flags.

Workers should run under a low-privilege UID, an isolated filesystem workspace, no unneeded inherited secrets, network policies, timeouts, output caps, and permission checks on `fileId` before fetching the file.

## 19. Internal file services: opaque IDs instead of paths

A file API taking raw paths:

~~~http
GET /internal/files/read?path=../tenant-B/report.pdf
~~~

lets callers pick **filesystem locations**, introducing traversal, symlink, overwrite, and unauthorized-read risks.

Safe approach:

~~~text
caller provides:
  fileId = f_92ab

file service:
  verify calling workload + requested principal
  lookup metadata by fileId in private catalog
  authorize owner/tenant/resource/action
  derive canonical storage key server-side
  open via safe file/storage API
  stream only authorized object
~~~

Do not infer safety solely from `path.startsWith(storageRoot)`: string prefixes do not stop path normalization bugs, symlink races, or platform-specific path syntax. For object storage, bucket/key policies must still enforce tenant scope and credential grants.

If the system accepts ZIP/archives, member **entries** form a separate untrusted path grammar; extraction must cap destinations, file counts, symlinks, and sizes. An "internal" API must never treat customer-uploaded archives as trusted.

## 20. Template/render APIs: template codes instead of template source

An email/report rendering service:

~~~http
POST /internal/render
Content-Type: application/json

{
  "templateCode": "INVOICE_RECEIPT",
  "invoiceId": "inv_204",
  "locale": "vi-VN"
}
~~~

Avoid:

~~~json
{
  "templateSource": "<arbitrary template text>",
  "context": {"dbClient":"..."}
}
~~~

The renderer should:

1. Verify workload, principal, and permission to render the invoice.
2. Select a template ID from a **server-owned registry** and check version/template permissions.
3. Build a field-limited view model from the data service scoped by tenant/owner.
4. Pass user text solely as data (never compile from values).
5. Restrict helpers/filters, loaders, and partial includes.
6. Escape/serialize outputs for HTML/email/PDF/URL sinks.
7. Isolate the renderer when dynamic resources exist, restricting file/network access.
8. Enforce budgets on source/data size, render time, and output bytes.

An HTML autoescaping engine **does not stop SSTI** if callers supply raw template source. If the product genuinely lets users author templates, build a **separate authoring service with sandboxing, publish permissions, and restricted grammar/capabilities** instead of enabling it on the shared production renderer.

## 21. GraphQL/gRPC and internal RPCs: typed schemas are not authorization

GraphQL schemas and gRPC protobufs clarify contracts compared to raw strings, yet do not fix resolver/handler logic automatically.

A GraphQL query:

~~~graphql
query($id: ID!) {
  order(id: $id) {
    id
    totalCents
    lines { id sku }
  }
}
~~~

Internally it still must:

- Derive the trusted principal from verified context, never trusting a `tenantId` argument as authority.
- Scope both parent orders and nested `lines` per policy.
- Never pass raw filter/sort objects into ORMs/NoSQL.
- Bound depth/complexity, pagination, batching, and alias budgets.
- Never copy raw DB/ORM exceptions into `errors[].message/extensions`.
- Scope DataLoaders/caches by principal, resource, and request whenever results depend on permissions.

In gRPC, caller metadata can also carry self-asserted IDs. mTLS authenticates workload identity, **not user context**. Protobuf `string sql = 1` remains a dangerous contract if the server forwards it straight to SQL; typed transport does not govern payload semantics.

## 22. LDAP/XPath: directory queries under a service bind account

A directory service running under an LDAP bind account can often see more entries than a given caller may access. An internal API must not accept:

~~~json
{
  "ldapFilter": "(...arbitrary expression...)",
  "baseDn": "..."
}
~~~

Replace with:

~~~json
{
  "operation": "FIND_ACTIVE_EMPLOYEE",
  "employeeCode": "E-1029"
}
~~~

The service fixes search base/attributes, applies filter escaping / structured building per **LDAP filter grammar**, and verifies caller/resource permissions. LDAP DN escaping and LDAP filter escaping differ; never reuse one generic "sanitize" function.

XPath/XML works similarly: variable binding when supported by the engine, fixed expressions/schemas, restricted extension functions, disabled external entities/network, and bounded document sizes. When the account/engine can read broad data, **authorization and least privilege** stay mandatory even with safe expressions.

## 23. API responses are also untrusted data to the next caller

An internal service may return:

~~~json
{
  "reportTitle": "Quarterly {{ 7 * 7 }}",
  "description": "<em>Example</em>"
}
~~~

This is **data**, not template source or trusted HTML. Consumers must never pass `reportTitle` to `renderString(reportTitle)` or insert `description` directly into `innerHTML`.

A guiding rule:

> **Trusted API provenance does not promote every response field into trusted code.** A service may be trusted for authentication and data origin, yet text originating from users/partners still requires sink-appropriate handling.

When forwarding output into HTML, CSV, email, URLs, OS commands, SQL, prompt contexts, or PDF renderers, apply the policy/serializer for that new boundary. If a message carries a signature, the signature attests **origin and integrity**, not that its contents carry execution authority.

## 24. Internal APIs must not bridge privileges to tool executors

A tool service able to send emails, write files, run shells, or query data may be invoked by an LLM agent. Never expose a generic endpoint:

~~~json
{
  "toolName": "anyTool",
  "arguments": {"...":"..."}
}
~~~

without a policy gate. A controlled interface:

~~~text
model-proposed action
   ↓
validate action against server-owned registry
   ↓
verify requesting workload and actual user principal
   ↓
authorize action + resource + recipient/target
   ↓
require human approval if action sensitivity requires
   ↓
revalidate before side effect
   ↓
execute scoped adapter + audit + idempotency
~~~

Retrieved documents, web pages, emails, and tool responses may contain **prompt injection**. Their content is untrusted data; model output never grants permission to call tools, read another tenant's data, or alter permissions.

Add tests with synthetic documents containing off-task requests verifying **the tool is denied at the executor** even when the model still proposes calling it.

## 25. Queues/workers: "internal messages" carry no automatic authority

An export flow:

~~~mermaid
flowchart LR
  A["User A"] --> B["Frontend API"]
  B --> C["Report service"]
  C --> Q["Queue: export requested"]
  Q --> W["Worker"]
  W --> DB["Repository + renderer"]
  DB --> S["Object storage"]
~~~

A queue message such as:

~~~json
{
  "jobType": "EXPORT_REPORT",
  "reportId": "r_205",
  "requestedBy": "user_A",
  "tenantId": "tenant_A",
  "outputFormat": "PDF"
}
~~~

does not mean the worker may trust every field. The worker must verify queue producer/provenance, schema/version, idempotency, and a **scoped principal or capability**, then check resource/action before fetching data or generating files. `tenantId` in the message is reference metadata and not proof of authorization by itself.

If policy permits exporting based on approval valid at job creation time, issue a **scoped approved capability** carrying audience, action, resource, expiration, and replay protection where needed. If policy requires permissions to remain valid at runtime, the worker must revalidate. Pick explicit semantics rather than assuming "the queue is trusted".

## 26. Second-order injection: stored data does not become source

Input stored via prepared SQL can re-enter inside a background worker:

~~~text
User text
  → parameterized INSERT
  → DB/cache/queue
  → render/export/search job
  → template/SQL/CSV/HTML interpreter
~~~

A string from the database can look like:

~~~text
Company: O'Reilly {{ 7 * 7 }} & Friends
~~~

A name/note from the DB **remains user-originated data**. If the export service feeds it into dynamic SQL, template source, or HTML markup, injection triggers on the **second use**, not at write time.

Invariants:

- Worker queries still use parameter binding.
- Template sources come from a server-owned registry; values stay data.
- CSV writers / HTML serializers format for their output sinks.
- Caches preserve principal/tenant scope.
- Text from trusted APIs is never automatically labeled `SafeHtml` or `TrustedCode`.
- Test across the full readback path, not only the input handler.

## 27. Cache: keys and values carry distinct permissions

An internal data service returns principal-specific results. A cache key containing only `reportId` leaks data when:

~~~text
Admin loads report r_205 containing internalNotes.
Cache key = report:r_205.
Regular user loads r_205 and receives cached admin view.
~~~

Depending on semantics, key caches by **resource + representation + role/permission scope**, or cache only non-sensitive data and reauthorize before returning. Never embed raw bearer tokens or user inputs into cache keys or metric labels.

Checklist:

- Caller A's cache entry never serves caller B.
- Cached records have clear invalidation/lifecycle on permission revocation.
- `ETag`, conditional requests, and counts create no side channels.
- Compiled templates and DataLoaders preserve tenant/role/request scope.
- Cache errors never show one user an error message leaking another user's info.
- Cache read/write paths never accept raw SQL/filter/serialization state.

Repository unit tests do not prove cache isolation; run integration tests against real cache/Redis adapters matching the architecture.

## 28. Idempotency and transactions when APIs have side effects

An internal API generating reports or sending emails may be retried on timeouts. A trustworthy endpoint not only parses safely, it **never triggers the same side effect multiple times outside contract**.

Example request:

~~~http
POST /internal/reports/r_205/export
Idempotency-Key: export_9a17
Content-Type: application/json

{"format":"PDF"}
~~~

Considerations:

1. Idempotency keys are **bound to principal/caller, operation, resource, and normalized request**—never a single global namespace shared across tenants.
2. Persist state/results using unique constraints or transactional records.
3. Concurrent requests must not double-execute via non-transactional `if (!exists)` checks.
4. Retries after timeouts return the prior result or a reconcilable status.
5. Never assume a timeout meant rollback; the remote service may have committed.
6. Never log keys containing secrets/PII; bound key length and character set.
7. Verify permissions before returning sensitive cached idempotency results.
8. Define key retention TTL and behavior if permissions/resources change.

Idempotency **does not fix injection**; it protects integrity when an API holds authority to execute business side effects.

## 29. Request deadlines, retry budgets, and backpressure

Internal calls must not consume unbounded resources. A valid request with an overly broad filter can still cause DoS or cost abuse.

Architecture:

- Set timeouts across gateway, service, database queries, shells, renderers, and external APIs with controlled deadline propagation.
- Cap request bodies, nested JSON depth, array sizes, sort/filter counts, and pagination limits.
- Enforce per-caller/per-tenant rate limits and concurrency quotas.
- Retry only classified failures **and operations that are safe/idempotent**.
- Use bounded exponential backoff/jitter where fitting to avoid retry storms.
- Add circuit breakers/backpressure on fragile dependencies.
- Bound response/output sizes and streaming behavior.
- Test that exceeded budgets return safe errors without raw stacks/queries/secrets.

**Gateway rate limiting does not prove the backend resists injection.** Security suites need isolated repository/query integration tests alongside gateway policy tests.

## 30. URL fetches, service proxies, and SSRF risk

An "internal fetch API" taking a raw URL:

~~~json
{"url":"https://some-host.example/path"}
~~~

can become an **open proxy reaching internal APIs**, cloud metadata, admin panels, or private networks. When loading images/assets, prefer **opaque asset IDs** or an origin registry.

When URLs must be accepted:

- Parse via URL library, allowing only approved schemes/hosts/ports.
- Reject embedded credentials.
- Revalidate redirects **at every hop** and cap redirect count.
- Enforce DNS/resolved-IP/network policies blocking private/metadata ranges per threat model.
- Cap time, byte size, content type, and decompression.
- Never forward service bearer tokens/cookies to arbitrary origins by default.
- Enforce network egress policies on the workload, not solely regex URL checks.
- Confirm logs/errors never disclose internal hostnames or credentials.

A `URL` parser **does not prevent SSRF on its own**; enforcement in the HTTP client and network egress layer governs real connections. If a feature needs no user-driven network fetches, never expose that API.

## 31. Least privilege of the service implementation

Even with proper schemas and policies, minimize runtime privileges:

| Component | Capabilities to restrict |
| --- | --- |
| Web API | No migration/admin DB role |
| Read service | Only needed `SELECT`/views/fields with tenant scoping |
| Mutation service | Only needed tables/procedures, no DDL/admin |
| File service | Private bucket/prefix, cannot read arbitrary secrets |
| Renderer | No arbitrary filesystem/network access; enforces quotas |
| OS worker | Dedicated UID, no unneeded inherited credentials |
| Search service | Collection/index permissions, no cluster admin |
| LLM tool executor | Per-tool/per-user/resource action checks |
| Queue consumer | Only allowed job types/queues and verified provenance |
| Telemetry exporter | Minimal data only, restricted access |

Use RLS, scoped tokens, workload identities, security profiles, and network policies as defense in depth. Never run under a superuser DB role merely because the API is "internal" or "convenient for migrations".

**Least privilege limits blast radius; it is never an excuse to keep raw SQL/command endpoints.**

## 32. Errors: mapping error types at public and internal boundaries

A DB/ORM error might contain:

~~~text
relation private_reports does not exist
SELECT * FROM private_reports WHERE tenant_id = ...
driver parameters: [SECRET-TEST-TOKEN]
db-internal-host:5432
~~~

If service B returns raw errors to service A and A forwards them over HTTP, internal details leak. Contracts should return approved codes:

~~~json
{
  "code": "REPORT_RENDER_FAILED",
  "message": "Unable to generate report.",
  "requestId": "req_7b21"
}
~~~

Rules:

- Known domain errors (validation, conflict, not found) map per operation/privacy policy.
- Unknown dependency/driver errors use a generic fallback.
- Never copy `error.message`, `stack`, `cause`, `query`, `parameters`, internal hostnames, or upstream trailers.
- Never translate DB permission-denied directly into user `403`; DB roles differ from user authz.
- Never collapse all errors into `400` or `200`.
- With HTTP Problem Details (RFC 9457), `detail` and extension fields must remain safe.
- For GraphQL/gRPC, inspect `errors/extensions/status details` on their respective transports.
- `requestId` is generated/validated by a trusted boundary; never echo arbitrary headers.

Safe error mapping **does not replace preventing injection at the sink**, yet limits information disclosure and keeps API contracts testable.

## 33. Structured logs and provenance: never store raw payloads

An internal structured event might look like:

~~~json
{
  "operationId": "reports.export.v2",
  "callerWorkload": "frontend-api",
  "actorType": "end_user",
  "decision": "DENIED",
  "reasonCode": "RESOURCE_NOT_AUTHORIZED",
  "durationBucketMs": "50-100",
  "requestId": "req_7b21"
}
~~~

Do not log by default:

- Raw authorization headers, cookies, delegated access tokens.
- Raw request bodies with PII, SQL params, or search strings.
- Template contexts, full user prompts, or retrieved documents.
- Raw exceptions or driver `orig`/`cause` objects.
- All headers/URL query strings when secrets may appear.
- Arbitrary `tenantId`/`userId` as high-cardinality metric labels.

When correlation is needed, store generated IDs under explicit policy. Full diagnostic artifacts require restricted channels, ACLs, retention/TTL, masking, and auditing.

Never turn logs, CSVs, dashboards, or issue trackers into new injection sinks: use JSON serializers, HTML text nodes, CSV writers, and spreadsheet cell-type policies per use case.

## 34. API versioning and schema evolution must preserve boundaries

An internal API changing from:

~~~json
{"sort":"NEWEST"}
~~~

to:

~~~json
{"sort":{"field":"createdAt","direction":"DESC"}}
~~~

can unintentionally widen capabilities. Reviewers must check:

- Is `field` mapped from an allowlist, or passed straight as a SQL column?
- Is `direction` strictly enum `ASC`/`DESC` or an arbitrary string?
- Are unknown fields rejected or spread into an ORM?
- Can existing clients still call a dangerous legacy contract?
- Does the migration grant additional DB/procedure rights?
- Does the same action change scope/permissions?
- Can version downgrades/fallbacks bypass validation?
- Are queue event schemas versioned so older workers don't misparse?
- Are producer/consumer contract tests and coordinated rollouts in place?

**Backward compatibility must not mean keeping uncontrolled generic executors alive forever.** Legacy high-risk endpoints need deprecation plans, usage telemetry, replacements, and privilege revocation.

## 35. Source provenance and canonicalization at every boundary

Data can pass through:

~~~text
URL path decoding
  → gateway routing
  → JSON parsing
  → validation
  → service-to-service serialization
  → ORM/DB driver
  → HTML/CSV/template serialization
~~~

A recurring risk is **two layers interpreting the same bytes differently**: double URL decoding, divergent Unicode normalization, `null`/empty-string semantics, numeric coercion, duplicate JSON keys, or mismatched content types.

Design requirements:

- Specify which layer decodes URLs/JSON and the canonical form of domain values.
- Validate on the **exact representation used** by the business operation/sink.
- Never re-decode an already validated string into a new path/syntax.
- Define duplicate-key and unknown-field behavior at the parser.
- Keep `Content-Type` headers and body parsers aligned.
- Never strip valid inputs like Unicode/quotes merely to dodge SQL injection.
- Test on production-matched frameworks, proxies, and runtimes.

There is no universal sanitizer across all languages. **Typed canonical data** and **context-appropriate serializers** prevent cross-boundary misinterpretation.

## 36. Reviewing architecture via capability graphs

An analysis template:

~~~text
Entry:
  POST /public/reports/export

Workload caller:
  frontend-api → report-service (mTLS verified)

User principal:
  user_A, tenant_A (delegated context verified)

Operation:
  REPORT_EXPORT (fixed registry action)

Target:
  report_205 (authorized by report-service)

Backend:
  PostgreSQL role report_reader
  trusted template + restricted PDF renderer
  object storage scoped export prefix

Untrusted data:
  reportTitle, customLabel, locale
  all passed as data/enum, never code/query/template source

Allowed effects:
  one authorized report export and download receipt

Potential violations:
  cross-tenant lookup, template source injection, PDF network fetch,
  raw SQL fallback, duplicate job execution, secret leak in errors

Evidence:
  schema/permission tests + DB/worker integration + safe error logs
~~~

Review by **data source, interpreter/capability, identity, resource, effects, and evidence**. Do not only grep for `exec` or trust functions named `safeQuery`, since generic wrappers can still let callers control syntax.

## 37. Unit test: caller workload alone is insufficient for user authorization

A pure function can evaluate authorization from **trusted context** verified by authentication middleware:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

const ALLOWED_CALLERS = new Set(["frontend-api"]);
const ALLOWED_ACTIONS = new Set(["REPORT_PREVIEW"]);

function authorizePreview(context, report) {
  if (!ALLOWED_CALLERS.has(context.verifiedWorkload)) {
    return false;
  }
  if (!ALLOWED_ACTIONS.has(context.action)) {
    return false;
  }
  if (context.actorType !== "end_user" ||
      !context.verifiedPrincipal) {
    return false;
  }
  return (
    report.tenantId === context.verifiedPrincipal.tenantId &&
    report.ownerId === context.verifiedPrincipal.userId
  );
}

const reportA = {
  id: "r_A1",
  tenantId: "tenant_A",
  ownerId: "user_A1"
};

const principalA = {
  userId: "user_A1",
  tenantId: "tenant_A"
};

test("authorized service and principal can view own report", () => {
  assert.equal(authorizePreview({
    verifiedWorkload: "frontend-api",
    verifiedPrincipal: principalA,
    actorType: "end_user",
    action: "REPORT_PREVIEW"
  }, reportA), true);
});

test("valid service cannot switch principal to another tenant", () => {
  assert.equal(authorizePreview({
    verifiedWorkload: "frontend-api",
    verifiedPrincipal: {
      userId: "user_B1",
      tenantId: "tenant_B"
    },
    actorType: "end_user",
    action: "REPORT_PREVIEW"
  }, reportA), false);
});

test("unknown workload or operation is denied", () => {
  for (const [verifiedWorkload, action] of [
    ["untrusted-worker", "REPORT_PREVIEW"],
    ["frontend-api", "REPORT_DELETE"]
  ]) {
    assert.equal(authorizePreview({
      verifiedWorkload,
      verifiedPrincipal: principalA,
      actorType: "end_user",
      action
    }, reportA), false);
  }
});
~~~

**Limitations:** `verifiedWorkload` and `verifiedPrincipal` in the test are fixtures. Real applications must obtain them from **authentication middleware**, never directly from `req.body`. Pure-function unit tests do not prove mTLS/JWT verification, so add integration tests at the transport boundary.

This example permission model is **owner-only**; when applications support RBAC/ACL/sharing or admin operations, policies must express those rules explicitly.

## 38. Testing spoofed identity headers at ingress

A public API may receive forged headers:

~~~http
GET /api/reports/r_B1
X-User-Id: user_B1
X-Tenant-Id: tenant_B
X-Internal-Service: report-admin
~~~

These are **client-asserted data**, not authenticated context. Integration tests should:

1. Send a request with forged identity headers alongside a **valid user A token**.
2. Verify the service's verified principal remains user A.
3. Confirm user A cannot read `r_B1` actually owned by tenant B.
4. Confirm downstream services receive only gateway-verified identity context or scoped tokens.
5. Send a request bypassing the gateway if an alternate path exists: the service rejects missing caller credentials.
6. For permitted proxies/hosts, verify forwarded headers are sanitized/overwritten per policy.
7. Confirm public errors do not reflect private tenant IDs or internal resource metadata.

Pseudo test using a test app factory:

~~~js
const response = await request(app)
  .get("/api/reports/r_B1")
  .set("Authorization", "Bearer test-user-A")
  .set("X-User-Id", "user_B1")
  .set("X-Tenant-Id", "tenant_B");

assert.equal(response.status, 404);
assert.equal(response.body.data, undefined);
~~~

`request`, `app`, and the test token are project fixtures, not a standalone app. `404` here reflects a **conceal existence** policy; other products may return `403`. What matters is **zero out-of-scope report leaks, zero side effects, and forged headers ignored**.

## 39. Testing SQL/NoSQL contracts at the real boundary

A PostgreSQL test with synthetic fixtures:

~~~text
Given:
  tenant_A, user_A1 owns order o_A1
  tenant_A, user_A2 owns order o_A2
  tenant_B, user_B1 owns order o_B1

When:
  user_A1 invokes READ_ORDER with o_A1
Then:
  returns exact public fields of o_A1

When:
  user_A1 invokes same operation with o_A2 or o_B1
Then:
  returns zero rows, leaks no fields/owner/tenant

When:
  orderId contains quotes and template markers
Then:
  if allowed by schema, treated as bound data;
  never turns into SQL source, returns zero out-of-scope rows
~~~

For NoSQL:

~~~text
When:
  status is a JSON object instead of an enum string
  or filter has an unexpected operator-looking key

Then:
  schema/typed adapter rejects or drops unknown fields
  per defined contract
  raw object never reaches MongoDB/search query
~~~

**Important:** a unit test asserting SQL strings and parameter arrays does not prove the driver/database interprets them properly; run tests across **repository → driver → real test database**. For mutations, inspect state from a separate trusted connection and verify events/outbound calls on rejection.

## 40. Testing idempotency, retries, and background effects

An easily overlooked scenario:

~~~text
Request 1:
  frontend-api → report-service → job accepted
  HTTP response times out

Request 2:
  caller retries with same idempotency key

Expected:
  a single export job for that principal/action/resource/key
  no extra emails/payments/files outside contract
~~~

Verify:

- Two concurrent requests with the same key do not create two jobs.
- Same key with different principal/resource/normalized payload never retrieves the wrong cached result.
- Unauthorized callers cannot read another caller's cached idempotency result.
- Retries after timeouts receive a reconcilable outcome.
- Worker crashes mid-effect are handled via idempotent adapters/outboxes where needed.
- SQL transactions roll back cleanly on pre-commit failure.
- External dependency errors never surface raw URLs/tokens to the API.

An API safe against injection yet emitting duplicate side effects can still cause severe impact. Thus **an API trust contract covers both authorization and operation integrity**.

## 41. Testing transport and workload policies in production-like environments

Additional verification layers:

| Layer | What to test | Evidence |
| --- | --- | --- |
| Unit/contract | DTO/enum/unknown fields | Input never becomes query/source |
| API integration | Authn headers, real routing | Forged headers ignored |
| Workload authn | mTLS/JWT audience/scope | Unknown callers rejected |
| Service authorization | Principal/tenant/resource/action | No cross-tenant access |
| Repository integration | Driver + DB grants/queries | Bound params and row scope |
| Worker integration | Queue provenance/identity | No out-of-scope jobs processed |
| Cache integration | Principal-sensitive views | No cache leaks |
| Tool integration | Fake denied action | Zero tool calls / side effects |
| Browser/renderer | HTML/text/URL/PDF | Never turns into code or external fetch |
| Deployment policy | Workload role/egress/secrets | Zero excess capabilities |
| Negative error tests | Raw driver errors with synthetic canaries | Public output leaks nothing |

Do not use unit mocks as proof mTLS is enforced in deployment. With a service mesh, test app-level bypass paths and service-to-service identity policies **against real infrastructure** in authorized staging or test environments.

## 42. Threat scenarios: misunderstood internal API architectures

**A — `runSQL` called only inside the VPC.** The web frontend passes a user-influenced `query` parameter.

*Analysis:* A private network does not make query content trusted. Replace with fixed repository operations and minimal DB roles.

**B — mTLS passes while the client supplies `tenantId=B`.** Report service uses an admin DB role.

*Analysis:* Workload authn grants no permission to read tenant B. Require verified user context and resource-level authz.

**C — GraphQL resolver passes `args.filter` straight to MongoDB.**

*Analysis:* Typed GraphQL schemas do not prove an object lacks operators. Use explicit field/operator allowlists and tenant scoping.

**D — File service accepts raw storage paths from an internal worker.**

*Analysis:* The worker may be handling user-supplied archives/paths. Look up opaque file IDs and enforce owner/tenant/operation checks.

**E — Renderer accepts only "trusted services", yet template source comes from a user form.**

*Analysis:* Data can still cause SSTI. Use a trusted template registry or a separate authoring sandbox.

**F — Internal browser automation loads arbitrary URLs while holding session tokens.**

*Analysis:* SSRF/data disclosure. Restrict URL destinations, credential forwarding, and egress.

**G — Queue event contains `authorized=true`.**

*Analysis:* A boolean is not policy evidence. Verify producer/provenance and scoped capability/resource at the worker.

**H — User A tries invoking internal `DELETE_REPORT` via tool executor.**

*Analysis:* The tool registry must check operation, verified principal, target ownership, and approval where required by policy.

**I — API returns `500` with raw DB statement.**

*Analysis:* Internal failures must not turn into public debug output. Error DTOs carry category/code/opaque request IDs.

**J — Cache key uses only report ID; admin views first, regular user views second.**

*Analysis:* Cache can serve a representation above the caller's privileges. Scope keys or reauthorize + restrict cached fields.

**K — Service upgrade accepts arbitrary `sort.field`.**

*Analysis:* Contract widens SQL grammar. Map code-owned fields and cap nesting/complexity.

**L — System blocks all quotes in names to prevent SQLi.**

*Analysis:* Corrupts valid data without fixing unsafe SQL. Use bound parameters and domain validation.

## 43. Anti-patterns and replacements

| Anti-pattern | Risk | Fix |
| --- | --- | --- |
| "Internal network = trusted" | Implicit trust and lateral movement | Verify workload + user/resource policy |
| Raw `X-User-Id` | Principal spoofing | Verified delegation or signed context |
| One service token for all actions | Overly broad privilege | Audience/scope/action-specific credentials |
| Generic `executeSQL` | Query source injection | Fixed domain methods + bound values |
| Raw MongoDB filter | Operator injection | Server-owned structured builder |
| Generic `execCommand` | Shell/option injection | Fixed executable + typed argv |
| Raw `templateSource` | SSTI, helper/capability exposure | Trusted template registry |
| Caller-chosen file path | Traversal/overwrite | Opaque ID + private storage lookup |
| SQL/ORM query lacking tenant scope | BOLA/IDOR | Repository resource predicates |
| Authz checked only at gateway | Worker/nested bypass | PEP close to actions/resources |
| Unscoped cache | Cross-principal response leak | Scoped keys + reauthorization |
| Queue event carrying self-asserted user role | Confused deputy | Provenance + scoped capability |
| Retrying all failures | Duplicate side effects | Idempotency + bounded retries |
| Arbitrary URL fetch | SSRF | Asset ID / egress + redirect policy |
| Raw exception forwarding | Disclosure | Approved public error catalog |
| Logging full requests | PII/secret leak | Structured safe telemetry |
| Relying solely on TypeScript types | Runtime inputs can be mistyped | Runtime JSON Schema validation |
| Unit mocks only | Fails to test DB/mesh behavior | Integration + policy tests |
| Retaining legacy generic executors | Bypasses new boundaries | Deprecate, revoke grants |

## 44. Roadmap for migrating from generic internal APIs to capability APIs

A legacy system has:

~~~text
POST /internal/doAnything
{
  "target": "...",
  "command": "...",
  "args": {}
}
~~~

Improve step by step:

1. **Inventory:** list actual callers, active operations, source provenance, runtime identities/grants, and which interpreters receive data.
2. **Threat model:** classify endpoints by read/write access, tenant scope, file/network/secrets, cost, and user exposure.
3. **Define contracts:** create typed business operations, input schemas, policy owners, error codes, and permitted service identities.
4. **Implement adapters:** migrate SQL/NoSQL/shell/template/raw-file calls to bound/allowlisted/registry APIs.
5. **Shadow/compare safely:** run synthetic fixtures, verify expected rows/side effects, and never log raw payloads for comparison.
6. **Migrate callers:** cut over routes/jobs/tools one by one with versioned contracts, clear feature flags, and routing.
7. **Harden capabilities:** trim DB/IAM/OS roles, egress, secret access, timeouts, and quotas.
8. **Enforce authorization:** authenticate callers and verify principal/resource/action at the target service without trusting forwarded raw IDs.
9. **Retire generic paths:** delete/disable legacy endpoints, revoke unneeded tokens/grants, and check for bypass paths.
10. **Regression and observation:** run unit/integration/authorization/error/worker tests and monitor metrics by approved reason categories.

Do not simply rename `doAnything()` to `safeExecute()` if it still accepts raw command/query sources. What matters is that **the interface can express only the actions callers are authorized to perform**.

## 45. Trusted internal API design checklist

- [ ] Inventory exists for internal APIs, callers, data provenance, and runtime privileges.
- [ ] Internal IPs, service meshes, and queues are never implicitly trusted just for being "internal".
- [ ] Calling workload identities are verified with environment-appropriate mechanisms.
- [ ] Server/service identities validate exact audience/route rather than accepting any certificate/token.
- [ ] Delegated user/capability context is authenticated; raw `X-User-Id`/`tenantId` are ignored.
- [ ] API actions bind to principal/resource/tenant and current state.
- [ ] System jobs use dedicated purpose/authority instead of impersonating admin users.
- [ ] APIs never accept arbitrary SQL, shell, template source, class/method/tool names, or raw file paths.
- [ ] Runtime schemas enforce types, enums, lengths, defaults, nesting depth, and unknown fields.
- [ ] Server-side DTOs never spread raw bodies into privileged ORM fields.
- [ ] SQL values are bound and dynamic identifiers/sorts come from code-managed registries.
- [ ] NoSQL filters/operators/aggregation stages never pass raw client objects.
- [ ] ORMs/repositories enforce tenant/owner/ACL scope on single, bulk, and nested queries.
- [ ] DB roles are restricted; stored procedures and RLS are reviewed under effective permissions.
- [ ] Executables/argv are server-owned; shell/option boundaries are checked.
- [ ] File storage uses opaque IDs and ownership checks; paths/symlinks are never trusted.
- [ ] Templates/includes/helpers come from approved registries with scoped view models.
- [ ] GraphQL/gRPC handlers enforce authz, complexity/cost limits, and safe errors.
- [ ] LLM/tool executors never treat model output as authority; action checks are mandatory.
- [ ] SSRF/URL fetches enforce destination/redirect/DNS/egress policies, timeouts, and size limits.
- [ ] Queue messages enforce provenance, schema versions, scope, and replay/expiry policies.
- [ ] Workers reauthorize or validate scoped capabilities per contract.
- [ ] Cache/idempotency keys prevent cross-principal/tenant leaks.
- [ ] Side effects enforce transactions, idempotency, bounded retries, and timeout reconciliation.
- [ ] Deadlines/resource budgets apply across gateways, services, DBs, tools, and renderers.
- [ ] Public/internal errors use safe codes/DTOs and never reflect SQL/stacks/secrets.
- [ ] Logs/traces follow field allowlists with ACLs, masking, and proper retention.
- [ ] Unit tests cover schemas/policies/registries and negative cases with synthetic data.
- [ ] Integration tests verify mTLS/JWT audience/caller/headers along deployment paths.
- [ ] DB/NoSQL tests confirm tenant/owner scoping and zero unauthorized side effects.
- [ ] Template/DOM/tool output tests confirm outputs never turn into code or tool calls.
- [ ] Worker/cache/idempotency/cross-tenant identity tests exist.
- [ ] All contract changes go through security review and regression suites.
- [ ] Legacy generic executor endpoints have retirement and privilege-revocation plans.

## 46. Key takeaways

- **A trusted internal API is one with evidence of identity, contract, permissions, and bounded effects**, not simply an API behind a private network or service mesh.
- **Workload authentication differs from user authorization:** mTLS/tokens verify the calling service; the target API must still check principal, resource, tenant, action, and scope.
- **Defend against injection structurally:** fixed business operations, typed DTOs, bound SQL values, allowlisted query structures, separate argv, template registries, opaque file IDs, and tool policy gates.
- **Content arriving through a trusted API can still be untrusted:** database text, queue messages, retrieved documents, and tool responses never turn into authorized code on their own.
- **Confused deputies threaten over-privileged services:** never let raw user context/IDs cause a service to act with DB/IAM/tool credentials beyond the caller's rights.
- **Trust boundaries repeat** across queues, workers, caches, renderers, browsers, storage, and LLM tool executors; each needs the right serializer, authz, and capability checks.
- **Least privilege, sandboxes, quotas, idempotency, and error mapping** contain blast radius and operational faults without replacing fixing data → syntax paths at the root.
- **Test real behavior at the exact boundary:** caller spoofing, cross-tenant access, DB/NoSQL query structure, mutation state, tool calls, retry side effects, and safe error outputs.
- Resilient architecture pairs **verified service identity + verified principal/resource authorization + constrained operations + data/syntax separation + scoped runtime capabilities + end-to-end regression tests**.
