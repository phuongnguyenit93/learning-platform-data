# Diagnosing Session Loss: Cookie, Identifier, Filter, Namespace, or Store Data

When a user logs in successfully but the next request is treated as unauthenticated, the cause usually lies in a broken link along the session path: the browser does not send the cookie, the server does not resolve the session ID correctly, the Spring Session filter does not run, the application reads the wrong namespace, or the record in the store has expired or been deleted. Effective diagnosis requires tracing the same request from the browser through the reverse proxy and filter to the repository, then verifying the data in Redis or JDBC.

Spring Session decouples the session from a single instance's memory. For Servlet applications, `SessionRepositoryFilter` wraps the request/response and connects `HttpSession` to the repository. For WebFlux, `WebSessionManager` together with `WebSessionIdResolver` resolves sessions in the reactive stream. Redis/JDBC is where state is stored according to configuration; merely enabling a dependency or seeing a cookie in the browser does not prove the entire chain is working.

## Objectives

After this lesson, you can:

- Classify session loss symptoms by cookie, session ID, filter, namespace, and store data.
- Trace a session across the session-creation request and the subsequent request.
- Inspect cookie attributes, domain/path, HTTPS, SameSite, and reverse proxy behavior.
- Verify that the filter or WebFlux session manager is actually registered.
- Cross-check the Redis namespace, JDBC tables, session ID, and TTL.
- Distinguish a non-existent session from an existing session missing attributes.
- Collect useful logs/metrics without exposing session IDs or credentials.
- Build a repeatable diagnostic procedure across instances.

## 1. Understanding the "Session Loss" Symptom Correctly

Before changing configuration, determine exactly what was lost. Different symptoms usually point to different layers:

| Observed symptom | First possibility to check |
|---|---|
| Login response has no session cookie | Handler does not create a session, resolver/serializer does not issue the cookie, response is overwritten |
| Browser has the cookie but the next request does not send it | Domain, Path, Secure, SameSite, scheme, browser policy, or cookie was deleted |
| Request sends the cookie but the server creates a new session | Wrong cookie name, resolver fails to read the cookie, filter does not run, or repository does not find the ID |
| Session ID is resolved but repository finds no record | Namespace/prefix, backend, TTL, rotated/invalidated ID, or deleted data |
| Record exists but application does not read attributes | Serialization, attribute name, new session object, wrong app/schema, or attributes not flushed |
| Only one instance loses sessions | Inconsistent node configuration, different namespace/secret/serializer, store endpoint, or clock |
| Session lost after deploy/restart | Using a local repository, changed schema/namespace, TTL, migration, or incompatible rolling version |
| Session lost after login or privilege elevation | Session ID rotation, response cookie not updated by client, security context not saved |
| Session lost after logout | May be expected behavior due to invalidation; check whether the client still sends the old cookie |

Do not start by increasing the TTL or deleting all Redis keys. Those actions can mask the root cause and affect other users' sessions.

## 2. The Session Path to Inspect

For Servlet applications, the high-level flow is:

~~~mermaid
flowchart TD
    A[Browser stores session cookie] --> B[Browser sends request]
    B --> C[Reverse proxy / load balancer]
    C --> D[Servlet filter chain]
    D --> E[SessionRepositoryFilter]
    E --> F[CookieSerializer reads session ID]
    F --> G[SessionRepository looks up session]
    G --> H{Valid record exists?}
    H -->|Yes| I[Restore HttpSession and attributes]
    H -->|No| J[Create new session when app requests it]
    I --> K[Controller / Spring Security]
    J --> K
    K --> L[Filter saves changes at end of request]
    L --> M[Redis or JDBC]
    L --> N[Response and Set-Cookie if needed]
~~~

For WebFlux, there is no Servlet filter chain as above. WebFlux uses `WebSessionManager`, `WebSessionIdResolver`, `WebSessionStore`, and a reactive repository. Therefore, when an application uses WebFlux, do not diagnose by looking for `SessionRepositoryFilter`; verify the reactive manager, resolver, and store beans.

In both models, the cookie typically carries only the session ID. Attribute data lives on the server side. A valid cookie whose record no longer exists still leads to a new session or an empty state.

## 3. Collecting Evidence Along a Specific Request

Choose a simple reproduction flow:

1. Open a new browser window or a clean test profile.
2. Call the session-creating endpoint or log in with a test account.
3. Record the timestamp, host, scheme, path, and response status.
4. Check whether the response contains a `Set-Cookie` header; record only the cookie name and attributes, without copying the ID value into tickets/logs.
5. Send the next request to the same application and confirm whether the cookie is present in the request headers.
6. Note which instance handled the request if there are multiple nodes.
7. Search logs using the same correlation/request ID across the filter, repository, and backend.
8. Inspect the session record using an appropriate administrative tool without modifying or deleting data.

It is best to use a test account and a fresh session. Never take a real user's session cookie to share in chat, logs, or screenshots.

A short tracking table helps comparison:

| Checkpoint | What to record |
|---|---|
| After login | Is `Set-Cookie` present? Cookie name, Domain, Path, Secure, HttpOnly, SameSite |
| Next request | Is the cookie sent? Do host/scheme/path match? |
| At the app | Which node received the request? Did the filter/manager run? |
| At the resolver | Is there an ID after parsing? Do not log raw ID values |
| At the repository | Which backend/namespace was accessed? Was the session found? |
| At the store | Does the key/row exist? Is TTL/expiry still valid? |
| After processing | Were attributes loaded and did the response modify the cookie? |

## 4. Branch 1: Cookie Is Not Issued in the Response

If login or a session-creating endpoint returns a response without a session cookie, check:

- Did the handler actually call an operation that creates/retrieves the session? In Servlet, `request.getSession()` creates a session when none exists; `getSession(false)` does not. In WebFlux, `exchange.getSession()` returns a publisher and must be chained into the reactive pipeline.
- Was the response redirected, committed early, or had headers overwritten by a filter/proxy?
- Is a custom cookie resolver/serializer configured?
- Does the application use a stateless mechanism, bearer token, or a session policy that does not create sessions?
- Was the session created and then invalidated immediately within the same request?

With Servlet, check the `CookieSerializer` bean if the application configures Spring Session manually. With WebFlux, check `WebSessionIdResolver` and how response cookies are written. Do not configure multiple incompatible resolvers/serializers at the same time.

If an endpoint only reads data and does not require a session, having no new cookie may be expected behavior. Identify which endpoints are expected to create a session before treating a missing cookie as a bug.

## 5. Branch 2: Cookie Exists in Browser but Is Not Sent

Open the browser's DevTools, select the subsequent request, and inspect Request Headers/Cookies. Check the reason the browser excluded the cookie if DevTools shows warnings.

### 5.1. Domain and Host

A host-only cookie is only sent to the host that issued it. If the server issues a cookie from `app.example.com` but the subsequent request goes to `api.example.com`, a host-only cookie will not be sent to the other host.

The `Domain` attribute can broaden the scope to subdomains, but broadening it unnecessarily increases the attack surface. Choose the narrowest domain that fits the architecture.

### 5.2. Path

A cookie with `Path=/portal` is only sent to matching paths under `/portal`. If a reverse proxy rewrites the context path or the application is accessed at a different path, the cookie may not be sent.

Check the public URL that the browser calls, not just the internal context path seen by the application.

### 5.3. Secure and HTTPS Termination

A `Secure` cookie is only sent by the browser over HTTPS. If users connect via HTTPS externally but the reverse proxy forwards HTTP to the application, the application may detect the wrong scheme if forwarded headers are not handled properly. This can cause the response to omit the cookie or emit wrong attributes.

Check:

- Whether the browser uses HTTPS and the canonical URL is correct.
- Whether the proxy forwards the original scheme via trusted headers.
- Whether Spring Boot has forwarded headers configured to match the proxy.
- Whether the cookie serializer sets `Secure` appropriately for the public environment.

Do not disable `Secure` in production to work around proxy issues. Fix scheme detection and TLS termination configuration.

### 5.4. SameSite

`SameSite=Strict` can prevent the cookie from being sent when a user navigates to the application from another site. `Lax` allows certain safe top-level navigations but typically blocks cross-site POSTs and many background requests. `None` allows cross-site cookies in supporting browsers and also requires `Secure`.

If the issue only occurs inside an iframe, SSO flow, redirect from an identity provider, or cross-site frontend, check SameSite and browser third-party cookie policies. Do not assume all browsers allow third-party cookies.

### 5.5. Duplicate Cookie Names

A browser may store multiple cookies with the same name but different Domain or Path values. The server may receive multiple values or an unexpected value. Inspect all cookies sharing that name and clear stale cookies in the test profile after recording evidence.

Do not advise users to clear all cookies as a first step. First determine which cookie was issued, its scope, and which request failed to send it.

## 6. Branch 3: Cookie Is Sent but Session ID Is Not Resolved

If the request includes the cookie, check the cookie name expected by the server:

- Spring Session Servlet uses the cookie name `SESSION` by default, though it can be changed via `DefaultCookieSerializer`.
- WebFlux uses a default cookie resolver as well, which can also be renamed via `CookieWebSessionIdResolver`.
- An application may use a header or a custom resolver instead of a cookie.

Cookie names are case-sensitive in HTTP header/cookie handling. A Servlet container's `JSESSIONID` cookie is not automatically Spring Session's session ID. If an application migrated from container sessions to Spring Session, verify the active resolver and cookie name.

Check ID format and resolver behavior:

- Are there spaces, delimiters, or broken encoding introduced by a proxy/gateway?
- Are there multiple cookies with the same name?
- Is the resolver reading the right cookie/header?
- Was the cookie ID rotated after login or privilege elevation?
- Did the client keep sending the old ID after the server issued a new one?

Do not log the full ID. You may use a one-way fingerprint or truncated hash only in a controlled environment to correlate requests, ensuring that the fingerprint cannot be used as a credential.

## 7. Branch 4: Filter or WebFlux Integration Does Not Run

### 7.1. Servlet Applications

For Servlet, check:

- The Spring Session dependency matching the backend is present at runtime.
- Auto-configuration or repository-enabling configuration is loaded.
- The `springSessionRepositoryFilter` filter bean exists and is registered with the Servlet container.
- The filter runs for URLs requiring sessions and is not skipped by filter registration mappings.
- `SessionRepositoryFilter` is ordered before filters that use `HttpSession`, especially Spring Security.
- No manually registered filter duplicates the auto-configured filter.

Spring Boot typically registers the filter automatically when Spring Session is properly configured. If registered manually via a Servlet initializer or container configuration, verify both mapping and ordering. A filter bean present in the application context but never invoked by the container still leaves sessions behaving like local sessions or failing to work as expected.

If one endpoint uses container sessions while another uses Spring Session, check filter ordering and whether multiple session mechanisms coexist.

### 7.2. WebFlux

WebFlux does not use Servlet filters. Check:

- `WebSessionManager` is configured properly.
- `WebSessionIdResolver` reads the right cookie/header.
- `WebSessionStore` is wired to a reactive Spring Session repository.
- Handlers return the publisher and chain session operations into the reactive pipeline.
- Code does not call a detached `subscribe()` and return the response before saving completes.
- A blocking JDBC repository is not used as if it were a reactive repository.

For WebFlux, a reactive Redis repository is the common choice. Standard Spring Session JDBC targets Servlet and blocking JDBC; do not assume it is directly compatible with WebFlux. If a relational database is required in WebFlux, a reactive solution such as R2DBC or a purpose-built adapter is needed.

## 8. Branch 5: Namespace or Backend Mismatch

A session can be saved successfully while the next request looks in a different namespace. This commonly appears when nodes have inconsistent configurations or a deployment changes the prefix/schema.

### 8.1. Redis Namespace

Spring Session Redis uses a namespace to group session keys. The default namespace is typically `spring:session`, though applications can customize it. The exact property or configuration style depends on the Spring Boot/Spring Session version.

Check:

- Do all nodes share the same Redis host/cluster, database index, and namespace?
- Is one node pointing to a dev/test environment or a different database index?
- Is a custom namespace configured in annotations/configuration?
- Does the session's Redis key still exist and is its TTL greater than 0?
- Is there an eviction policy, cleanup job, or unexpected key deletion?

Read-only Redis CLI commands can be used to look up keys under a known prefix:

~~~text
SCAN 0 MATCH spring:session:* COUNT 100
TTL spring:session:sessions:<session-id>
~~~

This is an illustrative example. Do not use `KEYS *` on a large production Redis instance because it can block the server. Do not run `DEL`, `FLUSHDB`, or modify internal hashes "to test". Replace `<session-id>` with a test ID only inside a secure terminal session; do not put real user IDs into logs or tickets.

Redis may store the session record alongside related indexes/metadata. Do not assume a single key reflects the entire state; the exact structure depends on implementation and version. Use the Spring Session repository/API or controlled observation to confirm.

### 8.2. JDBC Schema and Tables

Standard Spring Session JDBC uses session and session attribute tables, commonly named `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES`. Table names can be customized.

Check:

- Has the Spring Session schema been created in the database the application actually connects to?
- Do all nodes share the same datasource, schema, catalog, and table names?
- Does the database user have the required SELECT/INSERT/UPDATE/DELETE privileges?
- Is a migration or cleanup job deleting sessions unexpectedly?
- Is the session row still valid according to the expiry column?
- Does the attributes table hold rows corresponding to the session row?

Read-only queries can begin with:

~~~sql
SELECT PRIMARY_ID, SESSION_ID, CREATION_TIME, LAST_ACCESS_TIME,
       MAX_INACTIVE_INTERVAL, EXPIRY_TIME
FROM SPRING_SESSION
WHERE SESSION_ID = :sessionId;
~~~

And inspect attributes:

~~~sql
SELECT SESSION_PRIMARY_ID, ATTRIBUTE_NAME
FROM SPRING_SESSION_ATTRIBUTES
WHERE SESSION_PRIMARY_ID = :primaryId;
~~~

Column names and schema must be checked against the schema script for your exact version and database. Query read-only; do not select or print sensitive attribute values. Use a test session ID and bind parameters rather than concatenating strings directly.

## 9. Branch 6: Data Missing, TTL Expired, or Invalidated

If the filter/resolver runs properly but the repository returns no session, verify:

1. Was the session ever saved? Did a session-creating request complete successfully?
2. Did the session-creating request finish normally so the repository could flush?
3. Was the session ID changed after login or privilege elevation?
4. Was there a logout/invalidate operation or session destruction event?
5. Has the TTL or inactivity timeout elapsed?
6. Did Redis eviction, a cleanup job, a database purge, or an operator delete the data?

Distinguish cookie timeout from session timeout:

- Cookie `Max-Age`/`Expires` controls how long the browser keeps the cookie.
- Session inactivity timeout controls how long the server/repository considers the session valid.
- Redis TTL or the JDBC expiry record reflects the actual storage policy, which may be rounded or cleaned asynchronously depending on the implementation.

A cookie still existing does not mean the server-side session still exists. Conversely, a session record may remain in the store for a while after the browser deletes the cookie; the server cannot associate a request with a session if the client does not send the ID.

If a session has been invalidated, re-sending the old cookie must not restore the session. That is correct security behavior, not a storage bug.

## 10. Session Exists but Attributes Are Missing

When the repository finds the session but the controller cannot read the expected attribute, check:

- Is the request using the right session ID?
- Is the code writing attributes into a new session because of an accidental `getSession()` call?
- Was `invalidate()` called or the ID changed in an earlier step?
- Were attributes written before the response committed/flushed?
- Did an exception cause the request to terminate before saving?
- Do all nodes share the same serializer and class versions for stored objects?
- Did the attribute name change in casing or business namespace?
- Did a concurrent request overwrite or remove the attribute?

Prefer storing simple, stable, serializable data types. When storing Java objects, changes to classes, packages, or `serialVersionUID` can prevent old sessions from deserializing after a deploy. Have a data compatibility strategy or let old sessions expire before removing legacy classes.

Do not use the session to store large objects or full persistence entities. Store reference IDs and load business data from the authoritative source when needed.

## 11. Diagnosing Single-Node Failures

If the same cookie sometimes works and sometimes loses the session depending on which node handles the request, suspect inconsistent node configuration.

Safely compare across instances:

| Item | Must be identical or compatible |
|---|---|
| Session cookie | Name, Domain, Path, SameSite, Secure, and resolver |
| Backend | Redis cluster/database or datasource/schema |
| Namespace | Redis prefix or JDBC tables/schema |
| Serialization | Serializer, class versions, and object mapper configuration |
| Session policy | Timeout, flush mode, save mode, and security configuration |
| Filter/integration | Filter registration/order or WebFlux manager/store |
| Proxy | Forwarded headers, public host, scheme, and path |
| Version | Spring Boot/Spring Session and compatible data structures during rolling deploys |

Sticky sessions can make the symptom temporarily disappear by routing requests back to the old node, but they do not fix a broken shared store or mismatched node config. In a shared-session architecture, every node must be able to read the same session.

## 12. Quick Diagnostic Decision Tree

~~~mermaid
flowchart TD
    A[User reports lost session] --> B{Session-creating response has Set-Cookie?}
    B -->|No| C[Check handler, session policy, resolver, and response]
    B -->|Yes| D{Next request sends cookie?}
    D -->|No| E[Check Domain, Path, Secure, SameSite, HTTPS]
    D -->|Yes| F{Filter or WebFlux manager runs?}
    F -->|No| G[Check registration, mapping, order, and context]
    F -->|Yes| H{Repository finds session?}
    H -->|No| I[Check ID, namespace, backend, TTL, invalidation]
    H -->|Yes| J{Expected attributes present?}
    J -->|No| K[Check flush, serialization, attribute name, overwrites]
    J -->|Yes| L[Check authorization, security context, and app logic]
    I --> M[Compare config across nodes]
    K --> M
~~~

This tree helps select the next layer to inspect. It does not replace collecting request/response evidence and logs at each layer; a single symptom can have multiple concurrent causes.

## 13. Logs and Metrics for Diagnosis Without Exposing Sessions

Useful logs should describe processing state without recording credentials:

- Correlation ID/request ID.
- Instance ID, deployment version, and route.
- Configured session repository type and namespace (excluding secrets).
- Whether a session cookie is present.
- Cookie name and resolver type.
- Session lookup result: found, missing, expired, or error.
- Repository read/write latency and backend errors.
- Whether rotation/invalidation occurred.
- Response status and whether a cookie was issued/cleared.

Do not log:

- Full session IDs.
- Cookie values or `Authorization` headers.
- CSRF tokens, access tokens, or refresh tokens.
- Attribute contents containing personal data or secrets.
- Connection strings containing passwords.

If you need to correlate a session across logs, use a one-way fingerprint generated with a dedicated log secret rotated per policy. Do not use a guessable truncated session ID or any value reusable as a credential.

Metrics to track:

| Metric | What it can detect |
|---|---|
| Session create/save/find/delete count | Sudden spike in new sessions or session loss |
| Repository lookup miss rate | ID not found or wrong namespace/backend |
| Redis/JDBC operation latency | Slow store causing request timeouts |
| Repository error count | Connection, serialization, or schema errors |
| Session expiry/cleanup count | Abnormal TTL or cleanup changes |
| Cookie missing/invalid count | Client not sending cookies or resolver failing to parse |
| Per-instance comparison | One node behaving differently from the rest |

Build dashboards grouped by instance and version to spot errors occurring only after a rollout or on a subset of nodes.

## 14. Common Issues and Fixes

| Symptom | Possible cause | Resolution |
|---|---|---|
| No `Set-Cookie` after login | Session not created, stateless app, or resolver not issuing cookie | Check session policy and whether the endpoint actually creates a session |
| Cookie exists but is not sent back | Domain/path/scheme/SameSite mismatch | Inspect DevTools and public URL behind proxy |
| Cookie sent but server creates a new session | Wrong cookie name, filter not running, or repository miss | Verify resolver, filter order, and lookup |
| Redis has key but app cannot find it | Different namespace, database index, or cluster endpoint | Compare node configurations and prefixes |
| JDBC has row but session is not loaded | Different datasource/schema/table or expired row | Verify connection and expiry against the version-matching schema |
| Session exists but attributes are missing | Flush incomplete, serialization error, or code wrote to wrong session | Check exceptions, serializer, and response commit timing |
| Only new nodes lose old sessions | Incompatible namespace, serializer, or version change | Roll out a rolling-compatible migration |
| Session lost after a fixed period | Inactivity timeout or store TTL | Compare cookie lifetime, session timeout, and store expiry |
| Session lost after logout | Session was properly invalidated | Verify logout contract and client receiving expired cookie |
| Unstable session loss across nodes | Config drift or different backends | Compare config fingerprints and store access from each node |

## 15. Ordered Incident Troubleshooting Procedure

When receiving a session-loss report, proceed in this order:

1. **Confirm scope:** one user, one browser, one endpoint, one node, or the whole cluster.
2. **Reproduce safely:** use a test account and fresh session; record timestamps and correlation ID.
3. **Check response:** confirm whether the session cookie is issued with the right attributes.
4. **Check next request:** confirm the browser sends the right cookie to the right host/path/scheme.
5. **Check integration:** confirm the Servlet filter or WebFlux manager/resolver runs.
6. **Check repository:** confirm lookups hit the right backend and namespace.
7. **Check store:** verify the key/row, TTL/expiry, and attribute metadata using read-only operations.
8. **Compare nodes:** inspect config, versions, serializers, schema, and proxy headers.
9. **Check lifecycle:** look for rotation, invalidation, logout, timeout, and cleanup events.
10. **Remediate in a controlled way:** change one factor, reproduce again, verify the next request, and watch metrics.

Do not flush Redis namespaces, truncate tables, raise global TTLs, or restart the entire cluster before knowing where the data lives and what the root cause is. If destructive actions or data migrations are needed, have a separate operational plan and proper approval.

## 16. Regression Testing After Fixing

After remediation, prove the full chain works:

- Create a new session and receive a cookie with the expected attributes.
- Send the next request with the cookie and restore attributes.
- Send a request to another instance and read the same session from the shared store.
- Modify attributes, complete the response, and read them back on the subsequent request.
- Rotate the ID if the authentication flow requires it; the new cookie must be used.
- Invalidate/logout; the old ID must not restore the session.
- Wait through a controlled interval to verify timeout matches configuration.
- Restart one application node and verify saved sessions still work on remaining nodes.
- Run browser tests for SameSite, Secure, Domain, and Path if cookie policy changed.

Tests should cover both valid and failure cases: missing cookie, non-existent ID, repository timeout, store unavailable, expired session, and incompatible serializer. Do not treat a single successful login as enough to confirm the bug is fixed.

## 17. Operational Checklist

- [ ] A request can be traced from browser to instance and repository via correlation ID.
- [ ] Cookie name, Domain, Path, Secure, HttpOnly, and SameSite are explicitly configured.
- [ ] Reverse proxy forwards scheme/host/path accurately and the app only trusts configured proxies.
- [ ] Servlet filter or WebFlux manager/store is properly registered.
- [ ] All nodes use the same backend, namespace/schema, and compatible configurations.
- [ ] Redis namespace or JDBC schema is verified against the exact version.
- [ ] TTL, inactivity timeout, and cleanup policy are clearly understood.
- [ ] Serialization is compatible across rolling deployments.
- [ ] Logs contain no session IDs, cookies, tokens, or sensitive attributes.
- [ ] Metrics exist for create, lookup miss, save, delete, expiry, and store errors.
- [ ] Round-trip tests exist across subsequent requests and across different nodes.
- [ ] A read-only procedure exists to inspect the store before performing data-modifying operations.

When a session is lost, trace the chain cookie → session ID → filter/resolver → repository → namespace/backend → record and TTL. An unsent cookie, an unexecuted filter, a mismatched namespace, and expired data are distinct failures requiring evidence at the right layer. Only after identifying the broken link should you change configuration or data. For multi-instance Spring Session deployments, the final proof is that the next request, even when routed to another node, accurately restores the saved session.
