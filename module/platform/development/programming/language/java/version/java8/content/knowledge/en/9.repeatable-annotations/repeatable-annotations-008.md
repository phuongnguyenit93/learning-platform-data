# Testing Zero, One, or Multiple Repeatable Annotations in Java

**Repeatable annotations** are a Java 8 feature allowing a single element to carry multiple annotations of the same type. For metadata such as multiple roles, multiple rules, or multiple configurations applied to a class or method, repeatable annotations avoid forcing every usage site to declare an annotation array manually.

When testing, you must distinguish three basic states: **zero annotations**, **one annotation**, and **multiple annotations**. However, there are also easily overlooked cases: explicitly written container annotations, empty containers, annotations inherited from superclasses, and overriding methods that do not inherit annotations the way classes do.

This lesson focuses on **writing and verifying tests** for those cases. The mechanisms covered here still apply in modern Java; the standalone program uses **JDK 17+** and is verified by actual compilation and execution.

## 1. Why is testing only one annotation not enough?

Suppose a program attaches metadata to classes:

~~~java
class NoRole {}

@Role("reader")
class OneRole {}

@Role("reader")
@Role("writer")
class TwoRoles {}
~~~

This is **non-standalone illustrative code**: `@Role`, `@Roles`, and meta-annotations must be defined as in Section 2.

Code that reads metadata via:

~~~java
Role role = SomeClass.class.getAnnotation(Role.class);
~~~

can work when a class has **one** `@Role`, yet fails to return complete information when a class has **two** `@Role` annotations: the compiler can store those two annotations inside the **`@Roles` container**. `getAnnotation(Role.class)` does not unwrap the container automatically, so it usually returns `null` in the multi-annotation case.

If code is tested only with `@Role("reader")`, this bug will slip past the test suite. With repeatable annotations, you must test **0, 1, and many**, then verify **the count, values, and reflection APIs used**.

## 2. Defining a valid repeatable annotation and container

~~~java
import java.lang.annotation.*;

@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
@Repeatable(Roles.class)
@Inherited
@interface Role {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
@Inherited
@interface Roles {
    Role[] value();
}
~~~

These are two **illustrative type declarations**. In the runnable program in Section 9, they are declared nested inside a class so everything runs cleanly in a single file.

| Element | Role |
| --- | --- |
| `@Repeatable(Roles.class)` | Declares `Role` as repeatable with `Roles` as container |
| `@interface Roles` | Declares the annotation used to contain `Role` instances |
| `Role[] value()` | Mandatory method whose return type is the exact array of the repeatable annotation |
| `@Retention(RUNTIME)` | Retains metadata for runtime reflection |
| `@Target(TYPE, METHOD)` | Allows attaching to type declarations and method declarations |
| `@Inherited` | Allows annotation inheritance along **superclass** relationships on class queries |

**`@Repeatable` does not allow arbitrary containers.** JLS `9.6.3` requires the container to have `value()` returning exact `Role[]`; every other element of the container must have a default value; retention and target must be compatible; if the repeatable annotation has `@Inherited`, the container must also have `@Inherited`.

In this example set, `Role` and `Roles` share `@Target({TYPE,METHOD})`, `@Retention(RUNTIME)`, and `@Inherited`, so the repeatable/containing relationship is valid and easy to follow.

### Why is `RUNTIME` needed?

When only `@Retention(SOURCE)` is set, the annotation is absent for runtime reflection; with `CLASS`, it resides in the class file but is not reflected by ordinary runtime reflection APIs. Therefore, a test calling `Class.getAnnotationsByType(...)` must use metadata compatible with `RetentionPolicy.RUNTIME`. If the goal is testing a compile-time annotation processor, choose retention matching that goal; do not conclude "there is no annotation" merely from using the wrong phase.

## 3. Choosing the right reflection API

`java.lang.reflect.AnnotatedElement` provides methods introduced in Java 8 with distinct semantics:

| API | Returns | Key point |
| --- | --- | --- |
| `getAnnotation(Role.class)` | One `Role` or `null` | Does not unwrap containers with multiple `Role` instances; may consider `@Inherited` on classes |
| `getDeclaredAnnotation(Role.class)` | One `Role` or `null` | Inspects only direct annotations on the element |
| `getAnnotationsByType(Role.class)` | `Role[]` | Unwraps containers and supports **associated** annotations; may consider class inheritance |
| `getDeclaredAnnotationsByType(Role.class)` | `Role[]` | Unwraps containers but ignores inherited annotations |
| `getAnnotation(Roles.class)` | One container or `null` | Can find the container per present/inherited rules |
| `getDeclaredAnnotation(Roles.class)` | One container or `null` | Only a container declared directly on the element |

**When all repeatable annotations are needed**, prefer `getAnnotationsByType(Role.class)` or `getDeclaredAnnotationsByType(Role.class)`. Pick the **Declared** variant if the API handles only metadata on the current declaration; pick the non-Declared variant if the contract genuinely intends `@Inherited` inheritance.

When no matching annotation exists, `getAnnotationsByType` returns a **zero-length array**, never `null`. Thus write:

~~~java
Role[] roles = SomeClass.class.getAnnotationsByType(Role.class);
if (roles.length == 0) {
    // No Role associated with this class.
}
~~~

This snippet is **illustrative**, using the declared class and annotation; its purpose is demonstrating emptiness checks, not a standalone application.

## 4. Zero-annotation state

~~~java
static class NoRole {}
~~~

Testing:

~~~java
Role[] roles = NoRole.class.getAnnotationsByType(Role.class);
if (roles.length != 0) {
    throw new AssertionError("Expected zero Role annotations");
}
~~~

When neither the annotation nor container is present:
- `getAnnotationsByType(Role.class).length == 0`.
- `getDeclaredAnnotationsByType(Role.class).length == 0`.
- `getAnnotation(Role.class) == null`.
- `getAnnotation(Roles.class) == null`.

Checking only `roles != null` is **insufficient**, because the method returns a valid array even when empty. Do not access `roles[0]` before checking `length`, or you will hit `ArrayIndexOutOfBoundsException`.

### Another zero case: container present with an empty array

~~~java
@Roles({})
static class EmptyContainer {}
~~~

`EmptyContainer.class.getAnnotationsByType(Role.class).length` is still 0, yet `getAnnotation(Roles.class)` returns a non-`null` container. If the system only processes the role list, `NoRole` and `EmptyContainer` can both mean **no roles**. If you need to distinguish **unconfigured** from **explicitly configured empty list**, also assert container presence.

This is a more valuable edge case than checking only `count == 0`.

## 5. One-annotation state

~~~java
@Role("reader")
static class OneRole {}
~~~

Verify both count and content:

~~~java
Role[] roles = OneRole.class.getAnnotationsByType(Role.class);
if (roles.length != 1 || !"reader".equals(roles[0].value())) {
    throw new AssertionError("Expected exactly reader");
}
~~~

With one directly declared `@Role`, `getAnnotation(Role.class)` typically returns the annotation itself and `getDeclaredAnnotation(Role.class)` finds it too. No container is needed to represent a single annotation in this source example.

**Assert exact `length == 1`, not merely `length > 0`.** If someone accidentally adds `@Role("admin")`, a `length > 0` test still passes even though the business contract may be violated.

If tests need values beyond `value()`, such as `scope()` or `priority()`, assert each meaningful element as well. Annotations of other types must not be counted into `Role` counts.

## 6. Multiple-annotation state

~~~java
@Role("reader")
@Role("writer")
static class TwoRoles {}
~~~

Testing:

~~~java
Role[] roles = TwoRoles.class.getAnnotationsByType(Role.class);
if (roles.length != 2) {
    throw new AssertionError("Expected two roles");
}
if (!"reader".equals(roles[0].value())
        || !"writer".equals(roles[1].value())) {
    throw new AssertionError("Wrong role sequence");
}
~~~

In the example:

- `getAnnotationsByType(Role.class)` returns a two-element array.
- `getDeclaredAnnotationsByType(Role.class)` also returns two, because `Role` is attached to `TwoRoles` itself.
- `getDeclaredAnnotation(Role.class)` is typically `null`: the container is present instead of direct `Role` annotations.
- `getDeclaredAnnotation(Roles.class)` returns the actual container.

The repeatable feature lets you write `@Role` twice; the compiler can represent them equivalently via:

~~~java
@Roles({@Role("reader"), @Role("writer")})
static class ExplicitContainer {}
~~~

Tests for `ExplicitContainer` and `TwoRoles` both use `getAnnotationsByType(Role.class)`: both must retrieve two annotations despite differing source syntax.

### Should you assert ordering?

`AnnotatedElement.getAnnotationsByType` defines how the ordering of directly/indirectly repeated annotations on the same element is formed, matching their positions in source/container. Thus the example test suite checks `reader` before `writer`.

If business rules treat roles as an unordered set, tests should convert to a set and compare completely, avoiding injecting business-meaningless ordering assumptions into tests. Do not assume **annotations of different types** are returned by reflection in source order.

## 7. Distinguishing inherited and declared annotations

`@Inherited` concerns only **class annotations via superclasses**. It does not cause annotations on parent methods to attach automatically to overriding methods in subclasses.

Example:

~~~java
@Role("base")
@Role("trace")
static class Parent {
    @Role("method-base")
    public void run() {}
}

static class Child extends Parent {
    @Override public void run() {}
}

@Role("local")
static class ChildOwn extends Parent {}
~~~

Because both `Role` and `Roles` have `@Inherited`:

~~~java
Role[] all = Child.class.getAnnotationsByType(Role.class);
Role[] own = Child.class.getDeclaredAnnotationsByType(Role.class);
System.out.println(all.length); // 2 (base, trace)
System.out.println(own.length); // 0
~~~

**Inheritance rule:** `getAnnotationsByType` checks the superclass when the current class has no annotation of that type associated locally and the annotation type allows inheritance. It does not by default accumulate all annotations across every tier of the class hierarchy.

Because `ChildOwn` has a direct `"local"` `Role`:

~~~java
Role[] roles = ChildOwn.class.getAnnotationsByType(Role.class);
// roles.length == 1, roles[0].value().equals("local")
~~~

Not three roles `local + base + trace`. If business rules require **merging roles across the hierarchy**, write a dedicated algorithm and define precedence/duplicate rules clearly. `@Inherited` by default is not a union of role sets.

### Annotations on overriding methods

~~~java
Method parentMethod = Parent.class.getDeclaredMethod("run");
Method childMethod = Child.class.getDeclaredMethod("run");

System.out.println(parentMethod.getAnnotationsByType(Role.class).length); // 1
System.out.println(childMethod.getAnnotationsByType(Role.class).length);  // 0
~~~

Even though `Child.run()` overrides `Parent.run()`, annotations on `Parent`'s method do not automatically appear on `Child`'s overriding method.

When reading method metadata, note that `getMethod` can return an **inherited** method from a superclass if not overridden; that differs from an overriding subclass method inheriting annotations. `getDeclaredMethod` selects declarations on the specified class, making it very useful for testing behavior on **locally declared methods**.

## 8. Test matrix: 0 / 1 / many and secondary scenarios

| Fixture | `Role` count from `getAnnotationsByType` | `getDeclaredAnnotation(Role)` | `getDeclaredAnnotation(Roles)` |
| --- | ---: | --- | --- |
| `NoRole` | 0 | `null` | `null` |
| `OneRole` | 1 (`reader`) | Present | `null` |
| `TwoRoles` | 2 (`reader,writer`) | `null` | Present |
| `ExplicitContainer` | 2 (`ops,audit`) | `null` | Present |
| `EmptyContainer` | 0 | `null` | Present |
| `Child` (inherited) | 2 (`base,trace`) | `null` | `null` (not declared) |
| `ChildOwn` | 1 (`local`) | Present | `null` |
| `Methods.zero()` | 0 | `null` | `null` |
| `Methods.one()` | 1 (`read`) | Present | `null` |
| `Methods.many()` | 2 (`read,write`) | `null` | Present |
| `Parent.run()` | 1 (`method-base`) | Present | `null` |
| `Child.run()` | 0 | `null` | `null` |

This table is verified against the exact `@Role`/`@Roles` configuration in the complete program. If you modify retention, `@Inherited`, target, or use another annotation type, **test expectations must be re-evaluated** per the JLS and Javadoc.

## 9. Standalone Java 17 program: 12 assertions and stdout

The program below creates a repeatable annotation, test fixtures, and an `expect` helper. This helper **throws `AssertionError` if any mismatch occurs** in contents or how annotations/containers are present. It does not merely print information for humans.

Save as **RepeatableAnnotationCases.java**:

~~~java
import java.lang.annotation.*;
import java.lang.reflect.*;
import java.util.*;
import java.util.stream.*;

public class RepeatableAnnotationCases {
    @Retention(RetentionPolicy.RUNTIME)
    @Target({ElementType.TYPE, ElementType.METHOD})
    @Repeatable(Roles.class)
    @Inherited
    public @interface Role {
        String value();
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target({ElementType.TYPE, ElementType.METHOD})
    @Inherited
    public @interface Roles {
        Role[] value();
    }

    static class NoRole {}

    @Role("reader")
    static class OneRole {}

    @Role("reader")
    @Role("writer")
    static class TwoRoles {}

    @Roles({@Role("ops"), @Role("audit")})
    static class ExplicitContainer {}

    @Roles({})
    static class EmptyContainer {}

    @Role("base")
    @Role("trace")
    static class Parent {
        @Role("method-base")
        public void run() {}
    }

    static class Child extends Parent {
        @Override public void run() {}
    }

    @Role("local")
    static class ChildOwn extends Parent {}

    static class Methods {
        public void zero() {}

        @Role("read")
        public void one() {}

        @Role("read")
        @Role("write")
        public void many() {}
    }

    static String roles(AnnotatedElement element) {
        return Arrays.stream(element.getAnnotationsByType(Role.class))
                .map(Role::value)
                .collect(Collectors.joining(","));
    }

    static void expect(String label, AnnotatedElement element, String expected,
                       boolean directRole, boolean directContainer) {
        String actual = roles(element);
        if (!actual.equals(expected)
                || (element.getDeclaredAnnotation(Role.class) != null) != directRole
                || (element.getDeclaredAnnotation(Roles.class) != null) != directContainer) {
            throw new AssertionError(label + ": got " + actual);
        }
        System.out.printf("%s count=%d values=[%s] directRole=%s container=%s%n",
                label, element.getAnnotationsByType(Role.class).length,
                actual, directRole, directContainer);
    }

    public static void main(String[] args) throws NoSuchMethodException {
        expect("none", NoRole.class, "", false, false);
        expect("one", OneRole.class, "reader", true, false);
        expect("two", TwoRoles.class, "reader,writer", false, true);
        expect("explicit", ExplicitContainer.class, "ops,audit", false, true);
        expect("emptyContainer", EmptyContainer.class, "", false, true);

        if (Child.class.getDeclaredAnnotationsByType(Role.class).length != 0) {
            throw new AssertionError("Child should have no declared roles");
        }
        expect("inherited", Child.class, "base,trace", false, false);
        expect("localOverrides", ChildOwn.class, "local", true, false);

        expect("methodZero", Methods.class.getDeclaredMethod("zero"), "", false, false);
        expect("methodOne", Methods.class.getDeclaredMethod("one"), "read", true, false);
        expect("methodTwo", Methods.class.getDeclaredMethod("many"), "read,write", false, true);
        expect("baseMethod", Parent.class.getDeclaredMethod("run"), "method-base", true, false);
        expect("overrideMethod", Child.class.getDeclaredMethod("run"), "", false, false);

        System.out.println("allChecks=PASS");
    }
}
~~~

Commands to run in the directory containing the file:

~~~bash
javac --release 17 -encoding UTF-8 RepeatableAnnotationCases.java
java RepeatableAnnotationCases
~~~

Stdout **compiled and actually executed**:

~~~text
none count=0 values=[] directRole=false container=false
one count=1 values=[reader] directRole=true container=false
two count=2 values=[reader,writer] directRole=false container=true
explicit count=2 values=[ops,audit] directRole=false container=true
emptyContainer count=0 values=[] directRole=false container=true
inherited count=2 values=[base,trace] directRole=false container=false
localOverrides count=1 values=[local] directRole=true container=false
methodZero count=0 values=[] directRole=false container=false
methodOne count=1 values=[read] directRole=true container=false
methodTwo count=2 values=[read,write] directRole=false container=true
baseMethod count=1 values=[method-base] directRole=true container=false
overrideMethod count=0 values=[] directRole=false container=false
allChecks=PASS
~~~

### Output explanation

- **`none`** has neither `Role` nor `Roles`.
- **`one`** has a directly declared `@Role` and no container.
- **`two`** holds two `Role` instances indirectly via `Roles`; hence `directRole=false` yet `container=true`.
- **`explicit`** shows the same reading mechanism with a directly written container.
- **`emptyContainer`** has count 0 yet a container is present; distinct from `none`.
- **`inherited`** sees two annotations from `Parent`, even though they are not `declared` on `Child`.
- **`localOverrides`** has only `local`, without automatically adding roles from `Parent`.
- **`methodZero` / `methodOne` / `methodTwo`** confirm all three states at the method level.
- **`baseMethod` / `overrideMethod`** prove `@Inherited` does not automatically copy method annotations.
- **`allChecks=PASS`** appears only when every assertion passes. On failure, the program throws `AssertionError` and never reaches the final line.

Note that `expect` prints the expected booleans `directRole`/`directContainer` **after verifying they match** via `getDeclaredAnnotation(...)`. Thus the output is not an unverified claim; it follows an actual assertion check.

## 10. Using JUnit Jupiter when the project has a test framework

When a project uses **JUnit 5 (JUnit Jupiter)**, split zero/one/multiple cases into small test cases for clear failure reporting. JUnit **is not part of the standard JDK**, so the example below **requires dependencies and a test runner** from Maven/Gradle/IDE; it was not part of the standalone `javac` run in Section 9.

Assuming `RepeatableAnnotationCases` is accessible in source/test scope:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.Arrays;

class RepeatableRoleTest {
    @Test
    void none() {
        var values = RepeatableAnnotationCases.NoRole.class
                .getAnnotationsByType(RepeatableAnnotationCases.Role.class);
        assertEquals(0, values.length);
    }

    @Test
    void one() {
        var values = RepeatableAnnotationCases.OneRole.class
                .getAnnotationsByType(RepeatableAnnotationCases.Role.class);
        assertEquals(1, values.length);
        assertEquals("reader", values[0].value());
    }

    @Test
    void two() {
        var values = RepeatableAnnotationCases.TwoRoles.class
                .getAnnotationsByType(RepeatableAnnotationCases.Role.class);
        assertArrayEquals(new String[]{"reader", "writer"},
                Arrays.stream(values)
                      .map(RepeatableAnnotationCases.Role::value)
                      .toArray(String[]::new));
    }
}
~~~

`var` in the tests is **Java 10+** syntax. If the project targets Java 8, replace `var` with `RepeatableAnnotationCases.Role[]`; repeatable annotations and `getAnnotationsByType` themselves have existed since Java 8.

As needed, add dedicated tests for:
- `@Roles({})` vs. an unannotated class.
- Subclass without local annotations inheriting `@Inherited`.
- Subclass with one local annotation shadowing the parent's list.
- Overriding method not inheriting method annotations.
- Explicitly declared container.

### Testing metadata is not testing framework behavior

JUnit `@Test` only tells the test engine which method is a unit test to run. It does not prove the application framework read `@Role` properly or enforced the corresponding permission policy. For security systems, add **integration tests** ensuring the framework uses reflection results with the right business semantics, not merely verifying annotation presence.

## 11. Positive compile tests and negative compile tests

**Positive test**: valid source with two `@Role` annotations, accepted by `javac` when the annotation type and container are right:

~~~java
@Role("read")
@Role("write")
class GoodRoles {}
~~~

**Negative test 1:** an annotation not marked `@Repeatable` cannot be used multiple times at the same location:

~~~java
// INTENTIONALLY INVALID: example to verify compiler reports an error.
@interface Flag {
    String value();
}

@Flag("a")
@Flag("b")
class InvalidFlags {}
~~~

**Negative test 2:** container returns the wrong `value()` type:

~~~java
// INTENTIONALLY INVALID: value() must return SpecialRole[], not String[].
@java.lang.annotation.Repeatable(BadContainer.class)
@interface SpecialRole {}

@interface BadContainer {
    String[] value();
}
~~~

The two negative test snippets **must not be merged into the runnable file**. To test the compiler systematically, compile each fixture separately and assert a non-zero exit code and appropriate error category. Do not depend on exact wording of diagnostic text, as compiler messages can change across Java versions.

**Compilation tests differ from reflection tests:** compile tests verify **syntax validity and metadata contracts**, whereas reflection tests verify **how many annotations and what content the application's API reads at runtime**.

## 12. Notes on annotation placement and reflection

`@Target` determines where an annotation may be attached; in the example, `Role` supports `ElementType.TYPE` and `ElementType.METHOD`.

| Where to attach annotation? | Required target | Typical reflection access |
| --- | --- | --- |
| Class/interface declaration | `TYPE` | `Class<?>.getAnnotationsByType(...)` |
| Method declaration | `METHOD` | Obtain `Method`, call `getAnnotationsByType(...)` |
| Field declaration | `FIELD` | Obtain `Field` and read annotations |
| Parameter declaration | `PARAMETER` | Obtain `Parameter` or parameter annotation APIs |
| A type use, such as generic argument | `TYPE_USE` | Use `AnnotatedType` and appropriate subtype |

**Do not** copy `@Role` from the example onto a field or parameter and conclude Java has a repeatable-annotation bug; in the example, `Role`'s target **does not include** `FIELD`/`PARAMETER`.

When using `TYPE_USE`, annotations placed on a *use of a type* may require querying `AnnotatedType`, rather than declaration annotation APIs directly on `Class`/`Field`. This is an issue of **metadata location**, not repeatable count.

Reflecting overloaded methods also requires the exact signature:

~~~java
Method method = Service.class.getDeclaredMethod("send", String.class);
~~~

This is an illustrative snippet inside a method, assuming `Service` has a `send(String)` method. `getDeclaredMethod("send")` will not select a method with a `String` parameter. Tests must select the exact `Method` before asking whether it has annotations.

## 13. Choosing between `get...` and `getDeclared...` by contract

A crucial metadata governance question: **"Does assigning a role on a superclass automatically apply to subclasses?"**

If policy permits inherited roles, use `getAnnotationsByType(Role.class)` and document the inheritance model clearly. Remember, however, `@Inherited` walks up to the superclass only when the subclass has no related annotation; **it does not automatically merge** lists across both tiers.

If policy forbids inherited roles, `getDeclaredAnnotationsByType(Role.class)` is clearer.

If policy requires merging permissions from multiple tiers:
1. Walk `getSuperclass()` from the current class up to the desired boundary.
2. At each tier, call `getDeclaredAnnotationsByType(Role.class)` to avoid receiving inherited annotations repeatedly.
3. Define **union, override, deny precedence, and duplicate** strategies before merging.
4. Write tests for a superclass with multiple roles, a subclass with zero roles, a subclass with overlapping/different roles, and an empty container case.

There is no single default right for every framework. Role/permission policy is a **business rule**, not something to infer mechanically from `@Inherited`.

## 14. Common mistakes when testing repeatable annotations

| Mistake | Harm | How to fix |
| --- | --- | --- |
| Testing only `@Role("reader")` | Misses code skipping containers when multiple exist | Test 0, 1, and 2+ Roles |
| Reading via `getAnnotation(Role.class)` | Multiple Roles may be treated as absent | Use `getAnnotationsByType(Role.class)` |
| Checking array only with `!= null` | Empty array is still non-null | Assert `length` |
| Accessing `roles[0]` when zero | `ArrayIndexOutOfBoundsException` | Check count first |
| Comparing only length | Misses wrong `Role` values | Assert values/sequence or set |
| Confusing `@Roles({})` with no container | Loses explicit empty-configuration info | Check container separately |
| Assuming `@Inherited` applies to every annotation | Overriding methods do not inherit automatically | Test class and `Method` separately |
| Assuming child always merges roles from parent | `getAnnotationsByType` has no multi-tier union logic | Define custom merge policy if needed |
| `SOURCE` retention with runtime reflection | Metadata no longer exists to read | Use `RUNTIME` for reflection tests |
| Container lacking `Role[] value()` | `@Repeatable` invalid | Follow JLS |
| Incompatible container target/retention | Can cause compile errors | Align meta-annotations per rules |
| Calling `getDeclaredAnnotation(Role.class)` on multiple Roles and thinking none exist | Container hides direct `Role` annotations | Use `getDeclaredAnnotationsByType` |
| Comparing unrelated annotation types by source order | No reliable general ordering | Test repeatable order only when contracted |
| Using Java `assert` without `-ea` | JVM may skip assertions | Throw explicit `AssertionError` or use JUnit |
| Tests that only print output | Program exits 0 even with wrong data | Include assertions and CI checks |
| Mixing negative compile snippets into runnable demo | Demo fails to compile | Isolate intentionally invalid fixtures |
| Relying on `getMethod` to test locally declared methods | May retrieve an inherited `Method` from superclass | Use `getDeclaredMethod` for local declarations |
| Assuming annotations enforce access control themselves | Annotations are only metadata | Framework must read and enforce policy properly |

## 15. Test suite checklist

1. Is the annotation type marked `@Repeatable(Container.class)`?
2. Does the container have `value()` of exact type `T[]`?
3. Is `RetentionPolicy.RUNTIME` needed for the reflection tests?
4. Does the zero-annotation test assert both an empty array and no container?
5. Does the exactly-one test assert count 1 **and the value**?
6. Does the multiple test assert count and every value?
7. Are explicit container and empty container tests needed for the application?
8. Have you distinguished `getAnnotation` from `getAnnotationsByType`?
9. Have you distinguished `getAnnotationsByType` from `getDeclaredAnnotationsByType`?
10. If `@Inherited` is present, have you tested subclasses with no local role and with a local role?
11. Have you tested that method overrides do not automatically receive method annotations?
12. Are `METHOD`/`TYPE`/`FIELD`/`PARAMETER` targets tested per `@Target`?
13. Do assertions fail the build when results are wrong?
14. Are intentionally non-compiling sources isolated into negative tests?
15. Does CI run tests on a supported JDK and handle test failures via exit code?

## 16. Practice exercises

1. Create repeatable `@Tag` and container `@Tags`. Attach 0, 1, and 3 tags to three classes; use `getAnnotationsByType(Tag.class)` to assert counts.
2. For a class with three tags, compare `getAnnotation(Tag.class)` and `getAnnotation(Tags.class)`. Why is reading one annotation different from reading all?
3. Attach `@Tags({})` to a class; distinguish it from a completely unannotated class by inspecting the container.
4. Attach two annotations to a superclass, have a subclass inherit, and inspect `getAnnotationsByType` vs. `getDeclaredAnnotationsByType`.
5. Attach a `local` annotation to the subclass; explain why `getAnnotationsByType` does not automatically return Roles from the parent too.
6. Attach `@Role` to a method in a superclass; override the method in a subclass without annotating; verify reflection on the two distinct methods.
7. Write a test that intentionally throws `AssertionError` when expecting 3 roles on `TwoRoles`, and check the exit code.
8. For role metadata with no business ordering, write a test comparing `Set<String>` instead of an ordered array.
9. Write a container with the wrong `value()` type and verify the compiler rejects it in a separate negative compilation test.
10. Extend target to `FIELD` and test two `@Role` annotations on a field via `Field.getAnnotationsByType`.
11. Split three JUnit unit tests for 0, 1, and multiple Roles; specify the JUnit Jupiter dependency and minimum JDK.
12. Explain why `@Retention(RUNTIME)` makes metadata readable yet does not automatically enforce access-control logic.

## 17. Current official references

- [Java Language Specification — `9.6.3 Repeatable Annotation Types`](https://docs.oracle.com/javase/specs/jls/se26/html/jls-9.html#jls-9.6.3)
- [Java Language Specification — `9.7.5 Multiple Annotations of the Same Type`](https://docs.oracle.com/javase/specs/jls/se26/html/jls-9.html#jls-9.7.5)
- [Java SE 17 — Repeatable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/annotation/Repeatable.html)
- [Java SE 17 — AnnotatedElement](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/AnnotatedElement.html)
- [Java SE 17 — Inherited](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/annotation/Inherited.html)
- [Java SE 17 — Retention](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/annotation/Retention.html)
- [JUnit 5 User Guide — Writing Tests and Assertions](https://junit.org/junit5/docs/current/user-guide/)

**Conclusion:** For repeatable annotations, test **zero / one / multiple** using `getAnnotationsByType` or `getDeclaredAnnotationsByType`, verifying both count and contents. Add tests for **explicit containers, empty containers, class inheritance, and method overrides** to catch subtle bugs. **A passing test with one annotation does not prove the application handles multiple annotations properly** — only a test suite covering distinct states and explicit assertions protects the API contract.
