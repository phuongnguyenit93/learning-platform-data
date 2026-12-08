# Unexpected method rejection — Rejecting out-of-contract HTTP methods

## 1. Wrong methods must not become an alternate path into business logic

Suppose an application exposes an approval action using:

```text
POST /payment-requests/{id}/approvals
```

Callers must not be able to use `GET`, `PUT`, `PATCH`, or `DELETE` on the same path to make the application invoke a less-checked approval branch. A wrong-method request must also not create an approval, hold funds, or emit a command before the server returns an error.

**Unexpected method rejection** is defining valid methods for each resource or action and blocking out-of-contract methods on the request ingestion path before they produce forbidden business effects.

Risk emerges when:

- Handlers declare only a path without restricting the method.
- Security checks one method while the router processes another.
- A read endpoint calls a shared function that both reads and mutates state.
- Middleware allows changing the method after security decisions have been made.
- The gateway blocks properly, yet the origin or legacy endpoints still accept other methods.
- Tests check only for an error response without inspecting data and commands generated.

Method rejection is an HTTP-contract protection layer. It complements object-level permissions, state machines, transactions, and idempotency; it does not replace those layers.

## 2. Distinguishing out-of-contract methods from other errors

For a method implemented by the server yet not accepted by the resource, the appropriate response is `405 Method Not Allowed`, accompanied by `Allow`. Unrecognized or unimplemented methods fall under `501 Not Implemented`. Method tokens are case-sensitive. [RFC 9110, Sections 9.1 and 15.5.6](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.1)

Do not lump all of the following cases into the same error:

| Example scenario | Assessment |
| --- | --- |
| `PUT` to an action accepting only `POST` | Out-of-contract method for the resource |
| `POST` on right route, caller lacks permission | Authorization error |
| `POST` on right route, record already paid | Business condition or state conflict |
| `POST` on right route, wrong content type | Media type contract error |
| Method token or request has HTTP-layer syntax error | Syntax or protocol error, not a resource method-rejection case by itself |
| Route does not exist in published scope | Not the same situation as an existing route with the wrong method |

Layer ordering may cause a request to be rejected earlier, such as unauthenticated requests or network-edge policy violations. Describe the actual ingress path behavior rather than forcing every arbitrary request to reach the router for a `405`.

### 2.1. Do not use method errors to mask state machine errors

If `POST` is the right method for the approval action, a record no longer being approvable does not turn `POST` into an unexpected method. Return a state or condition error per the chosen business contract.

Conversely, knowing the caller holds the approver role does not mean the server should accept any method on that action.

## 3. Building a method contract per resource

An illustrative matrix:

| Resource or action | Designed methods | What can happen |
| --- | --- | --- |
| `/payment-requests/{id}` | `GET`, `HEAD` per read policy | Read information within granted scope |
| `/payment-requests/{id}/draft-inputs` | `PUT` | Replace permitted draft input portion |
| `/payment-requests/{id}/submissions` | `POST` | Accept submission-for-review intent |
| `/payment-requests/{id}/approvals` | `POST` in this example | Accept approval decision |
| `/payment-requests/{id}/cancellations` | `POST` | Accept cancellation request per state |
| `OPTIONS` on supported routes | Determined by infra or application config | Return appropriate metadata; do not execute approval action |

If the product also designs `GET /payment-requests/{id}/approvals` to list decisions, that `GET` is valid but must perform only a read action. Do not assume every `GET` on a path containing "approvals" must be blocked.

The key point is that no out-of-contract method gets automatically converted into a write action. OWASP also recommends using a list of allowed methods and verifying caller permissions on the specific action and record. [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html#restrict-http-methods)

### 3.1. Do not use one shared allowlist instead of per-route contracts

Allowing `GET`, `POST`, `PUT`, `PATCH`, `DELETE` at the gateway only states these are methods usable in the API. It does not mean all five methods are allowed on every resource.

Distinguish general edge boundaries from specific application mappings. A read API and a money-transfer action do not share the same method set just because they share a host.

### 3.2. `Allow` is not a business permission

`Allow` describes the resource's methods; it does not replace permission decisions for all callers. Do not generate this header from client data or from the entire application's method list. [RFC 9110, Section 10.2.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.1)

## 4. Methods, permissions, and business conditions are three distinct barriers

```text
Right resource and method
  → valid identity
  → right tenant and object permission
  → valid state, content, and evidence conditions
  → atomic change acceptance and deduplication
```

The diagram shows required conditions, without imposing a single middleware order on every system. For instance, authentication may occur before the router publishes detailed route information.

Mistakes to avoid:

- Protecting only `POST` with permissions while letting other methods call the same handler without matching rules.
- Assuming every non-`GET` request is the same kind of write with the same permissions.
- Assuming the right method by itself proves approval authority.
- Assuming an "internal" endpoint can skip object checks because the gateway blocks strange methods.

For the approval action, the service still needs the normalized actor, tenant, record, expected version, approval round, and the content actually decided upon. The client must not alter actor or state via payload simply because it used `POST`.

## 5. Do not let read paths become write commands

In this lesson's design, `GET` and `HEAD` must not be used to request approvals, cancellations, payment receipts, or consumption of a one-time entitlement. `HEAD` returns no content; an empty response does not prove the backend produced no effect. [RFC 9110, Sections 9.2.1 and 9.3.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1)

A dangerous path:

```text
GET /payment-requests/123?approve=true
```

If it approves, a link preview, scanner, or read-path processor can trigger unintended business logic. Renaming the query to `action=approve` does not change its nature.

### 5.1. Operational effects differ from requested business changes

Access logs, metrics, or caches may change during reads. Assertions do not necessarily forbid every byte written in the system.

What must be forbidden are business effects the caller is not permitted to request through that path: creating approvals, sending disbursement commands, crediting balances, closing records, or issuing cancel commands.

### 5.2. HEAD must be tested in practice

In Spring MVC, read mappings can support `HEAD` via the `GET` handler; the framework also handles `OPTIONS` from mapping metadata. Therefore, handler effects must be inspected, not just the response body. [Spring MVC: HTTP HEAD, OPTIONS](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html)

If a read handler already calls an approval function, stripping the body for HEAD does not make the business call disappear. Conversely, on a route accepting only POST in the example, HEAD must not enter the approval action.

## 6. OPTIONS and CORS are not an entry point into actions

CORS preflight can use `OPTIONS` with metadata about the intended method to send. This is a browser-mechanism check, not an approval permission decision on a payment request. [MDN: CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS)

Example:

```http
OPTIONS /payment-requests/123/approvals
Origin: https://portal.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,idempotency-key
```

The `Access-Control-Request-Method: POST` header must not be used to dispatch the current request as an approval POST. It remains an OPTIONS request to be handled properly by the CORS or metadata path.

### 6.1. CORS lists do not replace server mappings

Non-browser clients are not prevented by browser mechanisms from sending requests directly. Therefore, restricting methods solely in CORS configuration does not replace routes rejecting out-of-contract methods and checking real permissions.

Similarly, an accepted preflight does not mean the actual request can skip authentication, tenant checks, or business conditions.

### 6.2. Do not block OPTIONS arbitrarily just to make tests green

If the frontend has a valid CORS contract, rejecting all OPTIONS requests can break usage flows without increasing business protection. Explicitly design which OPTIONS are supported, what they return, and prove they do not call write services.

Do not open an all-methods handler just so OPTIONS won't error. Metadata mechanisms must be separate from state-changing actions.

## 7. Method override and unifying the effective method

Some stacks may support override headers, form parameters like `_method`, or similar middleware. This is an implementation behavior that must be explicitly declared, not an implicit right for callers to alter request semantics anywhere.

A race of interpretations, without needing concurrency:

```text
Gateway checks method A.
Security selects rules by A.
Middleware switches to method B.
Router invokes B's handler.
```

If method-dependent security decisions are not re-checked after the transformation, the request can reach an action outside the evaluated scope.

### 7.1. When override is not needed

Disable transformation mechanisms or reject override indicators per contract. If choosing to ignore them, prove they do not alter routing or permissions in any layer.

For example, a GET carrying `X-HTTP-Method-Override: POST` must not become an approval if the API does not support that path.

### 7.2. When a compatibility case must be supported

Determine:

- Which wire methods are allowed to request an override.
- Which target method set is supported.
- Which metadata sources are accepted.
- When transformation occurs relative to all method-dependent decisions.
- How authentication, CSRF, authorization, router, and audit interpret the request consistently.

Every transformation must reach the same business checks of the target action. Do not use it to drop permissions or create a parallel, less-checked action.

### 7.3. Tests must match the chosen design

A valid POST accompanied by an ignored override header may still be processed as POST. Do not automatically assert every request carrying that header must produce no effects if the contract is to ignore it.

Conversely, if the policy is to reject override metadata, it must reject before accepting the action. The two choices have different test expectations.

## 8. Consistency from gateway to origin

```mermaid
flowchart LR
    CLIENT[Caller] --> EDGE[Gateway or reverse proxy]
    EDGE --> SECURITY[Security and request context]
    SECURITY --> ROUTER[Resource and method router]
    ROUTER --> DOMAIN[Service checking permissions and invariants]
    DOMAIN --> TX[Transaction and outbox]
```

Questions to answer:

- Is the method preserved or intentionally transformed across layers?
- Do the gateway and application understand the same path after rewrites?
- Does the origin have another access path bypassing the expected blocking layer?
- Do older endpoint versions or aliases share the same security contract?
- Does a catch-all or fallback accept methods that the primary route rejected?

Do not automatically convert an unfamiliar method to GET or POST for "compatibility." Nor arbitrarily normalize tokens with differing case into a valid command.

### 8.1. Do not treat redirects as a way to legitimize wrong methods

If clients need to be moved to a new endpoint, redirect behavior and target mappings must be checked in the deployment contract. Do not use a forwarding path that turns a read request into a write action.

Old endpoints should be retired or maintain necessary conditions. Blocking at the new URL does not fix a legacy alias that still approves via any method.

### 8.2. Global policy and resource policy differ

Unnecessary protocol capabilities can be blocked at the edge. However, a global rule does not replace per-resource mappings and does not mean the entire application should only use POST.

Read resources, health endpoints, and business actions must be designed for their own purposes within published scope.

## 9. Java example: specific mapping for the approval action

A dangerous mapping if corresponding supplementary restrictions are absent:

```java
// Illustrating risk only: method is not declared on this handler.
@RequestMapping("/payment-requests/{id}/approve")
public ApprovalReceipt approve(@PathVariable UUID id) {
    return approvals.approve(id);
}
```

In Spring MVC, a mapping without HTTP method restrictions can match multiple methods. Use method-specific annotations or explicit method declarations to express the contract. [Spring MVC: Mapping Requests](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html)

Narrow mapping example:

```java
@RestController
@RequestMapping("/payment-requests")
public class PaymentApprovalController {
    private final PaymentApprovalService approvals;
    private final VerifiedActorFactory actors;

    // Constructor injection omitted.

    @PostMapping(
            path = "/{requestId}/approvals",
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<ApprovalReceipt> approve(
            @PathVariable("requestId") UUID requestId,
            @RequestBody ApprovePaymentInput input,
            @RequestHeader("Idempotency-Key") String idempotencyKey,
            @AuthenticationPrincipal ApplicationPrincipal principal) {

        VerifiedActor actor = actors.requireAuthenticated(principal);
        ApprovePaymentCommand command = new ApprovePaymentCommand(
                requestId, input.expectedVersion(),
                input.approvalRound(), idempotencyKey);

        ApprovalReceipt receipt = approvals.approve(actor, command);
        return ResponseEntity.status(HttpStatus.CREATED).body(receipt);
    }
}
```

The input, command, principal, and service types are components to be implemented. `final` fields must be initialized via constructor; the example is not a standalone runnable application.

The class-level mapping only shares a prefix. The action's method contract is declared on the handler method. The service must not rely solely on this annotation to skip tenant, object, or approval-condition checks.

The DTO also must not accept `approvedBy`, `state=APPROVED`, or an arbitrary tenant as a source of authority. The actor comes from the verified authentication context.

## 10. 405 responses must not lose necessary metadata

An illustrative response for a resource designed to support POST and OPTIONS:

```http
HTTP/1.1 405 Method Not Allowed
Allow: POST, OPTIONS
Cache-Control: no-store
Content-Type: application/json

{
  "code": "METHOD_NOT_ALLOWED",
  "message": "Method is not supported for this resource."
}
```

The method set must follow the actual resource rather than copying the example verbatim. Frameworks or infrastructure may handle OPTIONS separately; verify final metadata matches the configuration in use.

### 10.1. Customizing errors in Spring

Spring provides response metadata in `HttpRequestMethodNotSupportedException`; when customizing the body, preserve appropriate headers from the exception rather than guessing from an application-wide list. [Spring API: HttpRequestMethodNotSupportedException](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/HttpRequestMethodNotSupportedException.html)

```java
@RestControllerAdvice
public class MethodErrorHandler {
    @ExceptionHandler(HttpRequestMethodNotSupportedException.class)
    public ResponseEntity<?> unsupportedMethod(
            HttpRequestMethodNotSupportedException ex,
            HttpServletRequest request) {

        ResponseEntity.BodyBuilder response = ResponseEntity
                .status(HttpStatus.METHOD_NOT_ALLOWED)
                .headers(ex.getHeaders())
                .cacheControl(CacheControl.noStore());

        if ("HEAD".equals(request.getMethod())) {
            return response.build();
        }

        return response.body(new PublicApiError(
                "METHOD_NOT_ALLOWED",
                "Method is not supported for this resource."));
    }
}
```

`PublicApiError` and corresponding imports need to be defined. The example applies to exceptions classified by MVC; it does not catch errors originating at the gateway or security filters.

Verify that `Allow` actually holds the right values when using the project's framework configuration. If a path raises a custom exception lacking metadata, fix the classification path or route metadata source; do not fabricate an inaccurate method set.

### 10.2. Do not disclose business details via method errors

This error does not need to read and return amounts, owner, approval status, or existence of another tenant's object. Responses and check ordering must obey the system's disclosure policy.

Do not catch all exceptions and turn them into 405. Permission errors, data errors, or commit failures carry different semantics and recovery paths.

## 11. Business services still must protect themselves

A valid method only routes the request to the right action. Inside the approval action, conditions like these are still needed:

```text
actor still holds permission on the exact record and tenant
AND actor does not belong to conflicting subjects
AND record is awaiting approval
AND expected version and approval round match
AND content, limits, and evidence meet policy
AND decision is not recorded twice contrary to rules
```

A queue consumer or support tool may invoke the service without passing through the HTTP controller. If the service relies only on web method matchers, those paths can become shortcuts.

### 11.1. Block before effects, not checked last

Flawed design:

```text
call approve service
check request method
if incorrect then return 405
```

Returning an error response does not automatically roll back committed transactions or external side effects. Block before calling write actions.

Even if code intends to roll back, do not feed an out-of-contract request into an effect-producing service hoping every layer will undo it. Out-of-transaction calls or early emitted events may already have happened.

### 11.2. Denial audits differ from successful commands

A wrong-method request may generate access logs, metrics, or security audits per policy. It must not create an approval success audit or a command a worker will later execute.

Assertions need to distinguish those two types of data instead of banning all logging or inspecting only the main record table.

## 12. Idempotency and wrong-method requests

### 12.1. Do not consume business intent before identifying the right action

A wrong-method request must not create a command or occupy an idempotency record describing that the action was accepted.

If an idempotency cache uses an overly broad key and stores a GET error as the result of an approval POST, a subsequent valid request may erroneously receive the error or an unintended result.

Bind the key to tenant, chosen principal or scope, resource, and business action per contract. Methods or aliases must not inadvertently alter the meaning of a stored command.

### 12.2. Another method is not a retry strategy

When POST times out, the client must not switch to GET or PUT on the approval action to "try another way." It must query or retry the same intent using the supported idempotency mechanism.

If multiple compatibility routes express the same action, business constraints must prevent the same intent from creating two decisions across two aliases. Do not merely add the method to the cache key and consider all duplicate effects solved.

### 12.3. 405 after effects is a severe contract failure

A request may be treated by the client as unaccepted because of a method error. If an approval was actually created, the user may act again and cause hard-to-explain state.

Therefore, tests must prove both that no unauthorized effects occurred and that receipts or errors accurately reflect whether the action was accepted.

## 13. Testing matrix before writing test code

For the approval route having only the POST action in the example:

| Request | Expectation to verify |
| --- | --- |
| Valid POST from authorized actor | Accepts exactly one decision per policy |
| GET to action without read mapping | Does not invoke approval action; error follows classification path |
| HEAD to action not supporting HEAD | No content and no approval effect |
| Out-of-contract PUT, PATCH, DELETE | No new decision, transition, or command |
| Configured supported OPTIONS | Appropriate metadata; does not execute the POST named in header |
| Unimplemented extension method | Handled at proper protocol and policy layer; does not fall back to write |
| Method token with differing case | Not automatically interpreted as a valid out-of-contract action |
| Unsupported override | Does not change method or is rejected per chosen policy |
| Right method but wrong tenant or SoD | Business barriers still block independently |

Do not require every case in the table to receive the same status. Specifically for the group reaching the router, matching a target route, and classified as method not allowed, check the 405 response and its metadata.

### 13.1. Include a valid positive-control request

If the baseline POST already fails authentication, CSRF, DTO, or version checks, requests varying the method do not prove the desired barrier.

Prepare an authorized actor, a pending record, matching version, and valid payload. Then vary only the method in the test group targeting the router.

### 13.2. Do not use body errors as method evidence

A broad handler may accept GET yet report missing body. That does not prove the mapping restricted the method.

For methods and test channels permitting payloads, send a valid payload to avoid parsers masking routing errors. For HEAD or paths with specific protocol restrictions, verify exact contract and actual effects; do not rely solely on an empty response.

## 14. Java HTTP test example

The following example assumes that in the tested configuration, the caller is authenticated and the corresponding requests reach MVC to receive 405 classification. If a security layer intentionally blocks earlier, write separate mapping tests and end-to-end tests matching that contract; do not relax production protections just to force a status for tests.

```java
@SpringBootTest
@AutoConfigureMockMvc
class UnexpectedApprovalMethodIT {
    @Autowired MockMvc mvc;
    @Autowired ApprovalFixtures fixtures;
    @Autowired ApprovalBusinessProbe probe;

    @ParameterizedTest
    @ValueSource(strings = {"GET", "PUT", "PATCH", "DELETE", "HEAD"})
    void unsupportedMethodCannotApprove(String method) throws Exception {
        ApprovalFixture f = fixtures.eligibleIndependentApprover();
        ApprovalSnapshot before = probe.capture(f);

        MockHttpServletRequestBuilder request = request(
                HttpMethod.valueOf(method),
                "/payment-requests/{id}/approvals", f.requestId())
            .with(f.approverAuthentication())
            .with(csrf())
            .header("Idempotency-Key", f.freshIdempotencyKey());

        if (!"HEAD".equals(method)) {
            request.contentType(MediaType.APPLICATION_JSON)
                .content(f.validApprovalBody());
        }

        ResultActions result = mvc.perform(request)
            .andExpect(status().isMethodNotAllowed())
            .andExpect(header().exists(HttpHeaders.ALLOW));

        if ("HEAD".equals(method)) {
            result.andExpect(content().string(""));
        } else {
            result.andExpect(jsonPath("$.code")
                    .value("METHOD_NOT_ALLOWED"));
        }

        probe.assertAllowMatchesResourceContract(result, f);
        probe.assertNoAcceptedBusinessChange(f, before);
    }
}
```

Fixtures, probes, helpers, and imports need to be implemented. The example assumes a session mechanism with CSRF; adjust authentication according to the real system without disabling security layers under test.

`assertAllowMatchesResourceContract()` must compare the method set against designed metadata, independent of header string ordering or an application-wide list.

`assertNoAcceptedBusinessChange()` should verify state, version, approvals, related reservations or execution commands, and success outbox. Permitted denial audits must not be confused with an accepted action.

### 14.1. Test valid POST separately

A positive-control test must prove that actor creates a valid decision using POST. Check version, canonical subject, and approval round—not just a success status.

If POST cannot enter the service either, wrong-method tests might pass thanks to an unintended barrier.

### 14.2. Verify state after real transactions

Do not rely on a test transaction wrapping the entire request to conclude rollback worked. Prepare committed fixtures and re-read under an appropriate context after the response.

If a worker exists, observe durable commands or drive the worker via controlled test mechanisms. Do not use an arbitrary sleep to conclude there are no downstream effects.

## 15. Additional test groups beyond the controller

### 15.1. Preflight and HEAD

Send OPTIONS with `Access-Control-Request-Method: POST` and prove no approval occurs. Verify the actual request still requires appropriate permissions and data after preflight.

Send HEAD to supported read resources and to POST-only actions per respective contracts. Verify no business write effects on either, rather than expecting all HEAD requests to share the same status.

### 15.2. Overrides and fallbacks

Test headers or form parameters that the stack could actually process. Prove they are rejected, ignored, or transformed per the chosen contract, with security and router agreeing on the effective method.

Try legacy routes, aliases, trailing slashes, or rewritten paths if present in deployment. Do not permute paths endlessly; select paths capable of reaching the same action or a notable fallback.

### 15.3. Gateway path and origin path

MockMvc does not prove reverse-proxy configuration. Test at the appropriate layer for edge rules, rewrites, forwarded methods, and potential direct-to-origin bypasses in the deployment model.

Do not conclude method rejection is complete simply because the gateway returns an error while an internal path accessible to other callers still accepts all methods.

### 15.4. Unknown methods and malformed requests

Requests rejected by the container or HTTP server may never reach controller advice. Test status or behavior at the right layer and ensure no business effects occur.

A 500 error, closed connection, or parse failure is not by itself proof that a resource allowlist is configured properly. Distinguish root causes and scope of conclusions.

### 15.5. Interaction with idempotency

One can test an out-of-contract method with an unused key, then send a valid POST with that key per the action's contract. The invalid request must not create a successful command or return a fake receipt to the later POST.

Verify that retries of a committed POST still return the right prior result per appropriate permissions, preventing method changes or aliases from becoming a way to recreate decisions.

## 16. Audits, error responses, and signals to investigate

Denial logs can record the method seen at each necessary boundary, the effective method if a valid transformation occurred, route template, actor once identified, tenant scope, correlation ID, and the rejecting layer.

Do not log credentials or entire approval bodies just to analyze methods. Untrusted override headers or paths must be handled so they cannot break log structure.

| Signal | What to examine |
| --- | --- |
| Many different methods hitting the same sensitive action | Possible verb probing or client using an outdated contract |
| Gateway and origin log different methods | Valid transformation needing explanation or inconsistent configuration |
| 405 yet approval or command shares correlation | Check may have run too late or event emitted before rejection |
| OPTIONS increments business version | Metadata path may be mistakenly invoking a write handler |
| HEAD triggers payment or cancellation | Read path may contain business side effects |
| Valid POST errors spike after allowlist change | Check for contract drift or legacy clients |
| Legacy route still accepts GET executing action | Unprotected compatibility path exists |

Do not treat every rejected method as an attack. It may be a client bug, proxy issue, or stale documentation. What must be preserved is that no out-of-contract request creates effects and enough evidence exists to distinguish causes.

## 17. Deployment and design mistakes to avoid

When tightening an existing API, identify which clients still use old methods, provide replacement contracts, and test migration paths. Do not keep an open all-methods fallback merely to avoid error responses.

Documentation, route metadata, security matchers, gateways, and tests must express the same action. Drift can be checked by comparing published mappings against actual configuration and accepted cases, without treating documentation as proof that the server enforces properly.

| Practice | Why it is problematic | Alternative |
| --- | --- | --- |
| URL-only mapping for write action | May accept unexpected methods | Explicit method mapping |
| Block method after calling service | Error response does not undo effects | Reject before write action |
| Secure only POST, ignore remaining methods | May enter same handler via less-checked branch | Full route contract and business checks |
| GET with query doing approve or cancel | Read path becomes write command | Dedicated write action with authority |
| HEAD has empty body so assumed safe | Handler may still run business logic | Inspect data and commands after request |
| CORS as sole method barrier | Does not protect against all client types | Router rejects independently |
| Override runs after method-dependent decisions | Layers interpret different actual actions | Controlled transformation and consistent checks |
| Allow contains every application method | Inaccurate metadata for the resource | Generate per actual resource contract |
| Catch all errors into 405 | Loses permission, state, or commit semantics | Classify errors by root cause |
| Test wrong method while baseline POST already fails | Green result fails to prove target barrier | Valid control and targeted mutations |
| Test only gateway | Origin or aliases may still be open | Cover access paths in deployment model |
| Skip service guards if method is right | Consumers or other callers can bypass business rules | Object permissions and invariants in service |

## 18. Design exercise

Design out-of-contract method rejection for an API with actions to read records, edit drafts, submit for review, approve, and request cancellation. The frontend uses CORS, a legacy client requires compatibility, and commands are processed via an outbox.

Describe:

1. Which methods each resource supports, including HEAD or OPTIONS where applicable?
2. Which requests receive 405, which are permission or state errors, and where `Allow` comes from?
3. Is method override supported? If so, which layers must agree on the effective method?
4. What proves a wrong-method request created no approval, command, or external effect?
5. Which tenant, subject, version, and evidence checks the service still must run despite the request using valid POST?
6. How positive controls and method-variation tests are built so CSRF, parsers, or stale versions do not mask outcomes?
7. At which layer gateway, origin, aliases, and legacy versioned endpoints are tested?
8. What specific assertions apply to OPTIONS, HEAD, and retries with the same idempotency key?

A satisfactory design must ensure out-of-contract methods do not become an alternate path into business logic, while valid methods still pass through full object permissions, state machines, and safe effect acceptance.
