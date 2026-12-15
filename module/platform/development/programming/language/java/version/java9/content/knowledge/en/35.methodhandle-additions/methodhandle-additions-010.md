# Keeping High-Privilege Lookups Within Trusted Boundaries

## 1. Lookup is a capability to create MethodHandles

`MethodHandles.Lookup` is the object used to create a `MethodHandle` or `VarHandle` when the operation requires access checking. A Lookup stores the identity of the **lookup class** and the privileges that the lookup is permitted to exercise.

Common creation pattern:

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();
~~~

`MethodHandles.lookup()` is a caller-sensitive method: the lookup class is the class that actually calls this method. The returned Lookup has full privileges corresponding to the bytecode operations that class is permitted to perform, including private member access for the class itself and its nestmates according to Java rules.

Thus, a Lookup is not merely a utility object. It is a **capability**: whoever holds a high-privilege Lookup can ask it to create MethodHandles accessing members that the original lookup class is permitted to access.

This is why Java's Javadoc advises delegating a high-privilege Lookup only to trusted components and never storing it where untrusted code can obtain it.

## 2. Access privileges are checked when creating a handle

When invoking a factory such as:

~~~java
MethodHandle getter = lookup.findGetter(
        Account.class, "balance", long.class);
~~~

the JVM checks access privileges based on the lookup class and the lookup modes of the Lookup object. If the member exists but access is not permitted, handle creation fails with `IllegalAccessException`. If the member cannot be found, `NoSuchFieldException` or `NoSuchMethodException` may be thrown.

An important security point: access privileges are checked **when creating the MethodHandle**, not re-checked against each caller's identity every time the handle is invoked. Once a MethodHandle accessing a private member has been created and handed to another component, the component holding the handle can invoke the exact operation the handle represents.

Therefore there are two kinds of capabilities to protect:

- High-privilege `Lookup`: allows creating many handles within the lookup class's privilege scope.
- Sensitive `MethodHandle`: allows executing the exact private operation that the handle already represents.

Do not assume keeping the Lookup secret is enough if the application then shares a private MethodHandle with code that should not be permitted to use it.

## 3. Identifying the lookup class and lookup modes

You can inspect the current context and privileges:

~~~java
Class<?> lookupClass = lookup.lookupClass();
int modes = lookup.lookupModes();

boolean canAccessPrivate =
        (modes & MethodHandles.Lookup.PRIVATE) != 0;
~~~

In Java 9, the primary lookup modes are:

| Mode | General meaning |
|---|---|
| `PUBLIC` | Access public members under module rules |
| `PRIVATE` | Access private members of the lookup class and permitted nestmates |
| `PROTECTED` | Access protected members under package/subclass rules |
| `PACKAGE` | Access package-access members |
| `MODULE` | Binds lookup privileges to the module where the lookup was originally created |
| `UNCONDITIONAL` | Public access independent of readability unlike normal lookups |

`lookupModes()` returns a bit mask. Check required bits using constants like `Lookup.PRIVATE`, `Lookup.MODULE`, etc. rather than hard-coding numeric values.

`MethodHandles.lookup()` creates a lookup with full privileges within the caller's scope. `MethodHandles.publicLookup()` creates a lookup with minimal privileges: it only creates handles for public members of public classes in unconditionally exported packages.

In newer JDKs, the set of modes may include modes added after Java 9. Therefore, code should check each capability it needs rather than assuming the entire bit mask always has one fixed value.

## 4. Why not share a high-privilege Lookup with plugins or untrusted code?

Suppose an application has a class holding private data:

~~~java
private static String secret() {
    return "private data";
}
~~~

If the application passes the full Lookup of this class to a plugin, the plugin can call:

~~~java
MethodHandle handle = lookup.findStatic(
        Host.class, "secret", MethodType.methodType(String.class));
~~~

Even though the plugin cannot access `Host.secret()` directly using normal Java syntax, it can ask the supplied Lookup to create a handle for that private method. The plugin can then invoke or forward the handle to other components.

Sharing a Lookup is therefore equivalent to delegating the authority to create handles within the lookup class's privilege scope. Do not place a high-privilege Lookup into:

- Public APIs for user-supplied plugins or scripts.
- Registries, contexts, or service locators accessible to multiple tenants.
- Static fields shared across components with different trust levels.
- Callbacks, events, or extension points whose recipients are uncontrolled.
- Configurations or object graphs passed outside the trusted boundary.

Only share a high-privilege Lookup when the recipient is genuinely trusted and requires that privilege. Establish clear trust boundaries before delegating.

## 5. Use publicLookup when only public APIs are needed

If a component only needs to call public APIs, start with:

~~~java
MethodHandles.Lookup lookup = MethodHandles.publicLookup();
~~~

This Lookup only permits creating handles to public members of public classes in unconditionally exported packages. It does not allow access to private or package-private members.

This is a suitable choice when a framework needs to look up and cache shared handles for public APIs. It minimizes privileges at the source, helping prevent accidental exposure of an internal class's private privileges.

If an API needs public members in a module/package exported only conditionally to the calling module, use a lookup appropriate to the caller module instead of assuming `publicLookup()` can access every public class.

## 6. Narrowing privileges with dropLookupMode

Java 9 added:

~~~java
Lookup restricted = lookup.dropLookupMode(Lookup.PRIVATE);
~~~

This method returns a new Lookup on the same lookup class with the requested mode removed. The original Lookup object is unchanged; the new object cannot restore removed modes on its own.

Rules to remember:

- Dropping `PRIVATE` removes private access.
- Dropping `PACKAGE` also removes `PRIVATE`.
- Dropping `MODULE` also removes `PACKAGE` and `PRIVATE`.
- `PROTECTED` is always removed from a Lookup after calling `dropLookupMode`.
- Dropping `PUBLIC` leaves the Lookup with no access privileges.

If the goal is to retain only public access from a full Lookup, drop `MODULE`; this operation simultaneously removes PACKAGE and PRIVATE while keeping PUBLIC:

~~~java
Lookup publicOnly = lookup.dropLookupMode(Lookup.MODULE);
~~~

Do not drop only `PRIVATE` and assume the Lookup has become public-only. It may still retain PACKAGE and other privileges.

## 7. Lookup.in does not elevate privileges

`Lookup.in(Target.class)` creates a Lookup with a new lookup class. This method never increases privileges relative to the source Lookup. Depending on the relationship between source and target classes, modes may be dropped across package, nest, or module boundaries.

~~~java
Lookup targetContext = lookup.in(Target.class);
~~~

Treat `in` as a context switch that can reduce privileges, not a way to obtain the target class's privileges. If private privileges for target are needed, that is the dedicated case of `privateLookupIn`, which remains subject to module conditions.

## 8. privateLookupIn and module boundaries

Java 9 added:

~~~java
Lookup targetLookup =
        MethodHandles.privateLookupIn(Target.class, callerLookup);
~~~

This method creates a Lookup with private access on the target class if the caller lookup satisfies deep reflection conditions.

In current JDKs, the caller Lookup needs full-privilege access, including `PRIVATE` and `MODULE`. When the target class is in another module, it also requires:

1. The caller's module reads the target's module (`requires` or corresponding readability edge).
2. The package containing the target class is opened to the caller's module via `opens`.

If target is in the same module as caller, opening the package across a module boundary is unnecessary. If target is in another module, the resulting Lookup has private access to target but loses `MODULE` access; it cannot be used further to open an arbitrary chain of private lookups into a third module.

### exports differs from opens

- `exports` permits other modules to access public types/members according to Java rules.
- `opens` permits deep reflection into a package, including operations requiring private privileges through mechanisms like `privateLookupIn`.

Module descriptor example:

~~~java
// module-info.java of app.module
module app.module {
    requires target.module;
}
~~~

~~~java
// module-info.java of target.module
module target.module {
    opens com.example.internal to app.module;
}
~~~

The package is opened only to `app.module`, rather than broadly to all modules. Open packages only when genuinely needed and when the receiving module has been verified as trusted.

`privateLookupIn` is not a shortcut to bypass module encapsulation. If caller does not read target module, the package is not opened, or caller Lookup lacks required modes, the operation fails with `IllegalAccessException`.

## 9. Runnable Java example: Lookup leakage and privilege narrowing

The example below simulates an untrusted plugin receiving a high-privilege Lookup. The plugin succeeds in creating a MethodHandle for a private method of the host. Afterward, the host creates a new Lookup retaining only public access and demonstrates that the narrowed lookup can no longer create private handles.

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodHandles.Lookup;
import java.lang.invoke.MethodType;

public class LookupTrustBoundaryDemo {
    private static String secret() {
        return "private data";
    }

    public static String publicInfo() {
        return "public data";
    }

    private static final class Target {
        private static String hidden() {
            return "target private data";
        }
    }

    private static boolean hasMode(Lookup lookup, int mode) {
        return (lookup.lookupModes() & mode) != 0;
    }

    public static void main(String[] args) throws Throwable {
        Lookup privileged = MethodHandles.lookup();
        System.out.println("lookup class = "
                + privileged.lookupClass().getSimpleName());
        System.out.println("has private access = "
                + hasMode(privileged, Lookup.PRIVATE));

        MethodHandle delegated =
                UntrustedPlugin.createPrivateHandle(privileged);
        System.out.println("private handle result = "
                + (String) delegated.invokeExact());

        Lookup narrowed = privileged.dropLookupMode(Lookup.MODULE);
        System.out.println("narrowed has private access = "
                + hasMode(narrowed, Lookup.PRIVATE));
        System.out.println("public via narrowed lookup = "
                + (String) narrowed.findStatic(
                        LookupTrustBoundaryDemo.class,
                        "publicInfo", MethodType.methodType(String.class))
                        .invokeExact());
        try {
            narrowed.findStatic(LookupTrustBoundaryDemo.class,
                    "secret", MethodType.methodType(String.class));
        } catch (IllegalAccessException ex) {
            System.out.println("private via narrowed lookup = denied");
        }

        Lookup publicOnly = MethodHandles.publicLookup();
        System.out.println("publicLookup can find public = "
                + (String) publicOnly.findStatic(
                        LookupTrustBoundaryDemo.class,
                        "publicInfo", MethodType.methodType(String.class))
                        .invokeExact());
        try {
            publicOnly.findStatic(LookupTrustBoundaryDemo.class,
                    "secret", MethodType.methodType(String.class));
        } catch (IllegalAccessException ex) {
            System.out.println("private via publicLookup = denied");
        }

        Lookup targetLookup =
                MethodHandles.privateLookupIn(Target.class, privileged);
        MethodHandle targetPrivate = targetLookup.findStatic(
                Target.class, "hidden", MethodType.methodType(String.class));
        System.out.println("privateLookupIn result = "
                + (String) targetPrivate.invokeExact());
        System.out.println("target lookup class = "
                + targetLookup.lookupClass().getSimpleName());
    }
}

final class UntrustedPlugin {
    static MethodHandle createPrivateHandle(Lookup delegatedLookup)
            throws NoSuchMethodException, IllegalAccessException {
        return delegatedLookup.findStatic(
                LookupTrustBoundaryDemo.class,
                "secret", MethodType.methodType(String.class));
    }
}
~~~

Save the source code in `LookupTrustBoundaryDemo.java`, compile, and run with Java 17 or later:

~~~bash
javac --release 17 -Xlint:all LookupTrustBoundaryDemo.java
java LookupTrustBoundaryDemo
~~~

Output:

~~~text
lookup class = LookupTrustBoundaryDemo
has private access = true
private handle result = private data
narrowed has private access = false
public via narrowed lookup = public data
private via narrowed lookup = denied
publicLookup can find public = public data
private via publicLookup = denied
privateLookupIn result = target private data
target lookup class = Target
~~~

The example is also compatible with Java 9 and can be compiled with:

~~~bash
javac --release 9 -Xlint:all LookupTrustBoundaryDemo.java
java LookupTrustBoundaryDemo
~~~

The results show that the plugin does not inherently possess the host's private privileges, yet can create a private MethodHandle when granted a high-privilege Lookup. Once the host creates a new Lookup via `dropLookupMode(MODULE)`, private handles can no longer be created, while public APIs remain accessible.

The `privateLookupIn` part of the example uses a target in the same module to illustrate creating a lookup for a target class. Accessing a target in another module also requires satisfying readability and `opens` as described earlier. The example was compiled and run with both `javac --release 9 -Xlint:all` and `javac --release 17 -Xlint:all`; stdout matches the output above.

## 10. Common design mistakes

- **Returning a full Lookup from a public getter:** callers can create handles for private members within the lookup class's scope.
- **Putting a Lookup into a shared plugin context:** every plugin can receive the same capability even if only one plugin needs that privilege.
- **Protecting only the Lookup while sharing private MethodHandles:** an already created handle still allows calling the authorized member.
- **Using `dropLookupMode(PRIVATE)` and treating it as public-only:** PACKAGE may still remain; verify the exact remaining modes.
- **Using `Lookup.in` expecting privilege elevation:** this method never grants extra privileges.
- **Using `privateLookupIn` to bypass modules:** the caller must still have appropriate privileges and the target package must be opened when crossing modules.
- **Confusing `exports` with `opens`:** exporting a public API does not automatically allow deep reflection into private members.
- **Hard-coding lookup mode masks:** use constants and check individual bits because JDKs may add modes.
- **Relying on names or `toString()` for authorization decisions:** inspect `lookupClass()` and `lookupModes()` in code enforcing access control.

## 11. Checklist before delegating a Lookup

1. Is the recipient genuinely inside the trust boundary?
2. Does the recipient need to create handles or only invoke one specific operation?
3. Can `publicLookup()` be used instead of a full Lookup?
4. If a derived Lookup is needed, has it been narrowed with `dropLookupMode` and have remaining modes been verified?
5. Are any sensitive private MethodHandles or VarHandles accidentally shared after creation?
6. If using `privateLookupIn`, does the caller have sufficient privileges and has the target module opened the exact package to the caller?
7. Has the module opened the package only to genuinely trusted modules?
8. Are there tests confirming a narrowed lookup cannot create handles beyond its intended privileges?

Keep high-privilege Lookups inside trusted code, create handles at the proper boundary, and forward only the smallest capability the receiving component needs.

## 12. References

- [MethodHandles.Lookup — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/lang/invoke/MethodHandles.Lookup.html)
- [MethodHandles — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/lang/invoke/MethodHandles.html)
- [MethodHandles.Lookup — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html)
- [MethodHandles — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.html)