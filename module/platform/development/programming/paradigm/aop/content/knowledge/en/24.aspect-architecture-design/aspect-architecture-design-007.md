# Comparing Aspects (AOP) with Decorators, Middleware, Interceptors, and Instrumentation

## 1. Why distinguish them?

When adding logging, timing, permission checks, caching, retries, or error tracking across multiple components, developers commonly encounter the terms **Aspect-Oriented Programming (AOP)**, **Decorator**, **Middleware**, **Interceptor**, and **Instrumentation**. They can all address *cross-cutting concerns*, yet they **do not sit at the same conceptual level, do not always cover the same interception scope, and do not guarantee the same call control**.

- **AOP** is a paradigm for organizing programs around concerns that cut across multiple execution points: defining *join points*, *pointcuts*, *advice*, and how they are attached to the program.
- **Decorator** is a design pattern wrapping an object behind a compatible interface to add behavior through calls to the wrapper.
- **Middleware** is typically a stage in a request, message, or task processing *pipeline*, capable of invoking the next stage and handling results on the way back.
- **Interceptor** is a hook mechanism intercepting a specific category of activity, running before/after or deciding whether to proceed, depending on contract.
- **Instrumentation** is a technique for inserting observation or control points into a program/runtime via bytecode, compilers, agents, profiling hooks, or manual measurement code.

These categories **can overlap**: an AOP engine may implement advice using interceptors, proxies, or bytecode instrumentation; a decorator may hold advice-like logic; middleware can be an interceptor specialized for pipelines. Never treat them as mutually exclusive technologies.

This lesson helps choose the right tool based on **interception point**, **coverage scope**, **configuration style**, **semantics of `proceed`/`next`**, **short-circuiting capability**, **operational cost**, and **correctness requirements**.

## 2. The most important comparison axis: where does interception happen?

Design must first answer: **What event triggers the hook?** You cannot choose based solely on wanting to "add logging."

| Axis | Design Question |
| --- | --- |
| **Target intercepted** | An object's method, a request traversing a pipeline, an API call, or a JVM/runtime event? |
| **Protected/observed paths** | Are all call paths forced to go through the wrapper/hook? |
| **Start/end boundary** | Around a synchronous call, an entire request, each message, or until an async task completes? |
| **Flow control authority** | Observe only, transform data, re-invoke, delay, or skip running the target altogether? |
| **Point selection** | Manual registration, route matching, method patterns, annotations, signatures, or bytecode injection? |
| **Available context** | Method arguments, request headers, principal, transaction, trace context, thread state? |
| **Cost/complexity** | Manual wrapper, middleware registry, proxy, weaving, agent, or profiler? |
| **Transparency** | Can callers and code readers see the added logic? How straightforward are debugging and testing? |

The exact same `charge(order)` activity can be observed via inbound request middleware, transport-client interceptors, a `PaymentClient` decorator, execution advice on `PaymentService.charge`, or instrumentation around I/O calls. **Each point reflects a different scope**; you cannot use "HTTP request returned 200" to conclude all background worker tasks finished.

## 3. AOP: concern -> pointcut -> advice model

AOP addresses policies repeated across many locations in a program. Core concepts:

- **Aspect:** the unit encapsulating a cross-cutting concern and its application rules.
- **Join point:** an execution point where the AOP engine supports intervention, such as method call or execution. Different engines support different join point sets.
- **Pointcut:** an expression selecting join points where a policy applies.
- **Advice:** logic executing at a join point, such as *before*, *after returning*, *after throwing*, *after/finally*, or *around*, depending on platform capabilities.
- **Weaving:** the process attaching advice to join points, occurring at compile time, class-load time, or runtime. Some systems use proxies instead of bytecode transformation.
- **Proceed:** the call continuing to the next advice or target inside *around advice*, per the engine's contract.

Conceptual diagram:

~~~text
                  +-----------------------------+
Policy "audit" -->| Aspect: pointcut + advice   |
                  +--------------+--------------+
                                 |
                 +---------------+----------------+
                 |               |                |
          join point A      join point B     join point C
          method call       method exec      runtime event
                 |               |                |
             [audit]          [audit]           [audit]
~~~

Not every AOP engine supports all three examples in the diagram: **join points are only the points supported by a given tool**, not automatically "anything happening in the program."

### Strengths

AOP is useful when a policy truly spans many methods/types, needs selection via pointcuts, can be governed consistently in one place, and evolves with minimal disruption to business code. Examples: attaching measurements across an operation suite, enforcing access policies at designated boundaries, or adding trace correlation.

### Costs

Logic can become "hidden" to readers looking only at method bodies. Overly broad pointcuts, complex advice ordering, bypassed proxies, or inactive weaving can trigger unexpected behavior. AOP does not automatically guarantee every method is intercepted or that transactions, caching, and security are genuinely correct.

## 4. Decorator: one object wrapping another

**Decorator** is a structural design pattern: a wrapper implements an equivalent interface and delegates to an inner object, adding behavior before/after calls or altering how results are returned.

~~~text
Caller --> LoggingDecorator --> CachingDecorator --> RealService
              |                     |
           log call              hit: return immediately
                                 miss: forward call
~~~

A decorator can add tracing, validation, call limits, caching, or result transformation. Because the wrapper **controls calling the delegate**, it can also skip calling the delegate, call it multiple times, or translate exceptions if the contract permits.

Strengths:

- Explicit where object graphs are constructed/wired; wrapper ordering is easy to read.
- Requires no weaving tool or runtime agent.
- Easy to unit-test with fake delegates.
- Usable in plain Java regardless of AOP frameworks.

Limitations:

- Each wrapper typically implements/forwards every interface method; many interfaces or types create boilerplate.
- Only calls routed through the wrapper are protected. Code holding a reference to the raw object bypasses decorators.
- Internal calls from one method on the raw object to another method on `this` do not loop back through outer wrappers.
- Without clear composition structure, wrapper ordering can silently alter behavior.
- Metadata or join points outside the interface/delegate path are not intercepted automatically.

**Difference from AOP:** Decorator is a **technique for wrapping specific objects**; AOP is a **model for describing and applying policies across join point sets**. You can use decorators to implement an aspect for one interface, yet merely using a few decorators does not provide a pointcut language or weaving.

## 5. Middleware: a stage in a processing pipeline

**Middleware** is a layer in a processing chain, typically structured like:

~~~text
Request --> Auth --> Trace --> RateLimit --> Handler
                \      |         |         /
                 \----- Response <---------/
~~~

Middleware usually receives a **pipeline context**, inspects/modifies the request or message, and either calls `next` or terminates early. It can return early error responses, attach headers, measure duration, handle exceptions, or inject correlation IDs.

General pattern:

~~~text
middleware(context, next):
    before(context)
    if rejected(context):
        return rejection
    result = next(context)
    after(context, result)
    return result
~~~

This is pseudocode. `next` is not necessarily a synchronous call: in asynchronous pipelines, `next` may return a future/promise or use callbacks. Read the pipeline's contract to know whether "after" runs upon handle return or upon completion.

Middleware fits when concerns live primarily at **pipeline boundaries**: HTTP request/response, message ingestion, RPC call chains, queue processing, command pipelines. It typically sees headers, transport metadata, and session/request context, yet does not automatically observe internal Java methods called deeper inside handlers.

**Path limitation:** a scheduled job skipping the HTTP pipeline never runs HTTP middleware; a function invoking a business service directly skips the pipeline as well. If a sensitive operation must always be protected, attaching authorization only in HTTP middleware is insufficient when other entry points exist.

Middleware may be implemented as an interceptor chain or handler decorators. The term "middleware" emphasizes **pipeline role**, not a specific bytecode mechanism.

## 6. Interceptor: hook contract around an activity kind

**Interceptor** is a broad name for a hook invoked before, around, or after a system-managed operation: method invocation, request dispatch, database call, serialization, message send, etc.

An interceptor can:

- Receive invocation metadata and parameters.
- Record pre-execution state.
- Decide whether to invoke `proceed()`/`next()` if the API allows it.
- Wrap results, translate exceptions, or run post-execution logic.
- Forward or reject requests.

This concept **does not prescribe pointcuts, weaving, call-site discovery, or protection scope**. A method interceptor on a dynamic proxy sees only calls passing through the proxy. A transport interceptor sees only requests passing through that transport. Compiler/runtime interceptors see other points.

**Not every interceptor may skip the target.** A read-only callback running before/after an event is an observer; only an around-invocation interceptor can short-circuit if the API permits. "Interceptor" describes the hook location/contract, whereas "aspect" emphasizes the cross-cutting concern and join point selection rules. They often work together: an AOP runtime resolves pointcuts and invokes a chain of method interceptors.

## 7. Instrumentation: modifying or observing execution at the technical layer

**Instrumentation** is the process of adding observation or control code into a program. Two forms should be distinguished:

1. **Manual instrumentation:** developers insert logs, counters, spans, or timers inside methods/tasks to monitor.
2. **Automatic/dynamic instrumentation:** compiler plugins, bytecode transformers, Java agents, class-load hooks, profilers, or runtime tooling inject observation hooks across instrumentable regions.

Instrumentation can act as **the mechanism implementing AOP weaving**, yet also serves profiling/telemetry without application-level aspects or pointcuts. For instance, an agent counting method invocations via bytecode instrumentation aids diagnostics without automatically becoming a transaction or security aspect.

### Conceptual Java agent overview

In Java, an agent can use `java.lang.instrument.Instrumentation`—with an appropriate manifest and entry points like `premain` or `agentmain` depending on attachment mode—to register a `ClassFileTransformer` and transform bytecode of eligible classes. Valid transformations are bounded by JVM/class format rules, class loaders, module boundaries, and supported retransformation/redefinition capabilities. **Not all transformations are allowed on already-loaded classes**, and not every agent can arbitrarily skip methods or rewrite semantics.

Illustrative flow:

~~~text
JVM loads class
    |
    +--> transformer registered?
            |
            +--> match eligible class/method
                     |
                     +--> produce valid instrumented bytecode
                              |
                              +--> class used for execution
~~~

For already-loaded classes, if tooling and the JVM support it, retransformation may be required; merely registering a transformer after a class loads does not automatically transform that class.

Instrumentation risks:

- Malformed or incompatible bytecode prevents classes from loading.
- High CPU overhead, memory allocation, or trace volume.
- Behavior shifts caused by instrumentation/class-loading timing.
- Context class loaders, dynamic class generation, module access, and JVM version quirks.
- Harder debugging because injected logic is invisible in method source.
- Deep instrumentation widens exposure of sensitive data; redaction and agent privilege limits are necessary.

Instrumentation fits when broad method coverage is needed without modifying source or when deep runtime visibility is required. However, if you only want to add logic around an interface you control, simpler decorators or interceptors are easier to verify.

## 8. Comprehensive comparison table

| Criterion | AOP | Decorator | Middleware | Interceptor | Instrumentation |
| --- | --- | --- | --- | --- | --- |
| **Nature** | Paradigm separating cross-cutting concerns via pointcuts/advice | Pattern wrapping an object behind the same interface | Pipeline stage | Hook contract around an activity | Technique inserting observation/control points |
| **Application point** | Join points supported by platform | Calls through wrapper | Request/message/job pipeline stage | Points where host fires hook | Source/bytecode/runtime locations instrumented |
| **Scope selection** | Pointcuts, metadata, rules | Explicit wrapper wiring | Pipeline/route registration | Host-specific hook/selector registration | Selecting classes/methods/events/bytecode |
| **Short-circuiting** | Yes if around advice/engine supports it | Yes when wrapper chooses not to delegate | Yes if pipeline allows skipping `next` | Depends on interceptor contract | Depends on instrumentation/hook type |
| **Self-invocation** | Proxy-based may skip; weaving depends on join point | Internal calls on delegate bypass wrapper | Not directly tied to internal methods | Depends on host/proxy | Depends on instrumentation point |
| **Calls bypassing boundary** | Unintercepted if outside pointcut/interception | Bypasses wrapper | Skips pipeline | Host never fires hook | Outside instrumented region |
| **Runtime dependency** | Proxies, weaving, or other mechanisms | Mainly object composition | Pipeline host | Interceptor host | Tooling/JVM/compiler/agent |
| **Deep in-method observation** | Depends on engine's join point support | Not automatic | Not automatic | Depends on hook kind | Possible if mechanism supports it |
| **Call-flow visibility** | Logic may be hidden behind pointcuts/weaving | Wrapper order relatively explicit | Pipeline chain usually clear | Depends on registry/hook | Can be hard to trace from source |
| **Best fit** | Policies spanning many points | Extending a specific object/interface | Pipeline ingress/egress handling | Hooking into APIs with extension points | Deep tracing/profiling/weaving |

This table shows **typical tendencies**, not rigid limits. For instance, request middleware can be written as a handler decorator; an aspect can execute via an interceptor chain; instrumentation can implement AOP weaving.

## 9. Java 17 example: the same logging feature across three mechanisms

This standalone example clearly shows a **decorator**, a **method interceptor via dynamic proxy**, and a **middleware pipeline**. All three log before/after, yet their control points differ.

Save all code as **`MechanismComparisonDemo.java`**:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class MechanismComparisonDemo {
    interface PriceService {
        int quote(String sku, int base);
    }

    static final class PriceServiceImpl implements PriceService {
        @Override
        public int quote(String sku, int base) {
            System.out.println("[service] quote " + sku);
            return base + 3;
        }
    }

    static final class LoggingDecorator implements PriceService {
        private final PriceService delegate;

        LoggingDecorator(PriceService delegate) {
            this.delegate = delegate;
        }

        @Override
        public int quote(String sku, int base) {
            System.out.println("[decorator] before");
            int result = delegate.quote(sku, base);
            System.out.println("[decorator] after");
            return result;
        }
    }

    @FunctionalInterface
    interface MethodInterceptor {
        Object invoke(Invocation invocation) throws Throwable;
    }

    record Invocation(Object target, Method method, Object[] arguments) {
        Object proceed() throws Throwable {
            try {
                return method.invoke(target, arguments);
            } catch (InvocationTargetException ex) {
                throw ex.getCause();
            }
        }
    }

    static PriceService withInterceptor(
            PriceService target, MethodInterceptor interceptor) {
        return (PriceService) Proxy.newProxyInstance(
                PriceService.class.getClassLoader(),
                new Class<?>[]{ PriceService.class },
                (proxy, method, args) ->
                        interceptor.invoke(new Invocation(target, method, args)));
    }

    record Request(String path) {}

    record Response(int status, String body) {}

    @FunctionalInterface
    interface Handler {
        Response handle(Request request);
    }

    @FunctionalInterface
    interface Middleware {
        Handler wrap(Handler next);
    }

    public static void main(String[] args) {
        System.out.println("=== Decorator ===");
        PriceService decorated =
                new LoggingDecorator(new PriceServiceImpl());
        System.out.println("result=" + decorated.quote("A", 10));

        System.out.println("=== Interceptor ===");
        PriceService intercepted = withInterceptor(
                new PriceServiceImpl(),
                invocation -> {
                    System.out.println("[interceptor] before");
                    Object value = invocation.proceed();
                    System.out.println("[interceptor] after");
                    return value;
                });
        System.out.println("result=" + intercepted.quote("B", 20));

        System.out.println("=== Middleware ===");
        Handler terminal = request -> {
            System.out.println("[handler] " + request.path());
            return new Response(200, "ok");
        };
        Middleware logging = next -> request -> {
            System.out.println("[middleware] before");
            Response response = next.handle(request);
            System.out.println("[middleware] after");
            return response;
        };
        Handler pipeline = logging.wrap(terminal);
        Response response = pipeline.handle(new Request("/items"));
        System.out.println("status=" + response.status());
    }
}
~~~

Compile and run:

~~~bash
javac MechanismComparisonDemo.java
java MechanismComparisonDemo
~~~

Exact output:

~~~text
=== Decorator ===
[decorator] before
[service] quote A
[decorator] after
result=13
=== Interceptor ===
[interceptor] before
[service] quote B
[interceptor] after
result=23
=== Middleware ===
[middleware] before
[handler] /items
[middleware] after
status=200
~~~

**Part-by-part analysis:**

- `LoggingDecorator` implements `PriceService` directly and calls `delegate.quote(...)`. This is **object composition**: callers receive a specific wrapper object, with no automatic pointcut.
- `MethodInterceptor` is a hook contract. The dynamic proxy serves as the **interception mechanism** for `PriceService` methods called through the proxy; `Invocation.proceed()` calls the target reflectively and unwraps `InvocationTargetException`. The snippet does not define a multi-class pointcut; adding a method selector and multiple advice layers could form the basis of a tiny AOP runtime.
- `Middleware` accepts `Handler next`, returns a new `Handler`, and runs logic before/after `next.handle(...)`. This is **pipeline composition**: middleware observes `Request`/`Response`, not methods invoked deep inside services.
- All three print "before/after" because all three calls are **synchronous** and targets return normally. If a target throws an exception, the "after" lines written here will not run; `try/finally` is needed for cleanup or `catch` for failure logging per policy.
- `PriceServiceImpl` has no method calling another method on itself in this demo. With *self-invocation*, routing through an outer decorator/proxy does not automatically apply hooks to internal calls.
- The example does not use an agent. Real bytecode instrumentation requires builds/manifests/hooks and dedicated runtime compatibility guarantees; faking an agent with mock code creates a false sense of coverage.

From an AOP perspective, *around advice* closely resembles `MethodInterceptor`, yet AOP additionally requires **join-point selection rules** and a mechanism attaching advice to selected points. Thus dynamic proxies and AOP should not be treated as completely unrelated alternatives.

## 10. Where can short-circuiting occur?

Any mechanism wrapping a call **can** skip the next stage if its contract permits. However, timing and meaning differ:

| Short-Circuit Location | Example | What Gets Skipped |
| --- | --- | --- |
| Service decorator | Cache hit returns value from wrapper | Delegate and all logic inside it |
| Method around advice | Policy denial or cache hit skips `proceed` | Inner advice layers and target per nesting order |
| Pipeline middleware | Missing token returns 401 early | Inner middleware and downstream handler |
| Method interceptor | Rejects invocation | Target method if hook controls `proceed` |
| Instrumented hook | Can deny/alter return if hook permits | Depends on injection point; not automatically allowed to skip |

A profiler merely sampling stacks **has no mechanism to short-circuit methods**. An observer running post-event cannot go back and prevent a target from running either. Read each tool/hook's exact contract rather than inferring capabilities from labels like "instrumentation" or "interceptor."

When middleware returns an early response, it can skip metrics/auditing in **inner** layers. When a caching aspect wraps security advice, cache hits can skip inner authorization. Ordering must follow rules defining **which policies must execute on every call**.

## 11. Distinguishing "invocation scope" from "request scope"

HTTP request middleware typically observes a request from pipeline entry until response creation. Method advice measures from method entry until method return. I/O instrumentation may measure until the OS returns status or until actual completion depending on API.

Example:

~~~text
HTTP middleware start
   +-- trace interceptor
       +-- service method advice
           +-- schedule background job
           +-- return CompletionStage
       +-- method advice returns
   +-- HTTP pipeline returns handle/response
background worker later completes
HTTP middleware completion? -> depends on its async contract
~~~

**Do not equate these milestones.** For a method returning `CompletionStage<T>`, after-returning advice executes when the stage is produced, not when the computation finishes. If middleware observes only handler return, it may record "processing done" prematurely. If a middleware pipeline is built to await stages/terminal signals, observed duration differs. Instrumentation measuring method exits likewise does not measure tasks spawned on other threads.

Name metrics clearly:

- `method.return_latency`: until method returns handle.
- `operation.completion_latency`: until contract signals work finished.
- `request.pipeline_latency`: per pipeline/host completion milestone.
- `resource.operation_latency`: per contract of the instrumented resource operation.

With publishers/lazy streams, returning a publisher does not necessarily start execution; subscription, `onNext`, `onComplete`/`onError`, and cancellation are distinct milestones. Never pick a random hook on method return and call it full stream latency.

## 12. Choosing based on concern location

### 12.1. Cross-cutting concerns across many methods

When a consistent policy must apply across an independent set of methods—e.g., measuring latency across all commands by naming or metadata—**AOP** with pointcuts/advice typically fits. Pay attention to proxy/weaving coverage, method visibility, self-invocation, and ordering.

If only one or a few interfaces need added behavior, **decorators** can be clearer and easier to test, especially when the application constructs and controls its object graph.

### 12.2. Protocol or pipeline concerns

When reading headers, rejecting malformed requests, attaching request IDs, normalizing responses, or handling route errors, **middleware** fits because it receives context at the exact pipeline layer. Never let protocol middleware replace mandatory resource-level checks when the same business logic has other entry paths.

If a host already exposes a stable **interceptor API** for transport, ORM, serialization, method invocation, or clients, use that extension point rather than adding deeper instrumentation merely to "avoid editing source."

### 12.3. Deep system observation or libraries without source control

**Instrumentation** helps with profiling, call-graph tracing, allocation tracking, hooking third-party libraries, or applying broad runtime observation. Evaluate overhead, compatibility risks, agent privileges, class loading, and maintainability. Do not use bytecode transformation just to add two log lines around an internal interface when a decorator suffices.

### 12.4. Security and transaction policies

Permission checks and transactions are not merely "is a hook attached?" An effective enforcement point must cover **every path to the protected action**, run before side effects, and possess trustworthy context. Whether using AOP proxies, decorators, or middleware, all can be bypassed if callers hold raw targets or access resources directly.

Transaction advice alone does not create atomicity either: a transaction manager and supporting resources are required; a method returning an async handle does not prove worker transactions finished. Placing enforcement/transactions where proper contracts and ownership reside matters far more than the technique's label.

## 13. Java limitations to remember

### 13.1. Proxies, method visibility, and self-invocation

With **interface dynamic proxies**, interceptors observe only calls made through the proxy interface. Direct calls to the implementation or internal `this.method()` calls bypass the outer proxy. Subclass proxies have limits on non-overridable methods and paths bypassing the wrapper. Bytecode weaving at execution join points can intercept in additional cases, but only if the tool is properly configured.

Never claim "AOP always skips self-invocation": that is a classic limitation of **proxy-based interception**, not a universal definition of AOP.

### 13.2. Exceptions and return types

Decorators and middleware typically use direct Java calls. Reflective interceptors can encounter `InvocationTargetException` and must unwrap and rethrow `cause` to callers. Dynamic proxies obey Java checked-exception rules: throwing an undeclared checked exception through an interface method can yield a runtime wrapper exception. Hooks must never accidentally turn business errors into success values.

When short-circuiting, return values must match the return type and contract. Never return `null` for primitive returns, return incompatible types, or break stage cancellation/exception semantics.

### 13.3. Thread context and asynchrony

Logging/tracing/authorization contexts stored in `ThreadLocal` do not automatically cross executors or callbacks. Decorators, middleware, interceptors, advice, and instrumentation must all manage propagation and cleanup. A hook running on one thread proves state only inside that scope; if work continues on another thread, design an appropriate context lifecycle.

### 13.4. Ordering and nested interception

You can have multiple nested decorators, multiple middleware stages in a pipeline, multiple registered interceptors, and multiple advice layers matching overlapping pointcuts. Outer wrappers enter first and usually exit last, yet short-circuiting and exceptions alter paths. Always diagram the real chain instead of assuming "both print before/after so they behave identically."

## 14. Example analyzing a realistic architecture

Suppose a system receives a request to generate a report, invokes an internal service, and calls a PDF rendering library:

~~~text
Client
  |
  v
Request pipeline
  +-- Middleware: request ID
  +-- Middleware: authenticate
  +-- Middleware: rate limit
  |
  v
ReportHandler
  |
  v
ReportService facade
  +-- AOP advice: authorization + metrics
  +-- Decorator: caching of safe report summary
  |
  v
PDF rendering library
  +-- Instrumentation: measure allocation/CPU
  |
  v
Storage client interceptor
  +-- record retries / endpoint latency
~~~

Each layer has a clear rationale:

- Middleware binds to the request boundary, accessing headers and identity at ingress.
- Security advice at the service boundary remains necessary because the service may also be called from batch jobs, CLI, or message consumers.
- The caching decorator belongs to a specific interface, owns its key/invalidation logic, and only short-circuits if mandatory security is not bypassed.
- Instrumentation observes a library impractical to modify at source; the agent must bound overhead.
- The client interceptor tracks outbound I/O without conflating a single retry attempt with overall use-case success.

**Coexisting scopes** must be analyzed to avoid double-counting metrics. Request latency and method latency are distinct metrics that nest naturally. A trace can include spans for both the pipeline and the service, yet must not falsely correlate background worker completions as finishing synchronously.

## 15. Decision model for choosing

Evaluate in order:

1. **What exact event needs interception?** Method call, object operation, inbound request, outbound RPC, or runtime event?
2. **Who owns the object/pipeline?** Can you construct wrappers and govern every caller?
3. **How broad must coverage be?** One interface, a group of methods, an entire protocol, or all libraries?
4. **Is control over `proceed`/`next` needed?** Post-event observation differs from permitting short-circuit/retry.
5. **Can bypass paths occur?** Raw targets, self-invocation, direct resource access, background jobs, reflection, or uninstrumented agents?
6. **What context data is required?** Request headers, method args, identity/tenant, transaction, JVM state?
7. **Does the policy demand strict correctness?** Authorization and transactions must be guaranteed at enforcement boundaries, not merely convenient hooks.
8. **Is operational cost justified?** Complexity of weaving/agents compared to decorators or middleware?
9. **Where does the async lifecycle end?** Handle return, completion stage, terminal event, or resource callback?
10. **How is coverage tested?** Are there negative tests proving calls bypassing hooks are detected or blocked properly?

### Quick selection rules

| Need | Suitable Starting Point | Rationale |
| --- | --- | --- |
| Add logging to one self-managed interface | Decorator | Visible, clear delegate, simple testing |
| Apply repeated policy across many methods by rule | AOP | Pointcuts/advice encapsulate the concern |
| Reject requests missing tokens before routing | Request pipeline middleware | Has context/`next` at exact ingress boundary |
| Observe library methods exposing an interceptor API | Library interceptor | Uses the official extension point |
| Profile libraries/JVM where source cannot be edited | Instrumentation | Can observe low-level or broad scopes |
| Cache with authority to skip target at join point | Around advice or decorator | Needs control over `proceed`/delegate |
| Observe outbound client retries | Client interceptor | Tied to each attempt or logical call per host |
| Authorize sensitive ops across multiple entry points | Service/resource enforcement with verified coverage | Avoids protecting only one request path |

There is no absolute rule saying AOP is "stronger" than decorators or instrumentation is "better" than middleware. These mechanisms differ in **boundaries** and **contracts**, not along a linear hierarchy.

## 16. Common mistakes

| Mistake | Why It Is Wrong | Accurate Understanding |
| --- | --- | --- |
| "AOP = dynamic proxy" | AOP is a paradigm; proxy is just one implementation | Distinguish join points, pointcuts, and attachment mechanisms |
| "Every interceptor is AOP" | Many hooks serve only one API/pipeline | Interceptors can implement AOP, not vice versa |
| "Middleware is just a logging decorator" | Middleware carries request/message context and pipeline semantics | Check `next` contract, lifecycle, and order |
| "Instrumentation is just manual logging" | Can use agents, compilers, bytecode, or runtime hooks | Distinguish manual vs. automatic instrumentation |
| "Agents can intercept every method" | Class loaders, modules, bytecode, hooks, and JVM impose limits | Verify coverage and hook permissions |
| "AOP protects all internal calls" | Proxies can skip self-invocation | Verify actual interception technology |
| "Caching outside auth is always safe" | Cache hits may skip inner auth | Design ordering and security boundaries |
| "After advice always runs when task ends" | Method return may only return a future | Separate method exit from async completion |
| "Translating exceptions unifies errors" | Can mask cause or break contracts | Preserve error semantics and stack traces |
| "Having a pointcut means everywhere is instrumented" | Pointcut may be wrong or weaving inactive | Test runtime coverage |
| "Printing before/after means two tools are equivalent" | Scope, context, and bypass exposure differ | Compare call paths and real contracts |
| "More hooks means more safety" | Can cause duplicate logs, deadlocks, or overhead | Clarify enforcement architecture and ownership |

## 17. Design verification checklist

- **Boundary:** Have you defined whether it is method, object, pipeline, or runtime event?
- **Selection:** Do pointcuts/registrations select the exact intended points?
- **Execution:** Have you proven hooks actually execute on production call paths?
- **Bypass:** Can raw targets, self-invocation, callbacks, CLI/jobs, or direct resource access go around?
- **Semantics:** Are `proceed`/`next` called the exact expected times, at the right moment, upholding exception/return contracts?
- **Ordering:** Do mandatory checks still execute when caches/fallbacks return early?
- **Async:** Do metrics and cleanup track completion signals per contract?
- **State/context:** Are thread safety, correlation IDs, principals, and transaction scopes correct?
- **Overhead:** Have latency, memory, class loading, and event volume been measured realistically?
- **Maintainability:** Can maintainers locate where policies attach, evolve, and get tested?
- **Safety:** If pointcuts or instrumentation fail to apply, do critical protections fail closed or have supplemental guards?
- **Verification:** Do tests assert outcomes and paths rather than merely checking a log line appeared?

## 18. Conclusion

**AOP** is a paradigm for organizing cross-cutting logic via join points, pointcuts, and advice. **Decorator** is an object wrapper. **Middleware** is a pipeline stage. **Interceptor** is a hook contract around an activity. **Instrumentation** is a technique for injecting or collecting execution signals, which can also implement AOP.

They can combine: an AOP runtime uses interceptors; middleware can take the form of a handler decorator; instrumentation can perform weaving; decorators can express a concern. What determines the right choice is not the label, but **whether the hook reliably covers the target call paths, possesses adequate flow control, and preserves business semantics**.