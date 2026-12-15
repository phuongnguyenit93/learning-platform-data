# Default Methods and Bytecode-Level Invocation in Java 8+

> **Parent topic:** JVM and Tools. A *default method* allows an interface to have an instance method with a default body so implementing classes can use or override it. The method body is stored in the **interface's class file**; implementing classes do not need a copy. When invoked, the JVM selects an implementation based on the static type of the receiver, the class hierarchy, and the superinterface hierarchy. Therefore, the same method can be called using `invokeinterface`, `invokevirtual`, or `invokespecial`. This article uses `javap` to inspect Java 8 bytecode and explain the differences.

## 1. Learning objectives

You will be able to:
1. Explain why Java 8 added default methods and how they support interface evolution.
2. Write default methods properly and distinguish them from abstract/static/private interface methods.
3. Apply implementation selection rules: class/superclass, more specific subinterface, and resolving two independent defaults.
4. Use `InterfaceName.super.method()` to call a default method of a direct superinterface.
5. Know that default methods are stored in the interface class file, not copied into implementing classes.
6. Read method flags, the `Code` attribute, constant pool, method descriptors, and class-file major version.
7. Distinguish `invokeinterface`, `invokevirtual`, `invokespecial`, and `invokestatic`.
8. Use `javap -c -p -v` to inspect actual instructions and symbolic references.
9. Understand cases where the receiver has a class type yet the JVM still selects a default method from an interface.
10. Recognize binary compatibility risks when adding a default method to a published interface.

## 2. What problem do default methods solve?

Before Java 8, interfaces primarily declared abstract methods. If a library added an abstract method to an interface already implemented by many third-party classes, those classes could be forced to add an implementation upon recompilation.

Java 8 allows interfaces to define methods with a body:

```java
public interface Logger {
    void log(String message);

    default void flush() {
        // Common default behavior.
    }
}
```

Older classes can inherit `flush()` without needing to override it. Classes needing custom behavior can still declare `@Override public void flush()`.

**A default method is an instance method with a body inside an interface.** It has a `this` receiver and can call other abstract instance methods, but it does not turn an interface into a class: interfaces have no instance fields, constructors, or per-object state.

### 2.1. Syntax and characteristics

```java
public interface Greeter {
    default String greet(String name) {
        return "Hello, " + name;
    }
}

class EnglishGreeter implements Greeter {
    // Inherits greet() without rewriting it.
}
```

- `default` is a modifier for methods in interfaces.
- Default methods are `public`; if `public` is omitted, it is still implicitly public.
- The method must have a body; it cannot be both `default` and `abstract`.
- Implementing classes can inherit or override the method.
- When overriding, the access level of a public method cannot be reduced.
- `@Override` should be used so the compiler verifies override intent.

A default method is not a “method automatically copied” into every implementing class. It is an implementation belonging to the interface, which the JVM locates when selecting a method for an object.

### 2.2. Default vs. abstract, static, and private interface methods

| Method kind | Has body? | Has receiver object? | Inherited by implementing class as instance behavior? |
| --- | --- | --- | --- |
| Abstract interface method | No | Yes when called on an object | Concrete classes must provide an implementation |
| Default interface method | Yes | Yes | Yes, unless overridden or governed by other precedence rules |
| Static interface method | Yes | No | Not inherited as an instance method |
| Private interface method | Yes | Yes or static depending on declaration | Not inherited by implementing classes |

Static methods in interfaces have existed since Java 8, but they are not default methods:

```java
interface Texts {
    static String empty() {
        return "";
    }
}

String value = Texts.empty();
```

Private interface methods were introduced only in **Java 9**; they help share internal code among methods within an interface, not as an API for implementing classes to call directly. The Java 8 examples in this article do not use private interface methods.

A default method also cannot declare a method override-equivalent to public methods of `Object` such as `toString()`, `equals(Object)`, or `hashCode()`. Those methods already have implementations in the class hierarchy and have separate rules.

## 3. Selection rules when multiple interfaces declare the same method

### 3.1. Methods in a class or superclass take precedence

If the class hierarchy has an instance method with the same signature as an interface default method, the method in the class hierarchy takes precedence:

```java
interface HasOrigin {
    default String origin() {
        return "interface";
    }
}

class Parent {
    public String origin() {
        return "class";
    }
}

class Child extends Parent implements HasOrigin {
    // Inherits Parent.origin().
}

// new Child().origin() returns "class".
```

If a superclass declares the method abstract, a default method does not automatically remove the class hierarchy's obligation to implement the abstract method. Concrete subclasses may still have to override that method.

### 3.2. Default from a more specific subinterface takes precedence

If a subinterface overrides a superinterface's default method, the implementation from the more specific subinterface is inherited:

```java
interface Root {
    default String label() { return "root"; }
}

interface Left extends Root {
    @Override
    default String label() { return "left"; }
}

interface Right extends Root {
    // Inherits Root.label().
}

interface Bottom extends Left, Right {
    // Inherits Left.label(), because Left is more specific than Root.
}
```

Multiple inheritance paths to the same declaration do not automatically create multiple distinct implementations.

### 3.3. Two independent defaults: the class must resolve the conflict

If two unrelated superinterfaces declare default methods with the same signature, the compiler does not choose automatically by the `implements` order:

```java
interface A {
    default String value() { return "A"; }
}

interface B {
    default String value() { return "B"; }
}

// Invalid if a concrete class does not override:
// class Broken implements A, B { }
```

The class or subinterface must override and decide the behavior:

```java
class Combined implements A, B {
    @Override
    public String value() {
        return A.super.value() + "+" + B.super.value();
    }
}
```

The result is `A+B`. `A.super.value()` and `B.super.value()` explicitly invoke the implementations of the respective direct superinterfaces.

If `A` is only an indirect superinterface via `Combined`, the implementing class cannot arbitrarily write `A.super.value()`; it must call `Combined.super.value()` if `Combined` provides a suitable default method. The `InterfaceName.super.method()` syntax is for a **direct superinterface**.

A subinterface can also override to resolve a conflict. When abstract/default declarations share a signature, the compiler applies the JLS inheritance/override rules; do not assume any arbitrary default always beats an abstract method.

### 3.4. Two different uses of `super`

- `super.method()` calls the implementation belonging to the class superclass.
- `InterfaceName.super.method()` calls the default method of a direct superinterface.
- `this.method()` or `object.method()` is a regular instance call, allowing dynamic dispatch.

Do not replace `InterfaceName.super.method()` with `super.method()` when the goal is to select an interface's implementation.

## 4. Where are default methods stored in the class file?

When compiling an interface with a default method, the compiler stores the method body in `InterfaceName.class`. Implementing classes only declare the interface in metadata; **no copy of the method is inserted into the implementing class by the compiler**.

With the `Greeting` example in the hands-on section:
- `Greeting.class` declares `greet()` with a body in the `Code` attribute.
- `Inherited.class` only declares a constructor and has no `greet()` method.
- An object of `Inherited` can still call `greet()` because the JVM can find the appropriate implementation in the superinterface hierarchy.

Reflection can also verify this:

```java
Method method = Greeting.class.getDeclaredMethod("greet");
System.out.println(method.isDefault());
```

`Method.isDefault()` returns `true` for a default method declared in an interface. `Inherited.class.getDeclaredMethods()` does not contain `greet()` because the class did not declare that method itself.

### 4.1. Class-file version and method flags

Java 8 uses class-file **major version 52**. When using a newer JDK with `javac --release 8`, the compiler still produces class file version 52.

Example `javap -v Greeting` output:

```text
public default java.lang.String greet();
  descriptor: ()Ljava/lang/String;
  flags: (0x0001) ACC_PUBLIC
  Code:
    ...
```

Easy-to-miss details:
- `javap` displays the word `default` so readers can recognize the method.
- Among method access flags, **there is no separate flag named `ACC_DEFAULT`**.
- The method has `ACC_PUBLIC` and a body in `Code`; it does not have `ACC_ABSTRACT`.
- `descriptor: ()Ljava/lang/String;` means the method takes no parameters and returns `java.lang.String`.

### 4.2. Constant pool: Methodref and InterfaceMethodref

A class file has a constant pool containing symbolic references to classes, interfaces, fields, and methods. Two important entries:

- `CONSTANT_Methodref`: reference to a class's method.
- `CONSTANT_InterfaceMethodref`: reference to an interface's method.

`javap` usually prints these shortened as `Methodref` and `InterfaceMethodref`. The entry specifies the owner, method name, and descriptor. The opcode uses the symbolic reference to resolve the method, and then the JVM selects the implementation according to the corresponding rules.

## 5. Four opcodes to distinguish

A default method does not have a single opcode. The opcode depends on **the call form and the static type of the receiver**; the final implementation is selected by the JVM according to method resolution/selection rules.

| Opcode | Primary meaning | Common example |
| --- | --- | --- |
| `invokeinterface` | Call method through an interface reference | `Greeting g; g.greet()` |
| `invokevirtual` | Call instance method through a class method reference, dynamic dispatch by object | `Child c; c.origin()` |
| `invokespecial` | Call requiring special handling | Constructor, `super.method()`, `InterfaceName.super.method()` |
| `invokestatic` | Call static method | `Texts.empty()` |

### 5.1. `invokeinterface`

When the receiver's static type is an interface, javac typically emits `invokeinterface` with a symbolic reference to the interface method. The JVM checks that the object implements the interface and selects the appropriate method based on the runtime class.

If the class overrides the method, the implementation in the class hierarchy is chosen. Otherwise, the JVM can select a maximally-specific default method in the superinterface hierarchy. If there are multiple defaults with none more specific, the binary call may fail with `IncompatibleClassChangeError`.

### 5.2. `invokevirtual`

`invokevirtual` is normally used for calls through a class reference. However, the JVM allows the symbolic reference of `invokevirtual` to resolve to an interface method. If the class hierarchy has no matching implementation, the JVM can select a non-abstract default method from the superinterface hierarchy.

In the hands-on program, the call `value.greet()` where `value` has static type `Inherited` is compiled by javac to `invokevirtual Inherited.greet`, even though `Inherited` does not declare a `greet()` method. The JVM still finds the default method `Greeting.greet()`.

**You cannot look only at the opcode name and conclude whether the method body is declared in a class or an interface.** You must read the symbolic reference, class hierarchy, and superinterface metadata.

### 5.3. `invokespecial`

`invokespecial` is used for constructors, superclass methods, and direct calls to a direct superinterface's default method:

```java
class Resolved implements Combined {
    String callInterfaceDefault() {
        return Combined.super.value();
    }

    String callClassSuper() {
        return super.toString();
    }
}
```

`Combined.super.value()` is compiled by javac into `invokespecial` with a symbolic reference to the interface method `Combined.value()`. Inside `Combined.value()`, the calls `A.super.value()` and `B.super.value()` also use `invokespecial`.

This is a call selecting a specific implementation, unlike `this.value()` which uses dynamic dispatch.

### 5.4. `invokestatic`

A static method in an interface is not a default method and is called via the interface name:

```java
interface Numbers {
    static int twice(int value) {
        return value * 2;
    }
}

int result = Numbers.twice(21);
```

Calling a static interface method uses `invokestatic` with a symbolic reference to the interface method. Static methods are not inherited like instance default methods.

## 6. Complete Java 8 program to observe dispatch

The following program tests:
- Default methods are declared in the interface, not the implementing class.
- Calls through an interface-typed variable and a class-typed variable.
- A method from a superclass takes precedence over an interface default.
- Two conflicting defaults are resolved by overriding in a subinterface.
- `InterfaceName.super` and `super.method()` have different bytecode.

Save source as `DefaultMethodBytecodeDemo.java`:


```java
import java.util.Arrays;

interface Greeting {
    default String greet() { return "hello"; }
}

interface A {
    default String value() { return "A"; }
}

interface B {
    default String value() { return "B"; }
}

interface Combined extends A, B {
    @Override
    default String value() {
        return A.super.value() + "+" + B.super.value();
    }
}

interface ClassDefault {
    default String origin() { return "interface"; }
}

class Parent {
    public String parentOnly() { return "parent"; }
    public String origin() { return "class"; }
}

class Inherited extends Parent implements Greeting, ClassDefault {
    // Inherits Greeting.greet() and Parent.origin().
}

class Resolved extends Parent implements Combined {
    String explicitInterfaceDefault() {
        return Combined.super.value();
    }

    String explicitClassSuper() {
        return super.parentOnly();
    }
}

public class DefaultMethodBytecodeDemo {
    static String throughInterface(Greeting value) {
        return value.greet();
    }

    static String throughClass(Inherited value) {
        return value.greet();
    }

    static String directClass(Resolved value) {
        return value.parentOnly();
    }

    public static void main(String[] args) throws Exception {
        Inherited first = new Inherited();
        Resolved second = new Resolved();

        boolean declaredInInterface =
                Greeting.class.getDeclaredMethod("greet").isDefault();
        boolean declaredInClass = Arrays.stream(
                Inherited.class.getDeclaredMethods())
                .anyMatch(method -> method.getName().equals("greet"));

        System.out.println("default declared in interface: "
                + declaredInInterface);
        System.out.println("default declared in class: " + declaredInClass);
        System.out.println("interface-typed call: "
                + throughInterface(first));
        System.out.println("class-typed call: " + throughClass(first));
        System.out.println("class method wins: " + first.origin());
        System.out.println("diamond resolution: " + second.value());
        System.out.println("explicit interface super: "
                + second.explicitInterfaceDefault());
        System.out.println("explicit class super: "
                + second.explicitClassSuper());
        System.out.println("class receiver call: " + directClass(second));
    }
}
```

## 7. Compiling, running, and using javap

On JDK 9 and later, use `--release 8` to verify Java 8 API/language target:

```bash
javac --release 8 DefaultMethodBytecodeDemo.java
java DefaultMethodBytecodeDemo
```

If using JDK 8 itself, just run `javac DefaultMethodBytecodeDemo.java` then `java DefaultMethodBytecodeDemo`; the Java 8 compiler already generates class file version 52.

**Actual verified stdout:**

```text
default declared in interface: true
default declared in class: false
interface-typed call: hello
class-typed call: hello
class method wins: class
diamond resolution: A+B
explicit interface super: A+B
explicit class super: parent
class receiver call: parent
```

`javap` is the JDK tool for disassembling class files:

| Command | Effect |
| --- | --- |
| `javap Greeting` | Lists basic interfaces and methods |
| `javap -c Greeting` | Prints JVM instructions in the `Code` attribute |
| `javap -p Greeting` | Also shows non-public members |
| `javap -v Greeting` | Prints details: version, constant pool, flags, descriptors, and attributes |
| `javap -c -p -v Greeting` | Combines disassembly and complete class-file information |

Run in the same directory containing the class files:

```bash
javap -c -p -v DefaultMethodBytecodeDemo
javap -c -p -v Greeting
javap -c -p -v Combined
javap -c -p -v Resolved
javap -c -p -v Inherited
```

### 7.1. Calling via interface type: `invokeinterface`

In `throughInterface(Greeting)`, javac produces bytecode equivalent to:

```text
static java.lang.String throughInterface(Greeting);
  0: aload_0
  1: invokeinterface #7, 1
       // InterfaceMethod Greeting.greet:()Ljava/lang/String;
  6: areturn
```

`aload_0` pushes the receiver from local variable 0 onto the operand stack. `invokeinterface` references `Greeting.greet` via a constant pool entry of type `InterfaceMethodref`. The JVM selects the appropriate implementation for the actual object; `areturn` returns the String to the caller.

### 7.2. Calling via class type even though the method is in an interface: `invokevirtual`

The method `throughClass(Inherited)` in the same compilation yields:

```text
static java.lang.String throughClass(Inherited);
  0: aload_0
  1: invokevirtual #13
       // Method Inherited.greet:()Ljava/lang/String;
  4: areturn
```

The constant pool records a symbolic reference to `Inherited.greet` as a `Methodref`, even though `Inherited.class` does not declare a `greet()` method. The JVM resolves the method reference and can locate the default method in the superinterface hierarchy.

This is an important detail: **you cannot say calling a default method always uses invokeinterface**. The static type of the receiver and the symbolic reference generated by the compiler determine the opcode; the JVM can still select an implementation located in an interface.

### 7.3. Explicitly calling an interface default: `invokespecial`

In class `Resolved`:

```java
String explicitInterfaceDefault() {
    return Combined.super.value();
}
```

`javap -c -p -v Resolved` shows:

```text
java.lang.String explicitInterfaceDefault();
  0: aload_0
  1: invokespecial #7
       // InterfaceMethod Combined.value:()Ljava/lang/String;
  4: areturn
```

`Combined.super.value()` is compiled into `invokespecial` with a symbolic reference to **interface method** `Combined.value()`. Inside the body of `Combined.value()`, the two calls `A.super.value()` and `B.super.value()` are also compiled into `invokespecial` to `A.value()` and `B.value()`.

### 7.4. Calling superclass: `invokespecial` with Methodref

```java
String explicitClassSuper() {
    return super.parentOnly();
}
```

Bytecode:

```text
java.lang.String explicitClassSuper();
  0: aload_0
  1: invokespecial #13
       // Method Parent.parentOnly:()Ljava/lang/String;
  4: areturn
```

Same mnemonic `invokespecial`, but the symbolic reference here is a method of class `Parent`, of type `Methodref`. Therefore, you must read both the opcode and the owner/reference type, not just the mnemonic.

Conversely, `value.parentOnly()` with a `Resolved`-typed receiver is a normal call and uses `invokevirtual`. It allows normal dispatch by object, whereas `super.parentOnly()` requires calling the superclass implementation.

### 7.5. Other lines to check

`javap -v Greeting` shows:
- `major version: 52`.
- `public default java.lang.String greet()`.
- `flags: ACC_PUBLIC` and has a `Code` attribute.
- No separate `ACC_DEFAULT` flag.

`javap -p Inherited` lists only the constructor; there is no `greet()` method. `javap -c -p -v Combined` shows that `Combined.value()` calls `A.value()` and `B.value()` using `invokespecial` with their respective `InterfaceMethodref` entries.

Offsets and constant-pool indices like `#7`, `#13` depend on the class file/compiler. Focus on the opcode, owner name, method descriptor, and symbolic reference kind; do not hard-code those indices in analysis documents.

## 8. How does the JVM select a default method?

For an `invokeinterface` or `invokevirtual` call, the selection rules for an object can be summarized as follows:

1. If the runtime class declares a matching overriding method, use that method.
2. Otherwise, search from the direct superclass up through subsequent superclasses; a matching instance method in the class hierarchy takes precedence.
3. If the class hierarchy has no matching implementation, examine **maximally-specific superinterface methods**.
4. If there is exactly one matching non-abstract method, the JVM selects that method.
5. If there are multiple defaults with none more specific, the call may fail with `IncompatibleClassChangeError`. If there is no matching concrete implementation, `AbstractMethodError` may occur.

That is the runtime part. The Java compiler also detects conflicts at the source level; a concrete class cannot simply inherit two unrelated defaults with the same signature without overriding.

`invokespecial` has separate rules because it directly calls a method of the current class, superclass, or direct superinterface. In Java source, `InterfaceName.super.method()` may only be used with a direct superinterface and a valid default method.

### 8.1. Class method wins does not mean the default is deleted

In the demo, `Parent.origin()` and `ClassDefault.origin()` have the same signature. `Inherited.origin()` returns `"class"` because the superclass method takes precedence. The default method is still declared in the interface; it is simply not selected for this call.

### 8.2. Multiple inheritance paths do not mean multiple defaults

If an interface is inherited through multiple branches but ultimately there is only one matching declaration, the compiler/JVM does not treat the paths as multiple different implementations. A true conflict occurs when there are multiple independent non-abstract default declarations with the same signature and no specificity relation resolves them.

## 9. Binary compatibility when adding a default method

Default methods allow interfaces to evolve without forcing all old implementing classes to write a new method. According to the JLS, adding a default method or converting an abstract method into a default method **does not generally break binary compatibility** for previously compiled binaries.

However, an old binary might implement two independent interfaces; after a library update, both interfaces might declare default methods with the same signature. If the old binary calls the method with no default more specific than the other, the JVM may throw `IncompatibleClassChangeError` at the call site.

When designing public interfaces:
- Check whether the new signature collides with methods in superclasses or common interfaces.
- Choose a default implementation compatible with the contract of old implementations.
- Avoid default methods with side effects or assumptions about state that implementing classes do not have.
- Recompile/test key implementations to catch source-level conflicts.
- When there is a conflict, require the class/subinterface to override explicitly rather than relying on interface order.

## 10. Common mistakes when reading default methods and bytecode

| Misconception | Correct understanding |
| --- | --- |
| Thinking default methods are copied into every implementing class | The body lives in the interface class file; the class may not declare that method |
| Thinking default methods are static | They are instance methods; static interface methods are a separate kind |
| Thinking default methods always use `invokeinterface` | Class-typed receivers can use `invokevirtual` |
| Thinking `invokevirtual` cannot select a default method | The JVM can resolve the reference to an interface method and select a matching default |
| Thinking `Interface.super.m()` is the same as `super.m()` | One calls a direct superinterface, the other calls the class superclass |
| Calling `A.super.m()` when A is only an indirect superinterface | This syntax is only for direct superinterfaces |
| Thinking classes must override every default method | Classes can inherit defaults if no other precedence/conflict rules apply |
| Thinking two unrelated defaults are chosen by `implements` order | Must override to resolve explicitly |
| Thinking there is an `ACC_DEFAULT` flag in the class file | There is no such flag; it is a public method with Code and not abstract |
| Reading only the opcode and ignoring the constant pool owner | Must read both `Methodref`/`InterfaceMethodref` and owner name |
| Thinking `javap` shows CPU machine code | It disassembles JVM bytecode in the class file, not JIT native code |
| Thinking bytecode from all compilers matches offset-for-offset | Compilers may emit different sequences while preserving Java/JVM semantics |
| Using private interface methods in Java 8 | Private interface methods only exist from Java 9 |
| Thinking adding a default method is always 100% safe for all binaries | Some old binaries may hit `IncompatibleClassChangeError` when invoking two independent defaults |

## 11. Self-check exercises

**1.** Where is a default method declared in class files?  
— In the interface's class file, with a method body/`Code` attribute.

**2.** If an implementing class does not override a default method, does the compiler need to copy the method into the class?  
— No. The class can inherit the implementation through the interface hierarchy.

**3.** A variable of static type `Greeting` calls `greet()`: which opcode is normally used?  
— `invokeinterface`.

**4.** A variable of static type `Inherited` calls `greet()` in the example: which opcode is used?  
— `invokevirtual` with symbolic reference `Inherited.greet`; the JVM can still select `Greeting`'s default method.

**5.** Which opcode does `Combined.super.value()` in an implementing class use?  
— `invokespecial` with a symbolic reference to the interface method `Combined.value`.

**6.** Which opcode does `super.parentOnly()` use?  
— `invokespecial` with a symbolic reference to the class method `Parent.parentOnly`.

**7.** If a superclass has an instance method with the same signature as an interface default, which implementation takes precedence?  
— The method in the class hierarchy; if the superclass declaration is abstract, a concrete subclass must still fulfill the override obligation.

**8.** Two independent superinterfaces have default methods with the same signature. Can a concrete class compile without overriding?  
— No. It must override to resolve the conflict.

**9.** Is there an `ACC_DEFAULT` flag in method access flags?  
— No. `javap` identifies it from the interface context and method flags/body.

**10.** What does `javap -c -p -v` display?  
— Disassembled bytecode, non-public members, constant pool, flags, descriptors, class version, and attributes.

**11.** Which version does class-file major version 52 indicate?  
— Java SE 8.

**12.** Do default methods cause an interface to lose its eligibility to be a functional interface?  
— Not automatically. A functional interface can still have default/static methods as long as only one logical abstract method remains.

**13.** Can you write `A.super.m()` if a class only implements `Combined` and `Combined extends A`?  
— No; `A` is an indirect superinterface. Call `Combined.super.m()` if Combined provides a matching default.

**14.** Why can adding a default method cause an error on an old binary?  
— An old binary might implement two independent interfaces that later both declare default methods with the same signature; at invocation, the JVM cannot find a unique default and may throw `IncompatibleClassChangeError`.

## 12. Official documentation still applicable

- [Oracle Java SE 26 — JLS Chapter 9: Interfaces](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-9.html): declaring default methods, inheritance, overriding, and signature conflicts.
- [Oracle Java SE 26 — JLS Chapter 13: Binary Compatibility](https://docs.oracle.com/javase/specs/jls/se26/html/jls-13.html): `13.5.7 on changing method declarations in interfaces and adding default methods.
- [Oracle Java SE 26 — JVMS Chapter 5](https://download.java.net/java/early_access/jdk26/docs/specs/jvms/jvms-5.html): method resolution, interface method resolution, and `5.4.6 method selection.
- [Oracle Java SE 26 — JVMS Chapter 6](https://download.java.net/java/early_access/jdk26/docs/specs/jvms/jvms-6.html): instruction semantics of `invokeinterface`, `invokevirtual`, `invokespecial`, and `invokestatic`.
- [Oracle JDK 27 — javap tool](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html): disassembling class files and `-c`, `-p`, `-v` options.
- [Oracle Java 8 Compatibility Guide](https://www.oracle.com/java/technologies/javase/8-compatibility-guide.html): class-file major version 52 of Java 8.

**Summary:** A default method is an instance method with a body residing in the interface class file. Implementing classes do not need a copy of the method. Both `invokeinterface` and `invokevirtual` can select a default implementation based on runtime type; `invokespecial` is used when explicitly calling a superclass or direct superinterface implementation. To understand where a call actually goes, read the opcode, constant-pool reference, and method selection rules using `javap` alongside the JVMS.
