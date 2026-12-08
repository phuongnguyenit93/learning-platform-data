# Security and Sensitive Data Control

> **Chapter:** Quality Dimensions  
> **Module:** Code Quality Fundamentals (`CODE_QUALITY_FUNDAMENTALS`) — understanding the attributes that determine whether source code is reliable, understandable, and easy to change.

## Learning Objectives

After this lesson, learners can:

1. Explain why **security** is a dimension of source code quality, even when the software meets functional requirements accurately.
2. Identify assets, trust boundaries, data flows, and places where sensitive information can be leaked or modified without authorization.
3. Distinguish **authentication**, **authorization**, **input validation**, **data protection in transit/at rest**, **secret management**, and **security event logging**.
4. Design a data-access flow following the principle of least privilege, returning only necessary data and denying access when permissions cannot be determined.
5. Bring security requirements into code reviews and testing through verifiable scenarios.

## 1. Why Is Security a Source Code Quality Attribute?

An "view order" feature can work properly for legitimate users yet still be poor-quality code if changing the order ID in the URL lets someone view another person's order. Similarly, an API can respond quickly while logging passwords, access tokens, or customer addresses. Such bugs do not necessarily crash the application, yet they break trust and can cause severe damage.

In software quality, security concerns the system's ability to protect assets against unauthorized access and actions. Three foundational objectives are commonly used for analysis:

| Objective | Meaning | Example in an application |
| --- | --- | --- |
| **Confidentiality** | Only authorized people or systems can view the data | Buyers can only view order details within their own access rights |
| **Integrity** | Data, rules, and operations cannot be modified without authorization | Customers cannot alter prices or payment status themselves |
| **Availability** | Services and data can serve legitimate demand properly | Queries are resource-bounded to avoid overloading the system |

Security also requires **identity authentication**, **action authorization**, and **traceability** when incidents occur. No single measure guarantees all of these goals. Reliable source code needs security controls across multiple layers and must make its assumptions explicit.

### How Does Security Differ from Functional Correctness Checks?

- **Functionally right:** User A clicks "View order" and receives A's order.
- **Authorization right:** User A tries to access B's order and does not receive B's data.
- **Sensitive data right:** Even when A is allowed to view the order, the response contains only fields needed for the screen, not automatically exposing internal information.
- **Right under failures:** When permission checks or an external service malfunction, the system does not default to granting extra access or leaking secrets in error messages.

Therefore, you cannot conclude "it is secure" merely because happy-path cases pass. You must actively test misuse cases, abnormal data, and unauthorized actors.

## 2. Which Data Needs Protection?

**Sensitive data** is data whose improper access, use, disclosure, modification, or loss could harm individuals, organizations, or the system. Sensitivity depends on context, purpose of use, internal policy, and applicable regulations; it cannot be inferred from column names alone.

| Data category | Examples | Typical controls required |
| --- | --- | --- |
| Personal data | Full name linked to address, phone number, email, user identifiers | Limit purpose of use, view permissions, returned data volume, retention period |
| Financial / transaction data | Payment history, invoice details, payment-method data | Restrict access, minimize collected data, apply appropriate standards and policies |
| Contextually high-sensitivity data | Health records, high-risk identity info, HR data | Strict authorization, proper access logging, dedicated retention and handling policies |
| **Technical secrets** | Passwords, API keys, signing keys, private keys, access tokens, connection strings with credentials | Exclude from source code/logs; manage via secret store, scoped access, and rotation |
| Internal organizational data | Unpublished quotes, contracts, internal reports, system diagrams | Classify, restrict sharing, authorize by role and need-to-know |

**Personal data** and **technical secrets** have different natures. A customer's email may need to appear on certain authorized UIs; access tokens or secret keys generally have no reason to appear in application responses. Never treat a string as harmless just because it does not look like a password: an order ID, user ID, or session ID can become sensitive data when linkable to a person or active session.

Encrypting or masking a few characters does not replace access control and purpose limitation. Data decrypted in memory still requires protection when sent to APIs, logs, exports, or support tools.

## 3. Tracking Data Across Its Entire Lifecycle

Data protection must happen from collection until storage is no longer needed:

~~~text
User / partner
        |
        v
Collect -> Validate -> Process -> Store
               |          |         |
               |          v         v
               |      API / UI   Backups
               |          |         |
               +------> Logs / traces / error reports
                          |
                          v
                 Share / Export data
                          |
                          v
                 Expire / Delete / Purge
~~~

The diagram reminds us that **logs, backups, analytics tools, and export files** are also places where data lives. Checking only the primary database is not enough.

| Stage | Questions to answer |
| --- | --- |
| Collection | Is this field truly needed? Does the user know the intended use under applicable policy? |
| Ingestion / validation | Where does data come from, is it valid, and could it be tampered with? |
| Processing | Which identity is acting? Is it authorized for the specific record and operation? |
| Transit | Is the connection protected and the endpoint properly verified? |
| Storage | Who can read/modify? How are data and protection keys managed? |
| Response / logging | Are extra fields leaked outward? Do error messages reveal internal details? |
| Sharing / export | Does the recipient have valid permission and need? Does the export need every field? |
| Expiration / deletion | Are retention limits, deletion workflows, and backup/retention-exception handling defined? |

A useful principle is **data minimization**: collect, process, return, and retain only the data necessary for the defined purpose. Data that does not exist in a location cannot leak from that location.

## 4. Trust Boundaries and Threat Modeling

A **trust boundary** is where data or requests cross from a zone of one trust level to another: browser to API, API to database, internal service to third-party system. Every value sent from the client must be treated as **modifiable**, even if the UI hides buttons or validates via JavaScript.

For a get-order-details feature, ask questions using a lightweight threat model:

1. **Assets:** What needs confidentiality/integrity? For example, order details, shipping address, payment status.
2. **Actors:** Who participates? Order owner, support staff, payment service, unauthenticated user.
3. **Entry points:** URL containing order ID, query parameters, JSON body, headers, event queues.
4. **Abuse possibilities:** Swapping in someone else's order ID, sending mismatched types, spoofing `ownerId`, excessive API calls.
5. **Mitigations:** Authenticate from trusted session/credential, authorize per record, limit output fields, apply appropriate rate limiting, log events.
6. **Verification:** Write tests with unauthorized accounts and observe behavior when a dependency fails.

A conceptual diagram placing controls in the right spots:

~~~mermaid
flowchart LR
    C["Client app"] --> A["API: authenticate and validate input"]
    A --> S["Service: authorize action"]
    S --> R["Repository: scope data by owner"]
    R --> D[("Database")]
    S --> O["DTO: only publishable fields"]
    O --> C
    S -. "Secret-free events" .-> L["Logs / monitoring"]
~~~

This is a conceptual diagram; layer boundaries may vary by architecture. The core point is that **authorization is enforced server-side**, bound to verified identity and the specific resource, regardless of whether the client displays a button.

## 5. Authentication, Authorization, and Least Privilege

Two concepts often confused:

- **Authentication:** "Who does this request represent?" For example, verifying a login session or valid access token.
- **Authorization:** "Is the authenticated identity allowed to perform this action on this resource?" For example, whether the customer may view **order #42**.

Successfully logging in does not mean permission to view every order. Checking only a generic role like `USER` is also insufficient when access depends on **owner, organization/tenant, order status**, or assigned tasks.

Design principles:

- **Deny by default:** If permissions cannot be determined, deny access. A failure in the permission-check service must never turn into "allow."
- **Least privilege:** Every user, service, and database account has only the permissions required for its job.
- **Per-resource checks:** Access to a collection of records does not imply access to any arbitrary record.
- **Never trust identity attributes from the client:** Clients can send arbitrary `userId` or `role` values; the identity used for authorization must come from server-verified authentication context.
- **Protect write operations:** Check view, edit, delete, approve, and export actions alike; many systems guard GET while missing PATCH/DELETE.

### Java Example: Querying an Order Scoped to the Owner

Suppose a Java system stores orders with `id`, `owner_id`, `total_vnd`, `status`, `shipping_address`. The "Order Summary" screen only needs ID, total amount, and status.

**Risky design:**

~~~java
// Insufficiently secure: anyone who knows orderId can fetch the order.
Order findOrder(long orderId) {
    return repository.findById(orderId)
            .orElseThrow();
}
~~~

If the controller returns the whole `Order` entity, the response may also expose the shipping address and internal fields the UI does not need.

**Design with scoped authorization and data minimization:**

~~~java
record OrderSummary(long id, long totalVnd, String status) {}

OrderSummary readOwnOrder(
        Connection connection,
        long orderId,
        String authenticatedUserId
) throws SQLException {

    if (authenticatedUserId == null || authenticatedUserId.isBlank()) {
        throw new SecurityException("Authentication required");
    }

    String sql = """
            SELECT id, total_vnd, status
            FROM orders
            WHERE id = ? AND owner_id = ?
            """;

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, orderId);
        statement.setString(2, authenticatedUserId);

        try (ResultSet result = statement.executeQuery()) {
            if (!result.next()) {
                throw new NoSuchElementException("Order not found");
            }
            return new OrderSummary(
                    result.getLong("id"),
                    result.getLong("total_vnd"),
                    result.getString("status")
            );
        }
    }
}
~~~

In this example:

1. `authenticatedUserId` **must be supplied by the server authentication layer**, never taken directly from arbitrary query parameters, request body, or headers.
2. The `owner_id = ?` predicate binds results to the owner. Multi-tenant systems or support-staff workflows need corresponding authorization models rather than assuming everyone only views their own orders.
3. `PreparedStatement` passes data as parameters instead of concatenating SQL strings, reducing SQL injection risk in value positions. If table/column names must be chosen dynamically, use an allowlist; `?` placeholders cannot substitute for SQL object identifiers.
4. The `OrderSummary` DTO holds only the three fields needed for display; using a DTO helps avoid accidentally returning sensitive fields.
5. Order not found and unauthorized ownership both yield "Order not found," avoiding leaking the order's existence via error messages. Mapping exceptions to HTTP 404/401 and audit logging must stay consistent with the API contract.

This snippet illustrates the data-access layer using a Java text block (Java 15+). A real application still needs authentication configuration, error handling, connection management, timeouts, and an overall authorization policy.

## 6. Other Critical Defense Layers

### 6.1. Input Validation and Output Encoding

Data from URLs, forms, headers, uploaded files, or external service responses can contain unexpected values.

- Validate **type, size, range, format, and cross-field relationships** per business rules.
- Use parameterized query APIs or ORMs properly; avoid concatenating user input into SQL statements.
- When rendering content into HTML, JavaScript, or URLs, apply **context-appropriate escaping/encoding**; input validation alone is not enough to prevent XSS.
- Limit request sizes and operation counts when needed to protect resources.
- Do not build custom "dangerous character filters" to replace proper framework handling and parameterized queries.

### 6.2. Technical Secrets and Credentials

API keys, private keys, and passwords must never be embedded in source code, repository config files, public test fixtures, or logs. Use an organization-approved secrets manager, grant narrow-scoped permissions, separate environments, and maintain a **revocation/rotation** process.

**Environment variables** can be a mechanism to pass configuration to an application, but by themselves do not guarantee security: values can still leak through diagnostic tools, deployment configs, or process access. Control where secrets are created, distributed, and consumed.

- Never store user passwords in plaintext or decryptable encryption for authentication. Use **dedicated salted password hashing with appropriate cost**, such as Argon2id or bcrypt per current security guidance.
- Never invent custom cryptography or store decryption keys in the same place with the same permissions as the protected data.
- Never write access tokens, session cookies, credentials, or connection strings containing secrets into error messages.

### 6.3. Protecting Data in Transit and at Rest

**Encryption in transit** (such as properly configured TLS) protects data over the wire between verified endpoints. **Encryption at rest** reduces harm when storage/devices are accessed without authorization, yet does not stop an application account with sufficient privileges from reading decrypted data.

Pay attention to **key management**, database and backup permissions, ops-tool access rights, data lifecycles, and retention periods. Systems handling payment, health, or specially regulated data must comply with applicable policies and requirements.

### 6.4. Logs, Traces, and Error Messages

Logs aid incident investigation yet can become a data leak vector. For example, logging like this carries risk:

~~~java
// Avoid: may put full personal data/secrets into logs.
logger.info("Request body: {}", requestBody);
logger.error("Provider response: {}", rawProviderResponse);
~~~

Log events useful for operations with **selected** information instead:

~~~java
// requestId is a technical correlation ID; reasonCode is an
// application-controlled value, not copied from raw external data.
logger.warn(
        "payment_failed requestId={} reasonCode={}",
        requestId,
        reasonCode
);
~~~

Restrict log-viewing permissions to what is necessary; set appropriate retention periods, protect log exports/sharing, and delete or mask data when policy requires. Even `requestId` can become linkable to an individual if the system keeps a lookup table; do not assume it is inherently harmless.

Avoid returning stack traces, SQL queries, infrastructure names, or config details to clients. Return a **stable error code and request ID**, while keeping necessary technical details inside controlled log channels.

### 6.5. Libraries, Configuration, and Operational Permissions

Application source code may be sound yet still compromised by outdated libraries, insecure default configurations, overly broad database privileges, or shared secrets.

During development, review dependency versions and provenance, relevant vulnerability advisories, environment settings, permission policies, credential revocation readiness, and deployment controls. Updating dependencies requires compatibility checks; bumping versions alone does not prove the system is secure.

## 7. Real-World Scenario: Customer Support API

Suppose a system lets support agents look up orders to process refund requests. You must define clearly **which agents** can access **which orders** and **which fields they may view**.

| Scenario | Risk-prone design | Control direction |
| --- | --- | --- |
| Customer changes `/orders/42` to `/orders/43` | Checking login only | Check authorization per order ID, bound to owner or granted rights |
| Support agent views all customers | Allowing any `SUPPORT` role to view everything | Scope by task assignment, tenant, team, or valid active ticket/session |
| API returns database entity directly | Exposes address, phone number, internal fields | Use purpose-built DTOs; explicitly allowlist exportable fields |
| Order update form lets client send `paid=true` | Binding entire JSON directly onto entity | Allow updating only permitted fields; payment status comes from trusted flows |
| Payment gateway call fails | Logging full partner request/response | Use correlation IDs and controlled error codes; limit sensitive data |
| Authorization service is temporarily unresponsive | Defaulting to allow access to "avoid disruption" | Deny by default or apply a pre-defined safe fallback policy |

Any emergency access capability must be an **explicitly designed mechanism** with expiration, approval, and proper audit trails; never build hidden "shortcuts" into code.

## 8. Security Testing and Acceptance Criteria

Security testing can start from standard functional contracts and then add rejection scenarios and protected-data checks. A minimum test set for "View order":

| Test scenario | Expected outcome |
| --- | --- |
| Authenticated user opens own order | Succeeds; returns only permitted fields |
| Authenticated user opens another user's order | Denied or not-found response per API design; returns no order data |
| Missing valid session or token | Cannot access data; authentication response matches contract |
| User attempts sending a different `ownerId` in request | Does not alter identity used for authorization |
| Malformed, out-of-bounds, or special-character input | Handled safely; not concatenated into SQL or leaking internals |
| Authorization mechanism encounters an error | Denies per safe policy; emits appropriate monitoring event |
| Error responses in API or external integration | No tokens, passwords, SQL queries, stack traces, or unnecessary personal data |
| Logs on success, failure, and exception | Contains needed diagnostics without sensitive payloads |
| Permission policy changes | Valid and denied access cases are regression-tested |

Layer additional testing proportional to risk:

- **Unit tests:** Verify isolatable authorization rules and data transformations; test denied branches.
- **Integration tests:** Verify owner/tenant filtering predicates and database account permissions.
- **API / end-to-end tests:** Verify HTTP status codes, actual returned fields, login flows, and cross-account access attempts.
- **Reviews / automated tooling:** Inspect source code, dependencies, secrets in repositories, and config; triage findings in actual context.
- **In-depth security assessments when appropriate:** High-risk flows may require authorized penetration testing or independent review per organizational process.

**Do not treat "many tests exist" as sufficient evidence.** An application with high line coverage can still fail to test whether one user can read another user's data. Value lies in tests covering true boundaries and abuse scenarios.

## 9. Security Alongside Understandability and Modifiability

In Code Quality Fundamentals, security does not stand apart from understandability, testability, and modifiability.

- **Understandable code** helps reviewers see where identity comes from, where access is decided, and which fields leave the system. Authorization logic scattered across controllers, services, and templates invites omissions.
- **Testable code** lets you test unauthorized access, malformed inputs, auth failures, and error states without spinning up excessive dependencies.
- **Modifiable code** allows updating permission policies or retention periods in components with clear ownership, reducing patch-one-place-miss-another bugs.
- **Observable code** supports security incident investigation with structured events while avoiding turning logs into sensitive-data stores.

Maintain sensible balance. For example, a reusable authorization class can reduce duplication, whereas an overly abstract, hard-to-trace mechanism makes it hard for reviewers to verify which resources are permitted. The goal is **a clear, verifiable authorization decision flow**, not maximizing class or tool counts.

### Step-by-Step Improvement Process

1. Pick a critical data-access flow, such as "View order."
2. Trace the data path across request, authentication, service, repository, response, and logs.
3. Identify assets, authorized subjects, fields truly needed in the response, and trust-boundary crossings.
4. Inspect code at each point: do access decisions rely on client data; does the repository filter by scope; does the response include extra fields?
5. Fix each verifiable part: bind access checks in queries, extract DTOs, filter logs, add denied-access tests.
6. Re-evaluate after changes via test results, reviewability, and event observability; keep iterating according to real risk.

## 10. Common Misconceptions

**"Logged in means secure enough."** Login only identifies who the user is; you still must check permissions for each action and resource.

**"The frontend hid the button, so users cannot perform the action."** Clients are controlled by users; security conditions must be enforced on the backend.

**"Using HTTPS means data is safe everywhere."** TLS protects data in transit over the connection, not how the system stores, logs, or shares data after receiving it.

**"Encrypting data removes the need for authorization."** An application holding decryption keys or query access can still return data to the wrong subject without authorization.

**"Masking phone numbers protects the data."** Masking reduces displayed info in one context, yet underlying data still needs access restrictions, retention limits, and purpose controls.

**"No alerts from scanners means no vulnerabilities."** Tools only catch certain patterns; business-logic authorization flaws typically require understanding system logic.

**"Logging entire requests is best for debugging."** Over-logging can expose tokens and personal data; structured, selective events are usually far more useful.

## 11. Self-Check Questions

1. An API requires a valid token yet allows reading any order by arbitrary ID. Is the issue authentication or authorization? Where should controls be placed?
2. Why can returning a database entity directly from a controller be dangerous even after checking the requester's permissions?
3. Can `PreparedStatement` replace order-ownership authorization checks? Distinguish the two protection goals.
4. If a system uses TLS and database encryption yet logs request bodies containing tokens, what risk remains?
5. Give one example of data needed for functionality, one piece of data removable from the response, and one secret that must never be returned.
6. What should happen when the authorization service is unavailable? How would you design tests to confirm that decision?
7. When shortening data retention from several years to a shorter period, which places besides the primary database table must be reviewed?

## Key Takeaways

**Security is a testable quality attribute in design and source code.** Start from the data to protect, define who may do what, enforce controls at trust boundaries, minimize data flowing through each step, and test denied cases as well. A reliable system must protect data when everything works properly and maintain safe decisions under bad inputs, unauthorized requests, or dependency failures.
