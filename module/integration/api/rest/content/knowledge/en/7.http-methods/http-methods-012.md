# OPTIONS, Allow, and describing supported methods

## 1. The problem: how does a client know what it can do with a resource?

In a REST API, the URI identifies a **resource**, while the HTTP method expresses an **action under protocol semantics**. A client may read a document via **GET** and partially update it via **PATCH**, yet not be permitted to create or delete documents at the same URI. If a client wants to discover which methods a resource supports before sending a request, HTTP provides the **OPTIONS** method and the **Allow** response header field.

For example, resource **/api/documents/42** may permit **GET**, **HEAD**, **PATCH**, and **OPTIONS**, whereas **POST** is valid only on the **/api/documents** collection. If a client sends **DELETE /api/documents/42** and the resource disallows DELETE, the server can return **405 Method Not Allowed** with **Allow**.

In the **INTEGRATION_API_REST** module, this lesson connects resource/URI design with HTTP methods and status codes, clear data contracts, OpenAPI, authentication/authorization, caching, testing, and implementation in Java/Spring or equivalent technologies.

After this lesson, you should be able to:

1. Explain **OPTIONS**, request-target scopes, and safe/idempotent semantics.
2. Distinguish **Allow**, **405 Method Not Allowed**, and **501 Not Implemented**.
3. Distinguish ordinary method-discovery probes from browser **CORS preflight OPTIONS** requests.
4. Produce and verify correct OPTIONS/Allow responses for a multi-resource API.
5. Implement appropriate configuration in Spring MVC/Spring Security and test with curl/OpenAPI.

## 2. OPTIONS semantics under HTTP

**OPTIONS** requests that the server describe the communication options or capabilities associated with a **target resource**, or with the server in general when the request target is an asterisk. It is used to query supported capabilities; querying itself **does not mean the client performed a business state change**.

### Two request-target forms to distinguish

**Querying a specific resource:**

~~~http
OPTIONS /api/documents/42 HTTP/1.1
Host: api.example.test
Accept: */*

~~~

In this case, the question is: "What communication options does the server offer for **/api/documents/42**?"

**Querying the server in general:**

~~~http
OPTIONS * HTTP/1.1
Host: api.example.test

~~~

Request target **\*** does not refer to a document resource; it queries capabilities applying to the server as a whole. This is special HTTP syntax, **not** URI **/\*** or **/api/***. Do not use an OPTIONS * response as an exact method list for every resource.

### Safe and idempotent

Under HTTP semantics, **OPTIONS is a safe method**: the client's requested intent is retrieving information, not changing business state. Safe methods are also considered **idempotent** at the protocol semantics level: repeating the same OPTIONS request must not cause cumulative business resource changes.

The server may write access logs, metrics, or audits for each call; those internal incidental effects do not turn OPTIONS into a document create/delete command. An implementation that uses OPTIONS to trigger jobs, send emails, or record orders is **misusing the method**.

| Property | OPTIONS |
|---|---|
| Purpose | Discover communication capabilities of a resource/server |
| Safe | Yes |
| Idempotent | Yes by method semantics |
| Typical request body | None needed; body in OPTIONS has no universally standardized HTTP semantics |
| Common responses | **200 OK** or **204 No Content**, depending on whether descriptive content is returned |
| Must always return Allow? | Not mandatory for every successful OPTIONS response |
| Standard HTTP cacheability | OPTIONS responses are **not cacheable** under HTTP semantics |

Do not assume every server or reverse proxy supports OPTIONS on every path. OPTIONS is defined in HTTP, but **serving behavior** still depends on endpoint, proxy, CORS, and security-layer configuration.

## 3. What does the Allow header express?

**Allow** is a response header field listing the HTTP methods currently advertised as permitted for the **target resource**.

~~~http
HTTP/1.1 204 No Content
Allow: GET, HEAD, PATCH, OPTIONS

~~~

Meaning: for the corresponding target resource, the server advertises four methods—**GET**, **HEAD**, **PATCH**, and **OPTIONS**. Method names are comma-separated; order carries no priority meaning. Clients must not infer that supporting PATCH means accepting every **PATCH data format**.

### Important rules

| Rule | Explanation |
|---|---|
| **Allow depends on the resource** | **/api/documents** may allow POST, while **/api/documents/42** only has GET/PATCH |
| **Allow is point-in-time information** | The method set can change based on server state or configuration |
| **Allow may appear in successful OPTIONS** | Useful for capability discovery, though the standard does not require every OPTIONS to include it |
| **Allow is mandatory in 405** | Origin servers **MUST** generate Allow when responding with **405 Method Not Allowed** |
| **Allow does not replace authorization** | A listed method may still require authentication/permissions |
| **An empty list has meaning** | **Allow:** with an empty value can indicate no methods are currently allowed on the resource |

**Allow** describes **method capabilities of the resource**, not an unconditional license for the caller. For example, a server may support DELETE while the user only has GET permission; a DELETE request must still pass authentication and authorization. Security policy may intentionally limit disclosed information, yet must never rely on an advertised header as an access-control mechanism.

### HEAD and OPTIONS in the list

**HEAD** has the same semantics as GET except the response has **no message content**. Frameworks often support HEAD for GET routes; however, test actual behavior across server, proxies, and middleware before listing HEAD in Allow. Never assume OPTIONS is always enabled just because the server implements HTTP.

### Supporting PATCH: describing formats too

A resource accepting PATCH can additionally return **Accept-Patch** to list media types for patch documents, e.g.:

~~~http
HTTP/1.1 204 No Content
Allow: GET, HEAD, PATCH, OPTIONS
Accept-Patch: application/merge-patch+json

~~~

**Accept-Patch** does not replace Allow. It answers "which document types does PATCH accept?", whereas Allow answers "which HTTP methods are supported?" This field is helpful when building partial-update APIs, and merge-patch handling must still be documented in the API contract.

## 4. OPTIONS and response status codes

### Successful OPTIONS with or without content

**204 No Content** fits when the server only needs to return metadata in headers:

~~~http
OPTIONS /api/documents/42 HTTP/1.1
Host: api.example.test

HTTP/1.1 204 No Content
Allow: GET, HEAD, PATCH, OPTIONS
Accept-Patch: application/merge-patch+json

~~~

This request/response pair is placed together for readability. **204 must have no response body**, and the server must not send **Content-Length** in a 204 response.

**200 OK** can be used when the server supplies additional descriptive content in a format defined by the API:

~~~http
HTTP/1.1 200 OK
Allow: GET, HEAD, PATCH, OPTIONS
Content-Type: application/json

{
  "resource": "/api/documents/42",
  "methods": ["GET", "HEAD", "PATCH", "OPTIONS"],
  "documentation": "/api-docs"
}
~~~

The JSON above is an **illustrative API convention**, not a mandatory HTTP format for OPTIONS. If using a custom body, publish its schema so clients can parse it reliably.

### When a method is known but disallowed by the resource: 405

~~~http
DELETE /api/documents/42 HTTP/1.1
Host: api.example.test

HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PATCH, OPTIONS
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/method-not-allowed",
  "title": "Method Not Allowed",
  "status": 405,
  "detail": "This resource does not support DELETE."
}
~~~

**405** means the server **recognizes the method** but the target resource does not support it. The origin server must include **Allow** to advertise the current method set. The **Problem Details** body above is only an example; error formatting may vary by contract, provided status and headers remain consistent.

### Distinguishing 405, 501, 401, 403, and 404

| Scenario | Typically appropriate code | Meaning |
|---|---|---|
| DELETE is understood by the server, but unsupported on this URI | **405** | Method Not Allowed; includes Allow |
| Server does not recognize/cannot support that method for any resource | **501** | Not Implemented; distinct from 405 |
| Endpoint requires authentication and lacks valid credentials | **401** | Unauthorized under HTTP; typically includes matching auth challenge |
| Caller identified but forbidden to execute | **403** | Forbidden; no need to advertise methods to grant access |
| Resource missing, or server chooses not to disclose existence | **404** | Not Found |
| CORS preflight rejected by policy | May be **403** or a response lacking valid CORS grants | Browser will not send the desired cross-origin request |

Actual outcomes depend on **filter, routing, authentication, and proxy ordering**: for example, middleware may return 401/403 before the router determines 405. When designing an API, establish a consistent policy; do not treat every DELETE returning 403 or 404 as a method error.

## 5. Relationship between OPTIONS, resources, and the REST contract

An API with collection and item resources should have a tailored method set for each:

| Resource | Meaning | Example methods | Example rejected methods |
|---|---|---|---|
| **/api/documents** | List and create documents | GET, HEAD, POST, OPTIONS | DELETE whole collection if API forbids it |
| **/api/documents/{id}** | A specific document | GET, HEAD, PATCH, OPTIONS | POST to item URI if not designed |
| **/api/documents/{id}/versions** | Versions of a document | GET, HEAD, POST, OPTIONS | PUT when full-collection replacement is unsupported |
| **/api/jobs/{id}** | Status of a job | GET, HEAD, DELETE, OPTIONS (if cancellable) | PATCH if no partial update behavior exists |

The list above is a **hypothetical design**, not a mandatory REST prescription. An API may choose PUT to replace an entire resource, or forbid DELETE due to retention rules. Supported methods must stay consistent across **router, authorization, OpenAPI docs, and tests**.

### Discovery does not equal execution

A client may send OPTIONS to probe and then call PATCH. Yet between the two requests:

- User permissions may change.
- The resource may be locked, deleted, or change state.
- Feature flags or API versions may change.
- An API gateway may enforce tenant- or origin-specific policies.

Therefore, clients **must still handle errors on the actual operation**. OPTIONS does not reserve permissions for the next request, nor does it replace optimistic concurrency, **ETag/If-Match**, idempotency, or business-state checks.

## 6. CORS preflight: also OPTIONS, yet asking a different question

In web applications, you will often see browsers automatically sending **OPTIONS** before certain cross-origin requests. This is a **CORS preflight**, asking the server whether the origin, method, and headers of the upcoming request are allowed by the CORS policy.

For example, the frontend runs at **https://shop.example.test**, and the API at **https://api.example.test**. JavaScript is about to send a **PATCH** request with **Authorization** and **Content-Type: application/merge-patch+json**. The browser may send:

~~~http
OPTIONS /api/documents/42 HTTP/1.1
Host: api.example.test
Origin: https://shop.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization,content-type

~~~

A valid preflight response per application policy may be:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://shop.example.test
Access-Control-Allow-Methods: GET, HEAD, PATCH, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

~~~

This illustrates an **allowed origin**. Preflight responses are not required to include **Allow**, though an API may add Allow if it also wants to supply resource metadata.

### Distinguishing three easily confused headers

| Header | Where used | Question answered |
|---|---|---|
| **Allow** | Responses, especially **405**, and optionally successful OPTIONS | Which **HTTP methods** can this resource accept? |
| **Access-Control-Request-Method** | **OPTIONS preflight** request generated by browser | Which method does the browser intend to call after preflight? |
| **Access-Control-Allow-Methods** | **CORS preflight** response | Which methods does the CORS policy permit for that origin/request? |

**Allow and Access-Control-Allow-Methods are not synonymous.** A route may support DELETE at the HTTP level while CORS policy only permits the web frontend to use GET/PATCH; server-to-server apps can still call DELETE if authorized. Conversely, if CORS advertises DELETE while the route does not implement DELETE, preflight may succeed and the actual DELETE request still receives 405.

### Other CORS fields to understand

- **Origin:** origin of the webpage sending the request, consisting of scheme, host, and port.
- **Access-Control-Request-Headers:** names of non-safelisted headers the browser wants to send in the real request.
- **Access-Control-Allow-Origin:** origin allowed to read the response, not an authenticated user list.
- **Access-Control-Allow-Headers:** header names accepted under CORS.
- **Access-Control-Allow-Credentials:** allows browsers to send/expose responses with credentials per CORS rules; must be configured carefully with security impact understood.
- **Access-Control-Max-Age:** duration browsers may store the preflight outcome in the **CORS-preflight cache**, subject to browser-enforced caps.
- **Vary:** important when responses vary by Origin or preflight headers, preventing caches/proxies from reusing the wrong policy.

**Caching note:** HTTP defines OPTIONS responses as not cacheable by regular HTTP caches. Browsers using **Access-Control-Max-Age** to cache preflight decisions is a **separate CORS mechanism** that does not contradict that HTTP rule.

### Preflight does not occur for every cross-origin request

A cross-origin **GET** using only qualifying simple headers may require no preflight. Even then, the actual GET response must satisfy CORS rules for JavaScript to read it. Requests using methods or headers outside the automatically permitted set, such as PATCH or Authorization in the example, typically trigger preflight.

Browsers actively enforce CORS; tools like **curl/Postman** do not block data access for missing CORS headers. Therefore, succeeding in curl **does not prove** a browser frontend will pass CORS.

### Security: CORS is not authorization

CORS is a browser policy controlling whether JavaScript from an origin can access cross-origin responses. It **does not replace** authentication, authorization, CSRF protection, validation, or rate limiting. The actual request must still authenticate tokens/sessions and check resource permissions.

For credentialed requests, **never** return **Access-Control-Allow-Origin: \*** alongside **Access-Control-Allow-Credentials: true**; browsers reject that combination. When using a dynamic origin allowlist, validate origins strictly against the allowlist and return the exact permitted origin rather than echoing arbitrarily.

By convention, browser-sent CORS preflights **do not carry regular credentials**; the security layer must allow valid preflight checks before requiring authentication on the real request. Edge cases with client certificates or browser implementations may exist, but preflight flows should never depend on a user's Authorization token.

## 7. A real request sequence: OPTIONS first, PATCH next

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant G as API Gateway / CORS layer
    participant A as REST API
    B->>G: OPTIONS /api/documents/42 (Origin, ACR-Method: PATCH)
    G-->>B: 204 + Access-Control-Allow-*
    Note over B: Check origin, method, and headers
    B->>G: PATCH /api/documents/42 + Authorization
    G->>A: PATCH after routing, authentication, and authorization
    A->>A: Validate schema, permissions, and data version
    A-->>G: 200/204 or matching business/HTTP error
    G-->>B: Response and appropriate CORS headers
~~~

Preflight only determines whether the browser may **send the actual request under CORS policy**. The subsequent PATCH request can still return **401**, **403**, **404**, **409**, **412**, **415**, or **422** depending on circumstances. A successful CORS response does not mean the data update will succeed.

If preflight fails, the browser reports a CORS error and **never sends the actual PATCH**. The server will have no PATCH log, only OPTIONS. This often causes developers to mistakenly think the PATCH controller "was not called."

## 8. Implementation with Java and Spring MVC

### 8.1. Declaring routes matching HTTP semantics

Spring MVC uses mapping annotations to bind methods to resources. The example below illustrates a GET route for an item; returned data is hypothetical:

~~~java
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/items")
public class ItemController {
    @GetMapping("/{id}")
    public Map<String, Object> getItem(@PathVariable String id) {
        return Map.of("id", id, "name", "Example");
    }
}
~~~

In common Spring MVC setups, the framework can **handle HEAD/OPTIONS automatically** for declared routes and generate **Allow** from mappings. Requests using another method on the same route typically resolve to **405**. Exact response behavior must be verified against your **Spring version, Spring Security, filters, and reverse proxies**; never assume every OPTIONS returns 204 or every response carries the same Allow.

When customizing OPTIONS intentionally (e.g., providing custom metadata or Accept-Patch), you can configure a dedicated handler. If doing so, **never hard-code Allow values that drift out of sync with actual mappings**.

### 8.2. Example custom OPTIONS handler

In a controller where GET and PATCH routes are genuinely implemented in the service layer, you can add a handler like:

~~~java
import org.springframework.http.HttpMethod;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestMethod;

// Place in the corresponding controller; advertise only implemented methods.
@RequestMapping(path = "/{id}", method = RequestMethod.OPTIONS)
public ResponseEntity<Void> optionsItem() {
    return ResponseEntity.noContent()
            .allow(HttpMethod.GET, HttpMethod.HEAD,
                   HttpMethod.PATCH, HttpMethod.OPTIONS)
            .build();
}
~~~

This is an **illustrative snippet**, not a standalone runnable controller; it assumes GET/PATCH routes exist on the same resource. If the application only supports GET, update Allow to match reality. In Spring MVC, framework/filter CORS preflight handling may **intercept or respond before a custom controller OPTIONS handler is invoked**, so CORS config must be tested separately.

### 8.3. CORS configuration with an explicit allowlist

Example configuration for a frontend permitted to access the API from a specific origin:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
public class ApiCorsConfiguration {
    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(
                List.of("https://shop.example.test"));
        cors.setAllowedMethods(
                List.of("GET", "HEAD", "PATCH", "OPTIONS"));
        cors.setAllowedHeaders(
                List.of("Authorization", "Content-Type"));
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

In applications using Spring Security, **enable CORS integration in the security filter chain** (e.g., via version-appropriate **http.cors(...)** config) so preflights are processed before real-request authentication. Never add CORS config only at the controller and assume preflights will pass every security filter.

The example disables **allowCredentials** because this scenario does not specify cookies/sessions. If an application uses credentials/cookies, design origin policy, CSRF, and SameSite explicitly, and test them. Do not set **allowedOrigins = ["*"]** out of habit for APIs handling sensitive data.

### 8.4. Failure scenarios in Spring

| Observation | Possible cause | Check |
|---|---|---|
| OPTIONS returns **401/403** | Security filter enforces authentication before CORS | Filter order, CORS integration, preflight policy |
| OPTIONS returns **404** | Proxy does not forward, route/mapping mismatch | URL, context path, gateway, and Spring mappings |
| OPTIONS returns **405** | Route/handler or filter does not support OPTIONS | Allow, mappings, and framework logs |
| OPTIONS returns **200/204** but browser still reports CORS error | **Access-Control-Allow-*** headers mismatch origin/method/header | Inspect exact preflight in DevTools |
| OPTIONS succeeds but PATCH returns 403 | Real request authorization denied | Role/scope/resource ownership, token |
| Allow differs from API docs | Route changed, reverse proxy, or hard-coded handler | Contract tests in real deployment environment |

With Spring, automatic **HEAD** or **OPTIONS** handling can produce statuses or headers different from expectations. Verify **actual behavior** rather than writing tests against a single assumed status.

## 9. Testing with curl and HTTP clients

The commands below use **api.example.test** as a placeholder domain; substitute your test environment's host.

### 9.1. Direct OPTIONS on a resource

~~~bash
curl -i -X OPTIONS https://api.example.test/api/items/42
~~~

Verify status (may be 200 or 204), Allow header if advertised by the API, and **no business side effects**. If the API protects routes at a gateway, a different status may occur; document that behavior as part of the contract.

### 9.2. Simulating CORS preflight

~~~bash
curl -i -X OPTIONS \
  -H 'Origin: https://shop.example.test' \
  -H 'Access-Control-Request-Method: PATCH' \
  -H 'Access-Control-Request-Headers: authorization,content-type' \
  https://api.example.test/api/items/42
~~~

Verify **Access-Control-Allow-Origin**, **Access-Control-Allow-Methods**, and **Access-Control-Allow-Headers** match the requested origin, method, and headers. Re-run with an untrusted origin to ensure the server **does not grant CORS outside the allowlist**.

### 9.3. Recognized method disallowed on route

~~~bash
curl -i -X DELETE https://api.example.test/api/items/42
~~~

If the server recognizes DELETE, the resource does not support it, and no security layer rejects earlier, expect **405** with an **Allow** header reflecting the actual route. Never run DELETE against URLs that could delete real data; use a **test environment** and a route confirmed to disallow DELETE.

### 9.4. Does HEAD have a body?

~~~bash
curl -I https://api.example.test/api/items/42
~~~

Verify the response **has no body** and has appropriate metadata; headers may differ from GET on fields computable only while generating content. If Allow lists HEAD, tests must prove HEAD actually works.

### 9.5. OPTIONS * on an HTTP/1.1 connection

~~~bash
curl --http1.1 -i -X OPTIONS --request-target '*' \
  https://api.example.test/
~~~

Some proxies, load balancers, or servers do not support this request or do not forward it as expected; use it when you genuinely need to inspect server-wide capabilities. Never treat its response as the endpoint/operation list of a REST API.

### Minimum test matrix

| Test | What to prove |
|---|---|
| OPTIONS on valid resource | Status/Allow/metadata accurate, resource unaltered |
| OPTIONS on different URI | Allow matches exact URI, not copied from collection to item |
| DELETE/POST on wrong target | 405 with Allow when router determines method is disallowed |
| Unrecognized method by server | 501 when server truly lacks support for that method |
| Preflight with valid origin | CORS responds with matching origin, method, request headers |
| Preflight with disallowed origin | No CORS permission granted to origin outside allowlist |
| Preflight for unaccepted method | Browser cannot proceed with request under CORS |
| Valid preflight but real request lacks permission | Real request gets 401/403 per policy |
| HEAD on GET resource | No body sent, appropriate metadata |
| Behind proxy/gateway | Headers/statuses not altered against contract by gateway |

**Testing warning:** status 200/204 from curl only shows the server answered OPTIONS; it does not mean a browser will accept the preflight. Inspect actual headers and test a request from a browser if the feature depends on CORS.

## 10. Expressing the contract in OpenAPI

OpenAPI describes operations by method and URI. A resource may declare GET/PATCH, while OPTIONS responses are supplied automatically by a gateway or framework. The contract must clarify **supported business operations**; if explicitly providing OPTIONS metadata, you can also document an **options** operation.

Abbreviated OpenAPI 3 style example:

~~~yaml
openapi: 3.1.0
info:
  title: Document API
  version: 1.0.0
paths:
  /api/documents/{id}:
    parameters:
      - name: id
        in: path
        required: true
        schema:
          type: string
    get:
      summary: Read a document
      responses:
        '200':
          description: Read succeeded
        '404':
          description: Not found
    patch:
      summary: Partially update a document
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
      responses:
        '204':
          description: Updated successfully, no body
        '412':
          description: If-Match precondition failed
    options:
      summary: Discover supported methods
      responses:
        '204':
          description: No content, returns metadata in headers
          headers:
            Allow:
              description: HTTP methods advertised for the resource
              schema:
                type: string
                example: GET, HEAD, PATCH, OPTIONS
~~~

This YAML example describes an API that **actually implements OPTIONS and advertises Allow**. If OPTIONS is handled purely internally at the CORS/framework layer and is not a publicly supported operation, adding `options` under every path is not required. Conversely, documenting GET/PATCH when the router only implements GET misleads clients; **OpenAPI and actual behavior must be cross-checked with contract tests**.

**OpenAPI does not replace a CORS policy.** Operation documentation does not decide whether a browser may send cross-origin requests. CORS still depends on origins, request methods, headers, and credentials, and must be configured/tested at the live request-serving layer.

## 11. Common errors and how to fix them

| Anti-pattern | Impact | Fix |
|---|---|---|
| Using OPTIONS to create/delete resources | Violates safe semantics, unexpected side effects | Move business actions to appropriate POST/PUT/PATCH/DELETE |
| Omitting Allow header in 405 responses | Clients lose supported-method info, violates HTTP rules | Let router emit Allow and write contract tests |
| Using Allow instead of Access-Control-Allow-Methods | Browser still rejects preflight | Return standard CORS headers on preflight responses |
| Thinking successful preflight grants user authorization | Risk of skipping authorization checks | Authenticate and authorize on the actual request |
| Enabling Access-Control-Allow-Origin: * with credentials | Rejected by browsers; can lead to flawed policy | Use an explicit origin allowlist and configure credentials properly |
| Blocking all OPTIONS with authentication | Cross-origin frontend cannot send main requests | Integrate CORS before auth; enforce auth on real requests |
| Hard-coding Allow and forgetting to update when routes change | 405 or OPTIONS advertises stale behavior | Generate from routing or sync with contract tests |
| OPTIONS 204 with response body/Content-Length | Violates 204 response rules | Omit body and Content-Length |
| Assuming HTTP OPTIONS is cached by CDNs like GET | Misunderstands cache validity and state | Distinguish HTTP cache from CORS preflight cache |
| Testing only with curl and assuming browsers work | Curl does not enforce CORS like browsers | Test in browser DevTools and inspect preflight |
| Assuming OPTIONS * describes every URI | Wrong request-target scope | Query OPTIONS on specific resources |
| Advertising PATCH without defining valid media types | Clients hit 415 or update incorrectly | Document Content-Type, schema; consider Accept-Patch |

## 12. Case study exercise: report management API

A report management system defines:

- **/api/reports**: GET to list, POST to create a report-generation request.
- **/api/reports/{id}**: GET to inspect status, DELETE to cancel if the job has not finished.
- **/api/reports/{id}/download**: GET to download the generated report.
- All resources permit OPTIONS, and the framework supports HEAD for GET.
- An authorized frontend runs at **https://portal.example.test**. Frontend CORS permits GET/POST/DELETE per corresponding route and required request headers; actual requests still require authorization.

### Tasks

1. Build the expected **Allow** table for each URI. Explain why **POST /api/reports/{id}** is invalid under this design.
2. Write the **405** response for **PUT /api/reports/123**, with Allow and optional problem details.
3. Write the **OPTIONS preflight** request when the frontend wants to send **DELETE /api/reports/123** with an Authorization header.
4. Answer: If preflight for DELETE succeeds yet the user account lacks cancellation permission, what must the actual DELETE request do?
5. If a gateway blocks OPTIONS before Spring Security handles CORS, what symptom does the user see? List concrete inspection steps.
6. Explain why caching preflight outcomes in the browser differs from HTTP caching of OPTIONS responses.

### Suggested answers

**Allow table under the assumed model:**

| Target | Expected Allow |
|---|---|
| **/api/reports** | GET, HEAD, POST, OPTIONS |
| **/api/reports/123** | GET, HEAD, DELETE, OPTIONS |
| **/api/reports/123/download** | GET, HEAD, OPTIONS |

**PUT /api/reports/123** must return **405** when the router recognizes PUT and the item resource disallows it; matching Allow is **GET, HEAD, DELETE, OPTIONS**. **POST /api/reports/{id}** violates the contract because report creation is designed under collection **POST /api/reports**.

**DELETE preflight** looks like:

~~~http
OPTIONS /api/reports/123 HTTP/1.1
Host: api.example.test
Origin: https://portal.example.test
Access-Control-Request-Method: DELETE
Access-Control-Request-Headers: authorization

~~~

If origin/method/header are accepted by CORS policy, the server may return:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://portal.example.test
Access-Control-Allow-Methods: GET, HEAD, DELETE, OPTIONS
Access-Control-Allow-Headers: Authorization
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

~~~

The **actual** DELETE request must still validate identity and permissions on report 123; it can return **403** when the caller lacks permission. If the job already completed and cannot be cancelled due to business state, the API must return a contract-appropriate error code such as **409 Conflict** with a clear message; do not use 405 for state conflicts when DELETE remains a supported endpoint method.

If a gateway blocks OPTIONS, the browser reports a **preflight/CORS error**, and the DELETE controller never receives the request. Inspect the Network tab, OPTIONS response headers/status, and route/filter configs across browser, gateway, and API.

**Access-Control-Max-Age** lets browsers remember preflight decisions under the CORS mechanism. It does not turn an OPTIONS response into a GET response that HTTP caches may store and reuse arbitrarily.

## 13. Pre-production checklist

- [ ] Every URI has a clearly designed method list reflecting the resource and business behavior.
- [ ] OPTIONS creates no side effects; resource-target OPTIONS is distinguished from **OPTIONS ***.
- [ ] Routes returning **405 include valid Allow**; 405 is distinguished from 501, 401, 403, and 404.
- [ ] **Allow** lists match actual routes, including HEAD/OPTIONS only if genuinely supported.
- [ ] If PATCH is advertised, media types, contracts, and update preconditions are documented.
- [ ] CORS policy has explicit origin, method, and header allowlists; Allow is not confused with Access-Control-Allow-Methods.
- [ ] Preflights are not wrongly blocked by security filters/proxies; real requests still undergo full authentication/authorization.
- [ ] Credentials, CSRF, and CORS settings align with the actual login mechanism.
- [ ] API sends no body/Content-Length in 204; 200 with a body has a valid schema/media type.
- [ ] OpenAPI, routes, gateway, and contract tests align; OPTIONS, 405, HEAD, and preflights are tested.
- [ ] Tested with both browsers and HTTP clients; CORS cache is verified separately from HTTP caching.
- [ ] Logs/metrics carry request IDs to distinguish failures at gateway, CORS filter, router, and authorization.

**Key takeaway:** **OPTIONS** queries communication capabilities; **Allow** describes currently supported methods for a resource and is mandatory in **405** responses; and **Access-Control-Allow-Methods** belongs to browser **CORS preflight** policy. These three concepts relate to one another yet answer different questions. Sound REST API design requires aligning **HTTP semantics, resource contracts, security, and actual framework/gateway behavior**.

### Authoritative references

- **RFC 9110 — HTTP Semantics:** sections on OPTIONS, Allow, 405 Method Not Allowed, and 501 Not Implemented.
- **RFC 5789 — PATCH Method for HTTP:** PATCH method and Accept-Patch header.
- **WHATWG Fetch Standard:** CORS-preflight algorithm, Access-Control-* headers, and CORS-preflight cache.
- **OpenAPI Specification 3.1:** describing paths, operations, responses, and response headers.
