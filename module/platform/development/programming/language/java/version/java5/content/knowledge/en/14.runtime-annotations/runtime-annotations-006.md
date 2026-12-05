# Contracts of equals, hashCode, and annotationType

## 1. Why do runtime annotations need a comparison contract?

Annotations were introduced in Java 5. When declared with `@Retention(RetentionPolicy.RUNTIME)`, annotation metadata can be retrieved at runtime using **reflection**. The returned object implements the `java.lang.annotation.Annotation` interface and provides important methods:

- `equals(Object)`: checks whether **two annotations have the same type and equal values for every element**.
- `hashCode()`: computes a hash code using a standard formula based on the names and values of the elements.
- `annotationType()`: returns the **annotation type represented**, as a `Class<? extends Annotation>`.

These are contracts still maintained in modern Java. They are especially practical when frameworks read annotations to map endpoints, declare access permissions, build metadata, or use annotations as keys in structures like `HashMap`.

This lesson belongs to the **Runtime Annotations** chapter of module **JAVA_VERSION_JAVA5**. It focuses on the rules introduced in Java 5 that continue to be used, with examples that do not depend on obsolete mechanisms. The goal is to distinguish **metadata equality** from **the same object in memory**, and to know when to use `annotationType()` instead of `getClass()`.

## 2. Retrieving an annotation object via reflection

Consider the annotation declaration:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface TaskMarker {
    String code();
    int retries() default 2;
}
~~~

Applied to a method:

~~~java
class BatchJobs {
    @TaskMarker(code = "sync")
    public void synchronize() {
        // Nội dung xử lý tác vụ.
    }
}
~~~

We can read the annotation at runtime:

~~~java
import java.lang.reflect.Method;

// Đặt đoạn sau trong một phương thức có khai báo throws NoSuchMethodException.
Method method = BatchJobs.class.getDeclaredMethod("synchronize");
TaskMarker marker = method.getAnnotation(TaskMarker.class);

if (marker != null) {
    System.out.println(marker.code());     // sync
    System.out.println(marker.retries());  // 2 (giá trị mặc định)
}
~~~

`Method.getAnnotation(TaskMarker.class)` returns an object representing the corresponding annotation on the method, or `null` if not found. Therefore, **checking for `null` before reading elements** is necessary.

The calls `marker.code()` and `marker.retries()` retrieve the data declared by the annotation. `retries()` returns `2` because the element has `default 2`, even though the usage site did not write that value.

### Conditions for reading at runtime

| Retention configuration | Observable via standard reflection at runtime? | Purpose |
|---|---|---|
| `RetentionPolicy.SOURCE` | No | Metadata needed only in source code or source-processing tools |
| `RetentionPolicy.CLASS` | No | Metadata in class file, not retained by JVM for reflection |
| `RetentionPolicy.RUNTIME` | Yes | Metadata needed by frameworks or runtime logic |

If `@Retention` is omitted, the default policy is `CLASS`. Therefore, to use the reflection examples in this lesson, `@Retention(RetentionPolicy.RUNTIME)` must be specified.

**Note:** `@Retention(RUNTIME)` only makes the data readable at runtime; it **does not automatically trigger** business logic, run tests, or enforce security policies. The application or framework must actively retrieve and process the metadata.

## 3. `equals(Object)`: comparing annotation contents

According to the `Annotation` contract, two annotation objects are considered **equal** when:

1. They represent the **same annotation type**.
2. **Each element** of the annotation type has corresponding equal values according to the rules for that value type.

The target (class, method, or field) where the annotation appears is **not** part of the equality condition.

Example of two independent methods declaring the same metadata:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Operation {
    String name();
    int timeout() default 30;
}

class Operations {
    @Operation(name = "report")
    public void generate() {
    }

    @Operation(name = "report", timeout = 30)
    public void regenerate() {
    }
}
~~~

Reading annotations on both methods:

~~~java
Operation first = Operations.class
    .getDeclaredMethod("generate")
    .getAnnotation(Operation.class);

Operation second = Operations.class
    .getDeclaredMethod("regenerate")
    .getAnnotation(Operation.class);

System.out.println(first.equals(second)); // true
~~~

The two methods differ, yet `Operation` has the same `name = "report"` and `timeout = 30`. On the first method, `timeout` takes its default value; on the second method, the value is written explicitly. **The `equals` contract compares the effective values of elements, not how they were written in source code.**

### `equals` is not `==`

~~~java
System.out.println(first.equals(second)); // true: metadata tương đương

// Không sử dụng first == second để quyết định metadata có bằng nhau.
// == hỏi có đúng cùng đối tượng runtime hay không.
~~~

A JVM may create or cache objects representing annotations in its own implementation-specific way. Java does not require lookups of equivalent annotations from different places to return the **same reference**. Thus `==` is not a tool for verifying metadata equality.

`equals` satisfies the usual properties of an equivalence relation: reflexive, symmetric, transitive, consistent with unchanged data; and returns `false` when the argument is `null`. You can use:

~~~java
System.out.println(first.equals(null)); // false
~~~

Use `Objects.equals` (available since Java 7) if either reference can be `null`; with Java 5 syntax, a safe check is:

~~~java
boolean equal = first == second ||
    (first != null && first.equals(second));
~~~

Here the initial `==` merely short-circuits the **same reference** case, including when both are `null`; the subsequent `equals` handles the case of two distinct references that are equivalent.

## 4. Comparison rules for each value group in an annotation

`equals` must apply **the exact rule for the element type**, rather than simply taking the annotation name and comparing strings.

| Element type | How two values are determined equal | Example |
|---|---|---|
| `boolean`, `byte`, `short`, `int`, `long`, `char` | Comparing the corresponding primitive values | `retries = 3` equals `retries = 3` |
| `float`, `double` | According to `Float.equals` / `Double.equals` semantics | NaN equals NaN, `+0.0` differs from `-0.0` |
| `String` | `String.equals` | Two strings with the same content |
| `Class` | `Class.equals` | Same `Class` object representing the type |
| `enum` | `equals` of the enum value | Same enum constant |
| Nested annotation | `equals` of the nested annotation | Same type and all elements equal |
| One-dimensional array | `Arrays.equals` by element type | Compares contents and **order**, not array reference |

**Cases requiring special attention:**

- `String[]` or `int[]` is compared **element by element at each position**. Two distinct array objects with the same contents are considered equal.
- Order in an array is part of the value: `{"READ", "WRITE"}` **differs from** `{"WRITE", "READ"}`.
- `float` and `double` follow the equality rules of their corresponding **wrappers** when used as annotation elements; do not extrapolate from `==` on primitives in all cases.
- Every annotation element has a valid value according to its type; `null` is not a valid annotation value.

### Dedicated array example

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface AllowedRoles {
    String[] value();
}

class RoleChecks {
    @AllowedRoles({"READ", "WRITE"})
    public void first() {
    }

    @AllowedRoles({"READ", "WRITE"})
    public void second() {
    }

    @AllowedRoles({"WRITE", "READ"})
    public void third() {
    }
}
~~~

When retrieving the three annotations via reflection:

~~~java
AllowedRoles a = RoleChecks.class
    .getDeclaredMethod("first")
    .getAnnotation(AllowedRoles.class);

AllowedRoles b = RoleChecks.class
    .getDeclaredMethod("second")
    .getAnnotation(AllowedRoles.class);

AllowedRoles c = RoleChecks.class
    .getDeclaredMethod("third")
    .getAnnotation(AllowedRoles.class);

System.out.println(a.equals(b)); // true
System.out.println(a.equals(c)); // false
~~~

`a.equals(b)` returns `true` even though they appear on two different methods and their inner value arrays need not be the same object. `a.equals(c)` returns `false` because the string order differs.

**Design implication:** even if role order is **business-wise unimportant**, a `String[]` annotation still treats order as significant under the `equals` contract. Your processing code can convert to a `Set` for permission checks, but that does not change the `Annotation.equals` contract.

### Special floating-point cases

For `double` elements, Java uses `Double.equals` equivalence rules. Therefore:

- Two NaN values at corresponding element positions are considered equal.
- `+0.0d` and `-0.0d` are considered **different**, even though `+0.0d == -0.0d` evaluates to `true` when comparing two primitives.

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Threshold {
    double value();
}

@Threshold(+0.0d)
class PositiveZero {
}

@Threshold(-0.0d)
class NegativeZero {
}
~~~

If annotations are retrieved from `PositiveZero.class` and `NegativeZero.class`, `equals` between them returns `false`. This is a case that distinguishes **annotation element equality** from direct arithmetic comparison.

## 5. `hashCode()`: the standard formula of Annotation

The `hashCode()` contract does not merely require "two equal annotations must have the same hash." Java also **specifies the exact way to compute the hash code** of an annotation.

For each element `m` with name `name` and value `value`, the hash contribution is:

~~~text
(127 * name.hashCode()) ^ valueHashCode
~~~

Here `^` is the **bitwise XOR** operator in Java. The hash code of the entire annotation is the **sum** of the contributions of **all elements**, including those with default values:

~~~text
annotationHashCode =
    Σ { (127 * memberName.hashCode()) ^ memberValueHashCode }
~~~

`memberValueHashCode` is chosen according to the value type:

| Element value type | How the value's hash code is computed |
|---|---|
| Primitive | `hashCode()` of the corresponding wrapper |
| `String`, `Class`, `enum`, nested annotation | `hashCode()` of the corresponding object |
| Primitive array or valid object array | Corresponding overload of `java.util.Arrays.hashCode(...)` |

Example of an annotation with two elements:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface CacheRule {
    String key();
    int seconds() default 60;
}

@CacheRule(key = "users")
class UserCache {
}
~~~

Corresponding hash code formula:

~~~java
CacheRule rule = UserCache.class.getAnnotation(CacheRule.class);

int expected =
    ((127 * "key".hashCode()) ^ rule.key().hashCode()) +
    ((127 * "seconds".hashCode()) ^
        Integer.valueOf(rule.seconds()).hashCode());

System.out.println(rule.hashCode() == expected); // true
~~~

`seconds` is **included in the hash** even though the annotation usage site did not explicitly write `seconds = 60`. Forgetting default elements makes a manually computed hash code wrong.

### `hashCode` with array elements

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Labels {
    String[] value();
}

@Labels({"stable", "verified"})
class ServiceTag {
}
~~~

The hash code is computed by the formula:

~~~java
Labels labels = ServiceTag.class.getAnnotation(Labels.class);

int expected = (127 * "value".hashCode()) ^
    java.util.Arrays.hashCode(labels.value());

System.out.println(labels.hashCode() == expected); // true
~~~

Do not call `labels.value().hashCode()` directly instead of `Arrays.hashCode`: that hashes the array object identity, not its contents. For primitive arrays, also use the matching `Arrays.hashCode` overload, such as `Arrays.hashCode(int[])`.

### Why does the element name also affect the hash?

Two annotations can share the same value types while using elements with different names. The formula based on both name and value produces a hash code consistent with the defined **metadata structure**.

Note that `hashCode` **does not guarantee uniqueness**. Two unequal annotations can still accidentally have the same hash code. Therefore, never replace `equals` with `a.hashCode() == b.hashCode()` when verifying annotation equivalence.

## 6. Required relationship between `equals` and `hashCode`

The fundamental rule for Java objects still applies:

> If `a.equals(b)` is `true`, then `a.hashCode() == b.hashCode()` must be `true`.

The converse is **not** guaranteed.

Scenario table:

| Case | `equals` | `hashCode` |
|---|---|---|
| Same annotation type, all element values equal | `true` | **Must** be equal |
| Same type, one element value differs | `false` | May be equal or different due to hash collisions |
| Different annotation types | `false` | Do not use hash to conclude |
| Compared with `null` | `false` | Calling `null.hashCode()` does not apply |

This contract allows annotations to be used as keys in a `HashMap` or elements in a `HashSet` based on **metadata value**.

~~~java
import java.util.HashMap;
import java.util.Map;

// first, second là hai Operation đã đọc trong ví dụ trước.
Map<Operation, String> descriptors =
    new HashMap<Operation, String>();

descriptors.put(first, "Tác vụ tạo báo cáo");

System.out.println(descriptors.get(second));
// Tác vụ tạo báo cáo
~~~

Because `first.equals(second)` is `true` and hash codes are consistent, `HashMap` can find the value stored under `first` when queried with `second`.

**Practical limitation:** using an annotation as a key is valid, though not the only representation for every application. If only a few configuration fields are needed for lookup, a purpose-built immutable value key can make intent clearer.

## 7. What does `annotationType()` return?

`annotationType()` returns the represented annotation type, not the runtime implementation class of the annotation object:

~~~java
import java.lang.annotation.Annotation;

Annotation generic = UserCache.class.getAnnotation(CacheRule.class);

Class<? extends Annotation> declaredType = generic.annotationType();

System.out.println(declaredType == CacheRule.class); // true
System.out.println(declaredType.getName());         // tên đầy đủ của CacheRule
~~~

If you already have a `CacheRule` reference:

~~~java
CacheRule rule = UserCache.class.getAnnotation(CacheRule.class);

System.out.println(rule.annotationType() == CacheRule.class); // true
~~~

From the compiler's perspective:

- `CacheRule.class` represents the **annotation interface** declared with `@interface CacheRule`.
- `rule.annotationType()` returns that exact annotation type.
- `rule.getClass()` returns the **actual implementation class** of the object reflecting the annotation, typically a runtime-generated proxy class.

Therefore:

~~~java
System.out.println(rule.getClass() == CacheRule.class); // false
~~~

The code above should not be used in place of `annotationType()` to identify an annotation type. `CacheRule` is an interface, whereas the runtime object is an implementation of that interface.

If the goal is to ask "is this a `CacheRule` annotation?", the right choice is:

~~~java
boolean isCacheRule = rule.annotationType() == CacheRule.class;
~~~

If the goal is to read an annotation directly with a known type, it is usually more convenient to call `getAnnotation(CacheRule.class)` and check that the result is non-`null`.

### Distinguishing `annotationType()` and `getClass()`

| Expression | Returns | Appropriate when |
|---|---|---|
| `rule.annotationType()` | Declared annotation type (`CacheRule.class`) | Classifying metadata |
| `rule.getClass()` | Class of runtime implementation object | Implementation diagnostics; rarely needed in business logic |
| `CacheRule.class` | `Class` object of the annotation interface | Reflection queries, type checks |
| `CacheRule.class.isInstance(rule)` | `boolean` | Checking whether an object implements this annotation type |

Proxy class representation may vary across JVMs. Comparing `annotationType()` against the declared type is part of the standard API and is more reliable than relying on runtime proxy names or classes.

## 8. Complete example: comparing and hashing runtime annotations

The example below can be placed directly in `AnnotationContractsDemo.java`. It uses only syntax and APIs available since Java 5. All annotations are read via reflection through `Method.getAnnotation`.

~~~java
import java.lang.annotation.Annotation;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;

public class AnnotationContractsDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface Command {
        String key();
        int retries() default 2;
        String[] roles() default {};
    }

    public static class Jobs {
        @Command(key = "index", roles = {"OPERATOR", "AUDITOR"})
        public void index() {
        }

        @Command(key = "index", retries = 2,
                 roles = {"OPERATOR", "AUDITOR"})
        public void indexBackup() {
        }

        @Command(key = "index", roles = {"AUDITOR", "OPERATOR"})
        public void reordered() {
        }

        @Command(key = "index", retries = 3,
                 roles = {"OPERATOR", "AUDITOR"})
        public void differentRetry() {
        }
    }

    private static Command getCommand(String methodName)
            throws NoSuchMethodException {

        Method method = Jobs.class.getDeclaredMethod(methodName);
        Command command = method.getAnnotation(Command.class);

        if (command == null) {
            throw new IllegalStateException(
                "Thiếu @Command trên " + methodName
            );
        }

        return command;
    }

    public static void main(String[] args) throws Exception {
        Command first = getCommand("index");
        Command second = getCommand("indexBackup");
        Command reordered = getCommand("reordered");
        Command differentRetry = getCommand("differentRetry");

        // 1. So sánh metadata theo giá trị hiệu lực.
        System.out.println(first.equals(second)); // true
        System.out.println(first.equals(reordered)); // false
        System.out.println(first.equals(differentRetry)); // false

        // 2. Mã băm phải tương thích với equals.
        System.out.println(
            first.hashCode() == second.hashCode()
        ); // true

        // 3. Tính lại theo công thức của Annotation.
        int expectedHash =
            ((127 * "key".hashCode()) ^ first.key().hashCode()) +
            ((127 * "retries".hashCode()) ^
                Integer.valueOf(first.retries()).hashCode()) +
            ((127 * "roles".hashCode()) ^
                Arrays.hashCode(first.roles()));

        System.out.println(first.hashCode() == expectedHash); // true

        // 4. Kiểu annotation khác với lớp thực thi runtime.
        Annotation asAnnotation = first;
        System.out.println(
            asAnnotation.annotationType() == Command.class
        ); // true

        System.out.println(Command.class.isInstance(first)); // true

        // 5. HashMap dùng equals và hashCode của annotation.
        Map<Command, String> cache = new HashMap<Command, String>();
        cache.put(first, "Xử lý chỉ mục");

        System.out.println(cache.get(second)); // Xử lý chỉ mục
    }
}
~~~

Expected output:

~~~text
true
false
false
true
true
true
true
Xử lý chỉ mục
~~~

Explanation of key points:

1. `first` and `second` have the same `key`, the same `roles` elements **in the exact same order**, and the same `retries = 2`. One uses the default while the other specifies it explicitly, so `equals` is still `true`.
2. `reordered` has the same two role names but **swapped positions**, so `equals` is `false`.
3. `differentRetry` differs in the `retries` element, so `equals` is `false`.
4. `expectedHash` sums all three components `key`, `retries`, and `roles`. Specifically, `roles` uses `Arrays.hashCode`, not `roles.hashCode()`.
5. `asAnnotation.annotationType() == Command.class` correctly identifies the `@Command` type without relying on the proxy class.
6. `HashMap` lookup with `second` succeeds because its metadata is equivalent to `first`'s metadata.

The example does not print `first == second` because reference identity comparison is not the contract used to determine whether two annotations on different methods have the same content.

## 9. Easily confused cases

### 9.1. Two annotations with the same element value but different types

~~~java
@Retention(RetentionPolicy.RUNTIME)
@interface PrimaryTag {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@interface SecondaryTag {
    String value();
}

@PrimaryTag("report")
class FirstService {
}

@SecondaryTag("report")
class SecondService {
}
~~~

Even though both hold the string `"report"`, the two annotations belong to **two different types**, so `equals` returns `false`.

~~~java
Annotation primary = FirstService.class.getAnnotation(PrimaryTag.class);
Annotation secondary = SecondService.class.getAnnotation(SecondaryTag.class);

System.out.println(primary.equals(secondary)); // false
~~~

Do not compare annotations by `toString()` or compare only a `value()` element and conclude two annotations are equivalent. The annotation's type is also a mandatory part of the equality condition.

### 9.2. Two annotation objects with default values

~~~java
@Retention(RetentionPolicy.RUNTIME)
@interface Region {
    String code() default "VN";
}

@Region
class LocalService {
}

@Region(code = "VN")
class ExplicitService {
}
~~~

~~~java
Region one = LocalService.class.getAnnotation(Region.class);
Region two = ExplicitService.class.getAnnotation(Region.class);

System.out.println(one.equals(two)); // true
System.out.println(one.hashCode() == two.hashCode()); // true
~~~

Because both have the same effective value `code = "VN"`, whether the origin is "default or explicit" does not affect the result.

**Compatibility note:** default values live in the **annotation type declaration**. Changing a default in a library version can change the effective data and hash code read at runtime for usage sites that omitted that element. When publishing a public annotation library, default changes should be evaluated as behavioral changes.

### 9.3. Different array order does not mean the same annotation

~~~java
// Cùng các tên vai trò, khác thứ tự:
@AllowedRoles({"READ", "WRITE"})
class SampleA {
}

@AllowedRoles({"WRITE", "READ"})
class SampleB {
}
~~~

These annotations belong to the same `AllowedRoles` type, yet `equals` is `false`. If business logic only cares about the set of roles regardless of order, convert `roles` into a set in the processing class; **do not alter the `Annotation.equals` contract**.

### 9.4. Comparing hashes instead of comparing values

~~~java
// Không đủ để kết luận hai annotation bằng nhau:
boolean maybeSame = first.hashCode() == second.hashCode();

// Cách đúng:
boolean same = first.equals(second);
~~~

Hash codes can collide. Use `equals` when deciding metadata equivalence; use `hashCode` for its intended purpose in hash-based collections.

### 9.5. Identifying annotations with `getClass()`

~~~java
// Sai mục đích:
boolean wrongCheck = first.getClass() == Command.class;

// Đúng:
boolean correctCheck = first.annotationType() == Command.class;
~~~

`getClass()` returns the runtime annotation implementation class, while `annotationType()` returns the type declared via `@interface`. For frameworks handling polymorphic annotations, choose `annotationType()` to accurately identify the metadata kind.

## 10. Nested annotations and hash calculation

An annotation element's value can be **another annotation**, so the contract applies recursively.

~~~java
@Retention(RetentionPolicy.RUNTIME)
@interface Owner {
    String team();
    boolean required() default true;
}

@Retention(RetentionPolicy.RUNTIME)
@interface ManagedAction {
    Owner owner();
    int priority() default 1;
}

@ManagedAction(owner = @Owner(team = "platform"))
class ManagedA {
}

@ManagedAction(
    owner = @Owner(team = "platform", required = true),
    priority = 1
)
class ManagedB {
}
~~~

When reading the two `ManagedAction` annotations, they are equal because the nested `owner` annotations share the two elements `team = "platform"` and `required = true`, and `priority` equals `1` in both.

The hash code of `ManagedAction` also includes the hash code of the `owner` element; this hash code is in turn computed from the elements of `Owner`.

Relationship diagram:

~~~mermaid
flowchart TD
    A["ManagedAction.equals"] --> B["Cùng kiểu ManagedAction?"]
    B --> C["priority bằng nhau?"]
    C --> D["owner.equals"]
    D --> E["Cùng kiểu Owner?"]
    E --> F["team bằng nhau?"]
    F --> G["required bằng nhau?"]
    G --> H["Tất cả đúng => bằng nhau"]
~~~

For hash codes, each annotation sums the contributions of its elements; a nested annotation value is treated as a single element with its own `hashCode()`.

You do not need to write this recursive algorithm yourself when using runtime annotations returned by reflection; the implementation class is responsible for adhering to the `Annotation` contract.

## 11. What `equals`, `hashCode`, and `annotationType` do NOT do

These three methods are APIs describing **annotation type identity and values**, not a business execution engine:

- `equals` does not perform access checks, does not validate business configuration validity, and does not compare the target where the annotation is attached.
- `hashCode` does not uniquely encode metadata and is **not** a cryptographic hash function; do not use it to verify security integrity or digital signatures.
- `annotationType` does not create new annotations, does not scan the classpath, and does not automatically execute logic marked by the annotation.
- Reflection APIs do not automatically trigger metadata processing. To enforce policies, the application must actively read annotations, check constraints, and decide behavior.

In real applications, the common usage pattern is:

1. Locate the relevant `Class`, `Method`, or reflection object.
2. Call `getAnnotation(AnnotationType.class)` and check for `null`.
3. Read elements, using `annotationType()` if dynamic annotation classification is needed.
4. Compare with `equals` when checking whether two metadata instances are equivalent.
5. Use `hashCode` only indirectly through hash collections, or directly when applying the standard formula is needed.

Do not design application logic based on proxy class names, the order of methods returned by reflection, or whether runtime annotation objects are cached as the same reference.

## 12. Notes on testing and maintaining modern Java code

Several choices make annotation-processing code easier to maintain:

**Use type-safe reflection when the annotation type is known.** For example, `method.getAnnotation(Command.class)` returns `Command`, allowing direct calls to `key()`, `roles()`. When handling multiple different annotations, use `Annotation` and `annotationType()` for clear branching.

**Keep metadata small and structurally stable.** Annotations suit static declarations such as job names, applicable roles, or check levels. Values that depend on environment or need to change at runtime should be read from configuration/services rather than hardcoded into annotations.

**Do not try to override the standard contract.** `equals`, `hashCode`, and `annotationType` are mandatory methods in the `Annotation` ecosystem. When declaring `@interface`, the developer defines elements while the runtime supplies contract implementations when read via reflection. Avoid manually implementing annotation classes to change comparison semantics.

**Understand element type limits.** Annotations allow primitives, `String`, `Class`, enums, annotations, and one-dimensional arrays of those types; arbitrary `List`, `Map`, or runtime-lifecycle objects are not allowed. As a result, annotation comparison and hashing algorithms have well-defined rules.

## 13. Practice exercises

### Exercise 1: Same default value

Given the declarations:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@interface JobConfig {
    String name();
    int retries() default 3;
}

@JobConfig(name = "sync")
class JobA {
}

@JobConfig(name = "sync", retries = 3)
class JobB {
}
~~~

Question: if both annotations are read with `getAnnotation(JobConfig.class)`, what will `equals` and `hashCode` comparison produce?

**Answer:** `equals` returns `true` because `name` and `retries` have the same effective values. Both hash codes **must** be equal, since both annotations have the exact same components and hash formula. Specifying `retries` explicitly in one place does not change the metadata meaning.

### Exercise 2: Array elements

Given:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@interface Features {
    String[] value();
}

@Features({"search", "export"})
class FeatureA {
}

@Features({"export", "search"})
class FeatureB {
}
~~~

Question: why do two annotations with the same two strings return `false` for `equals`?

**Answer:** the `value` element is an array. The annotation contract compares arrays by content and **element order** using `Arrays.equals`. The first array has `"search"` at index 0, while the second array has `"export"` at index 0.

### Exercise 3: Identifying the exact annotation type

Given:

~~~java
Annotation info = JobA.class.getAnnotation(JobConfig.class);
~~~

Write how to check whether `info` represents the `JobConfig` type while avoiding calling methods on `null`.

**Answer:**

~~~java
boolean isJobConfig =
    info != null && info.annotationType() == JobConfig.class;
~~~

Do not use `info.getClass() == JobConfig.class` because the runtime object implements the annotation interface, whereas `JobConfig.class` is the declared annotation type.

### Exercise 4: Computing hash code manually

For the annotation:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@interface Priority {
    String name();
    int level() default 1;
}

@Priority(name = "normal")
class NormalJob {
}
~~~

Write a Java expression that computes the exact hash code per the `Annotation` contract.

**Answer:**

~~~java
Priority p = NormalJob.class.getAnnotation(Priority.class);

int expected =
    ((127 * "name".hashCode()) ^ p.name().hashCode()) +
    ((127 * "level".hashCode()) ^
        Integer.valueOf(p.level()).hashCode());

System.out.println(expected == p.hashCode()); // true
~~~

Do not omit `level` just because it has a default value.

### Exercise 5: Distinguishing equality, reference identity, and hash code

Given two annotations `a` and `b` both of type `@Operation`. The result `a.hashCode() == b.hashCode()` is `true`. Can you conclude `a.equals(b)` is `true`? And if `a.equals(b)` is `true`, can you deduce `a == b` is `true`?

**Answer:** neither conclusion can be drawn. Hash codes can collide so matching hashes do not guarantee matching metadata; meanwhile `equals` compares annotation contents and `==` compares whether it is the same runtime object. Only the implication **`a.equals(b) == true` entails `a.hashCode() == b.hashCode()`** is guaranteed.

### Exercise 6: Designing a metadata cache

You want to store the processing result of a `@Command` annotation in a `Map<Command, String>`. When two methods carry annotations that are equal by `equals`, you want to retrieve the same stored result. Should you choose the annotation object, the proxy class name, or the `int` hash code as the key?

**Hint:** you can use the `Command` object itself as the key because `Annotation.equals/hashCode` already defines metadata equivalence. Do not use the proxy class name (a runtime implementation detail) or the hash value (collisions possible). Also evaluate cache lifecycle and annotation library changes if caching long-term.

## 14. Key takeaways

Annotation **`equals`** checks **the same annotation type and equal values for all elements**, including elements taken from `default` and array contents in exact order. **`hashCode`** is the sum of `(127 * memberName.hashCode()) ^ memberValueHashCode`, uses `Arrays.hashCode` for arrays, and is always consistent with `equals`. **`annotationType()`** returns the type declared by `@interface`, not the runtime object's proxy implementation class.

When comparing metadata in modern Java, use `equals` instead of `==`, let hash collections rely on `hashCode`, and use `annotationType()` when identifying annotation types via reflection. These rules form the foundation for handling runtime annotations correctly, testably, and independently of JVM implementation details.
