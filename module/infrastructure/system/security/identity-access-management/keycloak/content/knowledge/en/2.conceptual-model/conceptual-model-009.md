# Resource, Scope, Permission, and Policy in Authorization Services

## 1. From user roles to resource decisions

A role like `editor` indicates a user's responsibility, yet does not fully express "which document can be edited, via which operation, and under what conditions." A user belonging to tenant A may be an editor and still must not edit documents belonging to tenant B.

Keycloak Authorization Services provides a model for managing resources, action scopes, policies, and permissions to build fine-grained access control. This model must be combined with enforcement points in applications or services; creating configuration in Keycloak does not make an API protected by itself. The administration, decision, and enforcement architecture is described in the [Authorization Services Guide](https://www.keycloak.org/docs/latest/authorization_services/index.html).

This lesson uses a hypothetical document management system with read, edit, and approve operations. The names below are design examples, not built-in configurations.

## 2. Four core concepts

| Concept | Question | Example |
|---|---|---|
| Resource | What is being protected? | Document `document-42` |
| Scope | Which operation or access aspect on the resource? | `read`, `edit`, `approve` |
| Policy | Which conditions must be satisfied? | Caller holds approval responsibility per policy |
| Permission | Which conditions are bound to a specific resource or scope? | The resource's `approve` scope applies the selected policies |

Conceptual relationship:

```text
Policy: reusable condition
       ↓ attached to
Permission: binds conditions to the protected target
       ↓ applies to
Resource or Resource + Scope
```

A policy expresses conditions. A permission connects those conditions to what needs protection. Do not use these two terms interchangeably in design documents.

## 3. Resource: model of the protected entity

A resource is an object in the authorization model. It can represent a concrete business object, an object type, or a scope defined by the design.

Learning example:

```text
Resource name: document-42
Business identifier: 42
Type: document
Associated scopes: read, edit, approve
Business tenant: tenant-a
```

These lines describe requirements, not a JSON schema for direct use with Keycloak APIs. During implementation, decide which data belongs in Authorization Services resources and which data remains in the business database.

### A resource is not synonymous with a URL

An application might expose paths such as:

```text
GET   /documents/42
PATCH /documents/42
POST  /documents/42/approval
```

All three relate to document 42 yet require different permissions. Conversely, one business operation might go through multiple endpoints. You need an explicit mapping between HTTP requests, resources, and scopes; endpoint paths do not create that mapping automatically.

### Specific resources or by type?

If you create a resource for each individual document, you may need lifecycle synchronization when documents are created, deleted, or change owners. If you model only by document type, per-record conditions still require an appropriate data source and evaluation method.

The two approaches carry different costs. Before modeling millions of records, evaluate permission needs, churn rate, update mechanics, and performance. Do not infer that every database row must have its own resource in Keycloak.

## 4. Scope: expressing the intended action

In the document example:

| Scope | Business meaning |
|---|---|
| `read` | View permitted content |
| `edit` | Modify content when in an editable state |
| `approve` | Approve according to the workflow |

A scope should have clear enough meaning for the application to enforce. An overly broad name like `access` may fail to distinguish reading data from modifying data. However, splitting scopes down to a granularity beyond administrative capacity also makes policies hard to govern.

### Three uses of the word scope to distinguish

- **Authorization scope:** a protected operation or aspect in the Authorization Services model.
- **OAuth scope:** a protocol value representing requested or granted access under defined mechanics.
- **Keycloak client scope:** a configuration object sharing mappings and related settings for clients.

They can relate within one integration, yet they are not the same object. Naming a client scope `edit` does not create a permission to edit documents. Sending `scope=edit` in an arbitrary request also does not prove the system evaluated `edit` permission on `document-42`.

Clearly document at which step a scope is requested, evaluated, included in results, and checked at the API.

## 5. Policy: decision conditions

A policy expresses a condition reusable across multiple permissions. Learning example:

```text
Policy A: subject belongs to an authorized editorial group
Policy B: subject holds approval responsibility
Policy C: context satisfies defined eligibility conditions
```

Whether a condition can be expressed using built-in policy types or requires another mechanism must be verified against the version and data model. Do not treat every natural-language business sentence as a built-in policy available simply by typing its name in the UI.

For example, "caller and document belong to the same tenant" requires at least:

1. A trustworthy tenant for the caller.
2. The actual tenant of the document.
3. Rules for handling missing or conflicting values.
4. A mechanism to feed the data into the decision from a controlled source.

Do not take a caller-supplied header like `X-Tenant: tenant-a` and assume it is authenticated truth. Contextual data can directly influence authorization and therefore requires clear trust boundaries.

Centralized policies also do not make data always fresh. If decisions rely on already-issued or cached information, determine acceptable staleness when roles, tenants, or document state change.

## 6. Permission: binding conditions to protected targets

Authorization Services distinguishes resource-based permissions and scope-based permissions. The first protects resources; the second expresses finer granularity by scope and can be restricted to selected resources. [Source: Authorization Services Guide](https://www.keycloak.org/docs/latest/authorization_services/index.html).

Illustrative example:

| Permission | Protected target | Intended condition |
|---|---|---|
| `document-read-permission` | Document and `read` scope per model | Subject is permitted to read within the right scope |
| `document-edit-permission` | Document and `edit` scope | Subject is permitted to edit and data meets conditions |
| `document-approve-permission` | Document and `approve` scope | Subject is permitted to approve and meets workflow rules |

Permission names help administrators understand configurations. Actual authorization depends on the selected resources, scopes, and policies; a name containing "approve" does not by itself tell you which operation is protected.

In particular, verify whether a permission selects the right resource or applies more broadly than intended. A configuration binding only a scope can have a different reach than one selecting both a resource and a scope. Do not rely on identical scope names across business domains to assume they share the same policy.

## 7. Combining multiple policies and decision strategies

When a permission attaches multiple policies, explicitly state how outcomes are combined. Keycloak documentation describes three strategies when evaluating associated policies:

- **Unanimous:** requires all policies to return a positive outcome.
- **Affirmative:** at least one positive outcome can suffice.
- **Consensus:** positive outcomes must outnumber negative ones; ties deny access.

Beyond this level, resource server configuration can also combine outcomes from multiple permissions. Inspect the exact layer you are editing. Details are in the [Authorization Services Guide](https://www.keycloak.org/docs/latest/authorization_services/index.html).

Hypothetical example considering a single permission with two policies:

```text
A = holds editorial responsibility
B = satisfies tenant condition
```

| A | B | Desired A AND B | A OR B |
|---|---|---|---|
| Permit | Permit | Permit | Permit |
| Permit | Deny | Deny | Permit |
| Deny | Permit | Deny | Permit |
| Deny | Deny | Deny | Deny |

If the business rule requires A **and** B, yet the combination strategy only requires a single permit, a user with the right role in the wrong tenant could still be granted access at that layer. A single test case of "right role and right tenant succeeds" will not catch this flaw; you need the denial rows as well.

Do not assume a policy returning deny always wins under every strategy. Analyze the full structure: policies, permissions, and final outcome combination.

## 8. Administration, decision, and enforcement are three responsibilities

```mermaid
flowchart LR
    ADM[Administrator] --> PAP[Manage resources scopes policies permissions]
    PAP --> PDP[Evaluate permission requests]
    C[Client or caller] --> PEP[Protection point at API or access layer]
    PEP -->|Identity and permissions to check| PDP
    PDP -->|Decision or permission data| PEP
    PEP -->|Only when permitted| R[Business resource]
```

This diagram is a general authorization architecture:

- **PAP:** where policy configuration is administered.
- **PDP:** where decisions are made based on requests and applicable data.
- **PEP:** where allowing or denying access to the resource is enforced.

Keycloak can provide centralized administration and decision-making; integration at the PEP must fit the deployment platform. The [Authorization Services architecture documentation](https://github.com/keycloak/keycloak/blob/main/docs/documentation/authorization_services/topics/auth-services-architecture.adoc) explains this separation.

Designs can query permissions directly or use tokens carrying granted permission information. In Authorization Services, a token carrying permissions is called an RPT. Understand evaluation timing, lifetime, and verification mechanisms for the specific integration; do not assume every ordinary login access token already contains decisions for every resource.

## 9. Enforcement modes and access paths must be verified

Resource server configurations include enforcement modes for handling authorization requests. For example, permissive or disabled modes can produce outcomes different from default-deny expectations. Read the mode's meaning for your exact version before deploying.

A newly initialized configuration may also include sample resources, permissions, or policies. Check the scope of those configurations in a test environment to avoid leaving a broad rule that grants access beyond the business permissions you just created.

More importantly, even if Keycloak evaluates decisions correctly, an API path that bypasses the PEP can still remain accessible. For example, a gateway enforces policy while the backend exposes an uncontrolled direct access path. Network boundaries, token verification, and permission checks at appropriate locations must ensure there are no bypass paths.

## 10. Mapping a document read request

For a `GET /documents/42` request, a conceptual processing flow might be:

```text
1. Verify identity and token intended for the API.
2. Look up document 42 using a normalized identifier.
3. Determine the corresponding resource and read scope.
4. Retrieve contextual data from trusted sources.
5. Evaluate or inspect permission data per the chosen integration pattern.
6. Return only permitted fields if authorization requirements are satisfied.
```

Illustrative, language-agnostic pseudocode:

```text
readDocument(request):
    identity = validateAccessToken(request)
    document = loadDocument(request.documentId)
    permission = checkPermission(
        identity,
        resourceFor(document),
        "read",
        trustedContextFor(document)
    )
    requireGranted(permission)
    return allowedDocumentView(document, identity)
```

This is not a Keycloak API call to copy verbatim. Its goal is to highlight where the application ties a real request to the authorization model and where it must stop if permission is not granted.

Permission checks and data mutations must also account for consistency. If document state changes after the decision but before the update, the application needs appropriate business handling; centralized policies do not eliminate data races on their own.

## 11. Testing with a permission matrix

A test dataset for a document belonging to tenant A:

| Subject | Role | Tenant | Operation | Expected outcome in example |
|---|---|---|---|---|
| Reader A | Reader | A | `read` | Permit |
| Reader A | Reader | A | `edit` | Deny |
| Editor A | Editor | A | `edit` | Permit if state allows editing |
| Editor B | Editor | B | `edit` | Deny |
| Approver A | Approver | A | `approve` | Per defined approval workflow |
| Subject missing tenant info | Any | Missing | `read` | Per designed deny rule |

The Authorization Services Evaluate tool helps simulate decisions with preselected identities and contexts. However, you still need testing on the real API path to verify that resource/scope mappings, tokens, contextual data, and the PEP all work together properly.

Additional test cases should cover non-existent resources, undeclared scopes, tokens with the wrong audience, service accounts, policy changes, and temporary unavailability of the decision component. Failure behavior must be defined upfront to avoid accidentally turning an authorization-service error into access granted.

## 12. Signs of a clear model

An evaluable design should answer:

- What objects do resources represent, and who manages their lifecycle?
- What operations do scopes express, and which requests map to them?
- Where do policies obtain information, is it trustworthy, and is it fresh enough?
- What targets do permissions protect, and which strategy do they use?
- Where does the PEP sit, and are there any bypass paths?
- When permissions change, how long can old decisions or tokens still be used?

When these questions are answered through concrete configuration and test cases, the four concepts—resource, scope, permission, and policy—become an operable access-control model rather than mere items in an admin UI.
