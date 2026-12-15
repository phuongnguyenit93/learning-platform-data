# Resource owner

## Lesson objectives

A person who creates a document may be allowed to edit and share it. However, the organization may still prohibit sharing outside the tenant or restrict deletion rights. In an OAuth flow, a user may allow an application to access part of their resources without handing over their password to the application.

Both scenarios involve the **resource owner**, yet the specific meaning of the term depends on the permission model and protocol under consideration. IAM design must clarify who has authority to permit access, how far that authority reaches, and which component enforces decisions.

After this lesson, you will be able to:

- Explain resource owner in application permission models and in OAuth.
- Distinguish owner from creator, administrator, data custodian, and authorized user.
- Describe direct permission grants, application delegation, and sharing restrictions.
- Design ownership, transfer, and revocation relationships without losing tenant scope.
- Distinguish involved parties in a resource access audit event.

## 1. Who is the resource owner?

A **resource** is a protected asset: a document, image, calendar, business record, API, or dataset. Protected actions may be reading, editing, deleting, sharing, approving, or performing a domain-specific operation.

In an application’s permission model, the **resource owner** is typically the subject identified as having responsibility or a set of management permissions over the resource. The owner may be a user, group, or organization depending on application design. This label does not automatically define all permissions; the system must explicitly describe applied policies.

In **OAuth 2.0**, the resource owner is the entity capable of granting access to a protected resource. When the resource owner is a person, that entity is commonly called the end-user. This is a role in the protocol model, not a conclusion about legal ownership of the data.

An application can map the OAuth flow’s resource owner to an internal principal, then use ownership relationships or business permissions to determine the grantable scope. Yet one should not assume the two usages of the term always coincide across every resource.

### Ownership is a relationship with semantics

A field like `owner_id=principal-801` takes effect only when policy specifies which actions that relationship permits. It does not create permissions merely by existing in a database.

For example, “owner may read, edit, and invite viewers, but may not share publicly” is a concrete policy. “Owner can do everything” easily hides organizational limits and indirect permission-granting capabilities.

## 2. Concepts that should not be conflated with resource owner

| Concept | Meaning | Why not always the owner? |
|---|---|---|
| Creator | Subject that performed the resource creation action | Ownership may be assigned to a group or transferred later |
| Administrator | Subject administering a system scope | Administrative rights do not automatically mean business permissions on all resources |
| Data subject | Person whom the data describes | Relationship to the data does not automatically map to the owner role in the application |
| Custodian or operator | Party managing storage or infrastructure | Operating storage does not determine business access-granting authority |
| Authorized user | Subject holding certain permitted actions | Being allowed to read or edit does not necessarily mean sharing or transferring ownership |
| Service owner | Party governing a service’s purpose and lifecycle | Not necessarily the principal executing API calls of the service |
| OAuth client | Application requesting access to resources | Client is typically the permission recipient, not the resource owner of user data |

One actor can hold multiple roles in one scenario. Mai may be both creator and owner of a personal document. In a team folder, Mai may be the creator while the team is the owner under the product model.

It is also necessary to distinguish **the person responsible for approving access** from **an owner relationship used directly in the permission evaluator**. An organization may designate a data owner to review requests, while actual permissions are enforced via roles, groups, or policies. The reviewer does not necessarily have standing read access to all that data.

## 3. An owner’s authority must have limits

A resource owner is not outside IAM policy. The system must still authenticate the owner, check account status, and evaluate actions on specific resources.

A policy may restrict by:

- **Action:** allowed to read and edit, but not delete locked resources.
- **Permission recipient:** only share with approved members.
- **Tenant or project:** permissions apply only within the corresponding scope.
- **Time:** shared permissions have an expiration date.
- **Data type:** sensitive documents may not be shared publicly.
- **Context:** critical operations require recent authentication or additional approval.

For example, Mai owns a document belonging to tenant A. That does not let Mai move the document to tenant B if policy disallows it. Successful SSO login or completing MFA also does not automatically expand Mai’s authority.

### Permission to use does not automatically include permission to re-grant

Someone granted `document:read` is not implicitly allowed to re-grant read access to others. Similarly, edit permission does not necessarily include changing the owner.

Sharing or delegation permissions must be defined separately:

```text
Who is allowed to grant access?
  -> To which principal or application?
  -> Which actions are granted?
  -> On which resource or set of resources?
  -> Within what duration and conditions?
  -> Is the recipient allowed to sub-delegate further?
```

In many designs, grantable permissions are bounded by the intersection of owner authority, the scope an application may request, and organizational policy. Do not check only what permissions the owner currently has and assume all of them can be transferred to any recipient.

## 4. Representing ownership separately from access permissions

A conceptual model may include:

```text
Resource
  resource_id
  tenant_id
  resource_type
  classification
  status

OwnershipRelation
  resource_id
  owner_principal_id
  owner_kind
  status

AccessGrant
  grant_id
  resource_scope
  grantee_principal_id
  allowed_actions
  granted_by
  valid_until
  status
```

This is an example of separation of responsibilities, not a mandatory schema. If the owner is a group, the system needs to determine which group members may perform each action; do not assume every member may transfer ownership.

A resource may have one owner, multiple co-owners, or belong to an organizational scope rather than an individual. The model must define how to handle cases with no active owner and who may restore this relationship.

Links should use stable, fully scoped principal identifiers, not display names or emails as long-term keys. If identity comes from an external IdP, mapping to a principal must be verified per identity-linking mechanisms before using ownership relationships.

### Why not just a single `isOwner` flag?

A generic flag attached to an account does not indicate which resources that person owns. Owner permissions must be evaluated on the actual requested object or scope.

In multi-tenant applications, looking up a resource solely by ID and skipping tenant checks can expose data. Even if IDs are hard to guess or globally unique, the API must still verify the subject’s scope and permissions.

## 5. Example: an owner sharing a document

Suppose a collaboration platform has these rules:

- Mai is the owner of document D-42 in tenant A.
- Mai may grant read permission to active members of tenant A.
- Document D-42 may not be shared publicly or across to another tenant.
- Recipients of read permission may not re-grant permissions themselves.
- Transferring ownership is a separate action, not included in normal sharing permissions.

Mai wants to let Nam read the document. The server must evaluate both Mai’s permission to perform the share action and the conditions on Nam and the document.

```text
subject = authenticated Mai
action = document:share
resource = D-42 belonging to tenant A
grantee = Nam
requested_actions = [document:read]
requested_duration = requested lifetime
```

Client-sent fields like `ownerId`, `tenantId`, or `role=owner` are not proof that Mai holds authority. The server must fetch ownership relationships and policies from authoritative sources.

Illustrative pseudocode:

```text
function shareDocument(request):
    actor = requireAuthenticatedPrincipal(request)
    change = validateRequestedShare(request.body)

    transaction:
        document = loadDocumentForProtectedChange(request.documentId)
        ownership = loadCurrentOwnership(document.id)
        recipient = loadRecipientAndMembership(change.granteeId)
        policy = loadApplicableSharingPolicy(document)

        decision = evaluateSharingPermission(
            actor,
            document,
            ownership,
            recipient,
            change,
            policy,
            trustedAuthenticationContext(request)
        )

        if decision != PERMIT:
            denyShare()

        grant = createScopedAccessGrant(document, recipient, change, actor)
        persistRequiredAuditEvent(actor, document, grant)

    return success
```

The pseudocode states responsibilities, not complete code. The persistence flow must ensure critical state does not change contrary to the decision prior to writing, via appropriate transactions, locks, or version control. Mandatory audit records must be persisted durably with the change per design.

### Requests that must be denied under the example

| Request | Reason |
|---|---|
| Someone with read-only permission tries to share D-42 | Lacks re-granting permission |
| Mai shares D-42 with a member of tenant B | Exceeds permitted sharing scope |
| Mai sends `document:transfer-owner` permission in a share request | Action differs from granted sharing authority |
| Client self-declares Mai as owner of document D-99 | Ownership relationship must be verified server-side |
| Mai’s account is disabled yet uses an old session | Status and revocation mechanisms must be applied per design |

Hiding the Share button does not protect the API from direct requests. Bulk import endpoints, mobile apps, or background tasks must also enforce the same necessary restrictions.

## 6. Resource owner in OAuth 2.0

OAuth distinguishes roles involved in granting and using access rights:

| Role | Responsibility in document-processing app example |
|---|---|
| Resource owner | Capable of permitting access to resources within their authority |
| Client | Application wanting to read documents to provide functionality to the user |
| Authorization server | Processes access-grant requests and issues tokens per policy |
| Resource server | API storing or serving documents, accepting tokens, and protecting resources |

One system can implement multiple roles within the same product, yet responsibilities must still be separated.

The diagram below shows conceptual relationships and does not enumerate every step of an OAuth flow:

```mermaid
flowchart LR
    O[Resource owner] -->|Authenticates and authorizes per flow| A[Authorization server]
    C[Client] -->|Requests access| A
    A -->|Issues access token per policy| C
    C -->|Calls API with access token| R[Resource server]
    R --> P[Verify token and resource permissions]
    P --> D[Protected resource]
```

### Consent does not mean granting all permissions

In a flow with consent, the user may approve a client reading a subset of resources. The authorization server must still bound the granted scope according to client registration, resource owner authority, and applied policy.

Not every OAuth usage involves a new consent screen. Approval may already exist or be managed via organizational policy. Client credentials is another case, where the client accesses using its own permissions or pre-arranged permissions; one should not invent a user clicking approve on every machine-to-machine call.

What matters is having a valid authorization basis matching the flow, rather than always having the same UI.

### Scope is one part of the limits

Suppose a client receives scope `documents:read`. This scope does not automatically allow reading all documents of all tenants. The API must also check whether the token matches the intended audience, relevant subject or delegation relationship, permitted resource set, and current policy.

```text
An access decision may depend simultaneously on:
  valid token in the API’s context
  AND action lies within granted scope
  AND subject or client holds permission on the specific resource
  AND tenant and policy conditions all match.
```

Do not infer a document’s resource owner solely from a username or an unverified claim. Tokens must be verified per protocol and token type before facts are used in permission evaluation.

OIDC adds an identity layer for applications to process user authentication results. An ID token does not implicitly replace an API access token. Authenticating a subject also does not turn that subject into the owner of every resource in the application.

### Clients do not receive passwords just because they are delegated

The goal of proper authorization flows is giving clients bounded permissions through protocol mechanisms, rather than requiring resource owners to hand over account credentials so the client can act with full login capabilities.

Permissions granted to a client need defined scope, lifecycle, and revocation capability by design. A client holding a token does not make it the new owner of the data.

## 7. Represented subject and party performing the call

When a client calls an API on behalf of a user, the system may need to distinguish:

- The resource owner or user associated with granting permission.
- The client granted access permissions.
- The workload directly sending the request.
- The effective principal and delegation relationship accepted by the API.

These parties are not necessarily one. How they are represented depends on protocol and token models; the API must not infer delegation relationships from a client-sent `actingUser` field.

For example, a document-aggregation app calls an API on Mai’s behalf. A record stating only “Mai read the document” can omit that the action ran through that client. Conversely, recording only the service name does not indicate which user or grant the delegated authority came from.

In a background job running under system permissions, the workload principal may be the directly authorized party. The person responsible for operating the service is not implicitly the OAuth resource owner of every call. Actual flows and authorization bases must be described.

## 8. Transferring ownership and permission lifecycle

Ownership can change when employees switch teams, leave the organization, projects change owning units, or resources move to another scope.

A transfer workflow needs to determine:

1. Who has authority to propose and execute the transfer?
2. Is the receiving principal valid, active, and within an allowed scope?
3. Is recipient acceptance or another party’s approval needed?
4. How are dependent grants, share links, tokens, and tasks affected?
5. Which permissions does the former owner retain after transfer, and on what basis?

Do not arbitrarily overwrite `owner_id` with a new person’s email while skipping identity verification. Do not treat a reassigned email as the same prior owner.

### Changing owner does not automatically revoke all grants

A sharing grant may be stored independently of the ownership relationship. After changing owner, old grants may remain active if the design does not review or revoke them. Conversely, one should not assume all grants must be deleted in every scenario; clear policies are needed on which permissions remain and which must be re-evaluated.

Similarly, revoking consent or a grant does not guarantee already-issued access tokens lose validity immediately. Token lifetimes, status-checking mechanisms, refresh tokens, caches, and sessions must be examined to determine actual latency.

### Inactive owners

An owner’s account being disabled does not necessarily mean the resource must be deleted. An organizational document may need to be transferred to a team or new accountable person per workflow.

The system should have a path to handle resources lacking an active owner, with authorized actors, limits, and auditing. Do not restore access by sharing a departed person’s account or logging in as them.

## 9. Owner, administrator, and separation of duties

An owner may understand the business needs of a resource; an administrator operates account or permission mechanisms. The two sides can collaborate without handing over all permissions to each other.

Examples:

- The owner reviews who needs to read a dataset.
- The system or administrator applies the change per the approved request.
- Policy constrains roles, tenants, and granted durations.
- An auditor reviews the basis and execution history.

If one person can create a request, self-approve, self-grant permissions, and delete evidence, having four role names creates no real separation of duties.

An administrator may be granted authority to transfer ownership or perform emergency access per policy. That is a separate controlled permission, not an automatic capability existing because the account name contains `admin`.

When an owner belongs to an external organization or IdP, the receiving organization still must manage local memberships, contracts, status, and permissions. An account remaining active at an external source does not prove resource management rights in the application remain appropriate.

## 10. Auditing and common mistakes

An event related to ownership or delegation may need to record:

- Acting principal and verified identity source when relevant.
- Resource, tenant, and owner relationship at decision time.
- Client or workload making the call and delegation relationship if any.
- Grantee, granted actions, scope, duration, and related grant.
- Outcome, approval basis, policy version, or appropriate correlation ID.

Do not log passwords, tokens, verification codes, or session cookies. Data about resources and sharing relationships must also be protected per purpose and retention period.

| Design mistake | Issue | Remediation direction |
|---|---|---|
| Treating creator as always the current owner | Fails to reflect transfers or team-owned resources | Store and check current ownership relationships |
| Trusting `ownerId` from client | Caller self-assigns authority | Read relationships from authoritative sources |
| Letting owner bypass all tenant limits | Ownership expands into platform-wide rights | Enforce full scope and organizational policies |
| Treating read permission as including share permission | Recipients can re-grant unexpectedly | Separate usage actions from permission-granting actions |
| Treating consent as permission to access all documents | Ignores resource scope and resource owner permissions | Constrain grants and enforce permissions at API |
| Changing owner and ignoring old grants and tokens | Prior access may continue unexpectedly | Review dependencies and design revocation |
| Merging owner, client, and workload into one actor in logs | Unable to identify access path and delegation basis | Record all relevant subjects per actual model |

When defining a resource owner, state clearly which meaning is used, what permissions the owner can grant, and where that scope is enforced. Ownership relationships, access permissions, and delegation authority must be managed separately yet consistently to maintain least privilege throughout the resource lifecycle.
