# HTTP Method Policy

## 1. Method policies must tie to resources and actions

An HTTP method expresses the type of action a client requests against a resource. A system should neither accept every method simply because a request carries a valid token, nor ban a method platform-wide without examining features that genuinely need it.

**HTTP method policy** is the policy defining which methods are supported for each resource or operation, who is permitted to use them, and which business conditions must hold. The policy also needs to control how methods are interpreted across proxies, filters, and routers so two layers do not apply conflicting decisions.

Insufficiently clear requirement:

> Allow only GET and POST so the API is safe.

This sentence does not prove GET does not modify data, POST checks permissions, or a valid API using PATCH is supported. A more concrete phrasing:

> Every route of the reporting API must have an approved set of methods. Requests may invoke handlers only when the effective method matches the route and the principal has permission for the corresponding action. Out-of-contract methods must not be converted into other operations or create business side effects.

Allowlist policies and permission checks by method, resource, and action are discussed in the [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html#restrict-http-methods). In security requirements design, that principle must be turned into an implementable and verifiable matrix.

## 2. Distinguishing three questions often merged into one

A request must pass through distinct decisions:

| Question | Example | Required outcome |
| --- | --- | --- |
| Does the server recognize and implement this method? | An unsupported method token | Handle per protocol capabilities, never fall into a default handler |
| Does this resource support that method? | PUT to a resource with only GET and PATCH | Reject per the resource's method contract |
| Does the caller have permission to perform the action? | Viewer sends PATCH to a PATCH-supporting route | Reject per authorization policy |

A supported method does not mean everyone has permission to use it. Conversely, a person having permission to edit data does not make PUT a supported method if the API publishes only PATCH for that operation.

For example, route `/v1/reports/{reportId}` may support GET, HEAD, PATCH, and DELETE. A viewer only has read permission; an editor can edit draft reports in assigned projects; delete permission may belong to another group. A resource's method set and a principal's action set are two separate pieces of data.

This distinction helps design accurate error codes, audits, and tests for root causes. Never use `405 Method Not Allowed` as a catch-all code whenever users lack permission.

## 3. Safe and idempotent do not mean "needs no protection"

### 3.1. Two properties with distinct meanings

**Safe** describes basic read-only semantics: the client requests no business state change. **Idempotent** describes the intended effect of multiple identical requests equaling one request.

| Common method | Safe per registered semantics | Idempotent per registered semantics |
| --- | --- | --- |
| GET | Yes | Yes |
| HEAD | Yes | Yes |
| OPTIONS | Yes | Yes |
| POST | No | No |
| PUT | No | Yes |
| DELETE | No | Yes |
| PATCH | No | No |
| TRACE | Yes | Yes |
| CONNECT | No | No |

Registered properties can be looked up in the [IANA HTTP Method Registry](https://www.iana.org/assignments/http-methods). "Safe" does not mean risk-free: a GET can still expose data or consume heavy resources. TRACE having safe semantics also does not mean the application needs to expose it.

Operational side effects like writing access logs do not turn GET into a business update action. What must be prevented is using a read-only method to perform something where the user is requesting a state change, such as approving, deleting, or transferring funds.

### 3.2. Do not hide write operations inside GET

Designs to avoid:

```http
GET /v1/reports/report-A?action=approve
GET /v1/reports/report-A/delete
```

A crawler, preview tool, or prefetch mechanism can access links. If GET modifies state, the system has placed dangerous actions on a path intended for automatic reading.

Requirements should state:

> GET and HEAD must not request or execute business state transitions of reports. Query parameters or route names must not turn them into approval or deletion paths.

This is an invariant that must be checked in business logic, not just by annotation names. A method annotated `@GetMapping` can still contain improper update logic.

### 3.3. Idempotent does not require identical responses

The first DELETE may delete a resource; subsequent calls may return a result indicating the resource is gone. What matters is that the intended effect of repetition does not continue deleting additional objects. Do not force identical status codes, bodies, or timestamps across every call to prove idempotency.

Conversely, do not assume any implementation satisfies semantics just because the method is named DELETE or PUT. If repeated DELETE creates an extra out-of-contract charge, business logic and duplicate-effect prevention must be reviewed.

A POST operation can be designed for deduplication via an idempotency key. That is an application contract needing specification on key scope, contents, duration, and concurrency; it is not an inherent guarantee of POST.

## 4. Building a method matrix by business logic

### 4.1. Illustrative scenario

Suppose the platform has reports per tenant and project. Users have read, create, edit-draft, delete-draft, or approve permissions within granted scopes. The following matrix is the example's design choice, not a mandatory standard for every API.

| Route | Supported methods | Action | Key business conditions |
| --- | --- | --- | --- |
| `/v1/reports` | GET, HEAD | Read permitted list and metadata | Only data within allowed tenant/project scope |
| `/v1/reports` | POST | Create draft report | Has create permission; tenant and owner set by server |
| `/v1/reports/{reportId}` | GET, HEAD | Read report or metadata | Has read permission on exact object |
| `/v1/reports/{reportId}` | PATCH | Edit permitted fields | Has edit permission; report still draft |
| `/v1/reports/{reportId}` | DELETE | Delete draft report | Has delete permission; matching tenant and state |
| `/v1/reports/{reportId}/approvals` | POST | Submit approval decision | Has approver permission; no self-approval if business forbids |
| Routes needing preflight | OPTIONS per CORS profile | Describe communication policy | Performs no business logic or object authorization |

PUT is absent from the matrix because the example feature does not support replacing the full report representation. There is no need to expose PUT merely because the framework recognizes it. If a valid requirement emerges later, adding PUT must update contracts, permissions, validation, and acceptance cases.

Paths with `{reportId}` do not generate permissions automatically. Unpredictable identifiers also do not replace tenant and project relationship checks. Method policy determines only one part of the authorization decision.

### 4.2. Separate sensitive actions from normal field updates

If PATCH allows editing `title` and `description`, do not let clients also send:

```json
{
  "title": "Edited report",
  "approvalStatus": "APPROVED"
}
```

and update status without passing through approval policy. Method names do not block mass assignment or workflow bypasses.

Requirements must link methods to permitted field sets and state transitions. In the example, PATCH edits only draft fields; POST to `/approvals` goes through approver permissions and approval conditions. The server must still enforce corresponding policies at the business layer.

### 4.3. Do not use a global allowlist instead of a route matrix

A gateway may allow a set of methods needed service-wide, yet the backend must still restrict per resource. The gateway allowing DELETE to serve one route does not mean DELETE is accepted at every URL.

Similarly, blocking all DELETE at the edge can break an approved feature without improving security if an equivalent uncontrolled POST delete remains. Actual actions must be evaluated, not merely counts of opened methods.

## 5. Translating the matrix into concrete requirements

| ID | Illustrative requirement | Expected acceptance evidence |
| --- | --- | --- |
| METHOD-01 | Every route has an approved method set and owner | Reconcile contracts, mappings, and inventory |
| METHOD-02 | Out-of-set methods do not invoke corresponding business handlers | Send other methods and verify states, jobs, notifications |
| METHOD-03 | GET/HEAD perform no business state transitions | Read, preview, action-selecting query, and data comparison cases |
| METHOD-04 | Permissions are checked against effective method and actual action | Viewer calls write method; test differences across layers |
| METHOD-05 | HEAD protects metadata per resource read permissions | Unauthorized principal cannot infer sensitive metadata |
| METHOD-06 | OPTIONS/CORS opens no permissions for subsequent business requests | Valid preflight followed by actual unauthorized request |
| METHOD-07 | Method override is handled solely per published policy | Headers, form fields, and filter ordering |
| METHOD-08 | Gateway, server, and router do not interpret methods into inconsistent actions | Test via public and permitted internal paths |
| METHOD-09 | Rejections use responses, metadata, and audits matching root cause | Check 405, Allow, permission errors, and telemetry |
| METHOD-10 | Changes to supported methods require requirement review and updated verification | Adding an operation in a controlled test environment |

A requirement can be written concisely:

> For `/v1/reports/{reportId}`, only GET, HEAD, PATCH, DELETE, and OPTIONS per the approved profile are supported. Remaining methods must not route to read or write handlers as a fallback. Permitting a method does not replace authentication, object permissions, field permissions, and business state checks.

The OPTIONS portion must reference specific CORS and discovery policies. Do not turn a note saying "allow OPTIONS" into all OPTIONS requests having permission to call business handlers.

## 6. `HEAD` must preserve read-path controls

HEAD requests metadata corresponding to GET without transmitting response content. A framework may support HEAD via GET mappings; the design team needs to account for that behavior when building matrices and tests.

If security rules match only GET while HEAD falls into a more permissive branch, metadata can leak. Headers can contain sizes, ETags, modification times, or other info allowing inference of resource existence and state.

Illustrative requirement:

> HEAD on reports must apply identity conditions and object read permissions matching GET. Responses must have no body; metadata returned to unauthorized principals must not disclose info beyond existence-disclosure policy.

Every header does not need to match GET byte-for-byte in every scenario, as generating metadata may carry costs and semantics permit certain differences. What needs verification is the product's contract and data permissions, not mechanical string comparisons of responses.

Another consideration is resource efficiency. If HEAD still executes all heavy queries or builds a huge report only to discard the body, it may pass response-content checks yet violate operational budgets. Link to query and resource limits if this poses significant risk.

## 7. `OPTIONS`, `Allow`, and CORS are three related but distinct matters

### 7.1. `Allow` does not grant business permissions

Example response for PUT on a known resource that does not support PUT:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PATCH, DELETE, OPTIONS
Content-Type: application/json

{"code":"METHOD_NOT_ALLOWED"}
```

The `Allow` set illustrates resource capabilities under active state and contract; it does not say the current caller has permission to delete. Do not treat this header as a permission list for clients to self-enforce instead of the server.

Using 405 when a method is recognized yet disallowed for the resource, alongside emitting `Allow` in origin 405 responses, is defined in [RFC 9110, section 15.5.6](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.6).

If a path is unrecognized or the system has a non-disclosure policy for existence, define processing order and suitable responses. Do not force every invalid-method request to return the same code while ignoring semantics, permissions, and disclosure policies.

### 7.2. Preflight is not an action-executing request

Browsers may send:

```http
OPTIONS /v1/reports/report-A
Origin: https://portal.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type
```

This queries CORS policy for an intended request. It must not modify reports or become evidence that the principal is authorized to PATCH `report-A`.

Preflights do not carry user credentials the way credentialed business requests do; design should not force preflights to prove object permissions with tokens browsers have not sent at that step. Actual requests must still be authenticated and authorized. Related mechanics are described in [WHATWG Fetch, CORS protocol and credentials](https://fetch.spec.whatwg.org/#cors-protocol-and-credentials).

A profile may let preflights with matching origin, method, and headers pass through the CORS handling layer prior to application authentication checks. This does not mean opening anonymous access for all actions on the route.

### 7.3. `Access-Control-Allow-Methods` does not replace server method policy

Preflight responses may declare:

```http
Access-Control-Allow-Origin: https://portal.example.test
Access-Control-Allow-Methods: GET, HEAD, PATCH, DELETE
```

These values participate in browser decisions. A non-browser client can still send any method; the backend must reject per the matrix and current permissions.

CORS also has a preflight cache window. Therefore, permission or method changes must not rely solely on browsers re-querying immediately. Business requests must always encounter active server policy, even when preflight was cached.

## 8. Method override must have an explicit policy

### 8.1. Wire method and effective method can differ

Some applications support simulating methods for HTML forms or legacy clients:

```http
POST /v1/reports/report-A
X-HTTP-Method-Override: DELETE
```

or a form with field `_method=DELETE`. If a gateway inspects POST while a downstream filter converts it to DELETE, security decisions may no longer match the executed action.

Testing method override possibilities is noted in [OWASP Web Security Testing Guide: Test HTTP Methods](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/02-Configuration_and_Deployment_Management_Testing/06-Test_HTTP_Methods/). Not every framework natively supports every header name; mechanisms actually enabled must be inventoried.

### 8.2. Two valid design choices

**Do not support override:** API profiles can require clients to send real methods while disabling unnecessary override mechanisms. Override inputs can be rejected or ignored per contract, yet it must be proven they do not alter actions in another layer.

**Support bounded override:** accepted override sources, permitted original methods, target method set, applicable routes, and processing order must be stated. Identity, CSRF, permissions, rate limits, and audits must rely on one unified understanding of the effective action.

Do not allow two conflicting override headers to be picked differently by layers. Nor let a header say DELETE while a form parameter says PATCH with each component grabbing whichever value is convenient.

In Spring Framework, `HiddenHttpMethodFilter` is a concrete example: it reads the method parameter from POST and replaces the value provided by the request wrapper via `getMethod()`. See [HiddenHttpMethodFilter Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/HiddenHttpMethodFilter.html). This does not prove the filter is enabled in any given project.

### 8.3. Audits must reflect the decided action

If override exists, both original method and effective method along with the recognized route can be logged. Thus, a POST resulting in DELETE is not logged as a normal creation action.

Do not log full bodies or credentials just to trace overrides. Telemetry fields need size limits and appropriate normalization; client-sent data must not corrupt log structures.

## 9. Coordinating gateway, router, and authorization layers

### 9.1. One request needs one consistent interpretation

```text
HTTP server / gateway
  -> check syntax and edge policy
  -> apply approved override rules, if any
  -> determine effective method and route
  -> check identity, action permission, and object permission
  -> validate fields / business state
  -> handler and commit
```

This is a conceptual model, not forcing every stack to share identical filter ordering. What matters is that permission-deciding controls do not see a different method than the one finally executed by the router.

Method tokens are case-sensitive in HTTP. Do not silently convert `delete` to `DELETE` at one layer while another treats it as a different method. For unsupported variants or syntax, apply consistent handling policy without falling into a default allow branch.

Path matching is also related: gateway and backend must agree on protected routes. Aliases, prefixes, admin paths, and old versions must be identified in the inventory. An allowlist accurate for one path does not prove other paths to the same handler are covered.

### 9.2. Do not treat read-only methods as "publicly allowed" signals

Rules like "all GETs permitAll" can expose private report data. Rules like "all POSTs only require login" can open approval functions to viewers. Each rule must rely on both route and action, then check objects where sufficient data exists.

A generic `write` permission also does not capture full business logic. Create, edit, delete, approve, and export carry distinct risks; separate permissions or additional conditions may be required.

### 9.3. Do not expose infrastructure methods when business needs none

For a typical reporting app, profiles can block TRACE, CONNECT, or WebDAV method groups from reaching application handlers. If a component genuinely provides proxy tunneling or WebDAV, it requires dedicated scope, owners, and controls.

Do not conclude these methods are always dangerous in every product. The accurate requirement is enabling only per approved functionality, controlling data reflection, tunneling, or corresponding resource operations, and verifying actual execution paths.

For TRACE, do not rely on old browser scenarios to claim all current environments allow stealing cookies via the same technique. Lacking diagnostic need and information-reflection risks already justify restricting it in suitable profiles.

## 10. Java example: explicit mappings and per-method permissions

### 10.1. Mappings must state supported methods

Example illustrative controller:

```java
@RestController
@RequestMapping("/v1/reports")
class ReportController {
    private final ReportService reports;

    ReportController(ReportService reports) {
        this.reports = reports;
    }

    @GetMapping("/{reportId}")
    ReportView read(@PathVariable String reportId) {
        return reports.readAllowedReport(reportId);
    }

    @PatchMapping("/{reportId}")
    ReportView edit(@PathVariable String reportId,
                    @RequestBody EditReportRequest request) {
        return reports.editAllowedDraft(reportId, request);
    }

    @DeleteMapping("/{reportId}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void delete(@PathVariable String reportId) {
        reports.deleteAllowedDraft(reportId);
    }
}
```

These types and services illustrate responsibilities, not a complete application. `ReportService` must verify identity, tenant, object permissions, and state; naming a method `Allowed` does not perform those checks itself.

In Spring MVC, method-specific mappings help narrow entry points. `@RequestMapping` without method restrictions by default may match more methods than intended. Frameworks also have HEAD/OPTIONS support behaviors that must be accounted for. See [Spring Framework: Mapping Requests](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html).

### 10.2. HTTP rules combining method and path

An illustrative Spring Security excerpt for read and edit routes:

```java
http.authorizeHttpRequests(authorize -> authorize
        .requestMatchers(HttpMethod.GET, "/v1/reports/*")
            .hasAuthority("report:read")
        .requestMatchers(HttpMethod.HEAD, "/v1/reports/*")
            .hasAuthority("report:read")
        .requestMatchers(HttpMethod.PATCH, "/v1/reports/*")
            .hasAuthority("report:edit")
        .requestMatchers(HttpMethod.DELETE, "/v1/reports/*")
            .hasAuthority("report:delete")
        .anyRequest().denyAll());
```

This is merely an excerpt illustrating one route set, not platform-wide configuration. It does not declare login, CORS, CSRF, collection routes, approvals, error handling, or the full chain. Those features must be added per separate profiles, never opened with a broad `permitAll` just to make the example run.

HTTP method matching and default deny are described in [Spring Security: Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html#match-by-http-method). Verify against the real project's version and path matchers.

The rule above does not verify which tenant or project `reportId` belongs to. It may also deny before MVC returns 405; thus do not use one security matcher's outcome in place of the full method-error contract. Design must define decision layers and final response semantics.

### 10.3. Do not infer CSRF protection merely from the word POST

With browser-auto-sent cookie authentication, state-changing operations need appropriate CSRF policies. Changing a data-writing GET to POST is required for semantics yet does not complete CSRF protection on its own.

Conversely, do not disable CSRF globally just because an API uses PATCH or DELETE. Base decisions on credential-carrying mechanisms and client types. If supporting method override for forms, processing order and how CSRF is verified must be evaluated along the same execution path.

## 11. PUT, PATCH, and update state control

### 11.1. PUT is not a generic label for all data edits

If supporting PUT, the contract must define replacement representation, server-managed fields, and behavior when fields are omitted. Do not let a replace operation accidentally reset owner, tenant, or approval state.

Edit permissions must still apply to all changes a request causes. Someone allowed to change a title is not implicitly permitted to replace every field of the object via PUT.

### 11.2. PATCH needs explicit format and atomicity

PATCH carries modification instructions in a chosen format. It is not inherently idempotent in all cases; a patch "set title to X" differs from a patch "increment counter by 1". Publish media types, editable fields or paths, and concurrency conditions.

Per [RFC 5789, PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789.html#section-2), patch changes must be applied atomically; never leave partial success when a patch fails.

If concurrent overwrite protection is needed, versions or preconditions like `If-Match` can be used per design. Rejection when conditions no longer hold must happen before commit, not after some fields have already changed.

### 11.3. Method policy does not control all side effects

A valid PATCH may emit events, update indexes, or send notifications. Those effects must synchronize with commit outcomes per contract. When a request is rejected due to method, permission, or state, no "approved" notification must remain in queues.

Similarly, retrying a DELETE should not generate multiple business notifications if the contract permits one event upon actual state transition. Access logs for individual requests may still exist separately; do not conflate request audits with business effects to mismeasure idempotency.

## 12. Rejection responses and traceability

### 12.1. Categorize causes rather than using one generic code

| Cause | Design handling |
| --- | --- |
| Method unrecognized or unimplemented | Respond per server HTTP capabilities, typically 501 where appropriate |
| Method implemented yet unsupported by resource | 405 and matching `Allow` metadata when origin emits 405 |
| Missing or invalid identity | Authentication error per profile |
| Valid identity yet lacking action permission | Authorization error or resource-hiding policy |
| Resource state disallows operation | Conflict or precondition error per contract |
| Malformed method token or framing | HTTP layer handles protocol error, never reaching business logic |

Edge policies may reject before the router. Contracts must explain behavior observable on that path, rather than assuming all layers return identical responses. Whichever error code is chosen in valid cases, the critical invariant is executing no unauthorized tasks and disclosing no out-of-policy info.

Do not let 405 responses contain one copied method list for every URL. The list must reflect the recognized resource and active policy. Also do not use `Allow` as sole proof of actual methods, as configs or handlers can drift from metadata.

### 12.2. Audits with sufficient context, containing no secrets

An illustrative event:

```json
{
  "eventType": "HTTP_METHOD_POLICY_DENIED",
  "routeTemplate": "/v1/reports/{reportId}",
  "originalMethod": "POST",
  "effectiveMethod": "POST",
  "requestedOverrideMethod": "DELETE",
  "overrideSource": "unsupported_header",
  "decision": "DENY",
  "reasonCode": "METHOD_OVERRIDE_NOT_ALLOWED",
  "requestId": "req-method-example-001"
}
```

This is example data, not a mandatory structure for every logger. In the example, the server detected an override directive yet did not apply it: the method remained POST, while DELETE was only the client's proposed value. The request was rejected before the handler. If override were actually applied under another profile, `effectiveMethod` must reflect the established value.

Separating `requestedOverrideMethod` from `effectiveMethod` ensures telemetry does not describe an unexecuted action as already run by the router. Do not log DELETE as the effective method simply because that string appeared in a client header.

Client-supplied fields must be bounded, normalized, and written via structured logging APIs. Never log authorization headers or full bodies just to know which method was rejected. Spikes in method errors may signal wrong client versions or surface probing; reconcile routes, releases, and sources before concluding.

## 13. Matrix-based acceptance plan

The cases below are a verification plan for the illustrative platform, not a report already run on a specific application.

| Case | Request or condition | What to observe |
| --- | --- | --- |
| Authorized read | GET report in scope | Returns permitted data, no state transitions |
| Authorized HEAD | HEAD same resource | No body; metadata per contract |
| Unauthorized HEAD | Principal lacking read access to report | Leaks no out-of-policy metadata |
| Write via GET | Query or alias requesting approve/delete | Performs no write action |
| Out-of-contract method | PUT to resource supporting only PATCH | Does not invoke edit handler as fallback; policy error |
| Wrong functional permission | Viewer sends PATCH or DELETE | Neither updates nor deletes even though resource supports method |
| Wrong tenant | Editor swaps `reportId` to another tenant | Does not act on out-of-scope resource |
| Wrong state | DELETE an already approved report | Rejected per business rules |
| Prohibited field | PATCH including `approvalStatus` | Does not bypass approval permissions |
| Valid preflight | OPTIONS with matching origin, method, headers | Only handles CORS; zero business side effects |
| Preflight then missing permission | Actual PATCH lacks permission | Still rejected on business request |
| Unsupported override | POST with header or `_method` | Creates no policy-prohibited action |
| Supported override | Valid form per dedicated profile | Permissions, CSRF, and router view action consistently |
| Conflicting override metadata | Two sources requesting different methods | Handled per clear policy, no divergence across layers |
| Method variants | Token with altered case or unsupported | Does not fall into default allow branch |
| Alternate routes | Aliases, legacy routes, permitted internal paths | Same security invariants for same action |
| Retry and concurrency | Repeated DELETE or concurrent patches | Effects match semantics and deduplication contract |
| Infrastructure methods | TRACE/CONNECT on app needing none | Opens no reflection or tunneling outside profile |

### 13.1. Check side effects, not just status codes

A rejection response can appear after a handler already updated data and then hit an error. Therefore, negative cases must inspect storage, queues, notifications, or related external integrations.

For GET/HEAD requests, verify business state fields do not change. Do not treat valid access logs or telemetry as read-only semantics violations; properly classify observed side effects.

Positive cases must be in the matrix. A configuration blocking all requests might pass many negative cases yet fail functionality. Approved methods must be proven to work properly for authorized principals.

### 13.2. OPTIONS is only one information source

OPTIONS responses can be read to see advertised capabilities, yet must be verified via actual requests in an authorized test environment. Never attempt a destructive DELETE on real data just to enumerate methods.

Use dedicated verification fixtures or resources with suitable controls and recovery. Write, override, and concurrency tests must stay within authorized scope without spilling into other systems.

### 13.3. Test across supported layers and protocols

A test hitting a controller directly does not prove gateways, method-override filters, or proxies do not interpret things differently. Integration evidence across real client paths and architecturally permitted internal paths is required.

With multiple API versions or multiple security chains, each scope can have distinct mappings and rules. Test suites must link to inventory and releases to detect changes when adding methods or changing path matchers.

## 14. Managing method changes as attack surface changes

Adding PATCH to a route is not merely changing an annotation. It can introduce new writable field sets, new permission checks, CSRF needs, CORS changes, and different parser limits. Similarly, adding DELETE or a sensitive-action POST requires evaluating business effects and retry mechanics.

A change should update:

- Contracts and inventories of methods per route/version.
- Functional, object, and field permission matrices.
- Override, CORS, and credential-specific client protection policies.
- State, concurrency, and side-effect controls.
- Gateways, routers, security matchers, and response metadata.
- Positive cases, negative cases, and per-release evidence.

If an old method or route must be kept during a transition window, it needs an owner, support expiration, and matching controls. Do not assume deprecated versions are allowed broader methods or weaker permission rules.

When removing a method, verify direct routes, aliases, and related override mechanisms. Deleting an item from documentation does not automatically disable runtime mappings.

## 15. A concise requirement record for deployment

```text
ID: HTTP-METHOD-REPORT-001
Scope: approved exposures of Reporting API v1.

Policy:
  - Supported methods are defined per route and business action.
  - Default-deny actions outside the approved matrix.
  - GET/HEAD perform no business state transitions.
  - Read, edit, delete, and approval permissions are checked separately per object.
  - OPTIONS serves capability/CORS per profile, granting no write permissions.
  - Method override operates only with explicit contract and control ordering.

Rejection:
  - Never invoke handlers or create out-of-policy business effects.
  - Responses distinguish method, identity, permission, and state errors.
  - Metadata and audits reflect actual routes and actions.

Verification:
  - Matrix of method x route x principal x state.
  - HEAD, OPTIONS, override, alternate routes, and paths through gateway.
  - Inspect data and side effects alongside status codes.
```

HTTP method policy delivers value when all layers share a unified understanding of the action a request asks for and the server executes only approved actions within valid permission scopes. A list of verbs alone is insufficient; methods must connect to resources, data, business state, and acceptance evidence across the entire handling path.
