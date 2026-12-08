# Action-Level and Business-Object Authorization

## 1. Why Does MVC Need Multi-Level Authorization?

In a Model–View–Controller application, the Controller receives requests and coordinates business workflows; the Model represents domain state and rules; the View presents data along with actions the user may take. However, simply being logged in does not mean a user is allowed to perform every action or access every object.

For example, in a book management system, a staff member may be permitted to view the book list, yet only allowed to edit books belonging to their own branch. A manager can edit books across the entire branch; an administrator can archive or delete books. Permissions may also depend on book state: only books in draft state can be edited.

Therefore, at least two questions must be checked:

- **Is the user allowed to perform this action?** For example, permission `BOOK_EDIT`, `BOOK_DELETE`, or `BOOK_PUBLISH`.
- **Is the user allowed to perform that action on this specific object?** For example, only the owner or staff within the same tenant/branch may edit the book.

In some systems, decisions also depend on attributes and context such as resource state, organizational unit, time, data classification level, or relationship between the user and the object. Authorization must be enforced server-side at business and data boundaries; the UI merely reflects permitted actions to support user experience.

## 2. Distinguishing Authentication and Authorization

**Authentication** answers the question "who is sending the request?". The application verifies identity via session, token, certificate, or another appropriate mechanism.

**Authorization** answers the question "what is this identity allowed to do, on which resource, under what conditions?". Successful authentication only supplies the identity and permission claims for the system to make decisions; it does not grant access to every resource.

Examples:

- An unauthenticated user requests the management page: the application requires authentication.
- A logged-in user lacks `BOOK_EDIT` permission: the application denies the edit book action.
- A user has general book-editing permission but accesses a book belonging to another tenant: the application denies access to that object.
- A user has permission to edit that specific book, but the book is already published and domain rules prohibit content edits: this may be a business state conflict rather than missing identity permissions.

Do not collapse all denial cases into a single error. Authentication, object-level authorization, and state rules carry distinct semantics and require appropriate responses and logging.

## 3. Action-Level Authorization

Action-level authorization determines which types of operations a user or group of users is permitted to perform. Common permissions include:

| Permission | Action |
|---|---|
| `BOOK_VIEW` | View book details |
| `BOOK_CREATE` | Create a new book |
| `BOOK_EDIT` | Edit book information |
| `BOOK_DELETE` | Delete or request deletion of a book |
| `BOOK_PUBLISH` | Publish a book |
| `BOOK_EXPORT` | Export book data |

Permissions should describe clear business actions. An overly broad permission like `ADMIN_ACCESS` may seem convenient initially but makes applying the principle of least privilege difficult. Overly granular permissions can also make the system hard to manage. Choose granularity suited to the use cases and organizational policy.

### Roles and Permissions

Role-Based Access Control (RBAC) groups permissions into roles. For example:

| Role | Grantable Permissions |
|---|---|
| `LIBRARIAN` | `BOOK_VIEW`, `BOOK_CREATE`, `BOOK_EDIT` |
| `BRANCH_MANAGER` | The above permissions plus `BOOK_DELETE`, `BOOK_EXPORT` within the branch scope |
| `PUBLISHER` | `BOOK_VIEW`, `BOOK_PUBLISH` |
| `AUDITOR` | `BOOK_VIEW`, `BOOK_EXPORT` in read-only mode |

Roles simplify administering permissions by job function. In application code, checking specific permissions is often more flexible than checking role names everywhere. When a user holds multiple roles, effective permissions are typically the union of granted permissions per policy.

Never assume a role name proves permission on all resources. A `BRANCH_MANAGER` may hold permission to edit books in their own branch but not in another branch. Object scope must be checked separately.

### Checking Permissions in Spring Security

Spring Security can enforce authorities at the request or method layer. Example request-level configuration:

~~~java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    return http
            .authorizeHttpRequests(authorize -> authorize
                    .requestMatchers(HttpMethod.POST, "/books")
                        .hasAuthority("BOOK_CREATE")
                    .requestMatchers(HttpMethod.PUT, "/books/**")
                        .hasAuthority("BOOK_EDIT")
                    .requestMatchers("/admin/**")
                        .hasAuthority("SYSTEM_ADMIN")
                    .anyRequest().authenticated())
            .build();
}
~~~

This is an abbreviated example; the application must configure authentication and CSRF appropriately. `hasAuthority` matches the exact authority name. `hasRole("ADMIN")` in Spring Security typically checks for an authority prefixed with `ROLE_`, such as `ROLE_ADMIN`.

Request-level authorization provides an early line of defense for groups of endpoints. It does not yet answer whether the user may edit a book with a specific ID. An endpoint `PUT /books/{id}` may pass action-level checks and still need permission checks against the requested record.

## 4. Object-Level Authorization

Object-level authorization determines whether a user may access or act upon a specific resource. An object may be a book, order, record, invoice, document, or tenant-scoped entity.

Decisions typically rely on:

- **Ownership:** the creator or owner has read/edit access to the object.
- **Organizational scope:** users act only on data belonging to their tenant, branch, or department.
- **Relationship:** an assignee, project member, or transaction participant holds appropriate permissions.
- **Attributes:** classification level, status, validity window, or data type.
- **Action:** the same person may view an object without being allowed to edit, delete, or export it.

For example, employee A has `BOOK_EDIT` but may only edit books in branch A. Employee B holds the same permission yet cannot edit books in branch A. Action permissions are identical; decisions on specific objects differ.

### Decision Matrix

| User | Action | Object | Example Outcome |
|---|---|---|---|
| Branch A employee | View | Branch A book | Allowed |
| Branch A employee | Edit | Branch A book created by another user | Per branch policy; may be allowed |
| Branch A employee | Edit | Branch B book | Denied |
| Book owner | Edit | Own book in draft state | Allowed if action permission is held |
| Book owner | Edit | Published book locked from editing | Denied per state rule |
| View-only user | Delete | Any book | Denied |

The matrix is an example policy. Specific rules must derive from business requirements and be enforced uniformly across Services, queries, and APIs.

## 5. RBAC, ABAC, and Relationship-Based Authorization

Three approaches are commonly combined:

**RBAC (Role-Based Access Control):** permissions are grouped by role. For example, `LIBRARIAN` holds `BOOK_VIEW` and `BOOK_EDIT`. RBAC is easy to administer when permissions align with relatively stable job functions.

**ABAC (Attribute-Based Access Control):** decisions are based on attributes of the subject, resource, action, and environment. For instance, allow editing if `user.branchId == book.branchId`, `book.status == DRAFT`, and the request occurs within designated working hours. ABAC fits policies dependent on multiple attributes.

**Relationship-Based Access Control (ReBAC):** decisions depend on the relationship between the user and the resource. For instance, the user is the owner, a project member, an assignee, or the owner's manager.

In real systems, RBAC can establish baseline action permissions, ABAC can constrain by tenant/status, and ownership relationships can determine access to individual records. You do not need a complex policy engine if a few clear conditions in a Service satisfy requirements.

## 6. Enforcing Authorization in the Right MVC Layer

Do not enforce permissions in only one place if multiple paths reach the same use case. Layers typically collaborate as follows:

| Layer | Authorization Responsibility |
|---|---|
| Security filter / request mapping | Block groups of endpoints or HTTP methods needing an authority early |
| Controller | Coordinate requests; may prepare permitted-action flags for the View |
| Application Service | Protect the use case and check permission to perform the action |
| Object policy / Domain policy | Check user-to-object relationship and related business conditions |
| Repository/query | Scope data by tenant, owner, or allowed boundary |
| View | Show/hide buttons or links for usability; not a security boundary |

The most critical enforcement point is where every invocation path into the use case must pass. If a Service can be called from a Controller, another API, or a background job, checking permissions only inside one Controller is insufficient. Enforce checks in the Service or an application policy shared by all callers.

### Book Policy Example

Suppose each book has `ownerId` and `tenantId`. The user needs authority `BOOK_EDIT`; additionally, they must be the owner or hold permission to edit any book within the tenant.

~~~java
import java.util.Set;
import java.util.UUID;

public record Actor(
        UUID userId,
        UUID tenantId,
        Set<String> authorities
) {
    public boolean hasAuthority(String authority) {
        return authorities.contains(authority);
    }
}

public class BookAccessDeniedException extends RuntimeException {
    public BookAccessDeniedException() {
        super("Not permitted to perform this action on this book");
    }
}

public class BookAuthorizationPolicy {
    public void requireCanEdit(Actor actor, Book book) {
        boolean sameTenant = actor.tenantId().equals(book.tenantId());
        boolean owner = actor.userId().equals(book.ownerId());
        boolean manager = actor.hasAuthority("BOOK_EDIT_ANY");

        if (!sameTenant || (!owner && !manager)) {
            throw new BookAccessDeniedException();
        }
    }

    public void requireCanManage(Actor actor, Book book) {
        boolean sameTenant = actor.tenantId().equals(book.tenantId());
        boolean owner = actor.userId().equals(book.ownerId());
        boolean manager = actor.hasAuthority("BOOK_MANAGE_ANY");

        if (!sameTenant || (!owner && !manager)) {
            throw new BookAccessDeniedException();
        }
    }
}
~~~

The example assumes `Book` exposes `tenantId()` and `ownerId()`, and the policy is registered as a bean injected into the Service. `BookAccessDeniedException` is an application exception; the web layer maps it to `403 Forbidden` without forcing the Domain Model to depend on Spring Security. The policy decides object-level permission only; the `BOOK_EDIT` action permission is checked separately. Even if the user has the action permission, if they belong to a different tenant or lack the required relationship to the book, the policy denies access.

### Protecting the Use Case in the Service

~~~java
@Service
public class BookApplicationService {
    private final BookRepository books;
    private final CurrentActor currentActor;
    private final BookAuthorizationPolicy authorization;

    public BookApplicationService(
            BookRepository books,
            CurrentActor currentActor,
            BookAuthorizationPolicy authorization) {
        this.books = books;
        this.currentActor = currentActor;
        this.authorization = authorization;
    }

    @PreAuthorize("hasAuthority('BOOK_EDIT')")
    @Transactional
    public void rename(UUID id, String newTitle) {
        Actor actor = currentActor.require();
        Book book = books.findByIdAndTenantId(id, actor.tenantId())
                .orElseThrow(BookNotFoundException::new);

        authorization.requireCanEdit(actor, book);
        book.rename(newTitle);
        books.save(book);
    }
}
~~~

The example assumes `CurrentActor` obtains identity from the authenticated security context rather than reading `userId` or `tenantId` from the request body. `findByIdAndTenantId` scopes the query to the current tenant; if a record belongs to another tenant, the application can return `404` to avoid disclosing its existence. `@PreAuthorize` must be enabled via `@EnableMethodSecurity` and calls must pass through the Spring proxy; self-invocation within the same bean can bypass the method interceptor.

The `rename` method performs the object policy check after loading the object inside the transaction. `book.rename` must still uphold domain invariants, such as disallowing edits on locked books. If the user is authorized to access the book but the action is invalid due to state, that is a business error and should be represented separately from missing permissions.

## 7. Scoping Data Queries by Permission

Authorization does not apply only to write operations. Read queries can also leak data if all records are fetched and only partially hidden in the View.

For example, instead of:

~~~java
List<Book> books = repository.findAll();
return books.stream()
        .filter(book -> policy.canView(actor, book))
        .toList();
~~~

you can scope directly in the query:

~~~java
List<Book> books = repository.findVisibleTo(
        actor.tenantId(),
        actor.userId(),
        actor.authorities());
~~~

This illustrates a repository contract; how the policy is expressed in SQL/JPQL depends on the data model. Filtering at the query layer avoids fetching and accidentally returning out-of-scope data. For complex policies, ensure query predicates match the central policy so two implementations do not diverge.

For batch operations such as exports, multi-record deletions, or bulk updates, enforce the exact same object restrictions across the entire target set. Never trust an ID list supplied by the client; every ID must pass permission and tenant scope checks.

## 8. Preventing IDOR and Direct Access by ID

Insecure Direct Object Reference (IDOR) occurs when an application uses a client-supplied ID to access an object without verifying whether the user is authorized for that object.

Example:

~~~http
GET /orders/10025
~~~

If the user changes the ID to `10026` and the server returns someone else's order simply because the ID exists, the endpoint has an IDOR vulnerability. UUIDs are harder to guess than sequential integers, yet they are not an authorization mechanism. Clients can obtain IDs from logs, links, shared data, or other sources.

To prevent IDOR:

- Authenticate the user on every protected request.
- Query resources within the permitted tenant/owner scope whenever possible.
- Check permission on the exact object before reading or mutating data.
- Enforce checks across read, update, delete, download, export, and auxiliary APIs.
- Do not rely on hiding IDs, buttons, or URLs in the View.
- Test by substituting object IDs belonging to other users or tenants.

Policy may return `404` for out-of-scope resources to avoid revealing existence, or `403` when the system intentionally indicates a resource exists without caller access. Pick one consistent convention per security requirements.

## 9. Authorization vs. Business State Rules

Action permissions and object state must be evaluated separately. For example, a user holds `BOOK_PUBLISH`, yet a book can only be published after review and with complete metadata.

The policy determines whether the user is permitted to publish books within their scope; the Model or Service continues checking state and invariants before transitioning state.

~~~java
@PreAuthorize("hasAuthority('BOOK_PUBLISH')")
@Transactional
public void publish(UUID id) {
    Actor actor = currentActor.require();
    Book book = books.findByIdAndTenantId(id, actor.tenantId())
            .orElseThrow(BookNotFoundException::new);

    authorization.requireCanManage(actor, book);
    book.publish();
    books.save(book);
}
~~~

`book.publish()` must itself verify domain preconditions such as the book being in `REVIEWED` state. If preconditions fail, it raises an appropriate business exception. A user lacking the authority or object relationship is rejected by the authorization policy. Maintaining this distinction keeps UI messages accurate and prevents logs from conflating authorization errors with state conflicts.

## 10. Displaying Permitted Actions in the View

The View can receive a set of permitted action flags to decide which buttons to render:

~~~java
public record BookDetailView(
        UUID id,
        String title,
        String statusLabel,
        boolean canEdit,
        boolean canDelete,
        boolean canPublish
) {}
~~~

The Controller or mapper computes these flags using the same policy enforced in the application layer. The template can render:

~~~html
<a th:if="${book.canEdit}"
   th:href="@{/books/{id}/edit(id=${book.id})}">Edit</a>

<form th:if="${book.canDelete}"
      th:action="@{/books/{id}(id=${book.id})}"
      method="post">
  <input type="hidden" name="_method" value="delete" />
  <button type="submit">Delete book</button>
</form>
~~~

This serves solely to improve user experience. Users can craft requests manually or edit HTML in the browser. Endpoints handling `PUT`, `POST`, or `DELETE` must still verify both action and object-level permissions. Never accept `canEdit` sent back from a form as proof of authorization.

## 11. Distinguishing 401, 403, and 404

HTTP responses should reflect the access policy:

| Status | Common Meaning | Example |
|---|---|---|
| `401 Unauthorized` | Request lacks a valid authenticated identity | Expired session or missing/invalid bearer token |
| `403 Forbidden` | Authenticated but not allowed to perform the action | User lacks `BOOK_DELETE` |
| `404 Not Found` | Resource does not exist or is intentionally hidden because caller lacks access | ID does not belong to current tenant |

Not every application must return `404` for out-of-scope resources. However, if you use it to prevent resource enumeration, apply it consistently across APIs, HTML pages, exports, and auxiliary endpoints so response differences do not create side channels.

## 12. Key Security Considerations

**Deny by default:** if no explicit rule permits access, deny it. Avoid making new endpoints public merely because a matcher was omitted.

**Least privilege:** grant only the minimum permissions needed for the job. Admin roles should not be assigned by default to application accounts or background jobs.

**Never trust client data:** `ownerId`, `tenantId`, roles, permissions, statuses, and `isAdmin` flags sent in forms are not authoritative. Obtain identity/permissions from the security context and server data.

**Check every entry path:** the same use case may be invoked from an HTML Controller, REST Controller, scheduled job, or message consumer. Enforce checks in the shared application service/policy, and define explicit system identities for background jobs.

**Avoid TOCTOU:** if permissions are checked and the object is updated in two separate transactions or points in time, state or relationships can change between check and write. For sensitive operations, load the object and run policy checks within the same transaction; use optimistic/pessimistic locking or conditional updates when needed.

**Restrict caching:** responses or data filtered by user/tenant must never be cached under a URL-only key if that could serve one user's data to another. Cache keys and invalidation must respect security scope.

**CSRF remains essential:** authorization verifies user permissions, while CSRF protection prevents another site from abusing an authenticated browser to submit requests on the user's behalf. The two mechanisms mitigate different risks.

**Safe logging:** log who performed what action on which resource type, allow/deny outcomes, and correlation IDs when needed. Never log tokens, session IDs, or sensitive payloads.

## 13. Testing Authorization

Tests must cover both action permissions and object-level permissions. Testing only that an admin succeeds is insufficient.

| User | Action | Object | Expected Outcome |
|---|---|---|---|
| Unauthenticated | View book | Any | `401` or redirect to login per app mechanism |
| Holds `BOOK_VIEW` | View | Same-tenant book | Allowed |
| Holds `BOOK_VIEW` | Edit | Same-tenant book | Denied |
| Holds `BOOK_EDIT` and is owner | Edit | Own draft book | Allowed |
| Holds `BOOK_EDIT` but different tenant | Edit | Other-tenant book | Denied; no data leaked |
| Holds `BOOK_EDIT` but neither owner nor manager | Edit | Another user's book in same tenant | Denied per policy |
| Holds `BOOK_PUBLISH` | Publish | Unreviewed book | Denied per state rule |
| Holds `BOOK_PUBLISH` | Publish | Reviewed, in-scope book | Allowed |
| Authorized for one record | Bulk export | ID set including out-of-scope records | Processes only permitted records or rejects entire batch per contract |

**Policy unit tests** verify combinations of actor, action, resource, and context. **Service tests** confirm every path into the use case runs authorization checks before mutating state. **MockMvc/integration tests** send requests as different users and swap resource IDs to uncover IDOR. Assert response bodies, status codes, unchanged persisted state, and audit logs when applicable.

For complex policies, use table-driven or property-based tests to verify combinations of roles, tenants, owners, and states. When policies change, these tests catch accidental privilege expansion.

## 14. Common Design Mistakes

- **Checking only that the user is logged in:** authentication does not prove permission for an action or object.
- **Checking roles only at the URL:** a user can access another object's ID via the same endpoint.
- **Only hiding buttons in the View:** direct requests can still hit the endpoint.
- **Trusting hard-to-guess IDs:** UUIDs do not replace ownership or tenant checks.
- **Trusting `ownerId` or `tenantId` from the request:** clients can modify these values.
- **Filtering after fetching too many records:** risks leaks and wastes resources; scope queries per policy whenever possible.
- **Conflating missing permissions with business state:** causes misleading errors and complicates auditing.
- **Checking permissions in only one Controller:** another API or job may call the Service and bypass it.
- **Neglecting export/download/bulk actions:** auxiliary endpoints can become data-leakage paths.
- **Checking permissions and updating at different times:** can introduce race conditions or TOCTOU bugs.
- **Caching responses without user/tenant scope:** one user's data can surface in another's session.

## 15. Conclusion

Action-level authorization determines what kinds of operations a user may perform; object-level authorization determines whether that operation is allowed on a specific resource. RBAC helps manage permissions by role; ABAC and ownership/organizational relationships add attribute- and relationship-based conditions.

In MVC, check permissions at the request layer to block early, protect use cases in Services or application policies, scope queries by data boundaries, and use the View only to reflect allowed operations. Every request must be verified on the server, even when users craft URLs or submit different IDs. This structure reduces IDOR, protects multi-tenant data, and keeps policies consistent across UIs, APIs, and background tasks.
