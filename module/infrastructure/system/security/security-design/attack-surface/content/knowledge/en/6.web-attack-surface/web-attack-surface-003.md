# Authenticated page: authenticated pages in the web attack surface

An **authenticated page** is a web page or feature accessible only after a user has been authenticated. Such pages may display personal information, profiles, orders, reports, configurations, business data, or administrative tools. In attack surface management, these pages must be inventoried as entry points that carry specific identity context and access permissions.

A page requiring login is not automatically secure. Authentication only establishes who the user or principal is; the application must still verify which actions that user is allowed to view or perform on each resource. If a page merely hides an admin button in the UI without backend permission checks, a user can invoke the route or API directly. If a login session is stolen, the features accessible to that session can become an access path to backend data and systems.

Therefore, inventorying authenticated pages requires examining the entire flow: which route opens the page, which mechanism authenticates the user, how the session is maintained, which APIs the page calls, what data is returned, which actions can be performed, and where permissions are checked. The objective is to clearly identify entry points, trust boundaries, and assets that could be affected if an identity or session is abused.

## What makes up an authenticated page?

An authenticated page is usually part of a larger feature encompassing UI, routes, APIs, actions, and data. Recording only the URL in the address bar can miss the backend entry points behind it.

| Component | Examples | Inventory questions |
|---|---|---|
| Page or route | User profile, transaction history, admin page | Who can access it? Does the page contain sensitive data? |
| APIs called by the page | Profile read API, address update API, report download API | Which endpoints are called? How are permissions checked in the backend? |
| Business actions | View, create, edit, delete, approve, export data | Which actions alter state or carry high impact? |
| Data resources | Profiles, orders, invoices, files, reports | Can users access only resources within their own scope? |
| Identities and roles | Customer, employee, manager, administrator | Where are roles granted and how can they change? |
| Login session | Session cookie, access token, refresh token | How do sessions expire, get revoked, and stay protected? |
| Backend components | Databases, object storage, business services | Which systems or data can the page affect? |
| Navigation flows | Redirects, login callbacks, deep links | Could users be sent to unintended destinations? |

A single page may not have a separate URL for each action. For example, an "Export report" button might call a POST API, create a background task, and return a file download link. Both the task-creation endpoint and the file-download endpoint belong to the surface requiring review.

## Authentication and authorization are two distinct layers

**Authentication** verifies identity. **Authorization** determines what that identity is permitted to do on specific resources. A user who logs in successfully may still lack permission to access an admin page, view someone else's profile, or approve a transaction.

Authorization checks typically span multiple layers:

- **Function-level authorization:** Is the user allowed to use this function, such as opening an admin page or calling a refund API?
- **Object-level authorization:** Is the user allowed to act on this exact record, such as viewing only orders belonging to their account?
- **Property-level authorization:** Is the user allowed to read or modify the exact data field, such as not being allowed to self-modify approval status or role?
- **Contextual authorization:** Is the operation permitted given the current state, time, or business conditions, such as only an authorized approver approving a pending transaction?

Hiding links or buttons in the UI only improves user experience. Security decisions must be enforced server-side on every impactful request. Permission checks must apply even when a user navigates directly to a URL, crafts manual requests, or calls APIs not exposed in the UI.

## Access flow map of an authenticated page

The following diagram illustrates the flow from user to data. Each step can introduce an entry point or trust boundary that needs to be inventoried.

~~~mermaid
flowchart TD
    USER[User] --> LOGIN[Login page]
    LOGIN --> IDP[Identity Provider]
    IDP --> SESSION[Session cookie / token]
    SESSION --> PAGE[Authenticated page]
    PAGE --> ROUTE[Route / controller]
    ROUTE --> AUTHZ[Role and object permission checks]
    AUTHZ --> API[Business API]
    API --> SERVICE[Business service]
    SERVICE --> DATA[(Database / object storage)]
    PAGE --> STATIC[UI files and assets]
    API --> AUDIT[Audit log / security event]
~~~

When mapping, clearly document:

1. Where does the user start, and by what mechanism are they routed to the page?
2. Which IdP or authentication system issues the identity and session information?
3. At which layer does the application verify the session, and how are expired sessions handled?
4. Which routes and APIs are called when the page loads data or performs actions?
5. How are permissions checked by role, object, property, and business state?
6. In which systems is data read or modified, and where are events logged?

## Why are authenticated pages still part of the attack surface?

Login establishes an access boundary, yet it does not eliminate the following risks:

- **Insufficient permission checks:** The backend checks only whether the user is logged in without verifying function- or object-level permissions.
- **Direct route access:** Admin or internal pages are hidden from menus, yet their routes remain directly reachable.
- **IDOR / BOLA:** APIs use client-supplied IDs without checking whether the user has permission to access the corresponding record.
- **Stolen or reused sessions:** Cookies or tokens leak via devices, browsers, logs, malware, or misconfigurations.
- **CSRF:** The browser automatically attaches session cookies to the application when a user is tricked into visiting another site, if state-changing actions lack appropriate protection.
- **XSS in an authenticated context:** Untrusted script running in the application's origin can execute actions with the user's privileges or read data accessible to the page.
- **Leakage via cache or browser:** Personal or administrative content is stored in shared caches or remains visible after logout.
- **Insecure redirects and callbacks:** Login or navigation flows may send tokens, authorization codes, or users to unintended destinations.
- **Export and file download functions:** File download endpoints may fail to enforce the same permission checks as list-view pages.
- **Business-logic abuse:** Legitimate users can execute excessive operations, alter workflow ordering, or abuse granted functions.

These scenarios can arise in the UI, APIs, middleware, background services, or infrastructure configurations. Track both routes and backend actions rather than inspecting HTML content alone.

## Categories of authenticated pages to inventory

| Page category | Examples | Points of attention |
|---|---|---|
| User profile | Personal information, password change, trusted devices | Read/edit profile permissions, re-verification when changing sensitive info |
| Transaction pages | Orders, payments, invoices, transaction history | Per-object permissions, business states, financial data |
| Content management pages | Creating and editing articles, documents, attachments | Publishing permissions, content classification, upload controls |
| Support pages | Tickets, customer messaging, support data | Customer isolation, support staff permissions, personal data |
| Reporting pages | Dashboards, queries, CSV/PDF exports | Data scope, export permissions, aggregated data, and caching |
| Admin pages | Users, roles, configurations, audit logs | Privileged access, approvals, strong authentication, and monitoring |
| Operations pages | Jobs, queues, integration configs, background tasks | System impact potential, service account permissions, and logs |
| Partner pages | Vendor portals, API keys, integration status | Organizational boundaries, contractual permissions, and tenant isolation |

A page may belong to multiple categories. For example, a support portal allowing staff to view invoices is both a support page and handles financial data. Classify based on actual functionality, data, and permissions.

## Designing a record for an authenticated page

To cross-reference pages, APIs, permissions, and data, each record should include the following fields:

| Field | Content |
|---|---|
| Page ID | Stable identifier in the inventory |
| Page name and route | Feature name, path, or route pattern |
| Application and environment | Application, tenant, development/staging/production |
| Exposure | Internet, internal, partner, or administrative |
| Authentication conditions | IdP, session type, MFA, or additional factors |
| Allowed roles | Groups, roles, or policies permitted access |
| Object-level permissions | Rules identifying ownership and record scope |
| Actions | Read, create, update, delete, approve, export, or download files |
| Related APIs | Endpoints, HTTP methods, and target services |
| Data | Data types, sensitivity level, and storage systems |
| Session controls | Cookies, tokens, lifetime, revocation, and logout |
| Request controls | CSRF, validation, rate limiting, and replay protection where appropriate |
| Logging | Access events, changes, data exports, and authorization failures |
| Ownership | Business team and technical team |
| Evidence | Configurations, routes, API specs, test cases, or owner confirmation |
| Verification date | Most recent check timestamp and verification status |

Every URL does not necessarily need its own record if multiple routes share the same permission and data model. However, functions with differing permissions, data, or impacts must be separated so risks are not obscured.

## Process for discovering and inventorying authenticated pages

### 1. Define scope and test roles

Specify the application, hostname, environment, page groups, user roles, and permitted test accounts. Confirm which data and actions may be observed, operated on, or modified. For production, prefer approved test accounts and test data; do not use other people's real accounts or access out-of-scope data.

### 2. Collect routes and functionality

Combine sources:

- Route definitions, routers, and controllers in source code.
- Internal sitemaps, menus, and post-login navigation.
- API specifications, OpenAPI documents, and API gateways.
- Approved access logs and browser observations.
- Business documentation, service catalogs, and owner confirmations.
- Pages discovered during role-based functional testing.

Menus show only the paths displayed to a given role. They do not guarantee inclusion of hidden routes, legacy routes, APIs called solely from JavaScript, or endpoints used by background tasks. Reconcile the UI against server-side routes and APIs.

### 3. Build a role and permission matrix

For each page or action, identify allowed roles and required permissions. A simple matrix can be created:

| Function | Customer | Support staff | Manager | Administrator |
|---|---:|---:|---:|---:|
| View own profile | Yes | Per duty | Per duty | Per policy |
| View other customers' profiles | No | Conditional | Conditional | Per policy |
| Edit payment information | Own info only | No | Conditional | Per policy |
| Approve refunds | No | No | Yes | Per procedure |
| Manage roles | No | No | No | Yes |

This is an illustrative matrix. Organizations must define exact permissions per business requirements and separation-of-duties principles. Do not group all employees into a single role when their responsibilities differ.

### 4. Trace backend APIs and resources

For each page, record the APIs invoked, methods, object parameters, returned data, and state-changing operations. Link APIs to services, databases, object storage, or external providers. One page may call many APIs, and one API may be used by many pages.

Pay particular attention to read, update, delete, export, file download, bulk action, and administrative endpoints. Permission checks must reside on the backend and be applied consistently across both UI and APIs.

### 5. Inspect sessions and access conditions

Record how the application creates, renews, expires, and revokes sessions. For cookies, inspect Secure, HttpOnly, and SameSite attributes; for tokens, inspect lifetime, audience, scope, storage, and revocation mechanisms. Verify whether logout invalidates server-side sessions or tokens as designed, and whether users are prompted for re-authentication on sensitive actions.

### 6. Verify authorization using assigned roles

Test allowed and denied cases using test accounts belonging to each role. Verify:

- Unauthenticated users cannot access pages or APIs requiring authentication.
- Authenticated users lacking permissions cannot directly invoke privileged routes or APIs.
- Users cannot access another user's objects by altering IDs or parameters.
- Sensitive data fields and sensitive actions are controlled in the backend.
- Permissions are enforced consistently when calling APIs directly, not only through the UI.
- Role changes or permission revocations take effect within the designed timeframe and mechanism.

Do not attempt to access out-of-scope real data. Two test accounts and synthetic records provided by the organization can be used to verify object isolation.

### 7. Verify data and action protections

Check whether personal data is over-returned, whether responses contain internal fields, whether pages are placed in shared caches, whether file downloads enforce separate permission checks, and whether state-changing actions have CSRF protection or an equivalent mechanism. For export functions, verify scope limits and event logging.

### 8. Record, prioritize, and update the inventory

Each finding must include the page/route, related API, tested role, conditions, expected result, actual result, minimal evidence, impact level, owner, and remediation deadline. Clearly distinguish verified findings, hypotheses, and testing limitations.

## Key security controls

### Server-side permission checks

Every request to a route or API must verify identity and appropriate permissions. Do not rely on hidden buttons, unrendered menus, or client-side JavaScript checks. Apply deny-by-default for sensitive functions and check permissions against the exact object, tenant, and properties.

### Session management

Session cookies should have appropriate protective attributes, reasonable lifetimes, and revocation mechanisms. Avoid placing session IDs in URLs or logs. Password changes, permission changes, logout, or high-risk events must have corresponding session-handling policies. For sensitive actions, consider re-authentication or additional confirmation.

### CSRF defense and request-origin controls

For applications using automatically sent cookies, apply CSRF tokens or suitable protective mechanisms, check Origin/Referer where appropriate, and configure SameSite according to the application model. Do not treat CORS as a CSRF defense. State-changing requests should not use GET.

### XSS prevention and session data protection

Apply context-aware output encoding, avoid inserting untrusted data into the DOM via unsafe sinks, use Content Security Policy as an additional layer, and reduce cookie access from scripts using HttpOnly. XSS can affect authenticated users, so admin pages and pages handling sensitive data require strong protection.

### Client-side caching and storage

For pages containing private data, configure caching appropriately, typically disallowing shared caches from storing personal content. Evaluate caching at CDNs, reverse proxies, service workers, and browsers. Logout should clear UI state and terminate sessions as designed; whether the Back button still shows old content must be assessed based on data sensitivity and cache policy.

### Rate limiting and anti-abuse

Enforce rate limits for login, search, data export, verification code delivery, and resource-intensive actions. Limits should be keyed by identity, IP, device, or resource depending on the case. For sensitive tasks, log anomalies and apply appropriate handling mechanisms.

### Logging and traceability

Log logins, authorization failures, role changes, sensitive data access, data exports, and administrative actions. Logs should include principal, action, object, outcome, timestamp, and request correlation ID; avoid logging tokens, passwords, or unnecessary sensitive data content.

## Example: order history page

An e-commerce application has a post-login order history page. Users open `/account/orders`, and the UI calls an API to fetch the order list. When selecting an order, the browser calls a detail API by order ID.

The inventory for this feature might record:

| Component | Content |
|---|---|
| Page | Order history |
| Route | `/account/orders` |
| List API | `GET /api/orders` |
| Detail API | `GET /api/orders/{orderId}` |
| Identity | Customer principal from IdP |
| Permissions | Read only orders belonging to the session's customer ID |
| Data | Order ID, products, shipping address, status, and invoice |
| Target system | Order service and orders database |
| Logs | Order access, authorization failures, and invoice downloads |

A scoped check can use two test accounts A and B, each owning a separate synthetic order. Account A is allowed to view A's order; when A requests B's order ID, the backend must deny it or return a result that does not disclose the record's existence per application policy. The same check must apply to the invoice download endpoint, because file download endpoints may have separate controls.

This example shows that a user being logged in is insufficient to permit every request. The backend must bind the object to the current principal and apply identical rules across all related APIs.

## Prioritizing risks of authenticated pages

When many pages and functions exist, prioritize based on impact and abuse potential:

- Admin pages, role management, and system configuration.
- Pages reading or exporting personal, financial, profile, or business-confidential data.
- Approval, refund, fund transfer, permission-change, or non-reversible operations.
- File download, report export, or bulk query endpoints.
- Pages accessed by multiple groups or partners with differing permissions.
- Features using long-lived sessions or broadly scoped tokens.
- Legacy routes, hidden pages, unowned endpoints, or lightly monitored features.

Evaluate reachability, data sensitivity, privileges, exposure level, detectability, and existing controls. An internal page can still carry high risk if many employees access it or if it permits system administration.

## Maintaining the inventory as the application evolves

Authenticated pages and APIs change with each release. Update the inventory when:

- Adding routes, screens, APIs, or business actions.
- Changing roles, groups, policies, or authentication methods.
- Adding data fields, export features, or file download endpoints.
- Changing IdPs, sessions, cookies, tokens, or callbacks.
- Migrating backends, databases, CDNs, or data-processing services.
- Retiring pages, APIs, or roles while related routes or credentials still exist.

Inventory updates can be integrated into design reviews, pull requests, API specifications, and release processes. For each change, require owners to confirm new routes/APIs, allowed roles, processed data, and corresponding controls. Periodically reconcile the catalog against routers, API gateways, access logs, and application team confirmations.

Useful metrics include the number of verified routes, percentage of routes with owners, percentage of functions with a permission matrix, number of endpoints with unclear purpose, number of public admin pages, number of verified authorization defects, and time to update the inventory after release.

## Common misconceptions

- **A page requiring login is secure.** Authentication does not replace function-, object-, and property-level permission checks.
- **Hiding a page from the menu is enough.** Routes and APIs can still be invoked directly.
- **Frontend permission checks are enough.** The backend must verify every impactful request.
- **One role check is enough for all APIs.** List, detail, update, and file download APIs may require distinct permission checks.
- **Logout only needs to clear the UI.** Sessions or tokens must be handled as designed to prevent continued use.
- **CORS prevents CSRF.** CORS controls cross-origin response reads in the browser; it does not replace CSRF protection.
- **A page not displaying sensitive data does not need inventorying.** The page may still modify permissions, trigger tasks, or invoke high-impact APIs.
- **The inventory only needs to store URLs.** Routes must be linked to APIs, actions, roles, data, sessions, and backend systems.

## Self-check

1. Distinguish authentication and authorization. Why can an authenticated user still be denied access to a page?
2. What do function-level, object-level, and property-level authorization control?
3. Why must APIs and file download endpoints called from authenticated pages be inventoried?
4. Give scenarios where an abused session or token can open a path to backend data and systems.
5. Why does CORS not replace CSRF protection?
6. Which changes in routes, roles, data, or sessions should trigger an inventory update?

## Conclusion

An authenticated page is a web entry point tied to identity, sessions, permissions, and data. A complete inventory must connect pages to routes, APIs, actions, data objects, roles, sessions, and backend services. Authentication must be paired with backend authorization, session protection, CSRF/XSS defenses, caching controls, abuse limits, and logging. When the inventory is updated alongside application changes and verified using scoped test roles, security teams can identify critical access paths and prioritize hardening more accurately.
