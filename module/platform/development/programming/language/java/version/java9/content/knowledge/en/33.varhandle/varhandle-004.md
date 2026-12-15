# Access Checking When Creating a VarHandle

`VarHandle` is a typed reference to a variable or an element location, enabling reads, writes, and atomic operations with multiple memory ordering levels. When creating a handle for a field of a class, Java must determine whether the requesting code has permission to access that field. This permission is checked based on the `MethodHandles.Lookup` used to find the field.

The key point is that **member access permissions are checked when creating the VarHandle**. Once a handle has been created successfully, code holding the handle can invoke the access modes supported by the handle without re-checking field visibility on every call. Therefore, a VarHandle pointing to a private field is a capability: only pass that handle to trusted code.

## 1. Lookup is the source of access permissions

The factory methods for finding fields reside on `MethodHandles.Lookup`:

- `MethodHandles.lookup()` creates a Lookup carrying the privileges of the class where the call is made. This is the usual choice when a class wants to create handles for its own members.
- `MethodHandles.publicLookup()` has only public access privileges, used for public classes and public members in appropriately exported module packages.
- `MethodHandles.privateLookupIn(targetClass, callerLookup)` creates a Lookup with private access to `targetClass` if the caller satisfies the access conditions of the Java Platform Module System.
- `lookup.in(targetClass)` switches the lookup context to another class without automatically elevating privileges. A Lookup cannot use `in` to grant itself private access that it does not already possess.

A Lookup is bound to a lookup class and a set of lookup modes. It is not an object representing JVM-wide permissions. The permissions it holds are determined where the Lookup is created and can be narrowed when transitioning.

For example, if `Main` calls `MethodHandles.lookup()`, the lookup class is `Main`. Having `Main` in the same package as `Account` can allow package-private access, but does not automatically grant access to private fields of another top-level class.

## 2. findVarHandle and findStaticVarHandle

Use the right factory according to the field kind:

```java
VarHandle instanceHandle = lookup.findVarHandle(
        Account.class,
        "balance",
        int.class
);

VarHandle staticHandle = lookup.findStaticVarHandle(
        Account.class,
        "nextId",
        int.class
);
```

`findVarHandle` looks up an instance field. When calling an access mode, the receiver must be passed first:

```java
int value = (int) instanceHandle.get(account);
instanceHandle.set(account, 125);
```

`findStaticVarHandle` looks up a static field. No receiver needs to be passed:

```java
int next = (int) staticHandle.get();
staticHandle.set(2);
```

The field name and field type must match exactly. `int.class` is not equivalent to `Integer.class`, nor is another numeric type such as `long.class` automatically converted. If no field matching the declared name and type is found, the factory method can throw `NoSuchFieldException`.

You must also use the correct field kind. `findVarHandle` is for instance fields; `findStaticVarHandle` is for static fields. Requesting the wrong kind will fail to create a handle and may result in `IllegalAccessException`.

## 3. Permissions are checked at handle creation time

When calling `findVarHandle` or `findStaticVarHandle`, the Lookup checks class, package, member visibility, and relevant module access rules. If the caller lacks permission, the method throws `IllegalAccessException`.

For example, `publicLookup()` can create a handle for a public field of a public class in an exported package. That same Lookup cannot create a handle for a private field.

If a private handle has been created successfully using a Lookup with sufficient privileges, code receiving the handle can invoke its supported access modes. It does not need its own private access to the class containing the field. This is why a handle should be treated as a capability and not shared indiscriminately.

This does not mean every access mode call is guaranteed to succeed. When using the handle, the JVM still verifies runtime conditions such as whether the receiver has the right type, coordinates are valid, value types match, and the access mode is supported. Checking field visibility and checking the validity of each individual access are two distinct steps.

## 4. Accessing private fields with privateLookupIn

If another class needs to access a private field, `privateLookupIn` is the appropriate API when module permissions allow:

```java
MethodHandles.Lookup privateLookup =
        MethodHandles.privateLookupIn(
                Account.class,
                MethodHandles.lookup()
        );

VarHandle balanceHandle = privateLookup.findVarHandle(
        Account.class,
        "balance",
        int.class
);
```

The caller Lookup must hold the necessary lookup modes, including private and module access. When the target class resides in another module, the caller's module must read the target module and the package containing the target class must be open to the caller module.

In an application not using named modules (unnamed module), module checks are generally simpler. When deploying with named modules, module relationships must be explicitly declared.

Example module structure:

```java
// module-info.java of module app
module app {
    requires model;
}
```

```java
// module-info.java of module model
module model {
    exports com.example.model to app;
    opens com.example.model to app;
}
```

Here:

- `requires model` creates a readability relationship so module `app` reads module `model`.
- `exports com.example.model to app` allows code in `app` to access exported public types and members in the package.
- `opens com.example.model to app` allows deep-access APIs such as `privateLookupIn` to perform private access within that package, provided the remaining Lookup conditions are satisfied.

`exports` and `opens` do not substitute for one another. Exporting a package permits public access under module rules; opening a package permits deeper access. Do not open an entire module or package more broadly than actually needed.

If the package is not open to the caller module, `privateLookupIn` across module boundaries fails with `IllegalAccessException`. This can be resolved by adjusting the module descriptor of the module owning the class, if the design and deployment permissions allow; do not attempt to circumvent module rules.

## 5. Complete example: public lookup, private lookup, and static field

This example uses two files to ensure `Main` and `Account` are two separate top-level classes. This clearly illustrates that `Main`'s lookup does not inherently have private access to `Account`'s fields.

**Account.java**

```java
public class Account {
    private int balance = 100;
    public int id = 7;
    private static int nextId = 1;
    private final int code = 9;
}
```

**Main.java**

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public class Main {
    public static void main(String[] args) throws Exception {
        Account account = new Account();
        MethodHandles.Lookup callerLookup = MethodHandles.lookup();

        try {
            callerLookup.findVarHandle(
                    Account.class, "balance", int.class);
            throw new AssertionError("Unexpected private-field access");
        } catch (IllegalAccessException expected) {
            System.out.println("Ordinary lookup denied: "
                    + expected.getClass().getSimpleName());
        }

        VarHandle publicId = MethodHandles.publicLookup()
                .findVarHandle(Account.class, "id", int.class);
        System.out.println("Public lookup read id: " + publicId.get(account));

        MethodHandles.Lookup accountLookup =
                MethodHandles.privateLookupIn(Account.class, callerLookup);

        VarHandle balance = accountLookup.findVarHandle(
                Account.class, "balance", int.class);

        System.out.println("Private lookup read balance: "
                + balance.get(account));
        balance.set(account, 125);
        System.out.println("Balance after set: " + balance.get(account));
        System.out.println("SET supported: "
                + balance.isAccessModeSupported(VarHandle.AccessMode.SET));

        VarHandle nextId = accountLookup.findStaticVarHandle(
                Account.class, "nextId", int.class);
        System.out.println("Static field before update: " + nextId.get());
        nextId.set(2);
        System.out.println("Static field after update: " + nextId.get());

        try {
            accountLookup.findVarHandle(
                    Account.class, "balance", long.class);
            throw new AssertionError("Unexpected field type match");
        } catch (NoSuchFieldException expected) {
            System.out.println("Wrong field type denied: "
                    + expected.getClass().getSimpleName());
        }

        VarHandle code = accountLookup.findVarHandle(
                Account.class, "code", int.class);
        System.out.println("Final field read: " + code.get(account));
        System.out.println("Final field SET supported: "
                + code.isAccessModeSupported(VarHandle.AccessMode.SET));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 -Xlint:all Account.java Main.java
java Main
```

Stdout output:

```text
Ordinary lookup denied: IllegalAccessException
Public lookup read id: 7
Private lookup read balance: 100
Balance after set: 125
SET supported: true
Static field before update: 1
Static field after update: 2
Wrong field type denied: NoSuchFieldException
Final field read: 9
Final field SET supported: false
```

The example demonstrates these cases:

1. `Main`'s ordinary Lookup cannot access the private `balance` field of the top-level class `Account`.
2. Public lookup can create a handle for the public `id` field.
3. `privateLookupIn` creates a Lookup with private access to `Account`; the handle can read and write `balance`.
4. The static field `nextId` is looked up with `findStaticVarHandle` and accessed without a receiver.
5. An incorrect field type is not automatically cast; name and type must match.
6. A `final` field can still be read, but the `SET` access mode is not supported.

## 6. Checking access modes after obtaining a handle

Having permission to access a field does not mean every operation is permitted. Each VarHandle supports a set of access modes depending on the variable type and characteristics.

Common modes:

| Access mode | Meaning |
|---|---|
| `GET` / `SET` | Read or write with plain memory semantics |
| `GET_VOLATILE` / `SET_VOLATILE` | Read or write with volatile memory semantics |
| `GET_ACQUIRE` / `SET_RELEASE` | Acquire read or release write |
| `COMPARE_AND_SET` | Atomically compare and update if the current value matches |
| `COMPARE_AND_EXCHANGE` | Return the observed value and attempt an atomic update |
| `GET_AND_SET` / `GET_AND_ADD` | Atomically update and return the previous value |

Use `isAccessModeSupported(mode)` to check a mode before selecting a dynamic operation. Example:

```java
if (handle.isAccessModeSupported(VarHandle.AccessMode.COMPARE_AND_SET)) {
    boolean changed = handle.compareAndSet(receiver, expected, update);
}
```

A `final` field only supports read operations; write and update modes are not supported. Different variable types may also not support all modes; for instance, atomic addition is only valid for numeric types supported by the API.

Memory ordering and access permissions are two independent axes. `GET_VOLATILE` does not grant extra private access; it merely selects the memory semantics for a read on an already validly created handle.

## 7. Common errors and how to handle them

| Situation | Result or cause | How to handle |
|---|---|---|
| Using public lookup for a private field | `IllegalAccessException` | Use a Lookup with appropriate privileges or design a public API instead |
| Using `lookup.in` expecting private access | Lookup privileges are not elevated | Use `privateLookupIn` if access conditions allow |
| Target module does not open the package | `privateLookupIn` is denied | Verify readability and declare a narrowly scoped `opens` |
| Using `findVarHandle` with wrong name or type | `NoSuchFieldException` | Check exact field name and declared type |
| Using `findVarHandle` for a static field | Wrong factory type | Use `findStaticVarHandle` |
| Using `findStaticVarHandle` for an instance field | Wrong factory type | Use `findVarHandle` |
| Calling an unsupported access mode | `UnsupportedOperationException` | Check `isAccessModeSupported` |
| Passing wrong receiver or value type | Type check fails at access time | Use the right receiver and coordinate/value types |

Do not use a Lookup with broader privileges than necessary just to avoid API design. If multiple components need to modify `balance`, consider providing domain methods such as `deposit` or `withdraw` instead of sharing a private handle directly.

## 8. Safe design rules

- Create the Lookup in the class responsible for owning the access operation.
- Only use `privateLookupIn` when there is a clear need and the target module allows it.
- Do not share private VarHandles with untrusted code; any recipient of the handle can invoke the access modes it supports.
- Do not confuse successfully creating a handle with all access modes being supported.
- Verify the exact field name, type, and static/instance kind.
- Use `isAccessModeSupported` when access modes are determined at runtime.
- Keep packages in modules closed by default; open a specific package only to modules that require deep access.
- When field-level manipulation is not needed, prefer a public domain API to preserve invariants and data ownership.

VarHandle enables direct operations on variables with explicit memory semantics, but access permissions must be granted intentionally. `MethodHandles.Lookup` determines which fields code can create handles for; `privateLookupIn` grants private access only when module rules allow; and access modes determine what kinds of operations a handle supports. Understanding these three layers prevents `IllegalAccessException`, module misconfigurations, and inadvertent leaks of private access capabilities.