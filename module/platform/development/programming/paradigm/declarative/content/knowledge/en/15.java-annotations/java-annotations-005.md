# Repeatable, Inherited Annotations, and Limits of Metadata Propagation

Java annotations are metadata attached to program elements such as classes, methods, fields, parameters, or type uses. The compiler, annotation processors, reflection libraries, and frameworks can read that metadata to validate, generate code, or control application behavior.

Two features often understood more broadly than their actual scope are **repeatable annotations** and **inherited annotations**. `@Repeatable` allows declaring multiple annotations of the same type at a single location. `@Inherited` allows certain class annotations to be observed through a superclass chain when using reflection. They solve two distinct problems and do not cause metadata to automatically propagate to every related element.

To use annotations accurately, you need to understand annotation types, containers, `@Target`, `@Retention`, reflection APIs, and Java's inheritance rules. Frameworks can add their own lookup or metadata merging rules, but that behavior should not be confused with Java language semantics.

## 1. Annotations Are Typed Metadata

An annotation is declared with `@interface`:

```java
public @interface Audited {
    String value();
}
```

The annotation can then be attached to an appropriate element:

```java
@Audited("account-update")
public class AccountService {
}
```

Annotations do not perform actions on their own. They only supply metadata. The compiler, annotation processor, reflection code, or framework must actively read and interpret that metadata.

For example, `@Override` is used by the compiler to verify whether a method actually overrides a method in a supertype. A custom annotation like `@Audited` does not write audit logs automatically without a processor, interceptor, or runtime code implementing that behavior.

### 1.1. Components Affecting Annotation Visibility

Three important meta-annotations:

- `@Target`: restricts the locations where an annotation may be attached.
- `@Retention`: determines up to which stage metadata persists.
- `@Inherited`: defines a special inheritance rule for annotations on classes.

`@Repeatable` declares that an annotation may appear multiple times at the same location through a container type.

These meta-annotations have distinct responsibilities. `@Target` does not cause annotations to propagate; `@Retention(RUNTIME)` does not cause annotations to be inherited; `@Repeatable` is not synonymous with `@Inherited`.

## 2. What Problem Do Repeatable Annotations Solve?

Before Java 8, if you wanted to attach multiple values of the same kind at one location, you usually had to declare a container annotation holding an array:

```java
@Tags({
    @Tag("fast"),
    @Tag("integration")
})
class OrderService {
}
```

Since Java 8, `@Repeatable` lets you write multiple annotations directly:

```java
@Tag("fast")
@Tag("integration")
class OrderService {
}
```

The compiler represents repeatable annotations via the corresponding container annotation in class-file metadata. Authors get cleaner syntax, while reflection provides dedicated APIs to retrieve all values.

### 2.1. Declaring a Repeatable Annotation Type

First, declare the annotation holding a single value:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.annotation.Repeatable;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@Repeatable(Tags.class)
public @interface Tag {
    String value();
}
```

Then declare the container:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface Tags {
    Tag[] value();
}
```

`@Repeatable(Tags.class)` informs the compiler that `Tags` is the container type used to represent multiple `Tag` instances at the same location.

Important container requirements:

- Must have a `value()` method returning an array of the repeatable annotation type, here `Tag[]`.
- The container must have a compatible `@Target` scope so it can be used at the locations where the repeatable annotation is allowed to appear.
- Retention policy and related meta-annotations must be compatible with the contained annotation.
- Structural requirements of the container are checked by the Java compiler during compilation.

If `Tag` has `@Inherited`, the container `Tags` also needs `@Inherited` so inheritance of repeated annotations works properly. Likewise, meta-annotations such as `@Documented` should be designed consistently between the annotation and its container.

### 2.2. Using Multiple Annotations of the Same Type

```java
@Tag("fast")
@Tag("integration")
@Tag("requires-database")
class OrderService {
}
```

Three values are attached to the same class. Each annotation remains an independent value; declaration order may be preserved in the representation and reflection results, though order should not be relied upon as a business rule unless the contract requires it.

### 2.3. The Container Can Be Written Directly

Because the container is a valid annotation, it can be written explicitly:

```java
@Tags({
    @Tag("fast"),
    @Tag("integration")
})
class OrderService {
}
```

Both forms express the same idea. Using direct repetition syntax is usually more readable; the explicit container form is useful when reading older code or when needing to see the metadata structure represented by the compiler.

## 3. Retrieving Repeatable Annotations via Reflection

The reflection API separates retrieving annotations directly from retrieving annotations by type with container support.

```java
for (Tag tag : OrderService.class.getAnnotationsByType(Tag.class)) {
    System.out.println(tag.value());
}
```

`getAnnotationsByType(Tag.class)` returns `Tag` annotations declared directly or contained within `Tags`. If the annotation type has `@Inherited`, this API also applies the corresponding class inheritance rules.

### 3.1. `getAnnotation` Is Not the API for Unpacking Containers

Do not use:

```java
Tag tag = OrderService.class.getAnnotation(Tag.class);
```

to retrieve all repeated `Tag` annotations. `getAnnotation` returns a single annotation of the requested type if that type is present under the corresponding lookup rules; it does not have a contract to return a list of annotations located inside a container.

To read one or more repeatable annotations, use `getAnnotationsByType` or `getDeclaredAnnotationsByType` depending on the desired scope.

### 3.2. Distinguishing the Reflection APIs

| API | Meaning |
| --- | --- |
| `getDeclaredAnnotations()` | Annotations declared directly on the element; does not search inherited annotations from superclasses. |
| `getAnnotations()` | Annotations present on the element under reflection rules, which may include inherited annotations on classes. |
| `getDeclaredAnnotationsByType(Tag.class)` | Directly declared `Tag` annotations, also unpacking the `Tags` container; does not search superclasses. |
| `getAnnotationsByType(Tag.class)` | `Tag` annotations either direct or in the container, and applies inheritance if the annotation type is marked `@Inherited`. |

The API names look similar, yet they differ along two dimensions: whether they unpack containers and whether they search inherited annotations.

### 3.3. Example Observing the Container and Unpacked Annotations

```java
var declared = OrderService.class.getDeclaredAnnotations();
var tags = OrderService.class.getDeclaredAnnotationsByType(Tag.class);

System.out.println(declared.length);
System.out.println(tags.length);
```

When multiple `Tag` annotations are present, the list of directly declared annotations may contain the `Tags` container annotation, whereas `getDeclaredAnnotationsByType(Tag.class)` returns the `Tag` elements inside. This is why code needing to work with repeatable annotation types should choose the `ByType` APIs instead of unpacking containers manually.

## 4. What Does `@Inherited` Mean?

`@Inherited` is a meta-annotation used to mark an annotation type as visible on subclasses through the superclass chain when using reflection.

For example:

```java
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.annotation.ElementType;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface RequiresAuthentication {
}
```

Attaching the annotation to a superclass:

```java
@RequiresAuthentication
class BaseController {
}

class AdminController extends BaseController {
}
```

Lookup:

```java
boolean present = AdminController.class
    .isAnnotationPresent(RequiresAuthentication.class);
```

The result is `true` because `RequiresAuthentication` has `@Inherited` and `AdminController` inherits from `BaseController`.

### 4.1. `@Inherited` Applies Only to Class Annotations

This is the most important limitation. `@Inherited` affects only annotations attached to class declarations and lookups through superclasses. It does not automatically inherit annotations across:

- Interfaces implemented by a class.
- Annotations attached to overridden methods.
- Fields of a superclass.
- Constructors, parameters, or local variables.
- Packages or modules.
- Type uses merely because a type is used in a subclass.

For example, if an interface bears `@RequiresAuthentication`, a class implementing that interface does not automatically receive the annotation under `@Inherited`.

```java
@RequiresAuthentication
interface SecuredEndpoint {
}

class PublicEndpoint implements SecuredEndpoint {
}

// @Inherited does not make PublicEndpoint inherit annotations from the interface.
```

If an application needs to locate annotations on interfaces, overridden methods, or more complex hierarchies, it must traverse those structures itself or use a framework API with explicit rules.

### 4.2. `@Inherited` Is a Lookup Rule, Not Metadata Copying

Annotations on a superclass are not copied by the compiler as directly declared annotations on each subclass. `@Inherited` alters reflection lookup results according to Java rules.

Therefore:

```java
AdminController.class.getAnnotation(RequiresAuthentication.class);
```

can return the inherited annotation, whereas:

```java
AdminController.class.getDeclaredAnnotation(RequiresAuthentication.class);
```

returns `null` if the subclass does not declare that annotation directly.

This difference matters when writing scanners, framework adapters, or metadata-checking tools: you need to know whether you are asking "is the annotation effective upon lookup" or "was the annotation declared directly on this class".

### 4.3. Subclass Declaring Its Own Annotation

When a subclass declares an annotation of the same type itself, inheritance does not automatically accumulate annotations from the superclass. The annotation declared on the subclass determines the lookup result for that type under Java rules.

`@Inherited` is not a mechanism for merging lists or combining configurations from all superclasses. If merging is required—for example, combining permissions from superclass and subclass—you must define an explicit merge algorithm or use a framework providing that contract.

## 5. Combining Repeatable and Inherited Annotations

Both features can be used together, but both the repeatable annotation and the container must be declared properly.

```java
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@Repeatable(AccessRules.class)
public @interface AccessRule {
    String value();
}

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface AccessRules {
    AccessRule[] value();
}
```

Superclass with multiple rules:

```java
@AccessRule("read")
@AccessRule("export")
class BaseReportService {
}

class MonthlyReportService extends BaseReportService {
}
```

Retrieving metadata:

```java
AccessRule[] rules = MonthlyReportService.class
    .getAnnotationsByType(AccessRule.class);

for (AccessRule rule : rules) {
    System.out.println(rule.value());
}
```

Because both the repeatable annotation and the container are marked `@Inherited`, reflection can retrieve `AccessRule` annotations from the superclass for a subclass that does not declare them.

If `@Inherited` is missing on the annotation type or the container fails to meet repeatable annotation compatibility requirements, the intended behavior may not work or the declaration may be invalid. Let the compiler validate container conditions and write reflection tests for inheritance cases.

### 5.1. Do Not Assume Lists Accumulate

Suppose the subclass declares its own rule:

```java
@AccessRule("admin")
class AdminReportService extends BaseReportService {
}
```

Do not assume the result is `read`, `export`, `admin`. The `@Inherited` mechanism does not define list merging between superclass and subclass annotations. When a subclass has an annotation of the same type, looking up that annotation on the subclass follows presence rules for that type itself.

If business logic requires accumulation, write an explicit function: traverse superclasses, retrieve directly declared annotations at each level, and define precedence and deduplication rules. Do not rely on `@Inherited` to perform merge policies.

## 6. `@Target` Restricts Placement, Not Propagation

`@Target` specifies where an annotation can be attached. For example:

```java
@Target({ElementType.TYPE, ElementType.METHOD})
public @interface Monitored {
}
```

The annotation can be placed on a class or a method. That does not mean an annotation on a class automatically appears on methods of the class, or an annotation on a superclass method automatically appears on overriding methods.

Some common targets:

| `ElementType` | Location |
| --- | --- |
| `TYPE` | Class, interface, enum, record, or annotation type. |
| `METHOD` | Method declaration. |
| `FIELD` | Field declaration, including enum constants. |
| `CONSTRUCTOR` | Constructor declaration. |
| `PARAMETER` | Parameter declaration. |
| `ANNOTATION_TYPE` | Declaration of an annotation type. |
| `TYPE_USE` | Data type use position. |
| `TYPE_PARAMETER` | Type parameter declaration. |
| `PACKAGE` | Package declaration. |
| `MODULE` | Module declaration. |

`@Inherited` does not expand the target list. It only carries a special inheritance meaning for annotations on class declarations.

## 7. `@Retention` Determines How Long Metadata Persists

Annotations can be retained at these levels:

| Retention | Behavior |
| --- | --- |
| `SOURCE` | Exists only in source; compiler discards from class files. |
| `CLASS` | Written into class files, not required to be accessible via runtime reflection. |
| `RUNTIME` | Retained in class files and accessible via reflection. |

For example:

```java
@Retention(RetentionPolicy.RUNTIME)
public @interface RuntimeChecked {
}
```

If a framework needs to call `Class.getAnnotation`, the annotation generally must have `RetentionPolicy.RUNTIME`. Annotation processors running at compile time can read metadata from the source model or class files depending on the stage and tool; not every annotation needs runtime retention.

### 7.1. `@Inherited` Does Not Replace `@Retention(RUNTIME)`

`@Inherited` describes a lookup rule, while `@Retention` determines whether metadata is available at runtime. If the goal is looking up inherited annotations via reflection, an appropriate retention must be declared, typically `RUNTIME`.

### 7.2. Containers Must Have Compatible Retention

For repeatable annotations, the container cannot have a shorter retention than the contained annotation. If `Tag` requires runtime retention while `Tags` only has `CLASS`, repeated metadata cannot be reflected fully as desired. The compiler checks compatibility under repeatable annotation rules.

## 8. Method Annotations Are Not Automatically Inherited on Override

A common misconception is thinking annotations on a superclass method appear on an overriding method in a subclass.

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface RetryableOperation {
}

class BaseWorker {
    @RetryableOperation
    public void execute() {
    }
}

class FastWorker extends BaseWorker {
    @Override
    public void execute() {
    }
}
```

`FastWorker.execute()` does not automatically carry `@RetryableOperation`. `@Inherited` does not solve this case either because it applies only to annotations on class declarations, not methods.

A scanner wanting to recognize annotations on overridden methods may need to:

1. Find the corresponding method on the current class.
2. Traverse superclasses to locate methods with matching signatures.
3. Traverse interfaces if the contract requires it.
4. Read annotations at each location according to defined precedence rules.

That is scanner logic in the application or framework, not Java's default annotation inheritance.

## 9. Reflection and Annotation Processing Have Different Observation Scopes

There are two common ways to process annotations:

- **Runtime reflection:** the application runs and reads metadata from compiled classes.
- **Compile-time annotation processing:** processors read the program model during compilation to validate or generate code/resources.

Reflection uses `AnnotatedElement`, `Class`, `Method`, `Field`, and related APIs. Annotation processors typically use `javax.annotation.processing` together with `javax.lang.model` to work with elements and type mirrors.

### 9.1. Reflection Fits When Behavior Must Be Decided at Runtime

For example, frameworks scanning classes for handlers, routes, or configuration. If metadata must exist at runtime, retention must permit reflection access.

### 9.2. Annotation Processors Fit Early Validation

Processors can catch misplaced annotations, missing attributes required by convention, or invalid metadata combinations right during the build. Processors can also generate registries or adapter code to avoid reflection scanning at runtime.

Annotation processors do not automatically inherit annotations per `@Inherited`. If a processor wants to traverse superclasses or interfaces to aggregate metadata, it must implement that algorithm using the model API.

## 10. Frameworks Can Apply Custom Metadata Rules

A framework may provide concepts such as composed annotations, meta-annotations, aliases, merged annotations, or hierarchy searches. Such features can look up annotations on superclasses, interfaces, overridden methods, or nested annotations more broadly than basic Java reflection.

For example, a web framework might define a custom annotation meta-annotated with a route annotation; a dependency injection framework might read annotations on constructors or fields; a transaction framework might look up metadata using custom rules.

When using a framework:

- Read the scanner API documentation carefully.
- Distinguish Java's `getAnnotation` from the framework's merged-metadata APIs.
- Check how the framework handles interfaces, superclasses, method overrides, and meta-annotations.
- Do not assume two frameworks share the same precedence order or merging rules.
- Write tests for the exact framework version in use.

If a framework finds an annotation on an interface whereas `Class.getAnnotation` does not return it, that is likely custom scanner behavior, not Java violating `@Inherited` rules.

## 11. Limits of Repeatable and Inherited Metadata

Both features help organize metadata, yet do not create a general-purpose configuration inheritance or merging system.

### 11.1. Annotation Elements Have Restricted Types

Annotation values cannot be arbitrary Java objects. Element types are limited to types allowed by Java such as primitives, `String`, `Class`, enums, annotations, and arrays of those valid types.

You cannot declare an element of type `List<String>`, `Map<String, String>`, or an arbitrary domain object. If metadata needs complex structure, you can use multiple repeatable annotations, configuration files, or a separate registry.

### 11.2. Annotations Are Not a Source of Dynamic State

Annotation values are fixed in source or bytecode. They do not automatically update with databases, user permissions, or runtime configuration. If dynamic metadata is needed, use appropriate configuration or services.

### 11.3. No Default Merging Mechanism

Java does not automatically combine annotations from superclasses, interfaces, methods, and subclasses into a single configuration. `@Inherited` only adjusts superclass lookup for class annotations; `@Repeatable` only permits multiple annotations of the same type at one location.

If merging is needed, define:

- Which sources are read.
- Precedence order among classes, interfaces, methods, and packages.
- Whether subclass annotations replace or supplement superclass metadata.
- How duplicate values are handled.
- How removed or disabled values are represented.
- How tests verify behavior when hierarchies change.

### 11.4. Do Not Use `@Inherited` on Every Annotation

An annotation like `@DocumentationOwner` may carry meaning specific to each individual class. If inherited automatically, subclasses could be assigned the wrong owner. Security configuration annotations also require considering whether subclasses truly ought to inherit the superclass policy.

Use `@Inherited` only when the true business semantics are: if a subclass does not declare that annotation, metadata from the superclass is still considered present.

## 12. Example Testing Inheritance Cases

You can write reflection tests to confirm behavior rather than relying on intuition.

```java
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface ComponentMarker {
    String value();
}

@ComponentMarker("base")
class BaseComponent {
}

class ChildComponent extends BaseComponent {
}

@ComponentMarker("child")
class OverriddenComponent extends BaseComponent {
}
```

Verification:

```java
assert BaseComponent.class
    .getDeclaredAnnotation(ComponentMarker.class) != null;

assert ChildComponent.class
    .getAnnotation(ComponentMarker.class) != null;

assert ChildComponent.class
    .getDeclaredAnnotation(ComponentMarker.class) == null;

assert "child".equals(
    OverriddenComponent.class
        .getAnnotation(ComponentMarker.class)
        .value()
);
```

The assertions demonstrate:

- The superclass declares the annotation directly.
- The subclass can see the parent annotation via `getAnnotation`.
- `getDeclaredAnnotation` only sees direct declarations and thus returns `null` on the subclass.
- When the subclass declares its own annotation, the lookup reflects the subclass's annotation rather than automatically accumulating the superclass's value.

For repeatable annotations, add tests for `getDeclaredAnnotationsByType`, `getAnnotationsByType`, the container, and cases where a subclass declares its own annotations.

## 13. Summary Table: Repeatable, Inherited, and Propagation

| Mechanism | What it solves | What it does not do automatically |
| --- | --- | --- |
| `@Repeatable` | Allows multiple annotations of the same type at one location via a container | Does not inherit annotations from superclasses or interfaces. |
| Container annotation | Represents a group of repeated annotations | Does not automatically merge metadata across multiple locations. |
| `@Inherited` | Enables looking up class annotations via superclasses | Does not apply to interfaces, overridden methods, fields, or parameters. |
| `@Target` | Restricts locations where annotations can be attached | Does not cause metadata to propagate to other locations. |
| `@Retention` | Governs whether metadata persists to source, class, or runtime | Does not determine whether annotations are inherited or repeatable. |
| Reflection `getAnnotationsByType` | Unpacks containers and applies inheritance where supported | Does not traverse all interfaces or merge according to framework rules. |
| Framework metadata scanner | May provide custom hierarchy search and merging | Not synonymous with Java semantics; depends on framework and version. |

## 14. Safe Annotation Design Process

When creating annotations for frameworks or applications, decide in order:

1. **Define metadata meaning:** does the annotation mark a class, method, field, or type use?
2. **Choose `@Target`:** allow only locations that are genuinely meaningful.
3. **Choose `@Retention`:** `SOURCE`, `CLASS`, or `RUNTIME` depending on where metadata needs to be read.
4. **Determine repeatability:** if repeatable, design the container and verify compatibility.
5. **Determine inheritability:** use `@Inherited` only if superclass semantics fit the domain.
6. **Specify subclass behavior:** does a separate annotation replace, or does the system need to merge? If merging, write an explicit algorithm.
7. **Choose the reading API:** `getDeclaredAnnotationsByType` or `getAnnotationsByType` depending on whether direct metadata or superclass-effective metadata is needed.
8. **Check interfaces and methods:** if metadata needs to be looked up at those locations, implement an explicit scanner.
9. **Test bytecode/reflection/processor:** confirm metadata persists and is read according to the contract.
10. **Document framework behavior:** distinguish Java rules from library extensions.

## 15. Common Misconceptions

| Misconception | More accurate understanding |
| --- | --- |
| `@Repeatable` makes an annotation inherited. | It only allows repetition at one location via a container. |
| `@Inherited` propagates annotations across all type relationships. | It only affects class annotations across superclasses during reflection lookup. |
| Annotations on an interface automatically appear on implementing classes. | Java `@Inherited` does not look up through interfaces. |
| Annotations on a superclass method appear on overriding methods. | Method annotations are not inherited via `@Inherited`. |
| `getAnnotations()` and `getDeclaredAnnotations()` are identical. | One API may include inherited annotations; the other returns only direct declarations. |
| `getAnnotation()` returns all annotations inside a container. | Use `getAnnotationsByType()` to unpack repeatable containers. |
| Repeatable annotations automatically accumulate from superclass and subclass. | Java defines no such list-merging behavior. |
| `@Target(TYPE)` makes an annotation automatically apply to class methods. | Target only permits placement locations; it creates no propagation. |
| A framework finding an annotation means Java reflection finds it too. | Frameworks may use custom hierarchy scanners or merged metadata. |

## Conclusion

`@Repeatable` allows declaring multiple annotations of the same type at one location through a container; `getAnnotationsByType` and `getDeclaredAnnotationsByType` are the right APIs to read them. `@Inherited` only makes class annotations visible through the superclass chain under reflection rules, without propagating across interfaces, overridden methods, fields, or parameters.

`@Target` and `@Retention` further restrict where annotations can be placed and how long metadata persists. Java does not automatically merge annotations across levels or element kinds. If an application needs broader metadata lookup or configuration merging from a hierarchy, you must define an explicit algorithm or use framework APIs with tested contracts. Understanding these boundaries turns annotations into predictable declarative metadata rather than hard-to-control implicit propagation.
