# Restrictions with Primitive, void, and Array Classes in Initialization and Code Generation (Java 15)

> **Objective:** Distinguish the kinds of `Class<?>` that Java uses to represent **primitives**, `void`, **arrays**, and **hidden classes**; understand the restrictions of `MethodHandles.Lookup.defineHiddenClass` and `privateLookupIn`; and learn how to **create an array whose elements are of a hidden class** even though the array class itself is never hidden. This content belongs to **Initialization and Code Generation**, focusing on mechanisms **still applicable in modern Java**. All examples run on **Java 17+** without enabling preview features or using legacy APIs.

## 1. A `Class<?>` Does Not Necessarily Have a Class File

`java.lang.Class` represents several kinds of runtime entities: ordinary classes/interfaces, primitive types, `void`, array classes, and hidden classes. However, `Lookup.defineHiddenClass(byte[] bytes, boolean initialize, ClassOption... options)` (standardized in JDK 15 via JEP 371) can only define a **non-array class/interface** from **valid class-file bytes**.

~~~java
MethodHandles.Lookup hiddenLookup =
        lookup.defineHiddenClass(classFileBytes, true);

Class<?> hiddenType = hiddenLookup.lookupClass();
~~~

The snippet above **is not a standalone program**. It assumes `lookup` has **full privilege access**, the class file in `classFileBytes` declares **the same package as the lookup class**, and the bytes are accepted by the JVM. `initialize=true` controls class initialization, **not instance creation**.

You cannot pass a primitive `int`, `boolean`, `void`, or `String[]` itself to this API to “define it as a hidden class”. Those entities have `Class<?>` mirrors, yet they do not have a separate **non-array class file** describing themselves, like `Generated.class`.

**Do not confuse:** A hidden class **is still allowed to have fields/parameters/method return types** that are primitives, arrays, or `void` in valid positions. What is restricted is **the kind of entity defined by the JVM from bytes**, not every type appearing inside that class's signatures.

## 2. Four Type Checks to Know

- `Class.isPrimitive()`: checks for primitive types **or `void.class`**. The result `void.class.isPrimitive() == true` is an easy detail to find surprising.
- `Class.isArray()`: checks for array classes, regardless of whether the element type is primitive or reference.
- `Class.isHidden()`: checks whether **the described entity itself** is a hidden class/interface.
- `Class.getComponentType()`: returns the `Class<?>` of the direct component if this is an array class, or `null` for non-arrays.

| Type mirror | Primitive? | Array? | Hidden? | Explanation |
| --- | --- | --- | --- | --- |
| `int.class` | `true` | `false` | `false` | Primitive |
| `double.class` | `true` | `false` | `false` | Primitive |
| `void.class` | `true` | `false` | `false` | Void mirror, no value to store |
| `String.class` | `false` | `false` | `false` | Normal reference class |
| `int[].class` | `false` | `true` | `false` | Array class with primitive component |
| `String[].class` | `false` | `true` | `false` | Array class with reference component |
| `String[][].class` | `false` | `true` | `false` | Multidimensional array |
| `hiddenType` from `defineHiddenClass` | `false` | `false` | `true` | Hidden class/interface |
| `hiddenType.arrayType()` | `false` | `true` | `false` | Array with hidden element |

**Two takeaways to remember:** `int[].class` is not primitive even though its component is `int`; an array with a **hidden element type** is still not a hidden class. Consequently, `arrayClass.isHidden()` does not check whether **the array's component** is hidden.

## 3. Primitives and `void`: Hidden Primitives/Void Cannot Be Created

The primitive types are `boolean`, `byte`, `short`, `char`, `int`, `long`, `float`, and `double`. Their semantics are defined directly by the JVM. `int.class` is an object describing a primitive, **not an `int.class` class file** that we generate ourselves and pass to `defineHiddenClass`.

`void.class` is also a mirror used to express **a method returning no value**. Java does not permit:

~~~java
// The following lines are syntactically invalid, shown only as what NOT to write:
// void result;
// void[] values = new void[3];
// Object x = new void();
~~~

Whereas:

~~~java
Class<?> noResult = void.class;
System.out.println(noResult.isPrimitive()); // true
~~~

is valid Java. **`isPrimitive() == true` does not mean `void` can hold an instance or serve as an array element**.

`java.lang.Void` is **a reference class** distinct from `void.class`. `Void[]` is a syntactically valid array type; `void[]` does not exist. Do not rely on naming similarity as a basis for bytecode generators or reflection.

## 4. The JVM Creates Array Classes from Component Types

With:

~~~java
int[] numbers = new int[2];
String[] names = new String[2];
~~~

the JVM creates/identifies array classes from their **component types**. This mechanism differs from loading a class file named `SomeClass.class`. `Class<?>` for `int[]` or `String[]` exists at runtime, yet the array class itself **has no standalone class file** for `Lookup.defineHiddenClass` to define.

The `Class` Javadoc states clearly: a hidden class/interface **is never an array class**, but **can serve as the element type of an array**. Therefore:

- Need a **new class**? Generate class-file bytes of a **non-array class/interface** and use `defineHiddenClass` with a valid lookup.
- Need a **new array**? Use `new T[n]` when `T` can be written in source, or `java.lang.reflect.Array.newInstance(componentClass, n)` when the type is known via `Class<?>` at runtime.
- Only need the **`Class` of an array type**? Use `componentClass.arrayType()` (a stable API since Java 12).
- Do not craft bytes named `[I` or `[Ljava/lang/String;` expecting `defineHiddenClass` to create an array class.

`defineHiddenClass` accepts **`byte[]`**, and has no overload accepting a `Class<?>` like `String[].class`. Even if you have valid bytes for a custom class containing a **field of type `String[]`**, the entity defined is still your **custom class**, not `String[]` itself.

## 5. Creating an Array Whose Component Is a Hidden Class

Suppose you already have:

~~~java
Class<?> hiddenType = hiddenLookup.lookupClass();
~~~

Because a hidden class has no ordinary binary name to reference elsewhere in Java source, you cannot simply write `new HiddenType[2]` with an undeclared `HiddenType` name. Use reflection:

~~~java
Object array = java.lang.reflect.Array.newInstance(hiddenType, 2);
Class<?> arrayType = array.getClass();

System.out.println(arrayType.isArray()); // true
System.out.println(arrayType.isHidden()); // false
System.out.println(arrayType.getComponentType() == hiddenType); // true
System.out.println(arrayType.getComponentType().isHidden()); // true
~~~

**No contradiction:** the hidden class itself has `isHidden() == true`, while the array class created by the JVM from it has `isHidden() == false`. Those two `Class<?>` objects describe **two different types**.

`Class.arrayType()` produces the same array type mirror:

~~~java
Class<?> arrayType = hiddenType.arrayType();
~~~

For the same `hiddenType`, `Array.newInstance(hiddenType, 2).getClass() == hiddenType.arrayType()`. `arrayType()` **does not create an array object**; it only returns the `Class<?>` of the array type.

### Multidimensional Arrays

~~~java
Class<?> oneDim = hiddenType.arrayType();
Class<?> twoDim = oneDim.arrayType();

System.out.println(oneDim.isArray()); // true
System.out.println(twoDim.isHidden()); // false
System.out.println(twoDim.getComponentType() == oneDim); // true
System.out.println(twoDim.getComponentType().getComponentType()
        == hiddenType); // true
~~~

This snippet belongs **inside a method that already has `hiddenType`**. `getComponentType()` only steps **one level**: for a two-dimensional array it returns the one-dimensional array, not the innermost element type directly.

## 6. Complete Java 17+ Example: From Class Bytes to Hidden Arrays

The example uses **two source files**, requiring no bytecode-generation library outside the JDK:

~~~text
demo/
  generation/
    Generated.java
    HiddenKindDemo.java
~~~

### `demo/generation/Generated.java`

~~~java
package demo.generation;

public class Generated {
    private final int number;

    public Generated(int number) {
        this.number = number;
    }

    public int value() {
        return number;
    }
}
~~~

This class has a **constructor and method using primitive `int`**, yet the class itself is a **reference class** with a valid class file, so it is permitted to be defined as a hidden class when privileges and package match.

### `demo/generation/HiddenKindDemo.java`

~~~java
package demo.generation;

import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.reflect.Array;
import java.nio.file.Files;
import java.nio.file.Path;

public class HiddenKindDemo {
    static String checkPrivateLookup(Class<?> type, MethodHandles.Lookup source) {
        try {
            MethodHandles.privateLookupIn(type, source);
            return "OK";
        } catch (IllegalArgumentException e) {
            return "IllegalArgumentException";
        } catch (IllegalAccessException e) {
            return "IllegalAccessException";
        }
    }

    static String tryArray(Class<?> component) {
        try {
            return String.valueOf(Array.newInstance(component, 2)
                    .getClass().isArray());
        } catch (IllegalArgumentException e) {
            return "IllegalArgumentException";
        }
    }

    public static void main(String[] args) throws Throwable {
        Class<?> primitive = int.class;
        Class<?> nothing = void.class;
        Class<?> primitiveArray = int[].class;
        Class<?> referenceArray = String[].class;

        System.out.println("intPrimitive=" + primitive.isPrimitive());
        System.out.println("voidPrimitive=" + nothing.isPrimitive());
        System.out.println("voidName=" + nothing.getName());
        System.out.println("intHidden=" + primitive.isHidden());
        System.out.println("voidHidden=" + nothing.isHidden());
        System.out.println("intArrayHidden=" + primitiveArray.isHidden());
        System.out.println("stringArrayHidden=" + referenceArray.isHidden());
        System.out.println("arrayIsPrimitive=" + primitiveArray.isPrimitive());
        System.out.println("primitiveArrayType="
                + (primitive.arrayType() == primitiveArray));
        System.out.println("intArrayComponent="
                + (primitiveArray.getComponentType() == primitive));
        System.out.println("voidArray=" + tryArray(nothing));

        MethodHandles.Lookup source = MethodHandles.lookup();
        System.out.println("privateInt="
                + checkPrivateLookup(primitive, source));
        System.out.println("privateVoid="
                + checkPrivateLookup(nothing, source));
        System.out.println("privateArray="
                + checkPrivateLookup(referenceArray, source));

        byte[] bytes = Files.readAllBytes(
                Path.of("out/demo/generation/Generated.class"));
        MethodHandles.Lookup hiddenLookup =
                source.defineHiddenClass(bytes, true);
        Class<?> hiddenType = hiddenLookup.lookupClass();
        MethodHandle constructor = hiddenLookup.findConstructor(
                hiddenType, MethodType.methodType(void.class, int.class));
        MethodHandle value = hiddenLookup.findVirtual(
                hiddenType, "value", MethodType.methodType(int.class));
        Object instance = (Object) constructor.invoke(17);

        System.out.println("hiddenIsHidden=" + hiddenType.isHidden());
        System.out.println("instanceIsHidden=" + instance.getClass().isHidden());
        System.out.println("methodValue=" + (int) value.invoke(instance));

        Object array = Array.newInstance(hiddenType, 2);
        Array.set(array, 0, instance);
        Class<?> arrayType = array.getClass();
        System.out.println("hiddenArrayIsArray=" + arrayType.isArray());
        System.out.println("hiddenArrayIsHidden=" + arrayType.isHidden());
        System.out.println("componentIsHidden="
                + arrayType.getComponentType().isHidden());
        System.out.println("componentMatches="
                + (arrayType.getComponentType() == hiddenType));
        System.out.println("hiddenArrayTypeMatches="
                + (arrayType == hiddenType.arrayType()));
        System.out.println("arrayFirstValue="
                + (int) value.invoke(Array.get(array, 0)));
        System.out.println("hiddenNominal="
                + hiddenType.describeConstable().isPresent());
        System.out.println("hiddenArrayNominal="
                + arrayType.describeConstable().isPresent());
        System.out.println("arrayOfArrayIsHidden="
                + arrayType.arrayType().isHidden());
    }
}
~~~

### Compile/Run Commands

From the **directory containing `demo`**:

~~~bash
javac --release 17 -encoding UTF-8 -d out demo/generation/Generated.java demo/generation/HiddenKindDemo.java
java -cp out demo.generation.HiddenKindDemo
~~~

`-d out` places `Generated.class` at the exact path read by the program. This is stable Java 17; no preview flags, reflection hacks, or internal JDK APIs are needed.

**Verified stdout:**

~~~text
intPrimitive=true
voidPrimitive=true
voidName=void
intHidden=false
voidHidden=false
intArrayHidden=false
stringArrayHidden=false
arrayIsPrimitive=false
primitiveArrayType=true
intArrayComponent=true
voidArray=IllegalArgumentException
privateInt=IllegalArgumentException
privateVoid=IllegalArgumentException
privateArray=IllegalArgumentException
hiddenIsHidden=true
instanceIsHidden=true
methodValue=17
hiddenArrayIsArray=true
hiddenArrayIsHidden=false
componentIsHidden=true
componentMatches=true
hiddenArrayTypeMatches=true
arrayFirstValue=17
hiddenNominal=false
hiddenArrayNominal=false
arrayOfArrayIsHidden=false
~~~

### Explaining the Result Groups

**Primitives and `void`:** `voidPrimitive=true` does not mean `void` can serve as an array element. `int[].class.isPrimitive()` is `false`, because arrays are reference types.

**Not hidden:** Primitives, `void`, and array classes all report `isHidden=false`. `privateLookupIn` rejects primitive/void/array targets with `IllegalArgumentException`, verified on the three lines `privateInt/privateVoid/privateArray`.

**Actual hidden class:** `Generated.class` is read as bytes of a non-array reference class in the same package as `HiddenKindDemo`. `defineHiddenClass` creates a hidden class, `hiddenType.isHidden=true`; its instance also has a hidden class and its method returns `17`.

**Array of hidden:** `Array.newInstance(hiddenType, 2)` is valid. The array is **not hidden**, yet its component is the hidden class. You can use `Array.set` to store a compatible instance, `Array.get` to read it back, and invoke a `MethodHandle`.

**Nominal descriptor:** Both the hidden class and the array with a hidden component report `describeConstable().isPresent()==false`. They have real runtime identities, yet **lack a nominal name/descriptor** like an ordinary class for looking them up again.

## 7. `privateLookupIn` Requires a Proper Class, Not a Primitive/Void/Array

`MethodHandles.privateLookupIn(targetClass, caller)` produces a lookup with private access when the target is a **proper class** and access/module conditions allow. Per current Javadoc, if the target is a **primitive, `void`, or array class**, the method throws **`IllegalArgumentException`**:

~~~java
MethodHandles.Lookup caller = MethodHandles.lookup();

// Each of the following calls throws IllegalArgumentException:
MethodHandles.privateLookupIn(int.class, caller);
MethodHandles.privateLookupIn(void.class, caller);
MethodHandles.privateLookupIn(String[].class, caller);
~~~

This is **illustrative code**; do not run three consecutive calls without try/catch because the first call throws an exception. The program in Section 6 catches each case individually to demonstrate the outcome.

**Do not try to fix the target kind with `--add-opens` or the `public` modifier.** Module opens and lookup modes apply to **proper reference classes**; they do not turn `int`, `void`, or an array class into a target with a class body capable of receiving a lookup.

Conversely, if the target is a valid class yet the caller lacks privileges or module access forbids it, `privateLookupIn` can throw **`IllegalAccessException`** — a completely different failure. Even after obtaining a lookup, `Lookup.defineHiddenClass` still requires **full privilege access** and a class-file package **matching the lookup class**.

## 8. `void` Is a Return Type, Not a Parameter or Array Element

`MethodType` describes method handle signatures:

~~~java
MethodType valid =
        MethodType.methodType(void.class, int.class, int[].class);

System.out.println(valid.toMethodDescriptorString()); // (I[I)V
~~~

`(I[I)V` describes a method taking `int` and `int[]` and returning `void`. Here `void.class` **is permitted as a return type**.

However, a method cannot have a **`void` parameter**:

~~~java
try {
    MethodType.methodType(int.class, void.class);
} catch (IllegalArgumentException expected) {
    // void cannot be a parameter type.
}
~~~

In the hidden-class creation part of the example:

~~~java
hiddenLookup.findConstructor(
        hiddenType, MethodType.methodType(void.class, int.class));
~~~

`void.class` appears in the **`MethodType` used to look up the constructor** because bytecode constructors have no normal return type. The **found** constructor method handle actually has return type `hiddenType`, allowing `invoke(17)` to construct an instance. Do not confuse `void` in the constructor descriptor with an object of type `void`.

## 9. Two Array APIs Throw Different Exceptions for `void`

**`java.lang.reflect.Array.newInstance(...)`** creates a new array object. **`Class.arrayType()`** returns the `Class<?>` of an array type without creating an instance.

| Call | Outcome |
| --- | --- |
| `Array.newInstance(int.class, 2)` | Creates an `int[]` array of length 2 |
| `Array.newInstance(hiddenType, 2)` | Creates an array with hidden elements |
| `Array.newInstance(void.class, 2)` | Throws **`IllegalArgumentException`** |
| `int.class.arrayType()` | Returns `int[].class` |
| `hiddenType.arrayType()` | Returns `Class<?>` of the array with hidden elements |
| `void.class.arrayType()` | Throws **`UnsupportedOperationException`** |

**Do not lump both errors together:** `void.class.arrayType()` does not directly throw `IllegalArgumentException` per its contract, even if the JDK implementation may wrap or rely on a reflection-related underlying cause. **`Class.arrayType()` throws `UnsupportedOperationException`** for a `void` component or an array type exceeding **255 dimensions**.

### Second Standalone Example: `TypesCheck.java`

~~~java
import java.lang.invoke.MethodType;

public class TypesCheck {
    public static void main(String[] args) {
        MethodType valid =
                MethodType.methodType(void.class, int.class, int[].class);
        System.out.println("signature=" + valid.toMethodDescriptorString());

        try {
            MethodType.methodType(int.class, void.class);
            System.out.println("voidParameter=UNEXPECTED");
        } catch (IllegalArgumentException expected) {
            System.out.println("voidParameter=IllegalArgumentException");
        }

        try {
            void.class.arrayType();
            System.out.println("voidArrayType=UNEXPECTED");
        } catch (UnsupportedOperationException expected) {
            System.out.println("voidArrayType=UnsupportedOperationException");
        }

        System.out.println("charArrayHidden=" + char[].class.isHidden());
        System.out.println("nestedArraysAreArrays="
                + (String[][].class.isArray()
                && String[][].class.getComponentType().isArray()));
    }
}
~~~

~~~bash
javac --release 17 -encoding UTF-8 TypesCheck.java
java TypesCheck
~~~

**Verified stdout:**

~~~text
signature=(I[I)V
voidParameter=IllegalArgumentException
voidArrayType=UnsupportedOperationException
charArrayHidden=false
nestedArraysAreArrays=true
~~~

This makes clear that **`void` is valid as a return type but invalid as an array element or parameter type**. `char[]` and `String[][]` are ordinary, non-hidden array classes.

## 10. `Class.describeConstable()`: An Array Is Not Hidden Yet Still Not Nominal

A hidden class has a runtime name that is **not an ordinary binary name**. `Class.forName` cannot reconstruct it from its runtime name. `Class.describeConstable()` on a hidden class returns `Optional.empty()`.

For an array of a hidden class, the result is also **empty**:

~~~java
Class<?> hidden = hiddenLookup.lookupClass();
Class<?> hiddenArray = hidden.arrayType();

System.out.println(hidden.describeConstable().isPresent());      // false
System.out.println(hiddenArray.describeConstable().isPresent()); // false
~~~

Reason: an array's identity depends on its **element type**. Even though the array itself has `isHidden=false`, the hidden element has no ordinary nominal descriptor, so that array also lacks a reconstructible nominal descriptor.

Javadoc for `Class.descriptorString()` notes it can return **a descriptor string** for a hidden class or its array, yet when the element is hidden, that string **is not a valid nominal type descriptor** for `ClassDesc.ofDescriptor` to recreate the class. Do not store runtime names or descriptor strings as IDs to reload the class after losing `Class<?>`.

If a framework needs to use the generated class later, retain `Class<?>`, `MethodHandles.Lookup`, an instance, or a `MethodHandle` for the needed lifetime. If a public API with a stable name is needed, use an **ordinary interface/class** as the interaction point, with the hidden implementation behind it.

## 11. Distinguishing Class Identities Across Multiple Definitions

Two calls to `defineHiddenClass` from **the same class-file bytes** still produce **two distinct class identities**:

~~~java
Class<?> first = lookup.defineHiddenClass(bytes, true).lookupClass();
Class<?> second = lookup.defineHiddenClass(bytes, true).lookupClass();

System.out.println(first == second); // false
System.out.println(first.arrayType() == second.arrayType()); // false
~~~

This is **illustrative code inside a method**, with a privileged `lookup` and `bytes` in the right package. Because `first` and `second` are two distinct component classes, **their array classes are distinct as well**.

An instance of the first hidden class does not become an instance of the second hidden class even though their methods and fields match. Calling `Array.set` into an array with an incompatible component type will fail under reflection assignability rules.

When a framework needs to hold multiple generated instances sharing a common behavioral structure, an **ordinarily named interface** or `List<Interface>` with a clear type contract is more appropriate than forcing them into an array of one specific hidden class.

## 12. Code Generator Design Flow by Input Kind

~~~text
Receive request to generate type/value
  |
  +-- Primitive or void?
  |     -> Only describe type in signatures/fields at valid positions
  |     -> Do not try to define a hidden primitive/void
  |
  +-- Array?
  |     -> Classify component; reject void
  |     -> Array.newInstance(component, count) to create object
  |     -> component.arrayType() if only the array Class is needed
  |     -> Do not pass an array descriptor to defineHiddenClass
  |
  +-- Proper non-array class/interface?
        -> Generate classfile bytes with matching package
        -> Obtain Lookup with full privilege access
        -> defineHiddenClass(bytes, initialize, options)
        -> Retain Class/Lookup/MethodHandle while still in use
        -> If an array of the hidden class is needed, create with Array.newInstance
~~~

**Additional checks along the class-generation branch:** Being the right non-array class/interface kind is not enough. The classfile must be valid, the target JDK must support the classfile version, the package in the bytes must match the lookup class, lookup privileges must be full, and module/access conditions must also satisfy the JVM. `ClassOption.NESTMATE` or `STRONG` cannot turn a primitive, `void`, or array class into a hidden class.

**Security:** Hidden classes are not a sandbox. Only define bytecode produced or controlled by trusted components; do not hand privileged lookups arbitrarily to external plugins.

## 13. Common Confusions

1. **“Having a `Class<?>` means there are classfile bytes for that type.”** False for primitives, `void`, and array classes.
2. **“`void.class.isPrimitive() == false`.”** False: the API returns `true`.
3. **“`int[].class.isPrimitive() == true` because its element is `int`.”** False: an array is a reference type.
4. **“An array-of-hidden also has `isHidden() == true`.”** False: the array itself is never hidden; inspect the component.
5. **“You cannot create an array holding hidden instances.”** False: `Array.newInstance(hiddenType, n)` is valid.
6. **“`Lookup.defineHiddenClass` accepts `String[].class`.”** False: its signature accepts classfile `byte[]` for a non-array class/interface.
7. **“Just renaming bytes to an array descriptor creates a hidden array.”** False: the JVM creates array classes from component types, not through a class-file generator like that.
8. **“`void[]` is like `new int[0]`.”** False: one has no valid type at all; the other is an empty array with component `int`.
9. **“Both array-creation APIs throw `IllegalArgumentException` for `void`.”** False: `void.class.arrayType()` throws `UnsupportedOperationException`.
10. **“`privateLookupIn(int.class, ...)` works if `--add-opens` is added.”** False: primitive/void/array targets are rejected for their type kind.
11. **“Hidden classes cannot contain primitive fields.”** False: `Generated` has an `int` field/constructor/method and is defined as hidden.
12. **“`Class.arrayType()` already creates an array object.”** False: it only returns the type mirror; use `Array.newInstance` to create an object.
13. **“`Class.getComponentType()` on a multidimensional array returns the innermost element.”** False: it returns the immediate component; you must loop.
14. **“`void.class` is `Void.class`.”** False: `void` and the wrapper `java.lang.Void` are two distinct entities.
15. **“`isHidden=false` means the array has a nominal descriptor.”** False for arrays with a hidden element.
16. **“Hidden classes defined from the same bytes are interchangeable.”** False: each definition yields a distinct class identity.

## 14. Exercises and Pass Criteria

**Exercise 1 — Type identification.** Tabulate the three flags `isPrimitive`, `isArray`, and `isHidden` for `int.class`, `void.class`, `int[].class`, and `String.class`. **Pass** when you explain why `void` is primitive according to the API yet cannot serve as an element.

**Exercise 2 — Generating a hidden class with primitives.** Run the two files from Section 6. **Pass** when you observe `hiddenIsHidden=true`, `instanceIsHidden=true`, `methodValue=17`, and explain why a class containing an `int` field is not a hidden primitive.

**Exercise 3 — Array holding hidden instances.** Call `Array.newInstance(hiddenType, 2)` and inspect `getComponentType()`. **Pass** when you observe that the array is not hidden while its component is hidden, and use `Array.get/set` with the right type.

**Exercise 4 — `privateLookupIn` invalid targets.** Test `int.class`, `void.class`, and `String[].class`. **Pass** when each throws `IllegalArgumentException` and you recognize this is not a missing `opens` issue.

**Exercise 5 — `MethodType` with `void`.** Construct `MethodType.methodType(void.class, int.class, int[].class)` and try `void.class` as a parameter. **Pass** when the descriptor is `(I[I)V` and using `void` as a parameter is rejected.

**Exercise 6 — Two array APIs.** Compare `Array.newInstance(void.class, 2)` and `void.class.arrayType()`. **Pass** when you know the two exception types are `IllegalArgumentException` and `UnsupportedOperationException`, respectively.

**Exercise 7 — Multidimensional arrays.** Construct `hiddenType.arrayType().arrayType()`. **Pass** when you recognize `getComponentType()` must be called twice to reach the hidden element.

**Exercise 8 — Identity.** Define two hidden classes from the same bytes, then obtain their array types. **Pass** when you explain why both the classes and their array types have distinct identities.

**Exercise 9 — Nominal form.** Check `describeConstable()` on a hidden class and an array with a hidden element. **Pass** when both return empty and you understand names cannot be used to reload them like ordinary classes.

**Exercise 10 — Generator architecture.** Design a function taking `Class<?>` to decide between generating a class or an array. **Pass** when you do not confuse primitives/void/arrays with non-array classfiles, avoid out-of-scope reflection APIs, and verify package and lookup privileges properly.

## 15. Authoritative Documentation Still in Force

- [JEP 371 — Hidden Classes (Java 15)](https://openjdk.org/jeps/371): purpose, model, and capabilities for defining hidden classes.
- [Oracle Java SE 25 — Class](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html): `isPrimitive`, `isArray`, `isHidden`, `getComponentType`, `arrayType`, `describeConstable`, *Hidden Classes*.
- [Oracle Java SE 25 — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `defineHiddenClass`, non-array classfile, package, and lookup privilege requirements.
- [Oracle Java SE 25 — MethodHandles](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.html): `privateLookupIn`, proper-class target requirement, and module protections.
- [Oracle Java SE 25 — Array](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Array.html): `newInstance`, `get`, and `set`.
- [Oracle Java SE 25 — MethodType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodType.html): return/parameter types and JVM method descriptors.
- [JVM Specification `5.3.3` — Creating Array Classes](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-5.html#jvms-5.3.3): array classes created by the JVM from component types.

**Key takeaway:** A hidden class can only be a **non-array class/interface** defined from valid class-file bytes; primitives, `void`, and array classes cannot be defined that way. **Arrays whose element type is a hidden class are completely valid**, though the array itself has `isHidden() == false`. Choose the right API based on the kind of `Class<?>`, understand the role of `void`, and verify exceptions, component types, and class identities at runtime.