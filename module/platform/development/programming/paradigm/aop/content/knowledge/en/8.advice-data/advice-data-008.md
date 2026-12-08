# Limiting Collection of Arguments Containing Sensitive Data in AOP Advice

**Advice** in **Aspect-Oriented Programming (AOP)** can observe method calls and executions while receiving information about signatures, target objects, executing objects, arguments, results, and exceptions depending on platform support. Receiving this data enables logging, auditing, tracing, and measurement; yet it also turns overly broad logging advice into a **sensitive data leakage channel**.

A business call may carry passwords, access tokens, API keys, account numbers, health records, personal identifiers, shipping addresses, or free-form user input. If advice prints the entire `args` by default, serializes objects, or calls `toString()`, that data can be replicated into logging backends, tracing tools, metric collectors, queues, backups, or incident dashboards.

**Core principle:** restrict **right at collection time**; by default **do not record argument values**, capturing only attributes that are genuinely required and classified as safe. Masking raw data after it has already been emitted is not equivalent protection.

This lesson applies to **general AOP**: distinguishing join point kinds, context exposure/binding, data minimization policies, transformation strategies, retention limits, and testing approaches. Pointcut syntax and parameter-reading capabilities depend on the AOP platform; the Java 17 example below simply simulates an intercepted call via a dynamic proxy to clarify the principles.

## 1. Set the Right Boundaries: Pointcut, Binding, and Collection

In AOP:

- **Join point:** a program location/event where the AOP mechanism can intercept, such as a method call or method execution when supported.
- **Pointcut:** a rule selecting which join points to intercept, such as methods belonging to a component or a specific signature.
- **Advice:** behavior executed at the selected point, such as before invocation or after completion.
- **Context binding/exposure:** how invocation data is delivered to advice; may include `args`, `target`, `this`, signature, result, or exception depending on join point kind.
- **Weaving:** how advice is combined with business code using platform capabilities: proxies, bytecode transformation, or other techniques.

Three **distinct** decisions must be made:

1. **Should this join point be selected?** This is a structural scope and pointcut condition decision.
2. **What information can the advice receive?** This is a binding capability of the AOP model.
3. **What information is permitted to be collected, retained, or emitted?** This is a data safety policy.

An AOP mechanism **can** pass the entire `Object[] args` array, yet that does not mean advice **should** copy the whole array into a log event. Technical capability and permission to use data are two separate concerns.

Illustrative code snippet:

~~~java
checkout.placeOrder(accessToken, shippingAddress, channel, totalCents);
~~~

If only the payment channel and success status are needed, the advice can emit:

~~~text
event=order.place channel=WEB outcome=SUCCESS
~~~

There is no automatic reason to store tokens, addresses, total amounts, or the entire `checkout.toString()` merely because those values are available at the join point.

## 2. Why Is Automatic Argument Collection Dangerous?

An `args` array can carry data from multiple trust zones:

| Data Category | Examples | Risk If Advice Logs Raw Values |
| --- | --- | --- |
| Authentication secrets | Passwords, OTPs, API keys, refresh tokens, bearer tokens | Anyone with log access can reuse secrets to gain access |
| Session identifiers | Session cookies, session IDs, reset tokens | Session hijacking, linking unauthorized actions |
| Identifying data | ID numbers, addresses, phone numbers, emails, customer names | Privacy violations or identity correlation |
| Financial data | Account numbers, card details, balances, transaction details | Financial data exposure, policy violations |
| Special sensitive data | Health records, personal content, children's information | High privacy and legal consequences |
| System secrets | Connection strings with passwords, private keys, encryption keys | Expands infrastructure attack surface |
| Free-form payloads | Search text, notes, form contents, uploaded files | Can contain any sensitive data, hard to filter by name |
| Results and errors | Response bodies, exception messages, stack traces | May echo back inputs, queries, tokens, or internal addresses |

An innocent-looking object like `OrderRequest` can hold deeply nested secret fields. Calling `String.valueOf(request)` or serializing the entire object **expands collection scope**, even when the method name sounds unrelated to sensitive data.

Data can be replicated across many layers:

~~~text
Invocation arguments
        |
        v
 Advice retains/copies raw values
        |
        +--> Log formatter / console
        +--> Trace span attribute / baggage
        +--> Event queue / metrics label
        +--> Error reporter / crash dump
        +--> Centralized logs / backups / analytics stores
        |
        v
Many storage locations, many access permissions, many lifecycles
~~~

Hence log formatting is only **one defense point**. You must trace the data flow from the moment advice reads `args` until the event is deleted or shared with downstream systems.

## 3. Classify Data Before Designing Advice

Do not wait until writing the log statement to guess whether a parameter is sensitive. Each selected operation should have an **observability data contract**:

- **Purpose:** error diagnostics, auditing, or latency measurement?
- **Event kind:** which operation, severity, completion status?
- **Allowed fields:** event, enum channel, normalized error code, duration, or non-sensitive correlation ID.
- **Forbidden fields:** credentials, private payloads, unnecessary raw data.
- **Permitted transformations:** omit, categorize, round, aggregate, mask/tokenize per policy.
- **Destination sinks:** logs, traces, metrics, alerts, audit stores.
- **Access rights and lifecycle:** who may read, how long retained, when deleted?
- **Testing:** how to prove sensitive canary strings never appear in any output?

### 3.1. Do Not Judge Simply by Data Type

A `String` can be channel `"WEB"` or a bearer token. An `int` can be item quantity or a PIN. An enum can describe a normal status, yet can also be a medical diagnosis classification. **No Java type inherently proves data is safe to log.**

The proper approach is classifying **by business meaning and collection destination**, not merely by `String`, `int`, or parameter name.

### 3.2. Default-Deny Policy

A safe rule can be:

~~~text
if field is approved, required, and already safe:
    collect minimal representation
else:
    do not collect field value
~~~

Unclassified fields **must not pass through automatically**. When a new parameter is added, logging remains safe by default. This is the fundamental difference between an **allowlist** and a **field-name denylist**.

A denylist can miss names like `pwd`, `credential`, `authorization`, `secretValue`, or deeply nested fields under another name. Conversely, an allowlist forces system owners to explicitly declare what is allowed into observation channels.

## 4. Avoid Shortcuts That Easily Leak Data

### 4.1. Printing the Entire `args` Array

~~~java
System.out.println(java.util.Arrays.toString(args));
~~~

This is a **snippet to avoid for unclassified data**. It invokes string representations of elements and can expose numerous fields or strings holding sensitive data. With nested arrays, deep representation APIs widen collection even further.

### 4.2. Calling `toString()` on the Whole Target or Request

~~~java
logger("request=" + request);
~~~

This is an **illustrative snippet**, not a standalone program. A business-written `toString()` may print all fields, traverse nested objects, run unexpected logic, or throw exceptions. Advice should not rely on an arbitrary object's `toString()` to decide which fields get stored.

### 4.3. Relying Entirely on Regex to Redact Secrets

For example, replacing card numbers with `****` after building a log string can miss unusual formats, fragmented data, or secrets appearing in unexpected places. Regex is suitable as an **additional defense layer**, not a replacement for omitting fields at collection time.

### 4.4. Assuming Only DEBUG Logs Are Risky

Parameters can enter events at data creation time, before log-level filtering, or enter automatic tracing and error-reporting systems. Debug logging can also be enabled in production during incident response. Protect **regardless of log level**, rather than relying on DEBUG being turned off.

### 4.5. Recording Verbatim Exception Messages

~~~java
System.out.println(error.getMessage());
~~~

This is a **risky snippet if error messages can contain inputs**. Exceptions from HTTP, SQL, validation, or application code can embed tokens, addresses, emails, or payloads. When error status is needed, prefer **normalized error codes and types**, avoiding unfiltered details.

## 5. Broader Pointcut Scope Means Larger Exposure Surface

A pointcut selecting every method execution across an application can catch:

- Login methods carrying passwords/OTPs.
- Payment submission methods carrying card data.
- Profile-reading methods carrying special sensitive data.
- Methods handling tokens and system keys.
- Internal-only methods or generated code the author overlooked.

Thus a sound observation policy usually narrows structural scope to the **exact business group needing observation**, then applies a **data allowlist** at the parameter/field level.

~~~text
selected = structuralScope AND allowedJoinPointKind

event = {
    operation: approvedOperationName,
    outcome: approvedStatus,
    durationBucket: approvedBucket
}

raw args -> excluded by default
~~~

The expressions above are **semantic pseudocode**, not universal pointcut syntax. Even when a pointcut is narrow enough, a method in the right group can still receive secrets; narrow scope does not replace field classification.

### 5.1. `call` and `execution` Can Expose Different Contexts

At a **method call join point**, advice can observe `args` from the call origin, the target object, and the caller object if supported by the model. At a **method execution join point**, advice observes an execution of the method body and that execution's parameters.

Not every AOP mechanism exposes both point kinds. With interface proxies, advice sees only calls **going through the proxy**; direct calls or self-invocations on the target may bypass it. **Collection-scope limits** and **weaving-scope limits** must be verified separately: an incomplete measurement must not be presented as covering all entry paths.

### 5.2. `target` and `this` Can Also Contain Secrets

Not only `args`: `target` or `this` objects can hold configuration, authentication state, user data caches, and references to long-lived objects. Logging `target.toString()`, dumping all fields via reflection, or pushing the object straight onto an event queue also risks data leakage.

If only the operation kind is needed, use a **fixed event name** instead of extracting the object. If the target kind is needed, consider mapping to an **approved category group** instead of printing full class names, because internal class names and paths can also be infrastructure details better left unpublished.

## 6. Safe Collection Techniques

### 6.1. Collecting Normalized Metadata and Status

These fields are generally easier to control than raw data contents:

| Need | Fields to Consider | What Not to Capture by Default |
| --- | --- | --- |
| Counting calls | Fixed event code, success/error | Whole parameter array |
| Measuring latency | Approved operation name, duration | Response body or credentials |
| Investigating validation | Violated rule code, field category | Rejected input values |
| Access auditing | Operation kind, allow/deny outcome, authenticated principal per policy | Tokens or authentication payloads |
| Error tracking | Safe error code, error group, request correlation | Unfiltered exception messages |
| Distribution metrics | Latency histogram or bucketed data volume | Personal values as unique labels |

When an event does not need an object identifier, **omitting the ID entirely** is usually safer than generating a substitute ID. When correlation is genuinely needed, use random identifiers that cannot deduce personal info and have appropriate lifecycles and usage scope.

### 6.2. Redaction, Masking, Hashing, and Tokenization Differ

- **Omission:** drop the field completely. Usually the best default for secrets.
- **Redaction:** replace the value with a fixed label such as `<REDACTED>`. Shows the parameter existed without keeping contents.
- **Masking:** keep partial characters. Valid only when policy permits; even the last few characters can suffice to correlate or guess data.
- **Aggregation/bucketing:** replace exact numbers with meaningful buckets like `SMALL`, `MEDIUM`, `LARGE`, with approved boundaries.
- **Hashing:** produces a one-way digest; **unsalted/unkeyed hashes of predictable values remain vulnerable to dictionary attacks**. Even with HMAC, output values can serve as long-term linkable identifiers, still requiring access limits and lifecycles.
- **Tokenization:** maps data to substitute pseudonyms, possibly allowing reverse lookup through a protected vault; that vault becomes its own sensitive component.
- **Encryption:** protects contents at rest/in transit with proper key management, yet **does not remove the duty** to minimize collection or govern decryption permissions.

Never say "it's hashed so it's no longer sensitive" in all cases; cross-event linkability or value guessing risks may still remain.

### 6.3. Do Not Log Input Data Even on Errors

On validation failure, logs can emit `validation_rule=AMOUNT_NEGATIVE` instead of `badAmount=-123456789`. On authentication failure, emit error code `AUTH_FAILED`, without printing provided credentials or tokens.

If audit requirements need more information than routine diagnostic logs, design a **separate audit channel** with approved data, strict access control, and appropriate retention. Do not allow general logging advice to collect unbounded data merely because the same system has auditing needs.

## 7. Java 17: Standalone Example with Allowlist and Annotations

The example below **does not use the pointcut language of a specific AOP framework**. It uses a Java dynamic proxy to illustrate how advice can receive `Method` and `args` while **building only a safe summary** for logs.

Contract:

- `@Sensitive`: parameter holds data to hide; log only the `<REDACTED>` label.
- `@SafeToLog`: indicates a parameter **approved** for illustration purposes; code **permits only** values of enum `Channel`, rather than blindly logging any object carrying the annotation.
- No annotation: `<OMITTED>` by default.
- Never log `Method.toString()`, `target.toString()`, raw `args`, or exception messages.
- On error paths, log a normalized **category**, while still rethrowing the original business exception.
- Code is a **single-threaded** example, performs no real payments, and performs no user authentication.

Create file `SafeAdviceLoggingDemo.java`:

~~~java
import java.lang.annotation.Annotation;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.StringJoiner;

public class SafeAdviceLoggingDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.PARAMETER)
    @interface Sensitive {}

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.PARAMETER)
    @interface SafeToLog {}

    enum Channel {
        WEB, MOBILE
    }

    interface Checkout {
        String placeOrder(
                @Sensitive String sessionToken,
                @Sensitive String shippingAddress,
                @SafeToLog Channel channel,
                int totalCents);
    }

    static final class CheckoutImpl implements Checkout {
        @Override
        public String placeOrder(
                String sessionToken,
                String shippingAddress,
                Channel channel,
                int totalCents) {
            if (totalCents < 0) {
                throw new IllegalArgumentException("invalid amount");
            }
            System.out.println("BUSINESS processed");
            return "ACCEPTED";
        }
    }

    static String safeArguments(Method method, Object[] values) {
        Annotation[][] parameterTags =
                method.getParameterAnnotations();
        StringJoiner result = new StringJoiner(",");

        for (int i = 0; i < parameterTags.length; i++) {
            boolean sensitive = false;
            boolean safe = false;

            for (Annotation tag : parameterTags[i]) {
                if (tag.annotationType() == Sensitive.class) {
                    sensitive = true;
                }
                if (tag.annotationType() == SafeToLog.class) {
                    safe = true;
                }
            }

            String rendered = "<OMITTED>";
            if (sensitive) {
                rendered = "<REDACTED>";
            } else if (safe && i < values.length
                    && values[i] instanceof Channel channel) {
                // name() has an approved finite set of values.
                rendered = channel.name();
            }

            result.add("p" + i + "=" + rendered);
        }
        return result.toString();
    }

    static Object invokeTarget(
            Object target, Method method, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException wrapped) {
            throw wrapped.getCause();
        }
    }

    static Checkout instrument(Checkout target) {
        return (Checkout) Proxy.newProxyInstance(
                Checkout.class.getClassLoader(),
                new Class<?>[] { Checkout.class },
                (proxy, method, args) -> {
                    Object[] values =
                            args == null ? new Object[0] : args;

                    if (method.getDeclaringClass() == Object.class) {
                        return invokeTarget(target, method, values);
                    }

                    System.out.println("ADVICE event=order.place args="
                            + safeArguments(method, values));

                    try {
                        Object result =
                                invokeTarget(target, method, values);
                        System.out.println("ADVICE status=SUCCESS");
                        return result;
                    } catch (Throwable error) {
                        String category =
                                error instanceof IllegalArgumentException
                                ? "VALIDATION" : "OTHER";
                        System.out.println(
                                "ADVICE status=ERROR category=" + category);
                        throw error;
                    }
                });
    }

    public static void main(String[] args) {
        Checkout checkout = instrument(new CheckoutImpl());

        System.out.println("CALLER " + checkout.placeOrder(
                "demo-token", "demo-address", Channel.WEB, 1200));

        try {
            checkout.placeOrder(
                    "demo-token-2", "demo-address-2",
                    Channel.MOBILE, -1);
        } catch (IllegalArgumentException error) {
            System.out.println("CALLER validation error");
        }
    }
}
~~~

Compile and run with JDK 17+:

~~~bash
javac SafeAdviceLoggingDemo.java
java SafeAdviceLoggingDemo
~~~

Exact stdout:

~~~text
ADVICE event=order.place args=p0=<REDACTED>,p1=<REDACTED>,p2=WEB,p3=<OMITTED>
BUSINESS processed
ADVICE status=SUCCESS
CALLER ACCEPTED
ADVICE event=order.place args=p0=<REDACTED>,p1=<REDACTED>,p2=MOBILE,p3=<OMITTED>
ADVICE status=ERROR category=VALIDATION
CALLER validation error
~~~

### 7.1. Why Is This an Example of Minimal Collection?

**First**, `sessionToken` and `shippingAddress` at positions 0 and 1 are never converted to strings. Advice outputs only the fixed label `<REDACTED>`; it does not substring input, log length, or compute hashes.

**Second**, `channel` is an enum with a known set of values; the code calls `name()` only when the annotation permits **and** the actual value belongs to that enum. A `String` parameter carrying the same annotation would not be printed thanks to the restrictive type check.

**Third**, `totalCents` lacks `@SafeToLog`, so the log reports only `p3=<OMITTED>`; it does not assume every integer is safe. Depending on the system, monetary amounts can be sensitive business data.

**Fourth**, advice logs `SUCCESS` or `ERROR category=VALIDATION` rather than printing the result, error message, and stack trace. The business error propagates as before; hiding information in logs **does not mean altering the exception received by the caller**.

**Fifth**, annotations are read from the `Method` of the `Checkout` interface supplied by the dynamic proxy. In the example, annotations are declared **directly on the interface parameters**. Parameter annotations on an interface cannot be assumed to appear on the `Method` of the implementation class if reflection is read at a different point. A real AOP mechanism must specify precisely **which signature is read for classification**.

### 7.2. Limitations That Must Not Be Ignored

- Dynamic proxy intercepts only calls **through the proxy**. Direct calls `new CheckoutImpl().placeOrder(...)` do not run the demo advice. This changes measurement scope and **does not prove other paths are safe to log**.
- Values `"demo-token"` and `"demo-address"` are **fake data** in illustrative code, not real secrets.
- If a developer omits annotations or adds a new parameter, the policy **drops the value by default**; that is the desired behavior.
- Annotations are **classification signals**, not legal compliance checks or guarantees that a field is truly safe. Review and testing remain essential.
- The example omits asynchronous loggers, metric backends, audit stores, and retention policies. Those must be implemented per the real environment.
- Systems may have additional logging paths from HTTP libraries, ORMs, exception handlers, request filters, or profilers independent of advice. Guarantees inside advice alone **do not guarantee the whole application never stores secrets**.

## 8. Receiving Data by Advice Kind Without Leaking Secrets

### 8.1. Before Advice

Before advice typically sees `args` prior to invoking business logic. It fits logging **safe event names**, argument count if needed, correlation IDs, or start timestamps. However, **no result exists yet**; never log `success=true` here simply because the method was called.

One risk is printing **all input parameters** before even knowing whether the method is permitted to run. Malicious users may try to inject sensitive data or log-injection strings into arguments.

### 8.2. After-Returning Advice

This kind can receive the **return value** in addition to `args`. Results can be even more sensitive than inputs: profile details, newly issued access tokens, financial data, or search results. If the goal is merely counting successes, log `outcome=SUCCESS` rather than serializing the response.

Do not assume a return value is "safe because it is approved output." It may belong to a higher privilege level than the log store.

### 8.3. After-Throwing Advice

Exceptions can contain inputs in messages, suppressed exceptions, cause chains, and stack traces. A general error-logging point should classify by **approved error codes**; transmit messages and traces only to destinations with commensurate protection when justified and governed by clear policy.

If advice catches errors solely to log, it should normally **preserve the original exception**; do not turn a failure path into success just to keep errors out of logs.

### 8.4. Around Advice

Around advice can read `args`, proceed, alter parameters, alter results, or short-circuit if supported by the model. It must avoid:

- Copying all `args` and keeping them in closures/queues longer than required.
- Logging raw `args` before proceeding and raw results after returning.
- Calling `toString()` or broad serializers inside `finally`.
- Returning masked content **to the caller** just to mask logs, breaking business contracts.
- Calling `proceed` multiple times and repeating side effects just to gather extra data.

**Masking data when emitting observation events** must be kept separate from **business data forwarded onward**. Do not alter tokens or addresses needed by business logic just to make logs safe.

## 9. Structured Data: A Better Target Than Free-Form Text

A useful structured event might look like:

~~~text
event_name: order.place
component: checkout
outcome: VALIDATION_ERROR
channel: MOBILE
duration_bucket: UNDER_50_MS
trace_id: an approved random correlation identifier
~~~

These values are examples of a **pre-designed event schema**, not real user data. Structured data helps because:

- Each field has a clear description, type, boundary, and policy.
- Fields can be constrained to approved enums or value ranges.
- Absence of sensitive fields is easy to test.
- Distinct retention periods and access rights can apply per event type.
- Reduces temptation to concatenate free-form payloads into a large, hard-to-control string.

Even trace IDs or business object codes can **help correlate an individual's activity**. Evaluate them by purpose and scope; "not a password" does not mean "not sensitive".

### 9.1. High Cardinality Is Also a Risk

Putting emails, user IDs, account numbers, request bodies, or tokens into **metric labels** generates vast numbers of distinct string values, overloading storage and leaking data into the metrics system. To analyze error rates or latency, normally use **bounded** labels such as operation name, status, and cause group—not personal identifiers as labels.

### 9.2. Preventing Log Injection

If an externally provided string must genuinely be recorded, block or escape according to the sink format: newlines, carriage returns, delimiters, control characters, and structures capable of breaking log formats. Prefer structured logging APIs with proper escaping, size limits, and approved schemas.

Format sanitization does **not** replace sensitivity classification. A token safely escaped against log injection is still a leaked token if logged verbatim.

## 10. Limits on Lifetimes and Storage Locations

### 10.1. Right Inside Advice Memory

Do not store references to entire `args`, `target`, `this`, or responses in a long-lived queue when only three safe fields are needed. For asynchronous logging, create a **small, immutable, filtered event**, rather than passing whole objects and formatting in the consumer.

Copying arrays with `args.clone()` is a **shallow copy**: objects inside remain shared. If mutable contents change, an event formatted later may reflect a different moment and leak unexpected data.

### 10.2. In Transit

Log/trace/audit channels need confidentiality and integrity protection in transit, accurate endpoint configuration, and least-privilege credentials. Ensure third-party collection systems are approved before sending data; a telemetry SDK is not implicitly authorized to receive all payloads.

### 10.3. At Rest and Access

- Role-based access control, restricting who can query logs.
- Retention and deletion mechanisms matching applicable policies and regulations.
- Review data in backups, secondary stores, exports, and test environments.
- Protect permissions to view, share, download, search, and correlate events.
- Verify log/trace vendors align with actual data classifications.
- Record and audit access to sensitive logs if required.

**Encryption at rest** is important, yet does not permit arbitrary collection. Unnecessary sensitive data should still be dropped **before** reaching storage.

## 11. Testing to Prove No Leaks Through Advice

A good test must use **fake canary values** that are easy to search for, such as a string like `CANARY_DO_NOT_RECORD_123` placed in parameters classified as sensitive. Run all paths and verify that the canary string appears nowhere in any event/trace/metric captured by the test harness.

Test:

1. **Success:** successful calls never print tokens, personal data, request bodies, or sensitive responses.
2. **Validation failure:** bad inputs are not copied verbatim into exception logs.
3. **Backend failure:** errors from libraries or method bodies do not cause advice to accidentally print messages containing sensitive data.
4. **New parameters:** adding an unclassified field drops it by default.
5. **Nested objects:** `CustomerRequest` containing secrets is not serialized as a whole object.
6. **`null`, arrays, collections, varargs, generics:** traversal remains safe when data types vary.
7. **Overloads:** signatures sharing a name do not misread annotation metadata or parameter indices.
8. **Interfaces/overrides/proxies:** code reads annotations from the designed `Method`; implementation methods are not assumed to inherit interface parameter annotations.
9. **After returning / throwing / finally:** results and error messages are not leaked across multi-stage advice.
10. **Multiple advice:** outer and inner layers do not create an extra raw copy of `args` where one filters and another logs everything.
11. **Dynamic sampling / debug levels:** turning up verbosity still must not emit secrets.
12. **Async logging:** queues/final events already hold safe data, with no sensitive objects queued awaiting formatting.
13. **Metrics/tracing:** labels/attributes and baggage contain no payloads.
14. **Sinks:** console, files, collectors, exporters, error reporters, and backups are checked within observable scope.
15. **Performance:** classification and event creation are fast enough; advice causes no reentrancy, deadlocks, or excessive contention.

**Negative assertion check:** `assert(!capturedOutput.contains(canary))` across all observable destinations in the test. Also verify **permitted events still appear**, avoiding being "safe" by disabling mandatory auditing altogether.

Never put real secrets into tests. Fake canaries with recognizable patterns catch leaks without creating a real breach.

## 12. Design Scenario: One Method, Three Different Needs

Suppose business operation `registerAccount(email, password, consent)` has three teams wanting to use the same join point.

**Operations team** needs success rate and latency. A suitable event could be `event=account.register`, `outcome=SUCCESS/ERROR`, `duration_ms`. Neither email nor password is needed.

**Security team** needs to detect suspicious registrations. It may need verification status, reason codes, and normalized fraud signals; if an identifier is needed for investigation, it must use approved methods and controlled audit stores rather than broadcasting emails/passwords into application logs.

**Product team** needs to analyze consent choices. Approved, aggregated boolean/enum values might be needed, yet collection purpose, notice, privacy, and retention limits must be assessed. Do not infer "since we have `args`, send all `args` to analytics".

**Scenario conclusion:** one join point can serve multiple goals, yet **each goal needs its own collection schema**. Merging requirements into "log everything" raises risk without necessarily improving analytics.

## 13. Common Mistakes and Fixes

| Mistake | Consequence | Better Approach |
| --- | --- | --- |
| Logging all `args` | Leaks tokens, PII, nested payloads | Omit by default; allowlist minimal fields |
| Logging every `target.toString()` | Leaks object state and internal details | Log approved operation names / target categories |
| Assuming a `String` named `message` is safe | Field name guarantees no semantics | Classify per business contract |
| Relying solely on a denylist for `password` | Misses other names and nested fields | Default-deny and schema reviews |
| Using plain hashes of emails/tokens | Vulnerable to guessing and long-term linking | Omit or use approved protection mechanisms |
| Masking with regex after emitting logs | Raw copy may have hit multiple sinks | Transform before emitting events |
| Logging exception messages in `catch` | Messages may echo sensitive inputs | Safe error codes; inspect exception details separately |
| Printing results from after advice | Responses may hold sensitive data | Log status or aggregated counts |
| Believing disabled DEBUG prevents risk | Other exporters/queues/sinks exist | Enforce limits at the collection source |
| Dropping mandatory audits to avoid logs | Loss of security trail | Controlled minimal audit schema |
| Using all IDs as metric labels | High cardinality and identity leakage | Finite status/operation-name groups |
| Wrapping a proxy and assuming full coverage | Direct/self-calls can bypass proxy | Verify weaving scope and all mandatory points |
| Saving `args` for async formatters | Retains sensitive references; data mutates | Build filtered, immutable events right in advice |
| Using annotations without tests | Metadata may live on a different signature | Confirm `Method` source and default policies |

## 14. Checklist Before Putting Data-Collecting Advice into Production

- [ ] Identify a **legitimate purpose** for every field in an event.
- [ ] Pick the right **join point/pointcut**, avoiding overly broad scope just for convenience.
- [ ] Know what `args`, `this`, `target`, `result`, and `exception` actually represent at that point kind.
- [ ] Have a classification table and **default-deny** for unapproved parameters.
- [ ] Never print secrets/tokens/passwords or sensitive payloads, including on error paths.
- [ ] Never call `toString()` or serializers on arbitrary objects.
- [ ] If using annotations, verify metadata across interfaces/methods/parameters and inheritance/overrides.
- [ ] Emit only **small, schema-defined, filtered** events; never pass raw `args` to queues.
- [ ] Bound dynamic field sizes, escape safely, and avoid unbounded metric label cardinality.
- [ ] Ensure correlation IDs or substitute identifiers comply with privacy policies.
- [ ] Enforce access control, encryption, and retention on sinks and third parties.
- [ ] Run canary tests across success, failure, debug, async, and multi-advice compositions.
- [ ] Keep mandatory audits working with **approved minimal data**.
- [ ] Ensure advice does not alter results, exceptions, or business side effects just to change logs.
- [ ] Re-evaluate periodically when adding parameters or expanding schemas.

## 15. Self-Check Questions

**Question 1.** An advice can access `Object[] args`. Should it log `Arrays.deepToString(args)` by default for easier debugging?

**Answer:** no. That can serialize sensitive data or nested objects. Allowlist fields classified as safe, typically keeping only operation name and status.

**Question 2.** If an account number is replaced with an unkeyed SHA-256 hash and logged, is the data guaranteed anonymous?

**Answer:** no. Data with a bounded value space is susceptible to dictionary attacks; hashes also enable linking across events. Prefer omission, or approved pseudonymization/hashing with proper key management and lifecycles.

**Question 3.** If after-returning advice receives a response object, can it be considered safe because it is server-generated data?

**Answer:** no. Responses can contain private info, tokens, or trade secrets. Log only approved metadata/summary outcomes.

**Question 4.** If a method is named `getCustomer`, should we log `customerId` to measure per-customer latency?

**Answer:** normally do not put customer IDs into metric labels; cardinality is high and it leaks associations. Use operation name, status, and duration histograms; if correlation is required in a separate channel, design it with strict controls.

**Question 5.** A parameter carries `@SafeToLog`; can we call `String.valueOf(value)` on it even if it is an arbitrary object?

**Answer:** no. Annotations do not replace verifying value type and meaning. The Java example restricts output to the `Channel` enum; arbitrary objects remain omitted.

**Question 6.** If proxy advice does not log tokens, does that mean there is no token-leakage risk anywhere in the application?

**Answer:** no. HTTP logging, exception formatters, trace exporters, ORMs, profilers, or calls bypassing the proxy can still capture them. Control across the **entire data flow**.

**Question 7.** A mandatory audit needs to know who performed an action. Should all auditing be turned off to avoid storing PII?

**Answer:** no. Distinguish routine diagnostic logs from controlled audits; audits should use only authenticated identities and minimal policy-approved fields, with explicit access control and retention.

## 16. References

- [OWASP Logging Cheat Sheet – Data to exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): classifies data categories that generally should not be logged verbatim, protecting transit/storage, and preventing log injection.
- [OWASP Secure Logging Benchmark](https://owasp.github.io/www-project-secure-logging-benchmark/): real-world risks when authentication and personal data enter logs.
- [Java SE 17 – Executable.getParameterAnnotations()](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Executable.html#getParameterAnnotations()): reading annotations of each parameter in declaration order.
- [Java SE 17 – Dynamic Proxy](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Proxy.html): proxy classes and call forwarding via `InvocationHandler`.

**Takeaway:** Just because an advice receives arguments does not mean it is allowed to **collect all arguments**. Pick the right join point, understand the context, omit raw data by default, emit only classified minimal events, and test multiple logging paths to prevent leaks. Good observability is observing **enough to operate properly**, not collecting as much as possible.
