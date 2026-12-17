# Protecting Sensitive Responses

An API can authenticate the caller validly, query the right record, and return HTTP 200, yet still leak information when the response includes fields the caller has no right to see. For example, a learner profile API rightly returns a learner's name and course progress to an instructor, while inadvertently also returning personal email, support notes, billing status, and account recovery details. An automatic serializer, shared cache, overly verbose error message, or secondary export path can push sensitive data outside its authorized boundary.

**Protecting sensitive responses** is the process of identifying which data is sensitive, who may view which fields in which context, how the API enforces that decision across every response path, and how to prove data does not leak through caches, errors, telemetry, downloadable files, or other services. Protection does not end at the database query: it must hold all the way to the **bytes actually leaving the trust boundary**.

This lesson belongs to the **API Case Study** chapter in the **Security Design – Secure Design Principles** module. Its focus is applying **least privilege**, **secure defaults**, **defense in depth**, **fail-secure error handling**, **trust boundary identification**, **attack surface minimization**, and **pre-implementation architecture evaluation**.

> A response for the "right object" is not necessarily a response with the "right permissions." Permission to read a record, permission to read each attribute, permission to use data for a purpose, and permission to distribute copies are distinct decisions.

Running example: a multi-tenant online learning platform provides an API to manage learner profiles. Learners may view their own details; instructors view class learning progress; support staff view limited ticket-scoped info; the billing team processes invoice statuses. The current API uses a single shared domain object and auto-serializes it to JSON. All names, identifiers, permissions, data, and configurations below are **hypothetical for learning purposes**.

## 1. Learning Objectives

After this lesson, learners can:

1. Identify sensitive data classes in API responses, including content, metadata, status, and derived data.
2. Distinguish **object-level authorization**, **property-level authorization**, data minimization, purpose limitation, and response redaction.
3. Map asset inventories, trust boundaries, and data flows for a multi-tenant data-returning API.
4. Design distinct response contracts by principal, action, resource, relationship, and purpose.
5. Avoid excessive data exposure caused by serializing domain entities or returning fields "for frontend convenience."
6. Protect JSON, GraphQL, gRPC, streaming, pagination, download, and batch endpoints.
7. Detect data leaks via status codes, error messages, record counts, caches, CDNs, URLs, headers, logs, and traces.
8. Design default-deny policies for unapproved fields instead of relying on masking alone.
9. Write unit, contract, integration, and E2E negative tests asserting against **actual response bodies** and downstream state.
10. Build rollouts, detection, incident response, and verification metrics ensuring zero data-exposure regressions.

## 2. Scenario: A Learner Profile API

Suppose the current API exposes:

~~~http
GET /v1/learners/learner-204/profile
Authorization: Bearer <token-demo>
Accept: application/json
~~~

The domain object holds:

~~~json
{
  "id": "learner-204",
  "tenantId": "tenant-A",
  "displayName": "Learner A",
  "courseProgress": {
    "course-7": 76
  },
  "email": "learner-a@example.invalid",
  "phone": "+00-000-000",
  "billingStatus": "past_due",
  "supportNotes": "Support-only internal note",
  "recoveryEmail": "recovery@example.invalid",
  "internalRiskFlag": "manual_review",
  "authSessionReference": "session-demo-881"
}
~~~

In this example, an instructor may view `displayName` and `courseProgress` for learners in their class, but must never see `recoveryEmail`, `internalRiskFlag`, or `supportNotes`. Learners may view their own email, yet must not view certain internal notes. The billing team needs `billingStatus` for legitimate workflows; that grants no right to read every academic record.

**Design flaw:** the controller invokes a repository returning the entire domain entity, and the framework auto-serializes all public fields. The API may have verified "instructor may view learner-204" without checking **which fields** belong in the response.

### 2.1. Why Same Tenant Does Not Equal Same Permissions

Multiple roles, relationships, and processing purposes exist within one tenant. An instructor is not automatically entitled to account recovery info; a course admin is not entitled by default to billing details; support staff require valid tickets/grants. **Tenant isolation is necessary but insufficient for field-level protection.**

### 2.2. Why Hiding Fields in the UI Is Insufficient

A frontend app may render only `displayName` and progress while the JSON response still carries everything. Callers can inspect network responses, automation can capture payloads, proxies can cache them, and logging libraries can record them. **UI hiding does not protect data already sent to the client.**

## 3. Identifying Assets and Sensitivity Levels

A design must inventory both **business value** and **protection requirements**.

| Asset / Field | Example | Protection Goal | Intended Recipients |
|---|---|---|---|
| Public display name | Display name | Integrity, context | Classmates if permitted |
| Course progress | Completion percentage | Class/tenant confidentiality, integrity | Learner, assigned instructor |
| Personal email | Contact address | Privacy, purpose limitation | Subject, authorized support |
| Phone | Contact number | Privacy, minimization | Approved contact workflows |
| Billing status | Invoice status | Confidentiality, purpose | Subject, billing workflow |
| Support notes | Investigation/support notes | High confidentiality, restricted | Authorized support |
| Recovery email | Recovery channel | High confidentiality | Subject via dedicated recovery flow |
| Risk flag | Internal risk marker | Confidentiality, avoid inference | Appropriate control team |
| Session/token | Auth secret | Never send to clients outside designed flows | Appropriately scoped auth service |
| Resource existence | Whether profile exists | May be sensitive | Callers authorized to discover |
| Count/filter metadata | Total matching learners | May leak metrics | Specific reporting scope |
| Export file | Multi-field copy | Access rights, expiry, audit | Principal receiving valid export |

Classifying data as "sensitive" is not a single Boolean. A field's sensitivity can escalate when combined with others. For example, learning status may be low-sensitivity in large aggregates, yet high-risk when paired with identities in small classes.

### 3.1. Include Metadata and Derived Data

An API might omit email yet return a stable email hash linkable across systems. An error saying `"This account is under investigation"` discloses internal state. A count of learners matching a filter can reveal individual details when the cohort is small.

Reviews must therefore inspect **content, metadata, linkability, and inference potential**, rather than merely grepping for sensitive field names.

## 4. Mapping Response Trust Boundaries

~~~mermaid
flowchart LR
    C[Browser / Mobile] --> G[API Gateway]
    G --> P[Profile API]
    P --> I[Identity & Authorization]
    P --> D[(Learner Database)]
    P --> S[Response Policy / DTO]
    S --> G
    G --> C
    G --> K[(Shared Cache / CDN)]
    P --> L[Logs / Traces]
    P --> Q[(Export Queue)]
    Q --> W[Export Worker]
    W --> O[(Object Storage)]
    O --> DL[Download Gateway]
    DL --> C
~~~

Meaningful boundaries:

1. **Client → Gateway:** tokens, inputs, URLs, and request headers can be forged.
2. **Gateway → Profile API:** caller identity hops across and must preserve provenance.
3. **API → Authorization:** verifies object, tenant, fields, and purpose.
4. **API → Database:** data retrieval may fetch wider columns than the response should return.
5. **Domain entity → Response DTO:** critical boundary between **internal data** and **authorized output data**.
6. **Response → Cache/CDN:** stored copies might serve another principal.
7. **API → Logs/Traces:** info may reach broader audiences than application users.
8. **API → Queue/Worker:** async processing may run under different privileges than the initiator.
9. **Worker → File/Download:** responses turn into capabilities or downloadable artifacts.
10. **Application → External SDK/provider:** responses/data may leave the organization.

Diagrams lacking a boundary label for **serialization/projection** easily miss excessive data exposure flaws.

## 5. Threat Model

### 5.1. Attackers and Capabilities

Attackers need not compromise the entire platform. The following capabilities suffice to create risk:

- Authenticated users authorized only for their own profile.
- Users in the same tenant belonging to different groups or courses.
- Instructors permitted to view progress without deep PII privileges.
- Compromised internal services or services holding overly broad IAM permissions.
- Clients manipulating query parameters to request extra fields.
- Caches or CDNs misconfigured without principal/tenant partitioning.
- Legacy workers unaware of newer field-level policies.
- Personnel authorized to read logs without rights to view full learner data.

### 5.2. Threat Scenarios

| ID | Scenario | Affected Asset |
|---|---|---|
| TH-01 | User A changes learner ID to B | Profile B, tenant boundary |
| TH-02 | Valid instructor receives `recoveryEmail` | Recovery details |
| TH-03 | Client uses `include=all` to unlock internal fields | Support notes, risk flags |
| TH-04 | Cached admin response served to a viewer | All privileged fields |
| TH-05 | Error returns raw entity on serializer failure | PII and internal fields |
| TH-06 | GraphQL nested resolver omits AuthZ | Sensitive fields via side path |
| TH-07 | Full response written into traces/logs | PII inside telemetry stores |
| TH-08 | Export signed URL forwarded externally | Bulk data copies |
| TH-09 | Token expires while stream continues pushing PII | Post-revocation data |
| TH-10 | Count/filter endpoint infers another learner's data | Metadata/inference |
| TH-11 | Worker uses service credential bypassing initiator rights | Confused deputy |
| TH-12 | New DB field auto-exposes via auto-serialization | Newly added sensitive fields |

### 5.3. Prioritization

Prioritize paths capable of exposing sensitive data across many users, multiple tenants, shared caches, broad system privileges, or hard-to-revoke artifacts like exports. Rank by data classification, blast radius, exposure, and organizational policy—never measure risk by lines of code alone.

## 6. Security Invariants for Sensitive Responses

| ID | Invariant | Verification Method |
|---|---|---|
| SR-01 | No response body contains fields outside the policy-confirmed allowlist | Inspect actual JSON bytes |
| SR-02 | Users cannot read objects outside ownership/relationship scope | BOLA/tenant negative tests |
| SR-03 | Object read permission does not grant reading all properties | Role-based field tests |
| SR-04 | Unclassified new fields never auto-expose via the API | Schema regression tests |
| SR-05 | Principal A's response is never reused for B | Cache isolation tests |
| SR-06 | DENY/UNKNOWN policies never produce sensitive responses | Fault injection and response assertions |
| SR-07 | Errors contain no raw entities, secrets, or unneeded policy details | Error fixture scans |
| SR-08 | Logs/traces/metrics never copy out-of-scope sensitive payloads | Sink inspection |
| SR-09 | Export files contain only permitted fields and tenants | Inspect actual artifacts |
| SR-10 | Download links never exceed scope, TTL, or revocation contracts | Access tests |
| SR-11 | Streaming responses enforce context changes per contract | Long-lived stream tests |
| SR-12 | Pagination, search, and aggregation leak no out-of-scope records/counts | Boundary and inference tests |
| SR-13 | CORS, TLS, or network location never substitute for AuthZ | Token/identity negative cases |
| SR-14 | A compromised service cannot query all sensitive fields | IAM/DB denial tests |
| SR-15 | Releases, mixed versions, and rollbacks preserve field limits | Compatibility matrix |
| SR-16 | Deleted/restricted data does not keep leaking from copies past retention | Lifecycle/cache tests |

**Critical condition:** SR-01 does not apply only to primary APIs; inventory all response surfaces including GETs, POST results, errors, batches, exports, webhooks, WebSockets/SSE, and query endpoints.

## 7. Distinguishing Object-Level and Property-Level Authorization

### 7.1. Object-Level Authorization

**Object-level authorization** asks: may the caller access `learner-204`? Conditions can include:

- belonging to the same tenant per verified context;
- caller is the subject;
- caller is the instructor assigned to that class/learner;
- holding a delegated support grant with a valid ticket;
- resource not in a restricted state.

### 7.2. Property-Level Authorization

**Property-level authorization** asks: on an already-authorized object, may the caller view `email`, `progress`, `billingStatus`, or `supportNotes`?

Example:

| Actor | `displayName` | `courseProgress` | `email` | `billingStatus` | `supportNotes` | `recoveryEmail` |
|---|---|---|---|---|---|---|
| Learner (self) | Yes | Yes | Yes | Yes in relevant API | Not by default | Only via dedicated recovery flow |
| Assigned instructor | Yes | Yes | Not by default | No | No | No |
| Support with grant | Yes | Yes if needed | Per purpose/ticket | Not by default | Scoped notes only | No |
| Billing worker | Unneeded | No | Reference only if needed | Yes | No | No |
| Cross-tenant user | No | No | No | No | No | No |
| Workload lacking grant | No | No | No | No | No | No |

This is an illustrative matrix. Real permissions must reflect data, purpose, and approved policies; **never equate sharing a role or company with automatic permission**.

### 7.3. Separating Privileges Prevents Over-Sharing

One generic profile API shared across all roles easily devolves into unverifiable "if/else field filtering." Instead, create **use-case-specific projections/DTOs**, such as `TeacherProgressView`, `SelfProfileView`, and `SupportSummaryView`, backed by clear per-data policies.

## 8. Authorization Decision Model

A sound decision checks more than role alone:

\[
\operatorname{Expose}(p,f,r,c) =
\operatorname{AuthN}(p,c)
\land \operatorname{ObjectAuthZ}(p,r,c)
\land \operatorname{FieldAuthZ}(p,f,r,c)
\land \operatorname{PurposeAllowed}(p,f,c)
\land \operatorname{ConstraintsValid}(c)
\]

Where:
- \(p\): verified principal;
- \(f\): field or data class;
- \(r\): specific resource;
- \(c\): tenant, relationship, purpose, delegation, time, policy version.

This is a **conceptual model**, not a literal mandatory implementation formula.

### 8.1. Verify Permissions Before Serializing

Do not serialize the full entity and then attempt to strip "forbidden" fields using a denylist. If a new field is added before the denylist updates, it leaks. Better design: **construct only approved fields from the start**.

### 8.2. Do Not Rely on Role as the Sole Source

The role "teacher" does not prove the instructor teaches that specific learner. The role "support" does not prove an active valid ticket exists. Relationships, resource ownership, tenants, and delegations change; query authoritative sources or policy caches with defined freshness.

## 9. Designing Allowlisted Response DTOs

### 9.1. Example Instructor Response

~~~json
{
  "learnerId": "learner-204",
  "displayName": "Learner A",
  "courses": [
    {
      "courseId": "course-7",
      "progressPercentage": 76
    }
  ]
}
~~~

No `recoveryEmail`, `supportNotes`, `riskFlag`, or `billingStatus`. The **absence of fields** is part of the contract, not an accident of frontend omission.

### 9.2. Projection Pseudocode

~~~typescript
type TeacherProgressResponse = {
  learnerId: string;
  displayName: string;
  courses: Array<{
    courseId: string;
    progressPercentage: number;
  }>;
};

async function getTeacherProgress(
  principal: VerifiedPrincipal,
  learnerId: string,
  courseId: string
): Promise<TeacherProgressResponse> {
  const assignment = await courseAccess.getVerifiedAssignment(
    principal.id,
    courseId
  );

  if (!assignment || !assignment.canViewProgress) {
    throw new ForbiddenError();
  }

  const learner = await learners.getByIdAndTenant(
    learnerId,
    assignment.tenantId
  );

  if (!learner || !learner.isEnrolledIn(courseId)) {
    throw new NotFoundForCallerError();
  }

  const progress = await progressStore.getAuthorizedProgress(
    learner.id,
    courseId,
    assignment.tenantId
  );

  return {
    learnerId: learner.publicReference,
    displayName: learner.displayName,
    courses: [{
      courseId: courseId,
      progressPercentage: progress.percentage
    }]
  };
}
~~~

This example simplifies concurrency, caching, and exact policies. The key principle is that **the response is constructed strictly from permitted fields**, never returning the ORM entity directly.

### 9.3. Never Return Raw Entities from Repositories

A method like `return learnerEntity` can inadvertently expose newly migrated DB columns, altered serializer annotations, or enabled debug features. Keep DTO/projection layers decoupled from persistence models so internal columns never automatically become part of the API contract.

## 10. Enforcing Default-Deny on Unknown Fields

When a new field lands on an entity, by default it **is not exposed** via the API until:

1. Data owners classify sensitivity and purpose.
2. API owners define valid recipients.
3. Security reviews evaluate the field in context of adjacent fields.
4. Policies/DTOs are deliberately updated.
5. Unit/contract/negative tests are added.
6. Rollout and compatibility impacts are assessed.

### 10.1. New Fields Are Not Always Harmless

Suppose a developer adds `privateNotes` or `riskAssessment` to `Learner` for support workflows. If controllers serialize the entity, every teacher immediately receives it in that release. A response allowlist ensures new database columns never automatically surface in APIs.

### 10.2. Test Preventing Unintended Field Growth

~~~text
test "teacher response only exposes approved properties":
    response = callTeacherProgressAsAssignedTeacher()
    assert status(response) == 200

    allowedKeys = {
        "learnerId",
        "displayName",
        "courses"
    }

    assert set(keys(response.body)) == allowedKeys
    assert every course item has only {
        "courseId",
        "progressPercentage"
    }

    assert no secret_or_private_marker appears in response.body
~~~

To preserve backward compatibility, use versioned contracts and approved schemas rather than ad-hoc hardcoding across endpoints. For endpoints with optional fields, explicitly define which fields may appear conditionally.

## 11. Masking, Redaction, and Pseudonymization

These techniques help, yet never replace authorization.

| Technique | Effect | Limitation |
|---|---|---|
| Omit field | Excludes field from response | Requires contracts and tests to enforce |
| Mask | Hides part of value | Can still allow inference or linking |
| Tokenize | Replaces data with reference | Token mapping store must be protected |
| Pseudonymize | Reduces direct identifiability | Can be re-identified via linkage |
| Aggregate | Returns summary statistics | Vulnerable to inference on tiny groups |
| Redact | Strips info before logs/responses | Regexes/denylists can miss patterns |
| Encrypt | Protects data in transit/at rest | Does not stop returning data to unauthorized callers |

### 11.1. Mask Only With Purpose

A support agent may only need the last four digits (`1234`) of a phone number to confirm identity; the API may return `maskedPhone` if policy allows. Yet if the agent should not even know whether a phone number exists, even a masked value leaks excess info.

### 11.2. Hashing Is Not Automatic Anonymization

Hashes of emails, phone numbers, or low-entropy identifiers can be matched via precomputation, especially when a stable hash spans systems. Never treat hashing a field as sufficient justification to place it in a public response.

## 12. Restricting Query Parameters and Dynamic Field Selection

APIs frequently support `fields`, `include`, `expand`, `filter`, and `sort` for frontend convenience.

### 12.1. Risks of `include` / `expand`

Example request:

~~~http
GET /v1/learners/learner-204?include=profile,progress,billing
~~~

An API implementing `expand` by serializing entire nested entities without checking field-level policies widens responses far beyond the original design.

### 12.2. Secure Design

- Support only an explicitly approved expansion allowlist.
- Enforce per-relation/per-field AuthZ; object-level checks remain mandatory.
- Cap nesting depth, relation counts, and response size.
- Never allow callers to pick arbitrary raw database columns.
- Unknown fields must be rejected or ignored per defined contract—**never allowed by default**.
- Query results strictly within real tenant and relationship scopes.
- Audit expansions of sensitive data where required.

### 12.3. Test Matrix

| Stimulus | Expected |
|---|---|
| `fields=displayName,progress` as valid teacher | Only permitted fields |
| `fields=recoveryEmail` as teacher | Field or request denied per contract |
| `include=billing` as unprivileged learner | Zero billing fields |
| `expand=all` or unknown field | Never dumps full entity |
| Nested relation in tenant B | Zero cross-tenant disclosure |
| Repeating same field multiple times | Never bypasses policy |
| Unknown field after schema update | Default-deny |
| Requesting excessive expansions | Bounded cost / safe error |

Do not leave rejected-field behavior ambiguous; explicitly specify whether the API errors, omits, or separates endpoints by use case so clients and testers share a clear contract.

## 13. Search, Pagination, Filters, and Counts Can Also Be Sensitive

List endpoints may omit individual learner details yet return `totalCount`, `nextCursor`, facets, or aggregates. That metadata can still disclose forbidden facts.

### 13.1. Example

An instructor may view learners in class A. If `totalCount` is computed across the whole tenant before class filtering, the instructor learns how many learners sit in other classes. A `status=under_review` filter can leak sensitive investigation state even when returning only a count.

### 13.2. Control Techniques

- Apply authorization/tenant scope **before aggregating or paginating**.
- Bind cursors to query scope, owner, and expiration where appropriate.
- Never return global page counts computed prior to access filtering.
- Restrict filters exposing sensitive internal attributes.
- Consider minimum group sizes or privacy-preserving statistics for required aggregates.
- Avoid distinguishing resource existence if policy demands hiding it.
- Test counts, facets, sort orders, errors, and timing within threat-model scope.

### 13.3. A Valuable Test

Create tenant A with 3 permitted records and 2 relationship-restricted records. Querying as teacher A must yield counts and cursors reflecting only the 3 valid records—never a filtered list paired with `totalCount=5`.

## 14. HTTP Status Codes and Error Payloads Are Leak Surfaces

An endpoint might omit sensitive bodies yet leak information via messages:

~~~json
{
  "error": "This learner has an ongoing fraud investigation",
  "resourceId": "learner-309",
  "internalSupportCase": "case-demo-404"
}
~~~

If the caller has no right to know investigation status or profile existence, this constitutes a sensitive response leak.

### 14.1. Errors Must Be Classified

| Condition | Handling | Notes |
|---|---|---|
| Invalid token | 401 or appropriate semantics | Never echo raw tokens |
| Authenticated but unauthorized | 403 or 404 per policy | Avoid leaking resource existence if required |
| Resource absent in caller scope | 404 or equivalent response | Never confirm other-tenant details |
| Policy service unavailable | 503/deny/hold per contract | Never fail-open |
| Validation error | Structured error code | Never echo full sensitive fields |
| Server exception | Generic error and correlation ref | Never leak stacks or DB credentials |
| Uncertain async outcome | Pending/unknown status | Never claim false success |

### 14.2. Do Not Treat 404 as Magic

Returning 404 instead of 403 deters resource-existence probing, yet latency differences, response sizes, or secondary endpoints can still leak facts. Review the full flow and get policies right first.

### 14.3. Avoid Reflecting Sensitive Inputs

Validation errors should never embed passwords, tokens, or copies of entire request bodies. Return only required field names/categories and correlation IDs. Use redacted structured operational logs server-side instead of sending stack traces to callers.

## 15. Authentication, Authorization, and CORS

### 15.1. TLS Does Not Protect Against Wrongly Authorized Recipients

HTTPS encrypts transport; if the API returns `recoveryEmail` to a valid yet unauthorized instructor, TLS protects that leak from eavesdroppers **without stopping the recipient from viewing it**.

### 15.2. CORS Is Not Authorization

CORS is a browser mechanism restricting which origins may read responses via script. It does not replace server-side AuthN/AuthZ. Non-browser clients, mobile apps, and service callers bypass browser CORS completely, and misconfigured CORS can let unintended websites read credentialed responses.

Validate origin allowlists for credentialed requests, cookies, and response policies; never treat `Origin` or `Referer` as authorization proof on resources.

### 15.3. CSRF and Session-Based APIs

If an API uses session cookies, state-changing actions require CSRF controls, `SameSite`, origin checks, and request authorization. CSRF typically targets state-changing actions; browser response reading is additionally governed by same-origin/CORS rules. Do not conflate both problems into a single control.

### 15.4. Token Audience

An access token minted for the Learning API must not automatically work on the Billing API. Response sensitivity binds to intended recipients and actions; even mTLS-authenticated peer services require narrow field/data scopes.

## 16. HTTP Caching and Per-User Responses

Caching cuts latency yet easily leaks data when cache keys omit scope or policies are shared across users.

### 16.1. Questions That Must Be Answered

- Does the response contain private user data or role-dependent fields?
- Do browsers, proxies, CDNs, gateways, or app caches retain copies?
- Which tenant, resource, principal, role/policy version, or projection keys the cache?
- Can cached responses be served after a role is revoked?
- Could an admin response be cached and later served to a viewer?
- Do `ETag`, `Vary`, `Last-Modified`, `Content-Disposition`, or cache metadata leak details?

### 16.2. Policy for Sensitive Data

For personalized sensitive APIs, typically prefer:

~~~http
Cache-Control: no-store
Content-Type: application/json
X-Content-Type-Options: nosniff
~~~

These headers instruct compliant caches not to store responses; **they do not guarantee zero copies in client apps, logs, screenshots, or non-compliant intermediaries**. Where caching is permitted, build private caches with complete keys/partitions and security-context invalidation rather than adding headers ceremonially.

### 16.3. `Vary` Alone Does Not Solve AuthZ

Configuring `Vary` on a header helps HTTP caches separate requests at the HTTP layer, but does not ensure principal/tenant isolation or policy freshness. For PII-bearing responses, avoiding shared caches may be safest. Never key a cache solely by resource ID when output varies by actor.

### 16.4. `ETag` and `304`

With conditional caching, `304 Not Modified` can also disclose resource existence or state changes. Check permissions **before returning 304**, and ensure ETags neither expose nor allow inferring out-of-policy internal values.

## 17. Application-Layer Caching and Tenant Isolation

A common bug: a service caches `LearnerDto` by `learnerId` without audience or projection. An admin request caches a wide DTO; a subsequent teacher request receives the identical object.

### 17.1. Risky Pattern

~~~text
cache_key = "learner:" + learnerId
cache_value = fullSensitiveProfile
~~~

If the same cached value serves all roles, field-level AuthZ on the first request fails to protect subsequent ones.

### 17.2. Risk-Reducing Designs

- Cache raw data inside an IAM/service-scoped boundary and **run projection and AuthZ on every request**.
- Or cache verified projections keyed by all relevant dimensions: tenant, actor/role/relationship, purpose, policy version, resource version.
- Enforce tight TTLs/invalidation; account for revocations and ownership transfers.
- Never store tokens/secrets in unprotected caches.
- Test flipped sequences (admin→viewer and viewer→admin), multiple tenants, cache hits/misses, and role revocation.

Detailed keys can lower shared-cache hit rates; that is a trade-off to evaluate, never a reason to drop isolation.

## 18. Compression, Side Channels, and Metadata Protection

Protected response bodies can still leak via size, timing, or channel characteristics.

### 18.1. Information That Can Be Inferred

- Does the resource exist?
- Is there a sensitive support or investigation flag?
- How many records match a filter?
- Did a status bit change via ETag/size?
- Is sensitive data compressed alongside attacker-controlled input under relevant side-channel threat models?

### 18.2. When to Watch Compression

If a response embeds both a secret and attacker-controlled reflection compressed together in a way permitting repeated size observation under an applicable threat model, compression side-channel risks can emerge. Not all gzip-enabled APIs carry equal risk; assess secrets, attacker control, observation channels, and mitigations.

### 18.3. Controls

- Exclude unnecessary sensitive fields from responses.
- Avoid reflecting attacker input alongside sensitive secrets unnecessarily.
- Evaluate disabling/restricting compression for high-risk sensitive responses.
- Minimize unnecessary metadata such as counts, debug flags, and internal resource names.
- Test timing and error differentiation on sensitive endpoints.
- Never claim response padding defeats all side channels.

## 19. GraphQL: Field Resolvers Are Authorization Points

Because GraphQL lets clients select fields, over-fetching takes different shapes than REST. A query may be allowed on the root object while nested fields remain unprotected.

### 19.1. Example Query

~~~graphql
query LearnerView($id: ID!) {
  learner(id: $id) {
    id
    displayName
    courseProgress {
      courseId
      percent
    }
    recoveryEmail
    supportNotes
  }
}
~~~

If the root resolver checks only that the caller can view the learner and nested resolvers return all fields without dedicated policies, sensitive fields leak.

### 19.2. Design Approach

- Principal AuthN at entry boundary.
- Object-level authorization at root and all object-fetching paths.
- Field-level authorization on sensitive fields/resolvers.
- DataLoaders/caches must be tenant-aware and never leak across principals.
- Disable or restrict introspection per purpose/risk; **hiding schemas never replaces AuthZ**.
- Depth, complexity, and cost limits prevent overly broad queries.
- Unknown fields and schema evolution validated via contracts.
- Error paths never expose full objects or policy internals.
- Subscriptions define explicit revocation/freshness semantics.

### 19.3. Testing Bypass Paths

Do not test only one root query. Craft queries pulling the same sensitive fields via nested relations, aliases, fragments, search, and edge/node lookups if allowed by schema; all paths must enforce identical object and field policies.

## 20. gRPC, Protobuf, and Binary Responses

Services may exchange rich protobuf messages where certain fields are intended only for specialized internal services.

### 20.1. Risks

- Servers populate sensitive fields even though clients ignore them.
- Newer consumers start reading fields that older consumers ignored.
- Unknown fields get forwarded to downstream services.
- Streaming RPCs continue emitting messages after permissions change.
- Service-to-service mTLS is mistaken for authority to view entire payloads.

### 20.2. Design

Use per-use-case response messages/projections or explicit field allowlists; authorize by action, field, and resource; avoid broad auto-mapping of domain entities. For forwarders/proxies, evaluate unrecognized fields that might pass through. Test decoded **actual wire responses** rather than in-process objects alone.

### 20.3. Error Details

RPC status details or metadata can carry stacks, identifiers, tenants, or PII. Establish error taxonomies and redaction matching JSON REST, and inspect headers/trailers.

## 21. SSE, WebSockets, and Long-Lived Streams

On persistent connections, permissions valid at handshake can change while events stream.

### 21.1. Questions

- Which tenant/resource bounds the subscription scope?
- Which event types may the principal receive?
- What happens when a role is revoked or ownership transfers?
- Are events broadcast globally and client-filtered, or filtered prior to sending?
- Can reconnect/replay expose stale post-revocation data?
- Could backpressure/drops deliver out-of-scope data to a client?

### 21.2. Design Conditions

AuthN and AuthZ at subscribe time are necessary; long-lived streams carrying sensitive data require provable refresh/revocation strategies or bounded session lifetimes. Servers must **filter before sending**, never broadcast everything and leave filtering to frontends.

### 21.3. Test

Hold an instructor connection open, revoke teaching rights or move a learner to another class, and emit a synthetic event containing a marker. Per revocation policy, the server must stop or restrict delivery within defined bounds. Assert against actual received frames, not just subscription status.

## 22. Async Reports and Sensitive File Downloads

Exports are high-impact responses because one file can pack thousands of rows and outlive user sessions.

~~~mermaid
sequenceDiagram
    participant U as Tenant Admin
    participant API as Report API
    participant Q as Queue
    participant W as Export Worker
    participant DB as Learner DB
    participant O as Private Storage
    participant DL as Download Gateway
    U->>API: Request export of allowed fields
    API->>API: Verify actor, resource, field/purpose scope
    API->>Q: Commit authorized command reference
    Q->>W: Deliver command
    W->>W: Verify provenance and current allowed scope
    W->>DB: Read authorized projection only
    DB-->>W: Limited data
    W->>O: Write private object with expiry
    U->>DL: Download report
    DL->>DL: Verify permission to exact object
    DL->>O: Read protected object
    O-->>U: Allowed report
~~~

### 22.1. Questions Before Issuing Files

- Are actor and tenant verified from authoritative sources?
- Is the field allowlist frozen with versioning or re-evaluated at the worker?
- Does the worker hold overly broad raw DB privileges?
- What happens if permissions are revoked after queuing?
- Does the file contain hidden metadata/columns outside policy?
- Does object storage enforce private ACLs/IAM, encryption, and retention?
- Do download links enforce TTL, scope, revocation, or a download gateway?
- Do audits correlate initiator, executor, resource, and actual download outcomes?
- Could expired files persist in caches/CDNs or backups?

### 22.2. Signed URLs Are Capabilities

Holders of signed URLs can typically use them without sessions in common implementations, meaning URLs can be forwarded. Never assume revoking a user role instantly invalidates an already-issued URL. Apply short TTLs, object scopes, revocable/gateway downloads per risk, and test post-revocation behavior.

### 22.3. Avoid False Success Reports

A worker may finish uploading while job state fails to commit, or the API may return completed prematurely. Tests must reconcile command states, object metadata, field contents, link access, and audits rather than checking HTTP 200 alone.

## 23. Logs, Traces, and Analytics Are Secondary Responses

A sensitive response may reach the right caller yet leak into logs or analytics providers with broader read access.

### 23.1. Typical Leak Channels

- Debug middleware logging `response.body`.
- HTTP client interceptors recording raw JSON when `status >= 400`.
- APM spans capturing user emails or support notes.
- Metric labels holding learner IDs, emails, or resource keys.
- Error trackers capturing raw request/response payloads.
- Analytics SDKs auto-capturing DOM or network events.
- Support tickets attaching full response JSON.
- Crash dumps holding objects mid-serialization.

### 23.2. Data Minimization for Observability

~~~json
{
  "operation": "learner.profile.read",
  "principal_class": "assigned_teacher",
  "tenant_reference": "tenant-A",
  "resource_reference": "learner-204",
  "decision": "allow",
  "response_projection": "teacher_progress_v2",
  "response_status": 200,
  "correlation_id": "corr-demo-004",
  "duration_ms": 21
}
~~~

This record excludes `email`, `recoveryEmail`, `supportNotes`, and full response JSON. Even references can be sensitive depending on the system; restrict read rights, retention, and apply pseudonymization where appropriate.

### 23.3. Sampling Does Not Protect Data

Sampling 1% of logs does not eliminate the risk of exposing 1% of sensitive responses. Apply redaction/allowlists at both producers and sinks, and test canary markers across error paths.

## 24. Browser, Mobile, and Data After Receipt

Server response protection is only one stage of the data lifecycle. Clients receiving sensitive data may persist it.

### 24.1. Storage Locations

- Browser memory, state stores, developer tools.
- `LocalStorage`, `IndexedDB`, or persistence middleware.
- Service Worker Cache Storage and offline caches.
- Mobile SQLite/files/preferences and device backups.
- Crash analytics, screenshots, or support bundles.
- Clipboards, share sheets, exported CSVs, and downloaded files.

### 24.2. Data-Appropriate Design

Never return data unnecessary for UX. For permitted yet sensitive data, evaluate whether local storage is required, TTLs, platform encryption, offline policies, and best-effort wipe on logout/revocation. Never promise data already sent to a device can be guaranteed remotely wiped.

### 24.3. Clients Are Not the Final Authorization Layer

Even when mobile apps use solid local encryption, the backend must restrict response fields. Modified apps or client scripts can bypass presentation-layer checks; servers must never rely on frontends to protect data classes.

## 25. Headers, Redirects, and URLs Can Also Leak Information

Not all response information lives inside JSON bodies.

| Surface | Risk | Control |
|---|---|---|
| `Location` header | URL contains email, token, or resource secret | Never put secrets in URLs |
| `Content-Disposition` | Filename contains PII | Use neutral filenames, sanitize |
| `ETag` | Can infer data changes | Check AuthZ before conditional responses |
| `Link` header | Out-of-scope relations/resources | Return only permitted links |
| `Set-Cookie` | Cookie missing proper flags | `Secure`, `HttpOnly`, `SameSite` per threat model |
| Server/debug headers | Internal or policy details | Strip unnecessary headers |
| Redirect queries | Tokens/references written to history/logs | Use safer flows |
| Referrer behavior | Sensitive URLs leak on navigation | Appropriate `Referrer-Policy`; keep secrets out of URLs |
| `Content-Type` | MIME sniffing causes misinterpretation | Accurate MIME type, `nosniff` |
| Error trailers | Internal stacks/metadata in gRPC | Error contracts and redaction |

Headers like `Cache-Control`, `Content-Security-Policy`, or `Referrer-Policy` mitigate certain browser risks, yet never replace data minimization and authorization.

## 26. Preventing Data Inference via Filters and Aggregations

Responses returning only aggregates can still disclose personal data when callers issue overlapping queries.

### 26.1. Example

An API returns counts of learners flagged for special support per class. A caller compares a 10-person class against a 9-person subset and infers the remaining individual's status.

### 26.2. Review Questions

- Do aggregates require dedicated permissions/purposes?
- Can callers filter on sensitive attributes?
- Are datasets large enough to mitigate inference?
- Can callers chain repeated queries to perform differencing attacks?
- Are query budgets, minimum group sizes, or statistical privacy safeguards enforced?
- Is there linkage risk against external public data?

### 26.3. Limits of k-Anonymity and Group Sizes

A minimum group threshold lowers certain risks yet cannot block every inference attack. When strong statistical privacy is required, evaluate formal privacy models, query rights, and per-use-case budgets rather than merely stripping names and assuming aggregates are safe.

## 27. Rate Limiting and Anti-Bulk-Extraction

Even when each individual response is properly authorized, a compromised account or integration can harvest far more data than intended, threatening privacy and availability.

### 27.1. Layered Controls

- Rate limits by principal/workload, action, tenant, and resource class.
- Quotas on sensitive queries, exports, and downloads.
- Query complexity and response-size budgets.
- Pagination caps and request cost accounting.
- Anomaly detection for scraping patterns, enumeration, and repeated exports.
- Approvals for bulk exports scaled to sensitivity.
- Principal-specific revocation and credential rotation.

### 27.2. Never Treat Rate Limits as AuthZ

A 100 req/min cap does not make an unauthorized request valid. If field-level AuthZ is broken, attackers grab sensitive data on the very first call. Rate limiting narrows blast radius only after fundamental invariants hold.

### 27.3. Rate-Limit Errors Must Not Leak Secrets Either

A message reading `"Too many requests for profiles under investigation"` leaks state. Quota errors must use generic codes and omit out-of-scope attributes.

## 28. Policy Unavailable and Fail-Secure Response Handling

A grave mistake is prioritizing returning JSON even when authorization cannot be verified.

### 28.1. Failure Matrix

| Failure | Safe Behavior | What to Verify |
|---|---|---|
| IdP cannot verify token | Deny/hold | Zero sensitive responses |
| Policy service timeout | Deny/hold per action | No allow-all fallback |
| Missing tenant context | Deny; never pick default tenant | Receive zero other-tenant data |
| Resource lookup returns stale owner | Revalidate | Zero leaks post-ownership change |
| Serializer exception | Minimal error | Never echo raw entity |
| Cache key unverified | Bypass cache or deny | Never serve another principal's entry |
| DB authorization denied | Never retry as superuser | Never escalate privileges |
| KMS unavailable | Never serve plaintext from fallback store | Never drop encryption |
| Object storage permission denied | Never issue public fallback link | Zero out-of-scope files/links |
| Role revoked mid-request | Follow revocation contract | Never use stale permissions indefinitely |
| Audit collector offline | Durable/degraded per policy | Never disable AuthZ to cope |
| Rate-limit backend fails | Risk-aligned fail behavior | Never silently drop mandatory guards |

### 28.2. Consequences of Fail-Open

Suppose Profile API times out calling the policy engine and returns the full entity to keep the frontend working. An availability outage instantly becomes a data disclosure. Designs should support **safe degradation**—such as omitting sensitive sections or returning transient unavailability—only when remaining parts can be independently verified safe.

### 28.3. Never Guess Policies

If field-level policies cannot be evaluated, never assume object-level AuthZ implies access to every field. Privileges carry different assurance requirements; define explicit decisions for every projection and sensitive field.

## 29. Maintaining Least Privilege in Databases and Downstream Services

An allowlisted response DTO still leaves a wide blast radius if workers run as DB superusers or pass full data objects in messages when compromised.

### 29.1. Defense in Depth

- Repository queries select only columns required for the use case when feasible.
- DB roles, views, or row-level security restrict tenant and data scope.
- Separate workload identities instead of one shared account across all services.
- Authorization enforced where responses return and where side effects run.
- Service-to-service tokens scoped to audience, action, and resource.
- Queue messages carry command references and verified context, avoiding unnecessary raw PII.
- Object storage defaults to private with separated prefixes/policies.
- Logs/telemetry never retain whole entities.

### 29.2. Multi-Layer Protection

If a developer accidentally adds `email` to an instructor DTO, contract tests catch it. If app code is exploited, column-restricted DB views contain exposure. If an export object is generated wrongly, download gates and storage IAM block unauthorized reads. **No single layer should serve as the sole excuse for omitting another.**

## 30. Case Study: Redesigning the API Around Use Cases

### 30.1. Initial Problem

`GET /v1/learners/{id}/profile` served students, instructors, support, and billing. The backend returned `LearnerEntity` containing all fields, while the client hid extras. AuthZ checked only whether the caller belonged to the learner's tenant.

### 30.2. Analyzed Requirements

- Learners view `SelfProfileView` with permitted personal fields.
- Instructors view `TeacherProgressView` with authorized academic progress only.
- Support views `SupportSummaryView` scoped to active tickets/grants.
- Billing uses a dedicated endpoint/service contract returning only needed billing fields.
- Zero endpoints return recovery tokens, secrets, or raw session references.
- Every response enforces tenant/resource checks and field allowlists.

### 30.3. Proposed API Boundaries

| Endpoint / Operation | Principal | Projection | Required AuthZ |
|---|---|---|---|
| `GET /me/profile` | Authenticated learner | `SelfProfileView` | Self identity, policy |
| `GET /courses/{c}/learners/{l}/progress` | Assigned instructor | `TeacherProgressView` | Course assignment and learner enrollment |
| `GET /support/tickets/{t}/learners/{l}/summary` | Support with grant | `SupportSummaryView` | Ticket, actor, scope, expiry |
| `GET /billing/accounts/{a}/status` | Valid billing service/user | `BillingStatusView` | Billing action/resource scope |
| `GET /exports/{id}/download` | Principal authorized on export | File projection | Object owner, authz, expiry |

Routes are illustrative. One endpoint with explicit projections and strict policies can work instead of splitting endpoints; what matters is **unambiguous response contracts and authorization semantics**.

### 30.4. Target Outcomes

New roles or new DB columns never automatically gain access to prior data classes. Clients receive only data needed for their task. Audits record decisions and projections used without duplicating full payloads.

## 31. Acceptance Test Matrix

| ID | Actor / Stimulus | Expected |
|---|---|---|
| AT-01 | Learner views self | Returns exact `SelfProfileView` |
| AT-02 | Learner A views learner B | Denied; zero B data |
| AT-03 | Instructor views learner in assigned class | Progress projection only |
| AT-04 | Instructor requests `recoveryEmail` | Field omitted or request denied |
| AT-05 | Instructor loses assignment while cache warm | Never returns stale out-of-policy projection |
| AT-06 | Support holds valid ticket | Returns ticket-scoped summary only |
| AT-07 | Support ticket expired | Sensitive fields denied |
| AT-08 | Billing principal calls progress endpoint | Never inherits academic permissions |
| AT-09 | Tenant B user probes tenant A resource | No out-of-policy body/count/metadata leaked |
| AT-10 | Client sends `include=all` | Never dumps raw entity |
| AT-11 | `privateNotes` added to entity | New field stays unexposed |
| AT-12 | Cache admin→viewer | Viewer never receives admin projection |
| AT-13 | Cache viewer→admin | Preserves correctness without bypassing checks |
| AT-14 | Policy service outage | Deny/hold; zero fail-open |
| AT-15 | Serializer exception | Zero raw entity/stack/secret echoed |
| AT-16 | GraphQL nested field | Enforces field policy |
| AT-17 | gRPC response | Emits zero out-of-scope wire fields |
| AT-18 | SSE subscription post-revocation | Emits zero out-of-policy sensitive events |
| AT-19 | Export worker runs stale command | Rechecks per contract; allowed fields only |
| AT-20 | Download link expired | Download blocked per scope/TTL |
| AT-21 | Logs/traces on error | Synthetic PII/secret markers absent |
| AT-22 | Counts/facets/search | Discloses no forbidden records |
| AT-23 | Mixed-version old consumer | Never widens defaults on unknown field policies |
| AT-24 | Rollback | Never restores over-sharing DTOs |
| AT-25 | Client/response headers | No sensitive values in `Location`/filenames |
| AT-26 | Request bursts | Quotas engage while AuthZ remains intact |

### 31.1. Include Both Positive and Negative Controls

If broken test setup causes all requests to return 403, negative tests "pass" falsely. Pair them with positive controls: valid instructors still read permitted data; owners still receive contracted fields. Combine assertions on **what must appear** and **what must never appear**.

## 32. Building Multi-Role and Multi-Tenant Test Fixtures

### 32.1. Synthetic Dataset

Create two tenants A/B, two classes, one learner per class, two instructors, a support grant, and a billing principal. Seed unique markers inside sensitive fields:

~~~json
{
  "tenantA": {
    "learner": "learner-A",
    "progress": 76,
    "recoveryEmail": "secret-A@example.invalid",
    "privateNotes": "MARKER_PRIVATE_A"
  },
  "tenantB": {
    "learner": "learner-B",
    "progress": 32,
    "recoveryEmail": "secret-B@example.invalid",
    "privateNotes": "MARKER_PRIVATE_B"
  }
}
~~~

### 32.2. Verification Matrix

Test A→A, A→B, teacher→assigned/unassigned, support→active/expired tickets, billing→learning API, and workload→direct DB. Intentionally add a new field to the entity to verify default-deny.

### 32.3. Never Use Real Data

Use synthetic emails, fake tokens, fake phone numbers, and data markers. Clean up or revoke test identities, role grants, exports, cache keys, and temporary links at test end with verification. Never copy production data to staging just to test leaks.

## 33. Unit Tests for Policies and Projections

### 33.1. Policy Decisions

Across every role/relationship/resource/action, test object and field rights. Unknown roles, missing tenants, expired grants, and invalid contexts must never default to allow.

### 33.2. Projection Tests

~~~text
test "teacher projection excludes restricted fields":
    learner = syntheticLearnerWithAllInternalFields()
    principal = assignedTeacherFor(learner.courseId)

    decision = policy.evaluate(
        principal,
        "learner.progress.read",
        learner,
        purpose="teaching"
    )

    assert decision == ALLOW
    response = createTeacherProgressProjection(learner, decision)

    assert response.contains("displayName")
    assert response.contains("courses")
    assert not response.contains("email")
    assert not response.contains("phone")
    assert not response.contains("billingStatus")
    assert not response.contains("supportNotes")
    assert not response.contains("recoveryEmail")
    assert not response.contains("internalRiskFlag")
    assert not response.contains("authSessionReference")
~~~

Mapper-level unit tests are helpful yet **insufficient** if another controller still serializes domain entities directly. Pair them with contract and integration tests through real entry points.

## 34. Contract Tests and Schema Drift

A public schema can be structurally valid yet insecure if extra fields slip in. Contract tests should assert:

- Versioned/projection-specific response schemas.
- Required/optional fields and absence of forbidden fields.
- Field classifications and sensitivity annotations if supported.
- No untyped `object`/`any` in sensitive regions without review.
- Error schemas that never echo data.
- Caching headers and content types.
- Nested/expanded response shapes.
- Download/export file schemas.

### 34.1. Snapshot Tests Are Not Enough

Snapshots catch shape changes, yet reviewers can blindly approve a newly added sensitive field. Combine explicit negative assertions, data classification, policy reviews, and automated contract checks against permitted field lists.

### 34.2. Code Generation and Serializers

With OpenAPI/protobuf/GraphQL schemas, generators alter client/server models. Review generated response DTOs—especially optional fields, default values, unknown fields, nested relations, and error extensions.

## 35. Integration and E2E: Checking Bytes Actually Leaving the API

### 35.1. Test Flow

~~~mermaid
sequenceDiagram
    participant T as Test Client
    participant G as Gateway
    participant API as Profile API
    participant P as AuthZ
    participant DB as DB
    participant C as Cache
    participant A as Audit/Telemetry
    T->>G: GET profile as assigned teacher
    G->>API: Verified caller
    API->>P: Object + property authorization
    P-->>API: Allowed projection
    API->>DB: Read tenant-scoped data
    DB-->>API: Internal entity
    API->>API: Build allowlisted DTO
    API->>C: Cache only per approved policy
    API-->>T: Minimal JSON response
    API->>A: Decision/projection metadata only
    T->>T: Assert allowed fields and forbidden markers
~~~

### 35.2. Strong Oracles

- **HTTP response body:** actual JSON bytes and headers received at the client.
- **Policy decision:** action/resource/field scope from authoritative sources.
- **Database queries/results:** tenant and field scope where inspectable.
- **Cache store/hits:** never serves another actor's payload.
- **Object store:** export artifacts hold private policies and exact permitted contents.
- **Audit/trace stores:** exclude raw sensitive markers.
- **Downstream providers:** receive only purpose-aligned fields when involved.

An HTTP 403 does not prove no file was created; a clean response body does not prove logs omitted PII. E2E tests must tie together all risky boundary sinks.

## 36. Fault Injection and Recovery

### 36.1. Faults to Test

- IdP or policy service timeouts.
- DB returning entities lacking tenant/resource scope.
- Cache unreachable or stale.
- Mapper hitting unknown fields or type mismatches.
- Queue message replays or worker restarts.
- Object storage upload fails while download link still gets issued.
- Audit collector unavailable.
- Workload credential expiry.
- Mixed-version deployment with old clients hitting new servers.
- Background exports continuing post-revocation.

### 36.2. Expected Behavior

For sensitive responses, whenever a mandatory right cannot be proven, **deny/hold or return an independently verified safe projection**—never fall back to full entities. Post-recovery, never serve stale caches past freshness budgets or issue out-of-scope files.

### 36.3. Observation Windows

For async exports, wait across queue/retry budgets and inspect late-arriving objects; never declare "zero leak" just because no object appeared after one second. If storage or job state cannot be inspected, mark `PARTIAL`/`BLOCKED` instead of `PASS`.

## 37. Auditing and Detecting Sensitive Response Exposure

A useful audit event may include:

~~~json
{
  "eventType": "learner.profile.read",
  "initiator": "teacher-demo-2",
  "executor": "profile-api",
  "tenantReference": "tenant-A",
  "resourceReference": "learner-204",
  "action": "learner.progress.read",
  "projection": "teacher_progress_v2",
  "policyVersion": "p31",
  "outcome": "allowed",
  "correlationId": "corr-demo-015"
}
~~~

Audits do not need entire response bodies to capture what occurred. Restrict audit read rights because access histories themselves are sensitive.

### 37.1. Detection Signals

- Unusual spikes in cross-tenant object denials.
- Forbidden fields appearing in response schemas or contract diffs.
- Admin projections served from shared caches to lower-privilege principals.
- Sensitivity markers appearing in logs, traces, or test sinks.
- Sudden spikes in bulk exports per principal.
- Download links used past contracted expiry windows.
- Sensitive responses still returned during policy unknown/timeout events.
- Legacy projection versions appearing post-deployment.
- Out-of-process changes to config, CORS, or cache policies.

### 37.2. Detection Does Not Replace Enforcement

A PII-exposure alert often arrives after data was already downloaded. Controls must sit **before serialization and before responses cross trust boundaries**; audits and detection complement enforcement for visibility and response.

## 38. Safe Rollout and Version Compatibility

### 38.1. Do Not Keep Wide Data Exposure for Old Clients

An older client depending on `billingStatus` inside the profile API is no reason to leave that field open to all roles. Identify the true use case, build an appropriately authorized endpoint/projection, migrate the client, and schedule legacy removal.

### 38.2. Rollout Phases

1. Inventory endpoints, fields, roles, tenants, and consumers.
2. Classify sensitivity/purpose and finalize policies.
3. Implement DTOs/projections with default-deny.
4. Add negative tests, positive controls, and response inspection.
5. Run shadow comparisons in protected environments without leaking raw data.
6. Canary with synthetic actors/tenants and permitted telemetry.
7. Monitor contract errors, access denials, cache segregation, and leakage signals.
8. Narrow or remove old serializers after clients migrate.
9. Test rollbacks and mixed versions to confirm over-sharing paths never reopen.

### 38.3. Rollback Does Not Mean Restoring All Old Permissions

If a prior version leaked sensitive fields, rolling back to it may be unsafe. Temporarily disable the risky endpoint, roll back only non-disclosing components, or roll forward with a controlled fix. Decisions must prioritize **preserving security invariants**, not simply green deployment health checks.

## 39. Incident Response When Response Data Exposure Is Discovered

Prepare an incident plan before launching APIs handling sensitive data.

### 39.1. Stop Ongoing Exposure

- Disable or restrict the flawed endpoint/projection via approved controls.
- Revoke affected credentials/grants as necessary.
- Invalidate caches and CDNs within affected scopes.
- Revoke or expire download links/capabilities where technically feasible.
- Block risky export paths or outdated consumer versions.
- Audit other APIs sharing the same serializer or DTOs.

### 39.2. Determine Real Impact

Distinguish data that **could have been returned** from data **proven accessed/downloaded** within available evidence. Inspect redacted access logs, audits, object access events, policy decisions, cache records, and transaction/command states. Never treat missing logs as proof of zero exposure when logging was incomplete.

### 39.3. Protect Evidence

Restrict access to audits and investigative artifacts; never paste raw PII into public tickets. Record sources, timestamps, config/artifact versions, affected tenants/resources, and unverified assumptions.

### 39.4. Recovery and Prevention

After fixing, rerun negative E2E, cache, export, and schema-drift tests. Review how field additions are approved, team permission boundaries, data retention, and regression detection.

## 40. Design Review Checklist

### 40.1. Assets and Policy

- [ ] Sensitive fields, metadata, counts, and derived data are inventoried.
- [ ] Each field/data class has an owner, purpose, and permitted recipients.
- [ ] Object-level and property-level authorization are cleanly separated.
- [ ] Relationships, tenants, tickets/delegations, and policy freshness are addressed.
- [ ] Unknown fields are unexposed by default.
- [ ] Response contracts follow use cases/roles instead of raw domain entities.

### 40.2. Response Surfaces

- [ ] JSON REST and nested fields are verified.
- [ ] GraphQL resolvers/nested paths are verified if applicable.
- [ ] gRPC/protobuf messages and errors are verified if applicable.
- [ ] Streaming/subscriptions enforce revocation semantics.
- [ ] Search, lists, pagination, counts, facets, and aggregates are properly scoped.
- [ ] Errors, redirects, headers, and filenames leak zero sensitive data.
- [ ] Exports/downloads, signed URLs, and provider callbacks are properly scoped.
- [ ] Browser/mobile persistence and logs/traces are accounted for.

### 40.3. Caching and Defense in Depth

- [ ] Sensitive responses are excluded from shared caches unless explicitly permitted by policy.
- [ ] Cache keys/partitions, TTLs, and invalidation align with security context.
- [ ] `ETag`/`304`, CDNs, and background caches cannot bypass authorization.
- [ ] DB/IAM/service identities minimize reachable data and privileges.
- [ ] Network/TLS/CORS are never mistaken for AuthZ substitutes.
- [ ] When policy/identity fails, responses fail safely.
- [ ] Zero fallbacks to superusers, public buckets, or full entities exist.

### 40.4. Verification and Operations

- [ ] Test fixtures include at least two tenants and multiple roles.
- [ ] Positive and negative tests inspect actual response bytes.
- [ ] Tests verify new fields and unknown schemas do not expand exposed data.
- [ ] Tests cover actor-order caching, revocation, and ownership changes.
- [ ] Tests cover async exports, retries, and signed URL expiration.
- [ ] Tests inject synthetic PII markers across responses, logs, traces, and errors.
- [ ] CI/CD gates and canaries guard critical invariants.
- [ ] Detection and incident runbooks cover sensitive response leakage.
- [ ] Evidence, limitations, cleanup, and owners are documented for remaining gaps.

## 41. Scenario Exercises

### Scenario A — Instructor Receives `recoveryEmail`

The Profile API checks only whether the instructor may view the learner. The domain entity returns `recoveryEmail`, and the UI simply does not render it.

**Task:** identify the flaw and propose a suitable API/DTO.

**Hint:** object-level AuthZ is insufficient; enforce property-level AuthZ and a `TeacherProgressView` allowlist. Tests against actual response bodies must confirm `recoveryEmail` is absent even when present in the DB entity.

### Scenario B — Cache Mixes Roles

An admin fetches a profile first, caching full JSON by learner ID. An instructor requests next and receives the cached JSON.

**Task:** identify the trust boundary and tests.

**Hint:** the cache key omits principal/projection; avoid shared caching of sensitive payloads or apply AuthZ/projection post-cache. Test admin→teacher and teacher→admin orders, cache hits/misses, and revocation.

### Scenario C — Search Leaks Learner Count

An instructor may view three learners, yet the API returns `totalCount=125` computed across the whole tenant.

**Task:** fix processing order and testing.

**Hint:** apply authorization filters before counting/paginating, bind cursors to scope, and use fixtures containing out-of-class records.

### Scenario D — Policy Engine Fails

On policy timeout, the controller returns the full profile "to avoid disrupting UX" because the caller is authenticated.

**Task:** analyze fail-open behavior and design degraded mode.

**Hint:** authentication does not substitute for AuthZ; deny/hold or return only independently verified public portions without opening sensitive fields.

### Scenario E — GraphQL Aliases and Nested Resolvers

The root learner query checks tenant, while the nested `billingStatus` resolver skips scope checks. Callers extract `billingStatus` through the nested field.

**Task:** describe how to test this.

**Hint:** test field resolvers across principal, resource, and purpose; probe nested relations, aliases/fragments, and GraphQL error paths to verify no values leak.

### Scenario F — Adding `privateNotes`

A developer adds `privateNotes` to the ORM entity. Because the API uses auto-serialization, the field appears in JSON for everyone.

**Task:** propose regression safeguards.

**Hint:** allowlisted DTOs, schema diff reviews, contract tests, and denied-field fixtures; unknown fields stay unexposed by default.

### Scenario G — Signed URL Outlives Grant

A support agent with a 30-minute grant creates an export and receives a 24-hour signed URL; the grant expires while the URL still downloads.

**Task:** identify the data-lifecycle mismatch.

**Hint:** URLs are capabilities with independent TTLs; align TTLs, add revocation, use download gateways, restrict object policies, and test post-grant expiry.

### Scenario H — Logs Retain Full Responses

The API builds the proper projection, yet middleware logs raw response bodies containing the owner's email to a SaaS logger with broad read access.

**Task:** analyze why protection remains incomplete.

**Hint:** data crossed the log/vendor trust boundary; use structured allowlists, masking/redaction, retention, RBAC, and synthetic PII marker tests.

### Scenario I — 404 Error Leaks State

A user lacks rights to view learner B. The API returns 404, yet the body embeds `internalRiskFlag` and `supportCaseId` for debugging.

**Task:** write negative tests and a response contract.

**Hint:** generic errors, correlation IDs, zero raw entities. Test body/headers, timing, and metadata per threat model.

### Scenario J — Stream Continues Post-Revocation

An instructor subscribes to progress events; after removal from the course, the stream continues emitting updates because AuthZ ran only at connect time.

**Task:** propose revocation semantics and tests.

**Hint:** permission refresh/invalidation, bounded session lifetimes, and tests asserting event delivery halts post-revocation within the freshness budget.

### Scenario K — Billing Calls the Learning API Improperly

A billing worker holds valid mTLS identity and calls a shared endpoint returning full learner profiles. The API trusts all internal workloads.

**Task:** identify confused deputy and least-privilege fixes.

**Hint:** mTLS authenticates the peer without granting read access to every field; enforce service-specific scopes, dedicated billing data contracts, and DB/IAM controls.

### Scenario L — Aggregates Infer Individuals

An API returns counts of people with special support status in groups; callers tweak filters until a group narrows to one person.

**Task:** assess inference risk and propose mitigations.

**Hint:** restrict queries/purpose, apply group sizes/budgets, classify aggregate sensitivity, and run differencing-query tests; never treat stripping names as absolute protection.

## 42. Conclusion

**Protecting sensitive responses** is a design requirement spanning data sources all the way to the final response bytes. An API can authenticate cleanly and fetch the right object yet still remain insecure if serializers dump all fields, field-level authorization is missing, caches mix principals, errors leak metadata, or export files outlive permission changes.

Verifiable solutions begin with **asset classification, object- and property-level authorization, response allowlists, explicit purposes, trust boundaries, and security invariants**. DB/IAM layers, cache policies, error handling, logs/traces, download gates, revocation, auditing, and incident response add defense in depth without replacing authorization right where data leaves the service.

Security tests must not stop at HTTP 200 or 403. They must prove **permitted fields are present, forbidden fields are completely absent, caches/copies never widen privileges, and errors or older versions never turn sensitive responses into public data**. That is how least privilege, secure defaults, and fail-secure error handling operate in a real API.
