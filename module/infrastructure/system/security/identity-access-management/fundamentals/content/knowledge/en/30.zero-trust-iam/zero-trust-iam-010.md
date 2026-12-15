# Policy enforcement near the resource

## 1. Why enforce policy near the resource?

In Zero Trust-oriented IAM, a request passing through a gateway or originating from the internal network is not enough to conclude it is allowed to use every backend resource. Access decisions must bind to a specific principal, action, and resource; enforcement must stop unauthorized operations before data is exposed or state is modified.

**Policy enforcement near the resource** means placing policy enforcement at the boundary controlling the resource, where the object, operation, and request impact can be accurately understood. "Near" here primarily means near in responsibility and control capability, not merely on the same host or network zone.

Example:

```http
GET /tenants/tenant-an/documents/doc-82
```

The gateway may know the token is valid and the caller may reach the Documents API. Yet the Documents Service is what knows:

- Which tenant `doc-82` actually belongs to.
- Whether the document is restricted to a private group.
- Whether the principal may read the whole document or only specific fields.
- Whether the document is currently accessible or locked.
- Whether the current request asks to download the original file or create a sharing link.

If you only check "user logged in" at the gateway, the application can still return another tenant's document by mistake. Placing enforcement at the resource boundary helps apply policy with accurate information and prior to the side effect being protected.

## 2. Distinguishing where decisions are made vs. enforced

The following responsibilities can be separated:

| Component | Responsibility | Example |
|---|---|---|
| Policy administration | Authoring, approving, and distributing policies | Rule on who may read confidential documents |
| Attribute sources | Supplying data needed for decisions | Membership, groups, document classification level |
| Policy decision point, PDP | Evaluating policy against inputs | Returns ALLOW, DENY, or an indeterminate result |
| Policy enforcement point, PEP | Allowing, restricting, or blocking effects | Documents Service returns only permitted fields |

These names describe responsibilities; a small application can perform multiple responsibilities within the same process.

**Centralizing policy management does not require centralizing all enforcement at the gateway.** A shared PDP can supply decisions to many PEPs at resource-owning services. Conversely, a PEP can evaluate a locally distributed policy copy while still following a central policy management process.

What matters is clear boundaries:

- The PDP decides based on inputs and policy version.
- The PEP ensures actual execution matches the decision.
- Attribute sources must hold authority over the information they supply.
- The policy administration component must not be open for clients to edit permissions themselves.

An ALLOW result whose attached conditions are ignored, or which is applied to a different resource, is an enforcement bug even if the PDP evaluated accurately.

## 3. Gateway, service, and storage protect different layers

| Location | What it controls well | Limitations to recognize |
|---|---|---|
| Gateway | Input authentication, route restrictions, target audience and coarse scope checks | Typically lacks object state and detailed business relationships |
| Resource-owning service | Permissions per object, tenant, action, and business attributes | Must cover all call paths and protect data-access credentials |
| Proxy or sidecar | Workload identity, connectivity, and rules with suitable inputs | Does not natively understand every business record or field in payloads |
| Database | Table, row operations, or configured isolation mechanisms | Does not natively understand full user semantics and workflows unless properly supplied |
| Object storage | Object read/write permissions and its supported access mechanisms | May not know current membership if only given a pre-issued download grant |

These layers complement one another. Repeating identical expressions everywhere is unnecessary, yet each layer must have clear responsibilities and leave no path bypassing mandatory decisions.

For example, the gateway verifies credentials; the service checks `document.read` on the document; the query enforces tenant scope; storage only permits the service or a controlled download mechanism to read the object. If a bucket allows public reads, the service PEP no longer controls direct download paths.

A sidecar deployed right beside an application is not necessarily close enough semantically either. If the sidecar only sees the URL `/documents/doc-82` without trustworthy document attributes, it cannot infer tenant, owner, or classification level on its own.

## 4. Conditions for a PEP to be effective

### 4.1. Unbypassable

Every path using resources within policy scope must traverse an appropriate enforcement point. This includes:

- External APIs.
- Internal service-to-service APIs.
- Admin interfaces.
- Background jobs and schedulers.
- Queue consumers.
- Batch, export, and search APIs.
- Direct object download paths.
- Long-lived connections or data streams.

Putting annotations only on HTTP controllers does not protect a business function that background jobs can call directly. Place enforcement at an appropriate shared boundary, or ensure every path has a corresponding controlled PEP.

### 4.2. Trustworthy inputs

The PEP must receive a verified identity context and resource attributes from authoritative sources.

Do not take `owner_id`, `classification`, or `tenant_id` from the request body as the ground truth of an existing object. For newly created resources, client-proposed fields must still be checked for permission to set them; never let users assign arbitrary tenants or owners to escalate privileges.

### 4.3. Enforcing before side effects

Checking permissions after sending a response, writing data, or emitting an event already containing data is too late.

For writes, determine check timing and consistency with the actual data updated. For reads, data must not leave the permitted boundary before decisions and output limits are applied.

### 4.4. Protecting the PEP itself and its configuration

If clients can disable enforcement with a header or modify policy bundles, PEP placement loses meaning. Privileges to alter policies, fallback configurations, and service runtime identities must be managed as sensitive permissions.

An in-code PEP also cannot single-handedly block all behavior of a compromised process if that process holds overly broad data credentials. Combine data-permission scoping, workload isolation, and storage controls aligned with the protected boundary.

## 5. Binding decisions to actual operations

An authorization evaluation request typically requires at least:

```text
subject + caller/delegation if applicable
tenant
action
resource
required attributes and state
```

For example, "allowed to call the document endpoint" is too coarse to replace permission to read a specific document.

Bind the following elements:

| Binding element | Failure if omitted |
|---|---|
| Subject | One person's decision gets used for another |
| Tenant | Tenant An's permissions get used in tenant Binh |
| Action | Read ALLOW gets used for delete or share |
| Resource | ALLOW for document one gets used for document two |
| Relevant conditions and versions | Stale decision used after document or permissions changed |
| Recipient and validity if decision is transmitted | Outcome used by wrong service or outside permitted window |

If a service receives an evaluation result from another component, it must authenticate the source and verify bindings. A caller-declared `X-Policy-Decision: ALLOW` header is not authorization evidence.

Do not equate permission to use HTTP GET with permission to read every object behind a route. Business actions must be clearly defined: reading metadata, downloading content, bulk exporting, and creating sharing links may each have distinct policies.

## 6. Document read flow with enforcement near the resource

Suppose Lan belongs to tenant An. Lan requests to read `doc-82`.

A conceptual flow:

```text
1. Verify credentials and build identity context.
2. Resolve the request's target tenant.
3. Load minimal document metadata within that tenant.
4. Fetch relevant permission state and attributes.
5. Evaluate document.read action on that exact document.
6. If not permitted, stop.
7. Apply mandatory decision restrictions.
8. Read/render permitted data and return result.
```

An internal service reading metadata for evaluation does not mean the client is permitted to read that metadata. The service needs appropriate system permissions for resolution while avoiding logging sensitive details or returning them prior to the decision.

Pseudocode:

```text
readDocument(request, verifiedIdentity):
    tenant = resolveRequestedTenant(request)
    resource = findMetadataWithinTenant(tenant.id, request.documentId)

    if resource is absent:
        rejectUsingApiResponsePolicy()

    authorizationState = loadCurrentAuthorizationState(
        verifiedIdentity, tenant, resource
    )

    decision = policy.evaluate(
        identity = verifiedIdentity,
        action = "document.read",
        resource = resource,
        authorizationState = authorizationState
    )

    if decision.effect != ALLOW:
        rejectUsingApiResponsePolicy()

    if cannotEnforce(decision.requiredRestrictions):
        rejectWithoutReturningData()

    content = readContentForSameResource(resource)
    return applyRequiredRestrictions(content, decision)
```

This pseudocode describes responsibilities, not a complete security framework. `verifiedIdentity` must come from the authentication flow, never bound directly from the request body.

Notably, `readContentForSameResource` must keep the exact resource just evaluated. If code checks `doc-82` and then uses a different client-supplied object key to load content, the binding is broken.

If content or relevant attributes change between evaluation and read, the service needs an appropriate mechanism, such as reading the evaluated version or re-checking changes affecting permissions.

## 7. Tenant scope in data queries

A service-level PEP should pair with properly scoped data operations.

Example metadata query:

```sql
SELECT document_id, tenant_id, owner_id, classification, version
FROM documents
WHERE tenant_id = :verified_tenant_id
  AND document_id = :document_id;
```

`verified_tenant_id` here is the target tenant passed through verification matching the identity context; it does not become trustworthy merely because the variable is named that way.

Tenant-scoped queries help prevent fetching out-of-scope objects, yet they do not replace per-document permissions. Within the same tenant, a document may be viewable only by a specific group.

Likewise, service role checks do not replace query predicates. If after ALLOW the query uses only an ID that a client can swap for another resource, the service can still read wrong data.

At the database layer, row-level restrictions or appropriate operation permissions can be added. When applying tenant context to a connection, manage connection pool lifecycles carefully: a previous request's context must never leak to the next request. Operational privileges capable of bypassing this restriction layer must also be identified and bounded.

## 8. Writing data and the gap between check and use

A common issue is time-of-check to time-of-use: permissions are checked initially, yet data or permissions change before the operation executes.

Example:

```text
T1: Lan is permitted to edit the document as owner.
T2: Ownership is transferred to someone else.
T3: Lan's stale request still updates the document.
```

Define business consistency semantics: at which point's state is the operation decided, and which changes must cause it to fail.

Possible handling approaches include:

- Locking relevant records inside a transaction, with locking rules respected by corresponding update flows.
- Checking resource version on write to detect resource changes.
- Checking permission version or revocation state via an appropriate consistency mechanism.
- Executing a conditional data operation reflecting the conditions to protect.
- Re-evaluating upon advancing to sensitive stages of a long workflow.

Example update checking resource version:

```sql
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND document_id = :document_id
  AND version = :evaluated_resource_version;
```

If updated row count is 0, the service must not report success as though the resource updated properly. It must handle the mismatch per the API contract.

The SQL statement above only detects document version changes. It does not guarantee membership or policy did not change between the two points in time. Protecting those conditions requires adding mechanisms for corresponding permission states; do not treat optimistic locking on documents as an automatic solution for all authorization race conditions.

After a successful write, emitted events or tasks must also keep tenant scope and action semantics. Do not dispatch a follow-up command using broader administrative privileges that drops evaluated limits.

## 9. ALLOW results can carry mandatory restrictions

A decision does not have to be strictly boolean.

Example:

```json
{
  "effect": "ALLOW",
  "required_restrictions": {
    "readable_fields": ["document_id", "title", "summary"],
    "download_original": false
  },
  "decision_id": "decision-728",
  "policy_version": "documents-policy-17"
}
```

This is an illustrative schema. The PEP may execute the action only if it understands and enforces those mandatory restrictions.

If the API still serializes the entire entity, including `confidential_notes`, an ALLOW result does not mean that response is permitted. Return a properly restricted representation.

Distinguish:

- **Mandatory restrictions:** conditions that must be enforced for ALLOW to hold, such as returning only a subset of fields.
- **Advisory information:** data aiding observability or UX that does not alter permissions unless specified by contract.

Never silently ignore a mandatory restriction that the current PEP version does not yet support. Version incompatibilities between PDP and PEP must result in handling that preserves the protective boundary.

Normal audit logging must also be clearly defined. If policy for an operation requires durable recording prior to side effects, enforcement must satisfy that condition; do not rely on an unchecked log call to claim compliance.

## 10. Search, batch, export, and direct download paths

### 10.1. Lists and search

Permission to call a search endpoint does not mean receiving every result.

Apply scope and policy when fetching or returning results. If all data is fetched and disallowed rows are merely hidden on the client, data is already exposed.

Even when filtering server-side before responding, fields like total result count, facets, suggestions, or page counts can leak unauthorized information. Design must specify which dataset these values are computed over and control them per policy.

### 10.2. Batch

One request may contain multiple resource IDs. Checking permissions on the first element does not protect the remaining elements.

Explicitly define whether batch is:

- All-or-nothing: every element must pass conditions before side effects per contract.
- Partial results allowed: each element is evaluated and reported under rules that do not leak forbidden data.

When atomicity is required, full permission checks must still pair with appropriate data-execution mechanisms. A loop that updates several items before discovering an unauthorized item does not create an atomic batch.

### 10.3. Exports and background jobs

A request accepted to create a job is not necessarily indefinite permission to read data. Workers must be authenticated, hold appropriate grants or delegations, and verify tenant and current conditions per design.

The generated export file is a new resource needing protection. PEPs must cover creation, storage, and download—not just checking permissions when the "Export" button is clicked.

### 10.4. Object storage and download links

When issuing a direct download link, part of enforcement is delegated to the object-serving layer per that link's mechanism. Download rights must be restricted to the exact object, action, and appropriate duration.

If early revocation is needed, the system must use a storage-supported mechanism or place an authorization gateway on the download path. Do not assume locking an application session automatically invalidates all previously issued links.

## 11. Caches, PDP failures, and policy operations

### 11.1. Decision caches

Caching ALLOW reduces latency yet can retain stale permissions.

Reusing results must reflect influential inputs, such as subject, caller/delegation, tenant, action, resource, permission version, and relevant resource attributes. Caching solely by user ID can misapply results across tenants or actions.

Lifetimes and invalidation mechanisms must align with revocation needs. A decision for a PUBLIC document must not remain usable after the document becomes CONFIDENTIAL if that change must take immediate effect per policy.

### 11.2. When evaluation fails

Distinguish policy-driven DENY from inability to evaluate. Even so, failure does not create access permissions on its own.

For example, a PDP timeout must not become:

```text
if policy service fails:
    allow all internal requests
```

Applications may have an approved degraded operating mode, such as using a valid local policy copy within specific limits. Define duration, trust source, and eligible action types. Never retain an ALLOW result indefinitely just to avoid disruption.

API responses must be clear about operational errors while limiting resource disclosure. Conventions for returning status codes or messages must be consistent, never returning sensitive data in error branches before decisions are enforced.

### 11.3. Versioning and rollout

Policy changes must align with PEP compatibility. A PDP may emit new restrictions that an older PEP does not yet understand.

An observation-only decision mode is useful for comparison before enforcement, yet it does not enforce new protections. During that phase, existing controls protecting resources must remain active until the new layer is verified and enforcement is turned on per plan.

Audits should link decision ID, policy version, subject, tenant, action, resource, and enforcement result. Do not log tokens or secrets to prove a request was authenticated.

## 12. Running example and scenarios to verify

Suppose:

```text
Lan belongs to tenant An.
Lan is allowed to read doc-82 but not doc-99.
Reports Service calls Documents Service on Lan's behalf.
```

The gateway authenticates the request and verifies permission to call Reports API. Reports Service issues a document read request with appropriate identity context and delegation. Documents Service is the PEP near the resource: it resolves the document, evaluates permissions, and enforces restrictions before returning content.

The following scenarios must produce distinct outcomes:

| Scenario | Expected outcome |
|---|---|
| Lan requests reading doc-82 in tenant An; all conditions pass | Returns permitted representation |
| Lan swaps ID to doc-99 | Returns no unauthorized content |
| Request is switched to tenant Binh | Re-evaluates scope; does not use tenant An permissions |
| Reports Service calls Documents Service directly | Still requires matching identity, delegation, and resource permissions |
| Read ALLOW exists yet request attempts delete | Does not apply read decision to delete operation |
| Document changes attributes affecting permissions | Detected or re-evaluated per defined consistency mechanism |
| PDP requires field masking yet PEP lacks support | Does not return data as though unrestricted |
| Export job runs after tenant is locked | Handled per current state and permissions; does not continue by default |
| PDP times out | Does not open access |
| Object download link survives after session lock | Handled per designed revocation capability; not assumed blocked |
| Connection or cache reused across tenants | Previous tenant context or decision does not leak to next tenant |

Policy enforcement near the resource is effective when decisions bind to actual objects and actions, cannot be bypassed, and are applied prior to side effects. Gateways, workload identities, PDPs, PEPs, and storage controls must work together to constrain privileges across the entire data path, rather than relying on a single check at the system entrance.
