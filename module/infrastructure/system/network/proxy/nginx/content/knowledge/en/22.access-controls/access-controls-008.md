# Restricting HTTP Methods and Testing Application Behavior

An API or web server typically requires only a specific set of HTTP methods per route. Read-only pages may accept only GET and HEAD; resource-creation endpoints need POST; update endpoints may use PUT or PATCH; deletion endpoints use DELETE. If a server accepts methods outside the application's contract, the attack surface and risk of unintended data modification increase.

Nginx can restrict methods at the reverse proxy layer using `limit_except`, or inspect `$request_method` to return appropriate status codes. Yet method restriction is only one control layer. The backend must still authenticate users, check per-resource permissions, defend against CSRF for cookie sessions, and validate business rules. A request using POST is not automatically valid simply because POST is allowlisted.

This lesson belongs to the **Access Controls** chapter of the **NETWORK_PROXY_NGINX** module. You will design per-route method allowlists, understand the GET/HEAD relationship, handle OPTIONS and CORS preflight, distinguish 403 from 405, control method overrides, and test actual behavior between Nginx and backends.

After this lesson, you can:

- Explain the meaning of common HTTP methods and select appropriate methods per route.
- Use `limit_except` to restrict methods inside a location.
- Understand why permitting GET also permits HEAD in Nginx.
- Distinguish requests denied by access policy (403) from methods unsupported by a resource (405).
- Handle OPTIONS/CORS preflight while still protecting actual requests.
- Recognize risks from `X-HTTP-Method-Override` and similar headers.
- Combine method allowlists with authentication, authorization, CSRF, and business validation.
- Build a test matrix for valid methods, invalid methods, and backend behavior.

## 1. HTTP Methods and the Application Contract

### 1.1. Methods Describe Request Semantics

An HTTP method indicates what kind of action the client intends on the target resource. Common methods:

| Method | Common Meaning | Usage Example |
|---|---|---|
| GET | Retrieve a representation of a resource | Fetch product list |
| HEAD | Like GET without returning a response body | Check headers or metadata |
| POST | Submit data for processing or create an action | Create an order |
| PUT | Create or replace the representation at the target URI | Replace an entire configuration |
| PATCH | Partially update a resource | Change one field's status |
| DELETE | Request deletion of a resource | Delete a record |
| OPTIONS | Query communication options/supported methods; also used for CORS preflight | Browser checks before cross-origin request |
| TRACE | Diagnostic loop-back test | Usually unnecessary on public APIs |
| CONNECT | Establish a tunnel to a destination | Typically used only on specialized forward proxies |

Extension methods such as WebDAV can include PROPFIND, PROPPATCH, MKCOL, COPY, MOVE, LOCK, and UNLOCK. Allow them only if the application genuinely provides that functionality.

### 1.2. Safe and Idempotent

Two key concepts in API design:

- **Safe method:** under HTTP semantics, the client does not request a change to application state. GET, HEAD, and OPTIONS are safe methods.
- **Idempotent method:** executing the same request multiple times has the same intended effect on resource state as executing it once. GET, HEAD, PUT, and DELETE are defined as idempotent; POST is generally non-idempotent.

Idempotent does not mean responses must be identical or operations leave no logs/audits. It describes the intended effect on resource state.

Never implement state-changing actions via GET. For example, `/delete?id=42` should not delete a record simply because it received a GET. Browsers, crawlers, prefetchers, or caches may issue GET automatically; write operations must use appropriate methods and controls.

### 1.3. Method Allowlists Depend on the Route

No single allowlist fits every endpoint. Example:

| Route | Expected Methods | Notes |
|---|---|---|
| `/healthz` | GET, HEAD | Read-only health check |
| `/public/catalog/` | GET, HEAD, OPTIONS | Public content |
| `/api/products/` | GET, HEAD, POST, OPTIONS | Read and create products |
| `/api/products/42` | GET, HEAD, PUT, PATCH, DELETE, OPTIONS | Read/update/delete a single product |
| `/auth/login` | POST, OPTIONS | Submit login credentials |
| `/admin/` | Per business logic | Requires additional authentication and authorization |

The table is illustrative only. The actual contract must derive from your API and backend. If an endpoint does not support PUT, do not add PUT merely because a broad location allows it.

## 2. Restricting Methods with limit_except

### 2.1. Syntax and Behavior

`limit_except` is valid only inside `location`. Structure:

~~~nginx
location /api/ {
    limit_except GET POST {
        deny all;
    }

    proxy_pass http://api_backend;
}
~~~

This directive applies the rules inside the block to methods **not listed** after `limit_except`. In the example, GET and POST are permitted to proceed; other methods are rejected by `deny all` during the access phase.

Key point to remember: `limit_except GET POST` does not automatically return 405 by itself. Paired with `deny all`, unlisted requests typically receive HTTP 403 Forbidden. This is the outcome of Nginx access control.

### 2.2. GET Implicitly Includes HEAD

Under Nginx behavior, when GET is listed in `limit_except`, HEAD is also permitted. Example:

~~~nginx
location /public/ {
    limit_except GET {
        deny all;
    }

    proxy_pass http://public_backend;
}
~~~

This location permits GET and HEAD; other methods are denied. You do not need to add HEAD to the list for Nginx to allow HEAD, though you may write it explicitly in API documentation for operator clarity.

If HEAD is forwarded upstream, the backend must handle HEAD semantics properly. Nginx can forward the request; never assume the backend produces accurate response headers merely because the method passed the allowlist.

### 2.3. Allowing Specific Method Sets

Example read-and-create API:

~~~nginx
location ^~ /api/ {
    limit_except GET POST {
        deny all;
    }

    proxy_pass http://api_backend;
}
~~~

Example read-only endpoint:

~~~nginx
location ^~ /reports/ {
    limit_except GET {
        deny all;
    }

    proxy_pass http://report_backend;
}
~~~

Example update API including PUT, PATCH, and DELETE:

~~~nginx
location ^~ /api/items/ {
    limit_except GET POST PUT PATCH DELETE OPTIONS {
        deny all;
    }

    proxy_pass http://api_backend;
}
~~~

With GET listed, HEAD is also permitted. OPTIONS is listed if the endpoint must handle preflights or advertise capabilities. Never add methods to the list that the backend does not support.

### 2.4. Combining Method Restrictions with IP allow/deny

`limit_except` can apply access rules to methods outside the list. Example: public GET, while only internal networks may call write methods:

~~~nginx
location ^~ /admin-api/ {
    limit_except GET {
        allow 10.20.0.0/16;
        allow 192.0.2.40;
        deny all;
    }

    proxy_pass http://admin_backend;
}
~~~

In this example:
- GET and HEAD are not restricted by the rules inside `limit_except`.
- Other methods are permitted only from the listed addresses.
- Unmatched addresses are denied.

IP allowlists do not replace authentication. If the admin application has users and roles, the backend must still verify identity, permissions, and resource ownership.

### 2.5. Location Scope Determines Policy

Method policy attaches to the location processing the request. If the same API has multiple exact, prefix, or regex locations, a request might match a location without the intended allowlist.

For instance, restricting `location /api/` while also having `location ~ \.php$` or a separate exact location can cause certain URLs to follow a different policy. Use `nginx -T` to inspect the included config and verify which location is actually selected for each URL.

Prefer organizing APIs under clean prefixes, use `^~` when protecting prefixes from regex locations, and avoid overlapping locations without testing.

### 2.6. Method Tokens Are Case-Sensitive

HTTP method names are case-sensitive tokens per protocol semantics. Use standard uppercase forms like GET, POST, PATCH, and DELETE across clients, backends, and Nginx. Never assume `get` or `post` equals GET/POST; non-standard tokens must be tested and handled under the actual allowlist.

## 3. Distinguishing 403, 405, and 501

These three status codes express distinct causes: policy denial, method unsupported by the resource, or method unimplemented by the server.

| Status | Meaning | Where Typically Decided |
|---|---|---|
| 403 Forbidden | Server understands request yet policy forbids execution | Nginx access rules, WAF, or authorization layer |
| 405 Method Not Allowed | Resource does not support the used method | Application router/backend |
| 501 Not Implemented | Server does not support or recognize the required method capability | HTTP server or protocol layer |

`limit_except` combined with `deny all` typically returns 403. This is appropriate when Nginx enforces an access policy, such as blocking all methods outside GET/POST.

To express that a resource does not support a method, let the router/backend return 405 along with an `Allow` header listing the methods supported by that resource. Per HTTP semantics, a 405 response must include `Allow`. Example:

~~~http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, POST, OPTIONS
Content-Type: application/json
~~~

Never convert every 403 into 405 via a global `error_page`. A 403 may stem from IP policy, authentication, or access rights; turning it into 405 misrepresents the semantics and obscures the cause.

### 3.1. When Explicit Method Checking Is Needed

If the gateway itself must return 405 instead of 403, you can define a `map` in the `http` context:

~~~nginx
http {
    map $request_method $api_method_rejected {
        default 1;
        GET     0;
        HEAD    0;
        POST    0;
        OPTIONS 0;
    }
}
~~~

Inside the location, use `if` solely to return:

~~~nginx
location ^~ /api/read-write/ {
    if ($api_method_rejected) {
        add_header Allow "GET, HEAD, POST, OPTIONS" always;
        return 405;
    }

    proxy_pass http://api_backend;
}
~~~

If the gateway generates 405 itself, it must attach the proper `Allow` header to that 405 response and you must verify the header on the running config. Alternatively, let the backend return 405 with `Allow`, especially when supported methods vary per resource.

## 4. OPTIONS and CORS Preflight

### 4.1. OPTIONS Is Not Just a Secondary Method

Browsers typically send a CORS preflight before cross-origin requests that use non-simple methods or headers. A preflight is an OPTIONS request with headers such as:

~~~http
OPTIONS /api/items/42 HTTP/1.1
Origin: https://console.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type
~~~

The server responds with CORS headers, for example:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://console.example.test
Access-Control-Allow-Methods: GET, HEAD, POST, PATCH, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
~~~

If `limit_except` blocks OPTIONS, preflight gets 403 and the browser will not dispatch the subsequent PATCH request. Thus, when an API uses CORS, decide whether OPTIONS is handled by the backend or by Nginx.

### 4.2. Forwarding OPTIONS to the Backend

The simple approach is allowing OPTIONS in the allowlist and letting the backend handle CORS:

~~~nginx
location ^~ /api/ {
    limit_except GET POST OPTIONS {
        deny all;
    }

    proxy_pass http://api_backend;
}
~~~

With GET listed, HEAD is also permitted. If the API truly supports PUT, PATCH, or DELETE, add those exact methods to the allowlist and configure `Access-Control-Allow-Methods` on the backend to match.

Permitting OPTIONS at Nginx does not automatically permit PUT or PATCH. Preflight is merely the browser's inquiry; the actual request must still pass Nginx's method policy and backend authorization.

### 4.3. Responding to Preflight at Nginx

You can handle OPTIONS at the edge if allowed origins, methods, and headers are tightly controlled:

~~~nginx
location ^~ /api/ {
    add_header Access-Control-Allow-Origin "https://console.example.test" always;
    add_header Access-Control-Allow-Methods "GET, HEAD, POST, OPTIONS" always;
    add_header Access-Control-Allow-Headers "Authorization, Content-Type" always;
    add_header Access-Control-Allow-Credentials "true" always;
    add_header Access-Control-Max-Age 600 always;
    add_header Vary "Origin" always;

    # Preflight is answered at Nginx; actual requests still pass through limit_except.
    if ($request_method = OPTIONS) {
        return 204;
    }

    limit_except GET POST {
        deny all;
    }

    proxy_pass http://api_backend;
}
~~~

In this example, preflight is answered before the access phase, while other requests still undergo `limit_except`. CORS allow-methods lists only GET, HEAD, POST, and OPTIONS because those are the methods actually permitted in this location. If PATCH is needed, update both the CORS policy and the Nginx allowlist.

When allowing credentials, do not use `Access-Control-Allow-Origin: *`; return an explicit allowlisted origin. If supporting multiple origins, use `map` to check `$http_origin` and reflect only approved values. Never echo arbitrary client-sent Origins.

Designate a single layer as the owner of CORS headers. If Nginx emits headers while the backend also emits the same headers, browsers may receive duplicate or invalid values. When Nginx owns the decision, use `proxy_hide_header` to suppress upstream CORS headers before Nginx adds its own. Check `add_header` inheritance rules when configuring multiple locations.

### 4.4. CORS Does Not Replace Authorization

CORS is a browser mechanism governing whether JavaScript can read cross-origin responses. It does not prevent curl, native apps, or custom clients from calling the API. Therefore:
- Nginx still restricts methods per route.
- The backend still authenticates users and checks per-resource permissions.
- Write requests still require CSRF checks if using automatically sent cookies.
- A CORS origin allowlist is not a list of authorized users.

If browser preflight succeeds yet the actual request is blocked by Nginx, synchronize the CORS method list and the method allowlist. If preflight returns 204 yet lacks `Allow-Origin`/`Allow-Headers`, the browser will still reject the request.

## 5. Method Overrides and How Backends Interpret Requests

### 5.1. Override Headers Can Change the Effective Method

Some frameworks support method overrides, where a client sends POST accompanied by a header:

~~~http
POST /api/items/42 HTTP/1.1
X-HTTP-Method-Override: DELETE
Content-Type: application/json
~~~

By default, Nginx does not turn POST into DELETE based on this header. However, the backend application or middleware may read the header and execute a DELETE action. In that case, the gateway sees only POST, and a POST allowlist no longer reflects the actual action executed by the backend.

Some frameworks also support form parameters like `_method=DELETE` instead of headers. Nginx does not interpret body fields as a new method. If backend middleware supports this style, disable or restrict it in the application, and test the effective method after middleware. Clearing headers with `proxy_set_header` does not remove fields inside the body.

### 5.2. If Overrides Are Unused, Strip the Headers

Inside API locations, clear override headers the backend does not need:

~~~nginx
location ^~ /api/ {
    proxy_set_header X-HTTP-Method-Override "";
    proxy_set_header X-Method-Override "";
    proxy_set_header X-HTTP-Method "";

    limit_except GET POST {
        deny all;
    }

    proxy_pass http://api_backend;
}
~~~

Nginx will omit these headers when forwarding upstream. Clear only headers agreed upon with the application; verify whether middleware/frameworks use other header names.

### 5.3. If the Application Must Support Method Overrides

If legacy clients or an integration protocol require overrides:
- Define the exact header and set of permitted target methods.
- Ensure the backend processes overrides only after request authentication.
- Never allow overriding into a write method if the gateway permits only read methods.
- Enforce CSRF protection when authentication relies on cookies.
- Audit both the original method and the effective method without logging credentials.
- Test both the original request method and the post-override method.

Ideally, keep gateway and backend aligned on the same method contract. Avoid letting Nginx permit POST broadly while the backend silently turns POST into DELETE/PUT without matching policy.

## 6. Nginx Restricts Methods, Backends Enforce Behavior

### 6.1. Allowlists Are Not Authorization

Nginx sees only the method, URI, headers, and certain request attributes. It does not know whether the current user has permission to modify this exact record. For instance, Nginx may allow PATCH on `/api/orders/42`, yet the backend must still verify:
- The user is logged in and the token/session is valid.
- The user is authorized to act on order 42.
- The order belongs to a tenant the user may access.
- The order's state permits modification.
- The fields in the payload are allowed to be updated.
- The request satisfies business rules and input validation.

Never rely on hard-to-guess URLs or a method passing Nginx as a replacement for per-resource authorization.

### 6.2. Methods Do Not Guarantee Correct Backend Semantics

Backends can still misbehave even if Nginx allows only GET:
- GET modifies data, such as triggering actions via query parameters.
- HEAD is handled like GET yet still triggers side effects.
- POST reads private data without checking permissions.
- DELETE removes resources the user does not own.
- PUT/PATCH allows mass assignment, updating sensitive fields.
- OPTIONS inadvertently leaks unnecessary internal details.

Verify application behavior using integration tests, audit logs, and response inspection. For GET/HEAD/OPTIONS, confirm there are no side effects beyond safe semantics. For write methods, confirm authorization, validation, CSRF, and auditing.

### 6.3. CSRF with Cookie Authentication

Browsers automatically attach matching cookies according to domain/path/`SameSite` on requests. When an application relies on cookie sessions, a malicious page may attempt to trick the browser into sending state-changing requests to the logged-in app.

Typical coordinated defenses:
- Backend-verified CSRF tokens for state-changing requests.
- `Origin`/`Referer` checks per policy.
- Session cookies with appropriate `Secure`, `HttpOnly`, and `SameSite`.
- Never performing write operations via GET.
- Never treating CORS as the sole CSRF defense.

Nginx can restrict methods or block certain routes, yet the backend must validate CSRF tokens and user permissions.

### 6.4. Per-Route Authentication and Authorization

You can use Nginx Basic Auth or `auth_request` to add a gateway authentication layer, yet the backend still must check resource permissions. For example, an admin route can require gateway authentication prior to proxying:

~~~nginx
location ^~ /admin-api/ {
    auth_request /_auth_check;
    limit_except GET POST {
        allow 10.20.0.0/16;
        deny all;
    }
    proxy_pass http://admin_backend;
}

location = /_auth_check {
    internal;
    proxy_pass http://auth_service/verify;
    proxy_pass_request_body off;
    proxy_set_header Content-Length "";
    proxy_set_header X-Original-URI $request_uri;
    proxy_set_header X-Original-Method $request_method;
}
~~~

This is a skeleton example; the auth service must validate credentials and return the appropriate status. Nginx does not understand admin roles unless the auth service provides that decision.

## 7. Designing Method Policies by Endpoint Type

Each route should have the minimal method list matching its API contract. For instance, read-only static assets, read APIs allowing GET/HEAD, and write APIs exposing only the specific update methods truly required.

### 7.1. Read-Only Static Content

For static websites, typically only GET and HEAD are needed:

~~~nginx
location ^~ /assets/ {
    limit_except GET {
        deny all;
    }
    try_files $uri =404;
}
~~~

POST, PUT, PATCH, DELETE, or other methods are rejected by the access policy. If the site needs OPTIONS for CORS or a health/check tool, explicitly define where it is handled rather than opening all methods.

### 7.2. Read APIs

~~~nginx
location ^~ /api/read/ {
    limit_except GET {
        deny all;
    }
    proxy_pass http://api_backend;
}
~~~

GET and HEAD are allowed. The backend still enforces read permissions per user, tenant, and resource.

### 7.3. Write APIs

~~~nginx
location ^~ /api/write/ {
    limit_except POST PUT PATCH DELETE OPTIONS {
        deny all;
    }
    proxy_pass http://api_backend;
}
~~~

This example permits write methods and OPTIONS. GET is absent from the list, so GET/HEAD are restricted. Verify whether each endpoint actually needs all of these methods; if not, create narrower per-route locations.

### 7.4. Login Endpoints

~~~nginx
location = /auth/login {
    limit_except POST OPTIONS {
        deny all;
    }
    proxy_pass http://auth_backend;
}
~~~

GET/HEAD are disallowed on login endpoints. OPTIONS may be needed if a frontend calls cross-origin. The backend must rate-limit logins, verify credentials, manage sessions, and return appropriate errors.

### 7.5. Disallow TRACE, CONNECT, or WebDAV Unless Used

For standard APIs, omit TRACE, CONNECT, and WebDAV methods from allowlists. If an application uses WebDAV, identify the exact methods required and enforce authentication, authorization, path scoping, and write permissions. Never broaden methods merely to make an unknown client work.

Methods not listed in `limit_except` paired with `deny all` are rejected. Test both proxied requests and direct requests to the backend if the backend is reachable from another network.

## 8. Testing Method Policies with curl and Integration Tests

Do not test only the homepage or a single GET request. Send every method to the exact route and observe status codes, `Allow` headers, upstream behavior, and backend side effects.

### 8.1. Testing Allowed Methods

~~~bash
curl -i https://api.example.test/api/items
curl -I https://api.example.test/api/items
curl -i -X POST https://api.example.test/api/items \
  -H "Content-Type: application/json" \
  --data '{"name":"test-item"}'
~~~

Expected:
- GET returns data according to user permissions.
- HEAD returns appropriate headers with no body.
- POST creates data only if the backend authenticates and validates successfully.
- Response status and body adhere to the API contract.

### 8.2. Testing Blocked Methods

~~~bash
curl -i -X PUT https://api.example.test/api/read/
curl -i -X DELETE https://api.example.test/api/read/
curl -i -X TRACE https://api.example.test/api/read/
~~~

With `limit_except GET` and `deny all`, requests outside GET/HEAD usually receive 403. To return 405, the router/backend or a dedicated policy return must emit the right status and `Allow` header.

### 8.3. Testing OPTIONS

~~~bash
curl -i -X OPTIONS https://api.example.test/api/items \
  -H "Origin: https://console.example.test" \
  -H "Access-Control-Request-Method: PATCH" \
  -H "Access-Control-Request-Headers: authorization,content-type"
~~~

Expected: OPTIONS reaches the proper handler; response carries CORS headers matching allowed origins, methods, and request headers. Afterward, send the actual PATCH to verify it also passes Nginx method policy and backend authorization.

### 8.4. Testing Method Overrides

~~~bash
curl -i -X POST https://api.example.test/api/items/42 \
  -H "X-HTTP-Method-Override: DELETE" \
  -H "Content-Type: application/json" \
  --data '{}'
~~~

If the application does not support method overrides, backend tests must confirm the header is not received or ignored. If supported, tests must prove the effective method is authenticated and permitted by policy.

### 8.5. Test Matrix

| Route | Method | Expected Outcome |
|---|---|---|
| `/assets/app.js` | GET | 200 if file exists |
| `/assets/app.js` | HEAD | Matching headers, no body |
| `/assets/app.js` | POST | 403 per read-only policy |
| `/api/read/items` | GET | Backend enforces read permissions |
| `/api/read/items` | DELETE | 403 per policy |
| `/api/write/items` | POST | Backend validates and creates |
| `/api/write/items` | PATCH | Allowed only if route supports it |
| `/api/write/items` | TRACE | 403 per policy |
| `/api/items` | OPTIONS | Preflight handled per CORS policy |
| `/auth/login` | GET | Blocked |
| `/auth/login` | POST | Backend handles login |
| `/api/items/42` | POST + method override DELETE | Must not silently bypass policy |

Use synthetic test data. For write/delete methods, inspect the database or backend audit log to confirm actual side effects rather than relying solely on HTTP status.

## 9. Common Mistakes When Restricting HTTP Methods

| Mistake | Consequence | Remedy |
|---|---|---|
| Configuring `limit_except` in one location while another overlaps the URL | Requests hit the location without the policy | Check location matching with `nginx -T` |
| Forgetting HEAD when allowing GET | Operators assume HEAD is blocked even though Nginx allows HEAD with GET | Check GET/HEAD semantics and test with `curl -I` |
| Blocking OPTIONS | CORS preflight gets 403 | Permit OPTIONS or handle preflight at Nginx |
| CORS allows PATCH while Nginx blocks PATCH | Preflight succeeds yet actual request fails | Synchronize CORS method list and allowlist |
| Treating 403 as if it were 405 | Clients do not know which methods the resource supports | Return 405 with `Allow` when semantically right |
| Using `error_page` to convert every 403 to 405 | Masks IP/authz errors as method errors | Preserve original cause and status |
| Allowing POST while backend processes method overrides | POST can become PUT/DELETE in middleware | Strip or control override headers |
| Allowing write methods without CSRF checks | Browser requests can trigger unintended actions | CSRF tokens and `Origin`/`Referer` checks at backend |
| Allowing DELETE without ownership checks | Users delete other users' resources | Enforce per-resource authorization |
| Protecting only Nginx while backend remains directly reachable | Clients bypass the gateway | Restrict backend network to trusted proxy traffic only |

### 9.1. Inspecting Configuration After Includes

~~~bash
sudo nginx -t
sudo nginx -T
~~~

`nginx -t` validates syntax and file references. `nginx -T` prints the loaded configuration after includes. When investigating method policies, inspect server blocks, locations, `limit_except`, `allow`/`deny`, `auth_request`, and rewrite rules that may affect the request.

After passing checks, reload Nginx using your environment's service manager. In containers, use the process/container reload mechanism instead of assuming systemd manages Nginx.

### 9.2. Observing Access Logs

Log methods and statuses to analyze policy enforcement:

~~~nginx
log_format method_audit
    'time=$time_iso8601 method=$request_method '
    'uri="$uri" status=$status '
    'host="$host" upstream_status="$upstream_status" '
    'request_time=$request_time';

access_log /var/log/nginx/method-audit.log method_audit;
~~~

Logs show which methods were rejected at Nginx and which reached upstreams. Never log `Authorization`, cookies, session IDs, or sensitive bodies. An empty `$upstream_status` can indicate the request never reached the backend, though error logs and the actual matched location must be cross-checked before concluding.

## 10. Deployment Checklist

Before enforcing method restrictions in production:

1. Have valid routes and methods been inventoried per the API contract?
2. Is GET genuinely read-only with no side effects?
3. Does HEAD return proper headers with no side effects?
4. Do write methods require authentication and per-resource authorization?
5. Are cookie sessions used? Has CSRF protection been verified?
6. Is OPTIONS handled by the backend or by Nginx?
7. Does CORS `Allow-Methods` match the actual method allowlist?
8. Do 405 responses include an `Allow` header accurate for the resource?
9. Are 403 access denials clearly distinguished from 405 unsupported methods?
10. Are there method override headers understood by the backend that Nginx fails to control?
11. Do exact, prefix, and regex locations enforce consistent policies?
12. Are TRACE, CONNECT, and WebDAV blocked when unused?
13. Can the backend be accessed directly bypassing Nginx?
14. Do integration tests verify status codes, headers, bodies, and side effects?
15. Do logs capture method/status/upstream for investigations without leaking credentials?

## 11. Practice and Self-Check Exercises

1. Explain the differences between GET, HEAD, POST, PUT, PATCH, and DELETE.
2. Distinguish safe methods from idempotent methods. Why is POST generally non-idempotent?
3. Write a location allowing only GET and HEAD using `limit_except`.
4. Why does Nginx's `limit_except GET` also allow HEAD?
5. Write a location permitting GET and POST while blocking other methods with `deny all`.
6. Why does `limit_except GET POST` typically return 403 rather than 405?
7. Distinguish 403, 405, and 501 with an API example.
8. Why does a 405 response require an `Allow` header?
9. Write a `map` marking methods outside GET, HEAD, POST, and OPTIONS.
10. An API has multiple overlapping locations. How do you determine which location enforces the method policy?
11. Why must OPTIONS be permitted when browsers send CORS preflights?
12. Does permitting OPTIONS imply PATCH is permitted? Explain.
13. Write a CORS preflight response permitting only one specific origin and a set of methods.
14. Why must `Access-Control-Allow-Origin: *` not be used when credentials are enabled?
15. Does CORS stop curl from calling an API? Why or why not?
16. A backend supports `X-HTTP-Method-Override`. What is the risk when Nginx allows only POST?
17. Write `proxy_set_header` directives to strip unused method override headers.
18. Why must GET never perform data-writing actions?
19. A user calls `DELETE /orders/42`. Which permissions must the backend check?
20. With cookie authentication, why does a method allowlist not replace CSRF tokens?
21. Design method policies for static assets, a read API, a write API, and a login endpoint.
22. Write a configuration restricting write methods on `/admin-api/` to an internal network.
23. Use curl to test GET, HEAD, POST, PUT, DELETE, and OPTIONS. Which headers/statuses should be recorded?
24. Why must side effects be verified in the database or audit log rather than checking HTTP responses alone?
25. An API returns 405 without `Allow`. Would you fix it in Nginx or the backend, and why?

Upon completing the lab, record the observed **route**, **original method**, **effective method after middleware**, **status**, **Allow/CORS headers**, **upstream status**, and **side effects**. Use synthetic test users and data; never save real tokens, cookies, or session IDs into reports. The goal is demonstrating that Nginx and the backend enforce one clear method contract together while access rights continue to be verified inside the application.
