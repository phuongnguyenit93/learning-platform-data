# Trust Boundaries and Input Data Sources

An API receives a document ID from a user and reads the corresponding record from the database. The query may run fast, the SQL statement may be properly parameterized, and the Java code may be readable. However, if the API does not check **whether the requester has permission to view that document**, it can still expose another customer's document.

In the **Security** chapter of `CODE_QUALITY_FUNDAMENTALS`, we explore **trust boundaries** and how to identify **input data sources**. This is a critical part of evaluating code quality: reliable, understandable, and maintainable source code must clearly express **where data comes from, who has the authority to decide what, when validation must occur, and where data is allowed to flow next**.

After this lesson, you will be able to diagram data across trust boundaries; distinguish authentication, authorization, input validation, and output encoding; write a Java example protecting resource access; and choose tests to catch bugs at sensitive interfaces.

## 1. What Is a Trust Boundary?

A **trust boundary** is a point where data or a request transitions from a zone with one level of assurance or control to another zone. The receiver should not assume the sender's data is valid, safe, or authorized merely because the call has reached the inside of the system.

For example, a document-viewing flow:

```mermaid
flowchart LR
    B["Browser / client"] -->|"HTTP request"| G["API / authentication layer"]
    G -->|"Verified principal"| A["DocumentAccessService"]
    G -->|"documentId from request"| A
    A -->|"Query by id + owner"| R["Repository"]
    R --> D[("Database")]
    A -->|"Authorized result"| B
```

In this flow, `documentId` sent by the client is **externally controlled** data. The identity `authenticatedUserId` is only considered verified if it is produced by a **trusted server-side authentication process**. When transitioning from request data to reading a document, the system must enforce appropriate conditions.

Two ideas must be distinguished:

- **Trusting the origin:** What basis does the server have to assert who the authenticated user is? For instance, the authentication system verified the session or token according to an appropriate policy.
- **Trusting the value and usage rights:** Even when the identity is genuine, does that user have permission to access the specific record? Is the document ID valid? How may the data be used in queries or responses?

A successfully logged-in user **does not automatically have permission** to read every document in the database. A record fetched from the database is **not automatically safe** to insert into HTML, a shell command, or a URL calling an internal service.

### 1.1. How Does a Trust Boundary Differ from a Module Boundary?

A module boundary defines responsibilities and APIs between parts of the codebase. A trust boundary defines **differences in authority, control capability, and security assurance**. They may overlap, but not always.

Two classes in the same package can still handle data with different levels of trust: a controller receives a client-supplied string; a service receives an identity provided by the authentication system. Conversely, two services in separate processes might share a common authentication mechanism yet still need to validate messages and permissions for the resources each service owns.

**Principle:** Security decisions must be checked where sufficient context and authority exist, rather than relying on the assumption that "data has already passed through the previous layer, so it must be safe."

## 2. Input Data Sources Are Not Just UI Form Fields

Data can be externally controlled through many paths. When reviewing code, do not only look for `request.getParameter()` and conclude the remaining sources are safe.

| Source | Example | What to Consider |
| --- | --- | --- |
| **HTTP body, query, path** | `documentId`, quantity, keywords | Type, length, value range, operation permissions, payload limits |
| **HTTP headers, cookies** | `X-User-Id`, `Authorization`, `Host` | Which source is authorized to determine identity, anti-spoofing, handling abnormal values |
| **Uploaded files** | CSV, images, PDF | Size, content type, parser, access permissions, storage location |
| **Database** | Display name previously entered by a user | Stored data can still be untrusted input for a rendering step or another service call |
| **Message queue / event** | `order-created` from a partner system | Sender authentication, schema, version, replay protection if required |
| **External API** | Address lookup result, pricing information | Validity, freshness, errors, unexpected values, size limits |
| **Configuration or environment variables** | Service URL, bucket name, directory | Configuration source, authority to modify, startup validation |
| **Cache or internal data** | JSON cached from a previous request | Data may still carry an untrusted origin; caching does not make it authorized data |

**Trust depends on usage context.** A product name string may be valid to store in a database but needs encoding when output to HTML. A URL may be a syntactically valid string yet must not be used as a network target accessed by the server.

### 2.1. Data from an "Internal" Layer Can Still Be Influenced by the Client

For example, a controller receives `userId` in JSON and passes it to a service. The service sees a parameter named `userId` and assumes it has been authenticated because another layer called it. That is a common **loss of data provenance** bug.

A good separation is to never use the same variable for both:

- `requestedUserId`: the user ID requested by the client for lookup, **without authority**.
- `authenticatedUserId`: the server-verified identity, **used as the basis for permission checks**.

Even with `authenticatedUserId`, the server still needs to decide whether that user has permission to perform the specific action, on the specific resource, at that specific time.

## 3. Four Checks That Must Be Distinguished

When data crosses a trust boundary, there are at least four distinct questions:

| Mechanism | Question | Example |
| --- | --- | --- |
| **Authentication** | Who is the caller verified to be? | Checking a session or token issued by a trusted authentication system |
| **Authorization** | What is this person allowed to do with which resource? | User A must not read user B's private document |
| **Input validation** | Does the value belong to the valid domain according to the contract? | `documentId` contains only allowed characters and is at most 64 characters |
| **Safe representation at destination (safe use/output encoding)** | How is the data used so it is not interpreted as commands or control syntax? | Binding SQL parameters, encoding text when placing it into HTML |

These mechanisms **complement** each other; they do not replace one another.

For example, a syntactically valid document ID `DOC-123` does not mean the user has permission to read it. Even after checking permissions, if the program concatenates dynamic values into SQL, the data can be interpreted as query syntax. Even when safely stored, document content still needs context-appropriate handling when displayed in a browser.

### 3.1. What Conditions Does Validation Check?

Valid data should be defined according to the **actual contract**, not just a generic regex pattern:

1. **Structure:** Are the types, required fields, schema, field names, and version correct?
2. **Range:** Are the length, size, min/max values, and element count reasonable?
3. **Semantics:** Quantity must be positive; end date must not precede start date.
4. **Relationship to state:** Does the product code exist, can the order still be modified, is the data version still valid?
5. **Permissions:** Does the caller have the right to use or modify that resource?

Not every step needs to happen in the controller. **Controllers/adapters** can check format and size before consuming resources; **business services** check rules and permissions; **the database** adds protection via data constraints. What matters is that each condition has a clear place of responsibility and cannot be bypassed by another call path.

### 3.2. Validating Input Is Not Stripping Every "Suspicious" Character

Banning all single quotes, brackets, or Unicode characters can break valid data without reliably preventing every attack. Person names and text content can legitimately contain these characters.

For **free-form text** data, check length, business rules, and use **safe APIs at the destination**. For example, there is no need to ban single quotes in customer names to prevent SQL injection; query parameters must be bound instead.

For **identifiers with a published format**, a character allowlist can make sense. However, regex is only appropriate when the contract truly requires such an identifier format.

## 4. Java Example: Client Data Differs from Authenticated Identity

Suppose an application has per-account private documents. The API accepts a document ID from the URL:

```http
GET /documents/DOC-123
```

A dangerous call might pass the client-supplied ID directly into the repository **without constraining the owner**:

```java
// Example lacking permission check; do not use in production.
DocumentInfo findDocument(String requestedId) {
    return repository.findById(requestedId).orElseThrow();
}
```

Even if the ID is validated and the SQL query is parameterized, the implementation above can still return someone else's document.

### 4.1. Creating a Clear Contract at the Business Boundary

The following Java 17 example clearly separates the document ID requested by the user from the identity provided by the authentication system:

```java
import java.util.Objects;
import java.util.Optional;
import java.util.regex.Pattern;

record AuthenticatedUser(String userId) {
    AuthenticatedUser {
        Objects.requireNonNull(userId, "userId");
        if (userId.isBlank()) {
            throw new IllegalArgumentException("User ID must not be blank");
        }
    }
}

record DocumentInfo(String id, String ownerId, String title) {}

interface DocumentReader {
    Optional<DocumentInfo> findOwnedDocument(
            String documentId, String ownerUserId);
}

final class DocumentNotFoundException extends RuntimeException {}

final class DocumentViewService {
    private static final Pattern DOCUMENT_ID =
            Pattern.compile("[A-Za-z0-9-]{1,64}");

    private final DocumentReader documents;

    DocumentViewService(DocumentReader documents) {
        this.documents = Objects.requireNonNull(documents, "documents");
    }

    DocumentInfo view(
            String requestedDocumentId,
            AuthenticatedUser authenticatedUser) {
        Objects.requireNonNull(authenticatedUser, "authenticatedUser");

        if (requestedDocumentId == null
                || !DOCUMENT_ID.matcher(requestedDocumentId).matches()) {
            throw new IllegalArgumentException("Invalid document ID");
        }

        // The client-requested ID does not grant access. The repository must
        // only return documents belonging to the authenticated identity.
        return documents.findOwnedDocument(
                        requestedDocumentId, authenticatedUser.userId())
                .orElseThrow(DocumentNotFoundException::new);
    }
}
```

In this example, `DocumentViewService` performs two separate checks:

- `requestedDocumentId` must match the published ID format: at most 64 characters from the allowed character set.
- The query must restrict the document by **ID and authenticated owner**.

A mandatory requirement at the interface layer: `AuthenticatedUser` **must be constructed from an identity authenticated and verified by the server**, such as from a security context provided by trusted middleware. `record AuthenticatedUser` does not prevent spoofing on its own; if a controller builds it from a `userId` field in client-sent JSON, the security guarantee **no longer holds**.

### 4.2. Not Disclosing Unauthorized Resources

In the example, if `DocumentReader.findOwnedDocument` does not find a document matching both conditions, it returns `Optional.empty()`. The API can map that case to HTTP `404` for both nonexistent documents and documents not belonging to the user, so as not to disclose the existence of private documents.

This is **an illustrative policy**, not a mandatory rule for every API. Some systems use `403 Forbidden` when the caller is authenticated but lacks permission. Choosing `403` or `404` should align with information protection goals, API conventions, and public documentation.

Do not solve hiding resource existence by skipping permission checks. **Public response and authorization decision are two distinct responsibilities**.

### 4.3. Testing Access Conditions with JUnit 5

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Optional;
import org.junit.jupiter.api.Test;

class DocumentViewServiceTest {
    private final DocumentReader fakeReader = (docId, ownerId) -> {
        if ("DOC-123".equals(docId) && "alice".equals(ownerId)) {
            return Optional.of(
                    new DocumentInfo("DOC-123", "alice", "Private document"));
        }
        return Optional.empty();
    };

    private final DocumentViewService service =
            new DocumentViewService(fakeReader);

    @Test
    void ownerCanReadDocument() {
        DocumentInfo document =
                service.view("DOC-123", new AuthenticatedUser("alice"));

        assertEquals("DOC-123", document.id());
        assertEquals("alice", document.ownerId());
    }

    @Test
    void anotherUserCannotReadDocument() {
        assertThrows(DocumentNotFoundException.class,
                () -> service.view(
                        "DOC-123", new AuthenticatedUser("bob")));
    }

    @Test
    void rejectsInvalidDocumentId() {
        assertThrows(IllegalArgumentException.class,
                () -> service.view(
                        "../DOC-123", new AuthenticatedUser("alice")));
    }
}
```

The test verifies `DocumentViewService`'s contract when the repository **enforces the owner condition**. However, a fake is only an in-memory substitute. To prove the real system does not omit `ownerUserId`, **integration tests against the real repository** are needed, along with verifying that the controller constructs `AuthenticatedUser` from a trusted security context. A passing test with a fake does not by itself prove the entire security boundary is correctly enforced.

### 4.4. Binding Both Resource and Owner in SQL

With JDBC, the real repository can use a **parameterized query**:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;

final class JdbcDocumentQueries {
    static Optional<DocumentInfo> findOwnedDocument(
            Connection connection,
            String requestedDocumentId,
            String authenticatedUserId) throws SQLException {

        String sql = """
                SELECT id, owner_id, title
                FROM documents
                WHERE id = ? AND owner_id = ?
                """;

        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, requestedDocumentId);
            statement.setString(2, authenticatedUserId);

            try (ResultSet result = statement.executeQuery()) {
                if (!result.next()) {
                    return Optional.empty();
                }

                return Optional.of(new DocumentInfo(
                        result.getString("id"),
                        result.getString("owner_id"),
                        result.getString("title")));
            }
        }
    }
}
```

Using `PreparedStatement` with `?` and `setString` ensures **data values are not concatenated into SQL syntax**. The `owner_id = ?` condition places the owner restriction directly into the query operation.

This example assumes the `documents` table has the corresponding columns and the caller manages the `Connection` lifecycle. In a real system, you should also check database account permissions, transactions, and whether other access paths could bypass the policy. Some database engines also support **row-level security (RLS)** to add an extra layer of control at the database when properly configured.

**Distinguish two layers of protection:** Parameter binding guards against interpreting values as SQL. The `owner_id` constraint enforces the owner-based read policy. **One layer does not replace the other**.

## 5. Places Where Data Easily Gets "Promoted" to Commands or Permissions

A trust boundary is crossed when data intended solely as a **value** is interpreted by the system as a **command, privileged path, code, or authorized identity**.

### 5.1. SQL: Values Must Remain Data

Do not concatenate input strings directly into SQL:

```java
// Wrong: input may be interpreted as part of the SQL statement.
String sql = "SELECT * FROM documents WHERE id = '" + requestedId + "'";
```

Instead, use `PreparedStatement` or a trusted parameter-binding mechanism from your data access library. You should not write your own full-character escaping function to replace parameter binding.

**An exception to understand:** The `?` placeholder is for **values**, not for replacing table names, column names, or sort directions. If an API allows sorting by a chosen field, map a finite set of choices to fixed server-defined column names:

```java
String orderBy = switch (sortField) {
    case "createdAt" -> "created_at";
    case "title" -> "title";
    default -> throw new IllegalArgumentException("Unsupported sort field");
};

// orderBy only receives values from a server-defined constant set.
String sql = "SELECT id, title FROM documents ORDER BY " + orderBy;
```

The snippet illustrates Java 17's `switch` expression. If requirements also allow choosing ascending/descending, the sort direction must be separately controlled via an allowlist rather than concatenating arbitrary client-supplied values.

### 5.2. HTML: Stored Data Is Not Automatically Safe to Display

User-entered content stored in the database can still contain characters that browsers interpret as HTML syntax. When rendering into a web page, apply **contextual output encoding** or use the framework's safe text-rendering mechanism.

For example, in a web UI, inserting a document title via an API that sets **text content** tells the browser to display it as plain text. Using an API that parses strings as HTML requires an appropriate sanitization/encoding mechanism depending on the exact context.

There is **no single escape function for HTML, JavaScript, URLs, CSS, and SQL**. Handling must match where the data will be interpreted. A **Content Security Policy (CSP)** can mitigate the impact of some XSS scenarios, but it does not replace rendering data properly.

### 5.3. File Paths: Avoid Using Arbitrary Strings as Privileged Paths

An image storage service should not let clients send any path and then call `Files.readString(base.resolve(input))` without a policy. Path strings can contain `..`, absolute forms, alternate encodings, or involve symbolic links, causing operations to reach outside the permitted directory.

A safer design is:

1. Use **server-managed file identifiers** instead of client-controlled paths.
2. Map the ID to a path inside a managed storage area.
3. Check resource access permissions and restrict operation types.
4. If relative paths must be accepted, define normalization rules, containment checks, and handle symbolic links as well as filesystem changes between check time and use time.

**Simply calling `Path.normalize()` does not protect against every case**, especially when symlinks and filesystem race conditions are present. Specific strategies must rely on the filesystem API and actual deployment model.

### 5.4. URLs: Where Is the Server Being Asked to Connect?

If an API accepts a URL and the server fetches its content, a client may try to make the server reach network destinations outside the allowed scope, including internal services. This risk category is commonly called **Server-Side Request Forgery (SSRF)**.

Do not rely on "the URL parsed successfully" to decide whether fetching it is allowed. Consider:

- Is accepting an arbitrary URL truly necessary, or should the client only **select a predefined source**?
- Which schemes, hosts, and ports are allowed by policy?
- After DNS resolution, does the network address remain within the allowed scope?
- Could redirects lead to a disallowed destination?
- Do network rules, timeouts, response size limits, and process permissions limit damage?

String filtering like `url.contains("trusted.com")` is not a reliable way to validate a host. In high-risk systems, combine destination controls, appropriate DNS/redirect verification, and **outbound connection restrictions at the network layer**.

### 5.5. OS Commands: Do Not Turn Data into Shell Syntax

If running an OS program is required, avoid concatenating input into a shell command string. Prefer APIs taking a **program name and separate argument list** like `ProcessBuilder` when truly necessary, combined with restricting allowed commands and process privileges.

Separating arguments does not by itself allow invoking **any arbitrary program or path**. Users do not gain the right to pick an arbitrary binary just because shell string concatenation was avoided.

## 6. Identifying and Preserving Data Provenance Across Layers

In a large application, the same value may travel through controllers, mappers, services, queues, caches, and databases. At each step, you need to know **what has been verified** and **what has not**.

```mermaid
flowchart TD
    A["Client sends documentId"] --> B["Validate ID syntax"]
    B --> C["Get authenticated user from security context"]
    C --> D["Check permission where resource is owned"]
    D --> E["Repository queries id + owner"]
    E --> F["Returned data"]
    F --> G["Render in safe context"]
    B -. "Syntactically valid does not grant permission" .-> D
```

A value passing validation does not become "trusted for every purpose":

- A syntactically valid `documentId` still requires permission checks.
- A `title` returned from the database still requires proper encoding when displayed in HTML.
- A `userId` from a token is only valid authentication evidence when the **token verification process** is trustworthy and enforces all relevant conditions.
- JSON that passes schema validation can still express invalid business behavior or be misused in another target system.

### 6.1. Separating Data Types or APIs by Assurance Level

An application can use more descriptive type names to represent processing stages:

```java
record CreateDocumentRequest(String title) {}

record AuthenticatedUserId(String value) {}

record ValidatedDocumentTitle(String value) {}
```

However, **naming a type `Validated...` is not enough to guarantee it was validated**. Object creation must go through the place that enforces the rules, preventing other paths from instantiating values assumed to be checked. In Java, consider restricting constructor or factory visibility, immutable types, and module conventions.

The goal is not wrapping every string, but clarifying distinctions **that matter for permissions and invariants**. For example, separating the `AuthenticatedUserId` type from a `requestedUserId` parameter helps reduce the risk of accidentally using the wrong source in a privileged operation.

### 6.2. Do Not Let Client Data Decide Internal Permissions

Examples to watch out for:

- An `X-Admin: true` header must not automatically turn the caller into an administrator.
- A JSON `ownerId` field must not implicitly decide ownership when creating a resource if policy requires taking it from the logged-in user.
- A `tenantId` in the URL path must not automatically grant access to that tenant; it must be checked against the principal's permissions.
- `isPaid` in a request must not authorize shipping when payment status must be confirmed by an authoritative system.

These values **may be accepted as a request or selection**, but the final decision must be made where sufficient information and authority exist.

## 7. Authenticating Identity from the Right Source, Checking Permissions on the Right Resource

### 7.1. Identity Does Not Reside in a Request Field Name

Suppose the client sends:

```json
{
  "documentId": "DOC-123",
  "userId": "alice"
}
```

If the server uses this `userId` as the owner when querying documents, any client can **claim to be someone else**. That is not authentication.

In applications using sessions or bearer tokens, the authentication layer must verify via a trusted mechanism and then construct a **principal**. For signed tokens, appropriate checks may include signature, allowed algorithm, issuer, audience, expiration, and system security conditions. Never simply decode the payload and immediately trust the `sub` field.

Data inside a verified token is still **identity/claims information**, not automatic permission for every resource. Authorization still depends on specific policy.

### 7.2. Checking Permissions Server-Side at the Action Point

An application might hide a "Delete" button in the UI for users lacking permission. This helps UX but does not protect the API if a caller sends the request directly.

**Permission checks must be performed on the authoritative side**, before the sensitive operation is accepted. In systems where multiple controllers, jobs, or queue consumers call business logic, checking in only one UI screen leaves other access paths exposed.

If permissions depend on state that can change concurrently, consider **atomicity** between permission checks, state checks, and updates. For example, checking that an order is "not cancelled" and updating it seconds later can fail if another process cancelled the order in between. When needed, use transactions, conditional updates, or concurrency mechanisms where data is owned.

### 7.3. Principle of Least Privilege

A component should only have the permissions it needs to fulfill its responsibility. For instance, a database account that only reads documents should not have permission to alter schemas of every table; a service that only needs to read a bucket should not have permission to delete every object.

**Least privilege** limits damage when a validation or authorization bug still slips through. Checking permissions in application code and restricting privileges at the database, storage, or network layer provides **complementary layers of defense**.

## 8. When Does Input Data Need Resource Limits?

An input can be syntactically valid yet **too large or too expensive**. For example, an API accepting `pageSize = 1_000_000` or allowing users to submit arbitrarily deeply nested JSON. Even without dangerous characters, processing it can exhaust CPU, memory, or database capacity.

Practical boundaries to consider:

| Resource/Capability | Useful Limit | Why |
| --- | --- | --- |
| Lists in requests | Maximum element count | Avoid excessive allocation and iteration |
| Text fields | Valid length and encoding | Avoid unexpected storage/processing costs |
| JSON/XML | Total size, depth, structure | Limit inputs causing abnormal resource consumption |
| Paginated queries | Max `pageSize`, clear sort order | Avoid scanning/returning oversized datasets |
| File uploads | Size, allowed content types, decompression limits | Reduce risk of processing malicious or oversized files |
| External API calls | Timeout, retry count, redirects, response size | Prevent external dependencies from holding resources too long |

Limits should be based on **product needs and system capacity**; there is no single fixed value for every API. Setting limits at the request-intake layer helps reject early; business and infrastructure layers still need to protect key invariants.

## 9. Logging and Error Responses for Untrusted Data

When input is rejected, the response should be clear enough for the client to fix the request without revealing internal details or other people's data.

Example:

```json
{
  "code": "INVALID_DOCUMENT_ID",
  "message": "Invalid document ID.",
  "correlationId": "req-921"
}
```

For documents the user has no permission to read, the API can return a `DOCUMENT_NOT_FOUND` error under the chosen policy, instead of confirming someone else's document exists.

In internal logs:

- Log error type, operation, component, and a trace ID useful for diagnosis.
- Avoid logging tokens, passwords, secrets, personal data, or full payloads unless necessary.
- If logging client-sent values, control format, length, and control characters to reduce **log injection** risk or log noise.
- Never return stack traces or internal SQL strings directly to users.

A `correlationId` should also be generated or validated by a trusted layer, rather than trusting and logging verbatim any header supplied by the client.

**Input errors are not automatically attacks.** Users make typos completely normally. The system should reject consistently, log selectively, avoid data leaks, and avoid generating floods of useless alerts.

## 10. Testing Trust Boundaries at Multiple Levels

A few unit tests checking regexes cannot prove an API is safe. Choose tests based on the **security decisions that need proof**.

| Decision to Verify | Appropriate Evidence |
| --- | --- |
| Document ID must match format | Validation unit tests with valid, empty, oversized, and disallowed characters |
| Must not read documents of other owners | Service unit tests with a fake, plus integration tests with the real repository |
| Identity must come from security context | API/security integration tests with an authenticated principal and spoofed `userId` field in request |
| Query must constrain by owner | Database integration tests with multi-owner data |
| Document content displays as text, not executable HTML | Render/web-layer tests with representative input data |
| URL/file access stays within permitted targets | Target policy tests and integration tests in a suitable isolated environment |
| Permissions cannot be bypassed by concurrent operations | Concurrency/transaction tests matching real risks and infrastructure |
| Error data does not leak secrets | Public response tests, log configuration review, and data filtering rules |

### 10.1. A Worthwhile Integration Test Scenario

Create two documents in the test database:

- `DOC-1` owned by `alice`.
- `DOC-2` owned by `bob`.

Then verify that querying the repository with `requestedDocumentId = "DOC-2"` and `authenticatedUserId = "alice"` **returns no document**, while querying the same ID with `bob` returns the right record. This test catches bugs if the real repository implementation accidentally omits the `owner_id` condition, which an in-memory fake in unit tests can hide.

Prepare test data and clean up/isolate test state consistently. If access permissions depend on tenants or more complex roles, include those conditions in the corresponding test cases.

### 10.2. Ask Yourself "What If an Attacker Controls This Field?"

This is a simple way to start **threat modeling** without heavy formal diagrams:

1. Mark data entry points: requests, files, queues, APIs, databases.
2. Identify privileged actions: reading documents, transferring funds, calling internal networks, executing queries.
3. Identify which values are controlled by clients or less-trusted sources.
4. Find where data is **promoted into permissions or control syntax**.
5. Check whether appropriate protections exist right at that boundary.
6. Write tests or verification checks for critical conditions.
7. Document assumptions and assurance scope so maintainers know when to revisit them.

For instance, an endpoint returning the current user's data should have no code path allowing the client to change `userId` to someone else and read additional data. The question is not just "is there validation?", but **"who is allowed to decide the value used for authorization?"**.

## 11. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| "Already logged in, so all request data is trusted." | Authentication does not validate every value and does not grant permission to every resource. |
| "Regex-validated, so SQL injection is impossible." | SQL needs parameter binding; regex does not replace safe usage mechanisms at the sink. |
| "Query uses `PreparedStatement`, so authorization isn't needed." | SQL parameterization and permission checks address two different risks. |
| "Data fetched from the database is safe." | Stored data may originate from users; it must be handled appropriately for each new destination context. |
| "Hiding a button in the UI blocks access." | Server-side authorization is required where the action is accepted. |
| "All authentication errors should return detailed info." | Unnecessary details can reveal account/resource existence or internal information. |
| "`Path.normalize()` stops all out-of-directory access." | Symlinks, paths, and race conditions must be handled using appropriate policies and filesystem APIs. |
| "Blocking URLs containing `localhost` suffices against SSRF." | Target rules must account for host, IP, DNS, redirects, network, and outbound privileges. |
| "Internal calls don't need contracts." | Each service still needs defined permissions, data semantics, and trust per the deployment model. |
| "A green service unit test proves complete security." | Integration, authn/authz paths, and real data sinks must also be checked. |

## 12. Self-Check Questions

**Question 1.** An API receives `userId` from JSON and `documentId` from the URL. Both have valid formats. Is that enough to allow reading the document?

*Hint:* No. Authenticated identity must come from a trusted server source and permissions on the document must be checked. A `userId` value in JSON does not prove who is calling.

**Question 2.** A repository uses `PreparedStatement` to find a document by ID, without constraining the owner. What risk remains?

*Hint:* The query may be protected against interpreting values as SQL syntax, but there is still a risk of **unauthorized resource access** if any user can read any document by ID.

**Question 3.** Why must a product name fetched from the database still be handled safely when displayed in HTML?

*Hint:* Content may originate from a user. Being stored in the database does not make a string safe in every context. It must be rendered as text or encoded appropriately for the display context.

**Question 4.** An API accepts a URL for the server to download a file. The URL is syntactically valid but points to an internal address. What else must be checked?

*Hint:* Allowed destination policy, scheme/host/IP, DNS/redirects, outbound network rules, timeouts, resource limits, and process privileges. Successfully parsing a URL does not mean permission to connect.

**Question 5.** If a client sends `X-Admin: true`, can the server treat that as admin permission?

*Hint:* No. Permissions must come from the system's trusted authentication/authorization mechanism. Untrusted headers can only be treated as input data, absent an architecture with a trusted gateway and explicit verification mechanism.

**Question 6.** Why is using a fake repository with a correct owner condition insufficient to prove security?

*Hint:* The real JDBC implementation could accidentally omit the `owner_id` condition. Multi-owner integration tests and verifying that the API layer extracts the principal from the security context are needed.

**Question 7.** An endpoint only returns `pageSize` rows of data, but lets clients request `pageSize = 10_000_000`. Is this a security issue even though the value is a valid integer?

*Hint:* There can be resource-exhaustion/availability risks. Limits should match requirements and system capacity, along with proper pagination and throttling.

**Question 8.** A class has type `ValidatedDocumentId`, yet its public constructor accepts any string. Can we trust every instance of this type is validated?

*Hint:* No. A type name does not enforce invariants on its own. An object creation mechanism that runs checks, restricts invalid construction paths, and has appropriate tests is needed.

## Key Takeaways

**A trust boundary is where you must re-establish what the data and sender are truly authorized to decide.** A syntactically valid request is not automatically authorized; an authenticated user is not automatically permitted on every resource; a string stored or passed through internal modules is not automatically safe at every destination.

In Java, make input provenance explicit, validate formats and limits against the contract, obtain identity from a trusted authentication layer, enforce authorization where resources are owned, and use safe APIs when passing data to SQL, HTML, file paths, OS commands, or network calls. Combine unit tests with integration tests at critical boundaries. When trust decisions are made explicit in code and verified, systems become **more reliable, easier to understand, and safer to change**.
