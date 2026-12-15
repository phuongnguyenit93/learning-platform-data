# Avoiding Using the Stack as a Business Contract

StackWalker was added in Java 9 to read the stack frames of the current thread in a controlled manner. This API is useful for logging, tracing, diagnostics, and developer tooling. However, a stack trace describes the execution path at a single moment in time; it is not a stable application contract.

Do not use class names, method names, frame positions, or stack depth to decide access permissions, tenant selection, business pricing, processing workflows, user identity, or API outcomes. Those decisions must rely on explicitly passed data and policies.

## 1. What Is StackWalker For?

StackWalker provides a way to walk the stack frames of the calling thread. Each frame describes an active method and can supply information such as:

- Name of the class declaring the method.
- Method name.
- Source file name, if available.
- Line number, if the runtime has the information.
- Native method status.
- Class object, if the walker was created with the option to retain class references.

Example initializing a default walker:

~~~java
StackWalker walker = StackWalker.getInstance();
~~~

Traversing a few frames for logging:

~~~java
walker.forEach(frame ->
        System.out.println(
                frame.getClassName() + "#" + frame.getMethodName()
        )
);
~~~

StackWalker only inspects the stack of the current thread at the time of the call. It is not an API for reading another thread's stack or reconstructing the full execution history of the application.

## 2. Why Is the Stack Not a Business Contract?

Stack frames are an implementation detail. Stack structure can change when code is refactored, methods are extracted, helpers are merged, proxies are added, frameworks change, lambdas are introduced, or internal call patterns shift.

For example, an API initially invoked directly:

~~~java
reportService.export(report);
~~~

Later the application adds an orchestration layer:

~~~java
requestFacade.export(report);
~~~

If business logic inspects the caller name or frame position to decide who is allowed to export, a single architectural change can alter behavior unexpectedly.

Other factors also make the stack unstable:

- Frameworks may insert proxies, interceptors, dispatchers, or wrappers.
- Reflection and method handles can produce frames that are filtered or shown depending on configuration.
- Lambdas and hidden classes can make class names or stack shapes differ from the source code.
- Refactoring changes the number of call layers and stack depth.
- Runtime optimizations can alter how methods execute; do not depend on a specific stack shape to define business behavior.

StackWalker is suited for answering diagnostic questions like "which call path led to this log?". It is not suited for answering business questions like "does this user have admin privileges?" or "which tenant does this request belong to?".

## 3. Decisions That Must Not Be Inferred from the Stack

Do not use stack frames as a source of authentication or authorization:

~~~java
// Do not use caller name to grant permissions.
if (StackWalker.getInstance().getCallerClass().getName()
        .contains("Admin")) {
    allowSensitiveOperation();
}
~~~

A class name does not prove the caller's identity or authority. Classes can be renamed, invoked via proxies, or reached through another call path.

Do not use the stack to select a tenant:

~~~java
// Do not infer tenant from package or class names on the stack.
String tenant = inferTenantFromCaller();
~~~

The tenant must come from a verified context validated according to the request contract.

Do not use the stack to determine pricing, transaction state, quota limits, or API type. That data belongs in parameters, business context, or controlled policy services.

A useful rule of thumb: if a decision must remain correct after renaming classes, moving methods, adding interceptors, or switching frameworks, that decision must not depend on the stack.

## 4. Passing Business Contracts via Explicit Data

Instead of inferring roles from the caller, pass verified information into the service:

~~~java
static void requireRole(Set<String> authenticatedRoles,
                        String requiredRole) {
    if (!authenticatedRoles.contains(requiredRole)) {
        throw new SecurityException("Required role is missing");
    }
}
~~~

In real applications, the role set must come from an authenticated principal or security context. Do not accept an arbitrary role string from the client and treat it as proof of authority.

Similarly, pass tenant or request context via a structured object:

~~~java
final class RequestContext {
    private final String tenantId;
    private final Set<String> roles;

    RequestContext(String tenantId, Set<String> roles) {
        this.tenantId = tenantId;
        this.roles = roles;
    }

    String tenantId() {
        return tenantId;
    }

    Set<String> roles() {
        return roles;
    }
}
~~~

The service can validate the context at a trust boundary and use it throughout business execution. StackWalker may still record the caller for diagnostics, without participating in allow-or-deny decisions.

## 5. Using getCallerClass for Its Intended Purpose

StackWalker provides the getCallerClass method to retrieve the caller's class under API semantics. To use the class object, the walker must be created with RETAIN_CLASS_REFERENCE:

~~~java
private static final StackWalker WALKER =
        StackWalker.getInstance(
                StackWalker.Option.RETAIN_CLASS_REFERENCE
        );

static Class<?> diagnosticCaller() {
    return WALKER.getCallerClass();
}
~~~

Without RETAIN_CLASS_REFERENCE enabled, obtaining the declaring class from StackFrame or calling getCallerClass is unsupported and can throw UnsupportedOperationException.

Use the result for diagnostic information:

~~~java
Class<?> caller = diagnosticCaller();
logger.debug("Diagnostic caller: {}", caller.getName());
~~~

Do not use the caller class to grant permissions or infer roles. The actual caller could be an adapter, proxy, framework, or helper; that class is not necessarily the user or business component you want to identify.

When you need to identify a component by contract, use an interface, dependency injection, a capability object, or an explicitly declared identifier.

## 6. Frame Visibility Options

StackWalker has options controlling which frame types are observed:

| Option | Meaning |
|---|---|
| RETAIN_CLASS_REFERENCE | Retains Class references so declaring class can be retrieved |
| SHOW_REFLECT_FRAMES | Shows reflection-related frames that are filtered out by default |
| SHOW_HIDDEN_FRAMES | Shows hidden frames that are filtered out by default |

By default, reflection frames and hidden frames are not displayed. This makes the stack easier to read for many diagnostic purposes.

When investigating a call path involving reflection or runtime mechanisms generating hidden classes, you can enable the corresponding options:

~~~java
Set<StackWalker.Option> options =
        EnumSet.of(
                StackWalker.Option.RETAIN_CLASS_REFERENCE,
                StackWalker.Option.SHOW_REFLECT_FRAMES,
                StackWalker.Option.SHOW_HIDDEN_FRAMES
        );

StackWalker detailedWalker = StackWalker.getInstance(options);
~~~

Enabling more frames can make results longer and more implementation-dependent. Choose options based on observation goals; never use frame count or frame position as a business condition.

## 7. walk and Stream Expiration

The walk method accepts a Function operating on a Stream of StackFrames:

~~~java
<T> T walk(
        Function<? super Stream<StackFrame>, ? extends T> function
)
~~~

The Stream is valid only while the function passed to walk is executing. When the function returns, the stream is closed and must not be kept for later processing.

Correct:

~~~java
List<String> frames = walker.walk(stream ->
        stream.limit(10)
                .map(frame ->
                        frame.getClassName() + "#" + frame.getMethodName()
                )
                .collect(Collectors.toList())
);
~~~

Incorrect:

~~~java
Stream<StackWalker.StackFrame> saved =
        walker.walk(stream -> stream);
~~~

Do not return the stream outside walk for later use. Convert the needed information into a list, string, or immutable object inside the callback.

You should also limit the number of frames collected. Logging the entire stack for every request can create large logs, consume CPU, and expose internal class names or structure unnecessarily.

## 8. forEach and Depth Limiting

If you only need to walk frames for logging, you can use forEach:

~~~java
walker.forEach(frame -> {
    logger.debug(
            "{}#{} at {}",
            frame.getClassName(),
            frame.getMethodName(),
            frame.getLineNumber()
    );
});
~~~

If you need to transform, filter, or limit the number of frames, walk is usually more convenient because it allows using Stream:

~~~java
List<String> callers = walker.walk(stream ->
        stream.skip(1)
                .limit(5)
                .map(StackWalker.StackFrame::getMethodName)
                .collect(Collectors.toList())
);
~~~

skip is only meaningful for a specific observation target. Do not assume the frame at position 0 or 1 is always a fixed business method; adding wrappers or interceptors can shift positions.

StackWalker also has a getInstance overload taking maxDepth. This hint is useful when tooling only needs the first few frames, though it truncates observed data. Do not interpret the absence of a frame in the truncated portion of the stack as proof that the method did not participate in the call path.

## 9. Frame Information Is Not Always Complete

StackFrame provides the file name and line number when the runtime can determine them. This information may be missing, for example when a class lacks debug line information or the frame is a native method.

Do not assume:

- A source file always exists.
- Line numbers are always positive.
- Method names on the stack are always public API names.
- One frame corresponds to one business boundary.
- Two runs of the same request always produce the exact same stack.

If correlation across logs, traces, and requests is needed, use a trace ID or request ID generated and propagated through context. Do not use a hash of the stack or method names as a correlation ID.

## 10. Runnable Example on Java 17+

Create the file **StackWalkerContractDemo.java**:

~~~java
import java.util.Collections;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

public class StackWalkerContractDemo {
    private static final StackWalker WALKER =
            StackWalker.getInstance(
                    StackWalker.Option.RETAIN_CLASS_REFERENCE
            );

    static String diagnosticCaller() {
        return WALKER.getCallerClass().getSimpleName();
    }

    static List<String> diagnosticFrames() {
        return WALKER.walk(frames -> frames
                .limit(4)
                .map(frame ->
                        frame.getClassName() + "#" + frame.getMethodName()
                )
                .collect(Collectors.toList()));
    }

    static void requireRole(Set<String> roles, String requiredRole) {
        if (!roles.contains(requiredRole)) {
            throw new SecurityException("Required role is missing");
        }
    }

    static class RequestService {
        static void handleRequest() {
            System.out.println("diagnostic caller: "
                    + StackWalkerContractDemo.diagnosticCaller());
            System.out.println("trace captured: "
                    + !StackWalkerContractDemo.diagnosticFrames().isEmpty());
        }
    }

    public static void main(String[] args) {
        RequestService.handleRequest();

        Set<String> authenticatedRoles =
                Collections.singleton("REPORT_VIEWER");
        requireRole(authenticatedRoles, "REPORT_VIEWER");
        System.out.println("authorization: explicit role");
    }
}
~~~

Compile and run:

~~~bash
javac StackWalkerContractDemo.java
java StackWalkerContractDemo
~~~

Stdout output:

~~~text
diagnostic caller: RequestService
trace captured: true
authorization: explicit role
~~~

The example uses StackWalker to record the caller and confirm that stack frames can be collected. Role decisions are made using an explicitly passed role set. In a real application, that role set must come from an authenticated principal or security context.

## 11. When Should StackWalker Be Used?

StackWalker is appropriate for:

- Logging the caller when debugging or investigating errors.
- Adding bounded stack information to diagnostic events.
- Observability tools, profilers, or frameworks that need to understand the current call path.
- Detecting certain call contexts for warnings or internal compatibility, provided the result does not become a security/business contract.
- Testing call structure in a dedicated test when that test intentionally verifies an implementation detail.

Not appropriate for:

- Authenticating user identity.
- Authorizing or deciding data access.
- Selecting tenant, pricing, quota, workflow, or transaction type.
- Defining a public API solely by caller name.
- Replacing request context, principal, capability, or audit events.
- Retaining a StackFrame Stream after walk finishes.

## 12. Common Pitfalls

**Using caller name for authorization:** class names are implementation details and do not prove authority. Use authenticated principals and policies.

**Using stack depth as a business condition:** adding wrappers or interceptors can change depth. Use explicit parameters or context.

**Forgetting RETAIN_CLASS_REFERENCE:** obtaining Class from StackFrame or calling getCallerClass requires this option.

**Retaining the Stream after walk:** the stream is valid only inside walk's callback. Collect needed data into a collection or value before returning.

**Assuming the stack contains all frames:** reflection and hidden frames are filtered by default; native methods and debug info also have limitations.

**Reading another thread's stack:** StackWalker only walks the calling thread's stack.

**Logging the full stack on every request:** can create large logs and expose internal structure. Limit depth and collect only when needed.

**Using StackWalker as a correlation ID:** stacks vary across runs. Use a trace ID or request ID passed through context.

## 13. Design Checklist

- Use StackWalker for observation and diagnostics.
- Never use class, method, line number, or frame depth as a business contract.
- Use an authenticated principal for identity and permissions.
- Use an explicit request context for tenant and request data.
- Enable RETAIN_CLASS_REFERENCE only when a Class object is genuinely needed.
- Enable SHOW_REFLECT_FRAMES or SHOW_HIDDEN_FRAMES only when the diagnostic goal requires it.
- Consume the Stream inside walk and retain only extracted data.
- Limit frame counts and avoid excessive stack logging.
- Never assume the stack stays identical after refactoring, proxying, or runtime changes.

StackWalker is the modern stack observation tool since Java 9. Use it to understand call paths during diagnostics; keep access control, identity, and business decisions in explicit, stable data contracts that can be tested independently of stack structure.
