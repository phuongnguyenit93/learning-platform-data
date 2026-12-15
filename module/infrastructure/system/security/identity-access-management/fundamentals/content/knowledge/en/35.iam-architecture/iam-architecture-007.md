# Authorization boundary

## 1. What is an authorization boundary?

An **authorization boundary** is the boundary at which a system must decide and enforce whether a subject is permitted to perform an action on a resource within a specific context.

For example, a user logs into a customer support system and is allowed to read tickets of tenant A. When they request a ticket belonging to tenant B, the application must block access even though the request carries a valid login session and passes through the same gateway.

A useful authorization boundary needs to identify four components:

```text
Which subject
  → wants to perform what action
  → on which resource
  → within what scope and context
```

Permission checks may sit in an API, business service, job worker, or file access-granting component. One should not assume it is solely a role-checking layer at the start of an HTTP request.

## 2. Distinguishing the authorization boundary from other boundaries

A system can simultaneously have network boundaries, authentication boundaries, tenant boundaries, and data boundaries. They support one another without replacing one another.

| Boundary | What it helps determine | What is not solved by that boundary alone |
|---|---|---|
| Network | Which services a request can connect to | Which records a user may read |
| Authentication | Whether identity or credentials are valid per contract | Whether the requested action is permitted |
| Tenant | Which organization's scope data and permissions belong to | Fine-grained permissions among users within the same tenant |
| Application or API | Which general features a caller may invoke | Permissions on individual objects and fields |
| Resource | Which specific objects a subject has access to | Permissions for every action or every attribute of the object |

"Being on the internal network," "having passed the gateway," and "valid token" are all insufficient to conclude permission to read a specific resource.

Similarly, a hard-to-guess ID does not create permission. If a caller knows or obtains another ticket's ID, the system must still check permissions on that ticket. Identification and access rights are two separate concepts.

## 3. Defining boundaries by resource and action

Actions must be named by business semantics rather than relying solely on HTTP methods. Using `POST`, a request might create a ticket, assign an agent, or export all data; required permission levels differ.

Example for a support system:

| Action | Resource or scope | Illustrative condition |
|---|---|---|
| `ticket.read` | A specific ticket | Belongs to permitted tenant and lies within read scope |
| `ticket.update` | Editable content | Permitted to edit ticket in current state |
| `ticket.assign` | Ticket assignee | Holds assign permission and assignee lies in appropriate scope |
| `ticket.export` | Set of tickets | Holds export permission and each exported datum is within permitted scope |
| `ticket.attachment.read` | An attachment | Has permission on file and ticket relationship per policy |
| `ticket.internal_note.read` | Internal notes | Has permission to view internal section, not merely general ticket read |

Permission to read a ticket does not inherently include viewing internal notes. Permission to update content does not inherently include changing tenant, owner, or access lists.

Fields affecting permissions need dedicated actions or checks. If an API allows assigning arbitrary fields from JSON onto stored objects, callers can alter the very conditions the system uses to evaluate permissions.

## 4. Building trusted context before evaluation

An authorization request can contain subject, action, resource, and context. Decision quality depends on where these values originate.

| Input data | Source that should be verified |
|---|---|
| Subject identity | Verified session, token, or authentication mechanism |
| Workload call authority | Service identity and granted integration scope |
| Selected tenant | Authoritative configuration or identity context, plus membership checks |
| Resource tenant, owner, state | Server-side data from authoritative source |
| Roles, groups, relationships | Defined entitlement sources and appropriate freshness requirements |
| Action | Server-side mapping from the operation actually invoked |

If a URL contains `/tenants/A/tickets/123`, the value `A` is a caller-supplied choice, not proof they may access tenant A. The system must verify that choice against granted scope, then ensure resource 123 also belongs to that tenant.

Likewise, do not trust `owner_id`, `role`, or `department` in the body as current attributes of the subject or resource. Fields the caller proposes changing must be separated from data used to decide permissions.

### Tokens are not decisions for every resource

APIs must check credential type, issuer, audience, lifetime, and other conditions per usage contract. A token suited to another application is not automatically valid for the called API; login information does not automatically become permission to call every API.

Even when a token is verified and holds an appropriate scope or role, the service may still need to check tenant, owner, resource state, and current relationships. Claims typically do not express all data needed for object-level decisions.

## 5. Placing enforcement points on every path to resources

An architecture can have multiple access paths:

```mermaid
flowchart LR
    U[Client] --> G[Gateway]
    G --> A[API with enforcement point]
    A --> D[Business service]
    J[Job queue] --> W[Worker with enforcement point]
    W --> D
    M[Admin portal] --> P[Admin API with enforcement point]
    P --> D
    D --> R[Data store and resources]
```

The diagram does not require every layer to repeat the exact same check. It shows that every allowed path to a protected action must have an appropriate enforcement point owning permission responsibility.

A gateway can check identity and permission to call a group of endpoints. Business services hold data to check permissions on specific tickets. Storage can add tenant restrictions or workload permissions to narrow access scope. These layers protect distinct responsibilities.

If checks exist only at the controller while a background job directly calls a business function capable of reading all tenants, that job's permissions must be separately defined. "Not going through HTTP" is never a reason to skip an authorization model.

Similarly, admin APIs, legacy endpoints, file download flows, and support tools must not become bypasses around checks simply because they do not appear on the main UI.

## 6. Gateways and identity headers

A gateway can authenticate users and pass context down to services. This is trustworthy only when the service can verify the context source and external callers cannot spoof the same data.

For example, a header `X-User-Role: admin` has no inherent authority just because its name resembles an internal header. Receiving points must sanitize client-supplied values, and inter-component call paths must have appropriate authentication and protection mechanisms.

If a service has an endpoint callable directly, it must not assume all requests passed through the gateway. Control access paths or perform appropriate verification at the service itself per the chosen architecture.

Authenticating the calling workload is also insufficient to grant all user permissions. Receiving services must distinguish who the technical caller is, who is represented, and which delegation scope was verified.

## 7. Preventing service privileges from substituting for caller permissions

A support service may hold a technical account that reads many tickets to do its job. If it takes an arbitrary `ticket_id` from a user, reads via that technical privilege, and returns the result, the user can receive out-of-scope data.

This is a risk pattern where a high-privilege component acts as a proxy without preserving the requester's boundaries.

To avoid this, the system must clearly identify what kind of action is occurring:

- Action on behalf of a user: effective permissions must reflect the subject, delegation, and relevant resource scope.
- Autonomous service action: needs specific workload permissions for the task and trusted triggering sources.
- Administrative action: needs explicitly granted admin permissions, with appropriate scope and audit.

Do not convert every request into a "system action" for convenience. Technical credentials used to access storage do not replace business authorization over returned data.

If service B receives context forwarded by service A, B needs to know whether A is permitted to delegate and assert that information. Do not assume all claims sent by an internal service carry equal authority.

## 8. Checking and using resources in a consistent state

A conceptual handling pattern:

```text
readTicket(request):
    subject = authenticateRequest(request)
    tenant = resolveAndValidateSelectedTenant(subject, request.tenantId)
    ticket = loadTicketWithinTenant(tenant, request.ticketId)

    decision = authorize(subject, "ticket.read", ticket)
    requirePermit(decision)

    return projectFieldsAllowedByDecision(ticket, decision)
```

Loading scoped by tenant reduces the risk of fetching out-of-namespace data by mistake. Subsequent permission checks remain necessary for intra-tenant restrictions. Do not treat one step as replacing all remaining steps.

For state-changing actions, handle the gap between check time and write time. If a ticket moves units or the handler's permissions change in between, the prior decision may no longer hold.

A design can use transactions, locks, or resource version checks to ensure updates proceed based on the permitted state. When conflicts occur, reload and re-evaluate relevant conditions rather than automatically retrying the write with the old decision.

Subject permission freshness also needs its own policy, especially when entitlements come from systems outside the data transaction. Locking a resource record does not automatically make group data from IAM fresh.

## 9. Lists, search, and exports also have authorization boundaries

Checking an endpoint that reads individual tickets does not protect all data if a list endpoint returns all tickets before filtering in the browser.

Query results must be restricted to the scope the subject is permitted to view. Fetching a broad page and stripping rows afterward can distort pagination, totals, and aggregates. Side-channel data such as counts, search suggestions, and resource names can also reveal things the caller is not permitted to know.

| Access path | Restrictions to apply |
|---|---|
| Ticket list | Tenant, resource scope, and viewable fields |
| Full-text search | Results, snippets, and metadata under the same restrictions |
| Statistics or totals | Dataset actually used by the aggregation |
| Batch API | Permissions per element or authorization contract for the whole batch |
| Export | Permission to initiate, data scope, and permission to receive results |
| Result files | Allowed downloaders, lifetime, and sharing mechanism |

Do not use a `ticket.read` permission on one ticket as grounds to export an entire tenant. Export permissions may require separate conditions on data volume and allowed content.

For long-running exports, define when permissions are evaluated: at job creation, execution, result delivery, or a combination. Permissions may change while waiting; handling must be an intentional contract, not an accidental side effect of caching.

## 10. Workers, schedules, and asynchronous jobs

A message is not itself proof of authorization. Consumers need to know who may submit jobs, whether content could be forged, and under which identity the action runs.

On-behalf-of user jobs should preserve references to the subject and request scope in a protected way. Do not merely copy a role list into the message and treat it as forever valid regardless of execution time.

System jobs like account sync or access reviews need workload identities and specific permissions. If serving multiple tenants, each execution still needs clear boundaries so a bad parameter cannot read or write the wrong tenant.

Retries must not escalate privileges. A denied attempt must not automatically switch to a higher-privileged account just to finish the job. Idempotency mechanisms also differ from authorization: preventing duplicate execution does not prove the initial action was permitted.

When jobs write results to object storage, continue protecting the retrieval path. Permission to start a job and permission to download files should not collapse into letting anyone who knows a URL access it indefinitely.

## 11. Caching and capability access delegated via URLs

Caches can break authorization boundaries if user A's results are served to user B. Cache keys and scopes must reflect factors determining content: tenant, resource, field projections, and relevant permission scope.

Not every cache needs to include user ID directly. For instance, truly public content or content shared across an identical permission set may use different designs. What must be proven is that requests sharing a cache entry hold equal rights to receive that content.

Changes in permissions, owner, or resource sensitivity must be accounted for in cache refresh and invalidation. Mere TTL creates a lag window rather than guaranteeing instant revocation takes effect.

A signed file download URL or similar capability can carry bounded permissions per design. When issuing it, bind the exact resource, operation, lifetime, and constraints supported by the mechanism. URLs can be forwarded; knowing a hard-to-guess ID and holding a capability URL granting access are different models.

Do not log raw capability URLs or send them to parties that do not need them. If early revocation is needed, determine the actual supported mechanism; do not assume deleting permissions on an application record invalidates all already-issued URLs.

## 12. Default behaviors, errors, and administrative exceptions

Without a valid permit decision, a protected action should not proceed. Distinguish policy denials from inability to evaluate, even though both result in not executing the action.

If a system has public resources, anonymous subject permissions must also be explicitly described. "No permission configuration found" must not be implicitly interpreted as "public."

Administrative exceptions must be defined with specific permissions and scopes, such as administering one tenant or one set of functions. A global `isAdmin` flag easily blurs boundaries between application admin, tenant admin, and platform admin.

Emergency access, if designed, needs activation conditions, scope, lifetime, and audit trails. It is not a default branch activated whenever the policy service fails.

For error responses, avoid disclosing out-of-scope resources via unnecessary content or metadata. Response codes and explanation levels must be consistent with the API contract while keeping sufficient detail in authorized operational channels.

## 13. Verifying boundaries with concrete scenarios

A neat architecture diagram does not prove every access path is controlled. Both permitted and denied scenarios must be tested.

| Scenario | Question to answer |
|---|---|
| Swap ID to another resource in same tenant | Is object-level permission checked? |
| Swap tenant in URL or body | Are subject scope and actual resource tenant verified? |
| Call API directly, bypassing UI | Does server-side enforcement still operate? |
| Call internal path with another workload | Are caller identity and delegation scope verified? |
| Edit owner, role, or authorization fields | Is the privilege-modifying action checked separately? |
| Revoke permissions while job is queued | Are re-evaluation timing and method defined? |
| Read from cache or download export file | Are data boundaries preserved up to result retrieval? |
| Policy or attribute source fails | Does the system avoid unintended permits? |

Observability should record action type, decision, reason code, policy version, and appropriate correlation IDs. Do not log raw tokens or full profiles to prove permissions were checked; the logging system itself must also have access boundaries.

A well-designed authorization boundary maintains consistent limits from subject identification until data is returned or an action is executed. Every HTTP path, background job, cache, export, and file download needs clear authorization responsibility for the right subject, action, and resource.
