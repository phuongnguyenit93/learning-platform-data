# Created Handles and High-Privilege Lookups: Limiting Sharing Scope in Library Design

## 1. Problem: Who Holds Privileges After Creating a MethodHandle?

In module **JAVA_VERSION_JAVA18**, we explore Java 18 behaviors that remain useful on modern JDKs, including default UTF-8, the simple web server, Javadoc snippets, and verifying API contracts for resolvers, reflection, and `MethodHandle`. This lesson belongs to the **Lookup and Adapters** chapter, focusing on a practical library-design question: **if privileged code creates a handle to a private member and passes that handle to other code, does invocation permission travel with the handle?**

The critical answer: a validly created `MethodHandle` can be **passed and invoked elsewhere** according to its method type and target conditions. The permission checks required to *look up or create the handle* happen during handle creation; when another caller invokes the handle it received, the JVM does not re-run private access checks **against the new caller's class** the way it would if that caller called `findVirtual` itself. Consequently, a handle can act as an **access capability** to behavior the recipient could not look up on its own.

A `MethodHandles.Lookup` object is even more sensitive: a `Lookup` carrying appropriate lookup privileges can be used to **create additional handles** to any members those privileges permit. Exposing a richly privileged `Lookup` can inadvertently widen the set of members accessible to the recipient.

After this lesson, you will be able to:

- Distinguish a `Lookup`'s **lookup privilege** from an already-created `MethodHandle`'s **invocation capability**.
- Explain why `MethodHandles.lookup()` depends on the calling class and why returning `Lookup` from a library method can leak library privileges.
- Verify that sharing a handle to a private member differs from sharing a `Lookup` that allows further lookups.
- Analyze `bindTo`, `asType`, and other adapters: they alter how calls look, yet do not restore access checks for a new caller.
- Design public APIs around specific operations rather than accidentally exposing all private members externally.
- Recognize the boundaries of `privateLookupIn`, `publicLookup`, and JPMS on modern JDKs.

## 2. Two Objects Often Conflated

### 2.1. Lookup Is the Privilege to *Find and Create* Member Handles

A `MethodHandles.Lookup` describes a **lookup class** (`lookupClass()`) and **access modes** (`lookupModes()`). For example:

```java
MethodHandles.Lookup local = MethodHandles.lookup();

System.out.println(local.lookupClass());
System.out.println(local.lookupModes());
System.out.println(local.hasFullPrivilegeAccess());
```

`MethodHandles.lookup()` is caller-sensitive: when called directly **inside a method of a library class**, it creates a `Lookup` with identity and privileges tied to that library class, **not automatically carrying the identity of the class that called into the library method**. This matters especially for methods returning a `Lookup`.

A sufficiently privileged `Lookup` can invoke operations such as:

- `findStatic`, `findVirtual`, `findConstructor` to create method/constructor handles.
- `findGetter`, `findSetter` to create field-access handles, when access rules and field properties permit.
- `unreflect` and related operations to create handles from reflection metadata within appropriate privilege scope.
- `privateLookupIn`, when API and JPMS conditions are satisfied, to obtain a lookup suited to a target class.

Do not infer privileges solely from holding a variable of type `Lookup`. A restricted lookup and a full-privilege lookup can yield very different outcomes. `lookupModes()` is helpful for diagnostics, though testing actual operations on the target module and JDK remains essential.

### 2.2. MethodHandle Is the Capability to *Invoke a Chosen Behavior*

For example:

```java
MethodHandle handle = lookup.findVirtual(
        Service.class,
        "execute",
        MethodType.methodType(String.class, String.class));
```

Once created, `handle` captures the target and its method type. For an instance method, the handle type puts the **receiver as the first parameter**, so this example has type `(Service, String)String`. A caller receiving the handle can invoke:

```java
String result = (String) handle.invokeExact(service, "request");
```

Type matching at `invokeExact` still has to align strictly; the target can also throw exceptions or fail on a null receiver. Those are conditions **of invoking the handle**, not a re-lookup of `execute` using the current caller class's private privileges.

### 2.3. Quick Comparison

| What Is Shared | What the Recipient Gets | Primary Risk |
| --- | --- | --- |
| Only a member name string | Name information, no handle or access rights | Must look up the member using its own privileges |
| `MethodHandle` to one private method | Capability to invoke that **specific target** per handle type | Sensitive behavior can be invoked repeatedly |
| Handle after `bindTo` on a receiver | Capability to invoke target with a **fixed receiver** | Sensitive behavior can be accessed on that specific instance |
| Privileged `Lookup` for library class | Ability to create **many new handles** within lookup privilege scope | Access expands beyond the behavior originally meant to be shared |
| `publicLookup()` | Lookup limited to eligible public types/members | Cannot access private members; still needs clear public API design |
| Facade API returning controlled results | Only library-defined public operations | No raw handles or lookups to internal members are exposed |

## 3. Distinguishing Permission Checks at Lookup Time vs. Invocation Time

Suppose `Vault` has `private String readSecret()`.

**Outside code using only its own lookup:**

```java
MethodHandles.lookup().findVirtual(
        Vault.class,
        "readSecret",
        MethodType.methodType(String.class));
```

If the caller **lacks private access** to `Vault`, this operation can throw `IllegalAccessException` right when looking up the handle. Knowing the right types cannot substitute for access permission.

**Privileged code inside `Vault` creating a handle and passing it out:**

```java
// Written inside Vault, where lookup has access to readSecret():
MethodHandle exposed = MethodHandles.lookup().findVirtual(
        Vault.class,
        "readSecret",
        MethodType.methodType(String.class));
```

Once `exposed` is handed to other code, calling `exposed.invokeExact(vault)` exercises the **capability of the already-created handle**. The JVM does not require the external caller to first succeed at calling `findVirtual` on that private member itself.

The right mental model:

```text
Class A has permission to look up private member
    |
    +-- A's Lookup -- findVirtual --> Created MethodHandle
                                           |
                                           +-- A invokes handle
                                           |
                                           +-- B receives handle, invokes handle
                                               (same target/MethodType;
                                                no private re-lookup against B)

Class B calls findVirtual using B's own Lookup
    |
    +-- B's privileges checked at lookup step
        (may throw IllegalAccessException)
```

**Boundary:** This does not mean a handle bypasses all checks. `invokeExact` argument and return types must still match, `invoke` supports only defined conversions, a null receiver can still throw `NullPointerException`, and the target can still throw exceptions itself.

## 4. Runnable Experiment: Private Handles and a Shared Lookup

The test below deliberately includes two public methods **that should never appear in a production API**: `unsafeExportHandleForDemo` and `unsafeExportLookupForDemo`. They exist solely to observe the consequences of sharing privileges. Data uses the dummy string `demo-only`; never put real tokens in logs.

Save as **`HandleSharingDemo.java`**. `ExternalConsumer` is a **separate top-level class** in the same source file, in a different nest from `HandleSharingDemo.Vault`. It receives no private access via nestmate relationships.

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class HandleSharingDemo {
    public static final class Vault {
        private final String secret;

        private Vault(String secret) {
            this.secret = secret;
        }

        private String readSecret() {
            return secret;
        }

        // This is the proper public API with a clear behavioral scope.
        public String publicLabel() {
            return "Vault";
        }

        // FOR RISK DEMONSTRATION ONLY: leaks a private MethodHandle.
        public static MethodHandle unsafeExportHandleForDemo()
                throws NoSuchMethodException, IllegalAccessException {
            return MethodHandles.lookup().findVirtual(
                    Vault.class,
                    "readSecret",
                    MethodType.methodType(String.class));
        }

        // FOR RISK DEMONSTRATION ONLY: leaks Vault's lookup privileges.
        public static MethodHandles.Lookup unsafeExportLookupForDemo() {
            return MethodHandles.lookup();
        }
    }

    public static Vault createForDemo() {
        return new Vault("demo-only");
    }

    public static void main(String[] args) throws Throwable {
        ExternalConsumer.inspect(createForDemo());
    }
}

// Top-level class in a different nest from Vault, despite same package and source file.
class ExternalConsumer {
    static void inspect(HandleSharingDemo.Vault vault) throws Throwable {
        Class<HandleSharingDemo.Vault> owner =
                HandleSharingDemo.Vault.class;
        MethodType noArgumentsReturnsString =
                MethodType.methodType(String.class);

        // 1. This caller lacks permission to look up the private method directly.
        try {
            MethodHandles.lookup().findVirtual(
                    owner, "readSecret", noArgumentsReturnsString);
            throw new AssertionError("Expected IllegalAccessException");
        } catch (IllegalAccessException expected) {
            System.out.println("direct-lookup=IllegalAccessException");
        }

        // 2. Yet it can invoke the MethodHandle created and exported by Vault.
        MethodHandle leakedHandle =
                HandleSharingDemo.Vault.unsafeExportHandleForDemo();

        // findVirtual type includes Vault receiver: (Vault)String.
        String fromHandle = (String) leakedHandle.invokeExact(vault);
        System.out.println("exported-handle=" + fromHandle);

        // 3. A privileged Lookup can create MORE handles to private fields.
        MethodHandles.Lookup leakedLookup =
                HandleSharingDemo.Vault.unsafeExportLookupForDemo();

        MethodHandle getter =
                leakedLookup.findGetter(owner, "secret", String.class);

        String fromDerivedHandle = (String) getter.invokeExact(vault);
        System.out.println("derived-getter=" + fromDerivedHandle);

        // 4. bindTo removes the receiver parameter from the call type, not the capability.
        MethodHandle bound = leakedHandle.bindTo(vault);
        String fromBound = (String) bound.invokeExact();
        System.out.println("bound-handle=" + fromBound);

        // 5. publicLookup looks up only eligible public APIs.
        MethodHandle safePublicHandle =
                MethodHandles.publicLookup().findVirtual(
                        owner, "publicLabel", noArgumentsReturnsString);

        String label = (String) safePublicHandle.invokeExact(vault);
        System.out.println("public-api=" + label);
    }
}
```

Compile and run on JDK 18 or later:

```bash
javac HandleSharingDemo.java
java HandleSharingDemo
```

Expected output in a standard classpath environment:

```text
direct-lookup=IllegalAccessException
exported-handle=demo-only
derived-getter=demo-only
bound-handle=demo-only
public-api=Vault
```

### Why Are These Results Notable?

- `ExternalConsumer` **cannot find** the private method itself using its own direct lookup.
- When `Vault` returns a `MethodHandle` created with `Vault`'s privileges, outside code **can invoke the target** even though it could not call `findVirtual` itself.
- When `Vault` returns a `Lookup`, outside code can even create a handle **to the private `secret` field**, although the illustrative API initially meant only to share `readSecret`.
- `bindTo(vault)` changes the handle type to `()String`, because the receiver is bound upfront. The recipient **no longer needs to hold the `vault` variable** to invoke the bound handle; the capability persists.
- `publicLookup` finds `publicLabel`, a public method with an explicit contract; this is one way to confine lookup scope to public APIs.

**Important experiment limitation:** The classes in this example run in **the same unnamed module**. Having `ExternalConsumer`'s direct `MethodHandles.lookup().findVirtual` fail **does not prove the class is strictly isolated from private members**: within the same module, when API conditions are met, the caller could still request `MethodHandles.privateLookupIn` or use reflection to open access. This example is designed to distinguish **direct lookup privileges**, **shared handle capabilities**, and **shared `Lookup` privileges**—not to build a security sandbox. When designing library boundaries that need strict encapsulation, evaluate **named modules** and `exports`/`opens` declarations.

## 5. Why Returning a `Lookup` Is Usually Riskier Than Returning One Handle

Suppose a library class has multiple private members:

```java
final class AccountState {
    private String auditCode() { return "..."; }
    private String internalToken() { return "..."; }
    private int revision;
}
```

A `MethodHandle` pointing solely to `auditCode` permits invoking **one specific behavior** (plus adaptations built from that handle). However, if the library returns a full-privilege `Lookup` for `AccountState`, the recipient can attempt to create handles to `internalToken` or a getter for `revision`, as long as the lookup's current privileges allow it.

| Sharing Pattern | Intended Scope | What the Recipient Can Actually Do |
| --- | --- | --- |
| Return controlled result via public method | One specific behavior | Call the public API under library rules |
| Return handle to one private method | Selected target method | Invoke that method, including across repeated calls |
| Return handle with `bindTo` receiver | One behavior on one specific object | Invoke target using the bound receiver |
| Return `Lookup` with private privileges | A class/area open for further lookup | Create additional handles to other members within privilege scope |

**Do not treat `Lookup` merely as a convenient syntax builder.** It holds meaningful access privileges. If a utility method returns `MethodHandles.lookup()` to its caller, the returned object reflects the lookup where the **utility method actually called `lookup()`**, rather than automatically downgrading privileges to the recipient's privileges.

Simply renaming `unsafeExportLookupForDemo` to `getLookup()` does nothing to restrict the privileges inside the object. Data-flow design and how lookups/handles are created determine the actual sharing scope.

## 6. Do Adapters Make Privileges Safer?

`MethodHandle` supports many adapters to alter how callers pass arguments or receive results. These APIs remain supported on modern JDKs, yet you must distinguish **type adaptation** from **privilege reduction**.

### 6.1. `asType`: Changes Exposed Types, Does Not Re-Check Private Access

```java
MethodHandle raw = HandleSharingDemo.Vault
        .unsafeExportHandleForDemo();

// Change receiver parameter from Vault to Object.
// On invocation, the adapter casts Object back to Vault.
MethodHandle adapted = raw.asType(
        MethodType.methodType(String.class, Object.class));

Object receiver = HandleSharingDemo.createForDemo();
String observed = (String) adapted.invokeExact(receiver);
```

Creating an `(Object)String` adapter lets callers pass values with static type `Object`, without making `readSecret` public or forcing callers to re-look up the member. If an object not of type `Vault` is passed, the adapter can throw `ClassCastException`. Type and receiver checks remain, while the target capability is preserved.

### 6.2. `bindTo`: Fixes the Receiver, Narrowing the Target Object While Keeping Invocation Capability

```java
MethodHandle original = HandleSharingDemo.Vault
        .unsafeExportHandleForDemo();

HandleSharingDemo.Vault one = HandleSharingDemo.createForDemo();
MethodHandle forOneVault = original.bindTo(one);

// After bindTo: ()String.
String secret = (String) forOneVault.invokeExact();
```

`bindTo` creates a new handle by fixing the first reference parameter to a concrete value. It restricts calls to the bound receiver, yet **does not disable the capability to invoke the private method** on that receiver. Because a bound handle retains a reference to the receiver needed for invocation, consider object lifetimes when caching handles long-term.

### 6.3. `insertArguments` and Other Adapters

`MethodHandles.insertArguments` fixes one or more arguments; `filterReturnValue` applies a post-processing transform after the target; `dropArguments` introduces unused parameters. These adapters fit well when **designing a specific public behavior**, yet by themselves they do not reinstate caller-based access checks.

For instance, if a library **returns only** a handle whose output is filtered down to public information and **keeps** the raw handle private, the recipient has only the capability to invoke the filtered handle's behavior. Conversely, if the raw handle was already handed out earlier, creating more adapters cannot retract the capability already distributed.

Therefore, the question to ask is not "does the adapter make the handle safe?", but **"once this handle leaves the library, what exact behaviors can the caller execute?"**

## 7. `publicLookup`, `Lookup.in`, and `privateLookupIn`: Choosing Appropriate Privileges

### `MethodHandles.publicLookup()`

Use when a library only needs to look up `public` types and members accessible under corresponding rules:

```java
MethodHandles.Lookup publicOnly = MethodHandles.publicLookup();

MethodHandle size = publicOnly.findVirtual(
        String.class, "length", MethodType.methodType(int.class));
```

`publicLookup()` has a limited scope. It never resolves cases requiring private members. Even for public members, access still depends on the declaring type's accessibility and appropriate module boundaries.

### `Lookup.in(Class<?>)` and `dropLookupMode(int)`

Both APIs can shift the lookup class or deliberately lower privileges according to `Lookup` rules. **Never assume calling `in(...)` increases privileges on the new class**: a context-shifted lookup can lose privileges. When designing extension mechanisms, inspect `lookupClass()` and `lookupModes()` on the result and test against the actual target members.

If there is no sound reason to pass a privileged `Lookup` to external code, the simpler option is **do not export a lookup**. Privilege reduction should be guided by concrete API requirements and verified in the real module configuration.

### `MethodHandles.privateLookupIn(target, callerLookup)`

This API can produce a lookup allowing private access on the target **when permission and JPMS conditions are satisfied**. Across distinct named modules, you must consider module readability, the target package being opened via `opens`, and the input lookup's privileges. A downgraded lookup cannot request all privileges back merely by calling `privateLookupIn`.

Example module setup:

```java
module library.core {
    exports com.example.api;
    // Do not open internal packages to consumer modules.
}
```

In this layout, a consumer in another named module cannot rely solely on `exports com.example.api` to gain deep reflection access to private members in unopened packages. If a library intentionally opens a package with `opens` to a test module, that is an explicit privilege-granting decision to document clearly. Using `publicLookup` or handing out a specifically scoped pre-created handle each serve their own roles and do not replace proper module design.

**Do not be misled:** JPMS governs **direct lookup/reflective access** by module and privilege; it does not prevent an already-privileged library from deliberately handing an already-created capability to another party. Returning a raw handle to a private method still grants execution of the target, even if the consumer lacks permission to look up that target itself.

## 8. Designing Library APIs With Clear Sharing Boundaries

When a library needs private methods or constructors for internal logic, separate two goals:

- **Internal library needs strong capability:** an appropriate `Lookup` to find handles; handles are kept inside the owning class/object and used for internal needs.
- **Library consumers need stable behavior:** a public method or public interface with clear input, output, parameter validation, and error policies.

A simple pattern:

```java
public final class TokenLibrary {
    private TokenLibrary() {}

    // Internal data for illustration only.
    private static final String INTERNAL = "demo-only";

    private static String sensitiveOperation() {
        return INTERNAL;
    }

    // Intentionally defined public API: returns only a public label.
    public static String publicSummary() {
        return "TokenLibrary ready";
    }

    // Do not expose MethodHandles.lookup() or a handle
    // to sensitiveOperation() in the public API.
}
```

If an application needs a callback as a `MethodHandle`, return only a handle to **a behavior explicitly approved for the recipient** and keep other high-privilege handles/lookups private. Verify `MethodType` and how callers use `invokeExact`/`invoke` precisely. A handle to a selected public method is generally easier to scope than a lookup capable of finding additional members.

Practical principles:

1. **Avoid exporting privileged `Lookup` instances.** Never add a public `getLookup()` method just to save a few lines of consumer code.
2. **Avoid exporting raw private handles.** Granting a handle grants capability to invoke the target within matching type/receiver rules.
3. **Keep sensitive handles internal.** For example, store them in `private static final` fields where appropriate, avoiding leakage via public APIs or unintended callbacks.
4. **Expose the minimum required capability.** If a consumer only needs a value, return the value or a public interface with a concrete policy.
5. **For bound handles, watch receivers and lifetimes.** `bindTo` retains the target object, extending how long that object stays alive.
6. **Do not treat adapters as a general grant/revoke privilege system.** `asType` alters types, `bindTo` fixes arguments; they do not rewrite permission checks from when the original handle was created.
7. **State module boundaries explicitly.** Use `exports` for public APIs and selective `opens` only when deep reflection is truly needed. Never use classpath run results as default assumptions for named modules.

If invocation capability needs to be revocable, the library must design an explicit state check into the exported behavior (such as a callback checking state on each call). **Clearing a handle reference field inside the library does not revoke references to handles already handed out**; overwriting a field holding a handle does not disable old handles held by consumers.

## 9. Testing Privilege Boundaries as a Library Contract

A test suite should have two verification layers: **lookup capability** and **behavior after sharing a capability**. Do not rely solely on `findVirtual` failing from a given caller.

| Scenario | How to Test | Valid Conclusion |
| --- | --- | --- |
| Caller in another nest looks up private method | Call `findVirtual` using caller's `MethodHandles.lookup()` | Shows whether that caller has direct lookup privileges |
| Library creates handle and passes it out | Caller invokes handle using provided `MethodType` | Shows the specific capability enables executing the target |
| Library passes out `Lookup` | Caller tries creating getter/handle to a second member | Exposes expanded lookup surface from the shared lookup |
| Handle with `bindTo` | Invoke without passing receiver | Confirms receiver is bound and capability still works |
| Adapted handle via `asType` | Invoke with changed call-site type | Distinguishes successful type conversion from target access rights |
| Using `publicLookup` | Look up accessible public member | Verifies permitted public API scope |
| Consumer in another named module | Run with explicit `exports`/`opens` declarations | Establishes real JPMS bounds without extrapolating from classpath examples |

Tests of library-consumer interaction should run on a documented JDK version in a module configuration matching production; `HandleSharingDemo` itself can run directly on the classpath to observe capability-transfer steps. Avoid placing real secrets in logs or drawing conclusions from a `Lookup`'s name without checking how it was created.

### Questions to Ask During API Review

- Does any public method return a `MethodHandles.Lookup` or a `MethodHandle` to an internal member? Why would the consumer need that privilege?
- Does the consumer genuinely need to **invoke one behavior** or **look up arbitrary other members**?
- Does the handle bind a receiver via `bindTo` or close over internal state that extends data retention?
- Does the adapter only change argument types/values, or has the library actually defined a bounded behavioral contract?
- In named module builds, which packages are `exports`, which are `opens`, and who is the target recipient?
- When disabling a feature or closing a session, how will previously handed-out handles behave?

## 10. Scenario Exercises

**Case 1 — Different lookup privileges, same handle.** Class A has access to `private String secret()`; class B cannot look up that private method with B's `MethodHandles.lookup()`. A gives B an already-created handle. Can B invoke the handle?

**Hint:** Yes, if B satisfies the invocation types and the target's runtime conditions. B does not need to re-run `findVirtual`. Separate B's lookup failure from its ability to invoke the handle created by A.

**Case 2 — Leaking one handle vs. leaking a Lookup.** `getSecretHandle()` returns a handle to one private method; `getPrivilegedLookup()` returns a full-privilege `Lookup` for the owning class. Which one can give the consumer the ability to look up additional private fields?

**Hint:** `Lookup` can be used to create further handles within its privilege scope. The initial handle grants only the chosen target capability, even though the caller can build adapters around that same target.

**Case 3 — Is `bindTo` completely safe?** A library returns a bound handle that no longer accepts a receiver. Does it still let callers run the private operation? What else should you check?

**Hint:** It still invokes the target on the bound receiver. Check whether the target performs sensitive actions, what state the receiver holds, and whether the handle keeps the receiver alive longer than desired.

**Case 4 — Does `asType` drop privileges?** A private handle of type `(Vault)String` is converted to `(Object)String`. Then a consumer succeeds in calling it with an `Object`-typed reference holding a `Vault`. What conclusion fits?

**Hint:** The adapter changed the call-site visible type and applied a cast back to `Vault`. It neither made the private method public nor forced the consumer to re-look up the private member.

**Case 5 — Separating classpath and modules.** Classpath tests show `ExternalConsumer` can use `privateLookupIn` to access `Vault` in the same unnamed module. When moving `Vault` into a named module without `opens` on its internal package to the consumer, can you assume the outcome stays the same?

**Hint:** No. You must verify module readability, `opens` declarations, input lookup privileges, and the actual deployment configuration.

## 11. Key Principles to Remember

1. **A `Lookup` is a lookup capability**, whereas an **already-created `MethodHandle` is an invocation capability** for a specific target and type.
2. Private access required to create a handle is checked at lookup time. Another caller can invoke a **shared handle**, even if that caller could not find the member with its own lookup.
3. `MethodHandles.lookup()` reflects the class calling that method. Returning a privileged `Lookup` from a library can let consumers create many more handles than originally intended.
4. `bindTo` fixes a receiver; `asType` adapts types; adapters do not reinstate private access checks for new callers.
5. `publicLookup` and JPMS govern lookup scope, yet **do not revoke** the capability of a raw private handle a library has already exported.
6. **Same unnamed module** is not an encapsulation boundary equivalent to two named modules with controlled `opens`; experiments must state their environment clearly.
7. Library APIs should expose concrete behaviors, keep privileged lookups/handles private, and audit exported capabilities as part of the maintenance contract.

Good design means clearly establishing **who needs to execute which behavior**, creating a properly scoped capability, and actively managing how it is shared. This principle applies to `MethodHandle` and `Lookup` on modern JDKs.
