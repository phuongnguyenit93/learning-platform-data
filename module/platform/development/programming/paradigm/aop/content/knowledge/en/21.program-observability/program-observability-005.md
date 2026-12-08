# Redacting Sensitive Data and Bounding Parameter Sizes in Aspects (AOP)

## 1. Objectives

When using **Aspect-Oriented Programming (AOP)** for program observation, advice can see the called method, argument list, return value, exceptions, and execution time. Intercepting across many call sites is great for logging, tracing, and performance metrics, yet it also creates a centralized leak vector: a single interceptor logging all arguments can push passwords, access tokens, personal data, or large payloads into logging systems.

This lesson shows how to design a **safe observation policy at the AOP layer**: classifying arguments, masking or omitting sensitive data, allowing only approved fields, bounding size before constructing records, and verifying both the data and the observation pipeline.

Expected outcomes:

- Know **what to hide, where to hide it, and when** in the around/before/after advice lifecycle.
- Distinguish ***redact*** (replace with a marker), ***omit*** (do not emit), ***truncate*** (cut within a budget), and ***aggregate*** (emit summary metadata only).
- Enforce budgets by **argument count**, **UTF-8 bytes per value**, **total bytes per event**, nesting depth, and item count.
- Avoid invoking `toString()`, serializers, formatters, or code with side effects on arbitrary objects solely to produce logs.
- Handle log injection, telemetry errors, business exceptions, and accidental leakage through other observation channels.

The focus is **general AOP**, applicable to proxy interception, weaving, or equivalent interceptors. Interception details vary by implementation technique, while data-protection and resource-bounding principles remain constant.

## 2. Why Does AOP Observation Easily Leak Data?

A seemingly ordinary call:

```java
paymentService.charge(cardNumber, securityCode, amount, customerProfile);
```

If advice logs `Arrays.toString(args)` or converts all arguments to JSON, it can send card numbers, security codes, and customer details into logs. Logs are often copied across multiple hops: console, files, collectors, queues, storage backends, dashboards, and incident-support exports. Each hop has its own access policies, retention periods, and backup systems.

Risks are not limited to passwords. Review by business context:

| Data Category | Examples | Default Handling |
|---|---|---|
| Authentication secrets | Passwords, API keys, access/refresh tokens, session cookies | **Do not log value**; redact or omit |
| Personal data | Email, phone number, address, customer profile | Omit or emit an approved minimal form |
| Financial/health data or private records | Account numbers, medical records, government IDs | Keep out of general logs |
| User content | Messages, free-form text input, forms, URLs with secret query params | Hidden by default; emit only reviewed fields |
| Large payloads | Files, byte arrays, images, deep JSON, long collections | Summary metadata and count/size limits |
| Low-sensitivity operational info | Fixed operation names, approved status flags, internal error codes | Can be allowlisted and strictly bounded |

Sensitivity cannot be determined by data type alone: the same `String` can be status `"APPROVED"` or a token. Variable names like `password` are also insufficient: parameter names may be absent from bytecode, renamed, or nested inside a DTO. Regexes matching `password|token|secret` can assist as a secondary check, yet cannot serve as the primary defense.

**Priority principle:** *do not emit unapproved data*. Field-name redaction is an extra layer, whereas an **allowlist** per observation contract blocks new fields not yet listed on a blacklist.

## 3. AOP Interception Points and Safe Data Flow

In AOP, a **join point** is an execution point the tool's model can observe/intercept; a **pointcut** selects join points; **advice** is additional behavior running before, after, or around that point.

A clear allocation of responsibilities:

```text
Business call
    |
    v
Around advice
    |-- Identify method / observation contract
    |-- Classify each argument (metadata, annotations, allowlist)
    |-- Redact / omit before converting to strings
    |-- Bound length, item count, and total record size
    |-- Escape control characters, prepare safe event
    |-- Send event to observation sink
    |
    +--> proceed / invoke target method
    |       |
    |       +--> return result or throw exception
    |
    +-- Record safe status / duration
    +-- Return original result or rethrow original exception
```

The critical point is **filtering before converting or serializing**, rather than recording raw data first and trying to scrub it later at the collector. Once a secret has been printed to stdout or an intermediate buffer, downstream scrubbing cannot recall every copy.

A well-structured interceptor should separate at least three responsibilities:

1. **Classification policy:** which fields/arguments are permitted for observation? Do scope and data states vary by environment or use case?
2. **Safe value renderer:** how permitted values are formatted, with escaping and resource quotas.
3. **Event writer:** emits fixed-size records, avoids duplication, and manages telemetry system errors.

The classifier should default to `HIDDEN` when type, name, annotation, or structure is unknown. When multiple rules apply, **sensitive/deny** rules must override allow rules.

## 4. Four Handling Strategies and When to Use Them

### 4.1. Omit: Do Not Emit the Value

For tokens, arbitrary payloads, files, or unclassified objects, emit only the operation name and status. For example:

```text
operation=payment.authorize outcome=success duration_ms=18
```

If you need to know whether an argument was supplied, use an approved boolean flag such as `hasAttachment=true`; sometimes even the presence, length, or frequency of data is sensitive, so do not emit metadata automatically.

### 4.2. Redact: Replace the Value with a Safe Marker

For example: `arg0=[REDACTED]`. This marker confirms the field was masked without revealing the original string. Avoid keeping the last four digits, token prefixes/suffixes, email domains, or matching regexes without explicit requirements and data-linkage risk reviews.

For nested objects, redacting at the **source field** is safer than serializing the entire object and substituting substrings. JSON built prior to masking may already place secrets in memory or intermediate events.

### 4.3. Truncate: Bound Permitted Values

Truncation is meaningful **only for data already classified as observable**. A token truncated to 20 bytes can still leak the token; **truncation does not replace redaction**.

An explicit limit specifies: maximum byte count, whether counted before or after escaping, whether the truncation marker counts toward the budget, and whether splitting mid-Unicode character is prevented. In Java:

- `String.length()` counts **UTF-16 code units**, which is neither Unicode code points nor UTF-8 bytes.
- An emoji commonly occupies **two UTF-16 code units and four UTF-8 bytes**.
- Escaping a newline `\n` into two visible characters `\\n` makes the output larger than the input.
- Reserve space for a truncation marker such as `…` (three UTF-8 bytes) if the marker is included in the budget.

If the limit applies to the post-encoding payload or storage backend, measure **bytes of the final representation**. If using JSON, quotes, backslashes, field names, and metadata also consume bytes.

### 4.4. Aggregate: Record Summary Metadata

For `byte[]`, collections, or large DTOs, usually only data type, operation code, bucketed item count, or validation status is needed. Examples: `attachment_present=true` or `batch_size_bucket=100-999`. Avoid calling `collection.toString()` or traversing an entire structure just to grab a prefix if safe summary information can be obtained instead.

Hashing does not automatically anonymize data: small-domain values, emails, or customer IDs can be guessed with dictionary attacks; stable hashes also allow correlating activity across requests. Only use identifying hashes/HMACs when there is an approved purpose, key management, and clear expiration policy.

## 5. Establishing an Observation Budget

Size limits must be enforced at **multiple levels**, because truncating individual strings is insufficient:

| Level | Measure | Cases to Avoid |
|---|---|---|
| Join point selection | Instrument only necessary methods | Logging every getter, loop, hot helper |
| Parameter count | Process only the first N or selected positions | Methods with dozens of fields |
| Data type | Accept only approved scalar types | Serializers walking large objects |
| Strings | Byte limit on escaped representation | Multi-byte Unicode strings or control characters |
| Collections/arrays | Bound item count; do not recurse by default | Infinite iterators, huge collections |
| Nesting depth | Maximum threshold (usually choose not to traverse) | Circular structures, infinite recursion |
| Whole event | Byte limit including labels/delimiters | Many small strings adding up too large |
| Whole system | Sampling, rate limits, quotas, backpressure | Log/trace storms, clogged collectors |

The numbers below **are design examples only**, not a universal standard: at most 4 arguments, 24 UTF-8 bytes per escaped string, and 192 bytes per message. Choose practical limits based on traceability needs, storage cost, legal constraints, and operational load.

The resource-safety condition is limiting **before** performing expensive operations. Calling `serialize(object)` and then `substring(0, 100)` may have already consumed heavy CPU/RAM and scanned sensitive data. For very large input strings, the formatter should process code point by code point and stop once the budget is exhausted, rather than building an escaped copy of the entire string.

## 6. Runnable Java 17 Example: Interceptor with Default-Hidden Policy

This example uses a **JDK dynamic proxy** to represent an around interceptor on calls passing through the `Operation` interface. This is a proxy-based AOP mechanism for a specific scope:

- `@Sensitive` marks parameters to redact, taking highest priority.
- `@Visible` permits display **only when the runtime argument is actually a `String`**. Values are escaped and bounded to 24 UTF-8 bytes.
- Other parameters stay `[HIDDEN]`, without calling `toString()`.
- At most 4 arguments are inspected; final output is bounded to 192 bytes. Code iterates by code point so valid surrogate pairs are never split.
- The interceptor invokes the target method and rethrows the original cause if `Method.invoke` wraps errors in `InvocationTargetException`.

Save the program as **SafeAspectDemo.java**:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Parameter;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;

public class SafeAspectDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.PARAMETER)
    public @interface Sensitive {}

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.PARAMETER)
    public @interface Visible {}

    public interface Operation {
        String execute(@Sensitive String password,
                       @Visible String action,
                       @Visible String message,
                       Object body);
    }

    static String limit(String text, int maxBytes, boolean escape) {
        StringBuilder out = new StringBuilder();
        int used = 0;
        for (int offset = 0; offset < text.length();) {
            int cp = text.codePointAt(offset);
            int next = offset + Character.charCount(cp);
            String piece = new String(Character.toChars(cp));
            if (escape) {
                if (cp == '\n') piece = "\\n";
                else if (cp == '\r') piece = "\\r";
                else if (cp == '\t') piece = "\\t";
                else if (cp == '\\') piece = "\\\\";
                else if (cp == '"') piece = "\\\"";
                else if (Character.isISOControl(cp) || cp == 0x2028 || cp == 0x2029) {
                    piece = String.format("\\u%04X", cp);
                }
            }
            int needed = piece.getBytes(StandardCharsets.UTF_8).length;
            int marker = next < text.length() ? 3 : 0;
            if (used + needed + marker > maxBytes) {
                out.append('…');
                return out.toString();
            }
            out.append(piece);
            used += needed;
            offset = next;
        }
        return out.toString();
    }

    static String audit(Method method, Object[] arguments) {
        Object[] args = arguments == null ? new Object[0] : arguments;
        Parameter[] params = method.getParameters();
        StringBuilder line = new StringBuilder("call ")
                .append(limit(method.getName(), 32, false)).append('(');
        int shown = Math.min(args.length, 4);
        for (int i = 0; i < shown; i++) {
            if (i > 0) line.append(", ");
            line.append("arg").append(i).append('=');
            if (params[i].isAnnotationPresent(Sensitive.class)) {
                line.append("[REDACTED]");
            } else if (params[i].isAnnotationPresent(Visible.class)
                    && args[i] instanceof String text) {
                line.append('"').append(limit(text, 24, true)).append('"');
            } else {
                line.append("[HIDDEN]");
            }
        }
        if (args.length > shown) line.append(", ... omitted=").append(args.length - shown);
        line.append(')');
        return limit(line.toString(), 192, false);
    }

    public static void main(String[] ignored) {
        Operation implementation = (password, action, message, body) -> "SUCCESS";
        Operation proxied = (Operation) Proxy.newProxyInstance(
                Operation.class.getClassLoader(),
                new Class<?>[] {Operation.class},
                (proxy, method, args) -> {
                    System.out.println(audit(method, args));
                    try {
                        return method.invoke(implementation, args);
                    } catch (InvocationTargetException ex) {
                        throw ex.getCause();
                    }
                });

        System.out.println(proxied.execute(
                "pass-123", "CREATE", "hello\nabcdefghijklmnopqrstuvw", new Object()));
    }
}
```

Compile and run with Java 17 or a newer compatible version:

```bash
javac --release 17 -encoding UTF-8 SafeAspectDemo.java
java SafeAspectDemo
```

**Verified output:**

```text
call execute(arg0=[REDACTED], arg1="CREATE", arg2="hello\nabcdefghijklmn…", arg3=[HIDDEN])
SUCCESS
```

Output explanation:

1. `arg0` carries `@Sensitive`, so `pass-123` is not emitted.
2. `arg1` is permitted for observation and small; `CREATE` is emitted.
3. `arg2` contains a newline: the formatter converts the real newline into two characters `\n`, truncating within the 24-byte budget **including** the `…` marker.
4. `arg3` is an unpermitted `Object` and is not converted to a string.
5. The business function still returns `SUCCESS`; the observational interceptor does not alter the arguments received by the target method.

**Scope of the example:** `@Visible` is an assertion made by the code author, not an automated verification that data is non-sensitive. Accidentally placing the annotation on a parameter containing a secret can still leak content. The proxy mechanism only intercepts calls **through the proxy** and interface methods; it does not automatically intercept internal calls. The example does not demonstrate a production collector, latency measurement, or async lifecycles. A real system requires centrally managed policies and regular audits.

The event-level `limit(..., escape=false)` assumes embedded value segments have already passed through a safe renderer. Therefore **never** take arbitrary strings from exceptions, objects, or requests, concatenate them directly into an event, and rely solely on this total truncation function. In the demo, dynamic user data sources must pass through `limit(..., escape=true)` before entering the event. A production implementation should build events from strongly typed fields and serialize once with the destination store's safe formatter.

## 7. When Parameters Are DTOs, Maps, Lists, Arrays, or Nested Objects

A common mistake is putting `@Sensitive` on a few fields while still calling a serializer to render the whole object. DTOs may contain new fields, computed getters, circular references, lazily-loaded values, or references to credentials. Even annotations can differ across fields, getters, constructor parameters, and interfaces; do not assume one annotation follows every access path.

Sound policy:

- **Omit whole objects by default.** If details are needed, declare an allowlist of field paths such as `command.kind` or `request.region`, and read via checked accessors.
- **Do not walk arbitrary graphs.** Bound depth, item count, time, total bytes, and visited references; avoid cycles.
- **Do not invoke getters just for observation.** Getters may read I/O, load data, throw errors, mutate state, or trigger additional instrumented join points.
- **Do not Base64-encode binary data for logging.** Base64 increases size while retaining the original data.
- **Do not let polymorphic serializers decide which classes to instantiate/read.** Process only approved types to avoid diving into foreign objects.
- **Handle null and missing data:** decide whether `missing`/`null` status may be logged. In some use cases, the mere presence of a field reveals data.

For example, given a payload with `userId`, `status`, `accessToken`, and `metadata`: emit only `operation`, a status from a fixed approved set, and possibly processing duration. Do not copy the entire object and mask only `accessToken`, because other fields might also receive secrets in the future.

If a recursive renderer is genuinely needed, enforce explicit budgets proven against malicious inputs: `maxDepth`, `maxNodes`, `maxCollectionItems`, `maxTotalBytes`, cycle detection, CPU timeout/budget, and fail-closed on unsupported types. Traversing up to a limit and then slicing the final string is too late.

## 8. Policies by Method, Parameter, and Return Value

The AOP layer should explicitly describe where data emission is allowed. Common options:

**Allowlist by method and position.** Use metadata mapping join points to approved argument positions; safer than global matching by variable name. In Java, `Method.getParameters()` can inspect runtime parameter annotations. However, `Parameter.getName()` is not guaranteed to hold source names unless compiled with `-parameters`; use indices or stable metadata when accuracy is needed.

**Annotations.** Sensitive/observable markers can be placed on parameters or properties. Annotations only take effect where the tool reads them: an annotation on an interface does not necessarily appear on the implementation and vice versa. When metadata is missing or policies conflict, choose `HIDDEN`.

**Types and schemas.** An approved status enum is safer to observe than a raw `String`; a very high-cardinality ID can drive up metric costs or enable user correlation. Not every loggable piece of data is appropriate as a metric label.

**Return values.** Apply a **separate** policy to return values. Avoid post-method advice like `logger.info("result={}", result)`: the value might be a token, DTO, or large payload, and `toString()` can trigger unintended behavior. Usually emit only `outcome=success`, approved counts, or error categories.

**Exceptions.** `Throwable.getMessage()` may contain SQL queries, URLs, user info, or arguments. Stack traces may expose filenames, paths, inputs, and contextual data in suppressed exceptions. Restrict output to classified error types, standardized error codes, and dedicated stack-trace policies; do not print entire exception objects by default.

## 9. Escaping Data to Prevent Log Forging

Removing secrets is not enough. An allowed value can still contain characters that break event structure:

```text
hello
2026-10-20 ERROR login failed
```

Printing the two-line value verbatim lets readers or parsers interpret the second line as a separate system event (**log injection**). Escape control characters, delimiters, and special characters of the target format. For JSON, prefer a safely configured JSON serializer over **already-classified** fields; never concatenate raw quotes and commas yourself.

A reliable pipeline:

```text
original argument
    -> classify (deny/allow)
    -> extract only allowed scalar
    -> normalize/escape for target format
    -> enforce field byte budget
    -> build structured event with bounded fields
    -> enforce entire event budget
    -> publish through controlled sink
```

If limits apply to JSON or a specific protocol, count bytes **after final serialization** or use a quota-enforcing writer during encoding. Do not assume one visible character equals one byte. Avoid blindly slicing inside an escape sequence or between UTF-8 bytes; cut at code point/field boundaries and append a valid marker.

## 10. Advice Must Preserve Business Behavior

Logging is auxiliary work. Observation interceptors must avoid altering correctness:

- **Never mutate original args to redact.** Build a safe representation *solely for telemetry*; replacing a password argument with `[REDACTED]` before calling `proceed` breaks business behavior.
- **Never call the target method twice.** In around advice, ensure exactly one invocation on normal paths; never retry just because logging failed.
- **Never let logging errors mask the original exception.** Have an isolation policy between exporter/sanitizer errors and the application. If policy mandates required telemetry, business-flow changes must be explicitly designed and documented.
- **Never call `toString()` on unfamiliar parameters.** `toString()` is user code that can be expensive, have side effects, or accidentally print sensitive fields.
- **Never queue references to live args in telemetry queues.** An asynchronous appender serializing objects after advice returns may see mutated values or pin a large object graph in memory. Push **filtered, bounded snapshots** into the queue.
- **Never assume all calls are synchronous.** With futures, callbacks, or streams, the observed return may only be a handle; advice recording "success" upon handle return does not mean work completed.

If the sink itself is overloaded, apply predictable load-shedding (sampling, drop counters, bounded queues). Never block a waiting request indefinitely just to push a log into a full queue.

## 11. Common Failures and Fixes

| Symptom | Cause | Improvement |
|---|---|---|
| Logs contain credentials | Intercepting all args with a generic formatter | Fail-closed; render allowlist only, redact secrets |
| Token prefix retained after slicing | Treating truncation as a security measure | Omit or redact completely |
| Memory spikes on large payloads | Serializing everything before calling `substring` | Stop immediately inside renderer when budget is hit |
| Split log lines, forged levels | Failing to escape CR, LF, and delimiters | Escape with target format awareness before writing |
| Corrupted emojis/Unicode characters | Slicing by arbitrary UTF-16/raw byte indices | Cut on code-point boundaries or use bounded encoder |
| Logs leak error internals | Printing raw `exception.getMessage()`/stack traces | Classify error codes, scrub messages and traces |
| Privacy leak after adding new field | Blacklisting by field name | Deny-by-default and review schema changes |
| Corrupted business data | Redacting arguments passed into `proceed` directly | Create sanitized copies solely for telemetry |
| Log failure fails requests | Recorder throws exception inside advice | Isolate observation errors per policy |
| High CPU on hot paths | Instrumenting too many points + reflection/regex every call | Cache method policies, reduce cardinality/sampling |
| Logs contain whole object when sink runs late | Enqueueing live references | Capture safe, bounded values before enqueueing |

## 12. Testing: Treat Observation Output as an Attack Surface

Beyond functional tests, inspect data sent to **the actual sink the application uses**, including success logs, error logs, retry logs, trace attributes, and async events. Use a fake sink to collect events and assert contents:

1. **Secret canaries:** pass recognizable fake passwords/tokens; assert they **never** appear in any event, error log, exception rendering, or telemetry queue.
2. **New field:** add a sensitive property to a DTO; assert the renderer still defaults to `[HIDDEN]`.
3. **Huge string:** pass a multi-million-character string into an allowlisted parameter; verify output does not exceed byte quota and does not allocate giant copies.
4. **Unicode:** test ASCII, Vietnamese, emoji surrogate pairs, combining characters, and control-character-only strings; check UTF-8 output validity.
5. **Log injection:** include `\r`, `\n`, `\t`, quotes, backslashes, and Unicode line separators; events must remain structurally valid.
6. **Hostile object:** create an object whose `toString()` throws or increments a counter; assert the interceptor does not invoke it when the type is unapproved.
7. **Circular and huge collections:** renderer must not enter infinite recursion or unbounded traversal.
8. **Business failure:** method throws exception; advice does not mask the cause or inject sensitive values into the failure event.
9. **Observation failure:** sink throws or queue is full; business flow follows published policy.
10. **Total budget:** multiple arguments just under individual quotas still must not push the event past its overall cap.

Test **actual output bytes**, not just `String.length()`. If the sink uses JSON or extra escaping, test events post-serialization. For structured logs, ensure fixed field names and metadata do not break quotas; for metrics, ensure label value counts do not grow unboundedly.

## 13. Operations and Policy Governance

A good AOP policy does not end at the formatter. Keep rules consistent across environments and release versions:

- **Instrumentation points:** document pointcuts and protected join point types. Proxy-based interception may miss internal calls bypassing proxies; weaving has a different scope, so audit actual reach.
- **Debug access:** debug mode must not automatically disable redaction. Temporary elevation to view certain fields still needs strict controls and an audit trail.
- **Data map:** every logged field has an owner, purpose, sensitivity tier, and retention period. Schema or annotation changes must pass corresponding reviews.
- **Storage infrastructure protection:** access control, encryption, retention, deletion, quotas, and log-download controls remain mandatory even with a safe formatter.
- **Periodic audits:** use test/canary data and inspect real permitted samples; hunt for direct logging bypassing interceptors (manual loggers, libraries, frameworks, profilers, dumps).
- **Observe the defense itself:** count hidden/truncated values, dropped events, or exporter errors via aggregate metrics without putting raw data into metrics.

Some situations require deep investigation. Design dedicated collection channels with explicit authorization, scope, and time limits; do not turn general AOP logs into an all-input recording warehouse.

## 14. Checklist Before Shipping Advice to Production

- [ ] Allowlist defined per use case; missing metadata defaults to hidden.
- [ ] Secrets and private data omitted/redacted **before** serialization.
- [ ] Renderer does not call `toString()` or traverse unfamiliar objects.
- [ ] Budgets enforced per argument, total event, item count, depth, and emission rate.
- [ ] Limits measured in target-format bytes; Unicode/escape sequences never corrupted.
- [ ] Control characters cannot forge log lines or break JSON.
- [ ] Return values, exceptions, and async paths have dedicated policies.
- [ ] Advice preserves business args, return values, and exceptions.
- [ ] Tests cover secret canaries, huge payloads, hostile strings, interception scope, and sink failures.
- [ ] Sink and log store have appropriate access controls, retention, and quotas.

**Core takeaway:** AOP centralizes observation in one place, so mistakes there affect many features simultaneously. Treat join-point data as **untrusted and potentially sensitive**; emit only approved fields, mask secrets before conversion, enforce byte/resource budgets at every step, and never alter business behavior.