# Distinguishing Individual, Collection, and Relationship Resources

When designing an integration API, business requirements often appear as: "View a project", "List open projects", or "Assign an employee to a project as a reviewer". These three requirements relate to the same data domain but do not necessarily share the same resource type:

- **Individual resource:** a specific object with its own identity and state.
- **Collection resource:** a set of objects of the same type or matching certain criteria, which can be browsed, filtered, paginated, and sometimes appended to.
- **Relationship/association resource:** a link between objects treated as an **identifiable and manageable business object**, typically with its own attributes, lifecycle, or rules.

Distinguishing them properly helps design clear URIs, choose appropriate HTTP methods, avoid duplicate data in integrations, and enforce object-level access control. A resource here is a **concept in the API contract**, not mechanically synonymous with a database table or record.

## 1. Three resource types from the API contract perspective

| Question | Individual resource | Collection resource | Relationship resource |
| --- | --- | --- | --- |
| What does it represent? | A specific object | A list/set of objects | An association between at least two objects |
| Example | Project `prj_204` | Projects permitted to view | User `usr_17` participating in project `prj_204` |
| Common URI | `/v1/projects/prj_204` | `/v1/projects` | `/v1/project-memberships/pm_83` |
| Identity | Project ID | Collection path and query parameters | Link ID, or stable composite key |
| Core data | Project name, status, due date | Items, pagination, filters | Project, user, role, join timestamp, status |
| Typical operations | Read, update, delete, or deactivate | List, filter, create new | Create/remove link, change role, look up history |

**Note on the word "individual":** An item retrieved from a collection, such as `GET /projects/prj_204`, is an individual resource. Some APIs also have a **singleton**: a unique resource within a given context, such as `GET /users/usr_17/preferences`. A singleton does not need an additional ID in the path because the pair "user + preferences" uniquely identifies the object. Do not confuse "individual resource" with the convention of using singular nouns in URLs: `/projects/prj_204` is still an individual resource even though `projects` is written in plural form.

### A unified example

Suppose a project management platform needs to integrate with an HR system and a task-tracking tool:

~~~mermaid
flowchart LR
    U["User<br/>usr_17"] --> M["Membership relationship<br/>pm_83"]
    M --> P["Project<br/>prj_204"]
    M --- A["Role: reviewer<br/>Joined date<br/>Status: active"]
    PS["Projects collection<br/>/projects"] --> P
    MS["Memberships collection<br/>/project-memberships"] --> M
~~~

A project exists even before it has members. A user exists even without belonging to any project. A **membership relationship** exists only when a user is assigned to a project; this relationship can change roles, be suspended, or end without altering the identity of the user or the project.

## 2. Individual resource: an object with identity

An individual resource answers the question: **"Which object is this?"** Its address should continue to identify the same object as its attributes change.

~~~http
GET /v1/projects/prj_204 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "project-7"

{
  "id": "prj_204",
  "name": "Southern Warehouse Integration",
  "status": "active",
  "ownerUserId": "usr_17",
  "links": {
    "self": "/v1/projects/prj_204",
    "memberships": "/v1/project-memberships?projectId=prj_204"
  }
}
~~~

In this response:

- `prj_204` identifies the project; `name`, `status`, and `ownerUserId` describe it.
- `links.self` gives the canonical URI of the project, useful when multiple systems need to store references.
- `ETag` is representation version metadata that can support conditional updates, not the project ID.
- The relationship to the owner is represented by `ownerUserId`. That **does not automatically** require the API to create a separate relationship resource for ownership.

Typical operations on an individual resource are `GET` to retrieve the representation, `PUT` to replace the representation per contract, `PATCH` for partial updates, and `DELETE` when the API allows deleting or removing the object. Not every individual resource supports all methods: a read-only resource or one with a strictly managed lifecycle may reject certain operations.

When an object is not found or the caller lacks permission to view it, the API returns an error code according to its published policy (for example `404 Not Found` or `403 Forbidden` depending on the situation). Knowing a project's ID does not mean being permitted to view that project.

### The singleton case

For example, `/v1/users/usr_17/preferences` represents the single preference set of user `usr_17`:

~~~http
GET /v1/users/usr_17/preferences HTTP/1.1
Accept: application/json
~~~

~~~json
{
  "language": "vi",
  "timeZone": "Asia/Ho_Chi_Minh"
}
~~~

This is **one** resource rather than a "list of preferences"; the parent path already establishes the unique context. Only design a singleton when the rule "each parent has exactly one object of this type" is genuinely stable.

## 3. Collection resource: a list with query rules

A collection answers the question: **"Which objects match the criteria?"** For example, `GET /v1/projects` returns existing projects the caller is allowed to access; `GET /v1/projects?status=active` is a filtered view of the same set of objects.

~~~http
GET /v1/projects?status=active&limit=2 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": [
    {
      "id": "prj_204",
      "name": "Southern Warehouse Integration",
      "status": "active",
      "links": { "self": "/v1/projects/prj_204" }
    },
    {
      "id": "prj_205",
      "name": "Shipment Synchronization",
      "status": "active",
      "links": { "self": "/v1/projects/prj_205" }
    }
  ],
  "page": {
    "limit": 2,
    "nextCursor": "opaque-cursor-example"
  }
}
~~~

A collection resource needs a clear contract regarding:

1. **Scope:** data across the whole organization, tenant, current user, or a specific project?
2. **Filters and ordering:** which values are valid for `status`, is the default sort order stable, is time-range filtering supported?
3. **Pagination:** `limit`, `cursor`, or `offset`; how the next page is returned; page size limits.
4. **Permissions and performance:** every item in the list must satisfy the caller's permissions; queries must be bounded to avoid returning unbounded datasets.
5. **Consistency while data changes:** while traversing multiple pages, items may be created or updated; the API must specify an appropriate pagination approach, potentially using cursors or snapshots where needed.

In the example above, `nextCursor` is merely an illustrative token: the client uses the server-issued value when requesting the next page without inferring the token's structure. **A collection URI does not replace item URIs.** Each item needs an ID or `links.self` so the caller can open it directly, update it, or store a long-term reference.

### Creating an item via a collection

Typically, `POST` is sent to the collection URI to request that the server create a new item:

~~~http
POST /v1/projects HTTP/1.1
Content-Type: application/json

{
  "name": "Standardize Partner Data"
}
~~~

~~~http
HTTP/1.1 201 Created
Location: /v1/projects/prj_206
Content-Type: application/json

{
  "id": "prj_206",
  "name": "Standardize Partner Data",
  "status": "draft"
}
~~~

`201 Created` and `Location` tell the caller where the new object lives. However, **not every collection allows creation**: `/reports` may be read-only, or a collection may be computed from other data. Permitted behavior must be documented in the API contract.

When integrations perform retries, deduplication handling must be clearly specified (for example an idempotency key or a unique request ID from the source). The identity of the **creation request** and the identity of the **created item** are two distinct concepts.

## 4. Relationship resource: when an association becomes an object

A relationship in a data model may be merely a reference attribute, a list of IDs, or an object with an independent lifecycle. Only the last case clearly requires a **relationship resource**.

For the business case "user participates in a project", one might initially store `projectId` and `userId`. However, if each participation also has `role`, `joinedAt`, `status`, an effective period, and an approver, then the relationship carries its own business meaning.

~~~json
{
  "id": "pm_83",
  "projectId": "prj_204",
  "userId": "usr_17",
  "role": "reviewer",
  "status": "active",
  "joinedAt": "2026-11-25T09:00:00Z",
  "links": {
    "self": "/v1/project-memberships/pm_83",
    "project": "/v1/projects/prj_204",
    "user": "/v1/users/usr_17"
  }
}
~~~

Here, **membership has its own identity** `pm_83`. Changing the role from `reviewer` to `editor` does not create a new user or project. Ending the membership also does not delete the two objects at either end of the relationship.

### Adding and managing relationships over HTTP

~~~http
POST /v1/project-memberships HTTP/1.1
Content-Type: application/json

{
  "projectId": "prj_204",
  "userId": "usr_17",
  "role": "reviewer"
}
~~~

~~~http
HTTP/1.1 201 Created
Location: /v1/project-memberships/pm_83
Content-Type: application/json

{
  "id": "pm_83",
  "projectId": "prj_204",
  "userId": "usr_17",
  "role": "reviewer",
  "status": "active"
}
~~~

This approach lets integrating systems retrieve and update the membership directly using the canonical URI:

~~~http
PATCH /v1/project-memberships/pm_83 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "membership-3"

{ "role": "editor" }
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "membership-4"

{
  "id": "pm_83",
  "projectId": "prj_204",
  "userId": "usr_17",
  "role": "editor",
  "status": "active"
}
~~~

`If-Match` here is a conditional update mechanism when the server supports ETags, preventing overwriting changes from another system. If the version is stale, the server can return `412 Precondition Failed`. This sample response illustrates one specific contract; not every API uses ETag or JSON Merge Patch.

During design, the **uniqueness rules of the relationship** must be decided:

- If a person can have at most **one active membership** in a project, the server must check the (`projectId`, `userId`) pair within the appropriate scope and status.
- If a person can participate across multiple separate stints, this ID pair **is not enough to distinguish all history**. A separate `membershipId` per stint or an identifier rule with an effective period can be used.
- When an integrating party resends a request to create an already-existing membership, the contract must specify the response. It can return `409 Conflict` when duplicate relationships are forbidden or support a defined idempotency mechanism; do not assume `POST` is idempotent.

When revoking participation, `DELETE /v1/project-memberships/pm_83` can return `204 No Content` if the API allows direct link deletion. If history must be kept for auditing, transitioning `status` to `inactive` with an end timestamp may be more appropriate; soft/hard delete rules must be published so systems understand correctly.

## 5. Does a relationship always need its own resource?

No. Distinguish three common representations:

| Situation | Representation | When appropriate |
| --- | --- | --- |
| Project has one owner | `ownerUserId` in project and/or link to `/users/{id}` | Only a simple reference is needed, with no separate ownership lifecycle |
| Want to view users in a project | `GET /projects/{id}/members` | This is a **collection selected by relationship**, not automatically a relationship resource |
| A participation has role, history, status | `/project-memberships/{membershipId}` | Each association needs to be managed as a business object |
| Order contains line items meaningful only within the order | `/orders/{orderId}/items/{itemId}` | Child resource dependent on parent context; not necessarily an association between two independent entities |

The difference between `GET /projects/prj_204/members` and `GET /project-memberships?projectId=prj_204` is important:

- **`/members`** may return a list of **users** who are members of the project, where each item has the canonical URI `/users/{userId}`.
- **`/project-memberships`** returns **participations** with `role`, `joinedAt`, and `status`; each item has the canonical URI `/project-memberships/{membershipId}`.

Both collections may be backed by related data, yet their items are **two different object types**. If the API returns a list of users via `/members`, the documentation must clarify where roles and membership attributes (if any) are obtained, avoiding consumers misinterpreting user data as relationship data.

### One-to-one, one-to-many, and many-to-many relationships

~~~mermaid
flowchart TD
    A["One-to-one<br/>User → Preferences"] --> A1["Singleton under user<br/>/users/{id}/preferences"]
    B["One-to-many<br/>Order → Order item"] --> B1["Sub-collection under order<br/>/orders/{id}/items"]
    C["Many-to-many<br/>User ↔ Project"] --> C1["Relationship with role/lifecycle<br/>/project-memberships/{id}"]
~~~

The diagram is a **guide**, not a formula for turning every foreign key into a URI. A one-to-many relationship can also use a top-level resource if the child object has an independent identity and lifecycle. A simple many-to-many relationship merely for "liking/bookmarking" can be represented by an endpoint that sets/removes the association if the contract does not need to store a separate relationship object.

## 6. Choosing canonical paths, convenience paths, and relationship keys

A resource sometimes appears across multiple navigation paths. For example, a membership belonging to project `prj_204` and user `usr_17`:

~~~text
/v1/project-memberships/pm_83
/v1/projects/prj_204/memberships
/v1/users/usr_17/memberships
~~~

These three URIs do not serve the same function: the first identifies **a specific membership**; the latter two may be **collections of memberships filtered by one end of the relationship**. If the system supports all three, each membership returned in a list should publish the same canonical `links.self` so clients do not have to decide identity on their own.

There are two ways to identify a relationship to consider:

**A. Independent server-issued ID**

~~~text
GET /v1/project-memberships/pm_83
~~~

Suitable when the relationship has history, changes endpoints according to business rules, or needs to distinguish multiple participation stints for the same project-user pair. The client only needs to store `membershipId`.

**B. Composite key from both ends of the relationship**

~~~text
PUT /v1/projects/prj_204/members/usr_17
~~~

In a different contract, the URI above can represent the state "user `usr_17` is currently a member of project `prj_204`". This is a convenient option if the (`projectId`, `userId`) pair is **always unique**, the association does not have multiple concurrent versions, and the API clearly specifies the semantics of `PUT` and `DELETE`. It cannot be used to individually identify two historical participation stints of the same person.

If both approach A and B are applied, it must be clearly defined whether they point to the same entity or serve two different models. Having two URIs for the same object without publishing a canonical URI can cause duplicate synchronization, hard-to-control caching, and inconsistent references.

A practical rule: **URI depth should reflect identity scope and lifecycle**, not copy every relationship in the database. An overly deep path like `/organizations/{orgId}/departments/{deptId}/users/{userId}/projects/{projectId}/memberships/{membershipId}` easily becomes outdated when a user switches departments; `/project-memberships/{membershipId}` with linking fields is more durable if the membership has a global ID.

## 7. Contract errors and integration scenarios to handle

Designing all three resource types does not stop at URIs; clients need to know how the API handles missing data, desynchronization, authorization, and state changes.

| Situation | Common contract handling |
| --- | --- |
| `GET` a non-existent resource | `404 Not Found`; may include a stable machine-readable JSON error code |
| `GET` a collection with no items | `200 OK` with `data: []` and appropriate pagination metadata; do not default to `404` |
| Creating a membership for an invalid project/user | `404` or reference validation error code per published policy |
| Creating a membership violating uniqueness rules | `409 Conflict` or a clearly defined idempotent behavior |
| Invalid role | `400 Bad Request` or `422 Unprocessable Content` depending on contract convention |
| Updating when ETag has changed | `412 Precondition Failed` if the API supports and requires `If-Match` |
| Caller knows ID but lacks permission | `403 Forbidden` or `404 Not Found` per anti-disclosure policy |
| Deleting a project that still has memberships | Clear rule on blocking deletion, unlinking, preserving history, or asynchronous handling |

In particular, in multi-tenant systems, the server must check permissions on **both ends of the relationship and on the relationship itself**. A user cannot be allowed to create a `project-membership` simply because they know `projectId` and `userId`; the server must verify the project is within the permitted scope, the user is valid, and the caller is authorized to assign that role. Hard-to-guess IDs do not replace authorization.

With multi-system integration, rules on **data ownership** and **consistency** are also needed. If HR is the source managing employee status while the project system owns project roles, the API must distinguish who can edit each attribute. When someone leaves the company, the contract must determine whether memberships stop automatically, transition state, or wait for event synchronization; consumers should not be left to infer this from `GET /users/{id}` returning `inactive`.

When evolving an API, adding optional fields to a membership or adding filters to a collection is usually easier to keep compatible than changing IDs, moving individual URIs to new URIs, or changing the meaning of a list from "users" to "memberships". Breaking changes require a versioning strategy, client migration, and a deprecation window for old URIs.

## 8. Quick decision workflow when designing APIs

When encountering a new requirement, follow this sequence:

1. **Ask the access question:** does the client want to retrieve **one object**, **a list**, or **act on an association between objects**?
2. **Check identity:** does the object have its own ID; what type of elements does the collection contain; does the association need an ID or a composite key?
3. **Check lifecycle:** are changes to role, effective period, or relationship status independent of the two endpoint objects?
4. **Choose URIs:** define canonical URIs for each object; only create nested paths when parent context is genuinely required.
5. **Choose HTTP methods:** `GET` for reading; `POST` on collections for creation where appropriate; `PUT`/`PATCH`/`DELETE` per conditional operation contract.
6. **Define responses and errors:** individual item, empty list, pagination, duplicate relationships, conflicts, and access permissions.
7. **Verify with integrators:** can ERP, HR, or other applications store the ID and retrieve the exact object after names, statuses, or departments change?

### Three practice scenarios

**Scenario A:** "Retrieve the list of active projects for department K." Which resource should be returned?

Hint: a **filtered collection**, such as `GET /v1/projects?departmentId=dep_k&status=active`. Each result still has its individual project ID/URI. The department does not necessarily have to be nested into the canonical URI of each project.

**Scenario B:** "An employee is assigned as a tester in a project, and next week is changed to reviewer; we need to know who assigned them and when." How should this be represented?

Hint: use a **relationship resource** `project-membership` or `project-assignment` with an ID, role, timestamps, and actor information if this is business data that needs to be queried. Do not create a new project or employee when changing roles.

**Scenario C:** "An order has three product line items; the second line can only be edited in the context of the order." Should `/order-item-links/{id}` be created?

Hint: usually **no**. This is a sub-resource or embedded element of the order, such as `/orders/{orderId}/items/{itemId}`. Only model an independent relationship if the link itself has an identity and lifecycle that other systems need to manage.

## Summary

An individual resource answers **"what is this specific object?"**; a collection resource answers **"which objects belong to the query scope?"**; a relationship resource answers **"which association between objects needs to be managed as a business object?"**. When these three questions are distinguished right from business analysis, URIs, data representations, HTTP methods, error codes, and security mechanisms become much more consistent, enabling the API to fulfill its role as a stable communication contract between systems.
