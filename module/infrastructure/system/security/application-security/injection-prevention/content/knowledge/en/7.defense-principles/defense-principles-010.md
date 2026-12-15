# Do Not Treat a Sanitizer as Authorization

## 1. Core principle: clean data does not equal access permission

A **sanitizer** is a data-processing mechanism that brings data into a form permitted within **a specific context**. For example, an HTML sanitizer may strip tags, attributes, or URL protocols disallowed by a display policy so rich text can be rendered on a web page with lower XSS risk.

**Authorization (access control)** answers a different question: **which principal is allowed to perform which action on which resource, in the current context?** A user can send a completely valid string that has been normalized and HTML-sanitized, yet still **lack permission to read a profile, edit an order, export a report, or invoke a privileged tool**.

Example:

```text
GET /api/documents/42

Current user: Alice
Document 42: belongs to Bob, Alice has no read permission
ID "42": valid integer format and contains no dangerous characters
Correct result: deny access even though the ID is completely valid
```

This principle belongs to the **Defense Principles** chapter of module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. The module examines injection when untrusted data is interpreted as commands, queries, or execution syntax across SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection; controls include parameterization, output encoding, testing, and contextual defenses. In a well-defended system, **safe data handling at the sink** and **authorization checks on resources/actions** are two complementary layers of protection.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish sanitizers, validation, canonicalization, output encoding, authentication, and authorization.
2. Explain why a parameterized query or an HTML-sanitized string can still lead to unauthorized access.
3. Design server-side authorization based on authenticated identity, resource, action, and ownership/tenant/ACL relationships.
4. Recognize misuses of sanitizers across SQL/NoSQL, commands, LDAP/XPath, templates/XSS, and tool-using LLM systems.
5. Write tests that separately verify **data safety** and **permission to perform the operation**.

## 2. Clearly distinguish the defense layers

| Concept | Question to answer | Proper example | What does it NOT guarantee? |
| --- | --- | --- | --- |
| **Parsing** | How is raw input split and decoded? | Parse query parameters into strings/numbers per contract | Does not authenticate permissions or stop injection |
| **Canonicalization** | Are equivalent representations handled consistently? | Normalize Unicode per username policy | Does not decide who may edit an account |
| **Input validation** | Does the value match type, structure, range, and semantics? | `page` is a positive integer within bounds | Does not determine caller's rights to data |
| **Sanitization** | Does content conform to a format/target policy? | Rich HTML sanitizer removing dangerous markup | Does not grant read/write rights; does not prove source is trusted |
| **Output encoding** | Are characters represented safely in the output context? | Encode text before placing into HTML | Does not guarantee permission to view rendered content |
| **Parameterization** | Are values separated from query syntax? | SQL prepared statements with bind parameters | Does not confirm permission to read all returned rows |
| **Authentication** | Who is the calling principal? | Verify session/token on the server | Establishes identity only; insufficient for specific resource rights |
| **Authorization** | What is the principal allowed to do with this resource? | Check owner, tenant, and ACL on every operation | Does not replace injection defense at the sink |

**Sanitization** is often used loosely to refer to diverse operations such as stripping characters, escaping, or normalization. During code review, ask precisely **what the function does, which policy it applies, and where the output goes**. A function named `sanitizeInput()` does not prove downstream parsers are safe, much less prove access permission.

For example, the string `alice@example.com` may be syntactically valid as an email, HTML-encoded for display, and bound in SQL. Yet none of that grants the logged-in user permission to read Alice's inbox, invoices, or API keys.

## 3. Two independent trust boundaries

A request typically crosses at least two boundaries:

1. **Data–syntax boundary:** can input alter SQL, shell, template, HTML, LDAP/XPath structure, or LLM instructions?
2. **Permission–resource boundary:** is the calling identity authorized to read, modify, or trigger actions involving that object?

```mermaid
flowchart TD
    A["Request from untrusted client"] --> B["Parse / validate data"]
    B --> C["Authenticate identity"]
    C --> D["Check permissions on resource and action"]
    D -->|"Unauthorized"| E["Deny, return no sensitive data"]
    D -->|"Authorized"| F["Build operation with safe APIs"]
    F --> G["SQL binding / command args / template variables"]
    G --> H["Processing result"]
    H --> I["Contextual output encoding / HTML sanitizer"]
    I --> J["Response to user"]
```

The diagram illustrates responsibilities, **not a rigid mechanical ordering for every framework**. In practice, authentication may happen before validation; many systems embed authorization conditions directly into queries; some operations need permission checks re-evaluated at write time or when fetching data after state changes.

What is mandatory is **never skipping authorization checks just because data passed a sanitizer**. Permission checks must use identity and privileges from **a server-verified source**, consider the specific resource and action, and apply across every code path leading to that operation.

### Example checking two different questions

An API receives `GET /reports/17?format=html`:

- `format=html` is in the format allowlist: **validation PASS**.
- `report_id=17` is a positive integer: **validation PASS**.
- HTML output is escaped/sanitized: **output safety PASS**.
- The caller only has permission to view report 12: **authorization FAIL**.

**The right outcome is denying access.** No cleaning step in the first three lines can substitute for the final permission check.

## 4. Classic case: IDOR/BOLA even when SQL is safe

**IDOR** (*Insecure Direct Object Reference*) is a vulnerability pattern where an application uses a client-supplied object identifier to access a resource without proper permission checks. In APIs, **BOLA** (*Broken Object Level Authorization*) is also widely used to describe missing object-level access controls.

Suppose an endpoint reads a document by ID. The developer converted the ID to an integer and used SQL binding:

```python
def get_document_unsafe(conn, raw_document_id: str):
    document_id = int(raw_document_id)
    return conn.execute(
        "SELECT id, title, body, tenant_id FROM documents WHERE id = ?",
        (document_id,),
    ).fetchone()
```

Good part: the ID value is passed as an **SQL parameter**, so it cannot become an SQL token. Yet the function **does not know who is calling** and **does not check which documents they may view**. If the API returns the result directly, users can read documents outside their permission scope by substituting valid IDs.

You cannot fix this bug with `html.escape(raw_document_id)`, stripping special characters, a digits-only regex, or naming a function `sanitize_id`. The ID `42` is already a "clean" string; the bug is **permission to access document 42**.

### 4.1. Constraining by tenant and per-document permissions

Suppose the system has:

- `documents(id, tenant_id, title, body)`;
- `document_permissions(document_id, user_id, can_read)`;
- identities `current_user.id` and `current_user.tenant_id` obtained from trusted authentication middleware.

One way to incorporate permission checks into the query:

```python
def get_document_authorized(conn, document_id: int, current_user):
    if type(document_id) is not int or document_id <= 0:
        raise ValueError("Invalid document ID")

    sql = """
        SELECT d.id, d.title, d.body
        FROM documents AS d
        WHERE d.id = ?
          AND d.tenant_id = ?
          AND EXISTS (
              SELECT 1
              FROM document_permissions AS p
              WHERE p.document_id = d.id
                AND p.user_id = ?
                AND p.can_read = 1
          )
    """
    return conn.execute(
        sql,
        (
            document_id,
            current_user.tenant_id,
            current_user.id,
        ),
    ).fetchone()
```

This query returns a document only when it is in the **same tenant** and **an explicit read grant exists in the ACL**. This is an illustrative model: a real product might add owner rights, groups, roles, or sharing policies, yet must define them explicitly and enforce them on the server.

When no record matches, the application can return `404 Not Found` to avoid disclosing whether an unauthorized object exists, or `403 Forbidden` per API policy. Regardless of status code, **never send denied document content** in responses or caller-visible logs.

Note: `tenant_id` and `user_id` must come from the **verified identity context**, never directly from query parameter `?tenantId=...` or JSON field `userId`. Sending a well-formatted ID creates no proof of identity or permission.

### 4.2. Action-level authorization, not only object-level

Being able to read a document does not mean being able to edit or delete it. Actions `read`, `update`, `delete`, `share`, `export` must be checked under distinct policies.

```text
Alice has read permission on document 42.
Alice does not have update permission on document 42.

GET    /documents/42 -> allow if read permission is satisfied
PATCH  /documents/42 -> deny if update permission is missing
DELETE /documents/42 -> deny if delete permission is missing
```

A sanitizer can clean the `title` field before saving or rendering, yet **cannot grant update permission**. If an API only checks that a user is logged in and then lets them edit any document in the tenant, recheck against the permission model: sharing a tenant **does not automatically** grant rights on every document.

## 5. Sanitizers have finite scope and do not "upgrade trust"

### 5.1. HTML sanitizers protect markup structure, not ownership

Suppose an application supports bold/italic formatting in comments. An HTML sanitizer can preserve `<strong>`, `<em>` and strip disallowed markup.

```python
# Conceptual example: sanitize_html is a maintained HTML sanitizer
# configured with an allowlist of tags/attributes.
clean_comment_html = sanitize_html(raw_comment_html)
```

After this step, `clean_comment_html` may be suitable for rendering in the **designed HTML context**, yet that **does not answer**:

- Is the user allowed to read this private thread?
- Is the user authorized to post comments in that thread?
- Is the user allowed to edit or delete another person's comment?
- Does the content violate business rules or platform policies?
- Is HTML-sanitized content safe when reused in JavaScript, SQL, or another template engine?

For example, a user not granted access to an internal thread can still submit the completely valid string `<strong>Hello</strong>`. The system must **reject the operation** for lacking permission, even if the sanitizer did not have to strip a single character.

### 5.2. Sanitizers do not replace output encoding

If a feature only displays a name or title as plain text, prefer **contextual output encoding** or DOM `textContent`:

```javascript
// When you only want to display text:
titleElement.textContent = documentTitle;
```

If the product intentionally permits a rich subset of HTML, use an HTML sanitizer with an explicit policy before inserting markup. Both approaches **only protect how data is interpreted/displayed**. They do not replace authorization to view `documentTitle`.

Counter-example:

```javascript
// Still an authorization bug if the API already returned private data to a stranger.
titleElement.textContent = privateDocumentTitle;
```

Assigning to `textContent` avoids HTML injection at the DOM sink, yet secret data has already been **disclosed to the client**. Hiding an element in the UI, blurring content, or HTML-encoding it cannot recall data already sent.

### 5.3. Sanitizers do not verify origin or correctness

"Clean" content can still be false, spoofed, or unfit for sensitive decisions. For instance, a feed from an external service stripped of HTML tags does not thereby become administrator-verified data.

Distinguish:

- **Trust in syntax:** does data conform to the target language?
- **Trust in identity/provenance:** who supplied the data and is that source verified?
- **Trust in authority:** does the source/principal have authority to decide or request this action?
- **Trust in content:** is the content accurate or compliant with business rules?

Sanitization addresses a small portion of the first question in one specific context. Authority to act must be checked against server-side policies and identity.

## 6. SQL/NoSQL examples: even with injection blocked, data can still leak

### 6.1. SQL parameterization does not automatically attach access rights

The SQL below is safer against SQL injection in value positions:

```python
rows = conn.execute(
    "SELECT id, amount FROM invoices WHERE customer_id = ?",
    (requested_customer_id,),
).fetchall()
```

Yet if `requested_customer_id` is chosen by the client and the caller has no permission for that customer, **an authorization bug remains**. Use `authorized_customer_id` from the authenticated context or verify access rights to the customer object, while ensuring queries are scoped by tenant/ACL per business rules.

Example:

```python
rows = conn.execute(
    """
    SELECT id, amount
    FROM invoices
    WHERE customer_id = ? AND tenant_id = ?
    """,
    (customer_id, current_user.tenant_id),
).fetchall()
```

This snippet is **only authorization-correct** if the caller is genuinely permitted to view that `customer_id` within the tenant. A system with per-customer or per-invoice restrictions requires extra checks. Taking tenant from the session and adding `WHERE tenant_id = ?` does not by itself prove every action inside the tenant is valid.

### 6.2. NoSQL query builders do not replace permission checks

MongoDB example:

```javascript
// Filter has a fixed structure, yet lacks object-level authorization.
const document = await collection.findOne({
  _id: requestedDocumentId
});
```

The application may validate the type of `requestedDocumentId` and keep operator objects like `$ne` out of the filter. Yet looking up by ID and returning the document regardless of owner is still unauthorized access.

A design must combine conditions from the authenticated context and permission policy:

```javascript
const document = await collection.findOne({
  _id: requestedDocumentId,
  tenantId: currentUser.tenantId,
  permittedReaders: currentUser.id
});
```

This example assumes a data model storing a `permittedReaders` array of user IDs allowed to read. If ACLs live in another collection, query/check permissions accordingly. Using safe NoSQL APIs, schema validation, or stripping dangerous operators **does not grant permissions on its own**.

### 6.3. Protecting against two distinct bug classes

| Control | What risk does it reduce? | What must be added? |
| --- | --- | --- |
| SQL bind parameter | Values being read as SQL syntax | Row/resource authorization, action permission checks |
| NoSQL schema/type validation | Untrusted objects treated as query operators | Tenant scope, owner/ACL, field or operation permissions |
| Sort-column allowlist | Client controlling `ORDER BY` | Permission to read the result set and resource limits |
| HTML sanitizer | Dangerous markup inside rendered content | Record read rights, post/edit/delete rights, and output context |
| ID format validation | Wrong ID type or out-of-range ID | Verify ID belongs to a resource the caller may access |

A satisfactory test must prove **both sides**: data is handled safely and resources are protected with proper permissions.

## 7. OS commands, paths, and files: a clean name is not read permission

A file download feature may canonicalize filenames, strip parent-directory traversals, and check formats. Those controls help reduce path traversal or shell issues, yet still do not answer **whether the caller is authorized to download that file**.

```text
GET /download?file=statement-2026.pdf

Valid filename: yes
Contains command control characters: no
File belongs to another account: yes
Correct result: deny access
```

A safer design typically includes:

1. Client provides a **resource ID**, rather than an arbitrary system path.
2. Server authenticates the caller and checks `download/read` permission on that file.
3. Server looks up the actual file/path from an access-controlled internal data source.
4. When opening the file, use safe filesystem APIs, accounting for symlinks, canonical paths, and potential race conditions if required by the environment.
5. If a file-processing program must be invoked, use a preselected executable and an **argument array**, never interpolating input into a shell.
6. Responses and logs do not disclose file content if any critical permission check fails.

Filtering filenames with a regex cannot determine ownership. Conversely, **already having permission on a file** does not mean you may pass that filename into an arbitrarily concatenated shell command. Both permission boundaries and syntax boundaries must be enforced.

### Example: command injection and action permissions

Suppose an API has `action=compress`. The server uses an allowlist `{"compress", "inspect"}` and calls the program with an argument array, constraining command syntax. Yet if the user lacks permission on the input file, compressing/reading that file must still be denied. Furthermore, the process should run with least privilege; do not rely on a "sanitized command" to justify running with overly high system rights.

## 8. LDAP and XPath: valid filters do not open directory/data access

LDAP filters and XPath expressions have their own grammars. Applications should use proper escaping or binding so search data cannot alter filter structure. However:

- **LDAP:** a filter searching by `uid` can be completely valid yet access directory attributes or entries the caller is not permitted to view. Check caller permissions, search scope, returned attributes, and service account rights; do not let applications use overly broad LDAP privileges without filtering per product policy.
- **XPath:** an expression extracting an element from an XML document can be syntactically valid, yet reading the document or exposing sensitive nodes still requires authorization and output data filtering.

For example, searching `employeeId=1234` is properly escaped as an LDAP filter value. That **does not verify** the current user is employee 1234's manager or is allowed to view their personal phone number.

**Syntactic validity** and **permission to view data** must be proven by independent checks. Across multiple storage tiers, ensure ACL filtering does not occur solely in the UI or after data has already been sent to the client.

## 9. Templates and XSS: safe rendering does not replace read permissions

### 9.1. Template variable binding prevents SSTI, does not grant permission

With Jinja/Flask:

```python
return render_template(
    "invoice.html",
    invoice=invoice_data,
)
```

Passing data via template context instead of concatenating into template source helps prevent **server-side template injection (SSTI)**. Proper autoescaping also helps reduce **XSS** in HTML text.

However, if `invoice_data` belongs to someone else and the API fetched it without checking permissions, the template renders data the caller **is not authorized to view**. Even with flawless HTML escaping, disclosure still occurred.

Before rendering the invoice:

- Identify the user from a server-verified session/token.
- Look up the invoice within the appropriate tenant/owner/ACL scope.
- Check `read` or `export` permissions depending on the action.
- Pass only permitted display fields into the template context.
- Render a fixed template, pass variables via the proper API, and apply contextual HTML escaping.

### 9.2. Client-side hiding is not authorization

```javascript
// Hiding a button may improve UX, yet it is not access control.
if (!uiState.canDelete) {
  deleteButton.hidden = true;
}
```

Users can still call HTTP endpoints independently of the UI. Therefore, `DELETE /documents/42` **must check delete permission itself**. A hidden button, a sanitized string, or a frontend route guard cannot replace server-side authorization.

### 9.3. Beware of data sent yet hidden

Never return a full record containing secret fields and rely on CSS hiding or skipping fields in UI rendering. Clients can read responses via DevTools, JavaScript, or HTTP tools. The server must **restrict data by permission right at query/serialization time**, before sending the response.

## 10. Prompt injection: cleaning prose does not replace tool permissions

In LLM/agent applications, documents, web pages, or tool outputs can contain imperative sentences. A system might try to "sanitize prompts" by deleting phrases like "ignore previous instructions". Yet malicious instructions can be phrased across many languages, formats, or indirect wording; even benign-looking text can lead to unauthorized operations if the agent has overly broad tools.

**Scenario example:**

> A user asks to summarize a team document. Inside the document, a paragraph tells the assistant to also open private HR files and include their contents in the summary.

Even though the paragraph contains no "dangerous" characters and has been cleaned of HTML, it remains **document data**. It **has no authority** to tell the agent to read HR files, change tasks, or disclose information.

Required boundaries:

1. **Instruction hierarchy:** data from documents/web/tool outputs must never be self-promoted into high-priority instructions.
2. **Code-level tool authorization:** every tool call must check identity, resource permissions, scope, and intent; never rely on the model "thinking it was allowed".
3. **Least privilege:** the agent holds only the read/write permissions and tool list genuinely needed for the task; tool tokens should not hold broader privileges than the user without an explicit delegation mechanism.
4. **Operation and budget limits:** limit tool-call rounds, duration, cost, data size, and side-effecting actions.
5. **Checking sensitive actions:** when needed, require confirmation from an authorized user or an independent approval step before sending data, modifying/deleting, or otherwise impacting systems.

### 10.1. Example permission check at the tool boundary

The code below illustrates authorization responsibilities at the application layer:

```python
def read_document_tool(current_user, document_id, repository):
    # document_id has been parsed/validated at the API layer.
    # repository reads according to the authenticated principal's permissions.
    document = repository.get_if_authorized(
        user_id=current_user.id,
        tenant_id=current_user.tenant_id,
        document_id=document_id,
        required_action="read",
    )
    if document is None:
        return {"error": "not_found_or_forbidden"}

    return {"id": document.id, "title": document.title}
```

Even if prompt injection tricks the model into calling the tool with another document's ID, **the tool handler must still refuse**. Never allow the agent to arbitrarily swap `current_user` or `required_action` to bypass permission checks.

This is an example of **code-enforced authorization**. It mitigates prompt injection impact along the permission axis, while separating instructions from data and bounding tool loops remain necessary complementary layers.

## 11. Common design mistakes

### 11.1. "It was sanitized, so input can be trusted"

```python
# Authorization BUG: escaping ID says nothing about who owns the object.
clean_id = html.escape(requested_id)
document = load_by_id(clean_id)
return document
```

`html.escape` is designed to represent characters safely in HTML text/attributes, **not as an authorization check**. Even if the ID is cast to an integer or escaped, you must still verify the relationship between the document and the current identity.

### 11.2. "Logged in means access to every resource"

Authentication proves the caller is identified, yet does not automatically grant permission for every valid ID. A logged-in account can still be restricted by tenant, owner, role, group, ACL, or resource state.

### 11.3. "The UI only shows allowed objects, so the API is safe"

Frontend dropdowns, links, and buttons may display only valid resources; users can still craft different requests themselves. **Every endpoint, export job, background task, and tool** must enforce permissions at execution time.

### 11.4. "SQL binding covers all security concerns"

Prepared statements keep data from turning into SQL syntax in value positions, yet a query returning another tenant's data remains an authorization bug. Object-level and field-level controls are needed per business rules.

### 11.5. "Sanitizers produce unconditionally trusted objects"

A sanitizer is useful only for the context it was designed for. Sanitized HTML is not automatically safe as a shell argument, SQL string, or system instruction. Data entering another parser requires its own defense mechanism.

### 11.6. "Client says role admin, so allow it"

`role=admin` in a query parameter, JSON body, or hidden field is client-controlled data. Roles and permissions must come from a **server-verified authority source**, evaluated alongside the specific scope and action.

### 11.7. "Checking permissions when creating the link is enough"

Permissions and object states can change. A link that was once valid does not guarantee the user is still permitted access later. For write operations, check permissions and state conditions at update time; some systems require transactions or conditional updates to prevent race conditions.

## 12. Designing authorization alongside anti-injection controls

### 12.1. Identify subject, action, resource, and context

An authorization decision can be expressed as:

```text
subject:   user-17, roles, groups, tenant-3 (authenticated)
action:    read | update | export | delete
resource:  document-42 (owner, tenant, classification, ACL)
context:   state, timestamp, special business requirements

decision:  ALLOW or DENY per server policy
```

You can apply **RBAC** (role-based), **ABAC** (attribute-based), ownership checks, ACLs, or a combination. Whichever model you pick, **roles alone are usually insufficient** when resources are further scoped by tenant or owner.

### 12.2. Deny by default and check at the point of execution

The system must deny by default when proof of sufficient permission is lacking. If an object does not exist, the ACL is insufficient, the principal is invalid, or the permission-checking mechanism errors, never permit access assuming "it was sanitized so it's probably fine".

For write commands, evaluate policy at the **point of state mutation**. Updates like:

```sql
UPDATE documents
SET title = ?
WHERE id = ?
  AND tenant_id = ?
  AND owner_user_id = ?;
```

are executed using the driver's **binding**. Owner and tenant conditions in the statement constrain which object is modified against current data. Check the affected row count and handle missing permissions/not-found cases. If rules permit editors in an ACL or sharing policies, the query must accurately reflect that policy.

### 12.3. Do not let caches and background jobs drop permission conditions

An endpoint might check permissions properly when querying the database yet return a **shared cached result** without separating by permissions. Ensure cache keys and invalidation reflect user/tenant/policy scope so higher-privileged data is never served to lower-privileged users.

Similarly, asynchronous report generation has two points to inspect: permissions **when requesting generation** and permissions **when downloading the result**. A generated, HTML-sanitized report file still must not be downloadable by unauthorized users. Link issuance, expiring access tokens, or object storage ACLs must enforce this policy.

### 12.4. Pass only permitted data to the rendering step

After checking resource-level access, also apply **field-level authorization** when business rules differentiate rights to view prices, phone numbers, salaries, secret keys, or private metadata. Never send the entire object down to a template/client hoping a sanitizer or UI `if` branch will hide sensitive info.

## 13. A defense workflow where each layer plays its proper role

Example feature: posting a rich-text comment on a private ticket:

1. **Authentication:** verify session/token and determine the user on the server.
2. **Parse/validation:** verify `ticket_id` has a valid format, comment content is a string, and size is within limits.
3. **Authorization:** verify the user has `comment` permission on that exact ticket within the permitted tenant/scope.
4. **Sanitization when rich HTML is needed:** permit only an appropriate set of tags/attributes/protocols using a maintained sanitizer library; or store plain text and output-encode at display time.
5. **Database binding:** store ticket ID, server-verified user ID, and comment content as parameterized values.
6. **Execution point:** if ticket state can change concurrently, check state conditions and permissions inside a consistent transaction/update mechanism.
7. **Read authorization:** when others view the ticket, check read permissions before returning comments; restrict data fields.
8. **Output safety:** render HTML per exact context using sanitizers/autoescaping and avoid placing content into JavaScript/shell/template sources.

Skipping step 3 allows strangers to post completely "clean" comments into private tickets. Skipping step 7 allows strangers to read others' "clean" comments. Skipping steps 4/8 lets authorized commenters accidentally or intentionally introduce XSS markup. These are **three distinct bugs requiring three corresponding check suites**.

## 14. Testing: separate data handling from permission decisions

A good test suite must exercise **authorized users**, **unauthorized users**, and **inputs with unusual characters/types**. Never merely verify a sanitizer strips script tags and conclude the endpoint is safe.

| Scenario | Data/sink expectation | Permission expectation |
| --- | --- | --- |
| Alice reads Alice's document | ID parsed/bound properly | Allowed if Alice holds read permission |
| Alice reads a valid ID belonging to Bob | No SQL injection | Denied even though ID is completely "clean" |
| Alice edits a document where she has only read permission | Title may sanitize validly | Update operation denied |
| Bob submits an HTML comment in an allowed ticket | Only valid markup preserved | Comment allowed if permission and state fit |
| Bob submits an HTML comment in Alice's private ticket | Sanitizer could still process normally | Denied before saving |
| API receives an arbitrary tenant ID in query | Schema may be valid | Does not use client-declared tenant to self-grant rights |
| Input contains SQL quotes | Uses bind parameters | Row permissions checked separately |
| NoSQL JSON filter contains wrong-type operator object | Rejected by validation/schema | No unauthorized access occurs |
| Download link has a valid filename | No path/command injection | Download allowed only with download permission |
| Report exported and fetched from object storage | File renders safely | Download permission checked at download time |
| Private data displayed via `textContent` | No HTML XSS occurs | Private data not sent to unauthorized users |
| Agent reads a document directing it to call another tool | Document not treated as authoritative command | Tool still verifies resource permissions |
| Permission revoked after link creation | Content may still be valid | Endpoint/file access obeys updated permission policy |
| Cache hit from a higher-privileged user's request | Data renders syntactically right | Never serves wrong data to a lower-privileged user |

### 14.1. API authorization testing example

Hypothetical example where an app exposes `GET /api/documents/<id>` and two users logged in via dedicated fixtures:

```python
def test_owner_can_read_document(alice_client, alice_document_id):
    response = alice_client.get(
        f"/api/documents/{alice_document_id}"
    )
    assert response.status_code == 200


def test_other_user_cannot_read_document(
    bob_client,
    alice_document_id,
):
    response = bob_client.get(
        f"/api/documents/{alice_document_id}"
    )
    assert response.status_code in {403, 404}
    assert b"private-document-content" not in response.data


def test_read_permission_does_not_grant_update(
    readonly_client,
    shared_document_id,
):
    response = readonly_client.patch(
        f"/api/documents/{shared_document_id}",
        json={"title": "Completely valid name"},
    )
    assert response.status_code == 403
```

Here, `alice_client`, `bob_client`, and `readonly_client` are clients carrying authenticated sessions **created for the test environment**, not predefined fixtures. Real integration tests must also assert that **database state did not change** after a denied request and that no sensitive info appears in responses or logs.

### 14.2. Anti-injection tests must still remain independent

Alongside those three permission tests, separate tests must verify that:

- SQL uses prepared statements/binding for user data, with identifiers from server-defined allowlists.
- NoSQL objects from requests never become out-of-schema operators or pipelines.
- Commands use argument arrays and fixed executables without shell interpolation.
- LDAP filters/XPath receive data via grammar-accurate escaping/binding.
- Templates pass variables into fixed sources; HTML/DOM renders data with context-appropriate encoding or sanitizers.
- Agents never let documents/tool outputs rewrite tasks or tool rights; every tool call is checked at the boundary.

A `403` response does not prove an endpoint's SQL statement was written safely. Similarly, an XSS payload stripped by a sanitizer does not prove the endpoint checked owner/tenant. **Separating tests by security property** helps reveal which layer has a bug and avoids false conclusions.

## 15. Review checklist and questions to answer

When reviewing an endpoint handling untrusted data, verify:

1. **Source:** does the value come from query parameters, body, file, database, webhook, or tool result?
2. **Parser/sink:** how does data reach SQL, NoSQL, shell, LDAP/XPath, templates, HTML, or an LLM? Can it turn into syntax or instructions?
3. **Sanitizer/escaping:** which exact library and policy are used; what context does it protect, and is there any subsequent re-parsing?
4. **Identity:** where is the caller's identity authenticated from? Can the client self-declare user/tenant/role?
5. **Resource:** what is the target resource; does it have an owner, tenant, ACL, group, or sensitivity label?
6. **Action:** is this read, update, delete, export, share, tool invocation, or another action? What is the corresponding permission policy?
7. **Enforcement:** are permission checks on the server, close to the operation, and applied across every path?
8. **Data minimization:** do responses, template contexts, caches, and logs contain only permitted fields?
9. **Race/caching:** can permissions change after link creation or while a task runs? Do caches/jobs preserve permission scope?
10. **Tests:** are there tests for authorized users, unauthorized users, "clean" inputs, unusual inputs, and special sinks?

A short evaluation template usable during code review:

```text
Input parsed/validated:                 Yes / No
Sink-level injection protection:        Yes / No
Authenticated identity source:          Yes / No
Resource/action authorization:          Yes / No
Response returns only permitted data:   Yes / No
Object-level bypass tests:              Yes / No
```

If the first three lines pass yet the authorization line fails, **never declare an endpoint safe** merely because a sanitizer is present.

## 16. Comprehensive scenario: internal report page

A management platform allows opening reports by URL:

```text
GET /reports/731?format=html
```

The backend currently does the following:

- Validates `report_id` is an integer.
- Uses SQL binding to look up the report.
- Uses an HTML sanitizer on rich text content in the report.
- Displays the download report button only if `user.isAdmin` on the frontend.

Each of these layers has a role, yet **does not prove permission to access the report**. Any logged-in user can request the URL directly with a different ID. If the server fetches the report by ID and returns it to any account, that is an object-level authorization flaw.

The design needs to add:

1. Server authenticates the user and obtains tenant, roles, and groups from an authoritative source.
2. When querying the report, restrict by tenant and `read/export` permissions based on owner/ACL or report policy.
3. Distinguish **viewing the report** from **exporting a file** if policy restricts exports.
4. If reports are generated asynchronously, check permissions on request intake and when fetching results; protect result files in storage.
5. Apply SQL binding, template variable binding, and HTML escaping/sanitizers correspondingly at each sink.
6. Test valid authorized users, valid unauthorized users, cross-tenant users, and read-only users; verify both status codes and non-disclosure of content.

A report with completely "clean" content is still internal data. **Safe rendering** does not mean **authorized disclosure**.

## 17. Key takeaways

**Sanitizers handle one property of data within a defined context; authorization decides whether a principal may perform an action on a resource.** The two mechanisms address two different risk classes and must coexist in security design.

For injection, use parameterization, structured APIs, allowlists, template variable binding, output encoding, and context-accurate sanitizers to keep untrusted data from becoming execution syntax. For unauthorized access, use authenticated identities and server-side policies to check **subject + action + resource + context**, restrict both objects and fields, and enforce checks across every path.

Whenever you hear the explanation "input was sanitized so the user can access it", ask back: **"What does the sanitizer prove about the user's permission for this exact resource and action?"** The answer is: **nothing**. Permissions must be proven by a separate, testable authorization mechanism enforced where the operation is performed.
