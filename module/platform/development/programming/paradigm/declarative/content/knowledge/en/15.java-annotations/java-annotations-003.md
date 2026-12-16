# Target, Retention, and the Scope Where Annotations Can Be Observed

Java annotations are metadata attached to declarations or type-use locations. An annotation can describe a class as a REST controller, a method needing permission checks, a field mapped to a database column, a parameter that must not be null, or a configuration component needing framework processing.

Annotations help express intent declaratively: the author attaches metadata in the right place, while the compiler, annotation processor, library, or framework reads the metadata and decides how to handle it. However, not every annotation can be placed everywhere, and not every annotation still exists to be read at runtime.

Two meta-annotations govern most of this contract:

- **@Target:** which kinds of locations in source code an annotation is allowed to appear on.
- **@Retention:** up to which stage an annotation is retained and which tools can observe it.

To use annotations properly, you must distinguish declaration positions from type-use positions, when the compiler discards an annotation versus writes it into a class file, readability via reflection, and the dedicated mechanisms of annotation processors.

## 1. Annotations Are Metadata and Do Not Create Behavior Themselves

Annotation declaration:

~~~java
public @interface Audited {
    String value();
}
~~~

The snippet above defines an annotation named Audited with one element named value. It does not automatically write logs, open transactions, or check permissions. For an annotation to have an effect, another component must read and interpret that metadata.

For example:

~~~java
@Audited("customer-update")
public void updateCustomer(Customer customer) {
    // Update customer
}
~~~

A framework can find methods bearing Audited, create interceptors, or register them in an audit system. An annotation processor can read the annotation during compilation and generate code. If no compiler rule, processor, library, or framework observes the annotation, it remains mere metadata.

This connects directly to declarative programming: annotations describe properties or intent of the program, while the metadata-consuming mechanism determines concrete behavior.

## 2. @Target Restricts Allowed Annotation Locations

### Declaring Target

@Target takes one or more ElementType values:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

@Target({
    ElementType.TYPE,
    ElementType.METHOD,
    ElementType.FIELD,
    ElementType.PARAMETER
})
@Retention(RetentionPolicy.RUNTIME)
public @interface Audited {
    String value() default "";
}
~~~

The Audited annotation in the example above can be attached to type, method, field, and parameter declarations. Placing it in a location not in the target list causes the compiler to report an error.

### ElementType Values

| ElementType | Applicable location | Typical scope |
|---|---|---|
| TYPE | Class, interface, enum, or record declaration | Metadata describing a type |
| FIELD | Field declaration, including enum constants | Mapping or validation for a field |
| METHOD | Method declaration | Override, transaction, or routing |
| PARAMETER | Method or constructor parameter declaration | Parameter validation or binding |
| CONSTRUCTOR | Constructor declaration | Dependency injection or factory metadata |
| LOCAL_VARIABLE | Local variable declaration | SuppressWarnings for a variable |
| ANNOTATION_TYPE | Annotation interface declaration | Meta-annotation on another annotation |
| PACKAGE | Package declaration, typically in package-info.java | Package-level metadata |
| TYPE_PARAMETER | Generic type parameter declaration | Metadata on T in Box<T> |
| TYPE_USE | Location where a type is used | Metadata on String in List<String> |
| MODULE | Module declaration | Metadata in module-info.java |
| RECORD_COMPONENT | Record component | Metadata on a record component name |

TYPE_PARAMETER and TYPE_USE are not synonymous. One marks a generic type parameter declaration; the other marks a use of a type. Distinguishing these two positions is especially important for annotations used in nullness, taint analysis, or type checking.

TYPE_PARAMETER and TYPE_USE were introduced in Java 8; MODULE in Java 9; RECORD_COMPONENT in Java 16. When a library supports multiple Java versions, consider minimum source/target and runtime versions before using newer ElementType values.

### An Annotation Can Have Multiple Targets

If an annotation is validly used in several locations, list all of them:

~~~java
@Target({
    ElementType.TYPE,
    ElementType.METHOD,
    ElementType.FIELD
})
public @interface FeatureBoundary {
}
~~~

The target list is the annotation's contract. Do not include every ElementType just for convenience; restricting targets helps the compiler catch misplaced annotations and clarifies metadata meaning.

### What Does Omitting @Target Mean?

If an annotation interface has no @Target, the annotation can be used in declaration contexts under Java rules, though it does not automatically become valid for all type-use contexts. For example, one cannot infer that an annotation without a declared target is automatically valid on the element type String inside List<String>.

If you want an annotation to be used only as a nested element inside another annotation's value, you can declare @Target({}). An empty target prevents attaching that annotation directly to declarations or type-uses in source code.

Example of a nested annotation:

~~~java
@Target({})
@Retention(RetentionPolicy.RUNTIME)
public @interface Range {
    int min();
    int max();
}

@Target(ElementType.FIELD)
@Retention(RetentionPolicy.RUNTIME)
public @interface ValidatedBy {
    Range range();
}

class Product {
    @ValidatedBy(range = @Range(min = 1, max = 100))
    int quantity;
}
~~~

Range is used as a member value of ValidatedBy, not attached independently onto a field.

## 3. Declaration Annotations and Type-Use Annotations

### Annotations on Declarations

Declaration annotations describe declarations themselves such as a class, method, field, parameter, or constructor:

~~~java
@Entity
class Customer {
    @Column(name = "display_name")
    private String displayName;

    @Transactional
    public void rename(String newName) {
        this.displayName = newName;
    }
}
~~~

Here Entity describes the class, Column describes the field, and Transactional describes the method. An ORM framework or transaction manager can read that metadata to configure mappings or method invocation behavior.

### Type-Use Annotations

TYPE_USE allows attaching an annotation wherever a type is used, including generic arguments, return types, array types, or casts:

~~~java
@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.RUNTIME)
@interface NonNull {
}

class Directory {
    List<@NonNull String> names;

    @NonNull String findName() {
        return "Lan";
    }
}
~~~

The NonNull annotation attaches to the String type at the generic argument position. It does not automatically make the JVM check for null. Static analysis tools or frameworks must read and interpret the annotation to emit warnings or checks.

### Type Parameter Annotations

TYPE_PARAMETER marks a type parameter declaration:

~~~java
@Target(ElementType.TYPE_PARAMETER)
@Retention(RetentionPolicy.RUNTIME)
@interface ImmutableTypeParameter {
}

class Box<@ImmutableTypeParameter T> {
    private final T value;

    Box(T value) {
        this.value = value;
    }
}
~~~

The annotation here attaches to the declaration of T. If you want to mark a use of type T in a field or method, that is a type-use position and requires the corresponding target.

### Why Does Reflection Need Different APIs?

Annotations on a field declaration are read via Field:

~~~java
Field field = Customer.class.getDeclaredField("displayName");
Column column = field.getAnnotation(Column.class);
~~~

Annotations attached to a generic type inside a field are read via AnnotatedType:

~~~java
Field field = Directory.class.getDeclaredField("names");
AnnotatedParameterizedType parameterized =
    (AnnotatedParameterizedType) field.getAnnotatedType();

AnnotatedType elementType =
    parameterized.getAnnotatedActualTypeArguments()[0];

NonNull marker = elementType.getAnnotation(NonNull.class);
~~~

Calling field.getAnnotation(NonNull.class) is not the way to read an annotation placed on a generic argument. Reflection separates declaration metadata from metadata attached to individual type positions.

## 4. @Retention Determines How Long Annotations Are Retained

### Three Retention Policies

@Retention accepts one of three RetentionPolicy values:

| RetentionPolicy | Java source | Class file | Java reflection at runtime |
|---|---|---|---|
| SOURCE | Yes | Annotation not retained | No |
| CLASS | Yes | Yes | Not via standard reflection |
| RUNTIME | Yes | Yes | Readable via reflection |

### SOURCE

Annotations with SOURCE retention are needed only in source code and are discarded from class files after compilation:

~~~java
@Target(ElementType.METHOD)
@Retention(RetentionPolicy.SOURCE)
public @interface GenerateTrace {
}
~~~

This fits metadata meant for the compiler or source-processing tools. For instance, Override has SOURCE retention: the compiler checks whether the method actually overrides a superclass/interface method; runtime does not need to read that annotation.

Annotation processors running during compilation can still observe annotations attached to source elements. SOURCE means metadata is not saved into the class file for subsequent stages, not that the compiler or processors cannot see it during compilation.

### CLASS

CLASS is the default retention if an annotation interface does not declare Retention:

~~~java
@Target(ElementType.TYPE)
public @interface InternalModel {
}
~~~

InternalModel is kept in the class file but is not exposed by Java reflection as a runtime annotation. This policy is useful when bytecode-processing tools need to read metadata after compilation without the application querying it via reflection.

A bytecode scanner can read CLASS annotations using a class-file reading library like ASM. In class files, runtime-visible and runtime-invisible annotations are stored in different attributes. The word invisible refers to runtime reflection, not that metadata disappears from bytecode.

### RUNTIME

RUNTIME retains annotations in class files and allows reflection to read them at runtime:

~~~java
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
public @interface ApiResource {
    String path();
}
~~~

Usage:

~~~java
@ApiResource(path = "/customers")
class CustomerController {
}
~~~

Reading via reflection:

~~~java
ApiResource metadata =
    CustomerController.class.getAnnotation(ApiResource.class);

if (metadata != null) {
    System.out.println(metadata.path());
}
~~~

Frameworks can scan the classpath or modules, find classes bearing ApiResource, and register endpoints. If retention is SOURCE or CLASS, the reflection call above does not return a runtime annotation.

### What Does Omitting @Retention Mean?

If Retention is omitted, the default policy is CLASS. This is easily overlooked: the annotation is visible in source and may exist in the class file, yet getAnnotation at runtime cannot read it.

When designing annotations for a framework needing reflection, you must declare Retention(RetentionPolicy.RUNTIME) explicitly.

## 5. Target and Retention Are Two Independent Axes

Target answers "where can it be attached?", while Retention answers "until when is it kept?". The two policies do not substitute for each other.

| Example | Target | Retention | Meaning |
|---|---|---|---|
| Override | METHOD | SOURCE | Compiler checks override relationship |
| Deprecated | Multiple declaration/type-use contexts per API | RUNTIME | Metadata readable at runtime and by tools |
| Annotation for bytecode analyzer | e.g., METHOD, TYPE_USE | CLASS | Keeps metadata in class files for tools |
| Annotation for reflection framework | e.g., TYPE, METHOD | RUNTIME | Framework finds and processes when app runs |

An annotation can have the right target yet the wrong retention for its consumer. For example, a framework needs to scan methods via reflection, while the annotation uses CLASS: the code compiles, yet the framework finds no metadata.

Conversely, a RUNTIME annotation is still invalid if attached to a location disallowed by its target. The compiler checks target independently of retention.

## 6. Annotation Processors Observe Metadata at Compile Time

An annotation processor is a component running inside the Java compiler to read program structure and optionally generate additional sources or resources. Processors typically use APIs in javax.annotation.processing and javax.lang.model.

### How Do Processors Receive Annotations?

A processor typically:

- Declares the annotation types it supports.
- Declares the Java source version.
- Receives the set of Elements carrying annotations in each processing round.
- Reads AnnotationMirrors and member values.
- Checks rules, emits diagnostics, or generates sources/resources.

Skeleton processor example:

~~~java
@SupportedAnnotationTypes("com.example.ApiResource")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public final class ApiResourceProcessor extends AbstractProcessor {
    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment roundEnv) {

        for (Element element :
                roundEnv.getElementsAnnotatedWith(ApiResource.class)) {
            processingEnv.getMessager().printMessage(
                Diagnostic.Kind.NOTE,
                "Found API resource: " + element,
                element
            );
        }
        return false;
    }
}
~~~

This is an illustrative skeleton. For a processor to actually run, it must be registered via a discovery mechanism or specified to the compiler and packaged properly.

### SOURCE Remains Useful for Processors

Processors running during compilation can read annotations on source elements, including annotations with SOURCE retention. Once compilation finishes, that metadata is no longer in the class file.

If a processor needs to analyze a precompiled dependency on the classpath, it can only read metadata still stored in the class file; SOURCE annotations were discarded and are no longer available to read from that dependency.

### Processors Are Not Like Reflection

| Characteristic | Annotation processor | Reflection |
|---|---|---|
| Timing | Compile time | Runtime |
| Input | Source model and classpath model | Loaded class/method/field |
| Typical APIs | Element, TypeElement, AnnotationMirror | Class, Method, Field, AnnotatedType |
| SOURCE retention | Readable from source being compiled | No |
| Can generate code | Yes | Not reflection's goal |
| Errors detected | Can fail the build | Often detected at runtime or during framework scan |

Choose a processor when you want to validate or generate code during the build. Choose reflection when a framework needs to read metadata from loaded classes at runtime.

## 7. Observation Scope via Reflection

### Declaration APIs

Common APIs:

~~~java
Class<?> type = CustomerController.class;

ApiResource direct = type.getDeclaredAnnotation(ApiResource.class);
ApiResource visible = type.getAnnotation(ApiResource.class);
Annotation[] directAnnotations = type.getDeclaredAnnotations();
Annotation[] annotations = type.getAnnotations();
~~~

- getDeclaredAnnotation searches only for annotations attached directly to the element.
- getAnnotation may consider inheritance rules for annotation types bearing Inherited on classes.
- getDeclaredAnnotations returns directly declared annotations.
- getAnnotations returns annotations the API considers present, including inherited annotations according to Java rules.

For methods and fields, reflection does not apply Inherited the way classes can inherit annotations from a superclass.

### Package Annotations

Annotations on a package are typically declared in package-info.java:

~~~java
@PackageMarker
package com.example.customer;
~~~

Reading:

~~~java
Package packageInfo = Customer.class.getPackage();
PackageMarker marker =
    packageInfo.getAnnotation(PackageMarker.class);
~~~

The annotation needs an appropriate retention if it is to be read at runtime. Package annotations are not automatically attached to every class in the package.

### Module Annotations

Module annotations are placed in module-info.java with target MODULE. When reading metadata of a loaded module is needed, the Module API can be used:

~~~java
Module module = Customer.class.getModule();
ModuleMarker marker = module.getAnnotation(ModuleMarker.class);
~~~

Whether a module is loaded and visible also depends on module layer and class loader configuration.

### Constructors and Parameters

Annotations on constructors, method parameters, and fields have corresponding reflection APIs:

~~~java
Constructor<?> constructor =
    CustomerService.class.getDeclaredConstructor(String.class);

Parameter parameter = constructor.getParameters()[0];
ParameterMarker marker =
    parameter.getAnnotation(ParameterMarker.class);
~~~

If an annotation is attached to the parameter's type, read parameter.getAnnotatedType() instead of reading only the parameter's declaration annotations.

## 8. @Inherited Applies Only to Class Annotations Under a Narrow Rule

Inherited is a meta-annotation instructing Java reflection to treat that annotation type as inherited from a superclass when querying a class. It does not mean every subclass automatically receives every annotation of the superclass.

For example:

~~~java
@Inherited
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@interface AuditableType {
}

@AuditableType
class BaseEntity {
}

class CustomerEntity extends BaseEntity {
}
~~~

With CustomerEntity.class.getAnnotation(AuditableType.class), reflection can return the annotation inherited from BaseEntity.

### What @Inherited Does Not Do

- Does not apply to annotations on methods, fields, constructors, or parameters.
- Does not inherit annotations from interfaces that a class implements.
- Does not copy annotations into the subclass's source code or class file.
- Does not make SOURCE or CLASS annotations readable via reflection.

If a class implements an annotated interface, Inherited does not cause that annotation to automatically appear on the class. A framework must traverse the interface hierarchy itself if that is a rule the framework wants to support.

### getAnnotation and getDeclaredAnnotation

In the example above:

- CustomerEntity.class.getAnnotation(AuditableType.class) can return the inherited annotation.
- CustomerEntity.class.getDeclaredAnnotation(AuditableType.class) returns null because the subclass does not declare it directly.

This distinction matters when a framework wants to separate metadata declared on the current class from effective metadata due to inheritance.

## 9. @Repeatable Allows Repeating Annotations

By default, an annotation type cannot be repeated multiple times on the same declaration/type-use in the usual way. If you want to declare multiple values, use Repeatable and a container annotation.

The container must have a value element returning an array of the repeatable annotation. The container's target must be compatible with the component annotation's target, and the container's retention cannot be shorter than the component annotation's retention. The compiler validates these structural requirements at compile time.

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@Repeatable(Roles.class)
@interface Role {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Roles {
    Role[] value();
}

@Role("reader")
@Role("editor")
class ReportService {
}
~~~

Reading all values:

~~~java
Role[] roles = ReportService.class.getAnnotationsByType(Role.class);

for (Role role : roles) {
    System.out.println(role.value());
}
~~~

getAnnotationsByType can unpack the container and return the repeated annotations as an array. getAnnotation(Role.class) is not the right API for retrieving the full set of repeated values.

When using getDeclaredAnnotationsByType, only annotations declared directly on the current element are retrieved, following the API's rules.

## 10. Meta-Annotations Define the Contract of Other Annotations

A meta-annotation is an annotation attached to an annotation interface to describe how that annotation is used or processed.

Common meta-annotations:

| Meta-annotation | Role |
|---|---|
| Target | Restricts locations where the annotation can be attached |
| Retention | Selects how long metadata is retained |
| Documented | Instructs Javadoc to include the annotation in API docs |
| Inherited | Allows reflection to inherit class annotations from superclasses |
| Repeatable | Declares the container annotation enabling repetition |

For example:

~~~java
@Documented
@Inherited
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
public @interface DomainAggregate {
    String value();
}
~~~

The DomainAggregate annotation is published in Javadoc, can be inherited by reflection across the class hierarchy, and can be read at runtime. These properties are independent: Documented does not keep an annotation at runtime, and Inherited does not broaden the target.

## 11. Record Components and Annotation Propagation

Record components have their own target, RECORD_COMPONENT:

~~~java
@Target(ElementType.RECORD_COMPONENT)
@Retention(RetentionPolicy.RUNTIME)
@interface CsvColumn {
    String value();
}

record CustomerRow(
    @CsvColumn("customer_name") String name,
    @CsvColumn("customer_age") int age
) {
}
~~~

Reading annotations directly from a record component:

~~~java
RecordComponent component =
    CustomerRow.class.getRecordComponents()[0];

CsvColumn column = component.getAnnotation(CsvColumn.class);
~~~

A record also generates a field, an accessor, and a canonical constructor. Annotations on a component can propagate to corresponding generated members when the annotation's target permits those locations. Therefore, when reading metadata, determine whether the consumer reads the record component, field, accessor, or parameter; do not assume every API returns the same result.

For example, if an annotation is designed to be used on record components and accessors, its target should list both:

~~~java
@Target({
    ElementType.RECORD_COMPONENT,
    ElementType.METHOD
})
@Retention(RetentionPolicy.RUNTIME)
@interface ExposedName {
    String value();
}
~~~

Propagation rules and generated members depend on target types and specific record declarations. Tests should verify the exact location the framework intends to read.

## 12. Choosing Target and Retention Based on the Consumer

Start with the question: who will read the annotation and at what stage?

| Consumer | Target to consider | Usually appropriate retention |
|---|---|---|
| Compiler checking override relationships | METHOD | SOURCE |
| Annotation processor reading source and generating code | Suitable declaration/type-use | SOURCE if only source needed; CLASS if metadata must remain on compiled dependencies |
| Bytecode analyzer | Target matching elements to analyze | CLASS or RUNTIME |
| Framework scanning classes via reflection | Usually TYPE, METHOD, FIELD, PARAMETER | RUNTIME |
| Framework reading generic type-use via reflection | TYPE_USE | RUNTIME |
| Javadoc publishing metadata | Appropriate target | Documented; retention chosen independently per other consumers |

Do not choose RUNTIME out of habit if the annotation only serves compile-time needs. Keeping all metadata until runtime can increase class-file data and introduce extra contracts to maintain. Conversely, choosing SOURCE for an annotation a framework needs via reflection will prevent the framework from finding it.

## 13. Limitations to Remember When Designing Annotations

### Annotation Members Have Restricted Types

The return type of an annotation element can only be:

- Primitive types.
- String.
- Class or class literals.
- Enum.
- Another annotation type.
- Arrays of the valid types mentioned above.

You cannot declare an annotation element of an arbitrary type like List<String>, Map, or a custom business object.

For example:

~~~java
@interface Endpoint {
    String path();
    HttpMethod method() default HttpMethod.GET;
    Class<?> handler();
    String[] tags() default {};
}
~~~

Annotation values must be constant values under Java rules, class literals, enum constants, nested annotations, or arrays of valid values. You cannot call a runtime function to compute an annotation value.

### Annotations Do Not Enforce Business Rules Automatically

NonNull does not automatically prevent null from entering a field. Role("admin") does not automatically verify a user has admin permissions. Transactional does not automatically open a transaction without framework or interceptor support.

Annotations describe metadata; consumers must define how to validate and process it. For critical rules, test both the annotation and the enforcing component.

### Retention Is Not Access Permission

A RUNTIME annotation can be read by reflection if the class and module are suitably loaded and visible. That does not mean every class loader or module can access every class. Java module access, class loader isolation, and framework scanning can still limit discoverability.

## 14. Testing Annotations According to Observation Timing

An annotation should have tests for each key contract: allowed locations, retention duration, and how the consumer reads it.

### Testing Target at Compile Time

Create a valid code snippet and an invalid code snippet:

- Attach the annotation to locations listed in Target: must compile successfully.
- Attach the annotation to unlisted locations: the compiler must report an error.
- For TYPE_USE, test generic arguments, return types, or array types if those cases should be supported.
- For TYPE_PARAMETER, test type parameter declarations separately.

This tests the compiler contract. A runtime test cannot substitute because invalid target code typically fails to compile.

### Testing Retention with Reflection

Create three test annotations with identical targets but different retention policies:

~~~java
@Retention(RetentionPolicy.SOURCE)
@Target(ElementType.TYPE)
@interface SourceTag {}

@Retention(RetentionPolicy.CLASS)
@Target(ElementType.TYPE)
@interface ClassTag {}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface RuntimeTag {}

@SourceTag
@ClassTag
@RuntimeTag
class TaggedType {}
~~~

Expected outcomes:

- TaggedType.class.getAnnotation(SourceTag.class) returns null.
- TaggedType.class.getAnnotation(ClassTag.class) returns null.
- TaggedType.class.getAnnotation(RuntimeTag.class) returns the annotation.

To verify CLASS remains in bytecode, use a class-file reader or bytecode library. Do not use reflection to conclude a CLASS annotation was removed from the file.

### Testing Annotation Processors

Compile a source fixture containing annotations and confirm the processor:

- Picks up the right elements.
- Reads the right annotation values.
- Emits accurate diagnostics when metadata is invalid.
- Generates files with the right names/contents if the processor generates code.
- Does not generate duplicate files across multiple processing rounds.

Have separate tests for annotations in source and annotations in compiled dependencies if the processor supports both.

### Testing Inheritance and Repetition

For Inherited, test:

- Annotation directly present on the superclass.
- Subclass without declaring the annotation.
- Interface with the annotation while the class only implements the interface.
- Comparing getAnnotation and getDeclaredAnnotation.

For Repeatable, test the count and order of values via getAnnotationsByType and getDeclaredAnnotationsByType.

### Testing Type-Use

If a framework reads annotations on generic arguments, tests must use getAnnotatedType() and subtypes such as AnnotatedParameterizedType, not just getAnnotation() on Field.

For records, test RecordComponent and the generated members that the framework actually consumes.

## 15. Putting It Together: Annotation for Service Configuration

Suppose an internal framework needs to mark classes holding service configuration:

~~~java
@Documented
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
public @interface ConfigSection {
    String prefix();
}

@ConfigSection(prefix = "payment")
public class PaymentConfig {
    private Duration timeout;
    private int maxAttempts;
}
~~~

The framework can scan the classpath for classes bearing ConfigSection, read prefix, and bind the corresponding configuration keys. Because the consumer runs at application startup and uses reflection, the annotation requires RUNTIME.

If you only want to validate class structure at compile time and generate metadata into sources/resources, you can design a processor using a SOURCE annotation. If you want a tool to analyze bytecode after building, CLASS may suffice.

The target contract should also be specific: ConfigSection is only meaningful on class/type declarations. Attaching it to a method or field will make the compiler report an error rather than letting the framework process an undefined location.

## 16. Common Misconceptions

**"Omitting @Target lets an annotation be used everywhere."** Incorrect. By default it applies to declaration contexts per Java rules, without automatically including all type-use contexts.

**"Omitting @Retention lets an annotation be read by reflection."** Incorrect. Default retention is CLASS; standard reflection cannot read that annotation.

**"CLASS means the annotation is completely removed by the compiler."** Incorrect. CLASS is retained in the class file, though hidden from runtime Java reflection.

**"SOURCE means annotation processors cannot see it."** Incorrect. Processors can read annotations on source elements during compilation; the annotation simply is not retained in the class file.

**"TYPE_PARAMETER and TYPE_USE are the same."** Incorrect. One marks a generic parameter declaration, while the other marks a type-use position.

**"@Inherited makes a class inherit annotations from interfaces."** Incorrect. It only affects how reflection looks up class annotations from superclasses.

**"getAnnotation always returns all repeated annotations."** Incorrect. Use getAnnotationsByType or the corresponding declared API to read repeatable annotations.

**"Annotations execute behavior themselves."** Incorrect. The compiler, processor, library, or framework must interpret metadata and supply behavior.

**"Annotations on a field and annotations on the field's type are read the same way."** Incorrect. Declaration annotations are read via Field; type-use annotations are read via AnnotatedType.

## 17. Self-Check Questions

1. What two distinct questions do Target and Retention answer?
2. If an annotation does not declare Retention, can reflection read it? Why?
3. When should you choose SOURCE, CLASS, or RUNTIME?
4. Why can an annotation processor read SOURCE during compilation, yet reflection cannot read it at runtime?
5. Distinguish TYPE_PARAMETER from TYPE_USE with a generic example.
6. Why does Field.getAnnotation() not read annotations attached to a generic argument?
7. What does Inherited do and which cases does it not apply to?
8. When is Repeatable needed, and which reflection API reads all values?
9. How do you verify a CLASS annotation still exists in a class file?
10. How must a framework that scans annotations at runtime choose retention and target?

When designing an annotation, start from the consumer and when the consumer needs metadata. Choose a narrow target matching meaningful locations, choose retention matching compile time, bytecode tools, or runtime reflection, and then test the exact observation API. This approach turns annotations into clear declarative contracts between source code and processing tools, rather than decorative labels nobody knows where to read.
