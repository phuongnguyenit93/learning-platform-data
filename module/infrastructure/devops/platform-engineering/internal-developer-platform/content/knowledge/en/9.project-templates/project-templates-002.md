# Defining Parameters, Schemas, and Naming Rules for New Projects

## 1. Why Does a Template Need a Strict Input Contract?

In an **Internal Developer Platform (IDP)**, developers create services via a developer portal, service catalog, or self-service API. A template may create a repository, application files, pipelines, catalog metadata, and resource provisioning requests. A single malformed input field does not merely break generated files—it can create duplicate resources, assign the service to the wrong owning group, grant wrong permissions, or fail during deployment.

Therefore, every **project template** must publish a testable, versioned **parameter contract**. The contract specifies what users can input, which values are required, which values the platform computes, which values are constrained by policy, and how the system responds when a request is invalid.

For example, when the Checkout team wants to create the `orders-api` service, the UI may only need to ask for the service name, display name, owning team, workload kind, and deployment target. The platform automatically determines the repository organization, development namespace, CI permissions, and certain operational settings. All steps must use the same canonical identifier so the repository, catalog, and workload match.

This lesson focuses on **defining parameters, schemas, naming rules, and validation**. These form the foundational layer of the golden path: making the "Create project" action easy for developers to understand while remaining consistent enough for safe platform automation.

### Expected Outcomes

After this lesson, you will be able to:

- Categorize user-provided parameters, derived values, and policy-determined values.
- Design a JSON Schema for new projects, including enums, length limits, conditional dependencies, and error messages.
- Establish distinct naming rules for services, repositories, catalogs, containers, namespaces, and packages.
- Organize multi-layered validation: schema, reference data, authorization, policy, and uniqueness checks.
- Handle name collisions under concurrent requests or retries, and version parameter contracts.

## 2. Categorizing Parameters Before Writing the Schema

Do not force users to fill in every attribute required by the backend. A good template separates value sources because each category has different verification methods and responsibilities.

| Value Category | Examples | Authoritative Source | Verification Method |
| --- | --- | --- | --- |
| User-entered | `serviceName`, `displayName`, short description | Project creator | Data type, length, format, reserved names |
| User-selected | `ownerTeam`, `workloadKind`, `deploymentTarget` | Catalog or platform-supported lists | Allowed set membership, existing reference, usage permission |
| Platform-derived | `repositorySlug`, `catalogRef`, `packageName` | Published mapping rules | Collision-free, valid for target system |
| Policy-determined | `repositoryOrganization`, quota, `namespace`, CI role | Identity, policies, infra configuration | Permissions, environment, data classification, limits |
| Post-provisioning output | `repositoryUrl`, `pipelineUrl`, `resourceId` | Actual provider API responses | Resource exists, ID matches request |
| Runtime secrets | Tokens, passwords, keys | Secret manager or workload identity | Excluded from public schemas, generated files, and logs |

**Principle:** expose to developers only the decisions they need to understand and are authorized to change. When `namespace` is governed by team policy, never let users freely type an arbitrary namespace and treat it as trusted input.

### Separating Machine Identifiers from Display Names

`serviceName` is the **stable technical identifier**, such as `orders-api`. It can serve as a lookup key, repository name, and part of resource names. `displayName` is the **human-readable label**, such as `Orders API – Order Management`; display names can support diacritics, spaces, and later edits.

Never generate DNS or Kubernetes names from `displayName` by automatically stripping accents, replacing spaces, or truncating strings: two distinct display names can collapse into the same slug. If the portal offers a button to suggest a slug from the display name, display the suggested value for explicit user confirmation.

### Minimal Contract for an HTTP Service

| Field | Required? | Example | Notes |
| --- | --- | --- | --- |
| `serviceName` | Yes | `orders-api` | Technical ID, 3–40 ASCII characters, lowercase letters, digits, and `-` |
| `displayName` | Yes | `Orders API` | Human-readable name, length-bounded |
| `description` | No | `Order processing API` | Catalog/README info, not command syntax |
| `ownerTeam` | Yes | `group:default/team-checkout` | Selected from catalog; backend verifies permission |
| `workloadKind` | Yes | `http-service` | Selected from project kinds supported by the template |
| `visibility` | Yes | `private` | May be restricted by policy based on data sensitivity |
| `dataClassification` | Yes | `internal` | Governs data protection and logging |
| `deploymentTarget` | Yes | `kubernetes` | `none` or a supported target |
| `region` | Conditional | `ap-southeast-1` | Required only when the deployment target uses regions |

Field names must be consistent across the API, form, and documentation. Avoid calling the same concept `name`, `repo`, and `projectId` in different steps. If an entity requires multiple distinct names, define each name's meaning and mapping rules explicitly.

## 3. Designing the Schema as the Source of Truth

A **schema** is a machine-readable specification of data types, required fields, formats, accepted values, and cross-field relationships. Schemas drive form rendering, client validation, API documentation generation, and automated testing. However, a schema is only one layer; it does not prove that a user has permission to create a project for a team or that a project name is still available.

The following example uses **JSON Schema Draft 2020-12** as an illustrative specification for `parameters`. Adjust it to match the JSON Schema version your UI/backend frameworks actually support. This schema is independent of Backstage Scaffolder's custom syntax or any specific portal product.

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://idp.example/schemas/project-request.v1.json",
  "title": "Create HTTP service",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "serviceName",
    "displayName",
    "ownerTeam",
    "workloadKind",
    "visibility",
    "dataClassification",
    "deploymentTarget"
  ],
  "properties": {
    "serviceName": {
      "type": "string",
      "title": "Technical service name",
      "description": "3–40 characters, lowercase ASCII letters, digits, and hyphens; must start with a letter.",
      "minLength": 3,
      "maxLength": 40,
      "pattern": "^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$",
      "examples": ["orders-api"]
    },
    "displayName": {
      "type": "string",
      "title": "Display name",
      "minLength": 3,
      "maxLength": 100
    },
    "description": {
      "type": "string",
      "maxLength": 500
    },
    "ownerTeam": {
      "type": "string",
      "minLength": 1,
      "description": "Entity ref selected from the service catalog"
    },
    "workloadKind": {
      "type": "string",
      "enum": ["http-service", "background-worker"]
    },
    "visibility": {
      "type": "string",
      "enum": ["private", "internal"],
      "default": "private"
    },
    "dataClassification": {
      "type": "string",
      "enum": ["public", "internal", "confidential"],
      "default": "internal"
    },
    "deploymentTarget": {
      "type": "string",
      "enum": ["none", "kubernetes"],
      "default": "none"
    },
    "region": {
      "type": "string",
      "enum": ["ap-southeast-1", "ap-southeast-2"]
    }
  },
  "if": {
    "properties": {
      "deploymentTarget": { "const": "kubernetes" }
    },
    "required": ["deploymentTarget"]
  },
  "then": {
    "required": ["region"]
  },
  "else": {
    "not": { "required": ["region"] }
  }
}
~~~

Explanation of key decisions:

- `type` prevents numbers, arrays, or objects from being misinterpreted as a service name.
- `required` mandates core selections; `default` is a hint for tooling and **does not guarantee the validator auto-populates missing fields**.
- `minLength`, `maxLength`, and `pattern` validate format. The backend must match **the entire value**, rejecting leading or trailing extra characters.
- `enum` restricts public choices. The backend must still validate against the team's and environment's actual policies.
- `additionalProperties: false` catches typos and out-of-contract fields instead of silently ignoring extra inputs.
- `if/then/else` requires `region` when deploying to Kubernetes and forbids `region` when not deploying.
- `$id` identifies the contract version so tooling and logs can reference it accurately.

The values `ap-southeast-1` and `ap-southeast-2` are illustrative examples. In a real product, the list of valid regions must come from organization-supported resources paired with team permissions. Never assume every team is authorized to deploy to every region.

### The Schema Must Be Enforced End-to-End

~~~mermaid
flowchart TD
    A[Versioned template and schema] --> B[Portal renders form]
    A --> C[Self-service API loads schema]
    B --> D[User submits request]
    D --> C
    C --> E[Type & format validation]
    E --> F[Catalog & authorization]
    F --> G[Policy & name uniqueness]
    G --> H[Resolve resource names]
    H --> I[Create repository / catalog / workload]
~~~

Form validation improves UX but is never the final line of defense. Every direct API call, queue retry, or stale request must be re-validated by the backend against the active contract and policies.

## 4. Naming Rules: Choose a Canonical Identifier and Keep Boundaries Clear

Each target system has different naming rules. Git hosts, service catalogs, container registries, DNS, Kubernetes, package managers, and databases each enforce their own constraints. Trying to take one "free-form" name and push it unchanged into every system causes failures and collisions.

For an HTTP service template, choose `serviceName` as the **canonical slug** and enforce a strict subset compatible with all major targets:

1. Accept only ASCII characters `a–z`, `0–9`, and hyphens `-`.
2. Start with a lowercase letter; end with a letter or digit.
3. No spaces, underscores, dots, `/`, `\\`, non-ASCII diacritics, or control characters.
4. No consecutive hyphens; length from 3 to 40 characters.
5. Disallow organization-configured reserved words such as `admin`, `default`, `platform`, `kube-system`.
6. Check uniqueness within a **well-defined scope**, such as an organization managing repositories and a catalog namespace.
7. Once created, treat the identifier as immutable; renaming the technical ID requires a dedicated migration workflow.

Illustrative regex:

~~~regex
^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$
~~~

This regex describes the slug shape. `minLength`/`maxLength` enforce bounds; reserved-word checks and uniqueness must run additionally on the server. When using regex engines where `$` matches before a trailing newline, verify that the matched length equals the input length to guarantee a **full-string match**.

| Input | Result | Reason |
| --- | --- | --- |
| `orders-api` | Valid | Follows character set and format |
| `api1` | Valid | May end with a digit |
| `Orders-API` | Rejected | Contains uppercase letters; can suggest `orders-api` |
| `orders--api` | Rejected | Two consecutive `-` characters |
| `orders-api-` | Rejected | Ends with `-` |
| `đơn-hàng` | Rejected as slug | Contains Unicode; still valid as a display name |
| `orders_api` | Rejected | Underscore is outside the chosen character set |
| `orders-api ` | Rejected | Trailing whitespace |
| `../orders-api` | Rejected | Contains path characters |
| `platform` | Rejected per example policy | Reserved word, even though regex-valid |

**Never silently mutate input** via `trim`, lowercasing, stripping accents, or replacing disallowed characters before creating resources. Report an error, optionally show a normalized suggestion, let the user confirm, and use the exact confirmed value.

### Uniqueness Scope and Anti-Collision Rules

A name may be unique within one team yet collide across a Git organization, catalog namespace, or cluster. Define a **canonical resource key** per target, such as:

- Repository: `(gitOrganization, repositorySlug)`.
- Catalog component: `(kind, namespace, metadata.name)`.
- Kubernetes workload: `(cluster, namespace, kind, metadata.name)`.
- Container image: `(registry, repositoryPath)`.

Having `orders-api` in two catalog namespaces might be valid, but both cannot claim the same `example-org/orders-api` repository. Scope choices must be documented in the contract and checked against **real targets**, not just form memory.

### Reserving Length Budget for Suffixes

A 40-character base name can become `orders-api-worker`, `orders-api-preview-1234`, or `orders-api-redis`. When target systems enforce a 63-character DNS label limit, the name generator must account for separators, suffixes, and anti-collision hashes. A 40-character input limit is a pragmatic choice, not an automatic guarantee that every derived resource name is valid.

If names use suffixes or hashes, keep the algorithm **deterministic and collision-checked**. Never blindly truncate a name to 63 characters because different slugs can truncate to the same result. Resource names must be re-validated against the exact rules of the target API.

## 5. Mapping Names to Repositories, Catalogs, Packages, and Workloads

A canonical technical name does not mean every resource shares the exact same string. The platform should provide a **Name Resolver** that deterministically maps from slug, owner, environment, and policy, then validates each target system's constraints.

| Object | Illustrative Value | Source / Notes |
| --- | --- | --- |
| Canonical service name | `orders-api` | User-confirmed via schema |
| Git organization | `example-org` | Policy; never accepted arbitrarily from forms |
| Repository slug | `orders-api` | Derived from service name, checked for existing repo |
| Repository full name | `example-org/orders-api` | Combination of verified org + slug |
| Catalog ref | `component:default/orders-api` | Kind/namespace governed by catalog |
| Package name | `@internal/orders-api` | Internal scope taken from trusted configuration |
| Image repository | `registry.example/checkout/orders-api` | Registry and group path defined by policy |
| Kubernetes Deployment | `orders-api` | Validated for Kubernetes naming and namespace scope |
| Kubernetes namespace | `checkout-dev` | Team and environment resource rule, **not free-form** |
| Display name | `Orders API – Order Management` | UI and documentation only |
| Environment variable name | `ORDERS_API_PORT` | Specific env-var naming rules, checked for collisions |

The addresses `example-org` and `registry.example` are illustrative. Final URLs should only be produced from actual resource creation outputs or identifiers verified against target systems.

### Example Resolver Output

~~~json
{
  "canonicalServiceName": "orders-api",
  "ownerTeamRef": "group:default/team-checkout",
  "repository": {
    "organization": "example-org",
    "slug": "orders-api"
  },
  "catalog": {
    "kind": "Component",
    "namespace": "default",
    "name": "orders-api"
  },
  "deployment": {
    "target": "kubernetes",
    "namespace": "checkout-dev",
    "name": "orders-api",
    "region": "ap-southeast-1"
  }
}
~~~

This output is only a **resolved preview** for policy-determined fields; URLs and resource IDs only exist after provisioning. If the system generates labels, annotations, image tags, database names, or bucket names, each type needs its own generator and validator. Buckets may require global uniqueness; database identifiers may differ from DNS rules; never reuse one regex for every object type.

Persist the original inputs and actually provisioned names in metadata/audit logs for traceability. Never infer production paths from display names or concatenate URLs ad hoc.

## 6. Multi-Layered Validation: Syntactic Validity Is Not Enough

**Schema validation** answers "does the value have the right shape?". **Semantic validation** answers "is the value meaningful and existing?". **Authorization and policy validation** answers "is this caller allowed to do this?". **Provisioning validation** answers "can the target system create the resource?".

| Layer | Examples | Appropriate Response |
| --- | --- | --- |
| Schema | `serviceName` contains spaces; missing `ownerTeam` | `422 INVALID_PARAMETERS`, identifying the field |
| Semantic | `ownerTeam` not found in catalog | `422 UNKNOWN_OWNER` or contract-defined error |
| Authorization | User lacks permission to create repos for the team | `403 FORBIDDEN`, without leaking sensitive details |
| Policy | Confidential workload cannot use current configuration | `422 POLICY_VIOLATION` or pending approval status |
| Uniqueness | Repo with same name already belongs to another service | `409 NAME_CONFLICT`, suggesting an available name |
| Quota/capacity | Team exhausted quota or region is restricted | `429`/`409`/`503` depending on contract and cause |
| Provider | Git host or infrastructure system rejects creation | Error with trace ID; accurate task status |

The HTTP status codes in the table are an **illustrative design**; what matters is that the API returns stable error codes, the affected `field`, actionable messages, and a request ID. Never return raw stack traces, tokens, or sensitive internal details in UI error responses.

### Recommended Execution Order

1. **Request guardrails:** authenticate caller, enforce payload size limits and rate limits.
2. **Parse and schema validation:** reject unknown fields, wrong types, invalid enums, missing fields, or invalid relationships.
3. **Business validation:** check reserved names, existing owner, supported workload, valid region.
4. **Authorization:** verify the caller is allowed to create a project for the owner, in the target organization and deployment target.
5. **Policy evaluation:** repo visibility, data classification, quota, environment, approval requirements.
6. **Name resolution:** compute target names; validate every derived name.
7. **Atomic name reservation:** reserve identifiers within agreed scopes to prevent race conditions.
8. **Stateful provisioning:** create repo, configuration, catalog, and approved resources; record per-step results.

Catalog info or region lists may change between form load and backend execution. Therefore, always re-validate and recompute on the server. If a policy changes after a user has viewed a preview, the API must surface the change or require re-confirmation before sensitive actions.

## 7. Organizing Forms and Error Messages for Developer Self-Remediation

A good developer portal **guides choices** rather than exposing every backend field. Field labels should reflect developer language and briefly explain the impact of each choice.

Example project creation flow:

1. User chooses template `node-http-service`; portal displays supported versions and documentation.
2. User enters `Orders API`; portal can suggest slug `orders-api`, letting the user edit and confirm.
3. User picks `team-checkout` from the catalog; portal displays only teams eligible for requests.
4. User selects workload kind and deployment target; form shows region only when needed.
5. User previews repository name, catalog ref, repo permissions, target environment, and quota status.
6. User submits project creation; backend re-validates all layers before provisioning.

Good error messages include: **field**, **violated rule**, **suggested value or remediation step**, while **preserving other valid inputs**.

Examples:

| Generic Message | Actionable Message |
| --- | --- |
| `Invalid name` | `Technical name must be 3–40 lowercase characters using a-z, 0-9, and -; try orders-api.` |
| `Validation failed` | `A region is required when deploying to Kubernetes.` |
| `Permission denied` | `You do not have permission to create services for team-payments. Choose an authorized team or request access via the support portal.` |
| `Something went wrong` | `Repository example-org/orders-api already exists. Choose another name or open an ownership request for the existing repo.` |

A form can use JSON Schema for structure, while dynamic data like teams and regions require **authenticated providers**. Never treat an option hidden from the UI as a guarantee that the backend will never receive that value.

### Pre-Creation Preview

~~~text
Template:           node-http-service@2.1.0
Technical name:     orders-api
Display name:       Orders API
Owner:              group:default/team-checkout
Repository:         example-org/orders-api
Catalog:            component:default/orders-api
Deployment target:  Kubernetes / ap-southeast-1
Target namespace:   checkout-dev
Repo visibility:    private
Status:             Syntax checked; will be re-validated on creation
~~~

A preview must not claim "name is reserved" unless the backend has placed an atomic reservation. Availability at check time is only point-in-time information.

## 8. Self-Service API and Consistency During Project Creation

Suppose the portal sends a service creation request. The body should separate the **versioned template** from **user-provided parameters**; request identifiers and caller identity belong to the protocol/authentication layer.

~~~http
POST /v1/projects
Authorization: Bearer <access-token>
Idempotency-Key: create-orders-api-2026-001
Content-Type: application/json
~~~

~~~json
{
  "templateId": "node-http-service",
  "templateVersion": "2.1.0",
  "parameters": {
    "serviceName": "orders-api",
    "displayName": "Orders API",
    "description": "HTTP API for order processing",
    "ownerTeam": "group:default/team-checkout",
    "workloadKind": "http-service",
    "visibility": "private",
    "dataClassification": "internal",
    "deploymentTarget": "kubernetes",
    "region": "ap-southeast-1"
  }
}
~~~

The `Authorization` header illustrates HTTP structure; never place real tokens in documentation, config files, or logs. `templateId` and `templateVersion` must belong to the platform's supported set; the API must never fetch template code from an arbitrary URL supplied by the caller.

If provisioning runs asynchronously, the API can return:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/project-operations/op-8127
~~~

~~~json
{
  "operationId": "op-8127",
  "status": "VALIDATING",
  "templateId": "node-http-service",
  "templateVersion": "2.1.0"
}
~~~

Upon completion, the status endpoint returns the actual provisioned URLs. Distinguish `VALIDATING`, `RESERVED`, `REPOSITORY_CREATED`, `CATALOG_REGISTERED`, `READY`, and `PARTIAL_FAILURE` per the contract. Never return `READY` just because a repository was created.

### Why Is Atomic Reservation Required?

Two requests can both pass the "name does not exist yet" check and attempt to create `orders-api` concurrently. Both observe the name as available if the system merely reads first and creates later. Prevent this using a unique constraint / atomic create in the orchestration state store or an equivalent provider mechanism.

~~~mermaid
sequenceDiagram
    participant A as Developer A
    participant B as Developer B
    participant P as IDP API
    participant R as Name Registry
    A->>P: Create orders-api (key A)
    B->>P: Create orders-api (key B)
    P->>R: Reserve unique(scope, orders-api, key A)
    R-->>P: RESERVED
    P->>R: Reserve unique(scope, orders-api, key B)
    R-->>P: CONFLICT
    P-->>B: 409 NAME_CONFLICT
    P-->>A: 202 operation processing
~~~

In practice, A and B may arrive in the reverse order. What matters is that **only one** request wins the identifier within a scope. If a provider enforces its own uniqueness independently, provider conflicts must still be handled and mapped back to operation status.

**Idempotency** ensures that retries with the same key and payload return the same operation/result without creating a second repository. Reusing the key with a different payload must return an explicit conflict error. Reservations must be tied to the operation lifecycle: a partial failure must not release the name and let another request claim it while the old repo still exists. Release a reservation only after proving the corresponding resource is absent or approved compensation has finished.

## 9. Input Safety: Schema Validation Does Not Replace Security Controls

Templates may render names into file paths, workflow YAML, shell commands, URLs, metadata, and manifests. Each target carries different risks, so user-provided data must be treated as **untrusted input** even after passing a schema.

- **Path traversal:** reject `../`, `\\`, control characters, and invalid resource names; the generator writes strictly inside the designated skeleton/workspace directory.
- **Command injection:** never concatenate `serviceName` or `description` directly into shell commands; use provider APIs/SDKs with structured parameters. If running an external process is unavoidable, use an argument vector, command allowlist, and least privilege.
- **Template injection:** escape according to Markdown, YAML, JSON, shell, and path contexts; never allow parameters to be evaluated as template expressions or code.
- **Secrets and PII:** never define tokens/passwords as public inputs, and never write sensitive values into generated repos, audit logs, or error responses.
- **Authorization:** `ownerTeam` is not proof that the caller belongs to that team; always verify identity independently of that field.
- **Supply chain:** never let callers supply unapproved template source repositories or arbitrary workflows; only use managed template versions.
- **Resource limits:** cap payload size and field counts, description length, project creation rate, and infrastructure quotas.

A `description` field accepting Unicode and punctuation can still be safe if injected into Markdown/YAML through context-aware serializers/escaping. Not every field requires the slug regex: **each data type needs its own rules**.

Audit records should store requester, template/version, owner, canonical name, operation ID, validation outcome, and created resources. Redact tokens and sensitive data, and record which policy/version made the decision.

## 10. Versioning Schemas and Managing Naming Rule Changes

Templates evolve: fields are added, old choices are retired, catalog structures change, or name length limits tighten. Uncontrolled schema changes can unexpectedly break old clients and leave repositories created at different times with incompatible conventions.

**Compatibility scenarios to decide:**

| Change | Risk | Handling Strategy |
| --- | --- | --- |
| Add optional field with safe default | Low if backend handles properly | Update schema, test old requests |
| Add required field | Previously valid requests break | New contract version or migration mechanism |
| Remove old `deploymentTarget` enum value | Existing automation fails | Deprecation, warnings, and transition window |
| Reduce max slug length | Some existing projects violate new rule | Apply only to new projects; preserve compatibility for old names |
| Change `catalogRef` format | Links and metadata may break | Explicit mapping/migration, never silent changes |
| Change namespace generation logic | Can alter permissions and workload placement | Impact assessment, policy approval, and migration plan |

Record the **template version**, **schema version**, and **naming policy version** used at creation if they have independent lifecycles. If they always release together, a single shared version may suffice as long as that coupling is documented. Avoid creating multiple version numbers that carry no operational meaning.

Avoid changing naming rules arbitrarily. Renaming a repository, catalog ref, or workload is not just changing text: it can break CI paths, images, DNS, dashboards, annotations, permissions, and downstream integrations. Prefer keeping IDs stable, allowing edits to `displayName`, and running a confirmed migration workflow when renaming is truly necessary.

For retired API versions, return a clear error code with a link to upgrade guidance instead of coercing legacy payloads into a new schema in ways that distort intent.

## 11. Testing the Input Contract and Naming Rules

Tests must cover both **valid cases** and **rejecting invalid cases for the right reasons**. Rendered file snapshots are only part of the picture; tests must also confirm that the backend produces correct derived names, owners, statuses, and failure reasons.

| Scenario | Expected Behavior |
| --- | --- |
| Name `orders-api`, valid owner, deployment `none` | Passes schema and policy; does not require `region` |
| Deployment `kubernetes` without `region` | Schema rejects `region` specifically |
| Deployment `none` while sending `region` | Rejected by cross-field rule |
| Names `Orders-API`, `orders--api`, `orders_api` | Rejected with rule-specific guidance |
| Names of length 2, 3, 40, 41 characters | Verifies exact length boundaries |
| Slug matching a reserved word | Policy rejects even if regex passes |
| Non-existent `ownerTeam` | Rejected by semantic validation |
| Existing `ownerTeam` without caller delegation | Rejected by authorization |
| Two different requests with the same `serviceName` | Only one reservation succeeds |
| Retry with same idempotency key and same payload | Same operation ID, no duplicate resources |
| Same idempotency key with different payload | Conflict error returned |
| Repo created, catalog registration fails | Preserves partial state, allows safe retry |
| Input with newlines, Unicode lookalikes, control chars, paths | Rejected as invalid slug or safely escaped per field type |

With **property-based/fuzz testing**, generate random strings containing Unicode, hyphens, newlines, and long inputs to uncover validator bugs. Also test **each target-name resolver**, because valid inputs can still exceed length limits or collide after adding suffixes.

### Backend Processing Outline

The following snippet is **TypeScript pseudocode**; infrastructure dependencies are illustrative interfaces:

~~~typescript
async function createProject(caller: Identity, request: CreateRequest) {
  const template = await templateRegistry.getApprovedVersion(
    request.templateId,
    request.templateVersion
  );

  const input = validateAgainstSchema(
    template.parameterSchema,
    request.parameters
  ); // Return field-level errors; no implicit coercion

  assertExactSlug(input.serviceName);       // Full string and 3–40 chars
  assertNotReserved(input.serviceName);

  const owner = await catalog.resolveGroup(input.ownerTeam);
  await authorization.assertCanCreateFor(caller, owner);

  const policy = await policyEngine.evaluate({
    caller,
    owner,
    workloadKind: input.workloadKind,
    dataClassification: input.dataClassification,
    deploymentTarget: input.deploymentTarget
  });
  if (!policy.allowed) throw policy.toPublicError();

  const resolved = nameResolver.resolve(input, owner, policy);
  await validateTargetNames(resolved);

  // Scoped unique constraint; retries use idempotency key.
  const operation = await operationStore.reserveOrGetExisting({
    caller,
    idempotencyKey: request.idempotencyKey,
    requestFingerprint: fingerprint(request),
    resourceKeys: resolved.resourceKeys
  });

  return await provisioner.runOrResume(operation, resolved, template);
}
~~~

This example illustrates **responsibility ordering**, not a production library. In a real implementation, `fingerprint` must be computed from an intentionally canonicalized payload bound to identity/scope; `reserveOrGetExisting` requires a transaction or equivalent atomic primitive to prevent race conditions; and `runOrResume` must persist completed steps.

## 12. Practical Scenario: Creating `orders-api` for the Checkout Team

Suppose the IDP portal offers template `node-http-service@2.1.0`. A user enters display name `Orders API`, canonical slug `orders-api`, owner `group:default/team-checkout`, data classification `internal`, `private` repo, and Kubernetes deployment in an allowed region.

**Step 1 — Schema validation.** Required fields are present; slug is valid; `deploymentTarget=kubernetes` requires `region`. The form and backend enforce the same contract version.

**Step 2 — Reference verification.** The catalog confirms `team-checkout` exists. Identity/authorization verifies the caller can create applications for the group. Policy checks region, data classification, quota, and repository creation rights.

**Step 3 — Name resolution.** The platform plans `example-org/orders-api`, `component:default/orders-api`, and workload `orders-api` in namespace `checkout-dev`. Every derived name must be valid for its target.

**Step 4 — Reservation and provisioning.** An atomic reservation locks the required identifiers, bound to the operation ID and idempotency key. The generator renders the repo from the approved template version, then configures CI, catalog, and requested resources sequentially. Each step persists its status and real outputs.

**Step 5 — Handoff.** The portal reports success only after mandatory steps complete. The user receives the repo URL, catalog ref, pipeline link, and startup guide. If the catalog step fails, status `PARTIAL_FAILURE` highlights the created repo and offers a retry for the remaining step.

### Acceptance Checklist for a Project Creation Contract

- [ ] Every parameter has an explicit name, description, type, required rule, bounds, and default.
- [ ] User-entered, derived, and policy-determined fields are clearly separated.
- [ ] Schema is versioned; client and backend use compatible contracts, and backend always re-validates.
- [ ] Canonical slug enforces regex, length limits, reserved words, and full-string matching.
- [ ] Each repository, catalog, workload, and namespace name is resolved and validated individually.
- [ ] Owner, region, permissions, and quota are verified against authoritative sources at request time.
- [ ] Duplicate names are blocked atomically; retries support idempotency and partial-failure recovery.
- [ ] Form previews derived names and reports field-level errors with remediation steps.
- [ ] User data cannot become shell code, arbitrary paths, or secrets in the repository.
- [ ] Test suite covers length boundaries, collisions, Unicode, concurrency, migrations, and provider failures.

A **strong parameter contract** minimizes unnecessary decisions for developers while keeping identifiers and policies consistent from the portal down to the repository, catalog, and infrastructure. In an IDP operated as an internal product, schema quality and naming rules directly determine how reliable the self-service experience is.
