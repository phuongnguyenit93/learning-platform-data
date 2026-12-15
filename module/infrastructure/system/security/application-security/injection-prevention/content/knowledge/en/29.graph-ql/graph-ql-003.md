# Resolver Authorization — Controlling Access at Every GraphQL Field and Resource

> **Chapter:** GraphQL  
> **Lesson:** Resolver authorization  
> **Scope:** Application Security — Injection Prevention  
> **Focus:** Every resource read/write path through GraphQL must enforce **authentication, authorization, tenant isolation**, and the principle of **least privilege**; valid GraphQL syntax does not imply authorized access.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why a GraphQL **resolver** is a business enforcement boundary and requires access control at the **operation, field, object, relationship, and tenant** levels.
2. Distinguish **authentication (AuthN)**, **authorization (AuthZ)**, schema validation, input validation, data-layer injection protection, and query complexity limits.
3. Identify paths for **BOLA/IDOR**, **BFLA**, field-level data exposure, and cross-tenant leaks through `Query`, `Mutation`, `node(id)`, nested fields, and aliases.
4. Design **trusted principal/context** objects, service-level policies, fail-closed decisions, and caller-scoped queries/repositories.
5. Protect **lists/pagination**, relation traversal, sensitive fields, mutations, subscriptions, DataLoader, caching, and GraphQL federation.
6. Use **parameterized SQL/NoSQL APIs** inside resolvers instead of concatenating GraphQL arguments into queries for another interpreter.
7. Implement practical examples in TypeScript/GraphQL servers, Python, Java, or Go and understand where permission checks belong.
8. Build a **multi-user, multi-tenant, multi-path** test matrix with integration tests proving data cannot be read or modified via any unauthorized resolver.

## 1. What Is Resolver Authorization?

GraphQL lets clients describe the data they want to receive or operations they want to run via a schema. The server implements **resolver functions** to fetch data, enforce business logic, and construct responses.

Example:

```graphql
query InvoiceDetails($id: ID!) {
  invoice(id: $id) {
    id
    number
    totalAmount
    customer {
      id
      displayName
    }
  }
}
```

Each field can be handled by a dedicated resolver or a default resolver. A request can traverse multiple steps:

```text
Query.invoice
  ↓
Invoice.totalAmount
  ↓
Invoice.customer
  ↓
Customer.displayName
```

**Resolver authorization** ensures that at every access point, the server provides data or performs an action only if **the current principal is authorized for that specific resource and field**.

It is **not merely checking a token at the `/graphql` HTTP endpoint**. An authenticated request can still ask for another tenant's invoice, read a field restricted to accountants, or update someone else's record.

## 2. Why Does GraphQL Expose More Access Paths Than a REST Endpoint?

A REST API may separate routes such as `GET /invoices/:id`, `GET /customers/:id`, and `PATCH /invoices/:id`. In GraphQL, a client can request many kinds of data in **a single operation**, including nested relationships.

```graphql
query {
  me {
    id
    organization {
      invoices(first: 5) {
        nodes {
          id
          totalAmount
          internalNotes
        }
      }
    }
  }
}
```

If a developer adds authorization only on `Query.invoice` while skipping `Organization.invoices`, a client can take the **nested path** to read the same resource.

Conversely, checking only in `Organization.invoices` leaves other paths open if `Query.node(id)` or `Invoice.customer` leads to the same resource.

**A GraphQL object can be reached through multiple edges.** Policy must never depend on which "obvious" query path the client uses.

## 3. GraphQL Components to Identify

| Component | Role | Security question |
| --- | --- | --- |
| **Schema** | Declares types, fields, operations | Which fields exist and can be selected? |
| **Query** | Read operation | Who may read which set of resources? |
| **Mutation** | State-changing operation | Who may perform which action on which object? |
| **Subscription** | Continuous event stream | Who may subscribe and do they retain access when events fire? |
| **Resolver** | Fetches/transforms field data | Does it check permissions at the proper scope? |
| **Parent/source** | Input object to a field resolver | Can it be trusted for tenant/owner and allowed fields? |
| **Args/variables** | Client-controlled values | Are type, quota, and semantics validated? |
| **Context** | Principal, tenant, request dependencies | Was it constructed from a verified identity? |
| **DataLoader** | Batches/caches data reads | Is caching isolated by principal/tenant and AuthZ? |
| **Repository/service** | Queries DB or calls downstream | Does it enforce data scope and policy at every entrypoint? |
| **Directives/middleware** | Reusable logic | Is it actually enforced, not merely an annotation? |

Schema validation verifies that input **conforms to GraphQL types**. It **does not know** whether the caller has permission for `invoice(id: "i-481")`.

## 4. AuthN, AuthZ, and Input Validation Are Distinct

A request may:

- Carry a valid JWT yet not belong to the invoice's tenant.
- Have permission to view an invoice yet not read `internalNotes`.
- Have read permission yet not run the `approveInvoice` mutation.
- Have schema-valid field arguments containing values that a DB query builder must not concatenate into SQL.
- Be a valid query yet have excessive depth/aliases, causing DoS.

| Layer | Question | Example |
| --- | --- | --- |
| **Authentication** | Who is the caller? | Server-side JWT/session verification |
| **Operation authorization** | Allowed to perform this action? | Only finance role may approve |
| **Object authorization** | Allowed on this object? | Invoice belongs to current tenant |
| **Field authorization** | Allowed to read/edit this field? | Hide `internalNotes` |
| **Relation authorization** | Allowed to traverse this edge/nested list? | View only invoices in the organization |
| **Validation** | Is data valid in type/value/range? | `first` from 1–50 |
| **Injection prevention** | Can data become syntax in another sink? | SQL bind parameters |
| **Resource limits** | Is execution cost within budget? | Depth/complexity/alias budgets |

**Never substitute one layer for another.** In particular, "GraphQL variables are type-checked" does not mean "SQL is parameterized", and "authenticated" does not mean "allowed to view every object".

## 5. Threat Model: Sources and Sinks

A client can control:

- Operation selection: `Query`, `Mutation`, `Subscription`.
- GraphQL document, aliases, fragments, operation name (if ad hoc queries are allowed).
- Arguments and variable values: `id`, `tenantId`, `filter`, `sort`, `first`, `cursor`.
- Global IDs copied from another screen, log, or tenant.
- Input object fields used in mutations.
- Subscription filters, pagination, and batch request envelopes if supported.

A resolver can read or write:

- Databases via ORM/SQL/NoSQL.
- Object storage, files, and report exports.
- Internal REST/gRPC services.
- Caches, DataLoaders, and search indexes.
- Payment, notification, or workflow services.
- Downstream AI tools or command/template systems.

```mermaid
flowchart LR
    A[GraphQL document + variables] --> B[Parse + validate schema]
    B --> C[Authenticate principal]
    C --> D[Root field resolver]
    D --> E[Object / nested field resolvers]
    E --> F[Service policy]
    F --> G[Scoped data access]
    G --> H[DB / cache / external service]
    D -. No AuthZ .-> X[IDOR / BFLA / cross-tenant]
    E -. No AuthZ .-> X
    H --> I[Response field serialization]
```

**Trust boundary:** Input data acts strictly as **parameters**, never as proof of authorization. Server context must establish identity and policy; repositories must preserve data scope.

## 6. BOLA/IDOR in GraphQL

**Broken Object Level Authorization (BOLA)**, commonly seen as IDOR, occurs when a client can reference an object by ID and the server returns or operates on it without verifying permissions.

Example:

```graphql
query GetInvoice($id: ID!) {
  invoice(id: $id) {
    id
    number
    totalAmount
  }
}
```

Unsafe resolver:

```typescript
const resolvers = {
  Query: {
    invoice: (_parent: unknown, args: { id: string }, ctx: Context) => {
      // UNSAFE: looks up by ID without checking principal/tenant.
      return ctx.db.invoice.findUnique({ where: { id: args.id } });
    }
  }
};
```

The client only changes `id`. Even if IDs are random UUIDs, **unguessable does not mean authorized**.

Correct approach: **fetch the object within the authorized data scope**, then apply granular policy checks if needed.

```typescript
const resolvers = {
  Query: {
    invoice: async (
      _parent: unknown,
      args: { id: string },
      ctx: Context
    ) => {
      const principal = requirePrincipal(ctx);

      return ctx.db.invoice.findFirst({
        where: {
          id: args.id,
          tenantId: principal.tenantId
        }
      });
    }
  }
};
```

This example only illustrates tenant scoping; in systems with shared invoices or complex ACLs, you must also check **owner, membership, assignment, resource status, and policy**. A scoped query alone does not replace all authorization logic.

## 7. BFLA: A Valid Mutation Does Not Mean Authorized to Call

**Broken Function Level Authorization (BFLA)** occurs when a caller invokes functionality intended only for another role or privilege level.

Schema:

```graphql
type Mutation {
  approveInvoice(id: ID!): Invoice!
  deleteTenant(id: ID!): Boolean!
}
```

The schema states the function **exists**, not who is permitted to call it.

Anti-pattern:

```typescript
Mutation: {
  approveInvoice: (_: unknown, { id }: { id: string }, ctx: Context) =>
    ctx.billingService.approve(id)
}
```

Check **action + resource + principal**:

```typescript
Mutation: {
  approveInvoice: async (
    _: unknown,
    { id }: { id: string },
    ctx: Context
  ) => {
    const principal = requirePrincipal(ctx);
    const invoice = await ctx.invoiceService.requireVisibleInvoice(
      principal, id
    );

    await ctx.authorization.require(
      principal, "invoice:approve", invoice
    );

    return ctx.invoiceService.approveAuthorized(
      principal, invoice.id
    );
  }
}
```

`requireVisibleInvoice`, `require`, and `approveAuthorized` are **illustrative design APIs**, not GraphQL built-ins. Real implementations must guard against **time-of-check/time-of-use**, state transitions, concurrency, and DB constraints inside the service/transaction, not merely check once in the resolver.

## 8. Field-Level Data Exposure: Sensitive Fields Need Separate Permissions

A schema might define:

```graphql
type User {
  id: ID!
  displayName: String!
  email: String
  phoneNumber: String
  securityNotes: String
}
```

Permission to read a `User` object **does not imply** permission to read `email` or `securityNotes`. If the parent object carries a `securityNotes` property and GraphQL uses the **default field resolver**, that field can be returned without passing through any custom policy.

Unsafe design example:

```typescript
// GraphQL default resolver can read user.securityNotes
// if the schema exposes the field without an authorizing resolver.
return ctx.db.user.findUnique({ where: { id } });
```

Good design choices:

- Give each sensitive field an explicit resolver calling a policy/service.
- Or have the service return a **projected DTO** containing only fields the caller is permitted to see.
- Consider omitting fields that should never be public from the public schema altogether.
- If a field can be denied depending on the user, design GraphQL nullability and error semantics appropriately.
- Test field access across **every parent path** and every role, not just a single query.

### Illustrative field resolver

```typescript
User: {
  email: async (user: UserRecord, _args: unknown, ctx: Context) => {
    const principal = requirePrincipal(ctx);
    if (!ctx.policy.canReadEmail(principal, user)) {
      return null;
    }
    return user.email;
  }
}
```

Specify in the API contract when a field may be null due to **missing data** versus **insufficient permissions**. Some products prefer returning a `FORBIDDEN` error instead of null; the choice affects UX, GraphQL null propagation, and whether data existence is disclosed.

## 9. Running Example Schema

Assume a multi-tenant invoicing platform:

```graphql
scalar DateTime

type Query {
  me: User
  invoice(id: ID!): Invoice
  customer(id: ID!): Customer
  invoices(first: Int = 20, after: String): InvoiceConnection!
  node(id: ID!): Node
}

type Mutation {
  updateInvoiceNote(id: ID!, note: String!): Invoice!
  approveInvoice(id: ID!): Invoice!
}

interface Node {
  id: ID!
}

type Invoice implements Node {
  id: ID!
  number: String!
  totalAmount: Float!
  status: String!
  customer: Customer!
  internalNotes: String
}

type Customer implements Node {
  id: ID!
  displayName: String!
  privateEmail: String
  invoices(first: Int = 20): [Invoice!]!
}

type User implements Node {
  id: ID!
  displayName: String!
  email: String
}

type InvoiceConnection {
  nodes: [Invoice!]!
  pageInfo: PageInfo!
}

type PageInfo {
  endCursor: String
  hasNextPage: Boolean!
}
```

In this schema:

- `invoice(id)` and `node(id)` require object-level AuthZ.
- `invoices` and `Customer.invoices` must filter by permissions at the data source.
- `Invoice.internalNotes`, `Customer.privateEmail`, and `User.email` have field-level policies.
- `approveInvoice` requires business action authorization and state validation.
- Pagination must apply **over the already-scoped set**, avoiding leaks through lists, filters, or cursors.
- `Customer` reached via nested fields must still be protected.

The schema carries no policies of its own. They must live in **implemented and tested** resolvers, services, repositories, or directive middleware.

## 10. How to Populate a Trustworthy Principal in Context

GraphQL `context` typically carries request-level information such as principal, tenant, locale, database connection, per-request loaders, and logger.

**Never let the client write context**:

```typescript
// UNSAFE:
const context = {
  userId: req.body.userId,
  tenantId: req.body.tenantId,
  role: req.body.role
};
```

Instead, middleware authenticates the token/session and constructs the principal from the verified identity.

```typescript
type Principal = {
  userId: string;
  tenantId: string;
  roles: readonly string[];
};

type Context = {
  principal: Principal | null;
  db: DatabaseClient;
  policy: PolicyService;
  loaders: RequestLoaders;
};

function requirePrincipal(ctx: Context): Principal {
  if (!ctx.principal) {
    throw new GraphQLError("Authentication required", {
      extensions: { code: "UNAUTHENTICATED" }
    });
  }
  return ctx.principal;
}
```

`GraphQLError` comes from the `graphql` package; `DatabaseClient`, `PolicyService`, and `RequestLoaders` are application interfaces.

**Rules:**

1. Validate token/signature, issuer, audience, expiry, and session status per your auth stack.
2. Construct context server-side, never from GraphQL variables.
3. User tenant selection must be checked against membership/authorization.
4. Never share a mutable singleton context across requests.
5. Avoid logging raw tokens or full contexts containing credentials.
6. If context lacks a principal in a resolver requiring authentication, **fail closed**.
7. For subscriptions/long-lived connections, define explicit re-auth/revocation policies.

## 11. A Shared Policy Service Instead of Scattered Ad-Hoc Role Checks

A growing application can have hundreds of resolvers. If each resolver checks `role === "admin"` or `tenantId` differently, bypasses emerge and auditing becomes hard.

A shared service can define:

```typescript
interface AuthorizationPolicy {
  canReadInvoice(principal: Principal, invoice: InvoiceRecord): boolean;
  canReadCustomer(principal: Principal, customer: CustomerRecord): boolean;
  canReadInternalNotes(principal: Principal, invoice: InvoiceRecord): boolean;
  canUpdateInvoiceNote(principal: Principal, invoice: InvoiceRecord): boolean;
  canApproveInvoice(principal: Principal, invoice: InvoiceRecord): boolean;
}
```

Decisions depend on:

- Principal identity and tenant membership.
- Action: `read`, `update`, `approve`.
- Resource ownership, tenant, ACL, and status.
- Business attributes: project, department, assignment, or approval state.
- Environment/feature-gate policies when they carry security impact.

**Having a policy service does not guarantee it is called.** If another resolver queries a repository directly and bypasses the policy, the vulnerability remains. A strong architecture pushes **scoped data access and authorization** down into services/repositories while enforcing field rules at the GraphQL boundary.

## 12. Default Deny and Scoped Object Fetching

Two common patterns:

**A. Fetch freely then check:**

```typescript
const invoice = await db.invoice.findUnique({ where: { id } });
if (!invoice || invoice.tenantId !== principal.tenantId) {
  return null;
}
return invoice;
```

**B. Fetch within the permitted scope:**

```typescript
return db.invoice.findFirst({
  where: {
    id,
    tenantId: principal.tenantId
  }
});
```

Approach B usually reduces the chance of cross-tenant data flowing deeper into the call stack. When policies go beyond tenant equality, you may need both a scoped query **and** an explicit policy decision.

When authorization depends on record state, minimal metadata may need to be read before deciding. In that case, `requireAuthorized...` methods in the service must keep data access **internal** and never expose unauthorized objects to resolvers or responses.

**Default deny:** If the principal is missing, policy is indeterminate, the ACL service is unavailable, or tenants do not match, **never allow by default**. Handle availability explicitly without broadening permissions.

## 13. Global IDs and `node(id)`: Opaque IDs Are Not Passwords

Some GraphQL clients use global IDs, sometimes Base64-encoding type and database ID into values representing something like `Invoice:481`.

**Base64 is neither encryption nor authorization.** Even a random ID does not prove the caller may read the object.

Example query:

```graphql
query NodeLookup($id: ID!) {
  node(id: $id) {
    id
    ... on Invoice {
      number
      totalAmount
    }
    ... on Customer {
      displayName
      privateEmail
    }
  }
}
```

A generic resolver is dangerous if it decodes type/id, calls `findById`, and returns the object immediately.

Proper approach:

1. Parse IDs against a narrow grammar; reject unsupported types or formats.
2. Map `type` through a server-owned **allowlist of resolvers/services**.
3. Look up the object within tenant scope and verify read permission for that type.
4. When sensitive fields are selected, field resolvers continue enforcing their corresponding permissions.
5. Reject overly long or malformed IDs; never derive paths, SQL, or table names from raw decoded strings.
6. Avoid leaking object existence via distinct error messages if policy requires hiding existence.
7. Test the same object via `Query.invoice`, `Query.node`, and nested routes.

### Conceptual registry

```typescript
const nodeLoaders = {
  Invoice: loadAuthorizedInvoice,
  Customer: loadAuthorizedCustomer
} as const;

// NEVER access database tables using raw decoded type input.
// Dispatch only through a reviewed registry.
```

**IDs only identify. Access permission is an independent decision.**

## 14. Tenant Isolation Must Apply to Every Query and Relation

Suppose tenants A and B both have invoices.

An unsafe API:

```typescript
invoices: (_: unknown, args: { first: number }, ctx: Context) =>
  ctx.db.invoice.findMany({ take: args.first });
```

This returns records from multiple tenants if the DB query does not scope them.

Better approach:

```typescript
invoices: async (_: unknown, args: { first?: number }, ctx: Context) => {
  const principal = requirePrincipal(ctx);
  const first = validatePageSize(args.first, 20, 50);

  // Scope by both tenant and assignment/role.
  const where = principal.roles.includes("finance")
    ? { tenantId: principal.tenantId }
    : { tenantId: principal.tenantId, assignedUserId: principal.userId };

  // Illustrative repository API: returns InvoiceConnection,
  // filtering by `where` BEFORE sort/cursor/pagination/count.
  return ctx.invoiceRepository.listConnection({
    where,
    first,
    orderBy: [{ createdAt: "desc" }, { id: "desc" }]
  });
}
```

Additional checks to verify:

- Is the caller allowed to **list** this resource type?
- Do tenants have differing ACL/role filters?
- Are there "shared with user" records requiring union ACL logic?
- Can user-supplied filters remove or override the tenant predicate?
- Can cursors be tampered with to read another tenant's data?
- Do counts and aggregates share the exact same scope?

**A `tenantId` in GraphQL arguments is never the source of truth.** If the app supports switching tenants, the principal's membership must be verified before activating the target tenant.

## 15. List Filtering Must Happen Before Pagination and Counting

Anti-pattern:

```typescript
const rows = await db.invoice.findMany({ take: 20 });
return rows.filter(row => canReadInvoice(principal, row));
```

This causes:

- Under-filled pages and broken pagination.
- `totalCount` leaking the count of unauthorized records.
- Cursors advancing across unauthorized records.
- Wasted memory/DB work searching for more authorized items.
- Sorting/searching affected by records filtered out afterward.

**Prefer applying auth scope directly inside the query** before `ORDER BY`, `LIMIT`, cursors, counts, and aggregates.

```text
Correct:
Authorized scope → Business filters → Sort → Pagination → Response

Error-prone:
All records → Sort → Limit → Filter unauthorized → Response
```

For highly complex policies requiring post-filtering, design a paging algorithm that preserves resource bounds and does not leak unauthorized counts or cursors; do not merely tack `.filter()` onto the end.

## 16. Nested Resolvers Must Not Blindly Trust Parent Permissions

Example:

```graphql
query {
  customer(id: "c-12") {
    invoices(first: 20) {
      id
      number
    }
  }
}
```

Even when `customer` was legitimately accessed, the caller **does not necessarily have permission to read all of that customer's invoices**.

Anti-pattern:

```typescript
Customer: {
  invoices: (customer: CustomerRecord, _args: unknown, ctx: Context) =>
    ctx.db.invoice.findMany({
      where: { customerId: customer.id }
    })
}
```

Add tenant scope and invoice policies:

```typescript
Customer: {
  invoices: async (
    customer: CustomerRecord,
    args: { first?: number },
    ctx: Context
  ) => {
    const principal = requirePrincipal(ctx);
    await ctx.policy.requireReadCustomer(principal, customer);

    return ctx.invoiceService.listReadableForCustomer({
      principal,
      customerId: customer.id,
      limit: validatePageSize(args.first, 20, 50)
    });
  }
}
```

When a nested resolver is reused via `node` or another query, it keeps its check. **Never rely on which root resolver the client passed through beforehand.**

## 17. Relation Edges Can Leak Info Even When Fields Are Null

An application might return `customer { invoices { id } }` or counts like `customer { invoiceCount }`.

Even if sensitive fields like `totalAmount` are hidden, the caller can still learn:

- How many invoices exist.
- Which IDs exist.
- Business process status.
- When documents were created.
- Associations between users and organizations.

**Authorization must evaluate edges, counts, and metadata**, not only raw PII.

Example:

```graphql
query {
  customer(id: "c-12") {
    invoiceCount
    invoices(first: 1) { id }
  }
}
```

If the caller is not allowed to list invoices, `invoiceCount` must not be computed from **all records** and returned accurately either. Aggregation resolvers are frequently overlooked during BOLA reviews.

## 18. Mutations: Read Permission Differs from Edit Permission, and Inputs Must Not Mass Assign

Example:

```graphql
mutation UpdateNote($id: ID!, $note: String!) {
  updateInvoiceNote(id: $id, note: $note) {
    id
    internalNotes
  }
}
```

Someone allowed to read an invoice is **not automatically** allowed to edit notes. The resolver must verify:

- The caller has `invoice:edit_note`.
- The invoice belongs to a valid tenant/ACL.
- Business state permits editing.
- `note` satisfies type, length, and content policies.
- Clients cannot write arbitrary fields like `tenantId`, `approvedBy`, or `status`.

Anti-pattern:

```typescript
// DO NOT DO THIS: mass assignment from GraphQL input.
await db.invoice.update({
  where: { id },
  data: args.input
});
```

Better approach:

```typescript
await ctx.invoiceService.updateNote({
  principal,
  invoiceId: id,
  note: validateNote(args.note)
});
```

`invoiceService.updateNote` must check permissions **within the transaction/mutation workflow** or use a sufficiently conditional update to mitigate TOCTOU; do not leave the resolver as the sole guard if the service has other callers.

## 19. Role-Based, Attribute-Based, and Relationship-Based Authorization

Not every application fits simple role checks.

| Model | Decision based on | Example |
| --- | --- | --- |
| **RBAC** | Principal's role | Finance role may approve |
| **ABAC** | Subject/resource/context attributes | Tenant + status + department |
| **ReBAC** | Relationship between subject and object | Project member may read file |
| **Ownership** | Resource owner | Creator may edit their own draft |
| **Capability/delegation** | Scoped, TTL-bounded grant | Time-limited share link |

A hybrid policy might look like:

```text
allow invoice:read when:
    principal.tenant_id == invoice.tenant_id
    and (
        principal has role finance
        or principal is assigned to invoice
        or principal holds a valid share permission
    )
    and invoice is not in a policy-locked state
```

**Do not scatter full RBAC/ABAC logic inside every resolver.** Resolvers should invoke a consistent, unit-tested policy service for each action, resource, and principal.

## 20. Aliases: One Operation Can Probe Many Object IDs

GraphQL supports aliases on the same field:

```graphql
query CheckSeveralObjects {
  first: invoice(id: "i-101") { id number }
  second: invoice(id: "i-102") { id number }
  third: invoice(id: "i-103") { id number }
}
```

If the `invoice` resolver enforces AuthZ per object, aliases are blocked properly. However, if the app only inspects a single `invoiceId` variable in pre-request middleware or checks only the operation name, additional selections can slip past.

**Rule:** Permissions must never be checked under the assumption that "one HTTP request accesses one object". A document can hold many aliases, fragments, and nested selections; **every access path to a resource** requires policy enforcement.

### Aliases are not an automatic bypass

Aliases are a valid feature. Risk arises when AuthZ is placed in the wrong root/wrapper or when aliases amplify data queries. Therefore combine:

- Authorization inside resolvers/services.
- Cost analysis and alias/field/operation limits.
- Rate limits per caller/tenant.
- Appropriate auditing when a single request performs many actions.

**Do not "fix" this by disabling aliases if the product needs them** while leaving the underlying authorization flaw unpatched.

## 21. Fragments and Type Conditions: Protecting Fields Even When Selected Indirectly

GraphQL fragments can request the same field across multiple locations:

```graphql
fragment ConfidentialInvoiceFields on Invoice {
  internalNotes
  totalAmount
}

query Example($id: ID!) {
  invoice(id: $id) {
    id
    ...ConfidentialInvoiceFields
  }
}
```

A flawed defense is scanning raw query text for field names or blacklisting substrings. Clients can use fragments, aliases, inline fragments, and alternate operations.

**Enforce permissions in the `Invoice.internalNotes` resolver** and, where needed, in the service reading sensitive values, regardless of the syntax used to select the field.

With interfaces/unions:

```graphql
query {
  search(term: "report") {
    ... on Invoice { internalNotes }
    ... on Customer { privateEmail }
  }
}
```

Each concrete type's fields need their own policy; search/result filtering logic must also be scoped. Fragments only change **how fields are selected**, never granting permissions.

## 22. DataLoader: Performance and Cross-User Cache Risk

DataLoader typically batches object loads and caches results to reduce N+1 queries. However, a mis-scoped cache can leak data:

```typescript
// DO NOT DO THIS: app-wide singleton loader caching solely by ID.
const invoiceLoader = new DataLoader(ids =>
  db.invoice.findMany({ where: { id: { in: [...ids] } } })
);
```

If results are cached by `id` without binding principal/tenant/permissions, a high-privilege user can populate the cache with an object that another user subsequently receives.

### Per-request loader design

```typescript
function createRequestLoaders(
  principal: Principal,
  db: DatabaseClient
): RequestLoaders {
  return {
    invoiceById: new DataLoader<string, InvoiceRecord | null>(
      async (ids) => {
        const rows = await db.invoice.findMany({
          where: {
            id: { in: [...ids] },
            tenantId: principal.tenantId
          }
        });

        // Tenant scope alone is insufficient for staff limited to assigned invoices.
        // Apply object-level policy on the batch before caching results.
        const permitted = rows.filter(row => canReadInvoice(principal, row));
        const byId = new Map(permitted.map(row => [row.id, row]));
        return ids.map(id => byId.get(id) ?? null);
      }
    )
  };
}
```

These interfaces belong to the application; `DataLoader` comes from the `dataloader` library. In the callback, **results must be returned in the exact key order** with placeholders for missing or unauthorized IDs, because DB batch queries do not guarantee order.

**Per-request scope** reduces cross-user cache risk, yet note:

- If a single request context supports tenant switching or impersonation, invalidate/rebuild loaders for the active principal.
- Records may still be restricted by ACLs beyond tenant equality.
- Batch loader services may need per-object permission filtering.
- Caches may hold stale data before a mutation; invalidate/clear appropriately.
- Never use a shared Redis cache keyed only by `id` for permission-projected data, unless cache keys and access policies encompass principal and scope.

**DataLoader solves N+1, not authorization.**

## 23. DataLoader Returning Internal Objects: Check Field-Level Policy

Suppose a loader fetches a full DB record containing `internalNotes`, `secretTags`, and `customerEmail`. Even if `Query.invoice` checks tenant, a default field resolver can expose those properties if exposed in the schema.

Design options:

1. **DTO projection:** the loader fetches only fields safe for most callers; sensitive fields use a dedicated loader with AuthZ.
2. **Explicit field resolver:** `Invoice.internalNotes` checks policy and loads separately if permitted.
3. **Policy-aware data service:** returns models/projections tailored to the principal and action.
4. **Data classification:** avoid placing secrets into GraphQL context objects unnecessarily.

Example:

```typescript
Invoice: {
  internalNotes: async (invoice: InvoiceRecord, _: unknown, ctx: Context) => {
    const principal = requirePrincipal(ctx);
    if (!ctx.policy.canReadInternalNotes(principal, invoice)) {
      return null;
    }

    return ctx.invoiceRepository.loadInternalNotes({
      invoiceId: invoice.id,
      tenantId: principal.tenantId
    });
  }
}
```

**The repository method must also keep its scope** if called elsewhere. If permissions can change between check and read, consider transaction/snapshot requirements or backend-enforced policies.

## 24. GraphQL Variables Separate Data from the GraphQL Document, Not SQL Injection

A GraphQL request can send:

```graphql
query SearchInvoices($term: String!) {
  searchInvoices(term: $term) {
    id
    number
  }
}
```

Variables pass values instead of building GraphQL documents via string concatenation. Yet a resolver can still concatenate `term` into SQL:

```typescript
// UNSAFE: GraphQL variable does not protect the SQL string.
const sql =
  "SELECT id, number FROM invoices WHERE number LIKE '%" +
  args.term +
  "%'";
return db.unsafeQuery(sql);
```

### Right direction: bind parameters at the data sink

```typescript
const term = validateSearchTerm(args.term);

const rows = await db.query(
  "SELECT id, number FROM invoices " +
  "WHERE tenant_id = $1 AND number ILIKE $2 " +
  "ORDER BY id LIMIT $3",
  [principal.tenantId, "%" + term + "%", pageLimit]
);
```

`$1`/`$2`/`$3` syntax illustrates SQL drivers supporting positional binding, such as PostgreSQL; the `db.query` API is hypothetical. In SQL `LIKE`, `%` and `_` keep **wildcard semantics**: if the goal is searching a **literal substring**, escape LIKE metacharacters per database dialect and use `ESCAPE` as supported by the driver. Binding prevents **SQL syntax injection**, not incorrect search logic.

**GraphQL schema validation ≠ SQL/NoSQL/LDAP/OS command parameterization.** Each downstream interpreter needs context-appropriate defenses.

## 25. Filter/Sort Inputs: Never Take DB Column or Field Names from Raw GraphQL Arguments

Example:

```graphql
query {
  invoices(sortBy: "createdAt", direction: DESC) {
    nodes { id number }
  }
}
```

An anti-pattern:

```typescript
// DO NOT let users pick raw column or ORDER BY expressions.
const sql = "SELECT * FROM invoices ORDER BY " + args.sortBy;
```

SQL parameters cannot directly bind **column identifiers** in `ORDER BY`. In GraphQL, use enums and constant mappings:

```graphql
enum InvoiceSortField {
  CREATED_AT
  NUMBER
}

enum SortDirection {
  ASC
  DESC
}
```

```typescript
const SORT_COLUMNS = {
  CREATED_AT: "created_at",
  NUMBER: "number"
} as const;

const SORT_DIRECTIONS = {
  ASC: "ASC",
  DESC: "DESC"
} as const;

function buildTrustedSort(field: keyof typeof SORT_COLUMNS,
                          direction: keyof typeof SORT_DIRECTIONS) {
  const column = SORT_COLUMNS[field];
  const order = SORT_DIRECTIONS[direction];
  if (!column || !order) throw new Error("Invalid sort");
  return column + " " + order;
}
```

Insert only `buildTrustedSort` output from **server-owned maps** into SQL syntax, and combine with tenant predicate and limit bindings as in Section 24. Depending on the ORM, prefer typed sort APIs over building raw SQL.

### NoSQL/ORM

Never copy raw GraphQL input objects directly into NoSQL query operators or ORM `where` clauses if input can contain `$ne`, `$or`, nested operator objects, or unallowed fields. **Project each valid field**, and control operators, limits, and tenant predicates in the repository.

## 26. GraphQL Input Objects and Mass Assignment in Mutations

A schema with an input object:

```graphql
input UpdateInvoiceInput {
  id: ID!
  note: String
  status: String
  tenantId: ID
}
```

If the server passes the entire input straight into an ORM update, clients can attempt to change `status`, `tenantId`, or privileged fields even if the UI hides them.

**Better:** Design inputs around **business intent**.

```graphql
input UpdateInvoiceNoteInput {
  id: ID!
  note: String!
}

type Mutation {
  updateInvoiceNote(input: UpdateInvoiceNoteInput!): Invoice!
}
```

Narrow resolver/service mapping:

```typescript
const input = args.input;
const principal = requirePrincipal(ctx);
const note = validateInvoiceNote(input.note);

return ctx.invoiceService.updateNoteAuthorized({
  invoiceId: input.id,
  principal,
  newNote: note
});
```

**Trimming fields in the schema alone is not enough.** The service must guard state, owner, tenant, and other callers, especially when REST endpoints or batch jobs invoke the same logic.

## 27. Mutation Authorization Must Be Concurrency-Safe

A race-prone pattern:

```text
T1: Resolver reads Invoice.status = DRAFT
T1: Resolver checks caller may approve
T2: Another request changes owner/status or revokes membership
T1: Resolver updates status = APPROVED
```

When policy depends on current state or tenant membership, protect against **time-of-check/time-of-use (TOCTOU)**.

Approaches:

- Read/check/update inside a transaction with appropriate isolation.
- Use **conditional updates** binding `tenant_id`, `status`, and version/optimistic lock.
- Re-check policy close to commit time when necessary.
- Use database row-level security or constraints as an additional layer where appropriate.
- Run side effects (emails/payments/webhooks) only after commit or through an authorized outbox.
- Enforce idempotency and state-machine validation.

### SQL conditional update (conceptual)

```sql
UPDATE invoices
SET status = 'APPROVED', version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :authenticated_tenant
  AND status = 'DRAFT'
  AND version = :expected_version
RETURNING id, tenant_id, status, version;
```

This is part of the solution, not full RBAC on its own: approval rights must still be verified from principal and policy, not solely tenant matching.

## 28. Pagination, Cursors, and Counts Must Not Leak Scope

Some GraphQL APIs use Relay-style connections:

```graphql
query {
  invoices(first: 20, after: "opaque-cursor") {
    nodes { id number }
    pageInfo { endCursor hasNextPage }
  }
}
```

Key considerations:

- `first` must have a maximum; never trust unbounded user values.
- Cursors must be parsed and validated, never concatenated into SQL.
- **Cursors are not authentication tokens** and can be inspected or modified by clients.
- Every cursor-based query must include tenant/ACL scope.
- `totalCount` and aggregates must count only within the authorized scope.
- Sorting must be stable and deterministic for pagination.
- Do not encode sensitive data into decodable cursors if the API intends to keep it hidden.
- Even if cursors are signed against tampering, never skip AuthZ.
- Avoid leaking info via `pageInfo` from an unauthorized dataset.

### Ordering error

```text
Bad: all invoices → global cursor → pagination → tenant filter
Good: authorized invoices → business filters → cursor/pagination
```

When cross-tenant sharing must be supported, policy must determine the allowed set before counting or paging.

## 29. Error Handling: GraphQL Errors Can Reveal Resource Existence

A server might return:

```json
{
  "data": { "invoice": null },
  "errors": [
    {
      "message": "Forbidden",
      "path": ["invoice"],
      "extensions": { "code": "FORBIDDEN" }
    }
  ]
}
```

GraphQL errors have their own structure; an HTTP response can carry status 200 even when execution errors occur, depending on server/protocol/config. **Tests must inspect `data` and `errors`**, not only HTTP status.

Considerations:

- For unauthorized object lookups, returning `null`/`NOT_FOUND` can prevent leaking object existence if policy requires it.
- For fields with distinct permissions, returning null or a controlled `FORBIDDEN` may fit.
- Never return raw stack traces, DB queries, SQL errors, internal role names, or object owner IDs.
- Errors must not leak data via `extensions`, `originalError`, or logging middleware.
- Preserve safe correlation IDs and audit denied decisions in structured logs.
- Avoid using detailed real errors that let clients infer sensitive transaction states where avoidable.

### GraphQL nullability

If a field is declared `String!` yet the resolver returns `null` due to missing permissions, GraphQL raises an error and performs **null propagation up to the parent**, potentially wiping out more data than intended. Design field sensitivity and nullability upfront; never just drop `return null` into a non-null field without verifying response behavior.

## 30. Introspection and Schema Visibility Are Not AuthZ

GraphQL introspection lets clients inspect schema, type, and field metadata when enabled by the server. This is useful for tooling, not data authorization.

**Even with introspection disabled in production**, a client can:

- Learn field names from frontend bundles, docs, or earlier introspection.
- Use approved persisted operations.
- Probe queries based on known schemas.
- Call nested fields across alternate paths.

**Hiding field names cannot be treated as authorization.** To protect sensitive data, field resolvers/services must check permissions or omit the field from the public schema. Introspection can be gated per environment/product policy, but it never replaces AuthZ enforcement.

## 31. Directives Like `@auth`: Useful Only If Actually Executed

A schema may declare a custom directive:

```graphql
directive @requiresRole(role: String!) on FIELD_DEFINITION

type Mutation {
  approveInvoice(id: ID!): Invoice!
    @requiresRole(role: "FINANCE")
}
```

**A directive declaration does not automatically enforce permissions.** The server must wire a valid implementation into the execution path or use a build-time schema transform/wrapper.

Common failure modes:

1. Directive checks role only, ignoring **resource-level AuthZ**.
2. Fields on nested relations are not wrapped.
3. Directive runs after the resolver already read data or triggered side effects.
4. Inherited/interface/federated fields are skipped during schema composition.
5. Resolvers in another framework omit the directive implementation.
6. A developer adds a new field and forgets the directive.
7. Queries/mutations pass through another gateway that does not execute the directive.

**Defense-in-depth:** Directives/middleware can be convenient enforcement layers, but **service-level policies** must still guard calls arriving from GraphQL, REST, background jobs, and event consumers.

## 32. Persisted Queries Do Not Replace Authorization

**Persisted queries** or operation allowlists restrict which documents may execute, helping limit attack surface and query cost. However, an allowlisted document still accepts variables:

```graphql
query ApprovedOperation($id: ID!) {
  invoice(id: $id) { id number }
}
```

If the caller swaps `$id` for another tenant's ID, **the operation document is still allowed**. Therefore:

- Check principal/tenant/object/field in resolvers.
- Validate variables, IDs, page sizes, and business constraints.
- Enforce per-operation cost/role restrictions as needed.
- Never treat a query's SHA hash as proof the user is authorized.
- When clients span multiple roles, the allowlist must also enforce role-appropriate policies.

Persisted queries govern **which query documents exist**, not object-level authorization.

## 33. Query Depth/Complexity and Authorization Are Separate Axes

A user permitted to read only their own resources can still send a valid yet prohibitively expensive query:

```graphql
query {
  me {
    organizations {
      customers {
        invoices {
          customer {
            invoices {
              id
            }
          }
        }
      }
    }
  }
}
```

Risks include:

- N+1 DB queries.
- Excessive CPU/memory/I/O.
- GraphQL aliases multiplying field executions.
- Deep recursion or heavy fragment reuse.
- Large list cardinality and unbounded pagination.
- Expensive aggregations or search terms.
- Repeated authorization service calls themselves causing DoS without a budget.

Defenses:

1. Check max depth/cost before execution.
2. Bound `first`/`limit` and total returned nodes.
3. Use per-request batching/DataLoader without skipping AuthZ.
4. Rate/concurrency limits per user/tenant/operation.
5. Appropriate timeouts and cancellation on DB/network clients.
6. Persisted operations for clients needing tighter controls.
7. Per-resolver/cost metrics and anomaly alerts.

**Complexity limits do not fix IDOR**, just as correct AuthZ does not automatically prevent DoS.

## 34. Subscriptions: Permissions at Connection, Subscription, and Event Time

GraphQL subscriptions push continuous updates over WebSockets or other transports.

Example:

```graphql
subscription InvoiceUpdates($invoiceId: ID!) {
  invoiceUpdated(invoiceId: $invoiceId) {
    id
    status
    totalAmount
  }
}
```

Checking once during the handshake can be insufficient:

- A user's role or tenant membership may be revoked while the connection stays open.
- An invoice may change owner/tenant or be deleted.
- User-chosen subscription filters might subscribe to unauthorized objects.
- Message payloads may hold sensitive fields requiring policy checks.
- Shared pub/sub topics could mix events across tenants.
- Connection re-authentication and token expiration must be defined.

### Multi-point policy

1. AuthN when establishing the connection/session.
2. AuthZ when subscribing to `invoiceId` or a topic.
3. Scope the event stream by tenant/authorized resources.
4. Recheck or invalidate subscriptions when permissions change, based on your threat model.
5. Apply field-level AuthZ when serializing each event if data sensitivity requires it.
6. Rate-limit subscription count, message rate, and payload size.
7. Clean up topics, loaders, and contexts on disconnect.

**Never treat an authenticated WebSocket connection as perpetual permission to receive every future event.**

## 35. GraphQL Federation: The Gateway Cannot Be the Only Authorization Layer

In federated GraphQL, a gateway/router composes schemas and routes execution across subgraphs/services. Reading `Invoice.customer` may span a billing subgraph and a customer subgraph.

```mermaid
flowchart LR
    A[GraphQL client] --> B[Router / Gateway]
    B --> C[Billing subgraph]
    B --> D[Customer subgraph]
    C --> E[Billing DB]
    D --> F[Customer DB]
    B --> G[Response]
    H[Signed identity context] --> B
    B -. Scoped propagation .-> C
    B -. Scoped propagation .-> D
```

Review items:

- The router must authenticate clients at the appropriate entrypoint.
- Subgraphs must trust only identities forwarded by an authenticated router/service, **never raw client `X-User-Id`/`X-Tenant-Id` headers**.
- Use mTLS, signed service identity/delegation, or appropriate internal authentication.
- Enforce AuthZ inside each subgraph/service for the resources it owns.
- Representation/reference resolvers such as `__resolveReference` require **object-level authorization**.
- Never let the router forward raw user-controlled headers into internal identity headers without sanitization/overwriting.
- Federated fields can be resolved independently; AuthZ must not assume a root resolver in another subgraph ran first.
- Cross-subgraph caches must bind scope and policy.

**A gateway can enforce coarse checks, but the data-owning service must still enforce permissions on the data it manages.**

## 36. Other Access Paths: REST, Jobs, DataLoader, Exports

A resolver may call `invoiceService.getById(id)`. If that service is also called by REST controllers, background jobs, message consumers, or admin tools, **putting checks only in the GraphQL resolver** leaves vulnerabilities on the other paths.

Behavioral architecture:

```text
GraphQL resolver ──┐
REST controller ───┤
Background worker ─┼→ invoiceService.requireAuthorized... → repository
Admin service ─────┘
```

Each entrypoint may carry a different principal: user, service account, or scheduled job. Distinguish clearly:

- **User principal:** acts on behalf of a user, scoped by membership and permissions.
- **Service principal:** narrowly scoped permissions for an authorized job.
- **Admin operations:** dedicated audited policies, never assuming "internal network" suffices.
- **Delegation/on-behalf-of:** who requested the action and what downstream services may do on their behalf.

**Never fall back to a broad `system` principal** when a GraphQL context lacks a user. Fail closed whenever an operation requiring authorization lacks a principal.

## 37. TypeScript: A Testable Authorization Policy

Consider a minimal policy: every principal can only view invoices in their own tenant; finance can view all tenant invoices, while staff can view only assigned invoices. Only finance can read internal notes or approve.

```typescript
type Principal = {
  userId: string;
  tenantId: string;
  roles: readonly string[];
};

type InvoiceRecord = {
  id: string;
  tenantId: string;
  assignedUserId: string | null;
  status: "DRAFT" | "SUBMITTED" | "APPROVED";
};

function canReadInvoice(
  principal: Principal,
  invoice: InvoiceRecord
): boolean {
  if (principal.tenantId !== invoice.tenantId) return false;

  return principal.roles.includes("finance") ||
    invoice.assignedUserId === principal.userId;
}

function canReadInternalNotes(
  principal: Principal,
  invoice: InvoiceRecord
): boolean {
  return principal.tenantId === invoice.tenantId &&
    principal.roles.includes("finance");
}

function canApproveInvoice(
  principal: Principal,
  invoice: InvoiceRecord
): boolean {
  return principal.tenantId === invoice.tenantId &&
    principal.roles.includes("finance") &&
    invoice.status === "SUBMITTED";
}
```

**This is an illustrative policy**, not a real policy required for every system. Design highlights:

- Decisions rely on the **authenticated principal**, not raw GraphQL arguments.
- **Tenant equality** is checked before role/assignment conditions.
- `read`, `read_internal_notes`, and `approve` are **distinct actions**.
- `approve` also depends on resource state.
- Policies can be unit-tested independently without starting a GraphQL server.

In business domains with sharing or delegated access, express exceptions explicitly in reviewed policies rather than scattering `|| isAdmin` checks that accidentally bypass tenant boundaries.

## 38. TypeScript: Scoped Repository Queries and Policy-Driven Resolvers

Suppose the application exposes repository and service APIs:

```typescript
interface InvoiceRepository {
  findByIdInTenant(
    id: string, tenantId: string
  ): Promise<InvoiceRecord | null>;

  listReadable(
    principal: Principal, first: number, after?: string
  ): Promise<{
    nodes: InvoiceRecord[];
    endCursor: string | null;
    hasNextPage: boolean;
  }>;
}

interface InvoiceService {
  requireVisibleInvoice(
    principal: Principal, id: string
  ): Promise<InvoiceRecord>;

  approveAuthorized(
    principal: Principal, id: string
  ): Promise<InvoiceRecord>;
}
```

Sample resolvers:

```typescript
const resolvers = {
  Query: {
    invoice: async (
      _: unknown,
      { id }: { id: string },
      ctx: Context
    ) => {
      const principal = requirePrincipal(ctx);
      if (!isValidInvoiceId(id)) return null;

      const invoice = await ctx.invoiceRepository.findByIdInTenant(
        id, principal.tenantId
      );

      if (!invoice || !canReadInvoice(principal, invoice)) return null;
      return invoice;
    },

    invoices: async (
      _: unknown,
      { first = 20, after }: { first?: number; after?: string },
      ctx: Context
    ) => {
      const principal = requirePrincipal(ctx);
      const limit = validatePageSize(first, 20, 50);

      const page = await ctx.invoiceRepository.listReadable(
        principal, limit, after
      );

      return {
        nodes: page.nodes,
        pageInfo: {
          endCursor: page.endCursor,
          hasNextPage: page.hasNextPage
        }
      };
    }
  },

  Invoice: {
    internalNotes: async (
      invoice: InvoiceRecord,
      _: unknown,
      ctx: Context
    ) => {
      const principal = requirePrincipal(ctx);

      if (!canReadInternalNotes(principal, invoice)) return null;

      return ctx.invoiceRepository.loadInternalNotesInTenant(
        invoice.id, principal.tenantId
      );
    }
  }
};
```

`isValidInvoiceId`, `validatePageSize`, and `loadInternalNotesInTenant` are illustrative APIs. Wire this together with your actual schema, context factory, and GraphQL library.

**Invariant of repository `listReadable`:** It must filter by tenant and principal/ACL **before** pagination and computing `hasNextPage`. If the repository filters only by tenant and omits the assignment-role policy in this example, the list will leak colleagues' invoices within the same tenant.

**Field-level:** When `internalNotes` is unauthorized, it returns `null` because the schema marks it nullable; when detailed errors are needed, design error semantics accordingly.

## 39. TypeScript: `node(id)` and Nested Access Do Not Bypass Services

A global node loader can dispatch by type after validating format:

```typescript
const nodeHandlers = {
  Invoice: async (principal: Principal, id: string, ctx: Context) => {
    const invoice = await ctx.invoiceRepository.findByIdInTenant(
      id, principal.tenantId
    );
    return invoice && canReadInvoice(principal, invoice) ? invoice : null;
  },

  Customer: async (principal: Principal, id: string, ctx: Context) => {
    return ctx.customerService.findReadableById(principal, id);
  }
};

async function resolveNode(
  globalId: string,
  ctx: Context
) {
  const principal = requirePrincipal(ctx);
  const decoded = parseTrustedGlobalIdFormat(globalId);

  if (!decoded) return null;
  const handler = nodeHandlers[
    decoded.type as keyof typeof nodeHandlers
  ];

  if (!handler) return null;
  return handler(principal, decoded.id, ctx);
}
```

`parseTrustedGlobalIdFormat` must validate length, format, type, and value; never map raw type strings into table names or dynamic method calls. `ctx.customerService.findReadableById` is a hypothetical method **enforcing AuthZ**.

For nested fields:

```typescript
const customerResolvers = {
  Customer: {
    invoices: (
      customer: CustomerRecord,
      { first = 20 }: { first?: number },
      ctx: Context
    ) => {
      const principal = requirePrincipal(ctx);

      return ctx.invoiceService.listReadableForCustomer({
        principal,
        customerId: customer.id,
        limit: validatePageSize(first, 20, 50)
      });
    }
  }
};
```

When the schema declares `Customer.invoices: [Invoice!]!`, the service returns **a list of permitted invoices**, not a connection object. Permission to view a customer does not mean all their invoices are readable.

**Testing the same `fileId`/`invoiceId` via root, `node`, and nested paths** is what proves protection does not depend on the entrypoint.

## 40. TypeScript: Mutations with Conditional Updates and Authorization

Illustrative service-level implementation:

```typescript
async function approveInvoiceAuthorized(
  principal: Principal,
  invoiceId: string,
  db: DatabaseClient
): Promise<InvoiceRecord> {
  if (!isValidInvoiceId(invoiceId)) {
    throw new GraphQLError("Invalid input", {
      extensions: { code: "BAD_USER_INPUT" }
    });
  }

  // Transaction handling and locking semantics belong to the DB API.
  return db.transaction(async tx => {
    const invoice = await tx.invoice.findByIdForUpdateInTenant(
      invoiceId, principal.tenantId
    );

    if (!invoice || !canApproveInvoice(principal, invoice)) {
      throw new GraphQLError("Action not allowed", {
        extensions: { code: "FORBIDDEN" }
      });
    }

    return tx.invoice.updateApprovedIfSubmitted({
      id: invoice.id,
      tenantId: principal.tenantId,
      expectedVersion: invoice.version,
      approvedBy: principal.userId
    });
  });
}
```

These methods are **pseudocode interfaces**: the framework/ORM must implement locking, transaction isolation, affected-row counts, version conflicts, and commit semantics properly. `updateApprovedIfSubmitted` must never drop the `status == SUBMITTED` or tenant predicate on update.

### Never let a resolver directly call an unauthenticated privileged service

```typescript
Mutation: {
  approveInvoice: async (
    _: unknown,
    args: { id: string },
    ctx: Context
  ) => approveInvoiceAuthorized(
    requirePrincipal(ctx), args.id, ctx.db
  )
}
```

If a background job needs to approve invoices, it must carry a **dedicated service principal and policy**, rather than calling an "unauthenticated" method under the assumption that the internal network is trusted.

## 41. Python Strawberry: Context Principal and Object-Checking Resolvers

An example with **Strawberry GraphQL** illustrating checks before returning data. The repository/service is an assumed application component.

```python
from dataclasses import dataclass

import strawberry
from graphql import GraphQLError

@dataclass(frozen=True)
class Principal:
    user_id: str
    tenant_id: str
    roles: frozenset[str]

@dataclass
class GqlContext:
    principal: Principal | None
    invoice_service: object

def require_principal(info) -> Principal:
    principal = info.context.principal
    if principal is None:
        raise GraphQLError(
            "Authentication required",
            extensions={"code": "UNAUTHENTICATED"},
        )
    return principal

@strawberry.type
class Invoice:
    id: strawberry.ID
    number: str
    total_amount: float

    @strawberry.field
    def internal_notes(self, info: strawberry.Info) -> str | None:
        principal = require_principal(info)

        if not info.context.invoice_service.can_read_notes(
            principal, str(self.id)
        ):
            return None

        return info.context.invoice_service.read_notes(
            principal, str(self.id)
        )

@strawberry.type
class Query:
    @strawberry.field
    def invoice(
        self, info: strawberry.Info, id: strawberry.ID
    ) -> Invoice | None:
        principal = require_principal(info)

        # Assumed method enforcing tenant + assignment.
        record = info.context.invoice_service.find_readable(
            principal, str(id)
        )
        if record is None:
            return None

        return Invoice(
            id=strawberry.ID(record.id),
            number=record.number,
            total_amount=record.total_amount
        )
```

**Note:** This illustrates the Strawberry API only and omits ASGI/HTTP integration, token verification, and DB implementation. In particular, `read_notes` should stay scoped and return null/safely if permission is lost, rather than relying solely on the earlier `can_read_notes` call if policies can change.

Key traits:

- `info.context` is built server-side from the request, not from GraphQL variables.
- Principal holds verified tenant and roles.
- `find_readable` enforces permissions in the service.
- Sensitive fields have dedicated resolvers.
- When default field resolvers read directly from DB models, guard against unintended exposure.

## 42. Java/Spring GraphQL: Protect in the Service, Not Just Controller Mappings

Example in Spring GraphQL:

```java
import org.springframework.graphql.data.method.annotation.Argument;
import org.springframework.graphql.data.method.annotation.QueryMapping;
import org.springframework.stereotype.Controller;
import java.security.Principal;

@Controller
public class InvoiceGraphqlController {
    private final InvoiceService invoiceService;

    public InvoiceGraphqlController(InvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @QueryMapping
    public InvoiceDto invoice(
        @Argument String id,
        Principal principal
    ) {
        if (principal == null) {
            throw new AccessDeniedException("Authentication required");
        }

        // Service enforces object-level policy and tenant scope.
        return invoiceService.findReadableInvoice(principal, id);
    }
}
```

`InvoiceService`, `InvoiceDto`, and `AccessDeniedException` are illustrative application types (import/define per your project). The GraphQL framework maps the `invoice` field to the matching method.

**Method-level security** such as `@PreAuthorize` can supplement action-level rules when Spring Security is properly configured, but:

- Role checks do not replace object-level checks.
- Proxy/method security does not always trigger on self-invocation or calls bypassing the proxy.
- Field-level resolvers such as `@SchemaMapping(typeName="Invoice", field="internalNotes")` still need policies.
- Test security along the real GraphQL execution path and service API.
- Downstream data access must constrain tenant scope, avoiding returning raw DB entities from resolvers.

### Using DataFetcher or `@SchemaMapping`

For nested relationships, the method must accept the source `InvoiceDto`/`CustomerDto` and the principal from context, then call an authorized service. **Never treat a parent object as proof the caller may read all of its relationships.**

## 43. Go gqlgen: Context Principal and Scoped Services

In a `gqlgen` application, resolvers retrieve `principal` from Go's `context.Context` (populated by authentication middleware) and call a permission-checking service.

```go
package graph

import (
    "context"
    "errors"
)

type Principal struct {
    UserID   string
    TenantID string
    Roles    []string
}

// Functions and types below are illustrative interfaces,
// not built-in gqlgen APIs.
func (r *queryResolver) Invoice(
    ctx context.Context, id string,
) (*model.Invoice, error) {
    principal, ok := auth.PrincipalFromContext(ctx)
    if !ok {
        return nil, errors.New("authentication required")
    }

    invoice, err := r.invoiceService.FindReadable(
        ctx, principal, id,
    )
    if err != nil {
        return nil, sanitizeGraphQLError(err)
    }
    return invoice, nil
}
```

This is **gqlgen-style pseudocode**; `queryResolver`, `model.Invoice`, `auth.PrincipalFromContext`, and `sanitizeGraphQLError` must be supplied by your project/generator. Use the exact resolver signatures and error extensions of your running version.

**Important:** Go's `context.Context` carries request-scoped principal and cancellation; it does not prove the principal is valid if middleware skips token validation. Never let users inject raw `tenantId` into context and treat it as authoritative scope.

Use typed repository APIs with tenant/ACL filters, never constructing SQL strings from `id`, `sortBy`, or other GraphQL inputs.

## 44. ASP.NET Core/Hot Chocolate: Attribute Auth Is One Layer, Not Every Layer

A .NET/Hot Chocolate server can use attributes or authorization middleware to require login/roles on fields. This helps block **operation-level** access, yet scoped resources still require service policies.

C# pseudocode:

```csharp
public sealed class Query
{
    // Attributes requiring authentication/roles may be applied
    // in schema/config; the service must still check the object.
    public async Task<InvoiceDto?> GetInvoice(
        string id,
        ClaimsPrincipal user,
        IInvoiceService invoices,
        CancellationToken cancellationToken)
    {
        if (user.Identity?.IsAuthenticated != true)
            throw new UnauthorizedAccessException();

        return await invoices.FindReadableAsync(
            user, id, cancellationToken);
    }
}
```

`InvoiceDto` and `IInvoiceService` are application types. Injecting `ClaimsPrincipal` into a resolver depends on the framework/version's parameter-binding mechanism; production setups may use `[GlobalState]`, `[Service]`, context, or `IHttpContextAccessor` per configuration. **Do not copy this snippet as a complete DI/schema registration method.**

Key points:

- `[Authorize]` attributes can block unauthenticated callers.
- Role-based policies can govern functions.
- **Object-level checks** still require `FindReadableAsync`.
- Sensitive fields like `Invoice.internalNotes` need dedicated resolvers or field middleware.
- Never return full EF entities with sensitive properties exposed by default.
- Test GraphQL `data`/`errors` responses and multi-tenant queries.

## 45. Permission Testing Matrix: User, Tenant, Action, Query Path

Set up minimal fixtures:

- **User A1:** tenant A, role staff, assigned invoice A-1.
- **User A2:** tenant A, role staff, not assigned invoice A-1.
- **User AF:** tenant A, role finance, permitted to view/approve invoice A.
- **User B1:** tenant B, role finance, no access to invoice A.
- **Anonymous:** no principal.
- **Service account:** narrowly scoped permissions for a specific job, not system-wide by default.

| Caller | Resource | Access | Expected |
| --- | --- | --- | --- |
| A1 | A-1 | `Query.invoice` | Sees standard fields |
| A2 | A-1 | `Query.invoice` | Cannot see A-1 |
| B1 | A-1 | `Query.invoice` | Cannot see A-1 |
| Anonymous | A-1 | `Query.invoice` | No access |
| A1 | A-1 | `Invoice.internalNotes` | Null/denied |
| AF | A-1 | `Invoice.internalNotes` | Allowed per finance policy |
| B1 | A-1 | `Query.node` | Cannot see A-1 |
| A2 | A-1 | Nested `Customer.invoices` | Cannot see A-1 |
| AF | A-1 in SUBMITTED state | `approveInvoice` | Allowed |
| A1 | A-1 | `approveInvoice` | Denied |
| B1 | A-1 | `approveInvoice` | Denied |
| AF | B-1 | `approveInvoice` | Denied |
| AF | A-1 already APPROVED | `approveInvoice` | Denied/idempotent per policy |
| A1 | Invoice collection | List/pagination | Only assigned records |
| B1 | Invoice collection | Count/aggregate | Does not count tenant A |

**Important:** Run this matrix across **different query paths**: `invoice`, `node`, `customer.invoices`, `search`, mutations, subscriptions, and DataLoader batches.

## 46. Jest/Vitest: Unit Tests for Policy Decisions

The policy functions from Section 37 can be tested independently:

```typescript
import { describe, it, expect } from "vitest";

const a1 = {
  userId: "u-a1", tenantId: "tenant-a", roles: ["staff"]
};
const financeA = {
  userId: "u-af", tenantId: "tenant-a", roles: ["finance"]
};
const financeB = {
  userId: "u-bf", tenantId: "tenant-b", roles: ["finance"]
};
const invoiceA = {
  id: "i-a1",
  tenantId: "tenant-a",
  assignedUserId: "u-a1",
  status: "SUBMITTED"
};

describe("invoice policy", () => {
  it("only reads assigned invoices within the tenant", () => {
    expect(canReadInvoice(a1, invoiceA)).toBe(true);
    expect(canReadInvoice(
      { ...a1, userId: "u-a2" }, invoiceA
    )).toBe(false);
  });

  it("denies finance from another tenant", () => {
    expect(canReadInvoice(financeB, invoiceA)).toBe(false);
    expect(canReadInternalNotes(financeB, invoiceA)).toBe(false);
  });

  it("allows only same-tenant finance to approve SUBMITTED", () => {
    expect(canApproveInvoice(financeA, invoiceA)).toBe(true);
    expect(canApproveInvoice(a1, invoiceA)).toBe(false);
    expect(canApproveInvoice(financeB, invoiceA)).toBe(false);
    expect(canApproveInvoice(
      financeA, { ...invoiceA, status: "APPROVED" }
    )).toBe(false);
  });
});
```

**TypeScript note:** In projects with strict literal unions, type the fixtures as `Principal`/`InvoiceRecord` or use `satisfies` so `status` and `roles` infer properly. The snippet illustrates test logic; adapt typing and imports to your project.

Unit tests only show that **the policy function is correct**. A resolver that forgets to invoke the policy can still leak data; real GraphQL execution integration tests are required.

## 47. GraphQL Integration Tests: Checking `data`, `errors`, and Nested Paths

A test environment can invoke GraphQL `execute/graphql` with the real schema, resolvers, and context, or go through the framework's HTTP server:

```typescript
import { graphql } from "graphql";
import { describe, it, expect } from "vitest";

// schema and contextFor are project fixtures.
// contextFor("user-b") creates an authenticated principal for tenant B.

describe("GraphQL authorization", () => {
  it("denies cross-tenant invoice", async () => {
    const result = await graphql({
      schema,
      source: [
        "query($id: ID!) {",
        "  invoice(id: $id) { id number totalAmount }",
        "}"
      ].join("\n"),
      variableValues: { id: "i-tenant-a" },
      contextValue: contextFor("user-b")
    });

    expect(result.data?.invoice).toBeNull();
    // Depending on the contract, a FORBIDDEN error may or may not appear.
    // Do not assert only HTTP status 200/403.
  });

  it("does not leak notes via fragment", async () => {
    const result = await graphql({
      schema,
      source: [
        "query($id: ID!) {",
        "  invoice(id: $id) {",
        "    id",
        "    ...SensitiveFields",
        "  }",
        "}",
        "fragment SensitiveFields on Invoice { internalNotes }"
      ].join("\n"),
      variableValues: { id: "i-assigned-to-a1" },
      contextValue: contextFor("user-a1")
    });

    expect(result.data?.invoice?.internalNotes).toBeNull();
  });

  it("aliases do not bypass object authorization", async () => {
    const result = await graphql({
      schema,
      source: [
        "{",
        '  allowed: invoice(id: "i-assigned-to-a1") { id }',
        '  denied: invoice(id: "i-tenant-b") { id }',
        "}"
      ].join("\n"),
      contextValue: contextFor("user-a1")
    });

    expect(result.data?.allowed?.id).toBe("i-assigned-to-a1");
    expect(result.data?.denied).toBeNull();
  });
});
```

This is a **test blueprint**: real schema, DB, and context fixtures are needed, and test data must align with policy. If the schema uses non-null fields and a field denial triggers error propagation, adjust assertions per the contract. **A single path returning an unauthorized ID fails the test**, even if all other paths are protected.

## 48. Testing DataLoader, Pagination, and Cache Isolation

Unit-testing a single resolver cannot prove that caches and list queries are properly scoped.

### Per-request DataLoader

Test with two principals:

1. Finance A in tenant A calls the loader to read invoice A-1.
2. Finance B in tenant B calls the loader with the same ID A-1.
3. B's result must be null/denied, even though A cached it earlier.
4. Repeat with concurrent requests and batch loaders receiving multiple IDs.
5. Test shared caches (Redis/in-memory) if the application uses them.

```typescript
it("loaders do not leak across tenants", async () => {
  const ctxA = contextFor("finance-a");
  const ctxB = contextFor("finance-b");

  expect((await ctxA.loaders.invoiceById.load("i-a1"))?.id)
    .toBe("i-a1");

  expect(await ctxB.loaders.invoiceById.load("i-a1"))
    .toBeNull();
});
```

**Never create a shared singleton loader** in production when data or permissions depend on the principal. Also avoid keeping DataLoader caches beyond the request/session lifetime, and clear caches after relevant mutations.

### Pagination and aggregates

With records from tenants A and B interleaved chronologically:

- Pages 1, 2, 3 contain only records the user is authorized to view.
- `totalCount`/`hasNextPage` reflect only the authorized dataset.
- Tenant B's cursor cannot be used to read or infer tenant A's records.
- Negative, zero, oversized, or wrong-type `first` values are handled per contract.
- Filters and sorts cannot override tenant/ACL predicates.
- Never use post-`LIMIT` `.filter()` to simulate authorization.

## 49. Denied Mutations Must Not Cause Side Effects

A dangerous bug is performing the write first and checking permissions afterward:

```typescript
// UNSAFE: check happens after state mutation.
const updated = await ctx.invoiceService.approve(args.id);
if (!ctx.policy.canApproveInvoice(principal, updated)) {
  throw new GraphQLError("Forbidden");
}
```

Even though GraphQL returns an error, the DB may already be updated, emails/webhooks sent, or outbox events written.

Proper tests must inspect **state and side effects**:

```typescript
it("denied approve leaves state and outbox unchanged", async () => {
  const before = await testDb.invoice.findById("i-a1");
  const oldCount = await testOutbox.count();

  const result = await executeGraphqlAs("staff-a1", {
    query: [
      "mutation($id: ID!) {",
      "  approveInvoice(id: $id) { id status }",
      "}"
    ].join("\n"),
    variables: { id: "i-a1" }
  });

  expect(result.errors?.length).toBeGreaterThan(0);

  const after = await testDb.invoice.findById("i-a1");
  expect(after.status).toBe(before.status);
  expect(after.version).toBe(before.version);
  expect(await testOutbox.count()).toBe(oldCount);
});
```

`executeGraphqlAs`, `testDb`, and `testOutbox` are illustrative fixtures to wire to your real implementation. If the API returns domain result objects instead of GraphQL errors, test according to that contract. **No unauthorized side effects** is the critical invariant.

Add race tests where role/membership, status, or owner changes concurrently with a mutation. Checks must be enforced close enough to commit via transactions and conditional updates.

## 50. Subscriptions and Federation: Testing Permissions When Context Changes

For subscription `invoiceUpdated(invoiceId)`:

1. User A subscribes to invoice A-1 while authorized.
2. User B attempts to subscribe to the same invoice → denied.
3. User A's role or tenant membership is revoked.
4. A new update event is published.
5. User A stops receiving sensitive data per the revalidation policy.
6. On disconnect, the system cleans up subscriptions, contexts, and loaders.

Revocation rules can rely on TTL/re-auth or per-event checks. **Specify and test permission lifetime**, rather than assuming an authenticated WebSocket stays authorized forever.

For federation, test subgraphs directly:

- Without a valid service identity, subgraphs must not return private data.
- Spoofed client `X-Tenant-Id` headers cannot change scope.
- `__resolveReference` on a cross-tenant ID returns null/denied.
- Nested fields owned by another subgraph still enforce their own permissions.
- Caches for different tenants never share privileged projections.
- When the AuthZ dependency is unavailable, fail closed.

Gateway authorization and schema composition **do not replace** protections in data-owning services.

## 51. Property-Based Tests: Changing Query Syntax Must Not Expand Permissions

A testable invariant:

> For the same principal, resource, and action, changing aliases, fragments, operation names, or equivalent traversal paths must never turn a **deny** result into **allow**.

Useful transformations:

- Changing aliases and field order.
- Moving selections into named or inline fragments.
- Using global `node(id)` instead of root `invoice(id)`.
- Reaching the same object via `Customer.invoices` or search relations.
- Adding a public field to the query.
- Combining multiple calls in one operation.

Do not compare JSON byte-for-byte, since aliases change keys. Normalize results to **sets of object IDs, sensitive fields, and side effects**. Cap aliases, depth, and examples so tests do not turn into self-inflicted DoS.

## 52. Structured Audit and Monitoring for GraphQL AuthZ

A denied event might contain:

```json
{
  "event_type": "graphql.authorization_denied",
  "operation": "Query.invoice",
  "reason_code": "RESOURCE_NOT_ACCESSIBLE",
  "request_id": "req-481",
  "principal_id": "u-7",
  "tenant_id": "tenant-42",
  "object_type": "Invoice",
  "outcome": "denied"
}
```

Principles:

- `principal_id` and `tenant_id` come from auth context.
- `operation`/`object_type` come from server-determined schema fields.
- Never log raw JWTs, cookies, GraphQL variables containing PII, or full query documents unnecessarily.
- Track metrics for query depth, complexity, aliases, timeouts, and denial frequency.
- Never let raw input determine severity or event types.
- Protect log viewers/collectors against log injection and enforce retention/RBAC.
- When the policy service is unavailable, emit a failure metric and **never fail open**.

**Structured logs assist investigations**; they do not replace authorization enforcement. Never turn a denied attempt into sensitive data exposure in logs.

## 53. Case Study: Multi-Tenant Invoicing GraphQL Platform

A SaaS serves staff and finance users across multiple businesses.

### Flawed initial design

- HTTP middleware checks only the JWT.
- `Query.invoice` looks up by ID without scoping.
- `node(id)` decodes global IDs and queries the DB without auth.
- `Customer.invoices` returns every invoice for the customer.
- `Invoice.internalNotes` uses the default property resolver.
- `Query.invoices` filters tenant after pagination.
- A singleton DataLoader caches by invoice ID.
- `approveInvoice` checks role but ignores tenant and state.
- Subgraphs trust raw `X-Tenant-Id` as context.
- Tests cover only a finance user reading a valid invoice.

### Fixed design

1. Context/principal built from verified identity and permitted active tenant.
2. Policies for `invoice:read`, `invoice:read_notes`, and `invoice:approve`.
3. Scoped repositories enforce tenant/ACL before sorting, pagination, and counting.
4. Root, node, nested, search, and DataLoader paths share the same policy.
5. Sensitive fields use explicit resolvers or DTO projections.
6. Mutations verify resource, action, and state inside transactions with conditional updates.
7. DataLoaders are created per request; caches are invalidated on state changes.
8. Subscriptions revalidate/revoke per policy.
9. Federation subgraphs verify provenance and enforce permissions.
10. Query complexity, page sizes, aliases, and rate limits pair with SQL parameterization.
11. Tests cover denied mutation side effects, cross-tenant isolation, and multi-path traversal.

```mermaid
flowchart TD
    A[GraphQL document + variables] --> B[Parse + schema + cost limits]
    B --> C[Authenticate principal / tenant]
    C --> D[Resolvers]
    D --> E[Policy: action + object + field]
    E --> F[Scoped service / repository]
    F --> G[DB / cache / subgraphs]
    G --> H[Field-level authorization]
    H --> I[Response]
    E --> J[Safe denial + structured audit]
```

**Outcome:** Every path to an invoice enforces equivalent permissions, whether reached via root, global node, nested field, fragment, alias, cache, or federation.

## 54. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Valid JWT means any resolver can be called." | AuthN does not replace AuthZ per action/object/field. |
| "Admin role can read all tenants." | Cross-tenant admin access requires explicit policy, never implicit default. |
| "Schema validation makes input safe." | SQL/NoSQL injection, permissions, and quotas still remain. |
| "UUID/Base64 IDs prevent IDOR." | IDs only identify; authorization is independent. |
| "Hiding fields in the frontend secures them." | Clients can send custom GraphQL selections. |
| "Access to Customer grants access to all Invoices." | Related/child objects have their own policies. |
| "Hiding introspection is AuthZ." | Hiding the schema does not protect data. |
| "Declaring an `@auth` directive enforces it." | Execution implementation and tests are required. |
| "Persisted queries are already authorized." | Variables can still target unauthorized objects. |
| "Filtering rows after `LIMIT` is safe." | Counts, pagination, and cursors can leak info. |
| "DataLoader affects performance only." | Mis-scoped shared caches leak data cross-tenant. |
| "GraphQL variables parameterize SQL too." | Binding is still required at SQL/NoSQL sinks. |
| "HTTP 200 means the query had no auth errors." | GraphQL results can contain `errors`. |
| "If a mutation returns FORBIDDEN, the DB didn't change." | Verify state, outbox, and side effects in tests. |
| "Authenticating a subscription once lasts forever." | Permissions can be revoked while sockets remain open. |
| "Gateway checks suffice; subgraphs need none." | Data owners must still enforce resource rights. |
| "Depth limits fix IDOR." | Availability controls and AuthZ are independent. |
| "One happy-path test proves security." | Cover denied users, tenants, and all access paths. |

## 55. Resolver Authorization Review Checklist

- [ ] Inventoried all Queries, Mutations, Subscriptions, object field resolvers, default resolvers, and global/reference lookups?
- [ ] Context built server-side from verified authentication, never from user/tenant/role variables?
- [ ] Tenant selection validated against membership; self-declared tenant IDs rejected?
- [ ] Policies defined by action + object + field + relation, not role alone?
- [ ] Fails closed when principal or policy service is missing or indeterminate?
- [ ] `invoice(id)`, `node(id)`, and nested relations all enforce identical permissions?
- [ ] Sensitive fields use dedicated resolvers or DTO projections rather than frontend hiding?
- [ ] Lists scoped before pagination, sorting, counting, and cursor creation?
- [ ] Aggregates, counts, searches, and edges avoid leaking unauthorized existence?
- [ ] Mutations avoid mass assignment; action, resource, and state checked inside transactions?
- [ ] Denied mutations write nothing to the DB, outbox, or external side effects?
- [ ] Optimistic/conditional updates or TOCTOU controls in place?
- [ ] GraphQL variables bound again in SQL/NoSQL; sort/filter mappings allowlisted?
- [ ] DataLoader per-request or cache keys/authorization scopes clearly isolated?
- [ ] Shared caches never leak privileged projections across principals/tenants?
- [ ] Permissions verified across aliases, fragments, interfaces/unions, and multiple root fields?
- [ ] Directives/middleware backed by tested implementations on every required field?
- [ ] Introspection and persisted queries never treated as AuthZ boundaries?
- [ ] Quotas enforced for depth, complexity, aliases, `first`/page size, rate, and concurrency?
- [ ] Subscription filters authorized and permissions revalidated/revoked per policy?
- [ ] Subgraphs authenticate service identity and enforce object-level checks in `__resolveReference`?
- [ ] Services shared with REST/jobs enforce their own permissions rather than trusting every caller is GraphQL?
- [ ] Error responses never expose DB stacks, secrets, or unauthorized tenant/object metadata?
- [ ] Tests inspect `data`/`errors`, not only HTTP status?
- [ ] Test matrix covers principal × tenant × resource × action for both allow and deny?
- [ ] Tests access the same object via root, node, nested, search, fragment, and alias paths?
- [ ] Tests cover pagination/cursors/counts with multi-tenant datasets?
- [ ] Tests cover DataLoader/cache cross-user behavior and cache behavior on mutations?
- [ ] Tests verify denied mutations cause no side effects, and test revocation/concurrency?
- [ ] Tests cover subscriptions, federation, and spoofed internal identity headers?
- [ ] Structured audits use trusted fields without logging JWTs or sensitive variables?
- [ ] Regression suite runs on new fields/resolvers, policy changes, ORM/framework upgrades, or federation config updates?

## 56. Key Takeaways

**Resolver authorization** ensures a GraphQL operation can read or modify **only authorized objects, fields, and relationships**, whether accessed via root queries, global node lookups, nested resolvers, aliases, fragments, mutations, subscriptions, or federated subgraphs.

A trustworthy approach:

1. **Authenticate principal and tenant** inside a server-controlled context.
2. **Enforce policies by action + resource + field**, not login/role alone.
3. **Use scoped services/repositories** to carry permissions across root, nested, list, and DataLoader paths.
4. **Protect sensitive fields** explicitly rather than trusting default resolvers or the frontend.
5. **Tie mutation authorization** to transactions/state so denials cause zero side effects.
6. **Scope subscriptions/caches/federation** with authenticated provenance and permission lifetimes.
7. **Prevent injection at every sink:** GraphQL variables do not replace SQL parameter binding, NoSQL operator control, or input validation.
8. **Test across all paths:** multi-user/multi-tenant, root/node/nested/fragment/alias, paging/counts, denied mutations, and subscriptions.
9. **Bound cost and audit cleanly:** depth/aliases/rate/complexity limits and structured logs without data leaks.

**Core invariant:** **Clients may select fields and pass values within the GraphQL schema, but must never grant themselves read/write permissions, choose tenant scope, access sensitive fields, or borrow downstream service privileges. Every resolver path reaching the same resource must enforce the same policy.**
