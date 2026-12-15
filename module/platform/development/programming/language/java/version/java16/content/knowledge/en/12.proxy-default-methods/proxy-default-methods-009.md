# Access control, IllegalArgumentException, and target method exceptions

`InvocationHandler` is the central point for enforcing access checks and handling calls passing through a Java dynamic proxy. The handler can inspect the caller, method, and arguments before running a default method or delegating to a real implementation. When using Reflection, it is necessary to distinguish errors caused by invalid arguments, method access errors, and exceptions thrown inside the target method.

The `Proxy`, `InvocationHandler`, `Method.invoke`, and `InvocationHandler.invokeDefault` APIs remain supported on modern JDKs. `InvocationHandler.invokeDefault` has been available since Java 16. The content below focuses on application-level controls and current exception rules.

## 1. Access control at InvocationHandler

A dynamic proxy dispatches instance method calls on registered interfaces to the same `InvocationHandler`. Therefore, the handler can enforce a unified policy before executing a method:

- Identify the user or context making the call.
- Check roles, permissions, or allowed data scope.
- Validate arguments.
- Invoke a default method via `InvocationHandler.invokeDefault` or delegate to a real target.
- Record results and handle exceptions according to application policy.

For example, a `DocumentService` might allow users to read documents while restricting deletion to administrators. The handler checks permissions before invoking the corresponding method.

```java
public interface DocumentService {
    String read(String id) throws IOException;

    void delete(String id) throws IOException;

    default String preview(String id) throws IOException {
        String content = read(id);
        return content.substring(0, Math.min(20, content.length()));
    }
}
```

`preview` is a default method and calls `read` through `this`. When `preview` runs on the proxy via `invokeDefault`, the `read` call goes through the proxy again, giving the handler an opportunity to check permissions for `read` as well.

## 2. Example proxy with access control

The following example uses a principal containing a username and a set of roles. Users with the `USER` role can read and preview documents; deletion requires the `ADMIN` role.

```java
import java.io.IOException;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.Set;

public class SecuredDocumentProxyDemo {
    public record Principal(String name, Set<String> roles) {
    }

    public interface DocumentService {
        String read(String id) throws IOException;

        void delete(String id) throws IOException;

        default String preview(String id) throws IOException {
            String content = read(id);
            return content.substring(0, Math.min(20, content.length()));
        }
    }

    public static final class DocumentServiceImpl implements DocumentService {
        @Override
        public String read(String id) throws IOException {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("Document id is required");
            }
            if (id.equals("IO-FAIL")) {
                throw new IOException("Storage is unavailable");
            }
            return "Document content for " + id;
        }

        @Override
        public void delete(String id) throws IOException {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("Document id is required");
            }
            System.out.println("Deleted " + id);
        }
    }

    private static void authorize(Principal principal, Method method) {
        String name = method.getName();

        if (name.equals("read") || name.equals("preview")) {
            if (!principal.roles().contains("USER")
                    && !principal.roles().contains("ADMIN")) {
                throw new SecurityException("Read permission is required");
            }
        } else if (name.equals("delete")) {
            if (!principal.roles().contains("ADMIN")) {
                throw new SecurityException("Admin role is required to delete");
            }
        }
    }

    private static DocumentService secure(
            DocumentService target, Principal principal) {
        InvocationHandler handler = (proxy, method, args) -> {
            // Set an explicit policy for Object methods.
            if (method.getDeclaringClass() == Object.class) {
                return switch (method.getName()) {
                    case "toString" -> "SecuredDocumentServiceProxy";
                    case "hashCode" -> System.identityHashCode(proxy);
                    case "equals" -> proxy == args[0];
                    default -> throw new UnsupportedOperationException(
                            method.toString());
                };
            }

            authorize(principal, method);

            if (method.isDefault()) {
                Object[] actualArgs = args == null ? new Object[0] : args;
                return InvocationHandler.invokeDefault(
                        proxy, method, actualArgs);
            }

            try {
                return method.invoke(target, args);
            } catch (InvocationTargetException exception) {
                // Propagate the original exception thrown by the implementation.
                throw exception.getCause();
            } catch (IllegalAccessException exception) {
                // This is a method access error, not an error from the method body.
                throw new IllegalStateException(
                        "Cannot access target method: " + method, exception);
            }
        };

        return (DocumentService) Proxy.newProxyInstance(
                DocumentService.class.getClassLoader(),
                new Class<?>[]{DocumentService.class},
                handler);
    }

    public static void main(String[] args) {
        Principal user = new Principal("Lan", Set.of("USER"));
        DocumentService service = secure(new DocumentServiceImpl(), user);

        try {
            System.out.println(service.preview("DOC-1"));
        } catch (IOException exception) {
            System.out.println("Read failed: " + exception.getMessage());
        }

        try {
            service.delete("DOC-1");
        } catch (SecurityException exception) {
            System.out.println("Access denied: " + exception.getMessage());
        } catch (IOException exception) {
            System.out.println("Delete failed: " + exception.getMessage());
        }

        try {
            service.read("IO-FAIL");
        } catch (IOException exception) {
            System.out.println("Target error: " + exception.getMessage());
        }
    }
}
```

Output:

```text
Document content for
Access denied: Admin role is required to delete
Target error: Storage is unavailable
```

When calling `preview`, the handler authorizes `preview`, then runs the default method body on the proxy. The `read` call inside `preview` returns to the handler and is authorized again before delegating to the target. When calling `delete`, permission is denied directly in the handler so the implementation never executes. For `read("IO-FAIL")`, the implementation throws `IOException`; the handler unwraps `InvocationTargetException` and propagates the `IOException` cause to the client.

## 3. Where can IllegalArgumentException come from?

`IllegalArgumentException` is an unchecked exception. In proxy and Reflection flows, it can originate from multiple sources:

| Source | Example | Meaning |
|---|---|---|
| Application input validation | Empty document ID or invalid format | Input data violates the business contract. |
| `Method.invoke` | Incompatible target for the method or wrong argument count/types | Reflection cannot perform the call with the provided signature. |
| `InvocationHandler.invokeDefault` | Invalid proxy, or `Method` is not a suitable default method in the proxy's interfaces | The proxy and method pair fails the API's preconditions. |
| Implementation logic | Target explicitly throws `IllegalArgumentException` | The target method was invoked and rejected arguments per business rules. |

Distinguishing the source is important when logging and returning errors to the client. For example, an argument error detected by `Method.invoke` happens before the target method body runs; it is thrown directly as `IllegalArgumentException`. If the target body itself throws `IllegalArgumentException`, `Method.invoke` wraps it in `InvocationTargetException`, and the handler must call `getCause()` to obtain the original error.

## 4. Preconditions for invokeDefault and IllegalArgumentException

`InvocationHandler.invokeDefault(proxy, method, args)` requires:

- `proxy` is the dynamic proxy instance being handled.
- `method` represents a default method declared in an interface that the proxy implements directly or through inheritance.
- The arguments match the signature of the selected default method.

If you pass a non-proxy object, select a non-default method, or select a method not belonging to the proxy's applicable interface hierarchy, the API can throw `IllegalArgumentException`. Therefore, the handler should check `method.isDefault()` when using the `Method` received directly from `invoke`:

```java
if (method.isDefault()) {
    Object[] actualArgs = args == null ? new Object[0] : args;
    return InvocationHandler.invokeDefault(proxy, method, actualArgs);
}
```

`isDefault()` checks only the current `Method`. If a proxy implements multiple interfaces with matching signatures, the handler may need to retrieve `Method` from the specific interface it intends to select and confirm that interface belongs to the proxy.

## 5. IllegalArgumentException from Method.invoke

`Method.invoke(target, args)` requires `target` to be compatible with the declaring class/interface of the method and `args` to match the parameter list. Cases that lead to `IllegalArgumentException` include:

- Passing the wrong number of arguments.
- Passing a value that cannot be converted or unboxed to the required parameter type.
- Passing a target that is not a compatible instance of the method's declaring type.

If a `null` target is passed when calling an instance method, `Method.invoke` throws `NullPointerException` because there is no receiver object. That is a distinct case, not `IllegalArgumentException`.

Example:

```java
Method method = Calculator.class.getMethod("add", int.class, int.class);

// Assume target is a valid Calculator instance.
Object result = method.invoke(target, 10); // Wrong: missing one argument.
```

This argument error is detected by Reflection before calling the `add` body. It is not wrapped in `InvocationTargetException`.

When using `InvocationHandler`, you can pre-validate input data with `method.getParameterTypes()` and the length of `args`. However, if you simply forward the arguments received from the proxy as-is, the JDK already constructed the array from the original call; additional validation is mainly needed when the handler transforms or constructs arguments itself.

## 6. Distinguishing InvocationTargetException from IllegalAccessException

`Method.invoke` can throw different exceptions depending on the failure stage:

| Exception | When it occurs | How to handle |
|---|---|---|
| `InvocationTargetException` | The target method body ran and threw an exception | Call `getCause()` to handle or propagate the original error. |
| `IllegalArgumentException` | Target or arguments are invalid; method body was not invoked | Fix target/signature/arguments or return an appropriate input error. |
| `NullPointerException` | Target is `null` when invoking an instance method | Provide a valid target object. |
| `IllegalAccessException` | Reflection lacks access permission to the method in the current context | Check accessibility, visibility, and module configuration. |

For applications using the Java Platform Module System, public APIs should reside in suitably exported packages. Deep access to non-public members may require packages to be opened (`opens`) to the calling module. Do not enable deep access across the entire application by default; configure access permissions only for the scope genuinely required.

Example unwrapping the original exception:

```java
try {
    return method.invoke(target, args);
} catch (InvocationTargetException exception) {
    Throwable cause = exception.getCause();
    throw cause == null ? exception : cause;
} catch (IllegalAccessException exception) {
    throw new IllegalStateException(
            "Method is not accessible: " + method, exception);
}
```

The snippet retains `InvocationTargetException` if there is no cause, though that situation is rare. Access errors are converted into `IllegalStateException` because they usually indicate a proxy configuration or deployment issue rather than a business error a client can fix by changing arguments.

## 7. Checked exceptions from target methods and proxy rules

`InvocationHandler.invoke` declares `throws Throwable`, so the handler can propagate the original exception from the target. However, when a call passes through a dynamic proxy, the client only receives checked exceptions directly if they are suitably declared in the interface method's `throws` clause.

Example interface declaration:

```java
public interface FileService {
    String load(String path) throws IOException;
}
```

If `FileServiceImpl.load` throws `IOException` and the handler propagates `exception.getCause()`, the client receives `IOException` as declared by the contract. If the target throws a checked exception not declared in the interface method, the proxy wraps it in `UndeclaredThrowableException`.

Unchecked exceptions such as `IllegalArgumentException` and `SecurityException` can propagate directly to the client. Accordingly, the handler should separate input errors, permission errors, and infrastructure errors so the caller can handle them appropriately.

## 8. Placing security policy at the right boundary

Access checks in `InvocationHandler` only protect calls going through the proxy. If the application holds or shares a direct reference to `target`, other code can call `target` without going through the handler and bypass the access-control policy.

Principles when applying this:

- Keep `target` encapsulated inside the factory or handler; expose only the proxy to code that must be controlled.
- Determine the principal from a trusted authentication context in the application, rather than accepting arbitrary roles from client-supplied arguments.
- Check permissions before invoking a default method or `target`.
- Handle `equals`, `hashCode`, and `toString` explicitly; do not accidentally block them or leak sensitive information.
- Remember that internal calls inside a default method can route back to the handler, so each sub-method may be authorized independently.
- Do not rely on a dynamic proxy as the sole security boundary if `target` can still be reached by another path.

## 9. Key takeaways

- `InvocationHandler` can enforce authorization and validate input before handling a call.
- `SecurityException` is appropriate when the caller lacks permission; `IllegalArgumentException` is appropriate when arguments violate the contract.
- `IllegalArgumentException` detected by Reflection typically occurs before the target body runs; the same exception thrown by the target itself is wrapped inside `InvocationTargetException`.
- `InvocationTargetException` contains the target method's original exception; use `getCause()` when propagating the original error.
- `IllegalAccessException` is a Reflection access error, distinct from exceptions thrown by the target method.
- Checked exceptions not declared on the interface may be wrapped by the dynamic proxy as `UndeclaredThrowableException`.
- A proxy only controls calls passing through it; keep `target` private for the policy to remain effective.

By clearly separating authorization checks, argument validation, Reflection access errors, and exceptions from the target method, `InvocationHandler` becomes a clean, controllable call coordinator. These principles continue to apply to dynamic proxies on modern JDKs.
