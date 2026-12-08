# Confidentiality of business data

An employee may be allowed to view an order but not its cost price. A supplier may view their own quotes but not a competitor's quotes. An approver may read records assigned within a department, but not download all records of the organization.

In all three scenarios, the account is authenticated and the data-reading functionality may work properly from a technical standpoint. The security issue lies in whether information reaches the right actor, within the right scope, at the right level of detail, and at the right time.

In the **Security Objectives** chapter, this lesson examines confidentiality from the perspective of protecting business logic. The goal is to translate the requirement "do not leak data" into concrete access policies, business invariants, and test cases for APIs, approval workflows, reports, exports, caches, and logs.

## 1. Confidentiality is controlling information disclosure

**Confidentiality** is the property of protecting information from being disclosed to unauthorized actors according to the system's policy. An actor can be a user, a partner organization, an integrated application, a background job, or an operations staff member.

Confidentiality does not merely mean "outsiders cannot read the database." It also covers cases such as:

- A user belonging to organization A cannot read orders belonging to organization B.
- A buyer sees the selling price applicable to them, but does not see the internal cost price.
- An approver only sees records within the scope of their assigned work.
- An unpublished quote does not appear in reports or search results for subjects not yet permitted to view it.
- Protected content is not written to logs, notifications, or downloadable files that have a broader access scope than the data source.

Information does not need to be a password or personally identifiable information to require protection. Negotiated prices, profit margins, payment terms, credit limits, revenue forecasts, partner names in an undisclosed deal, and internal approval comments can all be business-sensitive.

### 1.1. Distinguishing from integrity and availability

| Objective | What is protected | Example violation in business operations |
| --- | --- | --- |
| Confidentiality | Who knows or can infer which information | A buyer reads the cost price or another customer's order |
| Integrity | Whether data and decisions can be altered without authorization | A buyer modifies the total amount or marks an order as approved themselves |
| Availability | Whether legitimate actors can use the functionality when needed | An export job consumes resources and prevents users from opening orders |

These objectives can be interrelated. If one customer's negotiated price is exposed, others may use that information to abuse promotional programs or cause commercial harm. Even so, read access control and write access control still need to be modeled separately.

Data encryption helps protect confidentiality across specific boundaries, such as in transit or at rest on storage devices. Once the application decrypts the data and returns it to the wrong account, a disclosure flaw still occurs.

## 2. Running example: purchase order management platform

Suppose a platform serves multiple organizations. Each organization has buyers, approvers, and finance staff. The system also stores internal commercial information for operational purposes.

An order may contain:

```text
Identifiers: order ID, organization, buyer, department.
Content: products, quantity, selling price, total amount, currency.
Internal commercial: cost price, profit margin, negotiation notes.
Approval: assigned approver, status, internal comments.
Payment: payment obligation, transaction reference, supporting documents.
Documents: quotes, contracts, invoices, and attachments.
```

For analysis, this lesson uses the following illustrative policy:

| Actor | Readable data in the example | Restricted scope |
| --- | --- | --- |
| Buyer | Their own order details, selling price, status, and shared documents | Cannot see cost price or internal notes |
| Approver | Content needed for decisions on assigned records | Does not automatically have access to all records in the organization |
| Finance staff | Payment data needed for assigned work | Does not automatically have permission to read all commercial notes |
| Costing staff | Granted commercial fields within their assigned scope | Does not implicitly have access to other organizations |
| Export job | Records and fields permitted by policy for export | Does not use the broad privileges of a background account to expand the requester's scope |

This is an explanatory policy, not a mandatory model for every enterprise. What matters is learning how to state and enforce boundaries. Having the same role name across two systems does not guarantee they carry the same permissions.

## 3. Classifying data to decide how it is handled

If every field is treated simply as "order data," implementers easily end up returning the entire entity or allowing a role to read everything. Classification helps bind each information group to specific access decisions and disclosure channels.

| Data group | Examples | What needs to be clarified |
| --- | --- | --- |
| Publicly disclosable by policy | Published product catalog, public list prices | Is it published yet; does it depend on market or time? |
| Organization-internal only | Internal workflows, department codes, operational reports | Who belongs to the organization and work group allowed to view it? |
| Related parties only | Purchase orders, contracts, private quotes | Which relationship to the object grants read access? |
| Business-sensitive | Cost price, limits, approval comments, pricing strategy | Which role or purpose genuinely needs each field? |
| Secrets for access or integration | Tokens, API keys, service credentials | Which service needs to use them; can showing them to humans be avoided? |

The labels above are examples for policy design, not a legal classification system. Labels must be accompanied by handling behaviors—such as which fields are returned via API, exported, cached, or logged.

The same value can carry different sensitivity levels depending on context. A supplier's name in a public directory may not be confidential; the fact that this supplier is participating in an undisclosed deal may be information requiring protection.

Derived data also needs classification. A dashboard that contains no customer names but displays the exact revenue of a segment with only one customer can reveal that customer's revenue almost directly.

## 4. Turning requirements into business invariants

A requirement such as "keep customer data confidential" is not enough to determine how queries, DTOs, and tests should be written. Testable conditions need to be articulated.

| Code | Confidentiality invariant | Example violation |
| --- | --- | --- |
| C1 | An actor can only read records within the organization and object scope permitted by policy | Changing `orderId` and reading another organization's order |
| C2 | Responses only contain fields permitted for the current actor and action | A buyer receives `costPrice` even though the UI does not display it |
| C3 | Status and publication timing properly restrict readability | A draft quote appears in search before publication |
| C4 | Lists, aggregations, and metadata do not expose information beyond policy | The detail API blocks an order, but a count API reveals that order |
| C5 | Copies via exports, caches, logs, and notifications have appropriate protection policies | A CSV contains internal fields, or cache returns data across two accounts by mistake |
| C6 | Permission changes take effect according to the defined revocation boundary | A user removed from a group can still download new reports via a path that skips permission checks |
| C7 | Intermediary jobs do not use their privileges to expand the requester's read permissions | A worker exports all data because it uses a database account with broad privileges |

C6 needs a clear boundary. For example: "new permissions must apply to every download through the application after the permission update completes." If permission caching for a period is accepted, the delay window and affected actions must be explicitly specified.

Revoking permissions does not make users forget data they have already viewed and does not automatically delete files they downloaded earlier. Technical policy must define what the system still controls: subsequent accesses, data exports, or downloads.

## 5. Read permission is a relationship among actor, object, field, and context

One way to express a permission decision is:

```text
Disclosure allowed
= valid actor
  AND permitted to perform the action
  AND object is within scope
  AND data field is permitted
  AND state, timing, and relationship conditions are valid.
```

Logging in only satisfies part of the first condition. Broad roles such as `MANAGER`, `APPROVER`, or `FINANCE` do not by themselves answer what the scope is for each individual order.

### 5.1. Organization scope must not be taken from client claims

A request may send:

```http
GET /api/orders/ORD-2048?tenantId=organization-b
```

`tenantId` here is client-supplied data. The server must verify that the caller is authorized to act in that organization, or determine the organization itself from an authenticated and verified context.

If the application supports users belonging to multiple organizations, selecting the active organization still needs to be checked against actual membership and permissions. One should not assume that any `tenantId` attached to a request is trustworthy.

### 5.2. Being in the same organization does not mean reading every object

A buyer may only be allowed to read orders they created. An approver may only be allowed to view records assigned within a department. Support staff may only have temporary access to a specific case.

These relationships require authoritative data or rules on the server. An `ownerId`, `assigneeId`, or `departmentId` from a request does not itself establish an authorization relationship.

### 5.3. Read access to an object does not imply all fields

It is necessary to distinguish:

- **Object-level permission:** is the actor allowed to see this order?
- **Field-level permission:** if allowed to see the order, are they allowed to see the cost price or internal comments?
- **Action-level permission:** does being allowed to open individual orders mean being allowed to export tens of thousands of orders?

The export action may require a separate permission because it increases the volume of information leaving the system. However, export permission does not automatically override object-level and field-level restrictions either.

### 5.4. Business state can determine read permission

For example, a draft quote is only for the person in charge; an issued quote is shared with the corresponding customer. Internal comments do not necessarily become public just because the quote has been issued.

When state changes occur, visibility changes must also be reviewed. An approval flow that checks write permissions properly but accidentally publishes a document to the wrong party can still breach confidentiality.

## 6. Enforcing read scope directly in the query path

Consider an error-prone implementation pattern:

```text
Look up order by orderId only
→ pass entity to JSON serializer
→ UI hides unnecessary fields itself.
```

This design makes it easy both to miss object-level checks and to include sensitive fields in the response. Hiding a field in the UI does not prevent users from reading the response using network tools or another client.

A clearer design is to select the return data type according to the business use case and query within the permitted scope.

### 6.1. Illustrating a buyer-specific read path

In this example, a buyer is allowed to view the order number, status, total selling price, and currency of orders they own within the currently authorized organization. They are not allowed to view the cost price or internal notes.

The following Java snippet illustrates the service contract; the repository and data types must be implemented according to the actual application. `AuthenticatedActor` must come from the server's authentication context, including the verified active organization.

```java
public record BuyerOrderView(
        UUID id,
        String orderNumber,
        OrderStatus status,
        BigDecimal total,
        String currency) {
}

public BuyerOrderView getBuyerOrder(
        AuthenticatedActor actor,
        UUID orderId) {

    return orderReads.findBuyerView(
                    actor.tenantId(),
                    actor.userId(),
                    orderId)
            .orElseThrow(OrderNotVisibleException::new);
}
```

A corresponding query might be:

```sql
SELECT o.id,
       o.order_number,
       o.status,
       o.total,
       o.currency
FROM orders o
WHERE o.tenant_id = :actorTenantId
  AND o.buyer_user_id = :actorUserId
  AND o.id = :orderId;
```

Parameters must be bound using the data access library's parameterized query mechanism. The column list is server-defined, not an arbitrary SQL string taken from the client.

This design enforces two distinct boundaries:

1. The `WHERE` clause restricts which records are read.
2. The `SELECT` list and DTO restrict which fields are returned.

This example applies only to the buyer read path under the stated policy. An approver read path needs appropriate assignment scoping; a finance staff read path needs its corresponding policy. One should not add a broad condition simply because a user holds a general role.

### 6.2. Explicit DTOs help prevent unintended disclosure

If an API returns an entity directly, a newly added field such as `internalMargin` may end up serialized after being added to the persistence model. A DTO or projection with an explicit field list helps control the output contract and how it evolves.

DTOs do not replace authorization. A DTO containing appropriate fields but fetched from the wrong order still violates C1. Conversely, querying the right order with a DTO that includes an unauthorized cost price still violates C2.

If an API supports field selection, relation expansion, or flexible querying, those options must still be validated against the list of fields, relations, and scope the actor is permitted to access.

### 6.3. Apply scope to lists before pagination and aggregation

A list API should not fetch a page of everyone's data and then drop unauthorized rows in memory. That approach can break pagination, leak counts, or pass data through components that have no need to see it.

The permitted scope should be applied before pagination, row counting, or data aggregation. If an aggregation policy allows a broader scope than reading individual records, that policy must be defined separately and checked for corresponding inference risks.

Nested relationships also need verification. Being allowed to view an order does not mean being allowed to read the creator's full profile, customer history, or documents from other orders via links in the response.

## 7. Read channels that are easily overlooked

Protecting the `GET /orders/{id}` endpoint does not cover every possible data disclosure path. Data must be traced across every channel that can return information or create copies.

| Channel | Leakage example | What must be enforced |
| --- | --- | --- |
| Search, autocomplete | Typing a company name returns partners from another organization | Filter by scope before generating suggestions |
| List API | A list includes orders outside the department | Apply the exact read scope, including pagination and total counts |
| Detail API | Changing an object ID reveals another order | Check permissions on every individual object |
| Reports, dashboards | Total amount includes transactions the user is not allowed to know about | Appropriate aggregation and anti-inference policies |
| CSV, Excel, PDF exports | Exporting an extra cost-price column hidden on screen | Separate policies for records, columns, and export actions |
| Attachments | Downloading a contract via file path without checking the parent order | Check permissions on the file and corresponding sharing relationship |
| Notifications | Sensitive content appears in a notification sent to an overly broad group | Select the right recipients and permitted level of detail |
| WebSockets or event streams | A user continues receiving updates after losing permissions | Restrict subscriptions and check permission validity as designed |
| Batch APIs | Mixing an out-of-scope ID into a valid list | Check every object; error policies must not leak data |
| Admin and integration tools | Broad technical privileges used to return data to the wrong person | Identify actor, purpose, and access scope of each path |

Metadata can also be sensitive: filenames, document sizes, order counts, customer IDs, or the mere existence of a deal. Protection policies must state the acceptable level of disclosure rather than only stripping the main body content.

## 8. Protecting exports and downloaded files across their lifecycle

Exports are often split into multiple stages:

```mermaid
flowchart LR
    A[User requests export] --> B[Check permissions and scope]
    B --> C[Background job generates permitted data]
    C --> D[Store file with appropriate access scope]
    D --> E[Check download conditions]
    E --> F[Deliver file to authorized actor]
```

### 8.1. Workers must not become read privilege-escalation paths

Background jobs may use a technical account that reads multiple tables or multiple organizations. Those technical privileges are for execution, not permission to disclose data to the export requester.

An export request should record the requesting actor, organization, approved query scope, and type of data to export. The worker must apply the defined policy to produce the exact set of records and fields, rather than directly trusting `tenantId` or a column list in the job payload.

If policy requires permission revocation to apply to subsequent exports or downloads, permissions must be re-checked at execution time and download time. The fact that a user had permission when clicking the button does not guarantee they still have permission when the file finishes later.

If business requirements allow creating a historical snapshot with its own validity, permissions on that snapshot must be clearly defined. One should not accidentally turn every exported file into a permission-exempt copy simply because the source data was once accessible.

### 8.2. Completed files still need access policies

Read permissions must be considered for job status, filenames, completion notifications, and file contents. Being able to guess a `jobId` or `fileId` must not be enough to download data.

Permissions can be checked at an application download endpoint that then streams the file to the user. With pre-signed URLs to object storage, whoever holds the URL can typically use it within the scope and lifetime allowed by the signature; sharing, expiration, and revocation must be managed appropriately.

If the business requirement is to check current permissions on every download, a direct URL that remains valid after the user loses access may not satisfy that requirement. A mechanism that passes through a permission check or a corresponding revocation capability in the storage system must be chosen.

Hard-to-guess paths and pre-signed URLs are useful mechanisms in appropriate designs, but they do not by themselves replace deciding who is allowed to receive the file.

### 8.3. Minimize scope and lifetime of copies

Files should contain only the data necessary for the export purpose and have an appropriate retention period. Temporary copies created during generation, failed files, and copies stored in intermediate locations must also be managed.

Once a file has been delivered to a user, it sits outside many of the application's revocation controls. This makes it essential to control the export decision, column scope, and record scope from the very start.

## 9. Caches, logs, and notifications can bypass API controls

### 9.1. Caches must reflect the authorization decision context

Suppose the application caches responses under the key:

```text
order-detail:ORD-2048
```

A costing staff member opens the order first, and the response includes internal commercial fields. Then the buyer opens the same order and receives the cached response. The database query may have been properly protected, yet the cached response still leaks data.

Cache design must clearly choose what data is cached and at what level. One can cache source data and then check permissions and build DTOs per reader, or cache responses only per genuinely equivalent sharing scope.

If responses are cached, keys and invalidation mechanisms must reflect the factors that alter visibility, such as organization, reader scope, projection type, and relevant state or policy version. Adding `userId` alone to the key may still fail to handle cases where a user has just had permissions revoked.

For HTTP caching, private data and intermediate proxies must be configured appropriately. Directives such as `private` or `no-store` address their respective caching behaviors; they do not replace authorization and do not prevent someone who already received the data from saving the content themselves.

### 9.2. Logs should not be full copies of requests and responses

Logging entire bodies may look convenient for debugging, but it can push negotiated prices, approval notes, supporting documents, or tokens into a system with a broader audience of readers.

An audit event may only need:

```json
{
  "event": "ORDER_READ_DENIED",
  "actorId": "user-17",
  "tenantId": "organization-a",
  "resourceType": "ORDER",
  "resourceId": "order-2048",
  "reasonCode": "OUT_OF_SCOPE",
  "correlationId": "request-8f31"
}
```

This example illustrates recording a decision trail without copying the order content. Identifiers and metadata inside logs themselves also need appropriate read permissions, retention periods, and usage scope.

Application logs, query logs, tracing, error-tracking tools, and integration logs must all be reviewed. Raw tokens, signed download URLs, or secret parameters should not be logged into channels that are easily copied.

### 9.3. Notifications should disclose only enough for the recipient

An email or push notification can reach a shared device or a wide recipient group. For sensitive data, a generic notification can be sent with a link requiring authentication and authorization when opened.

If a notification directly includes amounts, partner names, or comments, the recipient list and interpolated fields must comply with disclosure policy. The fact that the system sends notifications automatically does not make that content permissible to share.

## 10. Preventing indirect disclosure and data inference

Not returning a sensitive field still does not guarantee a user cannot infer it from other results.

### 10.1. Aggregations can expose individual objects

Suppose a report allows viewing total revenue across multiple filters. A user knows the total of a group containing A and B, and then obtains the total of A alone. The difference between the two numbers can reveal B's value.

Similarly, a dashboard for a segment with only one customer can reveal that customer's figures even without returning their name. Removing direct identifiers does not automatically make data unlinkable.

Depending on requirements, one can restrict filter dimensions, limit granularity, suppress small groups, round numbers, or control report access permissions. A single minimum-count threshold does not guarantee preventing all inference, especially when users can combine multiple queries or already know part of the data.

### 10.2. Error messages can reveal existence

If an API returns "order does not exist" for a random ID but "order belongs to customer X" for an out-of-scope ID, callers can use errors to confirm protected information.

The error contract must be chosen according to policy. Some systems use the same response for nonexistent and unauthorized resources; others allow disclosing existence while forbidding reading the content. Whichever approach is chosen, responses should not carry unnecessary information.

Differences in counts, response sizes, or response times can also serve as signals in some situations. These should be evaluated based on sensitivity and practical observability; unifying error codes alone does not prove all inference channels have been eliminated.

### 10.3. Partial masking has a limited purpose

Displaying part of an account number or truncating a name can reduce exposure on a specific screen. However, the data may still be identifiable when combined with other information.

If a user is not supposed to know a field at all, omitting the field from returned data is usually clearer than sending the real value and masking it on the frontend. When server-side masking is needed, it must be defined which parts the actor is allowed to see and whether disclosing those parts is acceptable.

## 11. Testing against disclosure policies

Confidentiality tests must inspect the actual data leaving the system, not just UI buttons or HTTP status codes.

A dataset should be prepared that clearly distinguishes scopes:

```text
Two organizations A and B.
Two buyers A1 and A2 in organization A.
One approver assigned only a subset of A's records.
One user authorized to view internal commercial fields.
Orders belonging to multiple owners, statuses, and document sharing levels.
Some internal fields containing marker values easily detectable in output.
```

Marker values used only in test data, such as `INTERNAL_MARGIN_TEST_ONLY`, help detect when a field leaks into a response, export, or log. They are not a protection mechanism in production environments.

| Scenario | Test action | Properties to verify |
| --- | --- | --- |
| Authorized access | A1 opens their permitted order | Contains required fields for functionality and no internal fields |
| Wrong organization | A1 requests an order belonging to B | Receives no content or metadata beyond policy |
| Wrong owner | A1 requests an unshared order belonging to A2 | Same organization does not bypass object-level restrictions |
| Wrong field | Buyer requests `costPrice` or internal relations | Field is not returned, even via expansion options |
| List and search | A1 searches by ID or name in another scope | Results, suggestions, and counts do not leak beyond policy |
| Unpublished state | Unauthorized user searches for a draft quote | Cannot be read via detail, list, or reports |
| Export | Buyer exports orders | Record set and columns match scope; file and job are protected |
| Attachments | Change `fileId` or use another order's path | Download permission is bound to the document and valid sharing relationship |
| Cross-actor cache | Broad-privilege user reads first, narrow-privilege user reads second | Second user's response contains none of the first user's data |
| Permission revocation | Remove user from scope and access again | Behavior matches defined effectiveness boundary, including caches and downloads |
| Slow job | Permissions change while export is queued | Worker and download step behave according to published policy |
| Logs and tracing | Invoke success, denied, and error flows | No data or secrets logged beyond intended purpose |
| Aggregation | Combine filters or small groups | Does not exceed disclosure level permitted by reporting policy |

### 11.1. Check output contracts instead of only searching for one forbidden field

One can assert the set of allowed field names in DTOs and nested structures. This helps catch when a new field accidentally appears, rather than only blocking already-known field names.

Beyond field names, values must be verified as belonging to the right object. A response containing only valid field names is still wrong if `total` or a document name comes from another organization's order.

### 11.2. Test multiple execution paths for the same data

An invariant should be verified across detail APIs, lists, exports, reports, and files if those channels coexist. Bugs often appear when each feature re-implements its own version of authorization conditions and one version misses a restriction.

Unit tests are suitable for permission decision functions and projection rules. Integration tests must verify that queries apply the right scope. API-boundary tests check identity, serialization, error codes, and client-controllable options. Asynchronous flows need testing across job creation, execution, and result download.

A real third-party system is not required to test every condition; test environments or mock components where outbound data can be observed can be used. What must be demonstrated is that information reaches only the right actors according to policy.

## 12. Useful mechanisms that are not sufficient on their own

| Mechanism | What it helps with | What still remains to be solved |
| --- | --- | --- |
| Authentication, valid tokens | Identifies the actor within the authentication boundary | Permissions for specific organization, object, field, and action |
| TLS | Protects data in transit between the respective endpoints | Does the application return data to the wrong person? |
| Encryption at rest | Reduces disclosure when stored data is accessed within the relevant threat model | Who is permitted to ask the application to read and decrypt data? |
| UUIDs or unguessable IDs | Reduces ability to guess resource IDs | Is someone who already knows the ID allowed to read it? |
| Hiding fields in UI | Adjusts presentation | Does the response or file still contain the real data? |
| DTOs | Clarifies the data field contract | Is the data fetched from an in-scope object? |
| Pre-signed URLs | Grants scoped, time-limited access according to signature | Who receives the URL, can it be shared, and how is it revoked? |
| Audit logs | Supports tracing reads and denial decisions | Does it prevent unauthorized access and protect the logs themselves? |
| Rate limiting | Limits request rate or query volume | A single request may already disclose protected data |
| Transactions | Groups data operations and supports consistency per the chosen mechanism | Do authorization conditions and output data comply with policy? |
| Idempotency | Helps control repeated effects per contract | Is the stored response to be replayed properly permission-checked and isolated? |

Idempotency is especially prone to being viewed as relevant only to writes. If the system stores a response containing business data and replays it based solely on a caller-supplied key, it can still leak another actor's results. Idempotency records need appropriate actor scoping; when returning a stored result, the corresponding current access policy must be applied.

Similarly, transactions can help keep authorization data and read data consistent, but they do not create authorization conditions on their own. If permissions or states change concurrently, the system must define when the access decision takes effect and choose an enforcement mechanism matching that requirement.

## 13. Workflow for designing a business data read feature

For a new API or screen, one can follow this sequence:

1. **List information requiring protection:** include content, derived fields, metadata, and object existence if needed.
2. **Identify recipients and purposes:** what do buyers, approvers, finance, partners, or background jobs need to know to complete their work?
3. **Write scoped policies:** which actions are allowed, for which organizations and objects, in which states or timeframes?
4. **Select the minimal output contract:** DTOs, projections, nested fields, formats, and export permissions.
5. **Enforce on the server side:** obtain trusted identity, apply query scope, and control data before returning it.
6. **Trace all copies:** caches, logs, notifications, reports, exports, downloadable files, and integrated systems.
7. **Define permission changes:** revocation effect, handling slow jobs, caches, and remaining download links.
8. **Test adversarial actors and channels:** vary caller, organization, object ID, requested fields, state, and export paths.

A clear contract might state:

> Buyers receive only the order number, status, total selling price, and currency of orders belonging to themselves within a verified organization. Cost prices and internal comments do not appear in APIs, exports, or notifications intended for buyers. Every download through the application must apply the access scope in effect at the time of the download decision.

Confidentiality of business data is maintained when every disclosure path respects the same meaning of read permission. The decision point is which actor may know which information, about which object, in which context; encryption, authorization, projections, and testing must all serve that concrete policy.
