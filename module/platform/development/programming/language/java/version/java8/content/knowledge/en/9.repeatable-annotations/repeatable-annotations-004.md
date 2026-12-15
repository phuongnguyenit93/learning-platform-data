# getAnnotationsByType and getDeclaredAnnotationsByType in Java

## Learning objectives

Since Java 8, **repeatable annotations** allow attaching multiple annotations of **the same type** to a declaration or type-use location, instead of having to write multiple differently named annotations. When reading such annotations with reflection, two essential methods are:

- **AnnotatedElement.getAnnotationsByType(Class<T> annotationClass)**
- **AnnotatedElement.getDeclaredAnnotationsByType(Class<T> annotationClass)**

Both return an **array of annotations** of the same type and understand the **container annotation** mechanism of **@Repeatable**. The biggest difference lies in whether they consider annotations **inherited under @Inherited rules**.

This lesson helps you distinguish directly present annotations from annotations contained in a container; understand why **getAnnotation** can return null even when **getAnnotationsByType** finds multiple annotations; distinguish declared from inherited; understand why @Inherited applies only to **classes** rather than making method annotations automatically inherit on override; and apply these reflection APIs in systems that actually need to read metadata.

These APIs were introduced in Java 8 and remain relevant on modern Java versions. Complete examples use Java 8-compatible APIs, with compile commands and deterministic output; no obsolete or legacy knowledge is used.

## 1. Context: why can annotations repeat?

Suppose a method is marked with two independent labels:

~~~java
@Label("stable")
@Label("public")
void handle() {
}
~~~

This snippet is **illustrative code**, assuming **Label** is an annotation declared as repeatable. Standard Java syntax does not allow repeating the same annotation type at a single location unless that annotation type is configured to be repeatable.

With repeatable annotations, one location can carry multiple metadata elements of the same type. This is useful for scenarios like multiple labels, multiple selection rules, multiple independent configuration items, or multiple conditions attached to the same program element.

Basic definition:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@Repeatable(Labels.class)
@interface Label {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Labels {
    Label[] value();
}
~~~

These are **two complete annotation declarations** at an illustrative level; to create a standalone runnable program, place them inside a valid file or class. Key components to understand:

1. **@Repeatable(Labels.class)** on `Label` indicates the **container annotation type**.
2. Container **Labels** must have an element named **value()** returning **Label[]**.
3. The `Label` annotation and container must satisfy target, retention, and Java annotation-type constraints. The example above gives both target `METHOD` and retention `RUNTIME`.
4. **@Retention(RUNTIME)** is chosen so runtime reflection can see the metadata. If the goal is only source or class-file analysis, retention and reading tools must be designed accordingly.
5. Defining an annotation **does not automatically execute any business rule**. Reflection only reads metadata; metadata-consuming logic must be written separately.

In short, **Label** is the repeated annotation, while **Labels** is the container representing multiple `Label` instances at the same location.

## 2. What are the signatures of the two methods to learn?

**java.lang.reflect.AnnotatedElement** provides the generic methods:

~~~java
<T extends java.lang.annotation.Annotation>
T[] getAnnotationsByType(Class<T> annotationClass);

<T extends java.lang.annotation.Annotation>
T[] getDeclaredAnnotationsByType(Class<T> annotationClass);
~~~

These are **simplified signatures for learning**, not Java implementation code you need to create yourself. Both take a **Class<T>** representing the annotation type you want to find and return **T[]**.

Example:

~~~java
Label[] all = method.getAnnotationsByType(Label.class);
Label[] own = method.getDeclaredAnnotationsByType(Label.class);
~~~

This is an illustrative snippet, assuming **method** is a `java.lang.reflect.Method` and `Label` is defined. For a method annotated with two `Label` instances, both arrays normally contain the same two annotations in declared order.

**If no annotations are found**, the methods return an **empty array**, not null. Thus you can write:

~~~java
if (method.getDeclaredAnnotationsByType(Label.class).length == 0) {
    // No Label found directly declared or indirectly contained.
}
~~~

This snippet only illustrates the semantics. Do not write **if (annotations == null)** to check for no results: the contract of both APIs returns an empty array.

**Do not pass the annotation type name as a string**: the argument is a **Class object**, e.g., `Label.class`, not `"Label"`. The generic type ensures the result is typed as `Label[]` and reduces manual casting.

## 3. How do "directly present", "indirectly present", and "inherited" differ?

The Java reflection vocabulary for repeatable annotations has specific technical meanings:

**Directly present:** an annotation of type `T` is attached directly to the element and represented as annotation `T`. For example, a method with only **@Label("one")** typically has `Label` directly present.

**Indirectly present (via container):** annotation `T` resides inside the **value() array** of a container attached to the element—for instance, metadata representing two **@Label(...)** annotations as one **@Labels(...)** containing two `Label` instances. The *ByType* methods understand how to locate these child annotations.

**Inherited:** the annotation type is marked **@Inherited** and the element being inspected is a **class** satisfying Java inheritance rules. When `T` is not found directly or indirectly on the class under inspection, APIs without `Declared` can search the corresponding superclass.

Crucially, **indirectly present does not mean inherited**. A `Label` found inside a container directly on a method still belongs to that method; it is not an annotation taken from a parent class.

### Quick distinction table

| Where found | Example | getDeclaredAnnotationsByType | getAnnotationsByType |
| --- | --- | --- | --- |
| One direct T | One @Label on a method | Yes | Yes |
| Multiple T in container | Two @Label on a method | Yes, unwraps container | Yes, unwraps container |
| No T on element | Method with no Label | Empty array | Empty array, unless inheritance rules genuinely apply |
| T inherited from superclass | Subclass declares no T, T is @Inherited | Empty array | Can receive T from superclass |
| T only on interface | Class implements interface | No | Not received merely by implementing interface |
| T on overridden method | Subclass method declares no T | No | Does not automatically inherit parent method metadata |

**Remember one key idea:** methods with **Declared** do not automatically look up inherited annotations; methods without `Declared` can consider inheritance **when Java rules allow**, not in every situation.

## 4. How is the container actually involved?

To understand why there are two *ByType* APIs, consider:

~~~java
@Label("alpha")
@Label("beta")
void process() {
}
~~~

When compiled under the repeatable annotation mechanism, multiple uses of `Label` on the same element are typically represented through the **Labels container**. Conceptually imagine metadata equivalent to:

~~~java
@Labels({
    @Label("alpha"),
    @Label("beta")
})
void process() {
}
~~~

These are **two alternative ways of declaring**, not written simultaneously on the same method to express a simple repeated set. Querying by type **Label.class** with *ByType* can retrieve both elements `"alpha"` and `"beta"` without requiring the caller to know the container name.

As a result, annotation-reading code stays consistent:

~~~java
Label[] labels = method.getDeclaredAnnotationsByType(Label.class);
for (Label label : labels) {
    System.out.println(label.value());
}
~~~

Whether the source writes multiple `@Label` annotations or `@Labels` holding `Label` instances, code reading by `Label` type remains simple.

### Note: the container is real metadata

When multiple annotations are contained, reflection APIs **without the ByType suffix** can see the **Labels** container instead of individual `Label` instances. For example:

~~~java
Label single = method.getAnnotation(Label.class);
Labels container = method.getAnnotation(Labels.class);
~~~

For a method with **two repeated Labels**, **single** is typically null because there is no single directly present `Label` in the way that API looks for it; **container** may be present. Conversely, **getAnnotationsByType(Label.class)** returns both `Label` instances.

For a method with only **one @Label**, **getAnnotation(Label.class)** can return that annotation itself, while there is not necessarily a container. Do not use **getAnnotation(Label.class)** to read repeatable data and conclude "there are no labels" if it returns null.

**Practical rule:** when an annotation type is declared `@Repeatable` and you want all values of the same type, use **getAnnotationsByType** or **getDeclaredAnnotationsByType**, without depending on container storage form yourself.

## 5. Complete Java example: reading repeatable annotations on a method

Create the file **RepeatableMethodLookupDemo.java**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;
import java.util.Arrays;
import java.util.stream.Collectors;

public class RepeatableMethodLookupDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @Repeatable(Labels.class)
    @interface Label {
        String value();
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface Labels {
        Label[] value();
    }

    static class Service {
        @Label("api")
        @Label("stable")
        public void execute() {
        }

        @Label("single")
        public void onlyOne() {
        }

        public void plain() {
        }
    }

    static String values(Label[] labels) {
        return Arrays.stream(labels)
            .map(Label::value)
            .collect(Collectors.joining(", ", "[", "]"));
    }

    public static void main(String[] args) throws Exception {
        Method repeated =
            Service.class.getDeclaredMethod("execute");
        Method single =
            Service.class.getDeclaredMethod("onlyOne");
        Method plain =
            Service.class.getDeclaredMethod("plain");

        System.out.println("Repeated/all: " +
            values(repeated.getAnnotationsByType(Label.class)));

        System.out.println("Repeated/declared: " +
            values(repeated.getDeclaredAnnotationsByType(Label.class)));

        System.out.println("Repeated/direct Label: " +
            (repeated.getDeclaredAnnotation(Label.class) != null));

        System.out.println("Repeated/container: " +
            (repeated.getDeclaredAnnotation(Labels.class) != null));

        System.out.println("Single/all: " +
            values(single.getAnnotationsByType(Label.class)));

        System.out.println("Single/direct Label: " +
            (single.getDeclaredAnnotation(Label.class) != null));

        System.out.println("Plain/all: " +
            values(plain.getAnnotationsByType(Label.class)));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 RepeatableMethodLookupDemo.java
java RepeatableMethodLookupDemo
~~~

Output:

~~~text
Repeated/all: [api, stable]
Repeated/declared: [api, stable]
Repeated/direct Label: false
Repeated/container: true
Single/all: [single]
Single/direct Label: true
Plain/all: []
~~~

**Part-by-part analysis:**

1. **execute()** uses `Label` twice; reflection finds both annotations with both *ByType* methods. Methods do not have an annotation inheritance mechanism like class `@Inherited`, so all/declared results are identical in this situation.
2. **getDeclaredAnnotation(Label.class)** does not unwrap the container into two separate `Label` instances like the *ByType* methods do, so it sees no direct `Label` in the repeated case.
3. **getDeclaredAnnotation(Labels.class)** shows that the container of the two `Label` annotations is present.
4. **onlyOne()** has one `Label`, so both single-annotation lookup and *ByType* can see that `Label`.
5. **plain()** has no `Label`: *ByType* returns an empty array, displayed as **[]**.
6. The display order of the two `Label` instances matches the declaration order in the example. When relying on repeatable annotations as an ordered rule set, specify an ordering contract and avoid using unordered structures while assuming results match declaration order.

In real applications, sometimes you only need annotations declared directly on the method, so **getDeclaredAnnotationsByType** expresses intent very clearly. When writing generic tooling that works with both classes and other reflection elements, consider the inheritance semantics of the non-Declared version.

## 6. Comparing the four annotation-reading APIs

Besides the two main methods, `AnnotatedElement` also has similar APIs that **do not unwrap repeatable containers the same way**:

| API | Result | Automatically unwraps repeated T container? | Inheritance |
| --- | --- | --- | --- |
| **getAnnotation(T.class)** | One T or null | Does not read all T inside container | Follows semantics of inheritable annotations |
| **getDeclaredAnnotation(T.class)** | One T or null | Does not read all T inside container | Does not consider inherited |
| **getAnnotationsByType(T.class)** | T[] | Yes, includes direct/indirect | Can consider @Inherited on classes |
| **getDeclaredAnnotationsByType(T.class)** | T[] | Yes, includes direct/indirect | Does not consider inherited |
| **getAnnotations()** | Annotation[] | Returns annotations per visible representation; container may appear | May include inherited annotations |
| **getDeclaredAnnotations()** | Annotation[] | Returns annotations declared on element; container may appear | Does not consider inherited |

The table highlights the question **"Do you want a single annotation or all annotations of a repeatable type?"**. If you are writing an engine to read repeatable annotations, start with the two *ByType* methods instead of manually probing containers in **getAnnotations()**.

**Why not always use getAnnotationsByType?** Because a tool such as a code generator sometimes wants only annotations **declared directly on the current class**, without inheriting configuration from a superclass. In that case, **getDeclaredAnnotationsByType** has a more exact meaning and avoids picking up unintended metadata.

## 7. The biggest difference: @Inherited and subclasses

Suppose an annotation type is marked **@Inherited**:

~~~java
@java.lang.annotation.Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@Repeatable(Roles.class)
@interface Role {
    String value();
}
~~~

This is an illustrative definition snippet. `@Inherited` allows **class-level annotations** to pass from superclass to subclass per reflection rules when the subclass has no directly or indirectly present annotation of the same type.

Because `Role` is repeatable, the container must also satisfy `@Inherited` rules:

~~~java
@java.lang.annotation.Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Roles {
    Role[] value();
}
~~~

These two declarations are for illustration. Annotation type `Role` has **@Repeatable(Roles.class)**, and both `Role` and `Roles` carry **@Inherited** so that the inheritance relationship of the repeatable annotation is valid.

If we have:

~~~java
@Role("read")
@Role("write")
class Parent {
}

class Child extends Parent {
}
~~~

then:

~~~java
Role[] inherited = Child.class.getAnnotationsByType(Role.class);
Role[] declared = Child.class.getDeclaredAnnotationsByType(Role.class);
~~~

semantically yields:

- **inherited**: two `Role` instances from `Parent` are found per inheritance rules.
- **declared**: empty array, because `Child` itself did not declare `Role` directly or indirectly.

**Without Declared** does not mean "search both classes and all interfaces, superinterfaces, and overridden methods". Java's `@Inherited` rule primarily operates along the **superclass chain**, and only when the annotation type is designed to allow inheritance.

### What if the subclass has its own annotation?

If `Child` itself declares a `Role`, such as **@Role("admin")**, **getAnnotationsByType(Role.class)** takes `Child`'s `Role` instead of automatically merging all `Role` instances from `Parent` into one array.

This is a very easy point of confusion: **@Inherited does not by default merge annotation lists from parent and child**. When a subclass has direct/indirect `Role`, the subclass's configuration typically **shadows the Role group from the superclass** per lookup rules.

If business logic wants to **merge permissions from every class in an inheritance hierarchy**, you must build a custom class-tree traversal and data-merging policy rather than treating the result of `getAnnotationsByType` as a cumulative sum of all `Role` instances.

## 8. Complete Java example: inherited vs. declared

Create the file **InheritedRepeatableLookupDemo.java**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.Arrays;
import java.util.stream.Collectors;

public class InheritedRepeatableLookupDemo {

    @Inherited
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE)
    @Repeatable(Roles.class)
    @interface Role {
        String value();
    }

    @Inherited
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE)
    @interface Roles {
        Role[] value();
    }

    @Role("reader")
    @Role("writer")
    static class Parent {
    }

    static class Child extends Parent {
    }

    @Role("admin")
    static class OwnChild extends Parent {
    }

    @Role("interface")
    interface Contract {
    }

    static class ImplementsContract implements Contract {
    }

    static String values(Role[] roles) {
        return Arrays.stream(roles)
            .map(Role::value)
            .collect(Collectors.joining(", ", "[", "]"));
    }

    public static void main(String[] args) {
        System.out.println("Parent all: " +
            values(Parent.class.getAnnotationsByType(Role.class)));

        System.out.println("Child all: " +
            values(Child.class.getAnnotationsByType(Role.class)));

        System.out.println("Child declared: " +
            values(Child.class.getDeclaredAnnotationsByType(Role.class)));

        System.out.println("OwnChild all: " +
            values(OwnChild.class.getAnnotationsByType(Role.class)));

        System.out.println("OwnChild declared: " +
            values(OwnChild.class.getDeclaredAnnotationsByType(Role.class)));

        System.out.println("Implements interface: " +
            values(ImplementsContract.class
                .getAnnotationsByType(Role.class)));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 InheritedRepeatableLookupDemo.java
java InheritedRepeatableLookupDemo
~~~

Output:

~~~text
Parent all: [reader, writer]
Child all: [reader, writer]
Child declared: []
OwnChild all: [admin]
OwnChild declared: [admin]
Implements interface: []
~~~

Analysis:

- **Parent** has two `Role` instances contained via the repeatable mechanism, so `getAnnotationsByType` returns both.
- **Child** declares no `Role` and extends `Parent`; because `Role`/`Roles` have `@Inherited`, the non-Declared version sees the inherited `Role` instances.
- **Child.getDeclaredAnnotationsByType(Role.class)** returns an empty array because `Child` did not attach `Role` itself.
- **OwnChild** has `@Role("admin")` itself, so the *ByType* result on `OwnChild` is `[admin]`, not `[reader, writer, admin]`. Default inheritance is not a merge.
- **ImplementsContract** implements an interface marked with `Role`, yet `@Inherited` **does not transmit annotations from an interface to an implementing class** under class inheritance rules. Hence the result is `[]`.

**Practical conclusion:** for systems needing to read type metadata, first decide whether you want **configuration directly on the current class** or **configuration potentially inherited from a superclass**. If you need to aggregate interfaces or arbitrary ancestors, define a custom traversal algorithm and state precedence rules clearly.

## 9. @Inherited does not act as method annotation inheritance

A common misconception is: placing **@Inherited** on an annotation type causes that annotation to transfer automatically from a parent class's overridden method to the corresponding method in a child class.

This is **false**. `@Inherited` has superclass inheritance semantics for **class declarations**. An overriding method is a different declared element; there is no default Java reflection mechanism that automatically transfers a parent method's annotation to a child method merely because their names/signatures match.

Example:

~~~java
class Parent {
    @Audit("parent")
    public void run() {
    }
}

class Child extends Parent {
    @Override
    public void run() {
    }
}
~~~

This is an illustrative snippet requiring an `Audit` annotation declaration. If you retrieve the `Method` declared in `Child` and call **getAnnotationsByType(Audit.class)**, it does not automatically read `@Audit` from `Parent`'s `Method`.

If you want a "method override inherits annotation from parent method" policy for your framework, you must **walk the method hierarchy yourself**, handling bridge methods, signatures, interface methods, and overloads carefully. Some frameworks have custom rules; do not confuse framework rules with default `java.lang.reflect` behavior.

### Distinguishing getMethod vs. getDeclaredMethod

- **Class.getDeclaredMethod(name, ...)** finds a method **declared directly on the class**, not inherited methods.
- **Class.getMethod(name, ...)** finds a matching public method, including inherited public methods per reflection rules.

Thus, if `Child` **does not override** the method and you call **Child.class.getMethod("run")**, the `Method` object may represent the method declared on `Parent`. When reading annotations on that `Method`, you see the `Parent` method's own annotations; this **does not prove method annotations are automatically inherited**.

To test cleanly, use a `Child` **that truly overrides** and **Child.class.getDeclaredMethod(...)** to be certain you are reading `Child`'s method.

## 10. Complete Java example: overriding does not carry over method annotations

Create the file **MethodOverrideAnnotationDemo.java**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;
import java.util.Arrays;
import java.util.stream.Collectors;

public class MethodOverrideAnnotationDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @Repeatable(Audits.class)
    @interface Audit {
        String value();
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface Audits {
        Audit[] value();
    }

    static class Parent {
        @Audit("checked")
        @Audit("logged")
        public void run() {
        }
    }

    static class Child extends Parent {
        @Override
        public void run() {
        }
    }

    static String values(Audit[] audits) {
        return Arrays.stream(audits)
            .map(Audit::value)
            .collect(Collectors.joining(", ", "[", "]"));
    }

    public static void main(String[] args) throws Exception {
        Method parent =
            Parent.class.getDeclaredMethod("run");
        Method child =
            Child.class.getDeclaredMethod("run");

        System.out.println("Parent declared: " +
            values(parent.getDeclaredAnnotationsByType(Audit.class)));

        System.out.println("Parent all: " +
            values(parent.getAnnotationsByType(Audit.class)));

        System.out.println("Child declared: " +
            values(child.getDeclaredAnnotationsByType(Audit.class)));

        System.out.println("Child all: " +
            values(child.getAnnotationsByType(Audit.class)));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 MethodOverrideAnnotationDemo.java
java MethodOverrideAnnotationDemo
~~~

Output:

~~~text
Parent declared: [checked, logged]
Parent all: [checked, logged]
Child declared: []
Child all: []
~~~

**Explanation:** `Parent.run` has two `Audit` annotations. `Child.run` is a redeclared method with **no `Audit`**, so both *ByType* calls on `Child`'s `Method` return empty arrays. There is no automatic annotation inheritance on methods in standard Java reflection.

The example uses public methods with the same name and parameter list; no instance creation or `run()` invocation is needed to read annotation metadata.

## 11. @Inherited and repeatable containers: both sides must be right

A repeatable annotation can have an inheritance relationship, but **@Inherited must be declared consistently** with the corresponding container according to Java rules.

Correct pattern for class annotations:

~~~java
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@Repeatable(Policies.class)
@interface Policy {
    String value();
}

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Policies {
    Policy[] value();
}
~~~

This is an illustrative snippet requiring imports for the annotation types and placement in a valid annotation type declaration context.

If you add `@Inherited` to the repeated annotation without designing the container properly, the compiler may report an error on the annotation type declaration. Do not fix it by removing retention or using raw reflection; ensure **@Repeatable**, container, target, and retention configurations are compatible.

### @Inherited only has meaning on certain elements

Per `@Inherited` semantics, superclass annotation lookup **relates to classes**, and does not automatically propagate across implemented interfaces or overridden methods. Even if you write an annotation type with target `METHOD` and mark it `@Inherited`, that does not make method annotations automatically pass to overriding methods.

**Why understand this?** Many frameworks use annotations on methods/controllers/services. They may provide custom metadata inheritance mechanisms; when code directly calls **Method.getAnnotationsByType(...)**, rely on the Java reflection contract rather than experience from another framework.

## 12. Annotation retention and target still decide which metadata is readable

For the two *ByType* methods to work in runtime reflection, the annotation must be retained with **RetentionPolicy.RUNTIME**. If you use:

~~~java
@Retention(RetentionPolicy.SOURCE)
@Target(ElementType.METHOD)
@Repeatable(Hints.class)
@interface Hint {
    String value();
}
~~~

then that information is not kept as a normal runtime annotation to be looked up via reflection. This is an illustrative snippet; container `Hints` must also be defined with compatible constraints.

Three retention levels:

| Retention | Typical scenario | Readable directly at runtime via *ByType*? |
| --- | --- | --- |
| **SOURCE** | Information used during source processing | No |
| **CLASS** | Metadata retained in class file for bytecode analysis tools | No, via standard runtime reflection |
| **RUNTIME** | Metadata needed via reflection at runtime | Yes, if placed at the right location and using the right API |

**@Target** determines where an annotation may be attached. For instance, **ElementType.METHOD** is for method declarations, **ElementType.TYPE** is for class/interface/annotation type declarations, and **ElementType.TYPE_USE** is for type-use locations. Using an invalid target causes a compile-time syntax/contract error, not a bug in the *ByType* methods.

### Type-use repeatable annotations and AnnotatedType

If a repeatable annotation is placed on a generic type such as **List<@Tag("a") @Tag("b") String>**, the metadata on the **type argument** does not sit directly on the `Class` or `Field` declaration. To read it properly, you may need:

- **Field.getAnnotatedType()** to get the annotated type.
- **AnnotatedParameterizedType.getAnnotatedActualTypeArguments()** to locate the type element inside the generic.
- **AnnotatedType.getAnnotationsByType(Tag.class)** or its `Declared` counterpart as needed, with runtime retention and appropriate target.

These are APIs still applicable in modern Java. Note that **Field.getAnnotationsByType(Tag.class)** reads annotations on the `Field` element per `Field` rules, without automatically descending into every generic type argument.

**This lesson focuses on the two *ByType* methods**; traversing type-use metadata is an extension to help you pick the right `AnnotatedElement` when needed.

## 13. Reading annotations from a class differs from reading from a method

The difference lies in the **queried object**:

~~~java
Role[] roles =
    SomeClass.class.getAnnotationsByType(Role.class);

Method method = SomeClass.class.getDeclaredMethod("execute");

Label[] labels =
    method.getDeclaredAnnotationsByType(Label.class);
~~~

This is an illustrative snippet requiring `SomeClass`, `Role`, and `Label` declarations. Both **Class** and **Method** implement the `AnnotatedElement` interface, but annotation inheritance is not an identical feature across every kind of element.

**Class:** when the annotation type has `@Inherited` and the current class lacks direct/indirect annotations, `getAnnotationsByType` can look up to the superclass per contract.

**Method:** `getAnnotationsByType` finds annotations associated with that `Method` itself; it does not automatically trace back to a superclass's overridden method of the same signature.

**Field:** there is no field annotation inheritance rule analogous to class annotations. A field declared in a parent class remains its own `Field`; a field declared in a subclass is a different element even if the name matches.

**Constructor:** constructors are not inherited like instance methods, so looking up a constructor's annotation from a parent class for a child constructor under `@Inherited` makes no sense.

**Package/module/type-use:** you must examine the specific element kind and corresponding reflection APIs. Do not apply a single inheritance rule across all `AnnotatedElement` implementations.

## 14. When should you choose which method?

Choose based on the **metadata policy** your application needs.

| Need | Typically appropriate choice |
| --- | --- |
| Read all directly or indirectly contained repeatable annotations on a method | **method.getDeclaredAnnotationsByType(T.class)** |
| Read repeatable annotations on a class and **allow @Inherited** to apply | **clazz.getAnnotationsByType(T.class)** |
| Read repeatable annotations **belonging only to the current class** | **clazz.getDeclaredAnnotationsByType(T.class)** |
| Build a processing command from an annotation list potentially inherited from a superclass per contract | **getAnnotationsByType** combined with @Inherited checks and proper policy |
| Read annotations on an annotated type argument | Obtain the appropriate **AnnotatedType** and call *ByType* on it |
| Want to **merge** annotations from multiple superclasses/interfaces under custom rules | Traverse the hierarchy yourself and merge; do not just call *ByType* once |
| Only need to know if a non-repeatable annotation is directly present | **getDeclaredAnnotation(T.class)** may suffice |
| Read repeatable annotations in an engine/framework | Prefer **ByType**, check retention/target and inheritance policy |

**Note on classes with their own annotations:** when a subclass has direct or indirect `T`, *ByType* does not automatically add `T` instances from the superclass into one list. If a project wants to "aggregate roles from parent and child", that is a **different business policy** and must be implemented explicitly.

## 15. Do not confuse annotation types with metadata element names

Several names look similar but are not synonymous:

- **getAnnotationsByType(T.class)**: finds multiple `T` annotations, including `T` contained in a repeatable container; may consider class inheritance.
- **getDeclaredAnnotationsByType(T.class)**: similar, but searches only on the current element.
- **getAnnotation(Container.class)**: looks up the **container annotation type**, not the same call as looking up `T`.
- **getDeclaredAnnotations()**: returns directly declared annotations per representation; does not flatten all repeatable annotations like *ByType*.
- **getParameterAnnotations()**: API on `Executable`/`Method` for parameter declaration annotations, not a general way to fetch all type-use annotations.
- **getAnnotatedParameterTypes()**: type information of parameters, suitable when annotations sit on type uses.

A good design rule is to **choose annotation type T according to business meaning**, then call *ByType* with `T.class` instead of forcing callers to know the container name.

For example, if your API has repeatable **@Route** and container **@Routes**, a consumer wanting to find routes should call **getDeclaredAnnotationsByType(Route.class)**. That makes code less dependent on how the compiler represents the container.

## 16. A repeatable annotation can serve many purposes, but does not run itself

Even if a method has:

~~~java
@Policy("audit")
@Policy("rate-limit")
void handle() {
}
~~~

this is still only **metadata** without code or a framework using it. **getAnnotationsByType(Policy.class)** can help retrieve both `Policy` instances, but **does not automatically make the system write audit logs or enforce rate limits**.

A framework wanting to enforce policies must:

1. Read annotations at the right location.
2. Map annotation values into processing logic.
3. Define how multiple annotations combine and their order of application.
4. Have an execution path that **reliably triggers** that logic.
5. Define error reporting and test cases with zero, one, and multiple annotations.
6. Specify exact inheritance: superclass fallback, multi-level merge, or no inheritance.

**Finding an annotation does not mean the policy is enforced.** Reflection methods merely return data for the caller to make decisions.

## 17. Common mistakes

| Mistake or assumption | Problem | How to fix |
| --- | --- | --- |
| Calling **getAnnotation(T.class)** and seeing null when T is attached twice | Repeatable annotations may be stored via container | Use **getAnnotationsByType(T.class)** |
| Thinking **getAnnotationsByType** only finds annotations written directly on the element | It can unwrap containers and consider inheritance | Understand direct/indirect/inherited semantics properly |
| Thinking **getDeclaredAnnotationsByType** does not unwrap repeatable containers | `Declared` only governs inheritance, not container unwrapping | Use `declared` to get all `T` belonging to the current element |
| Thinking both APIs return null when nothing is found | Contract returns an empty `T[]` array | Check length or stream |
| Thinking @Inherited automatically merges parent/child annotations | A subclass with its own `T` typically shadows `T` from parent | Design custom merge if business requires it |
| Thinking @Inherited passes annotations from interface to implementing class | `@Inherited` inheritance relies on superclass chain | Traverse interfaces separately if needed |
| Thinking method override automatically inherits annotations | Child method is a separate element | Walk method hierarchy yourself or use a framework with clear rules |
| Confusing **Child.class.getMethod** with **getDeclaredMethod** | `getMethod` can retrieve an inherited public method | Check **Method.getDeclaringClass()** |
| Adding @Inherited only to repeatable T while omitting container | May violate annotation consistency rules | Declare both `T` and container validly |
| Forgetting RUNTIME retention when using reflection | Annotations do not appear via standard runtime APIs | Choose compatible retention when designing |
| Putting annotation on type argument yet reading Field declaration | Querying the wrong `AnnotatedElement` | Use `getAnnotatedType` and the right `AnnotatedType` |
| Thinking **getAnnotations()** always returns each repeated T | May see container instead of individual `T` instances | Use *ByType* when individual `T` instances are needed |
| Thinking @Repeatable automatically runs validation | Annotations are only metadata | Write/trigger processing logic |
| Merging annotations from multiple sources without defining order | Easy to get surprising policy behavior | Explicitly design precedence/merge |
| Using raw annotation type Class | Loses partial generic type checking | Pass typed `T.class` |

### Compilation errors on container definitions

Sometimes the compiler reports an error right at **@Repeatable(Container.class)** rather than at the annotation usage site. Check:

- Does the container have **value()** with exact return type **T[]**?
- Is the container's retention compatible with type `T`?
- Is the container's target valid relative to `T`'s target?
- If `T` has `@Inherited`, has the container declared `@Inherited` as required?
- If there are other annotation-type constraints, such as documented/inherited semantics, are they configured consistently?

Do not fix errors by abandoning annotation type safety or switching to String name handling unless there is a clear reason.

## 18. Special cases: single annotation or manually declared container

An annotation type with **@Repeatable(Container.class)** does not mean a container always appears. With a single use:

~~~java
@Label("only")
void one() {
}
~~~

`Label` can be represented as a single directly present annotation. With two uses:

~~~java
@Label("first")
@Label("second")
void two() {
}
~~~

a container can appear to hold the `Label` instances.

You can also use the container directly:

~~~java
@Labels({
    @Label("first"),
    @Label("second")
})
void two() {
}
~~~

These are **alternative illustrative declarations**; do not simultaneously declare multiple methods with the same signature on the same class.

Both ways of writing two `Label` annotations are returned by **getDeclaredAnnotationsByType(Label.class)** as a `Label[]` array if retention and target match.

Yet a program wanting to inspect the **container object** can still query **getDeclaredAnnotation(Labels.class)**. That shows different abstraction levels: **by content T** vs. **by container C**.

In most business code, developers care about `Label` values rather than which representation the compiler chose. Therefore, *ByType* is the safer choice when working with repeatable annotations.

## 19. Details on ordering and immutability

The array returned by the two *ByType* methods describes matching annotations at the time of invocation. In the example programs, values are printed in source appearance order. If annotations are used like an ordered pipeline, confirm the ordering and declaration contract, especially when the application merges from multiple levels itself.

**Annotation interface instances** provided by reflection have methods for retrieving member values, e.g., **label.value()**. An annotation is not an ordinary mutable configuration object whose value you change directly via a setter. If dynamic configuration is needed, convert metadata into an application-specific data structure.

Returned arrays are query results; do not mutate the array expecting it to alter annotations stored in the class file or affect subsequent reflection calls. Modifying data returned from one call does not alter compiled metadata.

If an annotation has an **array** member, e.g., **String[] paths()**, rules about annotation values and returned arrays should also be understood according to the `java.lang.annotation` contract, rather than treating an annotation as a POJO with setters.

## 20. Designing reflection APIs that use these two methods

A configuration-reading API may need to choose one of three policies:

**Policy A — read locally only:** read declared annotations directly on the class or method under inspection. Useful when child configurations must be declared independently and not automatically inherited.

~~~java
Role[] roles =
    clazz.getDeclaredAnnotationsByType(Role.class);
~~~

**Policy B — superclass fallback:** when the annotation type has `@Inherited` and the subclass does not declare `Role`, allow retrieving `Role` from the superclass.

~~~java
Role[] roles =
    clazz.getAnnotationsByType(Role.class);
~~~

**Policy C — custom hierarchy merge:** walk the class/interface hierarchy yourself, read declared annotations at each site, then combine according to an explicit rule. For example, an authorization system may want union; a configuration system may want override; a routing system may forbid duplicate keys.

These are **three distinct policies**, not three names for the same behavior. Choosing the wrong one causes subclasses to receive missing configuration or too much unintended configuration.

### Notes on public APIs

If you publish a repeatable annotation type, changing the container, target, retention, or `@Inherited` can affect consumer code and how reflection observes metadata. Do not alter these attributes arbitrarily once client code depends on lookup behavior.

Write tests for:

- One annotation.
- Multiple annotations.
- No annotations.
- Explicitly declared container.
- Subclass without its own annotation.
- Subclass with its own annotation.
- Annotated interface.
- Overriding method with/without annotation.
- Type-use annotations if your API supports that location.

These tests protect the reflection contract better than checking only one "two annotations" case and assuming all cases behave alike.

## 21. Exercises with answers

### Exercise 1 — Choose an API to retrieve all labels

A method has **@Label("a") @Label("b")**. How do you get both `"a"` and `"b"` without reading the container manually?

**Answer:** **method.getDeclaredAnnotationsByType(Label.class)** or **method.getAnnotationsByType(Label.class)**. For the method in the example, with no annotation inheritance mechanism, both results contain the two `Label` instances. Choose `declared` to emphasize annotations belonging to the current method.

### Exercise 2 — Why does getAnnotation return null?

A method has two repeatable `Label` annotations and **getAnnotation(Label.class)** returns null. Does that mean the method has no `Label`?

**Answer:** no. The two `Label` annotations can be contained in a container. Use **getAnnotationsByType(Label.class)** to retrieve all of them.

### Exercise 3 — Querying a subclass

`Role` is `@Inherited`, `Parent` has two `Role` annotations, and `Child extends Parent` without declaring `Role`. Predict:

~~~java
Child.class.getAnnotationsByType(Role.class)
Child.class.getDeclaredAnnotationsByType(Role.class)
~~~

**Answer:** the first method can return the two inherited `Role` instances per Java rules; the second returns an empty array because `Child` neither directly nor indirectly declares any.

### Exercise 4 — Subclass adds a Role

If `Child` itself declares **@Role("admin")**, will `getAnnotationsByType(Role.class)` automatically return `"reader"`, `"writer"`, `"admin"`?

**Answer:** no. Superclass annotations are not automatically merged with direct/indirect `Role` on the subclass. In the example, the result on `Child` is `[admin]`.

### Exercise 5 — Interface

An interface has `@Role("contract")`, and class `Impl` implements that interface. Does `@Inherited` make `Impl.getAnnotationsByType(Role.class)` find that `Role`?

**Answer:** no, under class `@Inherited` rules. To include interfaces, the application must define its own traversal and metadata processing.

### Exercise 6 — Method override

`Parent.run` has `@Audit("logged")`; `Child` overrides `run` without `Audit`. Does calling **Child.class.getDeclaredMethod("run").getAnnotationsByType(Audit.class)** retrieve `logged`?

**Answer:** no. Annotations on methods are not automatically inherited via override. That differs from **Class.getAnnotationsByType** for class-level `@Inherited`.

### Exercise 7 — getMethod vs. getDeclaredMethod

`Child` does not override `Parent.run` and you call **Child.class.getMethod("run")**. If the returned `Method` has `Parent`'s annotation, does that prove method annotations are inherited?

**Answer:** no. The `Method` may actually represent `Parent`'s method found through `getMethod`. Check **method.getDeclaringClass()** to see where it is declared.

### Exercise 8 — No annotations

When no `Role` is found, do *ByType* methods return null or an empty array?

**Answer:** an **empty array**. Check **roles.length == 0**.

### Exercise 9 — Container retention

Why must you consider retention on both the repeatable annotation and the container when using runtime reflection?

**Answer:** because storing metadata and representing multiple annotations depend on both types. Annotation and container design must obey appropriate retention, target, and inheritance constraints.

### Exercise 10 — Business rule

A service has three `@Policy` annotations, and reflection reads all of them. Does the system automatically enforce all three policies?

**Answer:** no. Reflection only returns metadata. Code/frameworks must actively process policies, determine ordering, handle errors, and provide invocation paths.

## 22. Checklist when working with repeatable annotations in projects

**Before reading via reflection:**

- Verify the annotation type has **@Repeatable(Container.class)** and the container declares a valid **T[] value()**.
- Check that retention is `RUNTIME` if runtime reflection is needed.
- Determine whether the annotation is on a class, method, field, or type use.
- Decide whether inheritance via `@Inherited` on superclasses is desired.
- Define how the zero-annotation empty-array case will be handled.

**When implementing logic:**

- Choose *ByType* to retrieve all `T`.
- Use `declared` when you only want metadata declared on the element.
- Do not expect method annotations to propagate automatically across overrides.
- Do not expect annotations on interfaces to automatically appear on implementing classes.
- Do not expect class-level `@Inherited` to automatically merge lists from superclasses.
- If merging is needed, write custom traversal/precedence algorithms and test them.
- Do not treat annotations as automatic runtime validators.

**When testing and maintaining:**

- Test the difference between one `T`, multiple `T`, and an explicit container.
- Test superclass fallback and subclass override.
- Test interfaces, method overrides, and unannotated elements.
- Verify the compiler reports errors on repeatable annotation definitions with invalid target/retention/inheritance.
- Document metadata policies clearly in API docs; do not leave users guessing from the name `getAnnotationsByType`.

## Summary

**getAnnotationsByType(T.class)** and **getDeclaredAnnotationsByType(T.class)** both read multiple annotations of the same type, understand **@Repeatable**, and unwrap annotations indirectly contained in a container. Both return **T[]**, or an empty array if nothing is found.

The main difference is **inheritance**: the non-Declared version can read **@Inherited** annotations from a **class**'s superclass when the class itself has no direct/indirect `T` annotation; the Declared version reads only annotations on the current element. Both APIs **do not automatically merge** multiple configuration levels, **do not automatically inherit annotations from interfaces**, and **do not make method annotations inherit on override**.

When using reflection, clearly identify **element kind**, **retention**, **container**, **inheritance policy**, and **metadata consumption mechanism**. Choosing the right method helps you read repeatable annotations consistently, design testable APIs, and avoid hard-to-find bugs in multi-level annotation systems.
