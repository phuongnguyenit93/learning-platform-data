# Method override risks: risks when overriding HTTP methods

In the **HTTP Method Semantics** chapter, method override is a mechanism where an application interprets a request sent with one method as another method. For example, a form sends `POST` with `_method=DELETE`, and middleware then routes it as `DELETE`.

In the business logic security module, risk arises when layers disagree on what action the request is asking for. The gateway may allow it under `POST`, the anti-CSRF layer may use a different interpretation, while the final handler performs a delete or data-modifying operation under the overridden method.

Names such as `_method` or `X-HTTP-Method-Override` are conventions that libraries or applications may support; do not assume every framework handles them identically. This lesson describes principles and an illustrative contract, not the default configuration of any specific product.

After this lesson, you will be able to:

- Distinguish the method on the incoming request from the effective method used during routing.
- Identify points of disagreement among gateway, middleware, authorization, CSRF, and handler.
- Restrict allowed override sources, methods, and routes.
- Design consistent normalization while preserving permission checks per business action.
- Test conflicting requests, duplicate parameters, and side effects before concluding safety.

## 1. Why do applications have method override?

Some clients or form interfaces need to send an update or delete intent over a `POST` path. An application may add a compatibility layer:

```http
POST /purchase-requests/pr-123
Content-Type: application/x-www-form-urlencoded

_method=DELETE&expectedVersion=7&csrfToken=example-token
```

Middleware reads `_method`, determines the effective method is `DELETE`, and routes to the corresponding handler.

Distinguish:

```text
wire method      = POST
override source  = form parameter
effective method = DELETE
business action  = delete purchase request draft
```

The method on the wire does not change on its own. One or more components are choosing to interpret the request according to the application's mechanism.

This mechanism can serve valid compatibility needs. It must still preserve permissions, state, tenant, object, and invariants of the final action.

## 2. How does a check-bypass path form?

Suppose a legacy API has these rules:

| Method and route | Meaning in example | Required permission |
| --- | --- | --- |
| `GET /purchase-requests/{id}` | Read request | Read permission on the exact object |
| `POST /purchase-requests/{id}` | Update draft notes via legacy compatibility path | Edit notes permission |
| `DELETE /purchase-requests/{id}` | Delete draft per business conditions | Delete permission and permitted state |

A flawed processing chain:

```text
gateway sees POST → allows based on edit-notes permission
downstream middleware reads _method=DELETE
router selects DELETE handler
handler trusts gateway checked everything → deletes draft
```

A caller permitted only to edit notes entered an operation requiring a different permission. The vulnerability stems from layers using two different interpretations, combined with the handler not enforcing permissions for the real action.

Even if the handler blocks it, disagreement can still corrupt quotas, audits, caching policies, or action reporting. Therefore, both the method contract and business checks at the execution point must be fixed.

## 3. Override sources and points of ambiguity

An application may have one or more conventions:

| Potentially supported source | Example | What must be defined |
| --- | --- | --- |
| Header | `X-HTTP-Method-Override: DELETE` | Who may send it, which headers are accepted, and whether proxies preserve it |
| Form field | `_method=DELETE` | Which content types are parsed and how many values may appear |
| Query parameter | `?_method=DELETE` | Whether it is allowed, especially with read-only methods |
| Custom header or system-defined name | An internal alias | Which components can interpret it |
| Gateway-generated metadata | Normalized method | How to authenticate the source and strip caller-supplied values |

Not supporting a convention in the controller does not mean another library or proxy won't read it. All components capable of altering routing or authorization must be known.

A request carrying both a header specifying `DELETE` and a form field specifying `PATCH` should not be picked arbitrarily by layers in different orders. Processing rules must be clear and consistent; the illustrative contract in this lesson rejects conflicting or unsupported sources.

Do not treat a self-named header resembling internal metadata as trustworthy. If the gateway emits an effective-method header, it must strip or overwrite same-named data sent by external callers, and the backend needs an appropriate trust boundary for that source.

## 4. Read-only methods must not become effect-producing paths

Allowing a `GET` or `HEAD` request to turn into `DELETE` can cause an ostensibly read-only path to mutate data.

An example that should not be accepted under this lesson's contract:

```http
GET /purchase-requests/pr-123?_method=DELETE
```

Components such as browsers, preview tools, or crawlers may treat GET paths under read semantics. If the backend reinterprets it as a write action, the safety expectation of the entire chain is broken.

Similarly, do not allow an override into `GET` to bypass protections on a request capable of causing effects. The contract must specify exact allowed source methods and target sets, not "if there is a method string, use it."

If a framework shares routing parts between GET and HEAD, the associated handler must still maintain the property of not causing business mutations requested by a read flow. Do not place approve, delete, or receive-payment actions inside a read handler simply because it is convenient to open via a link.

CORS preflight's `Access-Control-Request-Method` header has its own purpose; it is not a directive to execute a business action within an OPTIONS request.

## 5. Normalize once before method-dependent decisions

A clear pipeline can look like:

```mermaid
flowchart TD
    A["HTTP parser and request limits"] --> B["Identify route and allowed override contract"]
    B --> C["Resolve effective method by a single rule"]
    C --> D["Authenticate and verify appropriate request protections"]
    D --> E["Authorize for the actual action"]
    E --> F["Router and handler share the same semantics"]
    F --> G["Object, state, version, and transaction guards"]
    G --> H["Audit records both wire and effective methods"]
```

Identity authentication can occur at a position suited to the architecture. What matters here is that method-dependent decisions must not use one interpretation only for a downstream layer to change it into another action.

Do not let multiple independent middleware layers re-override the request. After normalization, layers must use a unified context; the handler must not re-parse raw forms to pick a third method.

The gateway may block early under bounded contracts, yet final business permissions must still be enforced where object and action are known. Do not assume the gateway always has complete data about owner, tenant, state, and approval evidence.

Form parsing must also have appropriate size, field-count, and resource limits. Early normalization does not mean skipping all bounds before reading the body.

## 6. Illustrative contract: a narrow compatibility mechanism

In this example, the application chooses:

- Accept overrides only via the `_method` form field.
- Allow only wire method `POST`.
- Allow only parsed media type `application/x-www-form-urlencoded`.
- Enable only on explicitly configured routes.
- Maximum target set is `PUT`, `PATCH`, `DELETE`; individual routes may permit fewer.
- A request has exactly one `_method` value when using this mechanism.
- Method values use exact uppercase tokens per the contract, without extra whitespace.
- Header overrides and query overrides are unsupported and rejected per contract.
- Without an override, keep the incoming method as-is.

This is a design choice illustrating how to reduce ambiguity, not a requirement that every system use form overrides. A system needing only native methods may leave this mechanism disabled.

HTTP methods are case-sensitive tokens. If an application chooses custom rules for override values, it must publish and apply them uniformly. Do not automatically uppercase every incoming method in one layer while the router or gateway interprets differently.

URL parameters must not be used to enable features or expand the target set. Route policy comes from authoritative server configuration.

## 7. Java illustration: resolving methods per contract

The snippet uses Java 16+ records. It operates on metadata provided by the server's trusted HTTP parser. The media type is already parsed without parameters like charset; the form list must preserve duplicate values before a binder collapses them.

```java
import java.util.List;
import java.util.Objects;
import java.util.Set;

enum OverrideSource {
    NONE, FORM
}

record RawMethodInput(
        String wireMethod,
        String parsedMediaType,
        List<String> formOverrideValues,
        boolean headerOverridePresent,
        boolean queryOverridePresent) {
    RawMethodInput {
        Objects.requireNonNull(wireMethod);
        formOverrideValues = List.copyOf(formOverrideValues);
    }
}

record OverridePolicy(boolean formEnabled, Set<String> allowedTargets) {
    OverridePolicy {
        allowedTargets = Set.copyOf(allowedTargets);
    }
}

record ResolvedMethod(
        String wireMethod,
        String effectiveMethod,
        OverrideSource source) {
}

final class MethodOverrideResolver {
    private static final Set<String> MUTATING_TARGETS =
            Set.of("PUT", "PATCH", "DELETE");

    private MethodOverrideResolver() {
    }

    static ResolvedMethod resolve(
            RawMethodInput input, OverridePolicy routePolicy) {
        Objects.requireNonNull(input);
        Objects.requireNonNull(routePolicy);

        require(!input.headerOverridePresent()
                && !input.queryOverridePresent(),
                "UNSUPPORTED_OVERRIDE_SOURCE");

        List<String> values = input.formOverrideValues();
        if (values.isEmpty()) {
            return new ResolvedMethod(input.wireMethod(),
                    input.wireMethod(), OverrideSource.NONE);
        }

        require("POST".equals(input.wireMethod()),
                "OVERRIDE_REQUIRES_POST");
        require(routePolicy.formEnabled(), "OVERRIDE_DISABLED_FOR_ROUTE");
        require("application/x-www-form-urlencoded"
                .equals(input.parsedMediaType()), "UNSUPPORTED_MEDIA_TYPE");
        require(values.size() == 1, "REPEATED_METHOD_OVERRIDE");

        String target = values.get(0);
        require(MUTATING_TARGETS.contains(target)
                && routePolicy.allowedTargets().contains(target),
                "METHOD_TARGET_NOT_ALLOWED");

        return new ResolvedMethod(input.wireMethod(),
                target, OverrideSource.FORM);
    }

    private static void require(boolean valid, String code) {
        if (!valid) {
            throw new IllegalArgumentException(code);
        }
    }
}
```

Under the example's input contract, an empty list means no form field; an empty field is represented by a list containing an empty string and will not match the target set. The parser must detect duplicate parameters before reducing them to a single-value-per-name map.

`headerOverridePresent` must reflect the names or aliases the system can actually interpret. The resolver does not scan the request itself or disable a downstream library. Configuration is required so no other layer continues reading header or query overrides under its own rules.

The `ResolvedMethod` result does not grant permissions. It only determines method semantics for routing, request protection, and authorization layers to use consistently.

## 8. The handler still must verify the actual business action

Suppose the effective method is DELETE. The draft-deletion handler must check at least:

```text
actor is authenticated and permitted to use the current tenant
request belongs to the permitted object scope
actor has delete permission, not just read or edit-notes permission
request is in a state allowing deletion
version still matches
no obligations or operations make deletion violate policy
```

A directly sent DELETE and a DELETE through a valid compatibility mechanism must undergo the same action policy.

SQL example illustrating data update bounds:

```sql
DELETE FROM purchase_request
WHERE tenant_id = :authorized_tenant_id
  AND id = :request_id
  AND state = 'DRAFT'
  AND version = :expected_version;
```

The statement does not by itself fully verify actor permissions and related obligations. The service must enforce necessary guards, check affected row counts, and handle auxiliary data within a consistent boundary.

If the domain requires cancellation instead of physical deletion, use the cancel action with the appropriate state machine. Method override is no reason to skip that distinction.

Do not let another verb or route name produce a target state without approval. Method-based permissions only help map to actions; they do not replace business invariants.

## 9. CSRF must apply to the request's actual effect

A cross-origin form can submit a POST under corresponding cookie and browser policy conditions. That the sender cannot read the response does not prove data was not altered.

If the application interprets a form POST as DELETE, request protection mechanisms must cover that path. It is especially dangerous when the CSRF layer and routing layer use two different interpretations, or one layer assumes the request is read-only while the handler mutates.

Points to unify:

- Which requests can produce effects and require protection per the authentication model.
- Which method or context the CSRF middleware sees.
- Whether override is resolved before or after that decision.
- If tokens are bound to actions or methods, which shared semantics the issuer and verifier use.

A valid CSRF token still does not grant DELETE permission to someone only allowed to edit notes. Tokens serve request protection; action permissions and object permissions are separate conditions.

CORS, SameSite, and request-origin signals serve their own protection purposes. Do not use a CORS configuration as proof that all clients can only invoke expected actions or cannot submit data with side effects.

## 10. Gateways, filters, and method policies need the same contract

A system may apply rules in multiple places:

| Component | Risk when interpreting method differently from handler |
| --- | --- |
| Gateway or reverse proxy | Lets request through under weaker wire-method permissions |
| Security filter | Skips checks or applies the wrong policy |
| Rate limiter | Applies POST limits instead of limits for the delete action |
| Deduplication mechanism | Creates two operation identities for the same action |
| Access log | Records POST, causing investigations to miss the actual DELETE action |
| Router | Selects a handler outside the upstream check's expected set |

Requests must be tested through the same chain of components as the real deployment environment. A test calling the controller directly may miss override layers or gateway policies.

If outer layers lack sufficient information to enforce final permissions, they can act as input bounds and block early per contract. The backend still must verify the actual action, rather than assuming every request reaching it is fully authorized.

Internal method metadata is only trustworthy when its source and transport sit inside a trust boundary. Never allow callers to send `effectiveMethod` themselves and treat it as gateway-verified.

## 11. Duplicate parameters and conflicting sources must have deterministic outcomes

Requests to include in testing:

```text
_method=DELETE&_method=PATCH
header override = DELETE, form override = PATCH
query override = DELETE, form override = PATCH
override value that is empty or contains whitespace not accepted by contract
```

Some layers concatenate multiple headers into one string, while others pick the first or last value. Do not split an ambiguous string and silently pick a convenient token.

In the example contract, unsupported sources are rejected, the form field has only one value, and the target must exactly match the allowed set. Every component consumes the same result without re-parsing on its own.

For JSON containing a `_method` property, do not assume it is interpreted like a form. If the schema does not support that field, handle it per schema; do not let another binder inadvertently open a new override source.

Header names have their own HTTP comparison rules, whereas method values have different semantics. Use appropriate HTTP parsers and header-access mechanisms; do not assume varying header-name casing creates an independent mechanism allowed through.

## 12. Caches and read-only components can be affected by method disagreement

Cache risk depends on actual configuration. One should not conclude every POST is cached or every override necessarily causes cache poisoning.

What to check is whether one layer decides caching or returning results based on the wire method while another layer creates effects based on the effective method. For example, if GET is allowed to turn into a write operation, a component treating GET under read expectations can behave wrongly in both effects and responses.

Custom cache key definitions or storage policies can also be wrong if necessary semantic dimensions are omitted. Private responses also need matching tenant, actor, or permission context; unified methods do not by themselves solve data-reading permissions.

Mutating commands should not enter cache or prefetch paths designed for read operations. Route policies must match the normalized action.

HEAD, OPTIONS, and read-only check endpoints must not silently execute mutating operations. A successful HTTP status on those routes is no reason for the backend to run accompanying privileged actions.

## 13. Retries, idempotency, and transactions do not depend on tunneling form

DELETE has idempotent semantics for the requested effect on a resource, but that does not mean every piece of deletion code prevents returning resources or sending business notifications multiple times. HTTP responses on the first and subsequent calls may also differ.

PATCH is not inherently idempotent; POST can be designed with anti-duplication via its own contract. Changing the effective method label does not automatically create those persistence guarantees.

If the same action is invoked via native DELETE and a valid POST override, they must not become two opportunities to execute the same effect outside invariants. Actions, objects, and operations must be identified per business policy.

Example deleting a draft that holds a resource reservation:

```text
BEGIN TRANSACTION
  load object within scope and guard version
  check delete permission and state
  release only reservations still held
  delete or close draft per model
  write audit, outbox, and deduplication result as needed
COMMIT
```

Do not release the same reservation again simply because the request arrived over a different wire method. If external systems must be called, use durable intent and appropriate reconciliation mechanisms; local transactions do not automatically undo dispatched calls.

## 14. Limiting features and controlling configuration changes

Before enabling method override, determine which clients truly need it, which routes support it, and which sources are allowed. If there is no need, do not open an extra way to interpret requests.

When compatibility must be preserved:

- Use an explicit source and target contract.
- Enable only on the necessary route scope.
- Disable other filters or aliases that could override again.
- Maintain identical permissions and guards between native and compatibility paths.
- Handle unsupported requests explicitly, avoiding silent fallback to another action.
- Document and test middleware ordering when changing configuration.

Do not configure only on the frontend. Other clients or directly sent requests may bypass that UI layer.

If changing compatibility mechanisms, test both active clients and the backend behind the proxy. Adjusting filter order can alter the method seen by the authorization layer even if the controller did not change.

Administrative or exception operations must not rely on method override as a basis for privilege escalation. They need dedicated actions, permissions, and audits like other business paths.

## 15. Testing matrix for methods and override sources

Include fixtures and positive controls proving valid actions actually work. For instance, a subject with delete permission deletes an eligible draft, whereas someone only permitted to edit notes cannot delete the same fixture type.

| Request | Expected outcome under illustrative contract |
| --- | --- |
| Valid native DELETE | Goes through full delete permissions and business guards |
| POST form `_method=DELETE` on allowed route | Same action policy as native DELETE |
| POST without override | Remains POST and reaches its proper handler |
| GET or HEAD with override | Creates no write action; handled under rejection contract |
| POST overridden to GET or OPTIONS | Not in allowed target set |
| POST form on route with override disabled | Does not automatically enable tunneling |
| Header or query override | Rejected under form-only contract |
| Two `_method` values | Does not pick first or last arbitrarily across layers |
| Conflicting header, query, and form | No multiple interpretations of actual action |
| Empty target, wrong case, or out-of-contract whitespace | Not inferred as another valid method |
| JSON containing `_method` | Not turned into an out-of-contract override source |
| POST override DELETE while actor only has edit permission | Blocked under actual DELETE permissions |

Inspect both the selected route and handler in test environment instrumentation. An error response from the wrong route does not prove the target action's policy worked.

If the API returns `405 Method Not Allowed` for methods unsupported on a resource, check the response contract and related headers such as `Allow` where applicable. For invalid override data, specific error codes must match API design; do not accept any arbitrary error as proof of safety.

## 16. Testing CSRF, middleware chains, and side effects

Integration cases to cover:

- Cookie-authenticated request missing the request-protection proof required by that path.
- Valid CSRF proof but actor lacks permission for the effective method.
- Gateway sees POST while backend resolves DELETE; final action is still checked properly.
- A legacy middleware tries to override a second time using another source.
- Request passing through proxy, route rewrite, and backend sharing the same understanding of resource and method.
- Two requests—native and tunneled—running concurrently on the same version.
- Retry of an operation involving resource holds or outbox.
- HEAD, OPTIONS, or read links producing no mutations.

Oracles to verify:

```text
object and version before–after
affected reservations, quotas, or bindings
operations and outbox
calls to fake providers if external boundaries exist
success audits and denial logs
observed handler, wire method, and effective method
```

A `403` or `400` response is insufficient if an earlier handler already produced effects before a later layer failed. Similarly, testing the controller directly does not replace testing the pipeline with actual filter ordering.

For contention and rollback, use synchronization points and appropriate storage to create the exact window under test. Do not merely swap method strings in a unit test and conclude the entire system is consistent.

## 17. Auditing to avoid losing track of the real action

An audit or investigation record should correlate:

```text
verified actor, tenant, and resource
wire method
effective method
override source or no override
route and actual business action
related version, operation, or idempotency
committed outcome or denial reason
server timestamp and correlation ID
```

Do not log only POST and lose the fact that the handler executed DELETE. Nor log DELETE as if the caller sent it directly without retaining compatibility-mechanism info when needed for investigation.

Uses of unsupported override sources, conflicting methods, or out-of-policy targets can signal client bugs, misconfigurations, or abuse. Retain enough data to distinguish without concluding intent from a single failed request.

Do not log full bodies, cookies, or CSRF tokens to trace overrides. Source name, log-safe method values, route, and identifiers are usually sufficient for this analysis.

Method override is a change in request-handling semantics, not synonymous with HTTP framing bugs like request smuggling. Both issues may need checking in multi-layer systems, yet root causes and remediation evidence must be kept distinct.

## 18. How to evaluate a flow with method override

1. List components capable of reading or altering the method, including gateway, filters, router, and handlers.
2. Clearly identify wire method, override source, effective method, and final business action.
3. Choose a narrow contract for sources, routes, content types, and targets; reject ambiguous input per contract.
4. Place normalization before method-dependent decisions and prevent re-overriding in downstream layers.
5. Enforce object permissions, tenant, state, and invariants at the actual action.
6. Verify CSRF, quotas, caches, and audits do not use an interpretation different from the router.
7. Keep transactions and anti-duplication consistent between native and compatibility paths.
8. Test through the real pipeline with positive controls, conflicting requests, and side-effect oracles.
9. Re-review whenever changing frameworks, middleware order, proxies, or compatibility clients.

Method override should only change how an already-defined intent is transported, not alter the authority required for that intent. A unified effective method and complete business guards prevent requests from traveling from POST permissions to DELETE effects through a gap between layers.
