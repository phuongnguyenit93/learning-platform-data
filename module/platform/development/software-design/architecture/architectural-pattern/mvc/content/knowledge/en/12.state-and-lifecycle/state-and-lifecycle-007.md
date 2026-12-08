# Distinguishing Browser-Side vs. Server-Side State Storage

In the **MODEL_VIEW_CONTROLLER** module, state is the information that lets an application know what is happening and how to respond on the next request. Some state serves only the UI, such as an active tab or unsent filter text. Other state carries business meaning, such as a saved shopping cart, an order awaiting payment, or user access permissions. Deciding whether to store state in the browser or on the server affects security, consistency, scalability, and the user experience when opening multiple tabs or switching devices.

This lesson belongs to the **State and Lifecycle** chapter. The focus is on distinguishing client-side and server-side state, choosing storage locations based on lifecycle and data trustworthiness, understanding the roles of cookies, sessions, local storage, databases, and caches, and structuring the MVC flow to synchronize state safely.

## 1. What Is State in a Web Application?

HTTP is fundamentally stateless across requests: the server does not automatically remember a prior request just because the same browser sends the next one. To build a continuous experience, the application must store required information somewhere and determine how to identify it when a new request arrives.

For example, a user opens a book listing page, selects the "Programming" filter, navigates to page 2, and opens a book's details. The application may need to keep:

- The current filter and page so the user can return to the list.
- The active tab on the details page.
- The logged-in user's identity.
- A shopping cart or selection awaiting confirmation.
- The order status already saved and needing display on the next request.

These pieces of information differ in lifecycle and trustworthiness. An active tab is usually only temporary UI state; login identity must be protected; an order is business data that must be persisted durably. Never pick a storage location simply because its storage API is easiest to call.

### 1.1. Two Primary Storage Locations

**Client-side state** is state stored or managed in the browser environment, such as JavaScript variables, UI framework state, URLs, cookies, `sessionStorage`, `localStorage`, or IndexedDB.

**Server-side state** is state stored on the server side, such as an HTTP session, database, distributed cache, or dedicated store. The browser typically holds an identifier or sends required data so the server locates the right state.

| Criterion | Client-Side State | Server-Side State |
|---|---|---|
| Storage location | Browser or user's device | Server, database, cache, or shared store |
| Control | Users can inspect, edit, or delete depending on mechanism | Application has more direct control |
| Cross-device sharing | Usually does not sync automatically | Accessible from multiple devices after authentication |
| Server upload overhead | May need to be resent in requests | Server reads state directly from storage |
| Lifecycle | Per component, tab, origin, or device | Per session, account, record, or retention policy |
| Primary risks | XSS, data tampering, exposure on the device | Unauthorized access, session hijacking, storage and distributed configuration |
| Best suited for | Presentation state, temporary choices, controlled offline data | Business state, identity, permissions, workflows, shared data |

The two categories are not mutually exclusive. An MVC application typically combines both: the browser holds UI state and a session identifier; the server holds identity, cart, or business data; the database stores durable state.

## 2. Choosing Storage by State Type

Before picking a technology, answer these questions:

1. Who owns the state: a component, a tab, a browser, a user, or a business process?
2. How long must it live: until component unmount, tab close, browser close, session expiration, or for years?
3. Does it need to be shared across tabs, devices, or users?
4. Is the user permitted to modify that data?
5. If the data is lost or tampered with, what are the consequences?
6. Must the state be recoverable after a server restart or when the user logs back in?
7. Is the data sensitive or subject to auditing?

An initial decision matrix:

| Type of State | Typically Appropriate Storage | Reason |
|---|---|---|
| Active tab, visible modal | Client-side UI memory | Temporary, presentation-only |
| Filter shareable via link | URL query string | Bookmarkable and link-shareable |
| Small, non-sensitive form draft | Client memory or `sessionStorage` | Restorable within a tab or tab session |
| Logged-in shopping cart | Server-side store or database | Must survive across requests and devices |
| Login identity | Server session or security-designed token | Must be verified on the server |
| Orders and payments | Database | Durable business data requiring auditability |
| Query result cache | Server-side or controlled client cache | Derived data that can be regenerated |
| Background job progress | Server-side job store | Workers and multiple clients need authoritative status |

Never store business data of long-term value solely in `localStorage`. Users can clear browser data, switch devices, or tamper with contents; the server cannot treat it as an authoritative record.

## 3. Browser-Side State Scopes and Lifecycles

Client-side state has multiple scopes. Picking the wrong scope commonly causes bugs like data disappearing on reload, unintended sharing across tabs, or data outliving its intended lifetime.

### 3.1. UI Application Memory

Component state or JavaScript variables exist for the lifetime of the running page. When a component unmounts or the page reloads, state is usually lost unless the framework or application explicitly persists it.

Suited for:

- An open modal.
- Currently selected tab.
- A button's loading state.
- Unsubmitted form data in the current working session.
- Temporary results just received from an API.

The advantage is fast access with no serialization required. The limitation is that data does not automatically survive reloads, full-page navigations, or closing the tab.

### 3.2. URL Path and Query String

URLs can store state that needs to be shared or bookmarked, such as filters, current page, sort order, and public content tabs:

~~~text
/books?category=programming&page=2&sort=title
~~~

URLs let browser Back/Forward buttons work naturally and allow users to send links to others. The server can also read the query string when rendering pages or handling APIs.

Never put passwords, tokens, sensitive personal information, or secrets into URLs. URLs can appear in browser history, server logs, analytics, referrers, or screenshots.

### 3.3. `sessionStorage`

**`sessionStorage`** stores data scoped by origin and tab. Data generally persists across page reloads within the same tab and is cleared when the corresponding tab or window closes. A new tab typically gets its own `sessionStorage`; tabs opened from another tab may start with a copy of state, after which the two tabs maintain separate stores.

Suited for:

- Temporary form drafts within one tab.
- Current step of a wizard.
- Filters that do not need sharing across tabs.
- UI data needing to survive a reload without long-term retention.

Never use `sessionStorage` as an authoritative source for orders, permissions, or business data. The client can modify the data, and the server must re-validate every value affecting business logic.

### 3.4. `localStorage`

**`localStorage`** stores data scoped by origin and typically persists across reloads and browser restarts until cleared or evicted by browser policy. Tabs sharing the same origin can access the same store; the `storage` event can notify other tabs of changes.

Suited for:

- UI preferences such as theme or language.
- Non-sensitive personal settings.
- Restorable UI state when returning to the application.
- Small, regenerable caches with explicit versioning/schemas.

Do not store session IDs, refresh tokens, or sensitive credentials in `localStorage` without dedicated security analysis and design. Any same-origin JavaScript can read this data; if XSS occurs, malicious scripts can steal it. Never store data the user is not allowed to alter themselves, such as prices, roles, or permissions.

### 3.5. IndexedDB

IndexedDB is an asynchronous browser-side store suited for larger structured datasets than `localStorage`, such as offline records, queues of operations awaiting sync, or indexed cached data.

It suits offline-first applications or data requiring client-side querying. However, data still resides on the user's device: it can be cleared, altered, out of sync across devices, and requires sync and conflict resolution mechanisms. The server remains the authoritative source for protected business data.

### 3.6. Cookies

Cookies are small pieces of data that the browser automatically sends to the server according to domain, path, expiration, and applicable attributes. Cookies are commonly used to carry a session identifier or small preferences.

Important attributes:

- **`HttpOnly`:** page-level JavaScript cannot directly read the cookie.
- **`Secure`:** transmits the cookie only over HTTPS connections.
- **`SameSite`:** partially controls cookie transmission in cross-site contexts.
- **`Path`** and **`Domain`:** restrict where the cookie is sent.
- **`Max-Age`** or **`Expires`:** specify cookie lifetime.

Cookies are not a large data store. Size and count limits depend on the browser; typically each cookie holds only a few kilobytes. Cookie data is also attached to matching requests, increasing request payload size.

`HttpOnly` reduces the risk of scripts reading cookies, but does not stop XSS from acting on the user's behalf within the active session. `SameSite` helps mitigate CSRF, yet must be paired with CSRF protections suited to the application.

## 4. Server-Side Sessions and the Role of Cookies

A common pattern is keeping session state on the server while the browser holds only a session identifier in a cookie.

~~~mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant Browser as Browser
    participant Server as MVC Server
    participant Session as Session Store

    User->>Browser: Log in
    Browser->>Server: POST /login
    Server->>Server: Authenticate credentials
    Server->>Session: Create session and store userId
    Session-->>Server: sessionId
    Server-->>Browser: Set-Cookie: SESSION=sessionId
    User->>Browser: Open next page
    Browser->>Server: GET /account + Cookie
    Server->>Session: Look up sessionId
    Session-->>Server: userId and session state
    Server->>Server: Check permissions and process request
    Server-->>Browser: HTML / JSON
~~~

In this example, the cookie carries only an identifier. The server uses it to look up the session and identify the user. If the user alters a UI value in `localStorage`, that does not change the authoritative `userId` in the session.

### 4.1. What Does a Server-Side Session Store?

A session typically stores small data tied to the active session:

- Authenticated user ID.
- Login timestamp or data needed for timeouts.
- CSRF tokens or framework session-protection data.
- Small temporary session-scoped preferences, if needed.
- References to short-lived workflow state.

Do not turn the session into a second database. Avoid storing full entities, large lists, reporting data, or copies of long-lived business state. Such data is hard to synchronize, goes stale easily, and bloats the session.

### 4.2. Session Timeout and Logout

Sessions require expiration policies:

- **Idle timeout:** expires after a period without valid activity.
- **Absolute timeout:** expires after a maximum total duration, even if the user remains active.
- **Logout:** destroys the server-side session and clears/expires the browser cookie.
- **Permission revocation:** if an account is locked or permissions are revoked, the server must reflect the change on subsequent requests per policy.

Deleting only the browser cookie without invalidating the server-side session can leave the old session valid if the identifier was exposed. Logout should invoke the server's session invalidation mechanism.

### 4.3. Session Fixation and Session ID Rotation

After login or privilege escalation, rotate the session ID via the framework's mechanism to mitigate session fixation. If an attacker knows or controls a pre-login session ID, continuing to use that same ID can let the authenticated session be hijacked.

Never generate session IDs using sequential numbers, timestamps, or predictable values. Use the framework's secure session mechanism and configure cookies appropriately.

## 5. Server-Side State: Sessions, Databases, and Caches

Server-side state is not a single monolithic category. Each store has its own purpose and lifecycle.

| Store | Lifecycle and Properties | Suitable Data |
|---|---|---|
| HTTP session | Per login session, with timeout | `userId`, small session state |
| Database | Durable, transactional, constrained | Accounts, orders, saved carts, business data |
| Distributed cache | Fast, TTL-bound, evictable | Query caches, distributed sessions, regenerable temp data |
| Job store | Per job lifecycle, tracks status and progress | Background tasks, retries, results |
| File/object storage | Per file lifecycle, typically large payloads | Exports, images, attachments |

### 5.1. The Database Is the Authoritative Business Data Source

Changes such as creating orders, payments, profile updates, or granting permissions must be saved on the server, usually in a database. A database can enforce transactions, unique constraints, foreign keys, and locking to protect integrity.

Never accept values from the browser and trust them as truth. For example, the client might send `totalPrice` as `1` when the real total is `1,000,000`. The server must calculate or verify prices based on authoritative products, policies, and data.

### 5.2. Caches Do Not Replace Authoritative Sources

Caches store copies or derived results for speed. Caches can expire, get evicted, or drift out of sync with the database. You must know which data is authoritative and what the cache update strategy is.

Common strategies:

- **Cache-aside:** the application reads the cache; on a miss, reads the database and populates the cache.
- **Write-through:** updates the cache alongside writing data according to the chosen mechanism.
- **TTL:** cached entries expire after a set time.
- **Invalidation:** deletes or refreshes cached entries when source data changes.

Never use a cache as the sole store for data that cannot be lost unless the cache technology provides corresponding durability guarantees.

### 5.3. Distributed Sessions Across Multiple Servers

If the application runs multiple instances, the next request may land on a different server. If sessions live only in one instance's memory, other servers cannot find the session.

Options include:

- Using a shared session store such as Redis or a database.
- Using platform-supported session replication.
- Using sticky sessions at the load balancer in some systems, while understanding limits when instances fail or scale.
- Designing stateless APIs with appropriate tokens when the problem and security model permit.

A shared store lets all instances see the same session state. However, timeouts, serialization, security, store failures, and contention control are still required.

## 6. Tokens and Login State

Some systems use access tokens instead of traditional server-side sessions. With self-contained tokens like JWTs, the server can verify the signature and claims without querying a session store on every request. However, that does not mean the application is completely stateless.

Tokens have expirations; refresh tokens, revocation, logout, permission changes, and multi-device login sessions still need management policies. An issued JWT can remain valid until expiration unless the system has a revocation mechanism or supplementary state check.

Distinguish between:

- **Authentication credential:** proof authenticating the request.
- **Authorization data:** permitted roles and scopes.
- **UI state:** interface state.
- **Business state:** authoritatively persisted business state.

Never treat a client-supplied `isAdmin` value as proof of permission. With JWTs, signatures detect tampering, yet payloads are typically unencrypted; never place secrets in claims. Include only necessary claims with appropriate expiration, `audience`, and `issuer`.

## 7. Synchronizing State Between Browser and Server

Client and server can hold different copies of the same information. That raises the question: which copy is authoritative, and when must synchronization happen?

For example, a user opens a profile edit form. The browser keeps the draft in component state; the server keeps the current profile in the database. When the user submits the form, the server checks permissions and validation before saving changes. If another device has already updated the profile, the stale request can overwrite newer data unless conflict detection exists.

### 7.1. The Server Is Authoritative for Business Logic

The following data must typically be verified on the server:

- Prices, balances, inventory counts.
- Permissions and roles.
- Order, payment, or loan statuses.
- Resource ownership.
- Database-dependent business preconditions.
- Progress and outcomes of background tasks.

The client may display a local copy for fast feedback, but the server decides whether changes are valid and accepted.

### 7.2. Optimistic UI and Rollback

Optimistic UI updates the interface immediately when the user acts, before the server responds. This feels fast, but enough information must be retained to roll back if the server rejects the action.

For example, a user marks a book as a favorite. The UI can toggle the icon immediately; if the API returns an error, the UI restores the old state and shows a message. For payments or critical deletions, exercise caution because optimistic updates can mislead users into thinking an action already succeeded.

### 7.3. Versioning and Optimistic Locking

The server can return a version or `ETag` for a resource. The client sends back the version when updating. If the resource has changed, the server rejects the overwrite and returns a conflict.

Example using `ETag`:

~~~http
GET /api/books/42
ETag: "v7"
~~~

~~~http
PUT /api/books/42
If-Match: "v7"
Content-Type: application/json

{
  "title": "Clean Code, 2nd Edition"
}
~~~

If the current version is no longer `v7`, the server can return `412 Precondition Failed`. The client must reload the data and let the user resolve the conflict instead of overwriting automatically.

### 7.4. Multi-Tab Synchronization

Tabs under the same origin can have distinct UI state while sharing `localStorage` and cookies. If one tab logs out, other tabs must reflect the changed login state. You can use `storage` events, `BroadcastChannel`, or server-driven updates to notify across tabs.

Never rely solely on client-side events to protect a session. When any request hits the server, the server must still validate the current session/token. Cross-tab events only help keep the UI updated promptly.

## 8. MVC Flow with Two-Sided State

Consider a member profile update form. The View holds editing content on the client side; the server persists the authoritative profile.

~~~mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant View as Browser View
    participant C as MVC Controller
    participant App as Application Service
    participant DB as Database

    User->>View: Open profile page
    View->>C: GET /profile
    C->>App: getProfile(currentUser)
    App->>DB: Read profile
    DB-->>App: Profile
    App-->>C: ProfileViewModel
    C-->>View: HTML / JSON
    User->>View: Edit display name
    Note over View: Draft lives in UI state
    View->>C: PUT /profile + form data + version
    C->>C: Binding and validation
    C->>App: updateProfile(command, version)
    App->>DB: Verify version and save
    DB-->>App: Success or conflict
    App-->>C: Use case result
    C-->>View: Response
    View->>View: Update or preserve draft on error
~~~

This flow involves two kinds of state:

- The form draft lives in the browser and may be lost on tab close unless temporarily saved.
- The accepted profile lives in the database and can be read from multiple devices.

If the user navigates away, the application can ask whether to discard the draft or save the draft to the server. Both options carry different lifecycles and privacy implications.

### 8.1. Controller Example with `HttpSession`

In Spring MVC, a Controller can use `HttpSession` for small session state:

~~~java
@Controller
@RequestMapping("/catalog")
public class CatalogController {
    @GetMapping
    public String showCatalog(
        @RequestParam(required = false) String category,
        HttpSession session,
        Model model
    ) {
        if (category != null && !category.isBlank()) {
            session.setAttribute("lastCategory", category);
        }

        var lastCategory = (String) session.getAttribute("lastCategory");
        model.addAttribute("selectedCategory", lastCategory);
        return "catalog/index";
    }
}
~~~

This example only illustrates reading/writing a small preference in the session. In a real application, evaluate whether filters belong in the URL instead of the session to support bookmarking and independent tabs. Never store large business objects or unnecessary sensitive data in the session.

### 8.2. UI Preference Cookie Example

A non-sensitive preference like theme can be stored on the client or in a cookie. If the server needs to read it to render HTML, a cookie can be an option:

~~~java
@GetMapping("/preferences")
public String preferences(
    @CookieValue(name = "theme", defaultValue = "light") String theme,
    Model model
) {
    var safeTheme = Set.of("light", "dark").contains(theme) ? theme : "light";
    model.addAttribute("theme", safeTheme);
    return "preferences/index";
}
~~~

Cookie values are still sent by the client and can be modified. The server must constrain them to an allowlist and never use them as grounds for authorization or business decisions.

## 9. Choosing Between Cookie, `sessionStorage`, `localStorage`, and Server Session

These technologies have similar names but distinct roles:

| Mechanism | Who Reads/Writes? | Sent Automatically in HTTP? | Scope and Lifecycle | Store Sensitive Data? |
|---|---|---|---|---|
| Cookie | Browser; server sends `Set-Cookie` | Yes, per domain/path/`SameSite` | Per cookie expiration | Only with proper security design; session cookies usually `HttpOnly`, `Secure` |
| `sessionStorage` | Same-origin JavaScript | No | Per tab/tab session | Do not store credentials or secrets |
| `localStorage` | Same-origin JavaScript | No | Per origin, persists until cleared | Do not store credentials or secrets |
| IndexedDB | Same-origin JavaScript | No | Per origin, structured storage | Do not treat as secure against XSS or device users |
| Server HTTP session | Server application | Not sent directly; browser usually sends session ID cookie | Per timeout and server policy | Can hold minimal session info on server |
| Database | Server application | No | Durable per data policy | Can store business data with proper access control and encryption |

Cookies and server sessions commonly work together, yet they are not the same thing. The cookie carries the session ID; the server session store holds the corresponding state. `localStorage` and `sessionStorage` never send data automatically to the server; the client must explicitly include data in requests.

## 10. Security When Storing State

Where state is stored shapes the attack surface. Evaluate data on the client, data on the server, and how it travels over the network.

### 10.1. XSS and Data in Web Storage

Same-origin JavaScript can read `localStorage`, `sessionStorage`, and IndexedDB. If the application has an XSS vulnerability, malicious scripts can read or tamper with that data. Therefore:

- Do not store access tokens or long-lived refresh tokens in Web Storage without proper security review and design.
- Contextually escape output and avoid injecting untrusted HTML.
- Use an appropriate Content Security Policy to reduce unauthorized script risk.
- Never treat data read from Web Storage as trusted.
- Validate data before using it to build UI or dispatch business commands.

### 10.2. CSRF and Cookies

Cookies are sent automatically on matching requests. If an application uses session cookies, an external site may try to make the browser send requests on the user's behalf. A CSRF token or equivalent protection is needed; `SameSite` configuration is a supporting layer, not a complete standalone solution for every architecture.

### 10.3. Session Hijacking

A session ID is sensitive information. Use HTTPS, `Secure` and `HttpOnly` cookies, unpredictable session IDs, appropriate timeouts, and rotate IDs after login/privilege escalation. Avoid writing session IDs into logs, URLs, or analytics.

### 10.4. Sensitive Data and Privacy

Do not store personal data, financial data, or secrets in client storage merely for convenience. If client-side draft storage is needed, note that encryption does not solve all risks: the decryption key may also sit on the client, and data can still be read by same-origin scripts while the app runs.

On the server, restrict reads by user/tenant, apply retention policies, encrypt where appropriate, and store only necessary data.

### 10.5. Never Trust Hidden Fields or Client Roles

Hidden inputs, custom cookies, `localStorage`, and URL data can all be tampered with. Never use them as the source for prices, `ownerId`, roles, balances, or permitted statuses. The server must obtain identity from a trusted authentication mechanism and check permissions on the specific resource.

## 11. Performance and Scalability

Storing state on the client can reduce server reads, yet increases browser-side data size and requires synchronization. Storing on the server provides better control and sharing, yet requires storage infrastructure and can add load.

Considerations:

- Do not resend all client state in every request if only a subset is needed.
- Keep cookies small since they are sent automatically.
- Web Storage (`localStorage`/`sessionStorage`) is synchronous; avoid large operations that block the main thread.
- IndexedDB suits larger client datasets, though its API is asynchronous and needs schema management.
- Server sessions require serialization and a shared store when running multiple instances.
- Databases require indexing, transactions, and retention policies.
- Caches require TTL/invalidation and cache-miss handling.
- Temporary state must be cleaned up to prevent unbounded growth.

Do not "optimize" by shifting all state blindly to either client or server. Measure real load and choose storage based on data characteristics.

## 12. Handling Stale Data and Conflicts

Data in the browser can be older than data on the server. For example, a user opens a form at 9:00, leaves it open until 11:00, and submits it; meanwhile, someone else updated the record.

Handling strategies:

- **Reload/refresh:** fetch the latest data before editing or upon detecting a conflict.
- **Optimistic locking:** send a version or `ETag` so the server detects stale writes.
- **Field-level merge:** if parties edit different fields, merge changes per policy.
- **Conflict UI:** let the user compare the current server version and their edits, then decide.
- **Last-write-wins:** use only when business rules accept timestamp-based overwrites; never apply by default to critical data.

For offline data, add an operation queue, idempotency keys, and conflict-resolution rules upon reconnection. A record saved in IndexedDB does not mean the server has accepted it.

## 13. Deletion, Expiration, and State Recovery

Every kind of state needs a termination policy:

| State | When Deleted / Expired? | Recovery Method |
|---|---|---|
| Component state | When component unmounts or page reloads | Reinitialize or fetch from another source |
| `sessionStorage` | When tab/tab session closes or is cleared | Usually not restored after tab closes |
| `localStorage` | When cleared by user or explicitly by app | Can restore from server if synced |
| Cookie session | On logout, expiration, or server revocation | Log in again |
| Server session | On timeout, logout, or revocation policy | Create new session |
| Database record | Per business lifecycle and retention | Restore/backup workflow or archived status |
| Cache entry | TTL, invalidation, or eviction | Regenerate from authoritative source |

Do not use a single expiration for all data. Form drafts, login sessions, and business records have different retention needs. Retention policies must align with business and privacy requirements.

## 14. Testing Two-Sided State

Testing must confirm that state lives in the right place, survives for the right duration, and respects permission boundaries.

### 14.1. Browser-Side Testing

- Component state updates accurately on user interaction.
- Page reloads either preserve or discard data as designed.
- `sessionStorage` is isolated per tab as expected.
- `localStorage` is shared across tabs and storage update events are handled.
- URLs preserve filters across reloads and Back/Forward navigation.
- Tampering with data in Web Storage cannot alter permissions or business data.
- When storage is blocked or quota is full, the UI has a fallback.

### 14.2. Session and Cookie Testing

- Login creates a new session and cookies with appropriate attributes.
- Subsequent requests resolve the right session.
- Logout invalidates the server-side session.
- Expired sessions are handled properly.
- Session ID rotates after login or privilege escalation per configuration.
- CSRF protection rejects state-changing requests missing tokens when required.
- Cookies are not sent outside expected domain/path or `SameSite` conditions.

### 14.3. Database and Cache Testing

- Business data survives a server restart.
- Transactions roll back when operations fail.
- Cache invalidation does not serve stale data beyond policy.
- Multiple server instances read shared session state.
- Concurrent requests detect version conflicts.
- Another tenant's data cannot be read via guessable IDs.

### 14.4. MVC Integration Testing

- Controller obtains the current session and invokes the right use case.
- ViewModel is built from authoritative server data.
- Client-submitted data undergoes binding and validation before use.
- Roles, `ownerId`, or internal statuses are never bound directly from the client.
- Reloading, opening multiple tabs, and logging in on another device behave consistently with lifecycle policies.

## 15. Common Design Mistakes

| Symptom | Consequence | Improvement |
|---|---|---|
| Storing price or role in `localStorage` and trusting it | Client can edit data and bypass rules | Server calculates and verifies from authoritative source |
| Using `localStorage` for state needed in only one tab | Data leaks across tabs and lives too long | Use component state or `sessionStorage` |
| Storing entire entities in `HttpSession` | Session bloats, goes stale, hard to distribute | Store identifiers or small state; read data from database |
| Storing sessions only in one instance's memory | Requests hitting other instances lose the session | Shared session store or suitable stateless design |
| Using cookies to store large data | Requests bloat and hit browser limits | Store only IDs or small preferences |
| Putting secret tokens in URLs | Tokens leak via history, logs, or referrers | Use proper credential mechanisms; keep secrets out of URLs |
| Logout only deletes client cookie | Server session may remain valid | Invalidate server session and expire cookie |
| Using cache as the sole data source | Eviction loses state | Persist durable data in database/appropriate store |
| Missing versioning when updating from multiple tabs | Stale requests overwrite newer changes | Optimistic locking or conflict handling |
| Using hidden fields to determine owner or permissions | Client can alter the value | Derive identity from session/token and enforce server-side |
| No retention policy for sessions or drafts | Stale data accumulates or lingers too long | Explicit TTL, cleanup, and deletion policies |

## 16. State Storage Selection Checklist

- [ ] Identify owner and scope of the state: component, tab, browser, user, or business.
- [ ] Identify lifecycle: ephemeral, across reload, across session, or durable.
- [ ] Can users modify the data, and what happens if tampered with?
- [ ] Must state be shared across tabs, devices, or server instances?
- [ ] URLs contain only non-sensitive information safe to share.
- [ ] Cookies are small, have `Secure`/`HttpOnly`/`SameSite`, and appropriate lifetimes.
- [ ] Web Storage holds no credentials or authoritative data.
- [ ] Server sessions hold only small session data, with timeouts and logout/invalidation.
- [ ] Databases store durable business data; caches hold only regenerable data.
- [ ] Client state syncs with the server via explicit contracts and handles stale data.
- [ ] Controls exist for XSS, CSRF, session fixation, authorization, and tenant isolation.
- [ ] Tests cover reloads, multiple tabs, logout, expiration, conflicts, and server restarts.

Distinguishing browser-side and server-side state begins with understanding who owns the data, how long it must live, and who is allowed to change it. The browser suits presentation state and temporary selections; the server is authoritative for identity, permissions, and business logic; the database retains durable data, while caches support performance. When these boundaries are clear, MVC can sustain a seamless experience while protecting application correctness and security.
