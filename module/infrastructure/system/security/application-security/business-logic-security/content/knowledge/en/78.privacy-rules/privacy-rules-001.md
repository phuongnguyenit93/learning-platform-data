# Purpose limitation: Limiting the purpose of data usage

## 1. Objectives and scope

**Purpose limitation** is the principle of collecting and using data only for specific purposes that have been defined and permitted under the applicable policy. When data is intended to be used for a different purpose, the system needs an appropriate authorization decision rather than assuming that “because we already have the data, we can use it.”

In the **Privacy Rules** chapter of the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, this principle is translated into enforceable business rules: who may use which data, to perform which task, on which object, in what state, and where it may be transferred.

For example, a phone number provided to coordinate delivery of an order does not automatically grant permission to use that number for all promotional campaigns. Likewise, an employee authorized to handle delivery incidents does not implicitly have the right to export the entire customer contact list.

This lesson focuses on the technical design to enforce the purpose policy established for the product. Permitted purposes, usage conditions, and retention periods must be defined by policy owners; the code must represent and preserve those constraints.

After this lesson, you should be able to:

- Distinguish usage purpose from roles, API operations, and caller-asserted reasons.
- Represent purposes using a catalog with owners, scopes, and versions.
- Verify purpose from authoritative business context.
- Enforce limits by object, data field, recipient, and execution time.
- Preserve constraints across asynchronous processing, retries, exports, derived data, and auditing.
- Test abuse paths that turn a valid permission into out-of-purpose data usage.

## 2. Purpose is part of the authorization decision

### 2.1. Read permission alone is not enough to allow every usage

RBAC can establish that a person is a `SUPPORT_AGENT`. Object-level authorization can establish that they are permitted to handle order `order-781`. Purpose limitation adds the question: **for which specific task are they reading and using this order's data?**

The same data may be used across multiple workflows, but each usage must satisfy the conditions of its corresponding workflow. A single valid purpose cannot serve as a blanket label for every access by that role.

| Concept | Question to answer | Example |
| --- | --- | --- |
| Identity | Who is making the request? | An authenticated employee or an identified workload |
| Role/permission | Which group of operations may the subject perform? | Permitted to handle delivery incidents |
| Object permission | Which specific records may the subject act upon? | Assigned to a case related to this order |
| Action | What is the technical or business effect? | View status, send notification, export file |
| Purpose | Which permitted task does the effect serve? | Resolving a failed delivery |
| Data scope | Which fields, rows, and time range are needed? | Delivery status and contact route for that specific order |
| Recipient | Where is the data or result sent? | The support console or an approved contact channel |

A common mistake is checking the role at the API boundary and then letting internal code use the entire customer profile for any task. When that happens, the entry-point check no longer protects purpose at the point where the data is actually used.

### 2.2. Conditions must be held together

```text
A single data usage is permitted when:
    the identity and workload are valid
    AND the subject has permission on the actual object and tenant
    AND the purpose is currently permitted under the applicable policy
    AND the business context satisfies the conditions for that purpose
    AND the action, data fields, and recipient are within scope
    AND the relevant timing, state, and choice conditions remain satisfied
```

The “relevant choice” condition may be a data usage preference or an authorization required by policy for a specific purpose. Do not use a global flag such as `consent = true` to infer that every purpose is valid; nor should you assume that every business flow uses the same type of authorization condition.

### 2.3. Relationship with other protection mechanisms

- **Data minimization:** purpose determines the task to be done; minimization ensures only the data necessary for that task is retrieved and used.
- **State machine:** specifies what state a case, order, or request must be in for data usage to remain valid.
- **Approval:** binds an approved decision to a specific purpose, dataset, scope, and recipient.
- **Transaction:** keeps critical conditions from changing invalidly between the check and acceptance of the effect.
- **Idempotency:** prevents duplicate effects when retrying an already accepted usage; it does not grant permission for a new purpose.

Data encryption protects against certain types of unauthorized access. It does not stop a service that holds the decryption key from using data for the wrong purpose if the business flow does not enforce that condition.

## 3. Building an enforceable purpose catalog

### 3.1. Purposes must be sufficiently specific

Labels like `BUSINESS`, `CUSTOMER_SERVICE`, or `IMPROVE_PRODUCT` are usually too broad to derive permitted data and effects. A code like `DELIVERY_EXCEPTION_SUPPORT` is much easier to attach rules to: handling a delivery incident with a defined record, object, and assignee.

A purpose code is only an identifier. The protective value lies in its definition and the conditions enforced by the server.

| Illustrative purpose | Required context | Data that may be needed | Output restrictions |
| --- | --- | --- | --- |
| `ORDER_FULFILLMENT` | Valid order currently being fulfilled | Delivery data necessary for the order | Only permitted fulfillment components |
| `DELIVERY_EXCEPTION_SUPPORT` | Open, assigned delivery case | Delivery status, contact route reference scoped to the case | Support console and approved contact actions |
| `REFUND_REVIEW` | Refund record eligible for review | Collected amount, refunded amount, required approval data | Properly scoped reviewer or review service |
| `PROMOTIONAL_OUTREACH` | Approved campaign and eligible audience | Permitted contact channel for the campaign | Approved channel, content, and recipient group |
| `SECURITY_INVESTIGATION` | Investigation record and appropriate investigation authority | Minimum evidence needed for the investigation scope | Evidence store and authorized handlers |

This table is an illustrative product model. Each system must explicitly define its own conditions and data fields; a purpose name does not grant access by itself.

### 3.2. Information that needs to be managed

A purpose should have:

- A stable identifier, task description, and owner.
- A status such as `DRAFT`, `ACTIVE`, `SUSPENDED`, or `RETIRED`.
- A policy version and effective period.
- Participating action types, workloads, and roles.
- Linking conditions with the tenant, data subject, and business object.
- Allowed field sets or projections per action.
- Recipients, data transfer channels, and export conditions.
- Timing, retention, and downstream usage rules in receiving systems.
- Additional authorization, restriction, or approval conditions.

For example, the delivery support purpose may allow viewing status while requiring a separate permission to open a contact route. Sharing the same purpose does not mean every action under that purpose uses the same dataset.

### 3.3. Managing versions and purpose changes

Storing versions helps explain why a past decision was permitted. It does not mean every job created under an older version may continue indefinitely.

It is necessary to define the policy applied at execution time: which conditions are fixed when a job is accepted, which conditions must be re-evaluated, and which changes stop pending work. Suspending a purpose or revoking an authorization condition may need to block usages that have not yet occurred.

Expanding a purpose to add new recipients or datasets is a high-impact policy change. Do not broaden a description and then assume all historical data may now be used under the new scope.

## 4. Determining purpose from trusted context

### 4.1. Do not trust client-asserted purposes

The following request only expresses what the caller asks for:

```http
GET /customers/customer-42/profile
X-Purpose: DELIVERY_EXCEPTION_SUPPORT
```

The header does not prove that a support case exists, that the caller is assigned to it, or that the customer is related to the case. If the server only checks whether the purpose code is in an allowlist, a user can simply pick a purpose with broader permissions.

The server should map the action and business flow to a permitted purpose, then load authoritative context. For a delivery support flow, verification steps may include:

1. Authenticate the actor and session tenant.
2. Load the case within the permitted tenant scope; the case ID from the request is only a lookup key to verify.
3. Verify the case is a delivery exception type and is in an active handling state.
4. Verify the actor is assigned or has an access relationship permitted by policy.
5. Load the order and customer through the relationship stored on the case, matching the actual tenant.
6. Determine the action, projection, and recipient permitted for the current step.
7. Evaluate the purpose policy and any additional conditions before reading or sending data.

```mermaid
flowchart LR
    A[Actor and workload identity] --> D[Context verification]
    B[Server-side case and objects] --> D
    C[Versioned purpose catalog] --> D
    D --> E[Action and data decision]
    E --> F[Read permitted projection]
    F --> G[Permitted output and recipient]
```

### 4.2. “Having a ticket” is still not enough

If anyone can create a ticket and attach an arbitrary customer ID, a “ticket exists” check merely shifts the vulnerability to ticket creation. You must check creation permissions, object relationships, assignment, state, and any policy-required approvals.

An “access reason” text field helps with auditing, not as independent proof. A caller-entered string like “customer support” does not replace server-verified business relationships.

### 4.3. Context crossing multiple services

When service A calls service B, B needs to know which workload is calling, which actor it represents if any, which operation, and which business context. Passing `purpose=...` in an internal header is not enough if any workload can forge that header.

An authenticated context or narrowly scoped token may be used. The design must bind required attributes such as issuer, audience, tenant, actor/workload, action, object, purpose, and expiration. The receiving service still checks current conditions within its scope of responsibility.

A valid signature proves that an issuer attested to the claims under the designed mechanism; it does not prove that the issuer had authority to grant every scope or that the case is still open. Short-lived tokens also do not automatically solve immediate revocation requirements.

## 5. Representing decisions and data provenance

### 5.1. Illustrative data usage decision

```json
{
  "decision_id": "decision-291",
  "result": "ALLOW",
  "tenant_id": "tenant-demo",
  "actor_id": "agent-17",
  "workload_id": "support-api",
  "purpose_code": "DELIVERY_EXCEPTION_SUPPORT",
  "policy_version": "delivery-support-6",
  "context_type": "SUPPORT_CASE",
  "context_id": "case-813",
  "context_version": 8,
  "object_type": "ORDER",
  "object_id": "order-781",
  "action": "VIEW_DELIVERY_CONTEXT",
  "allowed_fields": [
    "order_id",
    "delivery_status",
    "delivery_city",
    "contact_route_ref"
  ],
  "recipient": "ASSIGNED_SUPPORT_CONSOLE",
  "evaluated_at": "2026-10-05T09:00:00Z"
}
```

This is an internal decision record, not JSON that a client can submit to claim authorization. If a decision is used as a capability, an authentication mechanism, usage limits, expiration, and revocation must be added per the corresponding contract.

`contact_route_ref` is a reference to a controlled contact route, not a raw phone number. Using that reference to send a notification is a separate action that requires separate checks on purpose, content, and recipient. An unguessable identifier does not create permission to make contact.

In this example, `delivery_city` is included only when the incident handling workflow genuinely needs the delivery region. If the current step only needs to know whether the parcel has been delivered, the projection should be smaller.

### 5.2. Recording provenance does not mean perpetual permission

Data provenance may include the collection point, related object, collection purpose, notice/policy version, and managed usage conditions. That information supports evaluating subsequent usages.

A field `collected_for=ORDER_FULFILLMENT` does not mean the data may be used for everything containing the word “order.” Similarly, an `allowed_purposes` array is only meaningful when managed by policy, updated when conditions change, and unmodifiable by the caller.

When copying or deriving data, provenance relationships and associated restrictions must be preserved. Renaming columns, hashing identifiers, or moving data to an analytics warehouse does not automatically create a new permitted purpose.

## 6. Enforcement at data read and usage points

### 6.1. Select the projection before loading data

An API might return only four fields, yet internally load the entire customer profile, write it to debug logs, and only then strip excess fields. That approach still creates unnecessary data usages and copies outside the required scope.

Repositories or data access layers should be designed around approved projections for each action. Avoid `SELECT *`, serializing full entities, or passing entire profiles to another service hoping the receiver will filter them.

Illustrative flow:

```text
Authenticate actor and workload
Load and verify case and object relationships in the actual tenant
Map action to the flow's permitted purpose
Evaluate policy and obtain the permitted data scope
Query the corresponding projection, keeping necessary object/state conditions
Put only that projection into output intended for permitted recipients
Audit the decision identifier without logging full private data
```

Separating a module into layers does not guarantee safety on its own. Call paths that bypass the policy layer or use generic repositories to fetch broader data must be prevented. Database account permissions, export permissions, and data warehouse access must also be restricted in alignment with the architecture.

### 6.2. Querying by verified support context

Suppose the model links a case to a specific order and shipment. The example policy allows only the assigned agent to view delivery context while the case is open or in progress.

```sql
SELECT
    o.order_id,
    s.delivery_status,
    s.delivery_city,
    c.contact_route_ref
FROM support_case c
JOIN orders o
  ON o.tenant_id = c.tenant_id
 AND o.order_id = c.order_id
JOIN shipment s
  ON s.tenant_id = c.tenant_id
 AND s.shipment_id = c.shipment_id
 AND s.order_id = o.order_id
WHERE c.tenant_id = :tenant_id
  AND c.case_id = :case_id
  AND c.assigned_agent_id = :actor_id
  AND c.case_type = 'DELIVERY_EXCEPTION'
  AND c.status IN ('OPEN', 'IN_PROGRESS');
```

`:tenant_id` and `:actor_id` must come from the verified identity and server-permitted scope, not arbitrarily from the request. `:case_id` may be chosen by the client, but it must be safely bound and must return data only when all related conditions match together.

The query enforces part of row- and field-level control; it does not replace checking whether the purpose is active, workload authorization, timing conditions, or recipients. If the product provides supervisory access for someone not directly assigned, an explicit policy branch must be designed rather than dropping the assignment condition for all callers.

If a case can be closed or reassigned between the check and the read, critical conditions must be checked inside the query or protected by an appropriate consistency mechanism. Checking once in the controller and then reading via a query without object constraints can create a race window.

### 6.3. Restrict both the action and output content

A contact reference avoids exposing raw phone numbers, yet it can still be abused to send advertisements labeled as “support.” A contact endpoint needs additional checks:

- The case and actor remain eligible.
- The purpose permits the notification-sending action at the current step.
- The recipient is resolved from an authoritative business object.
- The template, channel, and parameters are within permitted scope.
- Frequency and idempotency prevent duplicate notifications beyond commitment.

For example, use a managed delivery-incident notification template with constrained parameters instead of letting the caller pass an arbitrary phone number and free-form content. Technical controls narrow misuse; content or scenarios needing business review must still go through the appropriate workflow.

View permission does not create permission to send, export, or change recipients. An export approval must explicitly bind the dataset, purpose, action, row scope, fields, and destination. If key attributes change after approval, policy re-evaluation is required.

### 6.4. Caches must not be shared across scopes

A cache key containing only `customer_id` can cause a projection meant for a broadly privileged caller to be returned to a narrowly privileged caller. Caches of data usage results must be scoped appropriately to tenant, object, projection, and attributes determining the output.

Cached data and data usage permission are two different things. Even if data is fresh, case assignment or purpose status may have changed. Do not treat a cache hit as proof that the current caller still has access.

If permissions are cached, an expiration, invalidation, and impactful-change handling policy is needed. Where rapid revocation is required, a simple TTL may not meet the necessary validity boundary. The product's consistency level must be stated and enforced properly.

## 7. Preserving purpose across workflows, jobs, and retries

### 7.1. Context must follow the entire lifecycle

A task may pass through steps: request → authorization check → approval → queueing → result generation → delivery or download. Being permitted at the request step is not enough to infer that every later step is permitted.

Minimal job information may include:

```json
{
  "job_id": "job-504",
  "tenant_id": "tenant-demo",
  "purpose_code": "DELIVERY_EXCEPTION_SUPPORT",
  "action": "SEND_DELIVERY_EXCEPTION_NOTICE",
  "context_id": "case-813",
  "context_version": 8,
  "order_id": "order-781",
  "recipient_ref": "contact-route-611",
  "template_id": "delivery-exception-notice",
  "template_version": 3,
  "accepted_policy_version": "delivery-support-6",
  "accepted_decision_id": "decision-304"
}
```

These fields must be established by an authoritative component. Consumers need to verify the job source and executing workload; do not trust message contents merely because they arrive via an internal queue.

Prefer carrying necessary identifiers rather than packing the entire personal profile into the message. If sensitive data must be stored for processing, appropriate access scope, retention limits, and storage protection are required; message encryption does not replace purpose enforcement at the consumer.

### 7.2. Re-checking at the point of use

Before building content or sending a notification, the worker must evaluate whether policy-required conditions still hold at execution time:

- Is the case still open and still linked to the right object?
- Is the purpose suspended or retired?
- Are the recipient, channel, and template still within permitted scope?
- Have relevant authorization conditions changed?
- Does the approval still match the execution scope?

If the case has closed, the job may need to be canceled or moved to review; do not relabel it to another purpose just to finish sending. A valid case-closure notification flow, if any, must be defined by a separate policy tailored to that action.

For certain already-accepted tasks, the product may specify continuing execution after a state change. This must be explicitly defined per effect type, not inferred from the fact that the job is already in the queue.

### 7.3. Avoiding the gap between check and effect

A worker might check that the case is still open, and then the case closes before the worker sends the notification. To maintain tight validity boundaries, effect acceptance must coordinate with relevant state changes or revocations.

Transactions, versions, operation states, or an appropriate coordination protocol may be used. For external effects, performing an internal check followed by a network call still leaves a boundary that must be designed for. Version tokens only help if the executing component genuinely checks and rejects invalid versions per protocol.

A notification already handed off to a provider may not be recallable. Therefore, you must define which point counts as committed usage, from which point policy changes take effect, and how in-flight work is handled. Do not claim instant global revocation just because a status column was updated.

### 7.4. Idempotency only protects against duplicate effects within a defined scope

An idempotency key for a notification may be scoped by tenant, action type, case, source event, and normalized recipient. On retry, check a fingerprint to detect changes to significant payload fields.

Purpose also needs to be bound to the operation so results are not cross-returned between two flows. However, adding purpose to the key does not grant permission for that purpose. A caller changing `DELIVERY_EXCEPTION_SUPPORT` to `PROMOTIONAL_OUTREACH` must still pass through the corresponding authorization decision and policy.

If the first send succeeded but the response was lost, a retry must look up the operation and reconcile the result rather than sending again. Permission to read the operation result must also be checked; a key is not a license to read data.

## 8. Further use, derived data, and receiving systems

### 8.1. Reuse must be evaluated before implementation

A team might want to use support data for behavioral analytics, model training, or selecting customers for a campaign. This is a usage request that must be evaluated against the corresponding purpose, dataset, and conditions.

Questions to answer:

1. What is the specific new task, and who is accountable for it?
2. Which data is truly needed, including data that can be inferred through combination?
3. Does existing policy permit that usage, or is a new decision needed?
4. Which person or system will receive the data, outputs, and derived data?
5. How are timing, choice, retention, and decommissioning conditions enforced?
6. Can less granular data or appropriate aggregates be used instead?

Do not solve these questions by adding a new enum value and granting access to every service account. The purpose catalog and technical implementation must both reflect the approved decision.

### 8.2. Copies and inferred data also need usage scope

Commonly overlooked places include:

- Data warehouses and per-user summary tables.
- Export files, email attachments, and shared folders.
- Search indexes, caches, and reporting replicas.
- Embeddings, classification labels, or scores derived from profiles.
- Payloads sent to external analytics tools or AI services.
- Production data copied to development or testing environments.

Every transfer path must define its purpose, data, recipient, retention period, and downstream usage rights. Passing through an intermediate service does not strip the restrictions of the source data.

If a downstream service receives support data and enriches marketing profiles with it, proper checking at the initial support API has not protected the full flow. Usage contracts, workload permissions, and egress points must be governed on the receiving side as well.

### 8.3. Hashing, pseudonymization, and aggregation do not automatically eliminate risk

Hashing emails or replacing customer IDs with another code may reduce direct exposure, yet the data may still be linkable to an individual through other sources. Do not assume data is anonymous simply because clear names or phone numbers are absent.

Aggregated data can also disclose information when groups are too small or when multiple overlapping queries allow back-inference. Data characteristics and outputs must be evaluated under policy before considering them eligible for broader use.

This does not mean every derived dataset must keep the exact same rule set as the source data. It means relaxing restrictions requires an evaluative basis, not merely a technical transformation labeled “anonymize.”

### 8.4. Historical data lacking purpose

When legacy systems did not record collection context or usage conditions, do not backfill the broadest purpose just to push a migration through. You can classify it into a verification-needed state, map its sources, and allow flows that prove eligibility.

For sensitive uses where conditions cannot be determined, an explicit handling decision from the policy owner is required. An `UNKNOWN` state must not silently equate to `ALLOW_ALL`.

## 9. Expiration, retention, and usage evidence

### 9.1. Separating retention rights from usage rights for a purpose

A record may need to be retained under multiple established policies. When the support purpose ends, the data may still be kept for another permitted purpose, but that does not grant permission to keep using it for support or arbitrary promotions.

Conversely, a purpose ceasing to be active does not mean every copy must be deleted immediately without considering still-applicable retention policies. The system needs to know which data is kept for which reason, who can access it, and for which actions.

Different usage rights must be distinguished at the policy layer. A `retained=true` flag cannot express who may read, export, or use the data to make decisions.

### 9.2. Data in jobs, files, and copies

Policy-driven decommissioning or deletion workflows must account for pending jobs, generated files, caches, indexes, and downstream copies. Marking a source row as no longer usable will not automatically update every copy if the architecture lacks mechanisms to propagate and enforce the change.

For export files, check permissions both at creation and when granting download access. Time-limited signed URLs may remain usable until expiration unless the system has a dedicated revocation mechanism. Files already downloaded externally cannot be treated as revoked simply because the link was disabled.

Backup policies must define lifecycle handling and restoration procedures. Avoid letting a restore return retired data or usages to a permitted state without a step that re-applies relevant decisions.

### 9.3. Auditing needs sufficient evidence and minimal data

A data usage record should indicate:

- Who and which workload executed it, in which tenant.
- Purpose, action, object, and business context.
- Policy version, allow/deny decision, and reason codes.
- Projection or data group used, recipient, and execution outcome.
- Request, operation, or job IDs to link the processing chain.

There is no need to put full phone numbers, addresses, or private content into the audit log to prove they were read. If detailed evidence is needed, store it under a separate access-controlled mechanism with appropriate retention.

Audit logs are also data with a usage purpose. Someone authorized to view audit logs is not implicitly authorized to extract information from them for another purpose. Debug, tracing, and telemetry pipelines must avoid accidentally becoming unmanaged copies of customer profiles.

## 10. Administrative permissions and controlled exceptions

### 10.1. Policy management permission differs from data usage permission

Someone authorized to edit the purpose catalog does not automatically have permission to read all data under those purposes. Someone authorized to export also cannot unilaterally approve a new purpose for data.

Sensitive operations such as expanding a projection, adding recipients, re-enabling a suspended purpose, or changing expiration rules must be controlled. For high-impact changes, policy may require independent approval and review evidence before activation.

Admin paths, internal tools, and service accounts must enforce the same corresponding limits. A tightly locked-down public API can still be bypassed if an internal dashboard allows exports using an unrestricted service account.

### 10.2. Exceptions need scope and lifecycle

An emergency situation may require additional access under an established process. Exception decisions should be tied to a record, actor, data type, action, specific purpose, expiration, and audit trail.

Do not use a generic flag like `skip_privacy_check=true` that callers can send themselves. If an emergency access mechanism exists, the server must verify activation authority, usage conditions, and the bounds of the mechanism itself.

An exception for investigating an incident also does not grant permission to copy data to personal devices, send it through unapproved channels, or use it after the investigation ends. Every output must still fit the granted scope.

### 10.3. Limits of technical controls

A system cannot read the true intent inside a person's mind from a purpose code alone. Someone with a valid case could still attempt to misuse information they have viewed. Therefore, verifiable context, data minimization, output limits, auditing, and behavioral review processes must be combined.

Database accounts with broad read privileges or privileged infrastructure access paths can bypass application controls. Those paths must be identified, least-privileged, and monitored appropriately. Do not describe controller checks as a guarantee over every data access path in the organization.

## 11. Case study: delivery support does not become a promotional list

### 11.1. Context and rules

Agent `agent-17` in `tenant-demo` is assigned case `case-813` to handle a failed delivery for order `order-781`. The original contact number resides in the logistics system; the support screen receives only required delivery data and `contact_route_ref` if the handling step permits contact.

Rules of the illustrative product:

1. Purpose `DELIVERY_EXCEPTION_SUPPORT` may be used only while the case is open or in progress and the assignment remains valid.
2. The view action returns only the specified projection, not the entire customer profile.
3. The contact action uses a server-resolved destination route and an approved template for delivery exceptions.
4. Support permission does not include exporting contact lists for promotional campaigns.
5. An uncommitted support notification job must re-evaluate case conditions at execution time per the product's protocol.

### 11.2. Timeline

| Time | Request or event | Expected decision |
| --- | --- | --- |
| 09:00 | Agent opens delivery context for assigned case | Allow exact projection and record decision |
| 09:01 | Client adds field list including email, phone number, and full address | Do not expand projection based on arbitrary client selection |
| 09:02 | Caller uses support permission to invoke campaign list export | Deny because action, purpose, and recipient are outside granted scope |
| 09:02:30 | A valid incident notification is accepted for asynchronous processing | Store operation, context, and required template info |
| 09:03 | Case is closed before notification is committed for sending | Job's data usage conditions must be re-evaluated |
| 09:04 | Worker begins processing the pending notification | Cancel or route to review per policy; do not send using stale context |

If the caller switches the purpose header to `PROMOTIONAL_OUTREACH`, the server must not infer they have campaign permission. The support endpoint may reject the mismatched context; the campaign endpoint must enforce policy and permissions specific to the campaign flow.

If the product later wants to send legitimate promotions, it must evaluate the campaign, recipients, contact channel usage conditions, and data permitted for that purpose. Do not reuse a denied export by renaming the file or calling it a “support notice.”

### 11.3. Verification evidence

Both data and effects must be checked:

- The support query does not load fields outside the permitted projection.
- Responses, caches, and logs do not contain copies of the full contact profile.
- Out-of-scope exports do not create files, download links, or downstream jobs containing data.
- Jobs running after case closure do not send new notifications using stale context.
- Audit records link actor, case, purpose, policy version, operation, and denial/cancellation reasons.

An HTTP 403 from one endpoint is not enough to prove the whole chain is safe. An export task might have been queued before returning the error, or a file created even though the link was not returned. Verification must reach the points where data is read, stored, and sent externally.

## 12. Testing logic abuse scenarios

### 12.1. Scenario matrix

| Scenario | What to verify |
| --- | --- |
| Caller inserts a valid purpose in a header | No access without server-verified context and scope |
| Case belongs to another user or tenant | No data returned and no private context leaked outside authority |
| Self-creating a ticket and attaching an arbitrary object | Case creation rules and object relations prevent fabricating context |
| Agent has right role but is not assigned | Denied unless a policy-permitted permission branch applies |
| Case closed or reassigned | New access follows current state and relationships |
| Purpose in `SUSPENDED` or `RETIRED` state | No new usages generated violating state transition rules |
| Client requests extra fields outside projection | Does not load or return broader data merely because client asked |
| Recipient or channel changed after approval | Scope change detected and re-evaluated/re-approved when required |
| Using contact route to send promotional template | Does not turn support contact permission into campaign usage permission |
| Calling bulk or export API instead of view API | Enforces corresponding permissions, purpose, and output limits |
| Cache populated under broader permission or projection | Does not return broader data to narrower-privileged caller |
| Job replayed or consumer retried | No duplicate effects; required checks at usage time are not skipped |
| Authorization conditions change while job is pending | Job follows policy to re-evaluate, cancel, or route to review |
| Same key with changed purpose, data, or recipient | Conflict detected per contract; changing keys does not grant permission |
| Downstream service asserts a different purpose | Only context and permissions actually granted to that workload are accepted |
| Historical data with `UNKNOWN` purpose | Does not default to allowing every purpose |
| Export created before losing permission prior to download | Re-checks permission at download point per stated contract |
| Contact number written to debug log | Out-of-scope data copies controlled or detected |
| Hashing customer ID before sending to analytics | Usage conditions and data linkability still evaluated |
| Calling admin API to self-expand purpose | Proper policy management permission, scope, and approval enforced |

### 12.2. Verify effects, not just responses

For denied cases, verify that no out-of-scope data appears in related responses, files, messages, caches, or logs. For asynchronous tasks, use a mock receiving system to count and inspect exactly what data was transferred.

For concurrent state-change cases, use synchronization points to control ordering between case closure, authorization evaluation, and effect acceptance. Testing must identify the product's commitment boundary to distinguish a legitimately accepted effect from a new usage after conditions no longer hold.

Valid flows must also be tested: assigned agents can view necessary data, valid jobs use the right template, retries do not cause duplicate effects, and users are not forced to provide unnecessary data to complete business tasks.

### 12.3. Design smells to review

- `purpose` appears in logs, but the repository neither accepts nor enforces the corresponding scope.
- Endpoints allow choosing a purpose freely without verifying business context.
- A single DTO or event containing the full profile is reused for every purpose.
- All service accounts share a single broadly privileged database account.
- Jobs hold personal payloads long-term without tying them to current usage conditions.
- Administrators have a “bypass privacy” button with no scope or time limit.
- Exports, debug pipelines, and warehouses are omitted from the catalog of data usage paths.

These signs help prioritize deeper inspection; the mere presence of a field or class name in code does not prove the mechanism is right or wrong. Conclusions must be based on execution paths and actual effects.

## 13. Self-check questions

**Can a user with a support role read all customer data to do their job?**

No. The right object, context, purpose, action, and permitted data scope are all required. Role is only one part of the decision.

**Why is an `X-Purpose` header insufficient as proof?**

Because it can simply be a caller assertion. The server must verify purpose via permitted flows and authoritative context such as case, assignment, state, and object relationships.

**Is a single consent flag enough for every data usage?**

No. Authorization conditions must be interpreted per corresponding purpose, scope, and policy. A generic flag cannot represent differences across actions, data, channels, recipients, and time.

**If the response masks the phone number, does the flow satisfy purpose limitation?**

Not necessarily. Raw data may still have been loaded, logged, cached, or sent to another service outside scope. The entire read and usage path must be checked.

**Does idempotency make an out-of-purpose send valid?**

No. It only controls duplicate effects per contract. A notification sent strictly once can still have the wrong purpose or wrong recipient.

**Once a case closes, must all case data be deleted immediately?**

Do not jump to that conclusion. Continued usage rights for support and other retention policies must be evaluated separately. Retaining data also does not imply permission to use it for a new purpose.

**When can we say purpose limitation is technically enforced?**

When purpose decisions are bound to verified context, row/field/action/recipient scopes are upheld at usage points, state changes are handled under explicit contracts, and tests verify both legitimate access and misuse paths across the relevant processing chain.
