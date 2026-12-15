# Excessive data exposure

## 1. When an API returns more data than the caller is allowed to know

An API can properly authenticate the user, return the right resource, and produce completely valid JSON yet still leak data. The cause is that the response contains properties that are unnecessary or not authorized for disclosure to the caller in that situation.

**Excessive data exposure** is the condition where an API exposes more information externally than its contract and access policy permit. Exposed data can reside in the body, headers, download URLs, error responses, nested objects, or a rarely used endpoint variant.

For example, a customer is allowed to view their own order. The API returns wholesale cost, fraud-review notes, and internal payment-gateway data because the controller serializes the database object directly. The UI displays only order ID and status, yet the browser received all the rest.

The security goal needs to be translated into an explicit requirement:

> Each API representation must contain only the fields that the principal is authorized to read and needs for the defined function, including nested data and auxiliary response metadata.

To verify this requirement, you must know **who is calling**, **which resource is read**, **for what purpose**, **which fields are returned**, and **where enforcement runs**.

## 2. Distinguish resource read permission from property read permission

Permission to access an object does not automatically allow reading every property of that object.

| Question | Order example | Corresponding control |
| --- | --- | --- |
| Is the caller authenticated? | Request carries a valid user identity | Authentication |
| May the caller view this order? | Order belongs to the customer or granted support scope | Object, tenant, and relationship authorization |
| Which parts of the order may the caller see? | Customer sees status but not fraud-risk score | Property read authorization and response projection |
| Are allowed fields needed for this function? | Order list does not need full shipping addresses for every order | Purpose-based data minimization |

These questions are related but not interchangeable. Blocking access to another person's orders does not fix returning extra fields in the user's own order. Conversely, a DTO with only a few fields does not allow skipping object ownership checks.

Over-posting extra properties in requests, often described as mass assignment, sits on the inbound data path. This lesson focuses on the outbound data path. A system may need both controls, yet an input allowlist should not be treated as an output policy.

## 3. Why does filtering on the frontend not solve the problem?

Consider the flow:

```text
Database
    → internal object containing many fields
    → API serializes entire object
    → HTTP body reaches client
    → frontend renders only a few fields
```

The exposure boundary has already been crossed as soon as the body reaches the client. Users can inspect responses using developer tools, an HTTP client, or custom scripts. They are not constrained by what the UI chooses to render.

None of the following are data access controls:

- Hiding a table column or element with CSS.
- Omitting a UI button to view sensitive data.
- Sending sensitive fields and stripping them from the object in JavaScript.
- Using obscure property names.
- Base64-encoding a value before returning it.
- Assuming a mobile app is the only client able to call the endpoint.

Controls must live on the authoritative side producing the response, before data crosses the trust boundary. The frontend can handle presentation, but must not be the final decision-maker on which fields a person can receive.

## 4. Threat model for an API response

Before choosing solutions, inventory the types of information a response might carry.

| Data category | Example | Risk when over-exposed |
| --- | --- | --- |
| Personal data | Email, phone number, address, date of birth | Privacy violation, bulk scraping, targeted phishing |
| Authentication secrets | Password reset tokens, session tokens, API keys | Account takeover or unauthorized access |
| Internal security data | Risk scores, anti-fraud rules, investigation status | Aids control evasion and reveals defensive operations |
| Business data | Wholesale cost, profit margins, partner terms | Leaks competitive data or data not belonging to caller |
| Operational info | Stack traces, hostnames, file paths, queries | Reveals system structure and error-associated data |
| Relational data | Tenant IDs, member lists, account links | Infers relationships or expands harvesting scope |
| Aggregate data | Total counts, small-group statistics | Infers existence or attributes of individuals/resources |

This classification must reflect the real system. An email may be displayable in a governed internal directory, yet that does not mean every endpoint may return emails. An identifier without direct human details can still enable linking across datasets.

In particular, do not treat password hashes or tokens as "already protected data safe to return." Password hashes remain sensitive material; tokens can be access evidence. The fact that the frontend ignores them does not diminish the API's responsibility.

## 5. Example: internal objects are not response contracts

Suppose an internal order object has an illustrative shape:

```json
{
  "orderId": "ord-1042",
  "customerId": "customer-demo-42",
  "status": "CONFIRMED",
  "totalAmount": "1250000",
  "currency": "VND",
  "supplierCost": "830000",
  "riskReview": {
    "score": 72,
    "internalNote": "Illustrative information for internal processing"
  },
  "payment": {
    "methodLabel": "Card",
    "cardLast4": "4242",
    "providerCredential": "<internal-only-placeholder>",
    "providerResponse": {
      "internalReference": "provider-demo-ref"
    }
  }
}
```

These values are illustrative only, not real credentials. The issue to recognize is mixing data for multiple purposes in one object: customer display, payment operations, cost management, and risk assessment.

For an order list screen, the response contract might need only:

```json
{
  "orderId": "ord-1042",
  "status": "CONFIRMED",
  "totalAmount": "1250000",
  "currency": "VND"
}
```

An order detail endpoint may be permitted to return shipping details or payment status per policy. An internal support tool may have a different representation. Do not build one giant object with every field and expect each client to use only its part.

The key point is not minimizing field count unconditionally. Responses must be **sufficient for the permitted function** and **within the defined scope**.

## 6. Design output representations via allowlists

One way to reduce risk is defining dedicated output types per function or appropriate permission group, rather than serializing storage entities or external SDK objects.

### 6.1. Why do blocklists miss fields?

For instance, a rule to "serialize everything except password and token" may work today. Later, the entity gains `passwordResetSecret`, `fraudExplanation`, or a new nested object, which can automatically appear in responses without anyone touching the controller.

Blocklists rely on development teams remembering every dangerous field present and future. Allowlists specify what is truly exposed; new internal properties do not automatically join the response contract.

A verifiable rule is:

> Adding a property to the storage model or provider data must not automatically alter the API's public field set.

### 6.2. Dedicated DTOs for output

The Java example below illustrates only the response type for an order list item. Passed values must be retrieved after the system authenticates and checks permissions per design.

```java
public final class OrderListItemResponse {
    private final String orderId;
    private final String status;
    private final String totalAmount;
    private final String currency;

    public OrderListItemResponse(
            String orderId,
            String status,
            String totalAmount,
            String currency) {
        this.orderId = orderId;
        this.status = status;
        this.totalAmount = totalAmount;
        this.currency = currency;
    }

    public String getOrderId() {
        return orderId;
    }

    public String getStatus() {
        return status;
    }

    public String getTotalAmount() {
        return totalAmount;
    }

    public String getCurrency() {
        return currency;
    }
}
```

This type lacks `supplierCost`, `riskReview`, or `providerCredential`. Having the serializer process the proper DTO keeps the contract clear, yet actual responses must still be tested: serializer configs, wrappers, custom getters, or converters can affect output.

Field-hiding annotations can serve as an extra defense layer, not an excuse to treat a shared entity as a suitable contract for every endpoint. If a field must appear in internal flows yet stay absent from public APIs, separate representations usually make responsibilities clearer.

### 6.3. Separate read authorization from projection mapping

The processing flow should reflect both decisions:

```text
Request with verified identity
    → check object and tenant permissions
    → determine permitted representation for the function
    → fetch/map only the needed dataset
    → build output DTO
    → serialize and send response
```

A DTO does not replace permission checks. Conversely, authentication and authorization do not replace output field selection.

## 7. Context-aware property read policies

A field may be returned in one context yet withheld in another. Model the policy explicitly instead of scattering ad hoc conditions across controllers.

Example matrix for order data:

| Property | Customer viewing own list | Customer viewing authorized detail | Support staff with proper scope |
| --- | --- | --- | --- |
| Order ID, status | Yes | Yes | Yes |
| Total amount, currency | Yes | Yes | Yes per duty |
| Full shipping address | Not needed for list | Yes if function needs and policy permits | Only when support duty requires and grants it |
| Minimized payment info | No or status only | Per detail contract | Per granted permissions |
| Wholesale cost | No | No | Not merely for holding a support role |
| Fraud-review details | No | No | Per specialized permission, not by default |
| Provider credentials | No | No | Outside standard support representation |

This table is a design example, not a universal policy for every business. Each project must confirm every cell against its needs and risks.

Permissions should not rely solely on a role label. You may need to consider relationship to the object, tenant, assigned task, data state, and authentication assurance level. A request must not self-declare `purpose=support` and receive support data without an authoritative decision.

### Hidden fields: omit, null, or minimized value?

The following representations carry different meanings:

```json
{"orderId":"ord-1042"}
```

```json
{"orderId":"ord-1042","riskReview":null}
```

```json
{"orderId":"ord-1042","riskReview":"REDACTED"}
```

Omitting a field fits when it does not belong to the caller's schema. A `null` field can mean "no data exists," whereas `REDACTED` can reveal that data exists yet was masked.

No single option is always right. Contracts must distinguish absent data, inapplicable data, and non-disclosable data, while considering whether that distinction itself reveals protected information.

Do not send real values in a side field like `rawValue`, `original`, or `debug` alongside a masked value. Masking one property is pointless if the same data remains elsewhere in the response.

## 8. Nested objects, lists, and relationship expansion

Over-exposure bugs often hide not in obvious top-level fields, but inside child objects or automatically serialized relationships.

For example, an API may expose only `orderId`, `status`, and `customer`, yet `customer` contains email, address, security settings, and linked accounts. A test counting only three root fields misses the true data scope.

Requirements must apply recursively:

- Every child object has an explicitly exposed field set.
- Every array element adheres to its corresponding representation.
- Expanded relationships require permission checks on the related resources.
- Do not let ORM automatic relationship serialization dictate the public data scope.
- Flexible map structures must have dedicated key and value policies, rather than being treated as exemptions from checks.

### `fields`, `include`, `expand`, and client-sent selections

An API may let clients select fields to fetch or expand relationships. This is a representation optimization mechanism, not permission to bypass policy.

A processing model is:

```text
Returned fields
    = valid field set of the representation
      intersected with fields the caller is permitted to read
      intersected with valid client selections if selection is supported
```

Behavior for forbidden fields must be specified: reject the request or omit from results per contract. Do not let a client guessing `internalNote` or sending a wildcard unlock that field.

Do not pass client-sent field names directly into query construction or uncontrolled reflection. Mapping selections against a supported field catalog preserves both access control and representation contracts.

In flexible query APIs, including APIs allowing deep field selection, authorization decisions must still be enforced server-side at the corresponding data access points. Allowing clients to pick fields does not grant permission to read every field in the model.

## 9. Output schemas are security contracts

Schemas describe which fields can appear and their types. For sensitive APIs, disallowing out-of-schema properties helps detect accidental changes.

Example JSON Schema for an order list item:

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["orderId", "status", "totalAmount", "currency"],
  "properties": {
    "orderId": { "type": "string" },
    "status": { "type": "string" },
    "totalAmount": { "type": "string" },
    "currency": { "type": "string" }
  }
}
```

This example illustrates only field sets and data types. Value constraints, schema versioning, and specific validation tooling follow project standards.

Key points to clarify:

1. Which endpoint and principal group the schema accurately describes.
2. Whether child objects also restrict extra properties at their own level; a root constraint does not automatically apply to every nested object.
3. Declaring a schema does not guarantee the framework filters responses by that schema.
4. Schema validation has security value only when the approved field set matches policy.
5. If multiple response variants exist, each variant must have its selection condition and corresponding schema.

Do not auto-generate a schema from an overly broad entity and use it to prove the API does not over-expose. If both the implementation and schema derive from the same flawed model, checks may pass while data still leaks.

### Verify the absence of out-of-contract fields

A test checking only that `orderId` and `status` are present will miss an added `providerCredential`. For tightly controlled endpoints, inspect the full actual field set and nested structures after parsing.

Adding a field to an API may be a valid functional change, yet still requires reviewing data, permissions, and affected clients. "Adding a field doesn't break old clients" does not mean "adding a field creates no security risk."

## 10. Output paths easily overlooked

### 10.1. Error responses and validation feedback

A validation error can accidentally echo the entire request body, including personal data or credentials. An integration error can return a raw provider response containing server-only details.

Requirements must define public error schemas, permitted details, and event correlation via request IDs. There is no need to send stack traces or internal structures to tell clients an operation failed.

When an input field fails validation, do not assume its value may be echoed. Returning just the field name and a contract-safe error code may suffice.

### 10.2. Lists, searches, and aggregate results

List endpoints must enforce both row scope and field scope. Pagination only limits how much data returns per call; it does not make an unauthorized dataset authorized.

Total counts, search suggestions, or "account already exists" messages can disclose data existence. Determine whether callers are allowed to know that info rather than checking only array items in the body.

For small-group statistics, an aggregate figure can enable inferring personal info, especially when clients vary filters and compare across queries. Removing names from responses does not automatically remove inference risks.

### 10.3. Exports, reports, and asynchronous tasks

A UI screen may be well-scoped while an export button runs a broader query returning extra columns. Apply data policies to exported files and all job-created resources, not only the job creation endpoint.

Specifications must state when permissions are checked: at report request, at job execution, and at result download. If permissions are revoked or tenant scope changes in between, the system needs deterministic behavior.

Download paths or signed URLs are part of the data access grant mechanism. Evaluate scope, lifetime, resharing risks, and recipients. Do not treat a long, hard-to-guess URL as a complete authorization policy for every case.

### 10.4. Webhooks, events, and partner APIs

Payloads sent to external systems are also outputs. An event carrying an entire entity can broadcast data beyond each recipient's need.

Each message type needs its own contract and field list, plus rules on who may subscribe or receive that message. Do not assume partner systems need every field just because they integrate with one feature.

### 10.5. Headers and metadata

A minimized body can still carry headers containing emails, internal IDs, operational paths, or debug details. `Location`, relation links, pagination metadata, and filename values must also align with the public contract.

Do not treat the JSON body as the entire data boundary of a response.

## 11. Caches can deliver a valid response to the wrong person

Suppose an API builds a properly authorized detail response for support staff. If a shared cache keys solely on URL, a customer hitting the same URL might receive a representation holding more fields than their permissions allow.

This is why identity and representation context must be considered across cache layers, not just inside DTO builders.

Requirements may include:

- User- or permission-specific responses must not be publicly cached unless policy permits.
- Cache keys and partitioning strategies reflect inputs that genuinely alter permissions and representations.
- Never reuse responses across tenants or non-equivalent permission groups.
- Deterministic behavior when permissions change while a response remains cached.
- Cache paths at gateways, CDNs, reverse proxies, and applications are all evaluated.

For data disallowed from caching per policy, configure appropriately, such as `Cache-Control: no-store` on in-scope responses. `private` and `no-cache` mean different things: they are not substitutes for guaranteeing a response is never stored.

A `Vary` header does not by itself prove every cache in the system partitions data correctly. Inspect actual configurations and behaviors of participating components, including custom application caches.

## 12. Masking, hashing, and limits of data transformation

Reducing detail can serve a specific purpose. For example, a payment-method selection screen needs only a label and partial display digits rather than full payment data.

However, transforming data does not automatically make it anonymous or safe for public disclosure.

| Transformation | What it can achieve | What must not be inferred |
| --- | --- | --- |
| Partially masking phone or email | Reduces displayed detail for purpose | That users cannot be identified when combined with other data |
| Hashing values from a small or guessable space | Changes the representation of the value | That nobody can guess it by testing candidate values |
| Using pseudonyms | Removes direct names from some flows | That activities cannot be linked across calls |
| Rounding or aggregating | Reduces numeric granularity | That inference via small groups or multiple queries is impossible |
| Base64 or other encoding | Converts representation format | Content confidentiality or read access control |

Policy must state which fields return in minimized form, what algorithms or transformation rules serve the function, and whether accompanying data negates the masking.

For instance, masking email in `contactSummary` while returning the raw email in `customer.email` fails the goal. Similarly, do not return an encrypted token that another system directly accepts as a credential just because the client cannot read its plaintext contents.

## 13. Minimize data from source to response

Output filtering is a mandatory boundary, yet fetching less data upfront also lowers the chance of accidentally leaking data into logs, intermediate memory, or shared objects.

For example, an order list query can select only columns needed for list items while enforcing owner and tenant filters, then map data into the defined DTO.

Responsibilities to separate clearly:

1. Query conditions restrict resources to permitted scope.
2. Projections or column selections reduce loaded internal data when appropriate.
3. DTOs and field policies determine the public representation.
4. Serializers output the exact format without auto-expanding internal objects.

Do not merely drop a sensitive column from one query and assume every other response path is safe. A fallback path, an enrichment call to another service, or a newly added nested object can still inject out-of-contract info into outputs.

Similarly, do not log raw entities before DTO mapping for "easy debugging." Data omitted from the body can still leak via logs or traces. Data policies and access controls for observability channels need separate specification.

## 14. Verifiable security requirement templates

The examples below apply to an orders API. Each requirement needs binding to specific endpoints, principals, purposes, and implementation owners in the project.

| ID | Requirement | Acceptance evidence |
| --- | --- | --- |
| DATA-OUT-01 | Each response representation has an allowlist of fields, including child objects, arrays, and metadata | Cross-check actual responses against approved contracts at all depths |
| DATA-OUT-02 | Never directly serialize internal entities or provider objects to public APIs outside contract | Inspect response construction paths and inject extra internal fields into test data sources |
| DATA-OUT-03 | Property read permissions are enforced server-side per authoritative identity and context | On the same resource, different principals and duties receive exact respective representations |
| DATA-OUT-04 | Clients cannot request forbidden fields via `fields`, `include`, `expand`, or wildcards | Send disallowed field selections and verify published behavior |
| DATA-OUT-05 | Error responses contain no credentials, internal data, or sensitive inputs outside the error schema | Trigger validation, integration, and unexpected errors with identifiable test data |
| DATA-OUT-06 | Lists, searches, totals, and statistics reflect only the permitted scope | Compare results across principals/tenants and inspect existence signals |
| DATA-OUT-07 | Exports, reports, webhooks, and download files enforce corresponding output policies | Inspect actual payloads/files, recipients, and permission check timing |
| DATA-OUT-08 | Caches do not return one principal's or permission group's representation to another scope | Warm cache with higher-privileged user, then call as lower-privileged user and different tenant |
| DATA-OUT-09 | Masked or minimized fields do not appear in raw form elsewhere in the same response | Scan entire body, nested objects, headers, and related links |
| DATA-OUT-10 | New internal properties do not automatically enter the API contract | Modify test source fixtures/models and compare output field sets |
| DATA-OUT-11 | Legacy APIs or endpoint variants do not preserve a broader data-return path than policy | Inventory versions, alternate routes, methods, and supported content types |
| DATA-OUT-12 | Observability data is minimized and does not log entire sensitive objects by default | Inspect success and error logs/traces per observability read permissions |

"No sensitive data" is too vague until you define which data is sensitive to whom. Field allowlists and context matrices make requirements evaluable.

## 15. Illustrative acceptance scenarios

### 15.1. Customer viewing order list

```text
Given:
  Customer A is authenticated.
  The list may contain only orders within A's scope.
  List items contain orderId, status, totalAmount, and currency.
  Internal order data has supplierCost, riskReview, and payment.

When:
  A calls the order list endpoint per contract.

Then:
  Only orders within permitted scope appear.
  Each item contains only fields of the list representation.
  No internal data appears in child objects, metadata, or headers.
  Whether the UI renders the full body does not alter test outcomes.
```

### 15.2. Entity gains an internal field

```text
Given:
  The API uses the approved list representation.
  The test data source adds an internalAuditNote field.

When:
  The API builds a response from that data.

Then:
  internalAuditNote does not appear in the response.
  The public field set does not automatically change with the source model.
```

### 15.3. Client requests expanding forbidden fields

```text
Given:
  Customer lacks permission to read riskReview.
  The endpoint supports field selection or relationship expansion.

When:
  Client requests riskReview or a wildcard encompassing that field.

Then:
  The forbidden field is not returned.
  The API handles invalid selections per the published contract.
  No nested expansion path leads to the same data.
```

### 15.4. Cache warmed by a more privileged user

```text
Given:
  User S is authorized to receive the support representation within valid scope.
  Customer A may receive only the customer representation.
  Both call a resource through a cached path within test scope.

When:
  S calls first, then A calls.

Then:
  A receives only A's permitted representation.
  A receives no internal fields from the response generated for S.
  Behavior holds when reversing call order and calling from another tenant.
```

## 16. Designing verification evidence

Evidence must observe data that actually crossed the API boundary, not merely in-memory models or UI screenshots.

| Verification level | What to confirm |
| --- | --- |
| HTTP response | Body, headers, status codes, and linked resources match contract |
| Post-parse structure | Field sets, types, child objects, and arrays contain no unlisted data |
| Principal and context | Roles, object relationships, tenants, and duties yield exact representations |
| Other access paths | Lists, details, search, export, errors, and old versions maintain policy |
| Cache and delayed tasks | Data is not reused for wrong users or wrong permission timestamps |
| Observability channels | Logs and traces omit data excluded from output per their own policies |

Use synthetic data with easily recognizable markers for forbidden fields, such as a distinct marker string inside `internalNote`. This helps spot leakage paths during testing without using real personal data or real credentials.

Also verify the negative condition: forbidden fields are absent. If data is transformed, simple substring searches may miss it; inspect structures and semantics of related representations. A Base64-encoded field can still carry the same forbidden data.

Do not blindly update response snapshots when tests fail without reviewing newly added fields. Snapshots have value only when changes to public datasets are evaluated against policy.

### Failures in projection or policy evaluation

If the permitted representation cannot be determined or projection fails, the system must not fall back to serializing the raw entity. Return a controlled error per contract while ensuring that error does not contain the very data being protected.

Likewise, do not enable public debug output simply because an endpoint errors in deployment. Diagnostics should flow through authorized observability channels with appropriate data controls.

## 17. Misconceptions to avoid

### "User is logged in so they can receive the whole object"

Login establishes identity. Resource and property rights depend on policy. Even a resource owner is not automatically allowed to view internal data attached to that resource.

### "Only one official client exists so extra response fields are harmless"

Callers can inspect traffic and craft their own requests. Server security contracts must not rely on whether an official client renders a UI button for the data.

### "Just exclude password and token"

Protected data also includes personal info, business metrics, relationships, operational details, and inferable data. Blocklisting a handful of field names cannot describe that scope.

### "Masking means anonymous"

Partial data can still identify or link records when combined with other info. Masking rules must serve a clear purpose and be reviewed alongside the full response.

### "A schema is declared so the framework filters automatically"

Validation or filtering behavior depends on implementation and configuration. Inspect actual responses; schema documentation does not enforce permissions by itself.

### "The main endpoint is fixed so the whole system is safe"

Legacy routes, export files, or webhooks can share the same model yet produce different outputs. Requirements must follow every data output path of the function, not just one visible controller.

## 18. Tying data minimization to the development lifecycle

When adding a field to an API, the team must determine who needs to read it, for which function, where permissions are checked, and whether data traverses caches, exports, or external systems. Answers belong in output representations and acceptance criteria, rather than remaining assumptions in the UI.

When modifying internal entities, public contracts must stay stable unless an API change is intentionally decided. When opening a new version or expanded relationship, apply field policies to the new path. When retiring an old endpoint, confirm related output paths are handled per plan.

Design succeeds when APIs return sufficient data for authorized tasks, principals cannot expand field sets via self-declared requests, and every response path maintains the defined data boundary. Showing fewer details on screen is merely presentation; permission to receive data must be decided before responses reach clients.
