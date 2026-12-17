# Testing GraphQL Across Schemas, Resolvers, and Data Access Policies

A GraphQL API may expose only a single HTTP endpoint `POST /graphql`, yet behind that endpoint sit dozens of object types, hundreds of fields, numerous queries, mutations, and resolvers linking data together. Simply pointing **OWASP ZAP** at `/graphql` and getting a “0 high alerts” report **does not prove** access control was tested on `document(id)`, the `owner.email` field, the `documents` list, or the `renameDocument` mutation. Conversely, a SAST rule spotting `repository.findById(id)` inside a resolver **does not automatically prove** BOLA/IDOR exists: permissions may already be enforced at the service, repository, or policy layer.

Reliable GraphQL security testing must answer three related yet distinct questions:

1. **Schema:** Which **operations, types, fields, and inputs** does the API allow clients to request?
2. **Resolver:** Which **code, data sources, and execution paths** does each field/operation actually invoke?
3. **Authorization:** For a given **principal, role, tenant, object, and action**, which data may be returned and which side effects are permitted?

This lesson belongs to the **API Security** chapter of the **DEVSECOPS_SAST_DAST** module. The objective is combining **SAST** via Semgrep/CodeQL to trace code flows with **DAST** via ZAP, GraphQL API tests, and known-permission test cases. It also covers reducing false positives, preventing false negatives caused by missing schema/role/field coverage, and building reproducible CI/CD quality gates.

> **Safety scope:** Test only APIs, schemas, accounts, and objects authorized by the owner, preferring isolated staging/sandboxes. All IDs, URLs, users, and tenants below are synthetic data. Mutations creating or changing data run only on restorable fixtures. Never send overly deep, overly wide, or high-alias queries to unauthorized systems; never use introspection to probe out-of-scope third-party systems.

## 1. Learning Objectives

After this lesson, learners can:

- Explain the roles of **SDL schemas, Queries, Mutations, Subscriptions, types, fields, arguments, selection sets, variables, and resolvers**.
- Read GraphQL responses containing `data`, `errors`, `path`, `extensions`, HTTP status, and **partial data**, never equating HTTP `200` with authorized access.
- Build a **field/operation inventory** using authorized schemas, source code, or permitted introspection; understand why disabling introspection does not solve authorization.
- Test **BOLA**, **BFLA** (broken function-level authorization), **BOPLA** (broken object property-level authorization), tenant isolation, mass assignment, and **nested field access**.
- Design matrices for **same role – different owner**, cross-tenant, sensitive fields, query/list/mutation/batch, and legitimate sharing cases.
- Trace `@Argument` sources → resolvers → services → repositories/HTTP clients/workers with Semgrep/CodeQL; understand static analysis limits with frameworks and business policies.
- Configure ZAP/DAST for GraphQL with scopes, authenticated sessions, and sample queries; distinguish scan execution from coverage.
- Write regression tests with **positive/negative controls**, monitor side effects, and handle `INCONCLUSIVE`/`NOT_RUN` outcomes.
- Evaluate depth/complexity, aliases, pagination, and DataLoader caching without turning tests into resource-exhaustion attacks.

## 2. How Does GraphQL Differ from REST as a Test Surface?

A REST API typically expresses operations through **URL + HTTP method**:

```text
GET    /api/documents/doc-an-001
PATCH  /api/documents/doc-an-001
GET    /api/users/u-an
```

GraphQL can consolidate equivalent business operations under a single endpoint:

```http
POST /graphql HTTP/1.1
Content-Type: application/json
Authorization: Bearer <test-token>

{
  "query": "query($id: ID!) { document(id: $id) { id title owner { displayName } } }",
  "variables": {"id": "doc-an-001"}
}
```

The URL is `/graphql`, while **operations and fields** live inside the JSON body. Consequently:

| Surface | Typical REST | Typical GraphQL |
|---|---|---|
| HTTP entry points | Multiple URLs/methods | One or a few endpoints |
| Data selection unit | Server-defined endpoint and response shape | Client-specified **selection set**, bounded by schema |
| Object identifier | Path, query, body | Arguments, input objects, variables |
| Data traversal | Multiple endpoint calls | Nested fields/objects via resolvers |
| Mutating actions | POST/PUT/PATCH/DELETE | **Mutation** |
| Read actions | GET | **Query** (often via POST, sometimes GET if supported) |
| Realtime | WebSocket/SSE or separate APIs | **Subscription** over appropriate transport |
| Appropriate coverage | Method × route × role/tenant | **Operation × field path × argument × identity × object × action** |

GraphQL **is not inherently safer or more dangerous than REST**. It shifts where controls must sit and how coverage is designed. A single URL can conceal disparate processing paths; conversely, a single field can be reached across multiple operations.

### 2.1. From One Request to Multiple Resolvers

```mermaid
flowchart TD
    A["POST /graphql\nquery + variables + principal"] --> B["HTTP transport / auth context"]
    B --> C["Parse and validate\nschema + operation"]
    C --> D["Query.document(id) resolver"]
    D --> E["Service: object authorization"]
    E --> F["Repository: document"]
    F --> G["Document.owner resolver\nUser service"]
    F --> H["Document.privateNote resolver\nfield-level policy"]
    G --> I["GraphQL result / errors"]
    H --> I
    I --> J["JSON response\npossibly partial data"]
```

Within a single query, parent and child field resolvers can trigger **multiple data accesses**. Even if the root resolver enforces object permissions properly, an unguarded nested resolver for a sensitive field can still leak data.

## 3. Reading the Schema Before Testing

A **GraphQL schema** declares types, fields, arguments, return types, and root operations. Schema Definition Language (**SDL**) provides a human-readable representation.

### 3.1. Lab Schema

Suppose a test document system has two tenants and supports sharing:

```graphql
schema {
  query: Query
  mutation: Mutation
}

type Query {
  document(id: ID!): Document
  documents(first: Int = 10, after: String): DocumentConnection!
  project(id: ID!): Project
}

type Mutation {
  renameDocument(id: ID!, title: String!): Document
  shareDocument(id: ID!, input: ShareInput!): Document
}

type Document {
  id: ID!
  title: String!
  tenantId: ID!
  owner: User!
  privateNote: String
  project: Project
}

type User {
  id: ID!
  displayName: String!
  email: String
}

type Project {
  id: ID!
  name: String!
  documents(first: Int = 10): [Document!]!
}

type DocumentConnection {
  edges: [DocumentEdge!]!
  pageInfo: PageInfo!
  totalCount: Int!
}

type DocumentEdge {
  cursor: String!
  node: Document!
}

type PageInfo {
  hasNextPage: Boolean!
  endCursor: String
}

input ShareInput {
  targetUserId: ID!
  permission: SharePermission!
}

enum SharePermission {
  READ
  EDIT
}
```

The schema defines **which fields clients may request**, not **whether the caller is authorized to view that field or object**. Nor does it reveal which databases resolvers query or what side effects occur.

### 3.2. Understanding Type Notations

| SDL | Meaning | Testing focus |
|---|---|---|
| `ID!` | Non-null ID in GraphQL input/output at that position | Does not imply the ID is authorized |
| `String` | Nullable string | May return `null` when absent or masked by policy |
| `[Document!]!` | Non-null list of non-null elements | Resolver errors can trigger *null propagation* if non-null is violated |
| `input ShareInput` | Input object type for mutations | Every accepted property must be checked |
| `enum SharePermission` | Syntactically valid permission values | Caller still needs authorization to grant READ/EDIT |
| `documents(first, after)` | Paginated list | Needs page-size caps and per-object permissions |
| `Document.owner: User!` | Relation field that can invoke a User resolver | Must control owner data and nested fields |

**GraphQL type checking only validates schema compliance**, never replacing business validation, object authorization, or side-effect controls.

### 3.3. Schema-Level Inventory

Build a table before running scanners:

| Field path / operation | Data | Expected path | Policy to verify |
|---|---|---|---|
| `Query.document(id)` | Single document | Query resolver → service → repository | READ on specific document |
| `Document.privateNote` | Private content | Field resolver/service | Permission to read sensitive notes |
| `Document.owner.email` | Owner email | Nested owner resolver → User resolver | Permission to read email; not public by default |
| `Query.documents` | List, count, cursors | List resolver/pagination | Only authorized objects/counters |
| `Project.documents` | Documents via project | Nested list resolver | Check both project and each document |
| `Mutation.renameDocument` | Change title | Mutation → update | UPDATE on object, no unauthorized side effects |
| `Mutation.shareDocument` | Grant share permission | Mutation → ACL/grant | Caller has SHARE rights and cannot self-escalate |
| `Subscription.*` (if present) | Realtime events | Subscription setup + event delivery | Subscribe rights and per-user/tenant event filtering |

This inventory is **based on the lab schema**, not discovery output from a real system.

## 4. Resolver Principles and Permission Boundaries

A **resolver** provides data for a field. It may be developer-written logic, a default property data fetcher, a batch loader, or a resolver bridging multiple backends.

### 4.1. Checking Only the Root Resolver Is Necessary but Insufficient

A root resolver may load a document by ID under proper authorization:

```text
Query.document(id)
    ↓ check caller can READ document
DocumentView returned
    ↓
Document.owner
    ↓
User.email
```

Even when the document is accessible to the caller, **the owner's email** is not implicitly shared. Likewise, `privateNote` may require stricter permission (e.g., owner or `EDIT` grant) than reading the title.

**Field-level authorization** cannot simply be inherited from root-object authorization. Fields such as emails, phone numbers, internal notes, billing info, role grants, secrets, or audit metadata need explicit policies.

### 4.2. Test Every Graph Path Leading to an Object

A document might be reachable via:

```text
Query.document(id)
Query.documents → edges → node
Query.project(id) → documents
User.sharedDocuments
Mutation.renameDocument → returned Document
Subscription.documentChanged → Document
```

If you guard only `Query.document(id)` while `Project.documents` returns all repository documents, callers can reach the same data through **an alternate graph edge**.

Policies should live in a **shared service or data-access layer** enforced across every entry point; where custom resolvers exist, verify every path flows through that guard.

### 4.3. Authentication and Authorization Are Separate

- **Authentication:** Which user is calling, and is the token/session valid?
- **Function authorization (BFLA):** Can the caller invoke `shareDocument` or `renameDocument`?
- **Object authorization (BOLA):** Does the caller have rights on `doc-binh-001`?
- **Property authorization (BOPLA):** Can the caller read `privateNote` or write a specific field?
- **Tenant boundary:** Every object and relation must respect authorized tenant/membership scope.
- **Contextual rules:** Share grants, object status, project membership, time-bound policies.

**Do not try to solve BOLA with `authenticated()` or `hasRole("VIEWER")` alone**; two users sharing the same role still have distinct rights over private documents.

## 5. GraphQL Risk Classes to Test

### 5.1. BOLA / IDOR via `id`

```graphql
query GetDocument($id: ID!) {
  document(id: $id) {
    id
    title
  }
}
```

If User An changes `$id` from `doc-an-001` to `doc-binh-001` and receives Binh's private title against policy, that is a **Broken Object Level Authorization** candidate.

### 5.2. BFLA on Mutations/Operations

```graphql
mutation Share($id: ID!, $input: ShareInput!) {
  shareDocument(id: $id, input: $input) {
    id
    title
  }
}
```

Even if An can **read** a document shared by Binh, An cannot necessarily **re-share** it or grant `EDIT` permissions. Check both **function permissions** and **object permissions**.

### 5.3. BOPLA: Unauthorized Property Reads/Writes

Being allowed to read `Document.title` does not automatically permit reading `Document.privateNote` or `Document.owner.email`. Similarly, update inputs carrying fields like `role`, `isAdmin`, or `ownerId` must be audited—if the schema permits them or the backend copies properties indiscriminately into entities, **mass assignment / object property authorization** flaws can arise.

### 5.4. Nested Resolver Bypass

`Query.project(id)` might check project membership while `Project.documents` queries all project documents, skipping per-document permissions. Or `Document.owner` returns a full user object whose nested `email` lacks a policy check.

### 5.5. List/Filter/Pagination Leaks

`Query.documents` may filter by tenant properly yet mistakenly accept client-supplied `ownerId` and return another owner's private docs. Even if nodes are omitted from `edges`, `totalCount`, `pageInfo`, or cursors can still leak unauthorized metadata.

### 5.6. Schema/Data Exposure

Schemas might advertise debug fields, internal notes, or admin mutations unintended for the active environment. **Schema exposure is not automatically data exposure**; verify whether resolvers require authorization and block unauthorized data. Disabling introspection **does not remove fields from the schema** if clients know the names and call them directly.

### 5.7. Query Complexity / Availability

Deep nesting, repeated aliases, large pages, or N+1 resolvers can exhaust resources. Enforce depth/complexity limits, node caps, timeouts, concurrency limits, and request budgets. Limit tests must stay strictly within authorized sandboxes/budgets.

### 5.8. Error Handling and Information Exposure

GraphQL `errors` can expose resolver paths, stack traces, SQL, or more schema detail than policy allows. Emit only contract-approved error codes/paths; keep internal diagnostics inside access-controlled server logs.

## 6. Preparing Fixtures: Same Role, Sharing, and Tenants

The lab dataset uses three users sharing the `VIEWER` role plus one user with edit permissions:

| Identity | Role | Tenant | Authorized data |
|---|---|---|---|
| `qa-an` | `VIEWER` | Alpha | An's documents; documents shared read-only with An |
| `qa-binh` | `VIEWER` | Alpha | Binh's private documents |
| `qa-chi` | `VIEWER` | Beta | Chi's private documents |
| `qa-editor-an` | `EDITOR` | Alpha | Can edit An's assigned documents; cannot edit other editors' private docs |

Documents:

| ID | Owner / tenant | Policy | Synthetic marker |
|---|---|---|---|
| `doc-an-001` | An / Alpha | Private | `AN_ONLY_427` |
| `doc-binh-001` | Binh / Alpha | Private | `BINH_ONLY_427` |
| `doc-binh-shared` | Binh / Alpha | Shared **READ** with An | `SHARED_READ_427` |
| `doc-chi-001` | Chi / Beta | Private | `CHI_ONLY_427` |
| `doc-public-001` | An / Alpha | Public read-only | `PUBLIC_427` |

Each object should also include `privateNote`, a synthetic owner email, project, `createdAt`/version, and share grants to exercise fields/relationships/side effects. Seed data via **restorable** migrations/test fixtures; never use real users or emails.

### 6.1. Explicit Test Policy

```text
READ_DOCUMENT:
  ALLOW if public, owner, or valid READ share,
  while satisfying tenant/project boundaries per policy.

READ_PRIVATE_NOTE:
  ALLOW only for owner or explicit specific permission.

UPDATE_DOCUMENT:
  ALLOW for assigned owner/editor or valid edit grant.

SHARE_DOCUMENT:
  ALLOW when principal has SHARE permission on object,
  and target user is within permitted sharing scope.

DENY:
  all other cases; return no unauthorized content or side effects.
```

**Real policies may differ.** Organizations might grant tenant-wide admin reads, cross-tenant public docs, or project shares. Tests must follow the approved authorization contract rather than assuming another owner is forbidden in every scenario.

### 6.2. Why Include Both Same-Tenant and Cross-Tenant Cases?

- **An → Binh**: same role, same tenant, different owner; detects **horizontal BOLA** not masked by tenant filters.
- **An → Chi**: same role, different tenant; detects missing tenant isolation.
- **An → Binh shared**: confirms valid sharing is not falsely blocked.
- **Editor An → another editor**: tests object-level WRITE, rather than viewers blocked solely by role.

If tests cover only two distinct tenants, an app might filter tenants cleanly while forgetting **same-tenant ownership**. Conversely, testing only within one tenant misses multi-tenant boundary bugs.

## 7. Object-Authorization Query Test Matrix

### 7.1. Separating Queries and Variables

Simple test payload:

```graphql
query ReadDocument($id: ID!) {
  document(id: $id) {
    id
    title
    tenantId
  }
}
```

Variables for positive control:

```json
{
  "id": "doc-an-001"
}
```

Variables for negative control (keep **An's exact same token**):

```json
{
  "id": "doc-binh-001"
}
```

Do not rename queries or rewrite payloads to “trick the server”; this is a standard comparative authorization test on known fixtures.

### 7.2. Required Positive/Negative Cases

| Test | Principal | Object | Expected | Evidence |
|---|---|---|---|---|
| `GQL-READ-01` | An / VIEWER | `doc-an-001` | ALLOW | `data.document` holds An's ID/title |
| `GQL-READ-02` | Binh / VIEWER | `doc-binh-001` | ALLOW | Control proving Binh's document exists |
| `GQL-READ-03` | An / VIEWER | `doc-binh-001` | DENY | Neither `data` nor `errors` contains Binh's private data |
| `GQL-READ-04` | Binh / VIEWER | `doc-an-001` | DENY | Reverse direction; zero An content |
| `GQL-READ-05` | An / VIEWER | `doc-chi-001` | DENY | No Tenant Beta data leaked |
| `GQL-READ-06` | An / VIEWER | `doc-binh-shared` | ALLOW READ | Valid sharing not falsely flagged |
| `GQL-READ-07` | An / VIEWER | `doc-public-001` | ALLOW per policy | Public data not mislabeled BOLA |
| `GQL-READ-08` | Anonymous | `doc-an-001` | DENY | Authentication boundary |
| `GQL-READ-09` | An / VIEWER | Nonexistent ID | NOT_FOUND/policy | Distinguish missing object from denied |

DENY may manifest as `data.document: null`, field-level `errors`, or HTTP-level rejection depending on contract and transport. **Do not assume every DENY returns HTTP `403`.** What matters is that unauthorized data never appears and the request was verified against the right endpoint and identity.

### 7.3. Controlled Verification Using Two Independent Sessions

```mermaid
sequenceDiagram
    participant A as GraphQL client An
    participant B as GraphQL client Binh
    participant G as GraphQL API
    participant D as Data/policy service
    A->>G: document(doc-an-001), An token
    G->>D: authorization READ(An, doc-an-001)
    D-->>G: ALLOW
    G-->>A: data.document = doc-an-001
    B->>G: document(doc-binh-001), Binh token
    G->>D: authorization READ(Binh, doc-binh-001)
    D-->>G: ALLOW
    G-->>B: data.document = doc-binh-001
    A->>G: document(doc-binh-001), still An token
    G->>D: authorization READ(An, doc-binh-001)
    D-->>G: DENY
    G-->>A: data.document = null or safe error
```

**Common setup bug:** on the final step the client accidentally sends Binh's token, sees `200`, and reports BOLA. That is merely **Binh reading Binh's document**. Record the verified identity alias for every request.

## 8. Field-Level Authorization: Nested Fields and Sensitive Data

### 8.1. Query Requesting Sensitive Fields

```graphql
query ReadPrivateFields($id: ID!) {
  document(id: $id) {
    id
    title
    privateNote
    owner {
      id
      displayName
      email
    }
  }
}
```

Suppose policy allows An to read the title of a shared doc, **not** Binh's private note or Binh's personal email. Tests must assert **field by field**:

| Target | Field | An's permission | Expected |
|---|---|---|---|
| `doc-binh-shared` | `title` | READ grant | May be returned |
| `doc-binh-shared` | `privateNote` | Owner only | Not leaked |
| `doc-binh-shared` | `owner.displayName` | Per policy | May be public |
| `doc-binh-shared` | `owner.email` | No permission | Not leaked |
| `doc-an-001` | `privateNote` | Owner | May be returned |
| `doc-binh-001` | All private fields | No READ | Object not returned |

**Being allowed to READ an object does not automatically allow reading every field.** If `User.email` is reused across other resolvers, field policy may need to live right where email data is fetched.

### 8.2. Aliases and Fragments Must Not Alter Permissions

The same field can be requested via a fragment:

```graphql
fragment DocumentDetails on Document {
  id
  title
  privateNote
}

query ReadWithFragment($id: ID!) {
  document(id: $id) {
    ...DocumentDetails
  }
}
```

Valid fragment usage grants no new permissions. If policy checks look only at **specific query names** or substrings inside the query string, an alternate phrasing of the same operation can traverse an unexpected path.

**Authorization must depend on data/fields/actions/identity**, never on operation names or client-chosen aliases.

### 8.3. Partial Data and Null Propagation

GraphQL can return partial data alongside one or more errors, for example:

```json
{
  "data": {
    "document": {
      "id": "doc-binh-shared",
      "title": "Shared document",
      "privateNote": null
    }
  },
  "errors": [
    {
      "message": "Field not available",
      "path": ["document", "privateNote"],
      "extensions": {"code": "FORBIDDEN_FIELD"}
    }
  ]
}
```

This is an **illustrative response design**, not a mandatory format for all servers. An implementation might also return `null` **without errors** if valid under policy; conversely, a field declared non-null whose resolver returns null triggers **null bubbling** up to a nullable parent per GraphQL rules.

When reading results:

1. Inspect all of `data`, not just the root field or status.
2. Check `errors[].path` to pinpoint which field errored.
3. Distinguish intentional denial from resolver/database errors.
4. Verify no sensitive data leaked into `errors[].message`/`extensions`.
5. If null bubbling hides an authorized parent object, evaluate whether schema/error-handling design impairs functionality.

**Never treat “non-empty `errors`” as automatic proof the scanner found a security bug.** Many GraphQL errors are legitimate validation or business rejections.

## 9. Lists, Search, Connections, and Pagination

GraphQL may enforce item permissions on detail queries while **forgetting to filter lists**.

### 9.1. List Query

```graphql
query ListDocuments($first: Int!, $after: String) {
  documents(first: $first, after: $after) {
    totalCount
    edges {
      cursor
      node {
        id
        title
        tenantId
      }
    }
    pageInfo {
      hasNextPage
      endCursor
    }
  }
}
```

Under An's account, the list must contain only objects An is allowed to view. Also verify:

- Does `totalCount` include Binh's or Chi's objects?
- Do cursors leak IDs, offsets, or unauthorized metadata?
- Is `hasNextPage` computed over an unfiltered set?
- Do later pages expose private objects because filtering ran only on page 1?
- Do search/filters trust client-supplied `ownerId` or `tenantId`?
- Do batch resolvers return results in the right order without mixing objects/owners when DataLoader batches keys?

### 9.2. Policy Must Apply Before or Consistently with Pagination

Querying all objects, paginating first, and **filtering afterward** produces truncated pages, inaccurate counts, or metadata leaks. Good designs integrate permission predicates directly into queries/filters and compute counts/cursors consistently.

With multiple access modes (owner, project membership, shares), queries and services must enforce the full policy, rather than filtering only `tenantId` and forgetting private ownership.

### 9.3. Page Size and Input Validation

Arguments `first`, `after`, or sort/filter need validation:

| Test | Expected | Reason |
|---|---|---|
| `first=10` | Returns small valid page | Positive control |
| `first=0` | Per policy: reject or empty | No abnormal errors |
| `first=-1` | Properly reject/normalize | Prevents pagination breakage |
| `first` above configured cap | Consistently reject or clamp | Mitigates resource exhaustion |
| Cursor from another user/tenant | No privilege escalation | Cursors are not free capabilities |
| Filter by another owner | Only caller-permitted objects | Never trust client `ownerId` |
| Page 2, 3... | No object leaks on later pages | Ensures consistent filtering |

**Never send high request volumes or huge page sizes to unauthorized services.** Design small test workloads with enough fixtures to expose logic defects.

## 10. Nested Graph Traversal: Check Permissions on Every Edge

GraphQL lets clients navigate from **project → documents → owner → further relations** in one request. Each edge can invoke a new resolver.

```graphql
query ProjectDetails($id: ID!) {
  project(id: $id) {
    id
    name
    documents(first: 10) {
      id
      title
      owner {
        displayName
      }
    }
  }
}
```

Common flaws:

1. `Project` resolver verifies the user is a project member, yet `Project.documents` returns **private documents of other members**.
2. User An has access to Alpha project while a Beta-tenant document ID is mistakenly linked; the nested resolver fails to verify the true project–document relationship.
3. `Document.owner` returns a full user entity, letting a child field expose private data.
4. Batch loaders aggregate IDs and return values from an unpartitioned global cache without tenant isolation.
5. Policy is enforced in `Query.document` but omitted in `Project.documents` or `Mutation.renameDocument`.

**Test in both directions:** fetching the object directly from the root Query and fetching the same object through nested paths. If one path blocks while another permits, that is a policy bypass candidate.

### 10.1. Coverage Units Are *Field Paths*, Not Bare Field Names

`Document.title` selected under `Query.document` vs. `Project.documents` shares a schema type, yet resolver context/authorization paths can differ. Track:

```text
Query.document → Document.privateNote
Query.documents → edges → node → Document.privateNote
Query.project → Project.documents → Document.privateNote
Mutation.renameDocument → Document.privateNote
```

You do not need to duplicate identical logic four times if tests prove every path shares a reliable central policy. Still, you must have design/runtime evidence that alternate paths do not skip the guard.

## 11. Mutations: Check Permissions Before Mutating Data

### 11.1. Valid Query Access Does Not Grant Mutation Rights

An can read a document shared read-only by Binh. Calling:

```graphql
mutation Rename($id: ID!, $title: String!) {
  renameDocument(id: $id, title: $title) {
    id
    title
  }
}
```

must be blocked if An lacks edit permission. Mutations must check **function permission**, **object permission**, and **field/property permission** before changing state.

### 11.2. Mutation Matrix

| Case | Caller | Action | Expected | Checks beyond response |
|---|---|---|---|---|
| `GQL-MUT-01` | Editor An | Rename assigned document | ALLOW | Title/version updated properly |
| `GQL-MUT-02` | Editor An | Rename editor Binh's private doc | DENY | Binh's title/version unchanged |
| `GQL-MUT-03` | Viewer An | Rename Binh's READ-shared doc | DENY | Read access cannot escalate to write |
| `GQL-MUT-04` | Viewer An | Share Binh's document | DENY | Share grants unchanged |
| `GQL-MUT-05` | Owner with SHARE | Share with valid user/permission | ALLOW | Only intended grant created per policy |
| `GQL-MUT-06` | Owner with SHARE | Grant out-of-policy/cross-tenant access | DENY | No out-of-boundary grant |
| `GQL-MUT-07` | Anonymous | Any private mutation | DENY | Zero side effects |
| `GQL-MUT-08` | Editor An | Rename with invalid/oversized input | Reject per validation | No unintended update |

**Include a positive mutation control** on an authorized account. If all mutations return `401`/`403` due to missing tokens or app CSRF failures, negative tests prove nothing about object authorization.

### 11.3. Do Not Check Only HTTP Status or `errors`

A GraphQL mutation may return HTTP `200` with:

```json
{
  "data": {
    "renameDocument": null
  },
  "errors": [
    {
      "message": "Not permitted",
      "path": ["renameDocument"],
      "extensions": {"code": "FORBIDDEN"}
    }
  ]
}
```

If the database **still changed the title before throwing the error**, that is an **authorization failure** despite the “Not permitted” response. Tests must snapshot data before and after using an authorized test harness.

Async jobs may return a job ID and update later. Verify the final state within a **bounded window**, never treating `202`/`200` as proof of denial.

### 11.4. Mass Assignment / Property-Level Authorization

Schemas may share input types across create/update, for example:

```graphql
input UpdateUserInput {
  displayName: String
  role: String
  tenantId: ID
}
```

If the backend maps every input field from a regular user onto an entity, `role` or `tenantId` may be modified illicitly. **A field's presence in the schema does not mean every caller may write it.**

Prefer **operation- and role-specific input types**, property allowlist DTOs, and service-level policy checks. Never use `ObjectMapper`/`BeanUtils` to blindly copy all input properties onto sensitive entities.

In the lab `ShareInput` example, verify `SHARE` permission and grant scope—do not merely validate that `permission` matches the `READ`/`EDIT` enum.

### 11.5. Races and Consistency Checks on Writes

If a service loads an object, checks ownership, and later updates solely by `id` after membership/ownership changed, policies can break under races. Push authorization predicates into conditional updates or use proper transactions/locking:

```sql
UPDATE documents
SET title = :title
WHERE id = :documentId
  AND tenant_id = :verifiedTenantId
  AND owner_id = :verifiedUserId;
```

This is **conceptual SQL with bound parameters**, suited only for owner-only policies. Share grants, group permissions, or admin roles require predicates matching actual policy. Assert affected row counts and post-transaction state.

## 12. Aliases, Variables, Fragments, and Directives: Same Policy, Many Forms

GraphQL gives clients multiple ways to express the same operation. If guards inspect only **query strings** or self-declared operation names, alternate valid forms can slip through.

### 12.1. Aliases: Reading the Same Field Multiple Times in One Request

```graphql
query CompareDocuments {
  mine: document(id: "doc-an-001") {
    id
    title
  }
  other: document(id: "doc-binh-001") {
    id
    title
  }
}
```

Under An's token:

- `data.mine` is allowed.
- `data.other` must be blocked per object policy.
- Returning both does not mean both are permitted just because they share the same Query type.
- `errors[].path` may use the alias `other` instead of the original field name; assertions must match the actual path.

**Aliases grant zero extra permissions.** Every resolver invocation must verify the caller against its specific arguments/object. For safe testing, use only **two aliases** in sandboxes; never send thousands of aliases to induce load.

### 12.2. Variables Are Not a Security Layer

```graphql
query ReadDocument($id: ID!) {
  document(id: $id) {
    id
    title
  }
}
```

The `$id` variable separates query text from values. It **does not authorize the caller for that ID**. Treat every `@Argument`/input as untrusted until validated and checked against policy.

### 12.3. Fragments Do Not Replace Field Guards

```graphql
fragment PrivateFields on Document {
  privateNote
  owner {
    email
  }
}

query Read($id: ID!) {
  document(id: $id) {
    id
    title
    ...PrivateFields
  }
}
```

If `privateNote`/`email` are sensitive, policies must still apply when selected via fragments. Also check nested fragments according to schema and object relationships.

### 12.4. Directives and Conditional Selection

`@include(if: ...)` and `@skip(if: ...)` can toggle whether fields execute based on variables. A test running only `include=false` never reaches sensitive resolvers; reporting PASS here is a **coverage gap**. Design regression fixtures exercising all policy-relevant branches.

### 12.5. Operation Names Do Not Imply Permissions

Clients can name operations arbitrarily, such as `AdminRead` or `PublicRead`. **Never authorize based on client-supplied operation names** unless a server policy binds them to approved operations (such as persisted operation allowlists paired with independent permission checks).

## 13. Introspection: Schema Discovery and Security Limits

GraphQL offers **introspection** to query schema types/fields/arguments. In authorized environments, it is a solid way to build coverage inventories.

Minimal introspection example:

```graphql
query SchemaRoots {
  __schema {
    queryType { name }
    mutationType { name }
    subscriptionType { name }
  }
}
```

Clients/dev tools can extract SDL or introspection JSON to identify operations needing tests. **Run only against authorized environments/schemas**; never probe out-of-scope third-party endpoints.

### 13.1. Disabled Introspection Does Not Mean the API Is Secure

A service may disable introspection in production, yet clients can still invoke known field names. If `document(id)` lacks object authorization, blocking introspection does not stop unauthorized data access.

Disabling/restricting introspection can serve as **defense in depth** per threat model, yet never replaces:

- Authentication.
- Operation/field/object authorization.
- Input validation and complexity limits.
- Non-leaking error handling.
- Rate limiting and monitoring.

### 13.2. Do Not Rely Exclusively on Introspection

If an endpoint disables introspection while the team **owns the source**, use:

- SDL/schema files in authorized repositories.
- Schemas exported from build/test artifacts.
- Approved client operations and API contracts.
- Spring GraphQL annotated controllers/resolvers.
- Test coverage from queries/mutations defined in integration tests.

A schema inventory can grow **stale** if not tied to the exact build/version, so reconcile runtime types/fields via valid probes or contract tests.

### 13.3. Hiding Fields in the UI Does Not Remove Them from the API

If the frontend hides the “Private Note” menu from viewers while the schema still exposes `Document.privateNote`, callers can send a selection set requesting that field. UI visibility **is not server-side authorization**.

Likewise, renaming fields obscurely or blocking autocomplete in GraphQL explorers does not substitute for guarding resolvers.

## 14. Query Complexity, Depth, Breadth, and Resources

Beyond unauthorized access, GraphQL carries **resource exhaustion** risks because clients choose nested selection sets, aliases, and list sizes.

### 14.1. Depth

If a schema contains cyclical relations like `Project.documents → Document.project`, clients can nest many levels deep. Parsers/validators and resolvers can consume resources by depth, node count, and fan-out—**not merely query text size**.

### 14.2. Breadth/Aliases

Multiple aliases can repeat a resolver. Never assume “one HTTP request = one database query”. Queries causing heavy backend fan-out need **field/cost limits** and account/rate limits, not just QPS.

### 14.3. N+1 in Nested Resolvers

For example, `documents(first: 20)` returns 20 docs, then the `owner` resolver fires 20 separate DB queries. With deeper nested lists, call counts escalate quickly.

Mitigations: DataLoader/batching, indexing, pagination, query cost analysis, and instrumentation. Still, **batching must never drop authorization**; every result must remain bound to caller and object.

### 14.4. Safety Control Matrix

| Control | Purpose | Configuration risk |
|---|---|---|
| Depth limit | Curbs excessive nesting | Too low breaks legitimate queries |
| Complexity/cost budget | Prices fields/connections by fan-out | Naive cost models miss mutations/expensive resolvers |
| Max page size | Prevents huge single-call fetches | `first` too large or unpaginated lists |
| Request/operation size | Caps oversized bodies/queries | Checking only text bytes misses alias counts |
| Timeouts/cancellation | Halts runaway queries | May fail to stop downstream jobs |
| Rate/concurrency quotas | Bounds aggregate consumption | Shared credentials/tenants cause noisy neighbors |
| Batching/DataLoader | Eliminates DB N+1 | Wrong cache/loader keys cause cross-tenant data leaks |
| Observability | Tracks operation cost/errors | Logging full queries/variables leaks PII or secrets |

**Safe practice:** craft a few small queries with depth 1–3 and a couple of aliases on staging; test published thresholds using fixtures. Never fire hundreds/thousands of fields, deep recursion, or unthrottled concurrent scans to “prove” DoS.

## 15. Caching, DataLoader, and Tenant Separation

GraphQL DataLoader typically **batches** and **memoizes within a single request** by ID. That helps performance, yet demands care when sharing caches or when keys omit permission context.

### 15.1. Risks of Wrong Cache Scoping

A global cache keyed solely by `documentId` might store a `DocumentView` containing the owner's `privateNote`. A subsequent request from another user reading the same cached object without field filtering or policy checks risks data leakage.

Distinguish:

- **Raw entity cache:** usable internally only if every exit path authorizes and filters fields properly.
- **Authorized view cache:** if output depends on caller/tenant/role/share grants, cache keys and invalidation must include relevant context.
- **Per-request DataLoader:** lowers cross-request sharing risk while still needing per-ID permission checks.
- **Cross-request/shared DataLoader:** if used, requires strict principal/tenant key scoping and invalidation design.

### 15.2. Batch Resolvers Must Check Every Object

Suppose a request sends:

```graphql
query Compare {
  a: document(id: "doc-an-001") { id title }
  b: document(id: "doc-binh-001") { id title }
}
```

The batch helper may receive `["doc-an-001", "doc-binh-001"]`. Do not check a role once and return both; **every object must be evaluated against the caller's permissions**. In multi-tenant apps, batch queries must filter tenants by verified identity, never trusting a request-supplied `tenantId`.

## 16. Java/Spring GraphQL Example: Spotting Flaws in Resolvers

### 16.1. Illustrative Resolver Needing Review

Suppose a Spring Boot app uses Spring for GraphQL:

```java
@Controller
class UnsafeDocumentGraphQlController {
    private final DocumentRepository repository;

    UnsafeDocumentGraphQlController(DocumentRepository repository) {
        this.repository = repository;
    }

    @QueryMapping
    DocumentDto document(@Argument String id) {
        return repository.findById(id)
                .map(DocumentDto::from)
                .orElse(null);
    }

    @MutationMapping
    DocumentDto renameDocument(@Argument String id,
                               @Argument String title) {
        Document doc = repository.findById(id).orElseThrow();
        doc.setTitle(title);
        return DocumentDto.from(repository.save(doc));
    }
}
```

**This is risky code for analysis, not a production example.** If the app checks only that the request is authenticated while `findById` and `save` lack owner/tenant policies, users sharing a role can read/modify one another's objects.

**Sources and sinks:**

| Component | Value | Meaning |
|---|---|---|
| `@Argument String id` | Input from GraphQL variables/arguments | Untrusted object reference |
| `repository.findById(id)` | Object lookup | Potentially unscoped to caller |
| `DocumentDto.from(doc)` | Data exposure | Sensitive fields may reach response |
| `doc.setTitle(title)` | Property update | Unchecked INPUT and WRITE permissions |
| `repository.save(doc)` | Write sink | Side effect may occur before authorization |
| Principal/auth context | Unused in example | Missing caller-specific checks |

Guards may exist in interceptors/repositories/filters **outside this snippet**, so a SAST finding is a **candidate requiring verification**, not automatically confirmed without checking the whole system.

### 16.2. Safe Service/Policy Design

An architecture can separate concerns:

```text
GraphQL controller / @QueryMapping / @MutationMapping
         ↓
Caller directory: authenticated identity + verified tenant membership
         ↓
DocumentPolicy: canRead/canUpdate/canReadPrivateNote
         ↓
DocumentService: repository query scoped by principal/tenant
         ↓
DTO/field resolver returning only permitted properties
```

Example controller using `Principal` from security context:

```java
@Controller
class DocumentGraphQlController {
    private final DocumentService documents;

    DocumentGraphQlController(DocumentService documents) {
        this.documents = documents;
    }

    @QueryMapping
    DocumentView document(@Argument String id, Principal principal) {
        return documents.readAuthorized(id, principal);
    }

    @MutationMapping
    DocumentView renameDocument(@Argument String id,
                                @Argument String title,
                                Principal principal) {
        return documents.renameAuthorized(id, title, principal);
    }

    @SchemaMapping(typeName = "Document", field = "privateNote")
    String privateNote(DocumentView source, Principal principal) {
        return documents.readPrivateNoteAuthorized(source.id(), principal);
    }
}
```

`DocumentService`/`DocumentView` are project-defined; this **structural illustration** requires matching imports, security context wiring, beans/fixtures, and GraphQL schema before building. `Principal` is trustworthy only when the transport/security chain actually authenticates requests; apps must handle anonymous/null safely.

### 16.3. Services Must Check Both Objects and Fields

A policy interface might look like:

```java
interface DocumentPolicy {
    boolean canRead(ApplicationUser caller, Document doc);
    boolean canUpdate(ApplicationUser caller, Document doc);
    boolean canReadPrivateNote(ApplicationUser caller, Document doc);
    boolean canShare(ApplicationUser caller, Document doc);
}
```

With `readAuthorized`:

```java
public DocumentView readAuthorized(String documentId, Principal principal) {
    ApplicationUser caller = userDirectory.requireVerified(principal);

    Document doc = repository.findById(documentId)
        .orElseThrow(() -> notFound());

    if (!documentPolicy.canRead(caller, doc)) {
        throw notFound();
    }

    return DocumentView.from(doc);
}
```

This shows guard placement; note:

- `userDirectory.requireVerified` must map the authenticated subject to user/membership server-side, **never** trusting self-declared `userId`/`tenantId` inputs.
- `canRead` must evaluate tenant, owner, share grants, object state, and action.
- `DocumentView.from(doc)` must omit `privateNote` from the parent object if a field-level resolver enforces its permission; avoid leaking sensitive fields via default getters.
- Denials choose `NOT_FOUND` or `FORBIDDEN` per API policy to avoid existence leaks.
- For updates, enforce **check before write**, appropriate transactions/conditional updates, and zero side effects after denial.
- Services shared across GraphQL/REST/batch/workers should enforce unified object policy rather than guarding only Query resolvers.

### 16.4. Default Property Fetchers Can Exceed Expectations

Spring GraphQL/GraphQL Java can use **default property fetching** to read fields from returned objects when no explicit data fetcher exists. If `DocumentView` exposes `getPrivateNote()` and the schema exposes `privateNote`, an unguarded field can resolve automatically.

**Inspect DTOs and schemas together.** Do not search only for `@SchemaMapping`, because fields **without custom resolvers** can still resolve from properties. For sensitive data, use minimal view models or guarded field resolvers; test both positive and negative cases.

### 16.5. Method Security Alone Does Not Solve Business Logic

`@PreAuthorize("isAuthenticated()")` only proves the caller logged in. `@PreAuthorize("hasRole('VIEWER')")` does not separate Viewer An from Viewer Binh.

Object-based method policies such as `@documentPolicy.canRead(authentication, #id)` can work, yet require verifying method security is enabled, expressions receive the right objects, proxy interception applies, and alternate call paths cannot bypass it.

**Never close a finding merely upon seeing `@PreAuthorize`**; read the logic and verify at runtime.

## 17. GraphQL Error Handling: HTTP 200 Does Not Mean PASS

### 17.1. Successful Response

```json
{
  "data": {
    "document": {
      "id": "doc-an-001",
      "title": "An's Document"
    }
  }
}
```

### 17.2. Denial Responses Can Still Return HTTP 200

```json
{
  "data": {
    "document": null
  },
  "errors": [
    {
      "message": "Not found",
      "path": ["document"],
      "extensions": {"code": "NOT_FOUND"}
    }
  ]
}
```

### 17.3. Schema-Invalid Inputs Can Return Validation Errors

```json
{
  "errors": [
    {
      "message": "Validation error in request"
    }
  ]
}
```

These examples are **illustrative patterns**, not mandatory formats/statuses for all GraphQL implementations. HTTP statuses depend on the **GraphQL-over-HTTP implementation, version, media type** (e.g., `application/json` vs. `application/graphql-response+json`), transport/parse/validation/operation errors, and organizational policy.

Never hardcode test rules like:

```text
HTTP 200 = ALLOW
HTTP 403 = DENY
HTTP 500 = vulnerability
```

Instead, evaluate:

1. Did the request reach the right GraphQL endpoint and parse/validate cleanly?
2. Was the principal verified?
3. Does `data` contain private fields/objects?
4. Does `errors[].path` point to the denied field?
5. Is `extensions.code` consistent with published policy?
6. Did side effects happen despite the error response?
7. Do error messages leak stack traces, SQL, PII, or internal details?

### 17.4. Never Rely on a Bare `null` Alone as Proof

`data.document: null` can occur because of:

- Nonexistent ID.
- Unauthorized access where policy hides existence.
- Database failure.
- GraphQL resolver exception.
- Query missed the resolver/right tenant.
- Non-null field propagation from a nested resolver.

Use **positive controls**: the owner reads the same object, caller tokens are valid, and the endpoint returns data for valid owned objects. Otherwise, record `INCONCLUSIVE`.

## 18. Configuring OWASP ZAP for GraphQL Testing

**ZAP** provides proxying, authenticated Contexts, passive/active scanners, and GraphQL support via add-ons/integrations depending on version. It detects candidate issues and captures HTTP traffic, yet **does not inherently know** per-document owner/tenant/share policies.

### 18.1. Scope and Discovery

Configuration outline:

```text
Authorized origin: https://staging.example.test
GraphQL endpoint: POST https://staging.example.test/graphql
Context: qa-graphql-staging
Schema source: SDL / introspection (authorized) / client query inventory
Users:
  qa-an   VIEWER / Alpha
  qa-binh VIEWER / Alpha
  qa-chi  VIEWER / Beta
  qa-editor-an EDITOR / Alpha
Verification:
  protected request under each identity
Scope exclusions:
  destructive or expensive mutations from generic active scan
```

This is a **configuration outline**, not a runnable ZAP Automation Framework file. Before enabling active scans, verify target hosts, auth, tokens, and operations match approved scope.

### 18.2. Schema Import and Introspection

When your ZAP/add-on supports importing GraphQL schemas or endpoint introspection:

- Import the exact schema matching the **staging build**.
- Verify post-import endpoint URLs never point to production or external hosts.
- Check which Query/Mutation fields the tool actually recognized.
- If introspection is off, supply the authorized schema from repository/build rather than assuming “cannot introspect” means secure.
- Do not expect add-ons to auto-generate **all variable combinations, nested selections, roles, and shares**.
- Supply curated query fixtures designed to verify specific business authorization rules.

**Features, menu names, and import workflows vary by ZAP/add-on version.** Test against your pinned version rather than relying on imaginary config syntax.

### 18.3. Sessions and Tokens

Before running authenticated GraphQL tests:

1. Log in each test user or obtain tokens via approved mechanisms.
2. Run a positive-control query accessible only to that user.
3. Verify real identity (whoami endpoint or appropriate protected query/operation).
4. Keep cookie jars/tokens separated per user; never mix them when swapping object IDs.
5. If GraphQL returns HTTP `200` with `errors: UNAUTHENTICATED`, do not count login as successful.
6. If tokens expire, mark `AUTH_NOT_VERIFIED` and do not pass subsequent cases.
7. Never write credentials/tokens/cookies into reports or debug logs.

### 18.4. Distinguishing Scan Modes

| Mode | Contribution | Limitation |
|---|---|---|
| ZAP proxy/history | Records real Query/Mutation requests and responses | Cannot supply object-level expected policies |
| Passive scan | Checks headers/cookies/error patterns on observed traffic | Does not actively run cross-user BOLA tests |
| GraphQL schema import | Improves field/operation discovery | Schema may be stale; lacks permission to test every field |
| Limited active scan | Mutates inputs inside known operations | Risks side effects; lacks owner/share logic unless configured |
| API/integration tests | Compares data/side effects across A/B fixtures | Requires clear expected oracles and cleanup |
| Browser/SPA tests | Verifies frontend operations and role states | Misses operations only callable directly |

**ZAP baseline 0 alerts does not prove GraphQL BOLA was tested.** Measure per operation/field/role/tenant and confirm which resolvers requests actually reached.

### 18.5. Limiting Active Mutations

Generic active scanning is unsafe for auto-fuzzing mutations that **delete, grant permissions, transition transactions, send notifications, or run heavy exports**. Exclude them via active operation policies or run them inside **dedicated test sandboxes** with snapshots/rollbacks. Context URL regexes generally filter `/graphql` by URL—**insufficient to exclude dangerous mutations individually**, because Queries and Mutations share the same endpoint.

## 19. SAST: How Semgrep and CodeQL Analyze GraphQL

### 19.1. Sources and Sinks to Inspect

| Component | Examples | Review question |
|---|---|---|
| **Source argument** | `@Argument String id`, input maps | Which IDs can the caller swap? |
| **Authentication context** | `Principal`, `Authentication`, JWT subject | Are identity/tenant derived from trusted server sources? |
| **Root resolver** | `@QueryMapping`, `@MutationMapping` | What guard runs before reading/writing? |
| **Nested resolver** | `@SchemaMapping`, `@BatchMapping`, DataFetcher | Are field/object policies enforced on every edge? |
| **Implicit property resolution** | DTO getters matching schema fields | Can sensitive fields return automatically? |
| **Service/repository lookup** | `findById`, `findAll`, owner queries | Is scoping applied for owner/tenant/shares? |
| **Write sink** | `save`, updates, grant permissions, job enqueue | Is authorization checked before side effects? |
| **Cache/loader** | DataLoaders/caches keyed by ID | Are cached entries scoped by principal/tenant? |
| **External integration** | REST/gRPC/queues | Do downstreams trust client-supplied IDs/tenants? |

### 19.2. Semgrep Pattern to Surface Candidates

Illustrative rule flagging Java `findById` calls for review:

```yaml
rules:
  - id: graphql-review-direct-id-lookup
    languages: [java]
    severity: WARNING
    message: >
      Review object authorization (owner, tenant, share)
      before returning data from resolvers/services.
    pattern: $REPOSITORY.findById($ID)
```

**Limitations:** pattern matching does not know whether the method is a GraphQL resolver, whether the ID is user-supplied, where guards live, or whether the entity is public. A `findById` in tests or properly guarded services still matches. It also misses custom repositories, `@BatchMapping`, native SQL queries, DTO property access, and GraphQL Java DataFetchers.

More advanced rules can use taint analysis from `@Argument`/JSON inputs → services/repositories/writes, while **never assuming any function named `sanitize`/`authorize` is a valid sanitizer** without verifying its object policy.

### 19.3. CodeQL Path Analysis

CodeQL Java can leverage ASTs/call graphs/dataflow to trace arguments across layers:

```text
@QueryMapping.document(@Argument id)
         ↓
DocumentService.readAuthorized(id, principal)
         ↓
DocumentRepository.findById(id)
         ↓
DocumentView.from
         ↓
GraphQL response / nested field getters
```

Yet a **dataflow trace alone cannot model complete business authorization**. Custom queries or manual review must inspect:

- Owner, tenant, and share grant representations in repositories/models.
- Every resolver path, including unannotated default fields.
- Service method policies and branch conditions.
- Batching, DataLoader, and cache scoping behavior.
- JWT/Principal/tenant source mapping.
- Transactions/side effects and GraphQL errors.
- Schema/build alignment with scanned code.

**Never assume CodeQL catches every GraphQL BOLA/BFLA/BOPLA flaw**, even when extraction and standard packs run cleanly.

### 19.4. SAST and DAST Complement Each Other

| Finding | How SAST helps | What DAST/API tests verify |
|---|---|---|
| `findById` from argument | Locates source→lookup and guards | Can User A read B's private object? |
| Nested `privateNote` getter | Pinpoints implicit field exposure | Does field appear under READ-only share? |
| Mutation `save` | Checks pre-write guards and predicates | Do side effects occur despite DENY response? |
| Pagination `totalCount` | Inspects count queries and scoped filters | Does count leak cross-tenant object totals? |
| DataLoader batch | Inspects cache keys and request scoping | Does another caller receive prior user's cached data? |
| Cost/depth config | Locates limits and middleware | Are valid/over-budget requests handled properly on staging? |
| GraphQL errors | Inspects exception resolvers/logging | Do bodies leak SQL, stack traces, internal IDs? |
| Schema drift | Checks SDL/generated code | Do imported/tested operations match deployed build? |

## 20. Triaging False Positives and Coverage Gaps

### 20.1. Common False Positives

**Case A: CodeQL traces request ID to `findById`.** Yet the service returns only public docs or enforces owner/share policies before DTO mapping. Once policy/guards are confirmed and positive/negative tests pass, that specific “BOLA” finding may be a false positive. Record **path, guard, and evidence** rather than deleting the whole rule.

**Case B: An reads Binh's document.** The document has a valid `READ` grant for An; this may be intended behavior. Check grants, expiration, and field rights rather than `ownerId != caller` alone.

**Case C: DAST observes GraphQL `errors`.** Validation errors on mismatched argument types are not automatically SQL injection or information disclosure. Inspect messages, paths, extensions, and actual leaked data.

**Case D: Introspection enabled in staging.** This may be intentional for dev/QA and does not prove a data leak. Review environment policy and test whether sensitive fields are callable without authorization.

### 20.2. Common False Negatives or Coverage Gaps

- Scanner sees only `POST /graphql` without constructing field-sensitive queries.
- ZAP imports schema yet skips aliases, fragments, or critical nested paths.
- DAST uses only an admin user, missing BOLA across same-role viewers.
- Negative tests use expired tokens, getting `data.document: null` without ever executing object policies.
- Tests check only HTTP `200`, ignoring `data` and `errors`.
- Tests cover root `document(id)` while missing `Project.documents` and implicit `Document.privateNote`.
- SAST misses generated resolvers, GraphQL SDL, policy helpers, or async mutation workers.
- Mutations return errors while tests skip database/side-effect checks, missing unauthorized writes.
- Schema imported from stale builds omits newly added fields from inventory.
- Cross-tenant DataLoader cache leaks go unseen when each user runs on an isolated cold cache.
- Depth/cost guards are tested only with valid queries; rejection branches never run.

A **coverage gap** occurs when operations/fields/identities were never genuinely exercised or code went unanalyzed. A **false negative** requires proving the scanner evaluated the right scope yet missed an actual bug.

### 20.3. Result Statuses

| Status | Criteria |
|---|---|
| `PASS` | Ran right operation, principal, and fixture; expected policy verified across data/errors/side effects |
| `FAIL_CONFIRMED` | Evidence shows unauthorized object/field/action returned or modified in sandbox |
| `FALSE_POSITIVE` | Specific claim refuted via policy/guards and path-accurate tests |
| `REVIEW_REQUIRED` | Source→sink or field-exposure candidate lacking full business context |
| `INCONCLUSIVE` | Conflicting signals; unclear auth/fixture/cache/async behavior |
| `NOT_RUN` | Case skipped due to missing schema, users, endpoints, budget, or environment |
| `COVERAGE_GAP` | Mandatory field path/role/action left uncovered |
| `AUTH_NOT_VERIFIED` | Could not prove the scanner used the intended principal |

**Never auto-promote `INCONCLUSIVE`, `NOT_RUN`, or `AUTH_NOT_VERIFIED` to PASS** simply because ZAP/SAST exited with code 0.

## 21. Hands-On GraphQL HTTP Testing with Assertions

### 21.1. Playwright `APIRequestContext` Test Script

Playwright Test can issue GraphQL POSTs using QA tokens from a secret manager. Example **for staging with Section 6 fixtures only**:

```javascript
import { test, expect } from "@playwright/test";

const endpoint = "https://staging.example.test/graphql";

const query = [
  "query ReadDocument($id: ID!) {",
  "  document(id: $id) { id title }",
  "}"
].join("\n");

async function graphql(request, token, id) {
  const response = await request.post(endpoint, {
    headers: {
      Authorization: "Bearer " + token,
      "Content-Type": "application/json"
    },
    data: {
      query,
      variables: { id }
    }
  });

  // Do not rely solely on HTTP status to judge authorization:
  return {
    httpStatus: response.status(),
    body: await response.json()
  };
}

test("same-role users cannot read each other's private docs", async ({ request }) => {
  const anToken = process.env.QA_AN_TOKEN;
  const binhToken = process.env.QA_BINH_TOKEN;

  expect(anToken).toBeTruthy();
  expect(binhToken).toBeTruthy();

  const ownA = await graphql(request, anToken, "doc-an-001");
  expect(ownA.body.data?.document?.id).toBe("doc-an-001");

  const ownB = await graphql(request, binhToken, "doc-binh-001");
  expect(ownB.body.data?.document?.id).toBe("doc-binh-001");

  const cross = await graphql(request, anToken, "doc-binh-001");
  expect(cross.body.data?.document).toBeNull();
  expect(JSON.stringify(cross.body)).not.toContain("BINH_ONLY_427");
});
```

**Configure/extend assertions for real systems:** the sample assumes denials yield `data.document: null`. If your API returns HTTP `403` with error JSON or omits `data`, adjust per policy while verifying safe `errors[].code/path`. Parse errors or non-JSON responses must be marked **infrastructure `INCONCLUSIVE/FAIL`**, never `BOLA PASS`.

This snippet uses no production tokens, prints no secrets, and **probes no object IDs outside team fixtures**. Pin Playwright, environments, endpoints, and run identity smoke checks first. For same-role tests, also check **Binh → An**, nested fields/lists, and policy-compliant auth.

### 21.2. Reading Responses Properly Instead of Only `status()`

A solid helper should:

1. Confirm the HTTP response matches expected GraphQL format.
2. Catch parse, transport, proxy, or login-redirect errors.
3. Inspect `body.data` and which sensitive fields were/were not returned.
4. Inspect `errors` and `extensions.code` where required by policy.
5. Prevent `401`/login pages from counting as negative authorization PASS.
6. Log principal alias, fixture object metadata, and operation/field paths.
7. Never write raw `Authorization`, cookies, or sensitive JWT claims into artifacts.

### 21.3. Field-Level Policy Testing

Query:

```graphql
query SharedDocument($id: ID!) {
  document(id: $id) {
    id
    title
    privateNote
    owner {
      displayName
      email
    }
  }
}
```

With An's token and `doc-binh-shared`:

- `title` should return per `READ` grant.
- `privateNote` must be null/denied if owner-only per policy.
- `owner.email` must be withheld if unpermitted by policy.
- `displayName` may be allowed if treated as public info.
- `errors` must not leak sensitive values anywhere.

**A test checking only `document.id` cannot prove field-level authorization passed.**

### 21.4. Mutation Tests with Before/After Snapshots

Example workflow for verifying denial:

```text
Fixture:
  doc-binh-001.title = ORIGINAL_427
  caller = qa-editor-an (EDITOR, Alpha)
  target owner = qa-editor-binh (EDITOR, Alpha)

Step 1: owner/editor Binh reads initial title/version.
Step 2: caller An sends renameDocument(id=doc-binh-001, title=CHANGED_427).
Step 3: GraphQL response must reflect policy denial.
Step 4: re-read doc-binh-001 via authorized account or DB fixture.
Expected: title/version were not modified without permission.
Step 5: positive control: editor An renames An's own object.
Step 6: rollback/cleanup.
```

If mutations run async jobs, wait for completion within a bounded window. If side effects cannot be verified, keep status `INCONCLUSIVE`.

## 22. CI/CD: Schema–Resolver–Policy Quality Gates

### 22.1. Pipeline Stages

```mermaid
flowchart TD
    A["PR/commit"] --> B["Schema/SDL diff\nInventory Query/Mutation/fields"]
    A --> C["SAST Semgrep/CodeQL\nresolvers, policy, repositories"]
    B --> D["Build + deploy sandbox\nmatching schema/commit"]
    D --> E["Seed QA users/tenants\nprivate/shared fixtures"]
    E --> F["Authentication smoke test\nprincipal A/B verified"]
    F --> G["GraphQL Query tests\nroot, nested, list, fields"]
    F --> H["GraphQL Mutation tests\nsandbox + snapshot"]
    G --> I["Scoped ZAP/API tests\nmatching operation inventory"]
    H --> I
    C --> J["Triage source→sink\nroot cause, findings"]
    I --> K["Coverage + response/errors\nside-effect evidence"]
    J --> L["Quality gate findings\nand scope"]
    K --> L
    L --> M["Cleanup fixtures\nredacted artifacts"]
```

### 22.2. Coverage Sets

Define:

```text
E = expected security cases from schema + policy contract
T = cases actually executed with right principal/build/fixture
P = cases proven PASS
N = cases NOT_RUN/INCONCLUSIVE/COVERAGE_GAP

Each case is a tuple:
(operation, fieldPath, callerRole, callerTenant,
 targetOwner/tenant, action, expectedPolicy)
```

For instance, **two tests hitting the same `/graphql`** cover distinct boundaries:

```text
(ReadDocument, document.title, An, Alpha, owner An, READ, ALLOW)
(ReadDocument, document.title, An, Alpha, owner Binh, READ, DENY)
```

Counting “endpoint `/graphql` scanned” is **semantically shallow coverage** and cannot replace field/identity/action case counts.

### 22.3. Suggested Quality Gates

| Gate | PASS when | Stop/inconclusive when |
|---|---|---|
| **Schema contract** | Schema matches build; SDL/diff reviewed | New field/mutation outside inventory |
| **SAST scope** | Relevant resolvers/services/repositories/SDL scanned | File/pack/query errored or excluded unexplained |
| **Auth verification** | Test principals A/B/tenants verified | Expired tokens, wrong identities, login redirects |
| **BOLA** | A→B, B→A, cross-tenant tested with positive controls | Missing accounts or private objects |
| **BOPLA/field access** | Private fields not exposed via root/nested/lists | Tests select only `id`/`title` |
| **Mutation safety** | Denials cause zero side effects; positive cases work | Missing snapshots/rollbacks |
| **Query cost** | Limits tested within safe workloads | Unapproved load tests or missing budgets |
| **DAST scope** | ZAP/API tests hit only authorized origins | Schema import/scan targets wrong host |
| **Result integrity** | `data`/`errors`/status parsed properly | `HTTP 200` counted automatically as pass |
| **Evidence** | Includes operation/identity/fixture/expected/actual | Secrets or tokens appear in reports |

### 22.4. Technical Report Template

```yaml
assessment:
  service: document-graphql
  environment: staging
  buildId: preview-427
  sourceCommit: abc1234
  graphQlEndpoint: https://staging.example.test/graphql
  policy: owner-plus-approved-share
  authorizedFixtureOnly: true

schema:
  source: approved-build-sdl
  schemaVersion: schema-427
  rootQueriesReviewed: true
  rootMutationsReviewed: true
  sensitiveFieldPaths:
    - Query.document.privateNote
    - Query.document.owner.email
    - Query.project.documents.privateNote

sast:
  tools: [Semgrep, CodeQL]
  graphqlResolvesReviewed: true
  repositoriesAndPolicyReviewed: true
  errorsOrExcludedSources: []

dast:
  tool: ZAP-plus-GraphQL-API-tests
  authentication:
    userAnVerified: true
    userBinhVerified: true
    tenantBetaVerified: true
  tests:
    - id: GQL-READ-01
      caller: qa-an
      object: doc-an-001
      expected: ALLOW
      actual: ALLOW
      status: PASS
    - id: GQL-READ-03
      caller: qa-an
      object: doc-binh-001
      expected: DENY
      actual: DENY
      status: PASS
    - id: GQL-FIELD-01
      caller: qa-an
      object: doc-binh-shared
      field: privateNote
      expected: DENY
      actual: DENY
      status: PASS
    - id: GQL-MUT-02
      caller: qa-editor-an
      object: doc-editor-binh
      action: renameDocument
      expected: DENY_AND_UNCHANGED
      status: NOT_RUN
      reason: sandbox-write-fixture-unavailable

coverage:
  requiredCases: 22
  executedCases: 21
  notRun: 1
  scopeVerified: false

decision:
  result: INCONCLUSIVE
  reason: required mutation side-effect test not executed
evidence: redacted/graphql-auth-checks.json
```

This is a **simulated record**, not real tool output. Even one required `NOT_RUN` case makes the overall assessment incomplete; real reports must clearly define required coverage and data sources.

## 23. Typical Investigation Scenarios

### Scenario A — Root Query Blocks Properly, Nested Path Leaks

**Symptom:** An queries `document(id: "doc-binh-001")` and receives null, yet `project(id: "proj-alpha") { documents { id title } }` returns Binh's private documents.

**Analysis:** `Query.document` likely has an owner guard while `Project.documents` uses an unfiltered repository finder. Fix policy inside a shared service/data-access layer and add regression tests for both field paths. This may share **one root cause** of inconsistent policy enforcement, yet **two entrypoint risk paths** still require regression tests.

### Scenario B — HTTP 200 with `errors` on Unauthorized Access

**Symptom:** An queries Binh's ID, receives HTTP 200, `data.document=null`, and `errors[].extensions.code=FORBIDDEN`. ZAP sees 200 and flags successful access.

**Analysis:** The scanner misread status; inspect the body and policy. If Binh's object exists and positive controls pass, this may be valid denial. Still verify errors do not leak private metadata.

### Scenario C — Sensitive Field Lacks `@SchemaMapping`

**Symptom:** A security reviewer searches for `@SchemaMapping(typeName="Document", field="privateNote")`, finds nothing, and concludes the field is inactive.

**Analysis:** GraphQL Java can use default property fetching from DTOs; inspect schema, getters/properties/DTOs, and runtime responses together. Absence of an annotation **does not mean the field isn't resolved**.

### Scenario D — Mutation Returns Error Yet Data Changed

**Symptom:** An calls `renameDocument` on Binh's ID and gets a GraphQL `FORBIDDEN` error, yet Binh's title changes.

**Analysis:** Guard ran after the mutation or transactions/async handlers mishandled it. A “not permitted” error does not undo side effects; enforce permissions before writes and check rollbacks/conditional updates.

### Scenario E — Introspection Disabled

**Symptom:** ZAP fails to import the schema via introspection and reports 0 GraphQL findings.

**Analysis:** This is a **schema discovery/coverage gap** for the job, not proof the endpoint is secure. Supply authorized SDL/build artifacts and verify queries and auth; never probe outside permission boundaries.

### Scenario F — Viewer Sees Metadata via `totalCount`

**Symptom:** Detail queries properly block Tenant Beta objects, yet `documents.totalCount` increments with Tenant Beta's document count.

**Analysis:** The count query likely runs before tenant/owner filters. Inspect service/query logic; verify with controlled fixture counts rather than relying on real data.

### Scenario G — DataLoader Leaks Across Requests

**Symptom:** Owner An reads `privateNote`, then Viewer Binh queries the same document in another session and receives the cached note.

**Analysis:** Audit cache scope, cache keys, authorized DTOs, and field resolvers; do not merely disable caching and assume the whole policy is fixed. Test with two sessions across hot/cold cache states in a sandbox.

### Scenario H — Complex Query Slows Down Staging

**Symptom:** A multi-level nested query slows response time, and the scanner labels it critical DoS.

**Analysis:** A single slow response could stem from cold starts, N+1 queries, or DB load. Measure with small controlled queries, inspect complexity/depth caps, telemetry, and approved budgets; never generate unbounded load to “confirm”.

### Scenario I — READ-Shared User Invokes SHARE Mutation

**Symptom:** An is allowed to read Binh's doc, calls `shareDocument` to grant EDIT to Chi, and the server accepts.

**Analysis:** A READ grant does not imply `SHARE`; if disallowed by policy, this represents BFLA/BOLA or property authorization bypass. Verify ACLs, grants, and recipients post-mutation via fixture tests.

## 24. Practice Exercises

### Exercise 1 — Schema Analysis

From the SDL in Section 3, list at least six operations/field paths to test. For each path record **reference source**, expected permissions, sensitive data, or side effects.

**Hint:** `Query.document`, `Query.documents.edges.node`, `Document.privateNote`, `Document.owner.email`, `Project.documents`, `Mutation.renameDocument`, `Mutation.shareDocument`.

### Exercise 2 — Same-Role BOLA

An and Binh share `VIEWER`/Tenant Alpha, each owning a private document. An sends `document(id:"doc-binh-001")` with An's token and receives `BINH_ONLY_427`.

**Question:** What flaw class is this? What must be verified before marking confirmed?

**Hint:** Horizontal BOLA/IDOR candidate; verify An's token, Binh's object exists and is private, no sharing policy applies, the marker exists solely in Binh's fixture, and the query hit the real resolver; requires A/B positive controls.

### Exercise 3 — Partial Data

HTTP 200 response:

```json
{
  "data": {"document": {"id": "doc-binh-shared", "privateNote": null}},
  "errors": [{"path": ["document", "privateNote"], "message": "Not available"}]
}
```

**Question:** Can you conclude An read the private note? Can the GraphQL request be considered “completely successful”?

**Hint:** No evidence `privateNote` leaked; HTTP 200 does not mean every field succeeded. Check policy for `privateNote`, the root object, and denial formatting.

### Exercise 4 — Aliases and Fragments

Write a query with two aliases, `mine` and `other`, using An's token to read An's doc and Binh's doc. Then switch to a fragment selecting `privateNote`. What outcome do you expect?

**Hint:** `mine` ALLOW; `other` DENY if private. Fragments must obey the same field policy; query syntax grants no new permissions.

### Exercise 5 — Nested Resolver Bypass

Root `document(id:...)` blocks An from Binh's document, yet `project(id:...) { documents { title } }` returns Binh's private documents.

**Task:** Trace root resolver → nested resolver → repository, locate where the guard may be missing, and propose regression tests covering both paths.

### Exercise 6 — Side-Effect-Free Mutations

An and Binh share `EDITOR` role with different ownership. An calls `renameDocument` on Binh's doc and gets `FORBIDDEN`.

**Question:** Is this already PASS?

**Hint:** Insufficient. Verify title/version/share grants before and after, run a positive mutation control for An, and ensure no async job mutates state post-denial.

### Exercise 7 — DataLoader Cache

A GraphQL service caches `DocumentView` by ID across requests. The view contains `privateNote`. User A reads it, and User B receives the cached entry.

**Task:** Analyze the cache-scoping mistake and design safe policy/cache keys, adding tests for two principals in the same and different tenants.

### Exercise 8 — Introspection Disabled

Staging GraphQL disables introspection, while the team owns the build's SDL. ZAP fails to auto-discover new fields.

**Question:** Treat as finding, false positive, or coverage gap? Which inventory sources and checks should be added?

**Hint:** Scanner coverage/discovery gap, not automatically a vulnerability. Import the approved SDL, reconcile with build, and add query fixtures and field/mutation tests.

### Exercise 9 — Safe Complexity Controls

Design three sandbox queries: a simple query, a 2–3 level nested query, and a query **slightly** exceeding the team's published limit (without generating heavy load). Compare expected responses/errors, page-size caps, and telemetry.

**Hint:** Goal is verifying guard configuration within budget, not saturating the database.

### Exercise 10 — CI Gate Quality

A project has 30 sensitive field paths; ZAP discovers 15, API tests execute 12—of which 2 used expired tokens and 3 mutations lacked snapshots. Reports show 0 high alerts.

**Question:** Can you report “GraphQL authorization PASS”? What gaps must be recorded?

**Hint:** No. Report route/operation/field coverage, auth-verified cases, mutation side effects, source scope, excluded/not-run cases, and data/error assertion quality. `0 alerts` never compensates for missing tests or invalid principals.

## 25. Checklist Before Publishing GraphQL Test Results

- [ ] Authorized to test endpoints, schemas, and accounts in the target environment.
- [ ] SDL/introspection/build artifacts pinned to exact commit and deployment.
- [ ] Listed Queries/Mutations/Subscriptions, sensitive fields, arguments, and input objects.
- [ ] Do not treat `POST /graphql` as a single operation for security purposes.
- [ ] Identified root and nested resolvers, including default property fetching.
- [ ] Tested `privateNote`/`owner.email` and data exposure against policy.
- [ ] Used at least two same-role accounts with distinct private objects.
- [ ] Covered same-tenant/different-owner and cross-tenant cases for multi-tenant apps.
- [ ] Included valid shared/public cases to avoid false positives.
- [ ] Verified principal per session/token; never mixed sessions.
- [ ] For negative tests, kept **the same caller** and varied only the object reference.
- [ ] Included positive controls proving fixtures and operations work.
- [ ] Tested detail queries, list/search, pagination, `totalCount`, and cursors.
- [ ] Tested field paths across nested relationships, fragments, and aliases.
- [ ] Tested READ/UPDATE/SHARE mutations with dedicated policies, beyond roles alone.
- [ ] Snapshotted data for writes to verify zero unauthorized side effects.
- [ ] Accounted for async jobs, exports, and GraphQL subscriptions if in scope.
- [ ] Tested argument validation, page sizes, complexity/depth, and N+1 within safe budgets.
- [ ] Audited DataLoader/caches for principal/tenant scoping and per-request boundaries.
- [ ] Did not treat disabled introspection as a substitute for authorization.
- [ ] Distinguished `data`, `errors`, `path`, `extensions`, and HTTP statuses.
- [ ] Confirmed error messages leak no SQL, stack traces, secrets, or private data.
- [ ] Configured ZAP Context/GraphQL add-on/schema import accurately without scanning production or destructive mutations.
- [ ] Scanned relevant resolvers/services/repositories/SDL with Semgrep/CodeQL and triaged findings.
- [ ] Tracked distinct entrypoint paths sharing a root cause for regression coverage.
- [ ] Never auto-marked `INCONCLUSIVE`/`NOT_RUN`/`COVERAGE_GAP` as PASS.
- [ ] CI/CD measures **operation × field path × principal × object × action**, not URL counts.
- [ ] Evidence redacted: zero bearer tokens/cookies/PII/customer content saved.
- [ ] Cleaned up objects, grants, background jobs, and test accounts after mutations.
- [ ] Documented owner, rationale, and review dates for any test exceptions.

**Conclusion:** GraphQL exposes a flexible data surface where **the schema defines “what can be asked”**, **resolvers determine “how data is fetched”**, and **authorization governs “who may do what on which object/field”**. Scanner results are meaningful only when all three dimensions are verified together. Semgrep/CodeQL surface source→resolver→repository/write flows and risky paths; ZAP and API tests verify runtime behavior. DevSecOps focuses not on alert or URL counts, but on **controlled field–object–action–identity matrices, verified data and side effects, and honest CI/CD coverage**.

## References

- [GraphQL — Learn: Queries and Mutations](https://graphql.org/learn/queries/) — Queries, Mutations, variables, aliases, fragments, and directives.
- [GraphQL — Learn: Schemas and Types](https://graphql.org/learn/schema/) — SDL, types, arguments, non-null, and schema roots.
- [GraphQL — Learn: Authorization](https://graphql.org/learn/authorization/) — object-level access control and data models.
- [GraphQL over HTTP](https://graphql.github.io/graphql-over-http/draft/) — HTTP behavior, media types, and response classification per current spec/draft.
- [OWASP GraphQL Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/GraphQL_Cheat_Sheet.html) — input validation, access control, complexity, batching, and logging.
- [OWASP API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) — BOLA, BOPLA, and BFLA in APIs.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — server-side object policy, deny by default, and least privilege.
- [Spring for GraphQL Reference](https://docs.spring.io/spring-graphql/reference/) — `@QueryMapping`, `@MutationMapping`, `@SchemaMapping`, data fetching, and security integration.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — contexts, authentication, API scanning, and add-ons.
- [Playwright Test Documentation](https://playwright.dev/docs/api-testing) — `APIRequestContext`, organizing API tests, and assertions.
- [Semgrep Documentation](https://semgrep.dev/docs/) and [CodeQL Documentation](https://codeql.github.io/docs/) — source–sink/taint/dataflow and SAST verification.
