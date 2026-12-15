# Create Operation in SCIM Provisioning: Controlled Account and Group Creation

## 1. What Problem Does the Create Operation Solve?

In **System for Cross-domain Identity Management (SCIM)**, the **Create operation** asks a **Service Provider (SP)** to create a new resource, most commonly a **User** or **Group**, over HTTP. In SCIM 2.0, the client sends **POST** to the collection endpoint, such as **/Users** or **/Groups**, with a resource representation conforming to the corresponding schema.

For example, HR confirms a new employee will join the organization. The **Identity and Access Management (IAM)** lifecycle governance system determines which applications the employee needs accounts in. A SCIM connector sends a **POST /Users** request to the target application to create the user with username, source identifier, and required attributes. After receiving the response, IAM must **link the application-assigned resource ID to the internal identity and read back the actual state**, rather than relying solely on having sent the request.

The Create operation sits inside **provisioning**, yet does not mean entire onboarding is complete:

- **Identity enrollment**: verifying the subject and linking to an authoritative source.
- **SCIM Create**: creating User/Group resources in the target system.
- **Authenticator enrollment**: registering authentication factors such as passkeys or MFA when required.
- **SSO**: configuring and verifying the sign-in flow from the Identity Provider (IdP).
- **Authorization**: determining roles, entitlements, and actual access under **RBAC/ABAC**.
- **Reconciliation**: confirming target account, memberships, and permissions match the desired state.

In the **Joiner–Mover–Leaver (JML)** model, Create typically appears in **Joiner**. For **Mover**, a role change may require creating an account in a new app while also revoking invalid old permissions. For **Leaver**, the goal is deactivation/revocation, **not recreating accounts**.

## 2. Specification and Participants

The two foundational documents for SCIM 2.0 are **RFC 7643** (Core Schema) and **RFC 7644** (Protocol). RFC 7643 describes resources/attributes; RFC 7644 specifies how to operate on resources over HTTP, including Create, Read, Update, Delete, Search, and other capabilities.

| Component | Responsibility in Create |
| --- | --- |
| **HRIS / sponsor source** | Confirms employee/partner, employment relationship, effective date, and business attributes |
| **IAM/IGA** | Computes desired account state, selects target apps, checks approvals, stores identity–account links |
| **SCIM Client** | Builds schema-valid requests, authenticates to endpoints, handles outcomes and errors |
| **SCIM Service Provider** | Validates request/permissions/schema, assigns resource ID, persists resource, returns outcome |
| **IdP** | Manages login, authenticators, SSO, and authentication policies when centralized IdP is used |
| **Target application** | Maps SCIM User/Group to internal accounts, roles, or permissions; enforces resource controls |
| **Resource Server / policy engine** | Decides effective permissions on access requests, not merely from the newly created resource |

**SCIM Client** and **OAuth Client** are not identical concepts across every architecture. A SCIM connector may use an access token, mTLS, or a provider-supported method to call the management API; that represents **authorization for provisioning operations**. Never confuse connector credentials with end-user SSO tokens.

## 3. How Create Differs from Other SCIM Operations

| Operation | Typical HTTP | Purpose | IAM Scenario |
| --- | --- | --- | --- |
| **Create** | **POST /Users**, **POST /Groups** | Create a new resource | Joiner needs a new account or group |
| **Read** | **GET /Users/{id}**, **GET /Groups/{id}** | Retrieve an existing resource | Check state after Create |
| **Search** | GET collection with **filter** or supported query | Find resources matching criteria | Prevent duplicates, reconciliation |
| **Replace** | **PUT /Users/{id}** | Replace resource representation per protocol rules | Resync appropriate attributes |
| **Partial Update** | **PATCH /Users/{id}**, **PATCH /Groups/{id}** | Adjust attributes or memberships | Mover, lock account, update groups |
| **Delete** | **DELETE /Users/{id}** | Request resource deletion | Handled per app policy and capabilities |

**Do not call POST /Users every time you want to update an attribute.** If an account already exists, the standard flow is to **correlate the exact account ID and then use Update/PATCH as needed**. Blindly re-sending Create can produce duplicate users or trigger **409 Conflict** errors.

SCIM does not dictate that **DELETE** must be used for every departing employee. Many Leaver workflows use **active=false**, revoke permissions, and retain records for history/auditing; actual effectiveness must be verified in the application.

## 4. Lifecycle Path of a Create Request

~~~mermaid
flowchart TD
    H["HRIS / Sponsor Source<br/>Confirmed Joiner event"] --> I["IAM/IGA: verify identity,<br/>organization, and effective date"]
    I --> P["Compute target account + attributes<br/>per policy and approvals"]
    P --> Q{"Linked / duplicate account exists?"}
    Q -->|"Yes, verified link"| U["Do not re-Create<br/>reconcile or Update"]
    Q -->|"No"| C["SCIM Client sends POST /Users"]
    C --> S["SCIM Service Provider<br/>validates schema, authz, uniqueness"]
    S --> R{"Create succeeded?"}
    R -->|"201 Created"| L["Save server id, Location, version,<br/>and identity–account mapping"]
    R -->|"409/4xx/5xx"| E["Classify error, retry/investigate<br/>avoid duplicates"]
    L --> V["GET/readback + verify state<br/>and permissions in app"]
    V --> D{"Matches expected state?"}
    D -->|"Yes"| A["Write audit and update Joiner status"]
    D -->|"No"| E
    E --> X["Exception with owner, deadline,<br/>and remediation plan"]
~~~

The diagram illustrates logical responsibilities. In real deployments, HR events, account creation, group sync, and permission approvals may execute **asynchronously**. Never skip subsequent verification steps simply because the connector returned success at one step.

## 5. Checking Target SCIM Capabilities Before Creating

Never assume every product claiming “SCIM support” has identical attributes, groups, mappings, and account behaviors.

Standard discovery endpoints to inspect when implemented by the app:

| Endpoint | Information to Determine |
| --- | --- |
| **/ServiceProviderConfig** | Whether capabilities such as filter, patch, bulk, ETag, and authentication schemes are advertised and supported |
| **/ResourceTypes** | Which resource types exist, endpoints, and associated schemas/extensions |
| **/Schemas** | Attributes, data types, required flags, mutability, uniqueness, canonical values |
| **/Users** | Whether User Create is supported with required attributes |
| **/Groups** | Whether Group Create and membership updates are supported per app rules |

In particular, inspect **extension structures, extra required fields, userName mapping, uniqueness rules, filter support, and quota/rate limits**. If discovery endpoints are absent or product docs diverge from the standard, confirm the integration contract and record limits rather than guessing.

**Bulk operations** are a separate capability and are not automatically supported by every SP. Even when an SP supports bulk, do not assume a series of Creates across targets or inside a bulk call forms an atomic transaction with automatic rollback.

## 6. Business Preconditions Before POST /Users

A safe User Create should sit behind control gates:

1. **Verified identity:** trusted HR/sponsor source, accurate person/worker/employment linkage to identity, no blind merging by email.
2. **Valid employment relationship:** approved event, not a draft or cancelled contract; start date and end date interpreted per timezone/source.
3. **Application required:** role, worker type, organization, or approval confirms the app is in scope to provision.
4. **No existing linked account:** check identity–targetAccount mapping table and investigate duplicate candidates.
5. **Clear input identifiers:** userName per SP contract; stable externalId from provisioning source; avoid display name as unique key.
6. **Appropriate activation state:** pre-start creation may require a non-login-permitted state if supported by product and policy.
7. **Least-privilege connector account:** permitted to create resources only within authorized tenants/organizations.
8. **Error-handling workflow in place:** knows how to read back after timeouts, check conflicts, and log audits.

**Successful user creation does not prove the person completed MFA, SSO, role approvals, or holds resource access.** Those are separate acceptance gates.

## 7. POST /Users: SCIM 2.0 User Creation Request

An illustrative request to a hypothetical endpoint:

~~~http
POST /scim/v2/Users HTTP/1.1
Host: saas.example.invalid
Authorization: Bearer CONNECTOR_TOKEN_PLACEHOLDER
Content-Type: application/scim+json
Accept: application/scim+json

{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User"
  ],
  "externalId": "hris-employment-2026-018",
  "userName": "linh.nguyen@example.invalid",
  "name": {
    "formatted": "Nguyễn Minh Linh",
    "familyName": "Nguyễn",
    "givenName": "Minh Linh"
  },
  "displayName": "Nguyễn Minh Linh",
  "emails": [
    {
      "value": "linh.nguyen@example.invalid",
      "type": "work",
      "primary": true
    }
  ],
  "active": false
}
~~~

**All values are illustrative**, addresses use an example domain, and the token is merely a placeholder; never paste real bearer tokens into docs, shell history, or tickets. The actual endpoint depends on the SP's **base URL** and implementation; **/scim/v2** in the example is not a mandatory prefix across all providers.

Explanation:

- **schemas**: contains the core User schema URI; if extensions are included, declare corresponding extension schemas.
- **externalId**: ID provided by the provisioning client to link with source records; does not replace the SP-assigned ID.
- **userName**: login/user identifier governed by SP uniqueness rules.
- **name, displayName, emails**: core schema user attributes, optional or subject to custom requirements.
- **active: false**: example of creating an account in an inactive state under SCIM; verify actual SP mapping and all sign-in paths.

**Do not send an id field as if the client chooses the SP-managed ID**, and do not send server-managed meta fields as input data to persist. The server assigns the ID, creation timestamp, and appropriate metadata.

## 8. Success Response: 201 Created, id, and Location

When resource creation succeeds under SCIM Create, the SP typically replies with **HTTP 201 Created**, providing the resource location and representation per SCIM rules.

~~~http
HTTP/1.1 201 Created
Content-Type: application/scim+json
Location: https://saas.example.invalid/scim/v2/Users/8f9e2c1d

{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User"
  ],
  "id": "8f9e2c1d",
  "externalId": "hris-employment-2026-018",
  "userName": "linh.nguyen@example.invalid",
  "displayName": "Nguyễn Minh Linh",
  "active": false,
  "meta": {
    "resourceType": "User",
    "created": "2026-11-23T02:45:00Z",
    "lastModified": "2026-11-23T02:45:00Z",
    "location": "https://saas.example.invalid/scim/v2/Users/8f9e2c1d"
  }
}
~~~

Items to persist:

1. **HTTP status** and transaction ID for reconciliation.
2. **id** assigned by the SP; this is the primary key for accessing the resource via endpoints later.
3. **externalId** from the client; used to link to the identity and business source when properly governed.
4. **Location/meta.location** when supplied per contract, avoiding malformed URLs or trusting an unapproved host.
5. **Actual status and attributes** returned by the SP, rather than assuming an exact match to the request.
6. **ETag/meta.version** when supported by the SP, to assist concurrency control after Create.

**Not all optional fields are stored or returned verbatim by the SP.** The SP may normalize, apply defaults, drop unsupported attributes per its rules, or reject the request; inspect actual results.

### Meaning of 201 Created

201 confirms the SP reported creating the resource. It **does not prove**:

- The user has signed in successfully via SSO;
- MFA is enrolled;
- Group memberships/roles are properly synced;
- API or resource permissions are active;
- An account did not already exist under another identifier;
- All downstream systems are updated if the SP processes internals asynchronously.

Therefore, **readback/reconciliation** is required per Joiner business requirements.

## 9. id, externalId, userName, and email: Different Roles

| Field | Primary Controller | Use for Account Linking? | Notes |
| --- | --- | --- | --- |
| **id** | Assigned and managed by SP | Yes, for the object at that SP | Preserve within same namespace/tenant and endpoint |
| **externalId** | Supplied by provisioning client | Yes, when contract defines source and scope | Do not assume global uniqueness across clients/tenants |
| **userName** | Client-supplied; SP validates per schema/uniqueness | Can aid lookup, does not replace proofing | Mutable per policy, custom canonicalization rules |
| **emails** | HR/IdP/IAM or admin per authority | Secondary signal only | Emails can change, be recycled, or be aliases |
| **displayName** | Authoritative profile source | Never use as key | Non-unique, easily changed |
| **employeeNumber** in enterprise extension | Typically from HR | Useful per mapping and policy | Not every application supports enterprise extension |

An organization may have multiple SCIM Clients connecting to the same SP or multiple tenants. **externalId** is a client-supplied value scoped by contract; it is not automatically unique across all organizations. When storing mappings, use a composite key such as **sourceSystem, sourceObjectId, targetSystem, targetTenant, and serverId**.

In the core schema, **userName** carries a uniqueness requirement within SP scope. However, whether the SP applies case sensitivity, email aliases, or canonicalization requires reading actual schemas and configuration; never blindly lowercase fields unless specified by the source.

## 10. Using the Enterprise User Extension When Needed

RFC 7643 defines the **Enterprise User extension** for organizational attributes such as employeeNumber, department, costCenter, or manager. Send them only when supported by the SP and authorized to process that data.

Example User payload with extension:

~~~json
{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User",
    "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User"
  ],
  "externalId": "employment-2026-018",
  "userName": "linh.nguyen@example.invalid",
  "active": false,
  "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User": {
    "employeeNumber": "E-0281",
    "department": "Engineering",
    "costCenter": "CC-150"
  }
}
~~~

Do not dump all HR data into every application. A ticketing SP does not necessarily need cost center or manager names. Apply **data minimization**, per-attribute authoritative sources, and personal data handling policies. Custom extensions should only be used once **schema URIs, data types, and mappings** are agreed with the SP; never assign ad-hoc meanings to unsupported fields.

When managing **organizations/tenants**, distinguish **legal entity, department, tenant, and Group**. Assigning a department does not automatically prove permission to access that tenant's data.

## 11. POST /Groups: Creating SCIM Groups

Beyond Users, SCIM commonly supports the **Group** resource to manage groups and memberships. Create Group sends **POST /Groups** using the core Group schema.

~~~http
POST /scim/v2/Groups HTTP/1.1
Host: saas.example.invalid
Authorization: Bearer CONNECTOR_TOKEN_PLACEHOLDER
Content-Type: application/scim+json

{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:Group"
  ],
  "externalId": "iam-group-atlas-analysts",
  "displayName": "atlas-analysts",
  "members": [
    {
      "value": "8f9e2c1d",
      "type": "User"
    }
  ]
}
~~~

**value** inside a **members** entry must reference the exact **SP-managed SCIM User id**, never an arbitrary workerId or email. Depending on SP capabilities, you can create an empty Group first and update memberships via PATCH rather than combining everything into one Create.

**User.groups** normally reflects SP-managed membership and has **readOnly** semantics in the core User schema; never assume passing a groups list directly during POST /Users creates memberships. Real group provisioning must follow **Group.members** and target product contracts.

Not every app has Groups or maps Groups to roles identically. Successful Create Group only proves the group resource was created; verify **members, role mappings, and effective permissions** in the app.

### Ordering User and Group Creation

When a group has members:

1. Ensure referenced Users already exist at the SP with valid **server ids**.
2. Check whether the target group already exists to avoid duplicates.
3. Create or update the group per approved permissions.
4. Read back the member list and application permissions.

Individual steps may partially succeed; **SCIM offers no atomic transaction guarantee across multiple resources and applications**.

## 12. SCIM Create and Account States

Many enterprises need to create accounts **before an employee's official start date** to prepare onboarding. The **active** attribute in core User represents administrative user status. For example, **active: false** is often used for accounts not yet allowed to operate.

However, **actual enforcement of active depends on SP implementation**. Verify:

- Does it block both local login and SSO login?
- Does it block existing tokens/sessions?
- Does it disable API keys, PATs, or service permissions?
- Does it affect licensing, billing, or automatic app assignments?
- Are extra steps needed in the IdP or app to lock other access paths?

**Do not treat active=false as a universal guarantee that all login paths are closed.** For pre-start Joiners, app status and policies must ensure permissions do not activate early. For Leavers, revoke related credentials/sessions based on risk.

For instance, with a date-only start date 01/12/2026 in Vietnam, a system must define the exact **timestamp** for enabling the account per timezone and work schedule, rather than picking an arbitrary UTC boundary.

## 13. SCIM Client Permissions: Protecting Account Creation Endpoints

Create is a sensitive administrative operation: a misconfigured connector can mass-create accounts or provision users into the wrong tenant.

Controls to apply:

| Control | Goal |
| --- | --- |
| **HTTPS/TLS** | Protects requests and tokens in transit |
| **Managed connector credentials** | Never embed bearer tokens or client secrets in docs, logs, or source code |
| **Connector least privilege** | Permitted to create/edit only explicitly assigned resources/tenants |
| **SP-enforced client authn/authz** | Every request checked for permission; no global system admin by default |
| **Environment isolation** | Never use production tokens/endpoints for test/dev |
| **Endpoint allowlist and Location validation** | Never send tokens to hosts outside the integration contract |
| **Rate limits and quotas** | Prevents accidental mass creation and enforces controlled error handling |
| **Auditing** | Binds actor, source event, identity, client, target tenant, and outcome |
| **PII protection** | Transmits only needed attributes; omits unnecessary user credentials |

With an OAuth token issued to a connector, **connector token scopes** only limit allowed management API operations and cannot replace **tenant, target user, and policy** checks at the Service Provider. Avoid using a single unbounded credential across all environments or customers.

## 14. Is SCIM Create Idempotent?

**Never assume POST Create is idempotent by default.** Sending the same POST twice can result in:

- SP creating the resource on the first attempt and returning **409 Conflict** on the second due to userName/unique attribute collision;
- SP creating two resources if data permits and deduplication is absent;
- The first request succeeding while **the client times out before receiving the response**; the retry creates a duplicate or errors out.

Never treat a **timeout** as “definitely not created.” It is an **unknown outcome** state.

### Deduplication Strategy

1. Assign a stable **identity/account correlation key** per source and tenant before POST.
2. Before Create, query the stored **IAM identity → target SCIM id** link table.
3. When filter/search is supported, look up candidates via **externalId** or **userName** per contract; verify attributes and source before deciding.
4. Use **single-flight/locking or controlled queues** so two events for the same identity do not dispatch Create concurrently.
5. After timeout, **read back/search for the resource** before retrying; if unverifiable, retain pending/unknown state.
6. Upon receiving 409, do not assume success; verify whether the conflicting resource belongs to the right identity.
7. Persist the **SCIM server id** on success; subsequent syncs use that id for Update/Read.

### Candidate Lookup Example

If the SP advertises filter support, one lookup method is:

~~~http
GET /scim/v2/Users?filter=externalId%20eq%20%22hris-employment-2026-018%22 HTTP/1.1
Host: saas.example.invalid
Authorization: Bearer CONNECTOR_TOKEN_PLACEHOLDER
Accept: application/scim+json
~~~

List query responses normally follow the **ListResponse** schema and fields **Resources, totalResults, startIndex, itemsPerPage** per protocol. Handle pagination, mappings, search permissions, and source consistency. If **0 results** return yet the connector lacks read permission or data lags, do not rush to conclude no account exists.

**Never auto-merge two accounts simply because emails match.** If multiple candidates or conflicting data exist, escalate to identity-verified exception handling.

## 15. Pseudocode for Safe Create Orchestration

The pseudocode below illustrates responsibilities only; it is not a vendor SCIM SDK:

~~~text
provisionJoiner(targetSystem, joinerEvent):
    requireTrustedHRorSponsorSource(joinerEvent)
    requireApprovedEffectiveEmployment(joinerEvent)
    identity = correlateAndVerifyIdentity(joinerEvent)
    target = requireAuthorizedTargetTenant(targetSystem, joinerEvent)

    expected = calculateExpectedAccount(identity, target, policyVersion)
    key = stableCorrelationKey(identity, target)
    withPerTargetIdentityLock(key):
        link = lookupVerifiedAccountLink(key)
        if link.exists:
            return reconcileExistingAccount(link.serverId, expected)

        candidates = findPossibleExistingResources(
            target, expected.externalId, expected.userName
        )
        if candidates.hasAmbiguity:
            return openException("AMBIGUOUS_ACCOUNT_MATCH", key)
        if candidates.hasVerifiedMatch:
            saveAccountLink(key, candidates.serverId)
            return reconcileExistingAccount(candidates.serverId, expected)

        response = scimCreateUser(target, expected)
        if response.is201Created:
            requireValidServerIdAndTrustedLocation(response)
            saveAccountLink(key, response.serverId)
            return readBackAndVerify(response.serverId, expected)

        if response.isTimeoutOrUnknown:
            return investigateTargetStateBeforeRetry(key, expected)
        if response.is409Conflict:
            return investigateConflictWithoutBlindRetry(key, expected)
        return classifyAndAssignException(response, key)
~~~

In real systems, locking and linking must handle **concurrent updates across multiple workers**, tenant partitioning, IAM database transactions, delayed events, and retries. Without enough data to confirm creation, **never record COMPLETED** merely because no error was seen.

## 16. Common Errors During Create

SCIM uses HTTP codes and **SCIM Error** objects to describe errors. Example cases:

| Case | Common HTTP | Handling |
| --- | --- | --- |
| Invalid JSON payload / missing required field | **400 Bad Request** | Fix schema, data types, required attributes |
| Invalid/missing connector scope/token | **401 Unauthorized** | Check credentials and auth mechanism |
| Connector lacks user/tenant create permission | **403 Forbidden** | Verify authorization; do not self-escalate |
| Endpoint or referenced resource missing | **404 Not Found** | Check base URL, ResourceType, member references |
| Duplicate userName/unique attribute | **409 Conflict** | Look up conflicting resource; avoid duplicate/wrong merge |
| Request rate exceeded | **429 Too Many Requests** if used by SP | Apply backoff and honor Retry-After if supplied |
| Transient SP error | **5xx** | Bounded retry after checking state; prevent duplicates |
| Timeout/connection loss after POST | Unknown outcome | Search/readback resource before deciding retry |

Illustrative SCIM Error for uniqueness conflict:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/scim+json

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:Error"
  ],
  "scimType": "uniqueness",
  "detail": "userName conflicts with an existing resource",
  "status": "409"
}
~~~

Not all SPs provide identical error detail messages. Some mapping and account-state errors may only surface during readback or in application logs. **Never turn every 409 into success**: if the conflicting resource belongs to someone else, it may be an identity collision requiring blocked provisioning.

### Error Handling by Category

- **Input or permission errors (4xx):** typically require fixing data, policy, or approvals; retrying the identical request will not fix the root cause.
- **Transient errors (429/5xx):** retry with backoff, respecting quotas, target status, and retry limits.
- **Indeterminate outcomes (timeout):** prioritize reconciliation before retrying because POST is non-idempotent.
- **Identity conflicts (409):** verify owning account, tenant, and externalId; never auto-link by email.

## 17. Partial Create Success and Eventual Consistency

Onboarding may require creating accounts across multiple apps: document repo, reporting tool, source-code platform, and customer support system. Each app has its own API or connector.

Suppose these Create requests occur:

| Application | Result | Meaning |
| --- | --- | --- |
| IdP | Account created | Central sign-in identity exists |
| Document repository | SCIM 201 and readback PASS | Account accurately exists in app |
| Reporting tool | Timeout, state unverified | Cannot conclude success or failure |
| Source-code platform | 409 due to duplicate userName | Must investigate whether target account belongs to the right person |

This state is **PARTIAL/NEEDS_RECONCILIATION**, not a completed Joiner. IAM should track **per-target status, error code, attempt count, owner, deadline, and evidence**.

Some SPs run internal **asynchronous synchronization**: a 201 response indicates SCIM resource creation, yet licenses, group mappings, or app permissions may not take effect immediately. Therefore, define separate **account acceptance gates** and **permission acceptance gates**; readback may require SLA-bound retries.

**SCIM Create provides no atomic distributed transaction across multiple apps.** If one target fails, decide whether to proceed, remediate, or roll back under approved procedures; never automatically delete already-created accounts if doing so destroys valid data or harms auditability.

## 18. Create in Joiner–Mover–Leaver

### 18.1. Joiner: Verified New Provisioning

**Joiner** confirms a new person, employment status, organization, and effective timestamp. IAM computes needed apps/roles, creates or links the right person's account, syncs groups/permissions, and verifies.

A Joiner case should separate:

1. **Identity verified** — subject and HR basis are confirmed.
2. **Account created** — SP returned a valid id and readback matched the resource.
3. **Access provisioned** — mandatory groups/roles/entitlements applied.
4. **Authentication ready** — appropriate SSO/MFA configured and verified against criteria.
5. **Joiner completed** — mandatory gates passed and audited.

Only close the case at a state backed by **evidence**; never collapse everything into a single 201 response.

### 18.2. Mover: Create New Targets, Revoke Old Targets/Permissions

When an employee shifts organizations, roles, or projects, IAM may need to Create a User in a new app if no account exists yet. At the same time:

- Check whether old apps must remain per still-valid employment relationships.
- Revoke obsolete roles/groups/ACLs to prevent **privilege accumulation**.
- Avoid creating duplicates if the user already has an account from another assignment.
- Update source attributes using accurate versions and effective timestamps.
- Reconcile sessions/tokens if old permissions must expire immediately.

**Do not solve every Mover with POST Create.** When the same account continues in use, PATCH/PUT and entitlement reviews are the standard path.

### 18.3. Leaver: Block Residual Access

When employment ends, workflows typically execute **deactivation, deprovisioning, and token/session revocation**, not Create. Reconcile SCIM accounts, local logins, PATs, API keys, and previously granted permissions.

If a Leaver arrives while a Create job awaits retry, **never let the stale retry recreate an account that must be disabled**. Systems must check the latest HR event, version, and target state before every execution.

## 19. Preventing Race Conditions: Joiner Cancelled After Create Dispatched

Example:

- 08:00: HRIS creates a Joiner event scheduled to start 01/12.
- 08:01: IAM sends POST /Users to SaaS.
- 08:02: HRIS emits a hire-cancellation event; IAM marks it CANCELLED.
- 08:03: Connector receives delayed 201 response or retries from a prior timeout.

If the connector only inspects the **stale event** and 201 response, it may mark the account “ready” even though the Joiner was cancelled. Safe design requires:

1. Tagging each Create job with **sourceEventId, sourceVersion, and effectiveAt**.
2. Checking the latest HR state before executing or retrying.
3. When a late response arrives, reading the **current target state**, not just “the initial request succeeded.”
4. If the account was created without remaining justification, routing it into an audited **deprovisioning workflow**.
5. Coordinating group/permission grants so cancelled accounts never receive privileges in later steps.
6. Ensuring subsequent Mover/Leaver events can **supersede** obsolete Create jobs.

No single ordering holds universally across all systems; what matters is guaranteeing **desired state derives from the latest authoritative data** with final reconciliation.

## 20. Create, SSO, and MFA Are Separate Controls

SCIM and authentication protocols are related yet serve distinct purposes:

| Component | Question Answered | Covered by Create? |
| --- | --- | --- |
| **SCIM Create** | Does a User/Group resource exist in the SP? | Direct object of the operation |
| **IdP/SSO** | Which provider does the user sign in with, and is the assertion valid? | Not proven automatically |
| **Authenticator/MFA** | Is the authentication factor bound to the right person with sufficient assurance? | Not enrolled via POST /Users |
| **RBAC** | Are granted roles aligned with job duties? | Only with separate mapping/provisioning and verification |
| **ABAC** | Are status, project, tenant, and time conditions satisfied? | Cannot rely solely on User resource |
| **Token/session revocation** | Are old sessions/tokens still accepted? | Not a general effect of Create |
| **Audit/reconciliation** | Do actual account and permissions match target? | Must be implemented separately |

Do not send shared passwords or MFA seeds in Create requests for employees. SCIM core has a password attribute with special semantics in some implementations, but **it does not generally need to be transmitted** and must not bypass IdP/SSO policies or secure enrollment flows.

A newly created SaaS User may still lack access due to pending invitation, license, MFA, or SSO mapping. Conversely, an inactive User may retain active sessions/tokens depending on SP behavior. Test the actual product.

## 21. Create and RBAC/ABAC Permissions

A new account can be placed in a group that produces app permissions. Yet **group membership does not automatically equate to holding every corresponding entitlement in all systems**.

Example:

| Condition | Value |
| --- | --- |
| Identity | Linh, Engineering employee |
| SCIM User | Created in source-code management system |
| SCIM Group | atlas-analysts |
| RBAC role | RepositoryReader |
| ABAC condition | projectId = Atlas, employmentStatus = ACTIVE |
| API/resource | Repository belonging to project Atlas |

Allow **READ** only if the application enforces the role, project membership is active, and the resource matches the project. A SCIM-created account does not automatically receive **WRITE**, **ADMIN**, or access to other repositories.

For multi-tenant apps, verify **the account was created in the right tenant** and memberships apply to the right organization. A tenant or organization path supplied in a client request is not proof that the user is allowed to access that tenant's data.

When groups are created via SCIM, mapping to roles is an **application convention**, not a universal guarantee of RFC 7644. Document mappings, obtain approvals, and test effective permissions.

## 22. Account Reconciliation After Create

**Reconciliation** compares the **expected** state IAM computes from authoritative sources against the **observed** state at the SP/application.

| Attribute | Expected | Observed Needed from Target |
| --- | --- | --- |
| Identity/account link | identityId ↔ target account | Properly linked SCIM server id/externalId |
| UserName | Approved login convention | userName stored by SP |
| Account status | active false before start date | SCIM status and actual login capability |
| Organization/project | Within permitted scope | Tenant/membership in application |
| Groups/roles | Only job-required groups/roles | Current group and entitlement lists |
| SSO/MFA | Enforced auth policy | Login/test outcome per acceptance gate |
| Effective permissions | Read/write exact resources | API authorization or target permission check |

Distinguish **unknown** from **false**. If a connector cannot read groups due to missing permissions or API errors, never conclude the user belongs to zero groups. If the target returned 201 yet immediate readback briefly misses the resource, account for eventual consistency delay before recreating.

### Common Discrepancies

- Account Create succeeded, yet **identity link failed**: orphan account risk.
- **Duplicate userName** with another person: mis-mapping and data exposure risk.
- Account created in **wrong tenant**: scope violation risk.
- Group provisioned yet **app role mismatched**: missing/excess permission risk.
- **Legacy local account** exists outside SCIM: not auto-removed when creating a new account.
- New account enabled before **start date arrived**: activation schedule violation.

## 23. Auditing and Observing Create Operations

A Create command should be traceable from the HR source to the created resource, **without logging secrets**.

Illustrative audit record:

~~~json
{
  "provisioningCaseId": "joiner-2026-018",
  "eventId": "hr-event-2026-181",
  "sourceSystem": "hris-main",
  "sourceVersion": 12,
  "identityId": "iam-id-482",
  "targetSystem": "saas-example",
  "targetTenant": "org-a",
  "operation": "SCIM_CREATE_USER",
  "requestCorrelationId": "scim-create-774",
  "externalId": "hris-employment-2026-018",
  "httpStatus": 201,
  "targetServerId": "8f9e2c1d",
  "createResult": "CREATED",
  "accountReadback": "VERIFIED",
  "accessReconciliation": "PENDING",
  "checkedAt": "2026-11-23T09:45:00+07:00"
}
~~~

In this example, **accountReadback = VERIFIED** does not equal **accessReconciliation = VERIFIED**. The system must not mark the entire Joiner complete if mandatory permissions remain pending.

Fields to track:

- **Source event/version**: identifies which HR decision triggered Create.
- **Identity/target references**: identifies which subject and tenant own the account.
- **Operation/status/latency**: monitors call counts, 4xx/5xx errors, timeouts.
- **Correlation ID**: links IAM, connector, and SP logs without logging tokens.
- **Account mapping**: stores server id, externalId, and verification timestamp.
- **Readback and entitlement status**: separates resource creation from active permissions.
- **Exception/owner/deadline**: assigns unverified or conflicted cases for resolution.

Never store raw connector bearer tokens, access tokens, passwords, client secrets, TOTP seeds, or private keys in logs. UserName/email, organization, and role data can also be sensitive; apply minimization and restrict report viewing permissions.

## 24. Testing the Create Operation in Authorized Environments

A test suite must verify more than HTTP 201. Include positive cases, negative cases, and error handling:

| Test Case | Expected Result |
| --- | --- |
| Valid Create User with minimum required attributes | HTTP 201, valid resource id, readback matches identity |
| Create User with supported Enterprise extension | SP persists/normalizes permitted attributes accurately |
| userName collides with existing resource | Handled per uniqueness; does not create account for another person |
| Replay identical event | No duplicate account created thanks to correlation/reconciliation |
| Timeout after POST sent | Status UNKNOWN until target is checked; no blind retry |
| Request missing schema or invalid data type | Rejected with appropriate error; no malformed resource created |
| Connector lacks tenant permission | Rejected; does not escalate privileges to retry |
| Create Group referencing invalid User | No wrong membership granted; SP error inspected |
| Create succeeds yet permissions not active | Case remains PARTIAL/PENDING |
| HR cancels Joiner after Create | Deprovision created account; block stale retries |
| Mover to new application | Create new target; revoke old target access per policy |
| Leaver for person with multiple employments | Does not erroneously revoke still-valid permissions |
| New account has local login outside SSO | Login path inventoried and protected per policy |

Tests should use **authorized test identities, tenants, and resources**. Production HR data or live credentials are unnecessary to prove schemas and status codes.

## 25. Practical Scenario: Joiner Account Creation Hits a Conflict Error

**Context:** New hire An starts on 01/12. HRIS approved record **employment-501**; IAM needs an account in the reporting tool. The SCIM client prepares **externalId = employment-501**, **userName = an.nguyen@example.invalid**.

### Sequence of Events

1. IAM verifies the person and HR relationship, confirming no account exists in the internal link table.
2. Connector sends POST /Users to SaaS; network times out before a response returns.
3. Job system prepares to retry the exact request.
4. Before retrying, the connector searches by externalId if filtering is supported and finds a new User with server id **u-501**.
5. Connector cross-checks source and attributes, confirming it is the account created by the prior request.
6. IAM stores link **identityId → u-501**, skips re-sending Create, reads back state, and proceeds with group/permission provisioning.

**Correct outcome:** no duplicate account; audit records that the initial POST had an indeterminate client outcome, followed by target resource verification at the SP.

### Variant A — Found Account Belongs to Someone Else

If userName collides with an existing account yet **externalId does not match**, never auto-link. Verify who owns the account, which tenant it is in, and whether it is a recycled old account. Route to an owned exception rather than granting An's permissions to an unverified account.

### Variant B — HR Cancels the Hire

If HR cancels the Joiner right after the resource was created, IAM must block subsequent group/role assignment steps and deprovision the account per policy. Never treat 201 as grounds to continue activation.

### Variant C — Account Exists, Cannot Sign In

If SCIM creates the User successfully yet the user has not enrolled MFA, has not been invited to the tenant, or lacks roles, keep the case in **technical provisioning partial** per acceptance criteria. Recreating the account via POST will not fix the root cause.

### Self-Check Questions

**Question 1:** Does POST /Users returning 201 prove Joiner is complete?

**Answer:** No. Check account ID, status, permissions, SSO/MFA, and other mandatory items in the target system.

**Question 2:** Why is a blind retry dangerous after a POST timeout?

**Answer:** Because the initial request may have created the resource; retrying can produce duplicates or 409. Search/readback the account first.

**Question 3:** Can email be used as the sole unique key to auto-merge accounts?

**Answer:** No. Emails can change or be recycled. Use server id, externalId, and trusted correlation evidence.

**Question 4:** During Create Group, what does members.value typically reference?

**Answer:** The SP-managed SCIM resource id of the User/Group in the appropriate scope, not an arbitrary HR workerId.

**Question 5:** If active=false, are all previously issued access tokens revoked?

**Answer:** Not by default. Verify SP behavior and session/token revocation mechanisms at the resource server.

## 26. SCIM Create Operation Implementation Checklist

| Question | Required Condition |
| --- | --- |
| Are Joiner source and identity verified? | Valid source, employmentId, identityId, and effective timestamp |
| Does target support SCIM User/Group Create? | Approved ResourceTypes/Schemas/ServiceProviderConfig or contract |
| Are schema and required attributes right? | Core/Enterprise extension, types, mutability, uniqueness |
| Is the connector protected? | TLS, securely managed token/secret, tenant scope, least privilege |
| Are source ID and target ID distinguished? | Client externalId, SP-assigned id, namespaced mapping |
| Are duplicate accounts prevented? | Pre-Create lookup, lock/idempotent orchestration, 409 handling |
| On timeout, is verification run before retry? | Search/readback, owned UNKNOWN status |
| Is the Create response inspected? | 201, id, Location/meta, actual status and data |
| Are Groups and memberships accurate? | Right SCIM ids; never write readOnly fields to build memberships |
| Are start date and account status protected? | active/activation schedule and real login testing |
| Are job-appropriate roles/entitlements granted? | RBAC/ABAC, approvals, app group mapping |
| Are SSO/MFA verified separately? | Never equate Create success with authentication readiness |
| Are stale events and race conditions blocked? | SourceVersion, effectiveAt, cancel handling, Mover/Leaver priority |
| Are service accounts handled properly? | Separate workload source/owner; never auto-bind HR records |
| Are auditing and reconciliation present? | Target account readback, effective access, exception owner |

## 27. Summary

The **Create operation** in **SCIM 2.0** sends **POST** to collections like **/Users** or **/Groups** to create a resource at a Service Provider, using a **valid schema**, clear identifiers, and appropriate connector permissions. On success, the SP returns **201 Created** and details of the new resource, where the **SP-assigned id** and **client-managed externalId** support cross-system identity correlation.

Across the **Joiner–Mover–Leaver** lifecycle, SCIM Create is only **one step of provisioning**. To prevent duplicate accounts, wrong subjects, or excessive permissions, validate **HRIS/partner** sources, identity correlation, tenants, uniqueness, non-idempotent retries, and result readbacks. **IdP/SSO/MFA** manage authentication; **SCIM** manages User/Group resources within supported capabilities; **RBAC/ABAC and target applications** enforce permissions; and **workload identities** follow separate lifecycles. Only when accounts, memberships, sessions/tokens, and entitlements are reconciled against mandatory criteria can an organization reduce **residual access** and maintain trustworthy audit evidence.
