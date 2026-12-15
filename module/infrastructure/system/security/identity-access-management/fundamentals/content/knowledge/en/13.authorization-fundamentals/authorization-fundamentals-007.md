# Action and Operation in Authorization

## 1. Why distinguish the two concepts?

A learning platform lets instructors edit course descriptions, while only publishing authorities may make a course public. If both behaviors are protected only by `course.update`, anyone allowed to edit content could accidentally gain permission to publish.

The issue is not whether the API uses `POST` or `PATCH`. It is necessary to identify accurately which business action is being performed, on which resource, and which technical operations can trigger that action.

In this lesson:

- **Action** is an activity meaningful to an authorization decision, such as `course.read`, `course.edit`, or `course.publish`.
- **Operation** is a concrete operation the system receives or executes, such as an API endpoint, mutation, command, or service method.

This distinction serves the lesson's design. Products and standards may use the two words interchangeably or refer to actions as operations. What must stay consistent are the meaning, scope, and check points, rather than forcing every system into identical terminology.

In an IAM platform, actions connect an authenticated identity with resources and RBAC, ABAC, or relationship-based policies. Operations are where the system must enforce those decisions. A valid session, MFA, or successful SSO establishes part of the identity context; they do not automatically permit every action.

After this lesson, learners can:

- Distinguish action, operation, HTTP method, role, and permission.
- Build an action catalog with stable business meaning.
- Map multiple execution paths to the same authorization requirement.
- Handle operations requiring multiple actions or multiple resources.
- Prevent endpoint swaps, payload tampering, or internal call paths from bypassing privileges.
- Record and verify complete operation–action pairs in the system.

## 2. Distinguishing action from related concepts

### 2.1. Concept table

| Concept | Question answered | Example |
|---|---|---|
| Principal/subject | Who is requesting? | User, service, workload, or delegated party. |
| Action | What does it want to do per policy? | `course.publish`. |
| Resource | Which object does that target? | Course with a specific internal ID in a tenant. |
| Context | What additional conditions apply? | Authentication level, time, state, and delegation scope. |
| Operation | What is the specific execution path? | `POST /courses/{id}/publish`. |
| Permission/grant | What right is granted in what scope? | Allow publishing assigned courses in tenant A. |
| Role | Set or mechanism grouping rights by responsibility | Editor, publisher, tenant admin. |

An action name standing alone does not describe the full permission. `course.read` on course A does not implicitly permit reading course B or the entire tenant.

### 2.2. Authorization request model

```text
decision = authorize(principal, action, resource, context)

operation:
    obtain authenticated principal
    determine the actual action to perform
    obtain trustworthy resource and context
    enforce decision before returning data or causing effects
```

In [Cedar Terms & concepts](https://docs.cedarpolicy.com/overview/terminology.html), principal, action, and resource are components of the policy model. [Cedar Schema](https://docs.cedarpolicy.com/schema/json-schema.html) also describes principal, resource, and context types suitable for each action. That is an example of tooling an action catalog; declaring a schema does not replace granting permissions via policies and enforcing them in the application.

### 2.3. Roles should not replace action names

An operation checking only `isAdmin()` obscures what an administrator may do and in which scope. A tenant A administrator is not automatically a tenant B administrator; a content manager does not automatically hold credential-issuing rights.

A role can be an input for deriving action permissions. ABAC or relationships can also restrict by tenant, owner, assignment, resource state, and authentication level. Effective authorization must evaluate these factors together according to the chosen policy.

## 3. Mapping actions and operations

### 3.1. One action can have multiple executing operations

```mermaid
flowchart LR
    A[Web API to publish course] --> D[course.publish]
    B[Mobile API to publish course] --> D
    C[Publish command or job] --> D
    D --> E[Policy on course and corresponding context]
```

If they produce the same publishing behavior, these paths must be evaluated against the corresponding business requirements. Do not let a job skip all checks simply because it is invoked from the backend. A job may use a workload identity and different delegation scope from a user, yet still needs grounds permitting it to perform the action.

| Operation | Illustrative primary action | Resource to check |
|---|---|---|
| `GET /courses/{id}` | `course.read` | Requested course. |
| `PATCH /courses/{id}/content` | `course.edit` | Course and editable content sections. |
| `POST /courses/{id}/publish` | `course.publish` | Course in a state eligible for publishing. |
| Mutation `publishCourse` | `course.publish` | Same course and corresponding context. |
| Command `PublishCourse` | `course.publish` | Resource within the actor's or command's delegated scope. |

Adding a new API path should not alter an action's meaning if behavior and scope stay the same. It should add the corresponding mapping and enforcement point.

### 3.2. One operation may require multiple actions

Suppose an “export training package” operation gathers course content, exam papers, and generates a download file. Under an illustrative policy, it might require:

```text
course.export on the course
AND assessment.read on the exam papers included in the package
```

Having permission to export a course does not guarantee permission to read every linked exam paper. Define the condition combination, resource scope, and response behavior when part of the permissions is missing.

Do not default to OR simply because a list of actions appears in configuration. `allOf` and `anyOf` mean very different things; field names and evaluators must express this clearly.

### 3.3. Actions can exist beyond CRUD

CRUD is a useful starting point, but is often insufficient for business logic:

| Behavior | Why might a separate action be needed? |
|---|---|
| Publish | Makes content accessible to others. |
| Approve | Expresses confirmation authority, potentially distinct from the creator. |
| Export data | Creates copies that can be stored and distributed outside the system. |
| Share | Changes the scope of who can access. |
| Transfer ownership | Changes the relationship used as an authorization basis. |
| Reset MFA | Affects credential control rights. |
| Assign role | Is a permission-management operation, not just editing a user profile. |

Permission to edit a description and permission to assign a role might both flow through an update API, yet carry vastly different impact. Action boundaries must track that meaning.

## 4. HTTP methods and operationId do not determine permissions

### 4.1. GET, POST, PUT, PATCH, and DELETE are protocol semantics

`GET` can return highly sensitive data. `POST` can be a search query rather than a create operation. A `DELETE` endpoint might soft-delete or permanently delete, carrying different permission requirements.

[RFC 9110, Safe Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1) describes safety as request semantics not intended to change state. That property does not mean a resource is public or skips authorization. Similarly, idempotency is not permission to perform an operation.

Do not derive an entire policy from the rule “GET needs read, every POST needs create.” Conventions can be a starting point, but final mappings must reflect actual behavior.

### 4.2. `operationId` is an API description identifier

[OpenAPI 3.1.1](https://spec.openapis.org/oas/v3.1.1.html#operation-object) specifies `operationId` as a case-sensitive unique identifier for an operation in the described API. It is helpful for documentation and client code generation tools.

`operationId=publishCourseV2` does not create or enforce the `course.publish` permission. Conversely, renaming an operation for SDK generation should not force changing permission names granted to customers.

If OpenAPI extensions are used to document actions, tooling or code must enforce that mapping. A documentation field unread at runtime creates no access control.

### 4.3. Java methods are also not a default permission catalog

A `save()` method might save a draft, transition to published state, or change an owner. The same technical name does not clarify the business action.

Do not use reflection to automatically permit every public method starting with `get`, or auto-map class names to roles. Technical conventions must be verified against behavioral meaning, resource, and scope.

## 5. Designing an action catalog

### 5.1. Stable and meaningful naming

One convention can be `<resource-domain>.<verb>`:

```text
course.read
course.edit
course.publish
course.archive
course.export
course.share
```

This is an illustrative convention, not mandatory syntax. Systems may use other separators or namespaces. What matters is that names have clear definitions, are governed, and do not change due to unrelated implementation details.

Avoid names like `button3`, `apiV2Method7`, `adminOperation`, or `doAnything` in a business permission catalog. They are hard to explain during reviews or incident investigations.

### 5.2. Each action needs a contract

| Attribute | Example for `course.publish` |
|---|---|
| Description | Transitions an eligible course version into published state. |
| Resource type | Course or Course version per the data model. |
| Scope | Tenant and set of courses the principal is allowed to manage. |
| Conditions | Valid state, policy, and additional proof if required. |
| Excludes | Assigning roles, changing ownership, exporting exams, or bypassing approval. |
| Execution paths | Listed APIs, commands, batches, and administrative tools. |
| Evidence | Linked policy decision and state-transition result. |

Do not create a new action for every line of code. Split actions when there is a distinct granting rationale, distinct scope, or independently controlled impact.

### 5.3. Action hierarchies and groupings must be explicitly defined

A role may bundle `course.read` and `course.edit`, yet there is no natural rule forcing `edit` to imply `publish` or `delete`. If a system wants one action to subsume another, that relationship must be explicitly defined and verified.

Wildcards such as `course.*` can inadvertently include sensitive actions added in the future. When extending the catalog, identify which grants or groups will gain new rights via wildcards or inheritance.

Do not change an existing action's meaning from “edit content” to “edit all states and permissions” while keeping existing grants intact. Such a change is a privilege expansion, not just a method rename.

## 6. Payloads can alter the actual action

### 6.1. Example of an overly broad update endpoint

```http
PATCH /courses/course-demo
Content-Type: application/json

{
  "title": "New title",
  "status": "PUBLISHED",
  "ownerId": "another-user"
}
```

If the service checks only `course.edit` and binds the whole payload into the entity, it can permit publishing and ownership transfer along a path that never checked those respective permissions.

Choose either to split commands/endpoints by behavior, or analyze requested changes and check all required actions before writing. Both require field restrictions and checking actual state; renaming the URL does not solve mass assignment.

### 6.2. Clients do not choose which action gets checked

Do not accept `action=course.read` from the client and use it to check an operation that is actually publishing. The action must be determined from the execution path and server-analyzed business intent.

If an API accepts a command type, map commands through a known catalog, validate the corresponding payload, and reject unsupported values. Never let free-form action names invoke arbitrary internal methods.

### 6.3. Field-level checks and returned data

Permission to read a course does not implicitly include internal notes, exam banks, or learners' personal data. Data-returning operations must enforce field restrictions appropriate to the action and resource.

On the update side, do not merely omit fields in the UI. The backend must reject or handle per policy any fields the caller is not allowed to edit, even if sent manually via the API.
