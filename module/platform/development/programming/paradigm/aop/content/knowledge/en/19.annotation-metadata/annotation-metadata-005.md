# Annotation Inheritance and Differences Between Declaration and Execution in Aspect/AOP

## 1. Why Does This Topic Matter?

In **Aspect-Oriented Programming (AOP)**, an **aspect** can use annotations as criteria to select which **join points** will be advised. For example, a developer marks a method with `@Audited` and expects that operation to be audited:

```java
@Audited
public void submit() {
    // business logic
}
```

When an application involves inheritance, interface implementations, or method overriding, this expectation easily breaks:

- Does an annotation on a **parent class** automatically appear on a child class?
- Does an annotation on a **parent method** automatically appear on an overriding method?
- If a child class **does not override** a method, which class does reflection report the method belongs to?
- Does an annotation on an **interface method** automatically apply to the implementation method?
- Do a method call through an interface type and a method execution on the implementation have the same metadata?
- If the runtime receiver carries a type annotation, does that mean the **called method** also has the annotation?
- When a proxy obtains a `Method` from an interface, will the advice read the right annotation on the implementation?
- Does a pointcut matching an annotation on a **declaration** mean advice is guaranteed to **run**?

Those questions lie at the intersection of **the Java type system**, **metadata inheritance rules**, **reflection**, and **an AOP engine's join-point selection mechanism**.

Key takeaway:

> **Inheriting behavior does not equal inheriting annotations; having an annotation in source also does not mean every runtime call is intercepted.**

This article presents general Aspect/AOP knowledge from basic to advanced, using **Java 17** as the language platform and **AspectJ** as one concrete example of annotation-based pointcut syntax. AspectJ syntax is neither mandatory nor the default syntax of every AOP system.

## 2. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **annotation declaration**, **class inheritance**, **method inheritance**, and **overriding**.
2. Explain the exact scope of the `@Inherited` meta-annotation in Java.
3. Distinguish **inherited methods** from **overridden methods**, even when both share the same name.
4. Understand the differences among `getMethod`, `getDeclaredMethod`, `getAnnotation`, and `getDeclaredAnnotation`.
5. Distinguish metadata on **interface declarations**, **implementation declarations**, **runtime classes**, and **join-point subjects**.
6. Distinguish method **call** from method **execution** when selecting annotations.
7. Design appropriate pointcuts when classes/methods/interfaces carry annotations in different places.
8. Identify the impact of retention policy, annotation targets, repeatable annotations, and parameter/type-use metadata.
9. Avoid inferring guaranteed runtime interception from pointcut matching when weaving/proxy boundaries remain.
10. Write positive/negative tests to verify exact coverage and advice behavior.

## 3. Annotations in Java Are Metadata, Not Execution Commands

An annotation is metadata attached to a program element. Example:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Audited {}
```

The `@Audited` annotation **does not run a single line of audit logic** on its own. Another component — a compiler, processor, runtime reflection, interceptor, or AOP weaver — must **read** the metadata and determine behavior.

Three phases must be separated:

```text
Source declaration
  @Audited void submit()
        |
        v
Annotation metadata in source / class file / reflection
        |
        v
AOP pointcut or interceptor reads/selects metadata
        |
        v
Advice actually applied at a join point
```

The final step only happens when the tool supports that join-point kind, the class or call site is within processing scope, dynamic conditions hold, and the actual execution path crosses the interception boundary.

**Annotations do not automatically turn methods into advised operations.**

## 4. Three Retention Policies and Why They Matter

Java supports:

| Retention | Present in Source? | Present in Class File? | Readable by Standard Runtime Reflection? |
| --- | --- | --- | --- |
| `RetentionPolicy.SOURCE` | Yes | Not retained | No |
| `RetentionPolicy.CLASS` | Yes | Yes | Not via standard reflection annotation APIs |
| `RetentionPolicy.RUNTIME` | Yes | Yes | Yes |

If `@Retention` is unspecified, the default of an annotation type is **`CLASS`**.

Implications for AOP:

- A **compile-time weaver** can observe annotations per what the compiler/source or class file supports.
- Some **bytecode weavers** can analyze `CLASS`- or `RUNTIME`-retained annotations.
- A **runtime reflection-based interceptor** typically requires `RUNTIME`.
- For **annotation binding** into advice parameters at runtime, tools may require `RUNTIME`.
- `SOURCE` does not exist in binaries for a runtime-only interceptor to read back.

There is no rule that "using AOP always requires `RUNTIME` annotations" in all cases; identify **which phase actually reads the metadata**.

### 4.1. Annotation Target Differs from Retention

```java
@Target(ElementType.TYPE)
```

restricts where an annotation may be **declared**, not how long it persists.

```java
@Target(ElementType.METHOD)
```

permits placement on **method declarations**, without automatically applying to methods called inside the class.

```java
@Target(ElementType.TYPE_USE)
```

permits placement on **type usage positions**, differing from annotations on a method or class declaration. Pointcuts must be designed for the exact kind of metadata to select.

## 5. `@Inherited` in Java: Very Narrow Scope

The `java.lang.annotation.Inherited` meta-annotation indicates that an annotation may be looked up on a **superclass** when querying annotations on a **class declaration**.

Example:

```java
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Monitored {}

@Monitored
class Parent {}

class Child extends Parent {}
```

With reflection:

```java
Child.class.isAnnotationPresent(Monitored.class) // true
```

provided `Child` does not directly declare an annotation of the same type and the superclass chain holds a matching annotation.

However:

- `@Inherited` **does not propagate annotations from an interface to an implementing class**.
- `@Inherited` **does not propagate annotations of overridden methods**.
- `@Inherited` **does not propagate annotations of fields or constructors**.
- A subclass having an annotation under this rule does not give its methods corresponding method annotations automatically.
- `@Inherited` does not run advice, create pointcuts, or modify bytecode.

**Short sentence to remember: `@Inherited` is a lookup rule for annotations in a class hierarchy, not a rule that "everything inherits every annotation."**

### 5.1. Inheriting a Class Annotation Does Not Mean Redeclaring It

For `Child` above:

```java
Child.class.getAnnotation(Monitored.class)         // non-null
Child.class.getDeclaredAnnotation(Monitored.class) // null
```

The two reads express two different meanings:

- **getAnnotation:** the annotation is considered *present* per `AnnotatedElement` rules, checking superclasses for eligible `@Inherited` type annotations.
- **getDeclaredAnnotation:** only annotations **directly declared** on the queried element.

Even though `getAnnotation` on `Child` finds `Monitored`, the source code of `Child` still contains no direct `@Monitored` declaration.

### 5.2. A Subclass Declaring Its Own Annotation

If `Child` directly carries the same annotation type with a different value, the value on the subclass can **shadow** the superclass's inherited value under corresponding semantics.

Example:

```java
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Level {
    int value();
}

@Level(1)
class Base {}

@Level(2)
class Derived extends Base {}
```

`Derived.class.getAnnotation(Level.class).value()` returns `2`. Do not automatically merge `1` and `2` into a list if the annotation type is not designed to express aggregation.

## 6. Interface Annotations Are Not Inherited via `@Inherited`

Example:

```java
@Monitored
interface Task {}

class TaskImpl implements Task {}
```

Even when `Monitored` is declared `@Inherited`, Java does not treat `TaskImpl` as having the `Monitored` annotation merely for implementing `Task`.

```java
TaskImpl.class.isAnnotationPresent(Monitored.class) // false
```

Reason: Java's `@Inherited` rule traverses the **superclass chain**, not across all implemented interfaces.

### 6.1. Yet a Tool May Have Its Own Extended Policy

A metadata system or AOP engine can actively traverse:

```text
class -> superclass
      -> interfaces
      -> superinterfaces
```

and merge annotations per a policy. If it does so, that is a **tool resolver rule**, not the default semantics of `Class.getAnnotation`.

It must document:

- Does it traverse interfaces?
- If two interfaces carry the same annotation type with conflicting values, which is chosen?
- Does a direct class annotation take precedence over an interface?
- Does it traverse superinterfaces?
- Does it stop when a direct annotation is encountered?

Do not generalize one tool's custom interface lookup support into a universal rule of Java/AOP.

## 7. Inherited Methods and Overridden Methods Are Two Different Cases

Suppose:

```java
class Parent {
    @Audited
    public void original() {}

    @Audited
    public void overridden() {}
}

class Child extends Parent {
    @Override
    public void overridden() {}
}
```

There are two cases:

**Case A — non-overridden method**

`Child` does not declare `original()`. When looking up the inherited public method, reflection can return the exact `Method` declared on `Parent`. The `@Audited` annotation belongs to **Parent.original's declaration**, so it remains present on that `Method`.

**Case B — overridden method**

`Child.overridden()` is a **new method declaration**. Although it overrides the behavior of `Parent.overridden()`, the `@Audited` annotation **is not automatically copied** onto the new method declaration.

```text
Parent.original [@Audited]
       |
Child inherits unchanged
       -> reflection Method declaringClass = Parent
       -> annotation on that Method = present

Parent.overridden [@Audited]
       |
Child.overridden [no @Audited]
       -> reflection Method declaringClass = Child
       -> annotation on Child Method = absent
```

This is the central distinction of this lesson.

### 7.1. `@Inherited` Does Not Change This Rule

Even if an annotation type carries `@Inherited`, **method annotations are still not inherited across overrides**. That meta-annotation is defined for **class-level inheritance**.

If you want overrides to continue receiving AOP advice based on the parent annotation, you must design a **policy for looking up ancestor method metadata** or use a different type/signature pointcut; do not merely add `@Inherited`.

### 7.2. Overriding Does Not Mean Redeclaring Annotations

`@Override` only helps the compiler verify an override relationship. It does not copy runtime metadata from the parent method to the child method.

A child method may carry **completely different annotations**, even when returning the same result. Distinguish **behavioral substitutability** from **metadata inheritance**.

## 8. Reflection: `getMethod` and `getDeclaredMethod`

For class `Child`:

- `getMethod("name", ...)` searches **public methods**, including inherited public methods.
- `getDeclaredMethod("name", ...)` searches only methods **declared directly in the class**, regardless of visibility (though appropriate access rights are needed for invocation).
- `Method.getDeclaringClass()` tells which type the method declaration actually belongs to.
- `Method.getAnnotation(...)` reads annotations attached to **that method element**, without walking up the override chain automatically.
- `Class.getAnnotation(...)` can apply `@Inherited` for annotations on classes.

Example:

```java
Method inherited = Child.class.getMethod("original");
Method override = Child.class.getDeclaredMethod("overridden");

System.out.println(inherited.getDeclaringClass()); // Parent
System.out.println(override.getDeclaringClass());  // Child
```

This is an **illustrative code snippet**; a complete runnable Java 17 program follows next.

### 8.1. When Using `getMethods()`

`getMethods()` returns the set of public methods visible through the class, including inherited public methods. The result does not mean "every method declared in the class." Do not use it to conclude `@Audited` was declared directly on a class.

### 8.2. When Using `getDeclaredMethods()`

`getDeclaredMethods()` does not list inherited methods that exist only on a superclass/interface. If an aspect/interceptor uses this API without accounting for inheritance, it can miss annotations on inherited declarations.

### 8.3. Method Metadata Does Not Depend on Runtime Receiver in Standard Reflection

A `Method` object identifies a specific **declaration**. `method.getAnnotation(Audited.class)` does not change just because you invoke that method on an object of type `Parent` versus `Child`.

Conversely, **dispatch upon invocation** can pick the receiver's overriding implementation. This is a very important declaration/execution boundary.

## 9. Runnable Java 17: Class Annotations, Method Overrides, Interfaces, and Dispatch

The following program needs no AOP framework or special compiler. It uses reflection and a handwritten interceptor to illustrate precisely that **metadata can differ from the behavior that actually executes**.

Create the file `AnnotationInheritanceDemo.java`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;

public class AnnotationInheritanceDemo {

    @Inherited
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE)
    @interface Monitored {}

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface Audited {}

    @Monitored
    static class Parent {
        @Audited
        public String process() {
            System.out.println("business:parent-process");
            return "parent";
        }

        @Audited
        public String inherited() {
            System.out.println("business:inherited");
            return "inherited";
        }
    }

    static class Child extends Parent {
        @Override
        public String process() {
            System.out.println("business:child-process");
            return "child";
        }
    }

    @Monitored
    interface Tagged {}

    static class TaggedImpl implements Tagged {}

    interface Task {
        @Audited
        String apply();
    }

    static class TaskImpl implements Task {
        @Override
        public String apply() {
            System.out.println("business:task");
            return "task";
        }
    }

    static void execute(String label, Object receiver,
                        Method selectedMethod) throws Exception {
        boolean annotated =
                selectedMethod.isAnnotationPresent(Audited.class);

        System.out.println("case:" + label
                + ":declaration="
                + selectedMethod.getDeclaringClass().getSimpleName()
                + ":annotated=" + annotated);

        if (annotated) {
            System.out.println("advice:before:" + label);
        }

        Object result = selectedMethod.invoke(receiver);
        System.out.println("result:" + result);

        if (annotated) {
            System.out.println("advice:after:" + label);
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println("class:child:present="
                + Child.class.isAnnotationPresent(Monitored.class));
        System.out.println("class:child:declared="
                + (Child.class.getDeclaredAnnotation(
                        Monitored.class) != null));
        System.out.println("class:interface-impl:present="
                + TaggedImpl.class.isAnnotationPresent(Monitored.class));

        Method childOverride =
                Child.class.getDeclaredMethod("process");
        Method inheritedMethod =
                Child.class.getMethod("inherited");
        Method interfaceMethod =
                Task.class.getMethod("apply");
        Method implementationMethod =
                TaskImpl.class.getMethod("apply");
        Method parentMethod =
                Parent.class.getMethod("process");

        System.out.println("method:child-override:annotated="
                + childOverride.isAnnotationPresent(Audited.class));
        System.out.println("method:inherited:declaring="
                + inheritedMethod.getDeclaringClass().getSimpleName());
        System.out.println("method:inherited:annotated="
                + inheritedMethod.isAnnotationPresent(Audited.class));
        System.out.println("method:interface:annotated="
                + interfaceMethod.isAnnotationPresent(Audited.class));
        System.out.println("method:implementation:annotated="
                + implementationMethod.isAnnotationPresent(Audited.class));

        Child child = new Child();
        TaskImpl task = new TaskImpl();

        execute("parent-method-on-child", child, parentMethod);
        execute("child-override", child, childOverride);
        execute("inherited-method", child, inheritedMethod);
        execute("interface-declaration", task, interfaceMethod);
        execute("implementation-declaration",
                task, implementationMethod);
    }
}
```

Compile/run with JDK 17 or higher:

```bash
javac AnnotationInheritanceDemo.java
java AnnotationInheritanceDemo
```

**Exact expected stdout:**

```text
class:child:present=true
class:child:declared=false
class:interface-impl:present=false
method:child-override:annotated=false
method:inherited:declaring=Parent
method:inherited:annotated=true
method:interface:annotated=true
method:implementation:annotated=false
case:parent-method-on-child:declaration=Parent:annotated=true
advice:before:parent-method-on-child
business:child-process
result:child
advice:after:parent-method-on-child
case:child-override:declaration=Child:annotated=false
business:child-process
result:child
case:inherited-method:declaration=Parent:annotated=true
advice:before:inherited-method
business:inherited
result:inherited
advice:after:inherited-method
case:interface-declaration:declaration=Task:annotated=true
advice:before:interface-declaration
business:task
result:task
advice:after:interface-declaration
case:implementation-declaration:declaration=TaskImpl:annotated=false
business:task
result:task
```

### 9.1. Why Is `Child.class.isAnnotationPresent(Monitored.class)` True?

`Monitored` is meta-annotated with `@Inherited` and placed on `Parent`. `Child` extends `Parent` without directly declaring `Monitored`, so runtime class reflection looks it up via the inherited class annotation rule.

`Child.class.getDeclaredAnnotation(...)` is `null` because there is no direct annotation declaration on `Child`.

### 9.2. Why Does `TaggedImpl` Lack the Annotation?

`TaggedImpl` implements `Tagged`, and `@Inherited` **does not look up annotations across the interface hierarchy**.

This is a result of **Java reflection semantics**, not a verdict on whether any given AOP engine does or does not have a custom interface metadata resolver.

### 9.3. Why Does `Child.process` Lack `@Audited`?

`Child.process()` is a **new override declaration**. Method-level annotations from `Parent.process` are not inherited automatically by Java.

### 9.4. Why Does `Child.inherited` Still Have `@Audited` via `getMethod`?

`Child` does not override `inherited`, so `getMethod("inherited")` returns the `Method` declared on `Parent`. The annotation exists **on `Parent`'s declaration**, not copied onto `Child`.

### 9.5. Why Does `parent-method-on-child` Print `business:child-process`?

The interceptor receives a `Method` object representing `Parent.process` (which has `@Audited`), yet invokes it on an actual receiver of type `Child`.

Under Java's dynamic dispatch for overridden instance methods, `Method.invoke(child)` executes **`Child.process`**. Thus:

```text
Metadata is read from Parent.process
Actual body executed is Child.process
```

The program intentionally simulates a **policy selecting metadata based on the passed-in declaration**, without claiming an AOP engine must behave identically at every call/execution join point.

### 9.6. Why Does `interface-declaration` Have Advice While `implementation-declaration` Does Not?

`Task.apply` is annotated with `@Audited`; `TaskImpl.apply` is not. An interceptor reading the interface `Method` sees the annotation; an interceptor reading the implementation `Method` does not.

Both invocations ultimately execute the **same `TaskImpl.apply` body**. The difference lies in the **source of declaration metadata**, not the business body.

### 9.7. Limitations of the Demo

- No actual weaving or pointcut DSL.
- The interceptor only checks the single `Method` object passed in; it does not auto-select join points across the application.
- Methods in the demo are public so reflection invocation avoids access restrictions.
- Reflection `invoke` can wrap business exceptions in `InvocationTargetException`; this example does not exercise an error branch.
- Selecting source/interface metadata is an **illustrative policy**, not proof another engine works identically.
- Does not simulate bridge methods, generics, default methods, concurrency, or asynchronous completions.

## 10. "Declaration" and "Execution" Are Two Independent Axes

Distinguish the **declaration site** from the **runtime execution site**.

```text
Interface Task.apply() [@Audited]          metadata on interface
                   |
                   v
        TaskImpl.apply() [no annotation]
                   |
                   v
             Runtime executes TaskImpl.apply
```

Four distinct things:

1. **Annotated declaration:** which exact element carries the annotation?
2. **Static signature at call site:** through which type does the compiler see the call?
3. **Runtime receiver class:** which class does the real object belong to?
4. **Executed method body:** which code does runtime dispatch run?

An AOP engine may depend on one or more of these depending on **pointcut kind**, **designator**, and **weaving boundary**.

### 10.1. Never Say "Annotated Method" Without Specifying Which `Method`

At minimum, specify: `Task.apply` on the interface, `TaskImpl.apply` on the implementation, or `Parent.process` on the superclass?

They are not equivalent elements in Java reflection, even though they stand in an override/implementation relationship.

## 11. Method Call Differs from Method Execution in AOP

Two join-point kinds have different semantics in AOP models supporting both:

- **Method call join point:** the event at the **site calling** a method.
- **Method execution join point:** the event at the **moment the method body executes**.

Example:

```java
Task task = new TaskImpl();
task.apply();
```

In source, the static type of `task` is `Task`, yet runtime dispatch executes `TaskImpl.apply`.

In an engine supporting call-site weaving, an annotation-based pointcut on the call signature may inspect the **declaration referenced by the call site**.

With execution weaving, the pointcut may inspect the **method execution subject** corresponding to the implementation body.

**Therefore, the same logical invocation can match an annotation-based call pointcut without matching an annotation-based execution pointcut**, or vice versa, depending on where metadata sits and the engine's exact rules.

### 11.1. Java Dynamic Dispatch Does Not Copy Metadata Automatically

Dynamic dispatch chooses the execution body. It **does not attach `@Audited` from the interface/parent onto the implementation/override class**. Any metadata inheritance choice beyond Java's rules must be expressed via a resolver or pointcut policy.

## 12. AspectJ Syntax: `@annotation`

This section uses the **AspectJ pointcut language** for illustration. It is neither pure Java syntax nor standard across all tools.

```java
pointcut annotatedExecutions():
    execution(* *(..)) && @annotation(Audited);

before(): annotatedExecutions() {
    System.out.println("audited execution");
}
```

**This is an AspectJ code snippet**, assuming `Audited` exists with appropriate retention/target and an `aspect` encloses the declarations. It denotes **execution join points** whose **subject** is considered to have `@Audited`.

Things **not to infer** from the example:

- There is no rule "overrides of an annotated method are also annotated."
- There is no rule "implementation methods inherit method annotations from interfaces."
- It does not mean annotating an interface automatically matches the implementation execution body.
- It does not guarantee all classes are woven into the application.
- It does not guarantee `SOURCE`-retained annotations can be read at runtime.

### 12.1. `@annotation` on Method Call

Another AspectJ snippet:

```java
pointcut annotatedCalls():
    call(* *(..)) && @annotation(Audited);
```

This pointcut selects **call join points** having the annotation on the call's subject, which is not equivalent to `execution`. With interfaces/overrides, the subject's metadata may differ from the method the JVM eventually executes.

AspectJ documentation distinguishes the **subject of the join point** from the runtime target; verify the exact kind, signature, and static call site.

### 12.2. Patterns with Annotations in the Method Signature

Also in AspectJ:

```java
execution(@Audited * *(..))
```

is an example using an **annotation pattern on the method declaration** to select executions. Although it can express a similar set to `@annotation` in some cases, binding annotation values or complex conditions requires checking the pointcut's specific semantics.

Do not confuse `@Audited` in the pattern with a Java method call named `Audited`.

## 13. `@within` and `@target` Do Not Have the Same Meaning

AspectJ has multiple annotation designators:

| Designator | Selection Focus in AspectJ |
| --- | --- |
| `@annotation(A)` | Annotation on the **subject** of the join point |
| `@within(A)` | Join point lies within code declared in a type carrying A |
| `@withincode(A)` | Join point lies within a method/constructor carrying A |
| `@this(A)` | Runtime type of the `this` object at the join point carries A |
| `@target(A)` | Runtime type of the target object carries A |
| `@args(A)` | Annotation on the runtime type of bound/matched arguments |

Designators have different retention requirements. According to AspectJ documentation:

- `@this`, `@target`, `@args` only match when the annotation has **runtime retention**.
- `@within`, `@withincode`, and `@annotation` can match annotations having at least **class-file retention** depending on weaving capabilities; when needing to **bind an annotation instance into advice**, runtime retention is required.

### 13.1. `@within`: Lexical Declaring Type

Example:

```java
@within(Monitored) && execution(* *(..))
```

is read as execution join points within code declared in a type satisfying the annotation condition under AspectJ semantics.

It **does not mean every method in the type has an `@Audited` method annotation**. This is a criterion on the **type declaration** and lexical location.

### 13.2. `@target`: Runtime Target Type

```java
@target(Monitored) && execution(* *(..))
```

emphasizes the annotation on the **runtime target type**. A runtime receiver that is a subclass of a type marked `@Inherited` may involve inherited class-level annotations per language/tool rules, whereas the lexical declaring type belongs to a different type.

Do not equate `@within` and `@target`: one asks **which type declares the code**, while the other asks **which type the runtime object belongs to**.

### 13.3. `@this` and `@target` Differ in Proxy-Like Models

Some AOP implementations distinguish the current `this` from the `target` object. In weaving models, exact bindings depend on the join-point kind. Do not apply a blanket formula "`this` is always the proxy" to all AOP engines; read the official semantics of your tool.

## 14. `@withincode`: Annotation on the Method *Containing* the Join Point

AspectJ example:

```java
call(* *(..)) && @withincode(Audited)
```

Idea: select **call join points** located **inside the code of a method/constructor marked `@Audited`**.

Differs from:

```java
call(* *(..)) && @annotation(Audited)
```

The second observes the annotation on the **subject of the call**, not on the **method enclosing the call statement**.

Example:

```java
@Audited
public void process() {
    helper();  // call sits inside an annotated method
}
```

`@withincode(Audited)` can select the call to `helper` because the call site is inside the body of annotated `process`, **even though `helper` does not carry `@Audited`**.

This is the difference between **"the declaration containing the running code"** and **"the declaration of the called method."**

## 15. Why Do Overrides Change Annotation-Based Pointcuts?

Given:

```java
class Parent {
    @Audited
    public void process() {}
}

class Child extends Parent {
    @Override
    public void process() {}
}
```

In Java, the annotation on `Parent.process` does not automatically appear on `Child.process`.

For a pointcut based on the **method execution annotation** of the overridden method:

```text
execute Parent.process -> subject annotated @Audited
execute Child.process  -> child declaration not annotated
```

When a call site uses static type `Parent` while the runtime receiver is `Child`, call-site selection may reference declaration `Parent.process` whereas the actual body is `Child.process`.

This explains a very common AOP issue: **marking a superclass method is not always enough to intercept all overrides with an execution annotation pointcut**.

### 15.1. Intentional Fixes

- **Re-attach the annotation on the override** if each implementation needs explicit confirmation.
- **Place a class-level annotation with `@Inherited`** and select via the proper type-level policy, if the requirement is "the entire type belongs to the audited group."
- **Write a resolver traversing overridden ancestor methods** if required and supported by the engine.
- **Use pointcuts by signature/type/interface/role** instead of relying solely on method annotations.
- **Use a publicly responsible wrapper/facade** to guarantee the security/audit boundary when annotation lookup via proxy can be ambiguous.

Do not try to solve this by adding `@Inherited` to `@Target(METHOD)` and expecting Java to inherit method annotations automatically.

## 16. Interface Method Annotations: Selecting the Interface or the Implementation?

Example:

```java
interface Billing {
    @Audited
    Receipt charge();
}

class BillingImpl implements Billing {
    @Override
    public Receipt charge() {
        // logic
    }
}
```

The `@Audited` annotation is on `Billing.charge`. `BillingImpl.charge` is a **separate method declaration** that does not automatically carry the annotation.

Ways to define policy:

**Policy A — by interface contract:** all implementations of `Billing.charge` are audited because the interface publishes a cross-cutting contract.

**Policy B — by implementation opt-in:** only concrete implementation methods carrying `@Audited` are audited.

**Policy C — by public entry point:** audit when callers pass through a specific facade/proxy, independent of inherited annotations.

All three can be reasonable depending on goals, but **they are not the same policy**.

### 16.1. Avoid Depending on How the Interceptor Obtains `Method`

An interface dynamic proxy may receive the `Method` metadata corresponding to the **interface**; another mechanism may see the implementation method. If code assumes it always gets the right source yet deployment changes interception strategy, coverage can shift.

The AOP contract should clearly state where annotations are read and whether there is fallback from implementation to interface.

### 16.2. When an Interface Has Multiple Parents

```text
Interface A declares work @Policy(level=1)
Interface B declares work @Policy(level=2)
Concrete C implements A, B
```

A resolver traversing interfaces on its own can encounter **conflicts**. Do not arbitrarily pick "the first interface" depending on unguaranteed reflection order.

You need a precedence policy, a merge rule, or to reject ambiguous configurations.

## 17. Do Not "Merge Annotations" by Intuition

Some systems attempt:

```text
Find annotation on:
  1. concrete method
  2. superclass method
  3. interface method
  4. runtime class
  5. superclass class annotation
```

This is a **custom resolver mechanism**. If you choose to implement it, document:

- Priority order.
- Stop at the first annotation or merge multiple annotations?
- What constitutes a valid override? Does it include covariant returns, generics?
- Are bridge/synthetic methods included?
- Are superinterfaces traversed?
- How diamond graphs are resolved.
- How repeatable annotations are returned.
- How type-level annotations differ from method-level annotations.
- If a negative or override annotation exists, which wins?
- Is metadata cached to avoid repeated reflection?

**Do not label a custom resolver algorithm as "Java annotation inheritance."** Document clearly that these are library semantics or application AOP policy.

## 18. Declaration Metadata and Runtime Context Must Be Evaluated Separately

Example of an annotation on a class:

```java
@Monitored
class SharedService {}
```

A runtime `SharedService` object has type metadata. That does not state every method carries `@Audited`.

An annotation on a method:

```java
@Audited
public void save() {}
```

does not say that runtime args, target, or caller carry `@Monitored`.

Therefore, when designing an aspect, separate:

1. **Type-level selection** — based on class/interface metadata per policy.
2. **Method-level selection** — based on method declaration metadata.
3. **Argument-level dynamic checks** — based on actual argument values/runtime types.
4. **Control-flow selection** — based on call stack/join-point flow context.
5. **Weaving coverage** — which classes/call sites are actually instrumented.

An "`@Audited` policy" can combine multiple criteria, but AND/OR/exclude must be expressed explicitly.

## 19. `@Inherited` and Repeatable Annotations

Java allows an annotation type to be declared `@Repeatable`. When looking up annotations via reflection:

- `getAnnotation(A.class)` has semantics for a **single annotation type**; it does not automatically return all repeated annotations.
- `getAnnotationsByType(A.class)` can **unwrap the container annotation** to return multiple instances of annotation type `A`.
- `getDeclaredAnnotationsByType(A.class)` only inspects direct/indirect annotations on the element, **without inheritance**.
- `getAnnotationsByType` on a class can consider `@Inherited` according to *associated* annotation rules.
- Rules for the **container annotation** must satisfy `@Repeatable` and `@Inherited` requirements in the JLS.

Structural example:

```java
@Inherited
@Repeatable(Labels.class)
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Label {
    String value();
}

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Labels {
    Label[] value();
}
```

This is a **Java code snippet** explaining the repeatable schema; the compiler needs `import java.lang.annotation.*` and declarations placed in a valid file. Both the repeatable type and container can be declared `@Inherited` if appropriate inheritance is desired.

### 19.1. Repeatable + Subclass Annotations Do Not Auto-Merge

If a superclass has two `@Label` annotations and a subclass has another `@Label`, do not assume the subclass list is **three**. Per rules regarding `getAnnotationsByType`, when the current class has directly/indirectly associated annotations, the result can prefer the current declaration instead of accumulating superclass ones.

An AOP resolver must clearly define whether to **shadow**, **append**, or **reject conflicts**.

## 20. Annotations on Parameters and Type Uses Differ from Method Annotations

Example:

```java
public void save(@Sensitive String token) {}
```

`@Sensitive` on a **parameter declaration** (if `@Target(PARAMETER)`) does not mean method `save` is annotated with `@Sensitive`.

Another example:

```java
public @Nonnull String lookup() { ... }
```

`@Nonnull` may be an annotation on the **return type use**, not necessarily a method declaration annotation, depending on supported `@Target`.

Java reflection distinguishes:

- `Method.getAnnotations()` for declaration annotations of the method.
- `Method.getParameterAnnotations()` for annotations on parameter declarations.
- `Method.getAnnotatedReturnType()` for type-use annotations of the return type.
- `Parameter.getAnnotations()` for parameter declaration annotations.
- `AnnotatedType` API for metadata attached to type uses.

AOP engines may support matching parameter annotations/type patterns via dedicated syntax. Do not treat `@annotation(A)` as searching for any annotation located anywhere in the method signature.

## 21. Bridge and Synthetic Methods with Generics

The Java compiler can create **bridge methods** to preserve polymorphism after type erasure. A class with:

```java
interface Store<T> {
    T load();
}

class StringStore implements Store<String> {
    public String load() {
        return "value";
    }
}
```

can have a synthetic bridge method in the class file to fulfill the erased signature contract.

Risks when building an annotation resolver:

- Reflection lists multiple `Method`s seemingly with the same name.
- Annotations may appear/be copied onto bridge methods depending on compiler mechanics; do not assume all toolchains behave identically.
- Pointcut signature/annotation matching may depend on compiler/weaver.
- Cache keys using only the method name easily collide across overloads/bridges.
- An executing method is not identical to the element where the annotation was originally placed in source.

When designing AOP that uses annotations for critical rules, test bytecode, `Method.isBridge()`, `Method.isSynthetic()`, and actual signatures with your compiler/toolchain.

### 21.1. Do Not Use Method Name as the Sole Metadata Key

`save(String)` and `save(long)` can carry different policies. Resolvers should identify methods by declaring type, name, parameter types, and relevant details; do not ignore overloads/generic erasure.

## 22. Interface Default Methods and Abstract Methods

An interface can have a **default method** with an implementation. When a class does not override it, the executed code can reside in the interface default method.

Unlike an abstract interface method that merely publishes a contract:

```java
interface AuditOps {
    @Audited
    default void audit() {
        // default code
    }
}
```

Depending on static receiver and weaving model:

- The call site may reference the method declaration in the interface.
- The execution body may be the interface's default implementation.
- If a class overrides it, both body and method declaration change.
- Reflection `getMethod` can return the interface method when the class inherits it.
- If a concrete class overrides, the annotation on the default method is not automatically copied onto the override.

Write dedicated tests for default methods instead of extrapolating from ordinary class inheritance cases.

## 23. Annotations on Constructors Are Not Inherited

Constructors are not overridden like instance methods. A constructor annotation on a superclass **does not appear** on a subclass constructor just because the subclass calls `super(...)`.

```java
class Parent {
    @AuditedConstructor
    Parent() {}
}

class Child extends Parent {
    Child() {
        super();
    }
}
```

This is an **illustrative code snippet**, assuming `AuditedConstructor` has an appropriate target. It does not mean `Child()` carries `Parent()`'s annotation.

An aspect selecting **constructor call/execution** must look at join-point kind, constructor declaration, and weaving scope; do not apply method overriding rules.

## 24. Annotations Can Be on Packages/Modules Rather Than Types/Members

Java permits annotations on package or module declarations via `@Target(PACKAGE)` or `@Target(MODULE)` and valid declaration syntax.

Annotating a package **does not automatically make every class in the package carry the annotation**. Similarly, module metadata does not automatically propagate into class/method annotations.

An AOP framework may build a custom policy like "every class in an annotated package is audited," yet that is a **custom configuration rule**, not Java `@Inherited`.

In AspectJ specifically, supported annotation pointcut kinds and limits with package annotations require checking **documentation for the version in use**; do not assume a designator inspecting method annotations automatically reads package metadata.

## 25. Type-Level Annotations and Complex Inheritance Structures

Consider:

```text
@Monitored
Base
  |
Middle
  |
Leaf
```

If `@Monitored` is an annotation type with `@Inherited` and is not shadowed by an eligible direct declaration, `Leaf.class.getAnnotation(Monitored.class)` can search up through superclasses per Java rules.

But if:

```text
@Monitored Interface A
          \
           Leaf implements A
```

then `Leaf` does not inherit the class-level annotation from the interface via `@Inherited`.

Distinguish between:

- **Superclass inheritance path:** where Java's `@Inherited` takes effect.
- **Interface implementation path:** outside that rule.
- **Containment/nesting:** inner classes do not auto-inherit annotations from enclosing classes.
- **Composition/delegation:** a field holding an annotated object does not give the enclosing class that annotation.
- **Subclass-specific declaration:** can shadow or replace values depending on annotation type.
- **Annotation meta-hierarchy:** there is no Java rule "automatically traverse every annotation placed on another annotation" into a compositional policy.

## 26. Meta-Annotations Do Not Mean Arbitrary Aliasing/Chaining

An annotation type can be annotated by another annotation:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.ANNOTATION_TYPE)
@interface Classified {}

@Classified
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Restricted {}
```

A class carrying `@Restricted` **is not automatically considered by `Class.getAnnotation(Classified.class)` to have `@Classified`**. Here `Classified` is declared on the **`Restricted` annotation type**, not directly on the class.

If you want a "composed annotation" to stand in for another marker in a pointcut/resolver, you need custom meta-annotation processing rules that traverse annotation types and specify how to resolve aliases/conflicts.

**Java does not automatically define alias semantics for meta-annotations.**

## 27. How to Design an Intentional Annotation Resolver

A system wanting to support metadata inheritance across interfaces/overrides can define a **contract**:

```text
ResolvePolicy(method, runtimeClass):
  1. Read annotation directly on most-specific method.
  2. If none, inspect matching overridden superclass declaration.
  3. If none, inspect matching interface declarations.
  4. If none, inspect class-level policy (direct/inherited).
  5. If none, return NO_POLICY.
```

This is **pseudocode for an application-designed resolver**, not default Java semantics or an AspectJ pointcut.

### 27.1. Checking "Matching Overridden Declaration" Is Not Simple Name Matching

The resolver needs to understand:

- Method overloads.
- Parameter erasure/bridges.
- Covariant returns.
- Visibility/override constraints.
- Static method hiding (not overriding).
- Private methods (do not override in the ordinary sense).
- Interface default methods.
- Classes/members outside weaving scope.
- Runtime dispatch rules and module access.

Merely "looking for a method with the same name on the superclass" easily attaches policies from unrelated methods.

### 27.2. A Clear Conflict Policy Is Needed

If the concrete method lacks an annotation while the superclass/interface has two different policies, specify:

- Does a direct class annotation take precedence?
- Should policy be inherited from an interface if an override is unannotated?
- Does interface A or B win?
- Should conflicting values be rejected?
- Is there a dedicated "opt-out" annotation, with what semantics?
- Should results be cached, and when invalidated?

A mandatory security or audit policy should never rely on unguaranteed reflection ordering.

## 28. Metadata Resolution Differs from Weaving Coverage

Even when the resolver returns "has `@Audited`":

```text
policy resolver says audited = true
```

it **does not guarantee advice actually runs** on every invocation.

Reasons:

- The class/call site has not been woven.
- The engine only intercepts specific interface proxy invocations.
- Callers hold a raw target and call it directly.
- Target self-invocation does not pass through a proxy delegation to another object.
- Higher-precedence advice short-circuits before inner advice runs.
- A runtime guard or dynamic condition does not match.
- Another build used stale metadata or a different class loader.
- `final`/`private`/`static`/constructor methods are not among the join-point kinds supported by the engine.
- Annotation retention is incompatible with the reading phase.

Therefore tests must separate:

1. **Metadata present?**
2. **Pointcut matched?**
3. **Actual interception fired?**
4. **Advice behavior satisfied contract?**

Do not collapse these into a single `isAnnotationPresent == true` unit test and declare the AOP system safe.

## 29. Practicing with AspectJ: Questions to Answer Before Writing a Pointcut

Before writing an annotation-based pointcut:

```java
execution(* *(..)) && @annotation(Audited)
```

ask:

1. Does the metadata reside on the implementation method or interface method?
2. Is the method overridden without an annotation?
3. Does the class-level annotation have `@Inherited`?
4. Is `execution` or `call` the desired boundary?
5. Which type/method is the subject in the engine's DSL?
6. Is there dynamic subtype context needing `@target`?
7. Is matching annotations on enclosing code (`@within`, `@withincode`) required?
8. Is `CLASS`/`RUNTIME` annotation retention compatible?
9. Does the annotation value need to be bound into advice?
10. Which modules/class loaders have been woven?
11. Are there self-invocations or raw-target bypasses?
12. Can advice be skipped by precedence/around short-circuiting?

### 29.1. A "Both Type and Method" Pointcut Pattern

You might want:

```text
advised operation = method explicitly @Audited
                    OR execution on a @Monitored target type
```

This is a **hypothetical business rule**, not always right. If implemented, note:

- `OR` can drastically broaden coverage.
- `@Monitored` inherited from a superclass says nothing about individual method annotations.
- A sensitive method excluded by an exclusion clause can still be re-selected by `OR` without grouping parentheses.
- A target type with a runtime annotation whose method runs in an out-of-scope library may not be woven.

Verify both **positive and negative matching** before enabling.

## 30. Recommended Test Suite

| Scenario | Java Annotation Result | Additional AOP Tests Needed |
| --- | --- | --- |
| Subclass extends annotated class with `@Inherited` | Class-level annotation can be present | Verify type-level pointcut and runtime target |
| Subclass implements annotated interface | Not auto-inherited across interface | Verify whether engine has interface traversal policy |
| Child overrides annotated parent method | Child override is not auto-annotated | Verify whether method-execution pointcut matches |
| Child inherits unoverridden method | `getMethod` may return annotated Parent `Method` | Verify execution/call subject |
| Interface method annotated, impl unannotated | Two `Method`s carry different metadata | Test proxy/interceptor selected method source |
| `CLASS`-retention-only annotation | Java runtime reflection cannot read it | Test compile/binary weaver support |
| `SOURCE`-retention-only annotation | Does not exist in class file | Test processor/compiler, not just runtime |
| Repeatable annotations | `getAnnotationsByType` can unwrap container | Test shadow vs merge with superclass |
| Generic bridge method | May carry different synthetic/bridge metadata | Test actual selected `Method` and bridge |
| Interface default method | Body may reside on interface | Test override and execution boundary |
| Parameter annotation | Not automatically a method annotation | Test designator/API for right metadata kind |
| Type-use annotation | Not automatically a class declaration annotation | Test `AnnotatedType`/DSL support |
| Raw target invocation | Can bypass proxy | Test that advice actually runs |
| Self-invocation | Depends on weaving/proxy model | Test nested method coverage |
| Multi-aspect overlap | Can receive multiple advices | Test precedence, event counts |
| Async method | Method return differs from task completion | Test completion boundary |

### 30.1. Positive Test

A method marked directly at the right declaration and inside weaving scope must receive advice.

### 30.2. Negative Test

An unannotated override **must not be treated as automatically having the method annotation** if the published policy selects direct declarations only.

### 30.3. Testing Custom Resolver Semantics

If policy intentionally fetches annotations from parents/interfaces, test that the resolver returns the right policy, and integration-test that **advice actually uses the resolved policy**.

### 30.4. Testing Class Annotations vs Method Annotations

Do not let a class-level `@Monitored` accidentally make a method-level `@Audited` test pass. Isolate each axis in separate test cases.

### 30.5. Testing Runtime Receiver vs Static Type

Use the same target object called through both a typed interface reference and a concrete class reference; verify that call/execution/interceptor semantics stay consistent with the contract rather than depending accidentally on the declared reference type.

## 31. Common Misunderstandings

**"`@Inherited` means annotations are copied down to every method of a subclass."** False. The rule applies only to annotations on class declarations in the superclass chain.

**"A class implements an annotated interface, so `Class.getAnnotation` returns that annotation."** False under Java `@Inherited`.

**"Overriding methods automatically inherit annotations from the parent method."** False.

**"For an unoverridden inherited method, the annotation was copied onto the child class."** False. Reflection may return the exact `Method` declared on the parent class.

**"Same execution body means the metadata source is always the same."** False. Interface `Method`, Parent `Method`, and Child `Method` are distinct declarations.

**"`getMethod` and `getDeclaredMethod` are equivalent."** False; one searches public inherited methods, the other searches declared methods.

**"`Method.getAnnotation` always finds annotations on overridden parent methods."** False under default Java reflection.

**"`@annotation`, `@within`, and `@target` select the same thing."** False. Subject/method, lexical type, and runtime target are different concepts.

**"Method call and method execution are the same join point."** False in models distinguishing the two.

**"Java annotations execute advice automatically."** False. Mechanisms are needed to read metadata and execute interception.

**"Just `RetentionPolicy.RUNTIME` guarantees the aspect runs."** False. Retention only makes metadata readable; it does not guarantee weaving/proxy coverage.

**"Meta-annotations automatically propagate across annotation types as aliases."** False, unless a resolver/tool has custom rules.

**"Constructor annotations inherit from parent constructors."** False.

**"An annotation on a parameter is an annotation on the method."** False.

**"No advice log means the method never ran."** False in cases of bypass, mismatch, or broken log sinks.

**"A passing reflection unit test proves production pointcuts pass."** False. Real join points and deployment must be checked.

## 32. Exercises with Solutions

### Exercise 1 — Class Inheritance

`@Monitored` is declared `@Inherited` on `Parent`. `Child extends Parent` without direct annotations. What is `Child.class.isAnnotationPresent(Monitored.class)`?

**Answer:** `true` under Java class-level inheritance, assuming annotation retention allows reflection and nothing shadows/alters the result.

### Exercise 2 — Interface Inheritance

`@Monitored interface Task` and `class TaskImpl implements Task`. What is `TaskImpl.class.getAnnotation(Monitored.class)`?

**Answer:** `null` under default Java annotation inheritance; implementing an interface does not carry that annotation down to the class.

### Exercise 3 — Overridden Method

`Parent.process` has `@Audited`; `Child.process` overrides without annotating. What is `Child.class.getDeclaredMethod("process").isAnnotationPresent(Audited.class)`?

**Answer:** `false`. An overriding method is a new declaration.

### Exercise 4 — Inherited Method

`Child` does not override `Parent.inherited`. What is `Child.class.getMethod("inherited").getDeclaringClass()`?

**Answer:** `Parent.class`, assuming it is a visible public inherited method and there is no corresponding declaration on `Child`.

### Exercise 5 — Reflection Dispatch

A `Method` object representing `Parent.process` is invoked on a `Child` instance that overrides it. Which body runs?

**Answer:** The `Child.process` override for ordinary virtual instance methods, even though the `Method` object points to `Parent`'s declaration. That does not alter the annotations returned from `Method`.

### Exercise 6 — Interface Method

An annotation is on `Task.apply` but not on `TaskImpl.apply`. If an interceptor inspects the `Method` from the interface, can its result differ from an interceptor inspecting the `Method` from the implementation?

**Answer:** Yes. The two declarations carry different metadata; a clear resolver contract is needed.

### Exercise 7 — Retention

`@Audited` omits `@Retention`. Is runtime reflection guaranteed to read that annotation?

**Answer:** No. Default retention is `CLASS`, so standard runtime annotation reflection does not see it.

### Exercise 8 — `@within`

Method `helper` is unannotated, yet sits inside an annotated class. Is `@within` the same as `@annotation` on `helper`?

**Answer:** No. One criterion is based on lexical type; the other is based on the subject's annotation.

### Exercise 9 — `@withincode`

A call to `helper` lies inside the body of annotated `process`. Can it match `@withincode(Audited)` even if `helper` is unannotated?

**Answer:** Potentially yes in AspectJ with appropriate join-point kind/syntax, because the condition inspects the method **containing the call site**, not the callee.

### Exercise 10 — Inheritance Policy Through an Interface

An application wants every implementation of an interface with annotated methods to be audited, even if implementation overrides lack annotations. Is using `@Inherited` alone enough?

**Answer:** No. You must select by interface contract or use a resolver traversing interface methods, and test the real interception boundary.

### Exercise 11 — Repeatable Annotation

A type has multiple annotations of the same repeatable type. Is `getAnnotation(A.class)` enough to retrieve all of them?

**Answer:** No. Use `getAnnotationsByType(A.class)` when needing to resolve repeatable annotations associated with the element.

### Exercise 12 — Proxy Bypass

Annotation lookup returns `true`, yet callers invoke the raw target outside the proxy. Is advice guaranteed to run?

**Answer:** No. Metadata and interception coverage are two separate steps.

## 33. Process for Designing a Verifiable Annotation-Based Aspect

1. **Finalize annotation meaning:** marking type, method, parameter, field, or type use?
2. **Finalize retention:** does the engine read metadata at compile time, load time, or runtime?
3. **Finalize selection:** select `call` or `execution` join-point kind or another kind?
4. **Finalize declaration precedence:** concrete override, parent method, interface, type-level metadata.
5. **Determine if `@Inherited` applies:** only for class-level annotations under Java defaults.
6. **Finalize subclass override handling:** direct annotation required or ancestor method search?
7. **Finalize interfaces:** inspect implementation contracts from interfaces?
8. **Define conflict policy:** what if multiple interfaces/annotations carry different values?
9. **Account for generics/bridge/default methods** if APIs use them.
10. **Account for repeatable and type-use annotations** if business policy uses them.
11. **Distinguish static call site from runtime receiver and executed body**.
12. **Verify weaving/proxy boundaries** on the exact modules/artifacts.
13. **Write positive/negative tests** for declaration/inheritance/override.
14. **Write tests that actual advice fires**, not just reflection.
15. **Write tests for multiple aspects matching simultaneously** to avoid double counting or unexpected precedence changes.
16. **Check logger/helper exclusions** if pointcuts are broad.
17. **Check error/cleanup/async** behavior per advice contract.
18. **Publish scope and limitations** in consumer documentation.

## 34. Retention Checklist

- [ ] Annotations are metadata; they do not execute on their own.
- [ ] `@Target` and `@Retention` answer two different questions.
- [ ] Default retention is `CLASS` if undeclared.
- [ ] `@Inherited` affects class-level annotations along the superclass chain.
- [ ] Interface annotations do not auto-propagate to implementing classes via `@Inherited`.
- [ ] Method annotations are not auto-inherited across overrides.
- [ ] Unoverridden inherited methods may still belong to the superclass declaration.
- [ ] `Method.getDeclaringClass` tells where a method was declared.
- [ ] `getMethod` differs from `getDeclaredMethod`.
- [ ] `getAnnotation` differs from `getDeclaredAnnotation`.
- [ ] Interface `Method` and implementation `Method` do not share identical metadata.
- [ ] Dynamic dispatch does not copy annotations across declarations.
- [ ] Call join points differ from execution join points when tools support both.
- [ ] `@annotation` differs from `@within`, `@target`, and `@withincode`.
- [ ] A type-level annotation does not automatically give every method a method annotation.
- [ ] Repeatable annotations have dedicated container and lookup rules.
- [ ] Annotations on parameters/type uses must be read with matching APIs/designators.
- [ ] Generic bridge/synthetic methods must be checked when resolvers use reflection.
- [ ] Tool-specific inheritance/alias configurations are not Java defaults.
- [ ] An eligible annotated element does not guarantee the class is woven.
- [ ] Tests exist for direct target/proxy/self-invocation if proxies are used.
- [ ] Tests exist for both metadata matching and actual advice behavior.
- [ ] Annotation-based matchers alone are not used as security boundaries when bypass paths exist.
- [ ] Every resolver/pointcut change is evaluated for backward compatibility.

## 35. Reference Materials

The following sources were used to separate **Java rules** from **rules of a specific AOP pointcut language**:

- [Java 17 JLS — Annotations](https://docs.oracle.com/javase/specs/jls/se17/html/jls-9.html): `@Inherited`, `@Retention`, `@Target`, `@Repeatable`, and annotation declaration sites.
- [Java 17 — `Inherited`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/annotation/Inherited.html): scope of class-level annotation inheritance.
- [Java 17 — `AnnotatedElement`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/AnnotatedElement.html): direct/indirect/present/associated annotations and lookup methods.
- [Java 17 — `Class`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Class.html): `getMethod`, `getDeclaredMethod`, and class annotation reflection.
- [Java 17 — `Method`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Method.html): declaring class, method reflection, and invocation.
- [Eclipse AspectJ — Annotations and Pointcuts](https://eclipse.dev/aspectj/doc/latest/adk15notebook/annotations.html): annotation inheritance, `@annotation`, `@within`, `@target`, `@withincode`, parameter annotations, and pointcut matching.
- [Eclipse AspectJ — Programming Guide](https://eclipse.dev/aspectj/doc/latest/progguide/progguide.html): differences between call and execution join points, signature patterns, pointcuts, and advice.

In real implementations, cross-check the **JDK, AOP compiler/weaver, class loaders, and deployment** in use; do not extrapolate one tool's semantics to all.

## 36. Conclusion

**Annotation inheritance** and **method inheritance/overriding** are distinct mechanisms in Java. `@Inherited` only resolves annotations on classes across a superclass hierarchy; it does not copy annotations onto overridden methods or from interfaces onto implementing classes.

For AOP, one more critical distinction is needed: **the metadata of the observed declaration does not necessarily belong to the final executing body**. Call-site static type, reflective `Method`, runtime receiver, and method execution subject can refer to different locations in the type system.

Therefore, designing an annotation-based aspect correctly does not stop at asking "where to place `@Audited`?" — it must explicitly state **which join-point kind the pointcut selects, which declaration metadata is read from, what custom inheritance rules apply, and whether runtime execution actually crosses the interception boundary**.

Writing tests for **class-level inheritance**, **non-inherited overrides**, **inherited methods**, **interface/implementation declarations**, **call/execution differences**, and **actual advice firing** is what turns a seemingly simple annotation rule into a trustworthy AOP contract.
