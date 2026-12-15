# MethodType: Describing Parameter Signatures and Return Type of a MethodHandle

## 1. What is MethodType?

In Java, **java.lang.invoke.MethodType** represents **the type of a method invocation**: a **return type** and an **ordered list of parameter types**. A **MethodHandle** has exactly one MethodType describing the kinds of arguments it accepts and the result it produces. The JVM uses this information to verify call compatibility, especially for **invokeExact**, **invoke**, and dynamic call-site linkage.

For example, the Java method:

~~~java
static int add(int left, int right) {
    return left + right;
}
~~~

has the type signature:

~~~java
MethodType signature =
        MethodType.methodType(int.class, int.class, int.class);
System.out.println(signature); // (int,int)int
~~~

The two snippets above are illustrative only: the second example requires importing **java.lang.invoke.MethodType** and placing it inside a method body. The notation **(int,int)int** means it accepts **two ints** and returns **one int**. **The return type comes first** in the factory call **methodType(returnType, parameterTypes...)**, whereas the string representation places the return type **after the closing parenthesis**.

**MethodType contains no executable code**, and does not store method names, parameter names, annotations, visibility, or throws declarations. It is a **type descriptor**, not a full reflective method object. To invoke code, you need a **MethodHandle** or an appropriate linkage mechanism; creating a MethodType alone does not locate or generate a method.

### Distinguishing commonly confused types

| Object | What does it represent? |
| --- | --- |
| **java.lang.invoke.MethodType** | The ordered **Class** objects of parameters and the **Class** of the return type |
| **java.lang.invoke.MethodHandle** | An executable invocation/operation; **handle.type()** reveals its actual MethodType |
| **java.lang.reflect.Method** | Metadata about a method declared in a class, including name, modifiers, parameter/return types, annotations, etc. |
| **java.lang.Class<?>** | A single Java type; insufficient by itself to describe a full parameter list and return type |
| **JVM descriptor string** | Symbolic encoding of a MethodType, such as **(II)I** |

For example, **(String,int)boolean** and **(int,String)boolean** are different because **parameter order is part of the signature**. **(int)int** and **(int)long** are also different: MethodType always includes the return type. In Java source code, you cannot declare two overloads that differ only in return type, yet JVM-level descriptors and MethodType still include the return type.

## 2. Creating a MethodType with methodType(...)

The most common factory method is **MethodType.methodType(Class<?> returnType, Class<?>... parameterTypes)**; other overloads accept a **List<Class<?>>**, an array of `Class` objects, or copy parameters from another MethodType.

~~~java
import java.lang.invoke.MethodType;

MethodType noArgs = MethodType.methodType(void.class);
// ()void

MethodType oneArg = MethodType.methodType(String.class, int.class);
// (int)String

MethodType twoArgs = MethodType.methodType(boolean.class,
        String.class, long.class);
// (String,long)boolean

MethodType arrayArg = MethodType.methodType(int.class, String[].class);
// (String[])int

MethodType sameParametersDifferentReturn =
        MethodType.methodType(Object.class, twoArgs);
// (String,long)Object
~~~

These are **illustrative snippets placed inside a method**, not a standalone program. The comments show **toString()** of the corresponding MethodType.

Rules when declaring types:

- **Return type** may be primitive (**int.class**, **boolean.class**), reference (**String.class**, **List.class**), or **void.class** for methods returning no value.
- **Parameter types must not be void.class**. An argument cannot have type void. For zero parameters, pass **only returnType**, e.g., **methodType(void.class)**.
- **null** is not a valid Class object for a return type or parameter; the factory rejects invalid inputs.
- **int.class** differs from **Integer.class**; **String[].class** differs from **String.class**; **void.class** differs from **Void.class**. These are genuinely distinct types during signature checks.
- **Generic type arguments** do not appear in runtime Class objects in this representation: **List<String>** is represented by **List.class**. MethodType stores erased types, not the **String** generic argument.
- The parameter list is ordered and may be empty; parameter indices start at **0**.

For example, **MethodType.methodType(int.class, void.class)** throws **IllegalArgumentException** because void is invalid as a parameter type. JVM parameter-slot limits also apply; **long/double** parameters occupy two slots, unlike other types that occupy one slot. An excessively large MethodType is rejected. In real applications, avoid designing calls with hundreds of parameters; group data into an appropriate object when possible.

## 3. Reading a Signature: Parameters and Return Type

Key APIs:

| API | Meaning |
| --- | --- |
| **returnType()** | Returns **Class<?>** representing the return type |
| **parameterCount()** | Number of parameters, **not** JVM slot count |
| **parameterType(index)** | Parameter type at zero-based **index** |
| **parameterArray()** | Array of parameter `Class` objects |
| **parameterList()** | List of parameter `Class` objects |
| **lastParameterType()** | Type of the last parameter, if present |
| **toString()** | Human-readable form such as **(int,String)boolean** |
| **toMethodDescriptorString()** | JVM descriptor form such as **(ILjava/lang/String;)Z** |

~~~java
MethodType type = MethodType.methodType(
        String.class, int.class, boolean.class);

System.out.println(type);                       // (int,boolean)String
System.out.println(type.returnType());          // class java.lang.String
System.out.println(type.parameterCount());      // 2
System.out.println(type.parameterType(0));      // int
System.out.println(type.parameterType(1));      // boolean
System.out.println(type.toMethodDescriptorString());
// (IZ)Ljava/lang/String;
~~~

The snippet above requires importing **MethodType** and running inside a method. **parameterType(2)** is out of bounds because only indices **0** and **1** exist, causing **IndexOutOfBoundsException**. Avoid calling **lastParameterType()** on an empty parameter list without checking first; this method returns **void.class** when there are no parameters (this is a sentinel value, not an indication that a void parameter is valid).

**toString()** is formatted for reading and debugging; **toMethodDescriptorString()** follows JVM conventions. Common descriptor symbols: **I=int**, **J=long**, **Z=boolean**, **V=void**, **[** for arrays, and **Lpackage/Class;** for reference types. For instance:

- **(int,int)int** ↔ **(II)I**
- **()void** ↔ **()V**
- **(String)boolean** ↔ **(Ljava/lang/String;)Z**
- **(String[],int)long** ↔ **([Ljava/lang/String;I)J**

You can construct a MethodType from a valid descriptor string via **MethodType.fromMethodDescriptorString(descriptor, classLoader)**; reference types must be visible to that class loader. **toMethodDescriptorString** is not a guarantee of universal validity across all class loaders: two classes with the same name loaded by different class loaders can be two distinct `Class` objects.

### Equality and Immutability

MethodType is **immutable**. Signature-transforming operations create or look up another MethodType without modifying the original. **equals(...)** structurally compares the return type and parameters by their exact `Class` objects; it does not compare method names. The same class name loaded by different class loaders still results in **different `Class` objects**.

~~~java
MethodType first = MethodType.methodType(int.class, int.class);
MethodType second = MethodType.methodType(int.class, int.class);
MethodType changed = first.changeReturnType(long.class);

System.out.println(first.equals(second));  // true
System.out.println(first);                 // (int)int
System.out.println(changed);               // (int)long
~~~

Do not rely on **first == second** to determine whether two signatures have the same meaning. The factory may reuse instances; use **equals(...)** when comparing contents.

## 4. How MethodType Connects to MethodHandle

Creating a MethodType is the step of **describing** the signature. Calling **MethodHandles.Lookup.findStatic** or **findVirtual** uses that signature to locate a member; **MethodHandle.type()** returns the actual signature of the created handle.

### Static method: handle signature matches method signature

~~~java
MethodType maxType = MethodType.methodType(
        int.class, int.class, int.class);
MethodHandle max = MethodHandles.lookup()
        .findStatic(Math.class, "max", maxType);

System.out.println(max.type());  // (int,int)int
int value = (int) max.invokeExact(3, 8);
System.out.println(value);       // 8
~~~

This illustrative snippet requires importing **MethodType**, **MethodHandle**, and **MethodHandles**, placed in a method declaring **throws Throwable** (or handling exceptions). Java overloads **Math.max** for multiple types, so the **(int,int)int** signature selects the right overload. If an incorrect type is requested, **findStatic** may throw **NoSuchMethodException**; if access is not permitted, it may throw **IllegalAccessException**.

### Instance method: handle prepends the receiver at index 0

The method **String.substring(int, int)** takes two `int` parameters and returns `String`. When **Lookup.findVirtual** looks up the method, the MethodType passed in is **(int,int)String**, the member's signature **without the receiver**. However, the returned MethodHandle has signature **(String,int,int)String** because the instance receiver becomes the **first parameter**.

~~~java
MethodType memberType = MethodType.methodType(
        String.class, int.class, int.class);

MethodHandle substring = MethodHandles.lookup()
        .findVirtual(String.class, "substring", memberType);

System.out.println(substring.type());
// (String,int,int)String

String part = (String) substring.invokeExact("MethodType", 0, 6);
System.out.println(part); // Method
~~~

If you call **substring.bindTo("MethodType")**, the receiver is pre-bound and the handle signature shrinks to **(int,int)String**. The result of **substring.type()** always describes **the actual arguments accepted by that handle itself**, making it very useful when preparing **invokeExact** or adapting a handle.

### Constructor: lookup signature differs from resulting handle signature

With **Lookup.findConstructor(StringBuilder.class, MethodType.methodType(void.class, String.class))**, the constructor lookup type is **(String)void** following JVM convention for **<init>**. The returned handle, however, has type **(String)StringBuilder**, because invoking it allocates and returns the object. This is intentional special behavior for constructor lookups; do not assume all handles preserve the returnType passed into lookup.

### Signatures do not replace access checks

**MethodType** by itself grants no permission to call private or protected members. **Lookup** carries the access-checking context; a matching signature still cannot obtain a MethodHandle if the member is inaccessible. Avoid using reflection or special lookups to circumvent module/package boundaries; when designing APIs, expose appropriate access points.

## 5. invokeExact: Call-Site Signature Must Match Completely

**MethodHandle.invokeExact(...)** is a **signature-polymorphic** method: the JVM infers the signature from **the static types of the arguments** and **the expected return type at the call site**. Both the parameter list and the return type must match **handle.type()**.

~~~java
MethodHandle max = MethodHandles.lookup().findStatic(
        Math.class, "max",
        MethodType.methodType(int.class, int.class, int.class));

int correct = (int) max.invokeExact(3, 8); // OK: (int,int)int

// The following line MAY COMPILE but fails at runtime:
// long wrong = (long) max.invokeExact(3, 8);
// Call-site requests (int,int)long, differing from the handle's int return.
~~~

The snippet above assumes proper imports and a method declaring **throws Throwable**. Even though both arguments are `int`, **reading the result as long** makes the call-site signature **(int,int)long** and throws **WrongMethodTypeException**. Similarly:

- **Integer a = (Integer) max.invokeExact(3, 8)** mismatches because the handle returns **int**, not **Integer**.
- **int a = (int) max.invokeExact(3L, 8L)** mismatches because the arguments are **long**, not **int**.
- Calling **max.invokeExact(3, 8)** as a statement that discards the result gives a call-site return type of **void**, which also mismatches a handle returning `int`.
- Using an external cast works properly: **(int) max.invokeExact(3, 8)** specifies the return type required by the call site.

When designing dynamic APIs, **always inspect handle.type()** instead of guessing the signature from the method name. If you only need to call a method known at compile time directly, normal call syntax is usually simpler; MethodHandle is useful when building dispatchers, adapters, runtime linkage, or framework libraries.

## 6. invoke, asType, and Adapting Signatures Appropriately

**invoke(...)** can accept non-exact calls via an adaptation mechanism equivalent to **asType(...)** if the conversions are valid. Not every conversion across primitives, wrappers, references, or arity is allowed. If compatibility cannot be established, **WrongMethodTypeException** may occur; if a runtime cast conversion fails, **ClassCastException** may occur. Unboxing null can cause **NullPointerException**.

### asType: changing how a handle accepts/returns values

~~~java
MethodType ints = MethodType.methodType(
        int.class, int.class, int.class);
MethodHandle max = MethodHandles.lookup()
        .findStatic(Math.class, "max", ints);

MethodType boxedType = MethodType.methodType(
        Integer.class, Integer.class, Integer.class);
MethodHandle boxedMax = max.asType(boxedType);

System.out.println(max.type());      // (int,int)int
System.out.println(boxedMax.type()); // (Integer,Integer)Integer

Integer result = (Integer) boxedMax.invokeExact(
        Integer.valueOf(4), Integer.valueOf(9));
System.out.println(result);          // 9
~~~

This is an illustrative example placed in a method declaring **throws Throwable**. **asType** creates an **adapter handle**: `Integer` arguments are unboxed to `int` and the `int` result is boxed into `Integer`. The original **max** retains its old signature. If `null` is passed where unboxing is needed, the adapter cannot convert it into a valid `int`.

### Changing parameter count requires combinators, not just modifying MethodType

**asType** does not arbitrarily add or remove parameters. If you want a handle that accepts an extra ignored argument, you can use **MethodHandles.dropArguments**:

~~~java
MethodHandle taggedMax =
        MethodHandles.dropArguments(max, 0, String.class);
// taggedMax.type() = (String,int,int)int

int biggest = (int) taggedMax.invokeExact("tag", 3, 8);
// biggest = 8
~~~

Here **max** is the **(int,int)int** handle from the previous snippet. **dropArguments** builds an adapter with an extra leading `String` parameter without passing that `String` to `Math.max`. For pre-bound arguments, there are **bindTo** or **MethodHandles.insertArguments**; for collecting or spreading arrays, there are corresponding adapters such as **asCollector** and **asSpreader**. These adapters transform **the actual handle**, unlike merely creating a new MethodType.

## 7. Transforming MethodType Without Modifying Methods or Handles

MethodType is immutable; the following methods operate solely on **the signature descriptor**:

| API | Transformation |
| --- | --- |
| **changeReturnType(newType)** | Replaces the return type |
| **changeParameterType(index, newType)** | Replaces one parameter type |
| **insertParameterTypes(position, types...)** | Inserts parameters at a zero-based position |
| **appendParameterTypes(types...)** | Appends parameters to the end |
| **dropParameterTypes(start, end)** | Drops parameters in the range **[start, end)** |
| **wrap()** | Converts primitives to wrappers, **void → Void** |
| **unwrap()** | Converts wrappers to primitives, **Void → void** in return position |
| **erase()** | Replaces reference types with Object, keeping primitives/void |
| **generic()** | Replaces all parameter and return types with Object |
| **genericMethodType(count)** | Creates a signature with `count` Object parameters and Object return |

~~~java
MethodType original = MethodType.methodType(
        int.class, int.class, long.class);
// (int,long)int

MethodType changedReturn = original.changeReturnType(void.class);
// (int,long)void

MethodType changedArg = original.changeParameterType(1, double.class);
// (int,double)int

MethodType inserted = original.insertParameterTypes(0, String.class);
// (String,int,long)int

MethodType appended = original.appendParameterTypes(boolean.class);
// (int,long,boolean)int

MethodType dropped = original.dropParameterTypes(0, 1);
// (long)int

MethodType boxed = original.wrap();
// (Integer,Long)Integer

MethodType generic = original.generic();
// (Object,Object)Object

System.out.println(original); // (int,long)int: unchanged
~~~

Each declaration above produces **a semantically new MethodType**, without affecting any real method or existing MethodHandle. Indices in **changeParameterType** and **dropParameterTypes** are **0-based**, and the end bound of drop is **exclusive**. If the resulting type contains a **void** parameter or an out-of-bounds range, the API throws an exception; you cannot simply change a MethodType and then use **invokeExact** on the old handle with the new signature.

**Note on generic():** it turns every type into **Object**, including primitives that would be boxed in the type descriptor; it does not mean Java builds any adapter merely by creating the new MethodType.

## 8. Runnable Java 17+ Program: Signatures and Actual Output

The file **MethodTypeSignatureDemo.java** uses only standard JDK APIs, requiring no external libraries.

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;

public class MethodTypeSignatureDemo {
    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        MethodType signature = MethodType.methodType(
                int.class, int.class, int.class);
        MethodHandle maximum = lookup.findStatic(
                Math.class, "max", signature);

        System.out.println("type=" + maximum.type());
        System.out.println("count=" + signature.parameterCount());
        System.out.println("parameter[0]="
                + signature.parameterType(0).getSimpleName());
        System.out.println("return="
                + signature.returnType().getSimpleName());
        System.out.println("descriptor="
                + signature.toMethodDescriptorString());

        int maxResult = (int) maximum.invokeExact(3, 8);
        System.out.println("max=" + maxResult);

        MethodType substringMember = MethodType.methodType(
                String.class, int.class, int.class);
        MethodHandle substring = lookup.findVirtual(
                String.class, "substring", substringMember);

        System.out.println("virtual=" + substring.type());
        String part = (String) substring.invokeExact(
                "MethodType", 0, 6);
        System.out.println("part=" + part);

        MethodHandle bound = substring.bindTo("MethodType");
        System.out.println("bound=" + bound.type());
        String boundPart = (String) bound.invokeExact(6, 10);
        System.out.println("boundPart=" + boundPart);

        MethodType boxedType = MethodType.methodType(
                Integer.class, Integer.class, Integer.class);
        MethodHandle boxed = maximum.asType(boxedType);
        Integer boxedMax = (Integer) boxed.invokeExact(
                Integer.valueOf(4), Integer.valueOf(9));
        System.out.println("boxed=" + boxed.type());
        System.out.println("boxedMax=" + boxedMax);

        MethodHandle extended =
                MethodHandles.dropArguments(maximum, 0, String.class);
        int extendedMax = (int) extended.invokeExact("tag", 3, 8);
        System.out.println("extended=" + extended.type());
        System.out.println("extendedMax=" + extendedMax);

        MethodHandle constructor = lookup.findConstructor(
                StringBuilder.class,
                MethodType.methodType(void.class, String.class));
        StringBuilder created =
                (StringBuilder) constructor.invokeExact("ok");
        System.out.println("constructor=" + constructor.type());
        System.out.println("constructed=" + created);

        try {
            long wrong = (long) maximum.invokeExact(3, 8);
            System.out.println(wrong); // Not reached when signature mismatches.
        } catch (WrongMethodTypeException expected) {
            System.out.println("wrongType=WrongMethodTypeException");
        }
    }
}
~~~

Run on **JDK 17+**:

~~~bash
javac MethodTypeSignatureDemo.java
java MethodTypeSignatureDemo
~~~

Expected output:

~~~text
type=(int,int)int
count=2
parameter[0]=int
return=int
descriptor=(II)I
max=8
virtual=(String,int,int)String
part=Method
bound=(int,int)String
boundPart=Type
boxed=(Integer,Integer)Integer
boxedMax=9
extended=(String,int,int)int
extendedMax=8
constructor=(String)StringBuilder
constructed=ok
wrongType=WrongMethodTypeException
~~~

Explanation of each output group:

1. **type/count/parameter/return/descriptor** show that MethodType accurately describes the ordered parameter list and return type of **Math.max(int,int)**.
2. **findVirtual** creates a handle with the **String** receiver as its first parameter; **bindTo** binds the receiver into the handle, leaving two `int` parameters.
3. **asType** adapts **(int,int)int** to **(Integer,Integer)Integer** via permitted boxing/unboxing conversions.
4. **dropArguments** allows adding an external **tag** argument while keeping the `Math.max` computation intact.
5. **findConstructor** takes lookup type **(String)void** and returns handle **(String)StringBuilder**.
6. **invokeExact** with return type **long** instead of **int** triggers **WrongMethodTypeException**, showing that return type is a mandatory part of the call-site signature.

The program uses no deep reflection, special privileges, or deprecated APIs. **main throws Throwable** because **MethodHandle.invokeExact** can propagate arbitrary exceptions from the target; in real applications, establish an exception-handling policy instead of throwing directly out of `main`.

## 9. Common Mistakes and Fixes

| Mistake or misconception | Cause | Resolution |
| --- | --- | --- |
| Creating **methodType(int.class, int.class)** expecting two parameters | The first Class argument is **returnType** | Read the factory order as **return, params...** |
| Using **methodType(void.class, void.class)** | void is valid for return, invalid for parameters | Use **methodType(void.class)** for zero parameters |
| Ignoring return type in **invokeExact** | JVM also checks the call-site return type | Cast/consume the result with the exact type or use an appropriate adapter |
| Using **Integer.class** instead of **int.class** without adapting | Primitives differ from wrappers in MethodType | Choose the exact type or use **asType** for allowed conversions |
| Using a type changed via **changeReturnType** to invoke the old handle | Changing the descriptor does not change the handle | Create an adapted MethodHandle or look up a matching handle |
| Invoking an instance handle without a receiver | **findVirtual** returns a handle with a leading receiver | Pass the receiver or use **bindTo** |
| Including the receiver in the type passed to **findVirtual** | Member lookup type does not include the receiver | Supply the member signature; inspect **handle.type()** after lookup |
| Assuming a constructor handle returns **void** | Only the `<init>` lookup type returns void; the handle returns the object | Inspect **constructorHandle.type()** |
| Confusing parameter index with SQL/JDBC parameter indexing | MethodType uses **0-based** indexing | Access **parameterType(0)** for the first parameter |
| Using **invoke** assuming all conversions are valid | `asType` only supports a specific set of conversions | Check **WrongMethodTypeException**, ClassCastException, and conversion rules |
| Assuming **List<String>** and **List<Integer>** have different MethodTypes | Type erasure makes both **List.class** | Add separate generic checks rather than relying on MethodType |
| Treating **toString()** as a bytecode descriptor | `toString` is human-readable, not JVM syntax | Use **toMethodDescriptorString()** when a JVM descriptor is needed |
| Comparing types by class name instead of Class identity | Different class loaders can produce distinct `Class` objects | Use `MethodType.equals` and ensure the right class loader |
| Mistaking **NoSuchMethodException** for WrongMethodTypeException | Lookup error differs from invocation error | Check member name, return/parameter types, and access rights at lookup time |

### Self-check before invoking a MethodHandle

- Does **handle.type()** return the exact `returnType`, `parameterCount`, and `parameterType` order expected by the call site?
- If the handle came from **findVirtual**, have you accounted for the receiver parameter at index 0?
- For **invokeExact**, do primitive/wrapper arguments and the return type from the cast/expression context **match strictly**?
- If conversions are needed, does **asType** support them and handle null/unboxing safely?
- If adding/removing arguments or pre-binding a receiver, did you **create an adapter handle** rather than just editing a MethodType?
- Have you separated **lookup** errors (not found/access denied) from **invocation** errors (signature mismatch or target exception)?

## 10. Key Takeaways

- **MethodType** defines **return type + ordered list of parameter Classes**; the first factory argument is the return type.
- **MethodType** is immutable and supports reading and transforming type descriptors. It does not contain a method itself or mutate a MethodHandle.
- **MethodHandle.type()** is the reliable source of truth for the actual invocation signature. Instance handles typically have a **leading receiver**; constructor handles return the newly created instance.
- **invokeExact** requires an **exact call-site signature**, including return type; **invoke** and **asType** allow conversions supported by the API.
- **String/array, primitive/wrapper, void/Void, parameter order, and class loaders** can all make two signatures unequal.
- Use **toMethodDescriptorString()** to obtain JVM descriptors when actually working with bytecode or runtime linkage. For business code that merely calls ordinary static/known methods, MethodHandle is usually unnecessary.

**Official reference documentation:**

- [Oracle Java SE 25 — MethodType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodType.html)
- [Oracle Java SE 25 — MethodHandle](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html)
- [Oracle Java SE 26 — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html)
