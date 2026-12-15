# Reflection on an Existing Class Object: Hidden Classes in Java 15+

## 1. Objectives and Scope

A **hidden class** is a class defined by the JVM to serve runtime-generated code, such as framework and runtime infrastructure. This feature was officially introduced in **Java 15 (JEP 371)** and remains present in modern Java. Its core characteristic: a hidden class **has no binary name for other classes to reference directly in their constant pools**, so it cannot be located by calling ordinary `Class.forName(...)`.

However, once a program **already holds a `Class<?>` object pointing to a hidden class**, that object still supports familiar reflection operations: checking the class kind, inspecting constructors, fields, and methods, testing instance types, and—when permitted—instantiating objects or invoking methods.

This lesson focuses on **reflection on an existing `Class<?>`**, without requiring you to build a bytecode generator. A small example creates a hidden class from the bytecode of a compiled template class so you have runnable data; once `Class<?>` is obtained, the main focus is **reading metadata and performing reflection**.

After this lesson, you will be able to:

- Use `Class.isHidden()` (Since 15) to identify a hidden class.
- Understand how a hidden class's `getName()` differs from a binary name, while `getCanonicalName()` returns `null`.
- Use `getDeclaredMethods()`, `getDeclaredMethod(...)`, `getDeclaredFields()`, `getDeclaredField(...)`, and `getDeclaredConstructor(...)` on a received `Class<?>`.
- Distinguish between **inspecting metadata** and **having permission to access or invoke a member**.
- Invoke constructors, call methods using `java.lang.reflect`, and check `isInstance(...)` when access conditions permit.
- Avoid relying on unstable runtime names and avoid treating a hidden class as a class reloadable by name.

## 2. How Does a Hidden Class Differ from an Ordinary Class?

Example with an ordinary class:

```java
Class<?> normal = String.class;
System.out.println(normal.isHidden()); // false
System.out.println(normal.getName());  // java.lang.String
```

An ordinary class has a **binary name** (for example, `java.lang.String`), so it can generally be looked up via `Class.forName("java.lang.String")` if it is within the appropriate loading scope.

By contrast, a hidden class created by `MethodHandles.Lookup.defineHiddenClass(...)` has these characteristics:

| Topic | Ordinary Class | Hidden Class |
| --- | --- | --- |
| Has a representative `Class<?>` | Yes | **Yes** |
| `Class.isHidden()` | `false` | **`true`** |
| `Class.getName()` | Binary name, e.g., `pkg.Sample` | Form `N/suffix`, containing a `/` |
| `Class.getCanonicalName()` | May have a canonical name | **`null`** |
| Discoverable via `Class.forName(...)` | Usually yes, depending on class loader | **No** |
| Inspect fields/methods/constructors via reflection once holding `Class<?>` | Yes | **Yes** |
| Invoke methods via reflection if privileges allow | Yes | **Yes** |
| Writable as a class literal `HiddenType.class` in standalone code | Yes for accessible named types | Cannot name the hidden class in ordinary Java syntax |

A hidden class's name carries a JVM-assigned suffix, conceptually like `sample.Generated/0x...`. **Never hardcode the suffix**: it is not a stable name for configuration, serialization, or `Class.forName`. Keep and pass the **actual `Class<?>` reference**, or pass an instance/handle returned by the class-defining API.

Do not infer `isHidden()` from `$` in the name, `isSynthetic()`, `isAnonymousClass()`, or package placement. Those are distinct concepts. The method that accurately answers the hidden-class question is **`Class.isHidden()`**.

## 3. Where Does an Existing Class Object Come From?

Valid ways to obtain `Class<?>` in current Java:

1. **Framework / code-generating code:** the component defining the hidden class returns a `MethodHandles.Lookup`; `lookup.lookupClass()` is the `Class<?>` representing that hidden class.
2. **Existing instance:** `instance.getClass()` returns the object's real `Class<?>`, even when its runtime type is a hidden class.
3. **APIs returning `Class<?>` or `java.lang.reflect.Member`:** use the supplied class reference directly; do not try to reverse-engineer a name and reload it.
4. **Other reflection metadata:** `Method.getDeclaringClass()`, `Field.getDeclaringClass()`, and `Constructor.getDeclaringClass()` tell you which class actually declares the member.

The key is the **existing `Class<?>` object**. If an API returns `Class<?> hiddenType`, you can use:

```java
boolean hidden = hiddenType.isHidden();
String runtimeName = hiddenType.getName();
java.lang.reflect.Method[] declared = hiddenType.getDeclaredMethods();
```

This is **code in a context that already has a `hiddenType` variable**, not a standalone runnable program. You neither need to nor can "restore" the hidden class using `Class.forName(runtimeName)`.

**Distinguish two steps:** defining a hidden class from bytecode via `Lookup.defineHiddenClass` belongs to the component owning the bytecode and lookup privileges. Reflecting on a returned `Class<?>` requires only the Class reference, though member interactions must still pass access checks.

## 4. Key Reflection Methods on Class

### 4.1. Identification and Reading Metadata

| API | Result / Meaning |
| --- | --- |
| `type.isHidden()` | `true` if the object represents a hidden class |
| `type.getName()` | Runtime name; for hidden classes, `N/suffix`, not a binary name |
| `type.getCanonicalName()` | `null` for hidden classes |
| `type.getPackageName()` | Package name, useful for checking context |
| `type.getModule()` | Module containing the class, useful for understanding access limits |
| `type.getClassLoader()` | Defining loader bound to the class; does not make the hidden class name reloadable |
| `type.isInstance(value)` | Checks whether an object is assignment-compatible with this type |
| `type.isAssignableFrom(otherType)` | Checks type assignability between two `Class<?>` objects |

Per Javadoc, `getName()` on a hidden class is `N + "/" + suffix`, where `N` comes from the name in the defining class file. The `/` character makes the resulting string **not a valid binary name**. `getCanonicalName() == null` also holds for **some other class kinds** such as local and anonymous classes, so `null` alone does not prove a class is hidden; `isHidden()` is required.

### 4.2. Methods, Fields, and Constructors

| API | Lookup Scope |
| --- | --- |
| `getDeclaredMethods()` | Methods **declared directly**, including public and non-public; excludes purely inherited methods |
| `getMethods()` | Public methods of the type plus inherited public methods |
| `getDeclaredMethod("m", types...)` | Finds a directly declared method matching name and **exact parameter types** |
| `getDeclaredFields()` | Fields declared directly, including private fields |
| `getDeclaredField("f")` | Finds a directly declared field by name |
| `getDeclaredConstructors()` | Declared constructors |
| `getDeclaredConstructor(types...)` | Finds a constructor by parameter types |
| `getInterfaces()`, `getSuperclass()` | Reads type hierarchy relationships when appropriate |

**Do not confuse obtaining a `Method`/`Field` object with permission to invoke or read the member.** For instance, `getDeclaredField("secret")` can return metadata for a `private` field, yet `field.get(instance)` must still pass access checks. In JDKs with the module system, strong encapsulation and module openness can also affect `trySetAccessible()`.

The element order in arrays returned by `getDeclaredMethods()` or `getDeclaredFields()` **is not a stable ordering contract**. If a framework needs deterministic display order, sort explicitly by your own criteria rather than assuming `methods[0]` is a specific method.

## 5. Standalone Java 15+ Example: Reflecting on an Existing Class<?>

The following program uses a `Template` class as a trusted source of bytecode. Defining the hidden class simply provides a `Class<?>` to inspect, rather than requiring you to build a bytecode generator. All subsequent inspection and invocation operate on **`hiddenType`**.

Save the program as **`HiddenReflectionDemo.java`**:

```java
import java.io.InputStream;
import java.lang.invoke.MethodHandles;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;

public final class HiddenReflectionDemo {
    public static final class Template {
        public Template() {}

        public String greet(String who) {
            return "Hello, " + who;
        }

        private final int code = 7;
    }

    public static void main(String[] args) throws Exception {
        // Only to obtain real sample bytecode compiled alongside the program.
        byte[] bytes;
        try (InputStream stream = Template.class.getResourceAsStream(
                "HiddenReflectionDemo$Template.class")) {
            if (stream == null) {
                throw new IllegalStateException("class bytes unavailable");
            }
            bytes = stream.readAllBytes();
        }

        // Java 15+: define a hidden class from trusted bytecode.
        MethodHandles.Lookup hiddenLookup =
                MethodHandles.lookup().defineHiddenClass(bytes, false);

        // From here on, assume the system already holds this Class<?>.
        Class<?> hiddenType = hiddenLookup.lookupClass();

        System.out.println("isHidden: " + hiddenType.isHidden());
        System.out.println("ordinaryIsHidden: " + Template.class.isHidden());
        System.out.println("nameHasSlash: "
                + hiddenType.getName().contains("/"));
        System.out.println("canonicalNull: "
                + (hiddenType.getCanonicalName() == null));
        System.out.println("sameType: "
                + (hiddenType == Template.class));

        // Reflection directly on the provided Class<?>.
        Constructor<?> constructor = hiddenType.getDeclaredConstructor();
        Method greet = hiddenType.getDeclaredMethod("greet", String.class);
        Field field = hiddenType.getDeclaredField("code");
        Object object = constructor.newInstance();

        System.out.println("constructorNameMatches: "
                + (constructor.getDeclaringClass() == hiddenType));
        System.out.println("methodName: " + greet.getName());
        System.out.println("fieldType: " + field.getType().getName());
        System.out.println("instanceOfHidden: "
                + hiddenType.isInstance(object));
        System.out.println("invoke: " + greet.invoke(object, "Lan"));

        // Hidden class cannot be looked up again by getName().
        try {
            Class.forName(hiddenType.getName());
            System.out.println("forName: unexpected");
        } catch (ClassNotFoundException expected) {
            System.out.println("forName: ClassNotFoundException");
        }
    }
}
```

Run with a JDK supporting target Java 15:

```bash
javac --release 15 HiddenReflectionDemo.java
java HiddenReflectionDemo
```

**Exact stdout** (example compiled with `javac --release 15` and run on a modern JDK):

```text
isHidden: true
ordinaryIsHidden: false
nameHasSlash: true
canonicalNull: true
sameType: false
constructorNameMatches: true
methodName: greet
fieldType: int
instanceOfHidden: true
invoke: Hello, Lan
forName: ClassNotFoundException
```

The program avoids printing the full `getName()` because the JVM-assigned hidden class suffix can vary on every run. Instead of comparing a dynamic name against a fixed string, it checks stable properties: **containing `/`** and `isHidden() == true`.

### 5.1. Explaining the Output and Flow

1. `Template.class.getResourceAsStream(...)` reads the `HiddenReflectionDemo$Template.class` file emitted by `javac`. If missing, the program reports a clear error. `InputStream.readAllBytes()` has been available since before Java 15 and works here.
2. `MethodHandles.lookup().defineHiddenClass(bytes, false)` creates a **new class** from the bytes and returns a `Lookup` bound to it. `false` means initialization is not requested immediately at definition time; using the constructor afterward triggers initialization appropriately. This is bytecode from the demo program, not arbitrary user-supplied bytecode.
3. `hiddenLookup.lookupClass()` returns `Class<?> hiddenType`. From this point, the Class object is the **actual source of truth**, with no need to know the dynamically generated name.
4. `Template.class.isHidden() == false` whereas `hiddenType.isHidden() == true`: sharing a bytecode template does not make the two types the same runtime class.
5. `getDeclaredConstructor()` finds the no-arg constructor. `getDeclaredMethod("greet", String.class)` finds the method taking `String`. `getDeclaredField("code")` finds the private field and only reads the **field's type** (`int`).
6. Because the constructor and method in the template are `public` with matching access, `constructor.newInstance()` creates an instance and `greet.invoke(object, "Lan")` returns `"Hello, Lan"`.
7. `hiddenType.isInstance(object)` returns true, proving the created object belongs to the hidden class runtime type.
8. `Class.forName(hiddenType.getName())` throws `ClassNotFoundException` because the string from `getName()` is not a binary name usable for hidden-class lookup.

**Run note:** this example is written to be compiled from source while keeping the nested `.class` file on the classpath; do not copy only `HiddenReflectionDemo.class` without `HiddenReflectionDemo$Template.class`. Running inside a modular project or framework must follow the corresponding resource/class-file packaging rules.

## 6. Once You Have an Instance, Use `getClass()`, Not Name Lookup

In real applications, a framework may hand you an object whose runtime type is a hidden class; you do not necessarily see the `defineHiddenClass` step:

```java
Object generatedInstance = getObjectFromFramework(); // Illustrative helper.
Class<?> actualType = generatedInstance.getClass();

if (actualType.isHidden()) {
    Method method = actualType.getDeclaredMethod("greet", String.class);
    // Invoke only when signature and access permissions allow.
}
```

This snippet **only illustrates code inside a method**, since `getObjectFromFramework()` is a descriptive placeholder, not a real Java API. In production code, replace it with the actual API of your framework; do not guess which APIs return hidden classes.

Once holding `generatedInstance` and `actualType`, `isInstance` checks type compatibility. However, `generatedInstance instanceof SomeKnownInterface` can still work **if** the hidden class implements a named interface the program already knows. The fact that a hidden class cannot be named directly **does not stop** its instances from being used through interfaces, superclasses, or reflection if the system is designed that way.

If a framework returns only a **class name string**, without providing `Class<?>`, an instance, or a framework-managed registry/API, you cannot assume `Class.forName(name)` will restore that hidden class. API design should pass a handle or concrete interface/object when further interaction is required.

## 7. Finding Metadata Does Not Imply Access Permission

Java Reflection still enforces access checks. Typically:

- `getDeclaredMethod`/`getDeclaredField` can return metadata for non-public members, yet `invoke`/`get`/`set` can throw `IllegalAccessException` when privileges are lacking.
- `Method.invoke` can throw `InvocationTargetException`, wrapping an exception thrown by the target method itself. When handling errors, inspect `getCause()` to obtain the underlying business exception.
- When `getDeclaredMethod` cannot find the requested name/signature, it throws `NoSuchMethodException`; `getDeclaredField` similarly throws `NoSuchFieldException`.
- `Constructor.newInstance` can fail on abstract types, bad arguments, or exceptions thrown by the constructor; the example above provides a public no-arg constructor.
- `trySetAccessible()` grants reflective access **only if Java access and module policies allow it**. It can return `false`; do not rely on `--add-opens` module overrides unless there is a valid operational contract.

Example **for illustration only**, assuming you already hold `Field field` and `Object object`:

```java
if (field.trySetAccessible()) {
    Object value = field.get(object);
    System.out.println(value);
} else {
    System.out.println("Cannot access field in this module context");
}
```

In the complete example in Section 5, we **did not need** to read the value of the private `code` field: `field.getType()` reads only metadata and does not require reading the field value. Separating these concerns helps code work reliably across module boundaries.

**A hidden class is not a sandbox or an absolute security boundary.** It mainly limits referencing and discovery by binary name. Execution/reflection permissions and data authorization remain independent system concerns.

## 8. Important Technical Details When Handling Hidden Classes

### 8.1. Unstable Runtime Names

The Javadoc for `Class.getName()` on hidden classes describes the `N + "/" + suffix` format, where the suffix is JVM-generated. Consequently:

- Do not store `getName()` in a database expecting `Class.forName(...)` to reload it after a restart.
- Do not write business rules depending on suffix contents; different JVM implementations can produce different suffixes.
- Do not use the class name as a unique cross-process identifier: a similar name does not prove identical **type identity**.
- If you need to cache metadata at runtime, key by the actual `Class<?>`/handle held by the system; consider cache lifetime because retaining Class references can prevent class unloading.

### 8.2. Class Identity and Class Loaders

Two `Class<?>` objects from **two separate hidden-class definitions** can represent two distinct runtime types even when the input bytecode is identical. Section 5 confirms `hiddenType != Template.class`. Never treat the `getName()` string as the source of truth for type identity; use the `Class<?>` object and `isInstance`/`isAssignableFrom` when needed.

Hidden classes are designed so GC can reclaim them independently of their class loader in the default configuration when no live references retain them. `ClassOption.STRONG` is the alternative option binding lifecycle to the class loader. That is an infrastructure design choice; when merely reflecting on an existing `Class<?>`, you **do not need** to alter unloading settings. Avoid building unbounded global caches that retain every hidden `Class<?>` without a lifecycle policy.

### 8.3. Nestmates and Private Access

`Lookup.defineHiddenClass` offers `MethodHandles.Lookup.ClassOption.NESTMATE`: the hidden class can be attached to the lookup class's nest, useful when a framework needs private member access among nestmates. If this option is **not** supplied, do not assume a hidden class is a nestmate of the caller merely because its bytecode came from a nested class.

The `NESTMATE` option affects access-control rules and class-generation design, but **does not make `Class.forName` able to load a hidden class**. For an existing Class object, check actual accessibility rather than guessing permissions from bytecode origin or class name.

### 8.4. Reflection and MethodHandles

`java.lang.reflect.Method`/`Constructor` fit well when inspecting metadata or invoking members from runtime information. For infrastructure needing high-frequency invocation or already holding a privileged `Lookup`, consider `java.lang.invoke.MethodHandle` created from an appropriate lookup. The two mechanisms perform access checks differently: method handles check permissions when the handle is created, whereas `Method.invoke` checks access at call time per the reflection contract.

Do not force a switch to method handles solely because a class is hidden; reflection remains supported and useful once you hold `Class<?>`.

## 9. Practical Testing and Common Pitfalls

Test the following cases without relying on the runtime suffix:

| Test Case | Expectation |
| --- | --- |
| `normalType.isHidden()` | `false` |
| `hiddenType.isHidden()` | `true` |
| `hiddenType.getCanonicalName() == null` | `true` |
| `hiddenType.getName().contains("/")` | `true` |
| `hiddenType == Template.class` | `false` |
| `getDeclaredMethod("greet", String.class)` | Finds the right method |
| `getDeclaredField("code").getType()` | `int.class` |
| `constructor.newInstance()` | Creates an instance if permitted |
| `hiddenType.isInstance(instance)` | `true` |
| `greet.invoke(instance, "Lan")` | `"Hello, Lan"` |
| `Class.forName(hiddenType.getName())` | `ClassNotFoundException` |

Common mistakes:

1. **Thinking a hidden class has no `Class<?>`:** False. Once you have the Class object, standard introspection works normally.
2. **Using `Class.forName(hiddenType.getName())`:** False. `getName()` is not a discoverable class's binary name; retain the original Class/instance/lookup.
3. **Depending on a fixed suffix in tests:** False. Runtime suffixes can change, so assert stable properties instead of comparing the full name string.
4. **Using `getMethods()` when needing a directly declared private member:** Use `getDeclaredMethods()`/`getDeclaredMethod(...)` to find metadata, then handle access separately.
5. **Thinking `getDeclaredField` grants permission to read a private field:** False. Metadata lookup and value access are separate concerns.
6. **Assuming `getDeclaredMethods()` preserves source order:** No order is guaranteed; sort explicitly if deterministic display order is needed.
7. **Assuming identical bytecode means identical Class:** False. Two class definitions can produce two distinct types.
8. **Treating `hidden` as a security keyword:** False. Hidden classes only limit certain ways of referencing/discovering by name; they do not replace access control and authorization design.
9. **Passing untrusted bytecode into `defineHiddenClass`:** Dynamic class definition is a privileged operation; use only bytecode from controlled, verified sources with properly scoped privileges.
10. **Thinking `getCanonicalName()==null` occurs only on hidden classes:** False. Local and anonymous classes can also lack canonical names; use `isHidden()`.

## 10. Practice Exercises with Answers

**Question 1.** You receive `Class<?> c` from a framework and `c.isHidden()==true`. Should you call `Class.forName(c.getName())` to verify it exists?

**Answer:** No. `c` is already a live Class object; hidden classes have no binary name retrievable via `Class.forName`. Inspect `c` directly using the needed reflection APIs.

**Question 2.** If `c.getDeclaredField("token")` returns a `Field`, is `field.get(instance)` guaranteed to succeed?

**Answer:** No. Finding metadata differs from permission to read the field. If the member is inaccessible to the caller, `get` can throw `IllegalAccessException`; `trySetAccessible` must also obey module policies.

**Question 3.** Why does `c.getName()` contain `/` while `c.getCanonicalName()==null`?

**Answer:** A hidden class has a runtime name for identification and debugging of the form `N/suffix`, but lacks a canonical/binary name like an ordinary named class.

**Question 4.** Are two hidden classes defined from the same bytecode necessarily the same type?

**Answer:** No. Separate definitions produce distinct Class objects and type identities. Use the received `Class<?>` object or `isInstance` to check actual compatibility.

**Question 5.** When wanting to invoke `greet(String)`, why must you pass `getDeclaredMethod("greet", String.class)`?

**Answer:** Reflection requires both the exact name and **parameter types** to select the right overload. Passing only the name cannot distinguish overloaded methods with different signatures.

**Question 6.** If your only goal is to inspect a private field's type, do you need `setAccessible(true)`?

**Answer:** Not necessarily. `getDeclaredField(...).getType()` reads metadata; reading or writing a private field's value is what triggers access checks.

**Completion criteria:** you can take an existing `Class<?>`, determine whether it is hidden, look up a method/field/constructor by signature, invoke members the caller has access to, and explain why the hidden class cannot be retrieved from `getName()` alone.

## 11. Applicable Official Documentation

- [JEP 371 – Hidden Classes](https://openjdk.org/jeps/371): goals, non-discoverability by binary name, lifecycle, and interactions with reflection.
- [Java SE 15 – `Class`](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/Class.html): `isHidden` (Since 15), `getName`, `getCanonicalName`, `getDeclaredMethod`, `getDeclaredField`.
- [Java SE 25 – `Class`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html): reference for the API contract still documented in modern JDKs.
- [Java SE 15 – `MethodHandles.Lookup`](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `defineHiddenClass`, `lookupClass`, and lookup privileges.
- [Java SE 15 – `MethodHandles.Lookup.ClassOption`](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.ClassOption.html): `NESTMATE` and `STRONG`.
- [Java SE 25 – `java.lang.reflect.Method`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html): `invoke` and exceptions during member reflection.
- [Java SE 25 – `java.lang.reflect.AccessibleObject`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AccessibleObject.html): `trySetAccessible` and module access conditions.

**Remember:** A hidden class cannot be found **by name**, yet once you hold its `Class<?>`, you can still inspect metadata via reflection and operate on members under Java's access rules.
