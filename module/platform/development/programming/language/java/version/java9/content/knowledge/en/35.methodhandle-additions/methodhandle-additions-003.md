# Adjusting Lookup Privileges with dropLookupMode in Java

## 1. Lookup is a capability

MethodHandles.Lookup is an object representing the privileges a class holds when looking up fields, methods, constructors, or creating a MethodHandle. These privileges are bounded by the lookup class and the set of lookup modes held by the object.

Create a Lookup bound to the current class:

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();
~~~

A Lookup created from lookup() carries privileges in the context of the calling class, adhering to Java access rules and the module system. It can create handles for private members of the lookup class itself and other members that the class is permitted to access.

A Lookup can be passed to other code. The recipient can use it to create MethodHandles within the scope of privileges permitted by the Lookup. Therefore, treat a Lookup as a capability: whoever holds it can exercise the lookup privileges it carries.

## 2. Lookup modes in Java 9

lookupModes() returns a bit mask describing the privileges of the Lookup. The modes available as of Java 9 include:

| Mode | Bit mask | Privileges |
|---|---:|---|
| PUBLIC | 0x01 | Access public members of accessible types |
| PRIVATE | 0x02 | Access private members of the lookup class |
| PROTECTED | 0x04 | Access protected members according to package and inheritance rules |
| PACKAGE | 0x08 | Access package-access members within the runtime package |
| MODULE | 0x10 | Access public types in the lookup class's module and appropriately exported packages |
| UNCONDITIONAL | 0x20 | Special public privilege of publicLookup, assuming module readability |

The values are bit masks and can be combined. A full Lookup created inside a class calling lookup() typically has PUBLIC, PRIVATE, PROTECTED, PACKAGE, and MODULE; it does not have UNCONDITIONAL.

Check example:

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();
int modes = lookup.lookupModes();

boolean canPrivate =
    (modes & MethodHandles.Lookup.PRIVATE) != 0;
boolean canPackage =
    (modes & MethodHandles.Lookup.PACKAGE) != 0;
~~~

lookupModes() indicates the Lookup's privileges at the time of inspection. It is not a guarantee that every member is accessible: visibility, lookup class, runtime package, and module exports are still checked when creating a handle.

## 3. What does dropLookupMode do?

dropLookupMode(modeToDrop) creates a new Lookup on the same lookup class with the specified mode removed:

~~~java
MethodHandles.Lookup reduced =
    lookup.dropLookupMode(MethodHandles.Lookup.PRIVATE);
~~~

Key characteristics:

- The new Lookup retains the same lookupClass().
- The new Lookup has fewer or equal privileges compared to the original Lookup.
- The original Lookup is not modified.
- Removed privileges cannot be restored by further transforming the reduced Lookup.
- If no change is needed, the API may return the current Lookup instance itself.

The goal of the API is to restrict the ability to create MethodHandles when sharing a Lookup with other code. For example, a component might need access to members within the package but must not be allowed to access private members. We create a Lookup with PRIVATE dropped and pass only that reduced version.

## 4. Dependency rules between modes

The modes have dependency relationships. dropLookupMode does not merely clear an independent bit in all cases.

| Dropped mode | Privileges removed |
|---|---|
| PRIVATE | PRIVATE; PROTECTED and UNCONDITIONAL are also always removed |
| PROTECTED | PROTECTED and UNCONDITIONAL |
| PACKAGE | PACKAGE, PRIVATE, PROTECTED, and UNCONDITIONAL |
| MODULE | MODULE, PACKAGE, PRIVATE, PROTECTED, and UNCONDITIONAL |
| PUBLIC | All access privileges |
| UNCONDITIONAL | For publicLookup, the Lookup has no remaining access privileges |

PROTECTED and UNCONDITIONAL are always stripped from a normal Lookup after calling dropLookupMode. These rules prevent a Lookup from retaining a higher privilege when its foundational prerequisite privilege has been dropped.

Dropping PACKAGE also drops PRIVATE because private access depends on package access. Dropping MODULE removes PACKAGE and PRIVATE because the Lookup no longer has the module access required to support those privileges.

## 5. Dropping PRIVATE: keeping package access without private access

When sharing a Lookup with other code in the same package without granting private access:

~~~java
MethodHandles.Lookup packageLookup =
    MethodHandles.lookup().dropLookupMode(MethodHandles.Lookup.PRIVATE);
~~~

For a full Lookup in a normal class, this reduced version still retains PUBLIC, PACKAGE, and MODULE. PRIVATE is dropped; PROTECTED and UNCONDITIONAL are also removed per the API rules.

The delegate can still create handles for package-access members within the permitted runtime package of the Lookup, but cannot create handles for private members.

The following example succeeds only if packageValue has package access and actually resides in an accessible runtime package:

~~~java
MethodHandles.Lookup reduced =
    MethodHandles.lookup().dropLookupMode(MethodHandles.Lookup.PRIVATE);

MethodHandle getter = reduced.findGetter(
    SomeClass.class,
    "packageValue",
    int.class
);
~~~

Dropping PRIVATE does not open other packages and does not cross module boundaries.

## 6. Dropping PACKAGE: keeping MODULE privilege without package/private

If you only want to delegate access to public types within the module, drop PACKAGE:

~~~java
MethodHandles.Lookup moduleLookup =
    MethodHandles.lookup().dropLookupMode(MethodHandles.Lookup.PACKAGE);
~~~

This Lookup retains PUBLIC and MODULE, while losing PACKAGE and PRIVATE. It can create handles for public members within the scope permitted by module access, but cannot access package-private or private members.

This is useful when a component only needs to work with the module's public API. Module privilege does not equate to permission to access every package-private member in the module.

## 7. Dropping MODULE: public access only

When wanting to restrict a Lookup to public access:

~~~java
MethodHandles.Lookup publicOnly =
    MethodHandles.lookup().dropLookupMode(MethodHandles.Lookup.MODULE);
~~~

Dropping MODULE also removes PACKAGE and PRIVATE. PROTECTED and UNCONDITIONAL are always removed. PUBLIC remains.

This Lookup can only create handles for public members of public types that the lookup class can access according to module readability and exports rules.

This is the right privilege reduction when sharing a Lookup with a component that only needs public APIs. It is not identical to publicLookup(): publicLookup has the special UNCONDITIONAL mode, whereas a Lookup that just dropped MODULE retains PUBLIC bound to the lookup class and its module rules.

## 8. Dropping PUBLIC: Lookup loses all access privileges

PUBLIC is the foundation for member access. If PUBLIC is dropped, the new Lookup has no remaining access privileges:

~~~java
MethodHandles.Lookup noAccess =
    MethodHandles.lookup().dropLookupMode(MethodHandles.Lookup.PUBLIC);
~~~

noAccess.lookupModes() returns 0 in the case of a normal Lookup. Subsequent member lookups will fail because no access privileges remain.

This operation does not erase the original Lookup and does not revoke MethodHandles that were already created beforehand.

## 9. publicLookup and UNCONDITIONAL

MethodHandles.publicLookup() creates a Lookup intended for public access. It uses the special UNCONDITIONAL mode, allowing access to public types in unconditionally exported packages without relying on the readability of the lookup class's module.

~~~java
MethodHandles.Lookup publicLookup = MethodHandles.publicLookup();
~~~

If UNCONDITIONAL is dropped from publicLookup, the resulting Lookup has no remaining access privileges:

~~~java
MethodHandles.Lookup noAccess =
    MethodHandles.publicLookup().dropLookupMode(
        MethodHandles.Lookup.UNCONDITIONAL
    );
~~~

Do not confuse UNCONDITIONAL with the PUBLIC mode of a normal Lookup. The two modes have different module-checking rules.

UNCONDITIONAL is a mode available in Java 9. This article uses only Java 9 modes and does not depend on modes added in newer Java versions.

## 10. How does dropLookupMode differ from Lookup.in?

Both dropLookupMode and in can produce a Lookup with fewer privileges, but their purposes differ.

| API | Lookup class | Main effect |
|---|---|---|
| dropLookupMode(mode) | Preserved | Removes a mode and dependent privileges |
| in(newClass) | Changes to new class | Reduces privileges based on package, nest, module relationships, and class accessibility |

dropLookupMode is suitable when keeping the same lookup class while reducing the shared capability.

in is suitable when transferring the lookup context to another class. When the new class is in a different package, nest, or module, certain privileges may be lost. in does not grant more privileges than the original Lookup.

Neither operation can elevate privileges beyond those held by the original Lookup.

## 11. How does dropLookupMode differ from privateLookupIn?

privateLookupIn creates a Lookup for a target class with private access if access conditions are met. dropLookupMode reduces the privileges of an existing Lookup.

- privateLookupIn switches the lookup context to the target class and can produce private privileges under valid module conditions.
- dropLookupMode only reduces privileges on the same lookup class.
- A reduced Lookup cannot use dropLookupMode to regain privileges.
- privateLookupIn requires the original Lookup to have appropriate privileges and the target package to be open when crossing to another module.

Do not use privateLookupIn in place of dropLookupMode when the goal is to restrict privileges before delegating. The two APIs solve two different problems.

## 12. Lookup is a capability: reduce privileges before sharing

A full Lookup can create handles for private members that the calling class is allowed to access. If that Lookup is handed to an untrusted or semi-trusted plugin or component, the component can create additional handles within that privilege scope.

Instead of passing the full Lookup, create a reduced version:

~~~java
MethodHandles.Lookup trusted = MethodHandles.lookup();

MethodHandles.Lookup publicOnly =
    trusted.dropLookupMode(MethodHandles.Lookup.MODULE);

plugin.initialize(publicOnly);
~~~

This example illustrates the principle. In real applications, grant the exact privilege level the plugin needs and additionally verify class/member access rights and module exports.

Privilege levels can be selected:

- PRIVATE dropped: delegate cannot look up private members.
- PACKAGE dropped: delegate cannot look up package-private or private members.
- MODULE dropped: delegate retains only public access.
- PUBLIC dropped: delegate loses the ability to create member-access handles.

Reducing privileges according to the principle of least privilege limits the capabilities of the component holding the Lookup.

## 13. Reducing privileges does not revoke already created MethodHandles

An important security point: dropLookupMode affects only the new Lookup. It does not invalidate MethodHandles already created from the original Lookup.

~~~java
MethodHandles.Lookup full = MethodHandles.lookup();

MethodHandle privateGetter =
    full.findGetter(DropLookupModeDemo.class, "value", int.class);

MethodHandles.Lookup reduced =
    full.dropLookupMode(MethodHandles.Lookup.PRIVATE);
~~~

Even though reduced no longer has PRIVATE access, privateGetter remains a separate capability created earlier. If privateGetter was already handed to other code, dropping privileges on full or creating reduced does not revoke that handle.

Therefore:

- Reduce privileges before sharing the Lookup.
- Do not pre-create sensitive handles and assume dropLookupMode will revoke them.
- Manage the distribution of MethodHandles just as you would manage a capability.
- Do not share a full Lookup if a component only needs a few specific operations; pass the exact MethodHandles needed instead.

## 14. Inspecting a Lookup with lookupModes and toString

lookupModes() is the accurate way to check the bit mask:

~~~java
int modes = lookup.lookupModes();

boolean hasPrivate =
    (modes & MethodHandles.Lookup.PRIVATE) != 0;
~~~

toString() provides a more readable representation for logging and debugging, such as suffixes indicating public, module, package, private, or noaccess.

Do not use toString() as an authorization mechanism. Check lookupModes() or attempt to create the handle and handle IllegalAccessException per the API contract.

When logging a Lookup in production, avoid exposing sensitive internal information about classes or modules to public logs.

## 15. Common errors and exceptions

- IllegalArgumentException: the passed mode is not among the valid modes of the running Java version.
- IllegalAccessException: the Lookup has been reduced or the member is not accessible based on the lookup class, package, or module.
- NoSuchFieldException or NoSuchMethodException: the member does not exist or the name/type/signature does not match.
- Assuming dropLookupMode mutates the original Lookup: the API returns a new Lookup; the original object retains its old privileges.
- Assuming dropping PRIVATE keeps PROTECTED: PROTECTED is always removed when calling dropLookupMode on a normal Lookup.
- Assuming dropping PACKAGE clears only one bit: PRIVATE is also removed.
- Assuming dropping MODULE removes only MODULE: PACKAGE and PRIVATE are also removed.
- Assuming dropLookupMode revokes old handles: previously created MethodHandles can still be invoked.
- Confusing dropLookupMode with in: one API preserves the lookup class, while the other switches the lookup class.
- Unnecessarily sharing a full Lookup: the delegate can create handles beyond its needs.

## 16. Complete example: inspecting and dropping Lookup privileges

The following program creates a full Lookup, creates a handle to read a private field, and then drops privileges at the PRIVATE, PACKAGE, MODULE, and PUBLIC levels. It also demonstrates that the previously created handle continues to work.

**File DropLookupModeDemo.java:**

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;

public class DropLookupModeDemo {
    private int value = 42;

    private static boolean has(int modes, int mode) {
        return (modes & mode) != 0;
    }

    private static String describe(MethodHandles.Lookup lookup) {
        int modes = lookup.lookupModes();
        return "PUBLIC=" + has(modes, MethodHandles.Lookup.PUBLIC)
                + ", PRIVATE=" + has(modes, MethodHandles.Lookup.PRIVATE)
                + ", PROTECTED=" + has(modes, MethodHandles.Lookup.PROTECTED)
                + ", PACKAGE=" + has(modes, MethodHandles.Lookup.PACKAGE)
                + ", MODULE=" + has(modes, MethodHandles.Lookup.MODULE);
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup full = MethodHandles.lookup();
        MethodHandle existingGetter = full.findGetter(
                DropLookupModeDemo.class, "value", int.class);
        DropLookupModeDemo target = new DropLookupModeDemo();

        MethodHandles.Lookup noPrivate =
                full.dropLookupMode(MethodHandles.Lookup.PRIVATE);
        MethodHandles.Lookup noPackage =
                full.dropLookupMode(MethodHandles.Lookup.PACKAGE);
        MethodHandles.Lookup noModule =
                full.dropLookupMode(MethodHandles.Lookup.MODULE);
        MethodHandles.Lookup noPublic =
                full.dropLookupMode(MethodHandles.Lookup.PUBLIC);

        System.out.println("full: " + describe(full));
        System.out.println("drop PRIVATE: " + describe(noPrivate));
        System.out.println("drop PACKAGE: " + describe(noPackage));
        System.out.println("drop MODULE: " + describe(noModule));
        System.out.println("drop PUBLIC: " + describe(noPublic));

        try {
            noPrivate.findGetter(
                    DropLookupModeDemo.class, "value", int.class);
            throw new AssertionError("private lookup unexpectedly succeeded");
        } catch (IllegalAccessException expected) {
            System.out.println(
                    "reduced lookup cannot create private getter: true");
        }

        int value = (int) existingGetter.invokeExact(target);
        System.out.println("previously created handle still works: " + value);
    }
}
~~~

Compile with the Java 9 API and run on JDK 17 or later:

~~~bash
javac --release 9 -Xlint:all DropLookupModeDemo.java
java DropLookupModeDemo
~~~

Output:

~~~text
full: PUBLIC=true, PRIVATE=true, PROTECTED=true, PACKAGE=true, MODULE=true
drop PRIVATE: PUBLIC=true, PRIVATE=false, PROTECTED=false, PACKAGE=true, MODULE=true
drop PACKAGE: PUBLIC=true, PRIVATE=false, PROTECTED=false, PACKAGE=false, MODULE=true
drop MODULE: PUBLIC=true, PRIVATE=false, PROTECTED=false, PACKAGE=false, MODULE=false
drop PUBLIC: PUBLIC=false, PRIVATE=false, PROTECTED=false, PACKAGE=false, MODULE=false
reduced lookup cannot create private getter: true
previously created handle still works: 42
~~~

The example shows that the original Lookup retains all its privileges after the reduced versions are created. The noPrivate version cannot create a handle for the private field. The previously created existingGetter MethodHandle still reads value, proving that dropping privileges does not revoke an already issued capability.

## 17. Choosing a mode by requirement

| Delegation requirement | How to create the Lookup |
|---|---|
| Public access only | drop MODULE |
| Public and module access, no package/private | drop PACKAGE |
| Package access without private | drop PRIVATE |
| No member access allowed | drop PUBLIC |
| Keep original privileges and lookup class | Do not drop privileges; share only with genuinely trusted code |
| Switch lookup class | Lookup.in(newClass) |
| Need private access for a target class when conditions are met | MethodHandles.privateLookupIn |

Choose the minimum privilege the component needs. If the component only needs to invoke one operation, passing a specific MethodHandle can be easier to control than passing an entire Lookup.

## 18. Key takeaways

dropLookupMode is a Java 9 API for reducing the privileges of a MethodHandles.Lookup before delegating. It preserves the lookup class, creates a new Lookup, and does not modify the original object. Dropping PACKAGE also drops PRIVATE; dropping MODULE also drops PACKAGE and PRIVATE; dropping PUBLIC leaves the Lookup with no access privileges. PROTECTED and UNCONDITIONAL are stripped from normal Lookups. Use lookupModes() to inspect privileges. Most importantly, dropLookupMode does not revoke previously created MethodHandles, so reduce privileges before sharing a Lookup or issuing sensitive handles.

## 19. References

- [MethodHandles.Lookup – Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html)
- [MethodHandles.Lookup – Java SE 9 API](https://cr.openjdk.org/~jjg/java-javafx-jdk-docs/api/java/lang/invoke/MethodHandles.Lookup.html)