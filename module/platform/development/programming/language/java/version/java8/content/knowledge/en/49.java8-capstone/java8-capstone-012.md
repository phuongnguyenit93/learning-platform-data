# Building Annotations, Reading Metadata, and Checking Type Contracts in Java

## 1. Annotations Are Typed Metadata

Annotations attach strongly typed metadata to declarations or type-use positions in Java. Compilers, annotation processors, frameworks, or programs using reflection can read that metadata to enforce conventions, generate code, wire dependency injection, map data, route requests, or validate constraints.

An annotation **does not alter method behavior or validate data on its own**. For example, a custom `@NonNull` annotation does not prevent `null` automatically; a static analyzer, annotation processor, or runtime validator must interpret and enforce that convention.

This lesson walks through the full workflow:

1. Designing annotations: valid element types, retention, targets, defaults, and repeatable annotations.
2. Reading metadata at runtime via reflection, including generic types and type-use annotations.
3. Checking method and type contracts at runtime.
4. Using an annotation processor to catch invalid declarations at compile time.
5. Choosing the right mechanism and understanding type erasure and module encapsulation limits.

Examples use current annotation and reflection APIs, compatible with Java 8+ for the core APIs. The demo programs were compiled and run on JDK 24. The processor example uses `Set.of`, requiring JDK 9+; all code runs on JDK 17+.

## 2. Declaring Custom Annotations

Basic syntax:

```java
public @interface Audit {
    String value();
    String actor() default "system";
}
```

`@interface` declares an annotation type. Methods inside are **annotation elements**; they take no parameters and declare no `throws` clause. When applying the annotation, callers supply values for required elements:

```java
@Audit(value = "invoice.create", actor = "billing-service")
public void createInvoice() {
    // ...
}
```

If an annotation has a single required element named `value` (or all others have defaults), shorthand syntax works:

```java
@Audit("invoice.create")
public void createInvoice() {
    // ...
}
```

When an element defines a `default`, callers may omit it. Default values come from the annotation definition, not inferred by the compiler from the call site.

### 2.1. Allowed types for annotation elements

Return types of annotation elements are restricted to:

- Primitives: `byte`, `short`, `int`, `long`, `float`, `double`, `char`, `boolean`.
- `String`.
- `Class` or `Class<?>`.
- Enums.
- Another annotation type.
- One-dimensional arrays of the allowed types above.

You cannot use `List<String>`, `Map`, arbitrary generic types, or runtime objects as annotation elements. Annotations are designed as declarative metadata embeddable in class files.

Example:

```java
public @interface Endpoint {
    String path();
    Class<?> handler();
    HttpMethod method() default HttpMethod.GET;
    String[] roles() default {};
}
```

`HttpMethod` must be an enum; `handler` accepts a class literal such as `InvoiceHandler.class`. An annotation element cannot be `new InvoiceHandler()`.

### 2.2. Annotation values must be compile-time constants

Annotation values must be literals, enum constants, class literals, nested annotations, or arrays of valid constant values. You cannot call methods to compute annotation values at runtime.

```java
@Endpoint(
    path = "/invoices",
    handler = InvoiceHandler.class,
    method = HttpMethod.POST,
    roles = {"billing.write", "admin"}
)
class InvoiceController {
}
```

When reading an annotation, if an element has a default, its accessor returns that default. You do not need to check whether the caller explicitly wrote the element if your logic only cares about the effective value.

## 3. Retention: How Long Does Metadata Survive?

`@Retention` determines which stage keeps the annotation:

| Retention | Where It Exists | Runtime Reflection |
| --- | --- | --- |
| `SOURCE` | Source code during compilation | Not readable from compiled classes |
| `CLASS` | Class file | Not returned by standard runtime reflection |
| `RUNTIME` | Class file and runtime | Readable via reflection |

If `@Retention` is omitted, the default is `CLASS`. Declare retention explicitly so consumers know at which phase the annotation can be read.

**`SOURCE`** fits metadata consumed only by the compiler or annotation processors. After compilation, the runtime does not need it.

**`CLASS`** fits metadata stored in bytecode without needing runtime reflection. Bytecode tools can inspect this information.

**`RUNTIME`** is required when frameworks or applications inspect annotations via reflection, such as routing, dependency injection, validation, or serialization.

Do not choose `RUNTIME` out of habit for every annotation. Runtime metadata increases class file size and framework scanning/startup cost; choose according to actual need.

### 3.1. `SOURCE` annotations still work in processors

Annotation processors can read `SOURCE` annotations during processing rounds before compilation finishes. `SOURCE` does not hide annotations from processors; it simply means the metadata need not remain in compiled class files.

Example of a runtime annotation on a field:

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.annotation.ElementType;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.FIELD)
@interface ConfigKey {
    String value();
}
```

## 4. Target: Where Can an Annotation Be Placed?

`@Target` restricts where an annotation may appear. Common `ElementType` values:

| ElementType | Location |
| --- | --- |
| `TYPE` | Class, interface, enum, annotation type |
| `FIELD` | Field, including enum constants |
| `METHOD` | Method |
| `PARAMETER` | Method or constructor parameter |
| `CONSTRUCTOR` | Constructor |
| `LOCAL_VARIABLE` | Local variable |
| `ANNOTATION_TYPE` | Another annotation type |
| `PACKAGE` | Package declaration |
| `MODULE` | Module declaration |
| `TYPE_PARAMETER` | Type parameter declaration, e.g. `<@Marker T>` |
| `TYPE_USE` | Type-use site, including generic arguments, array components, casts, etc. |
| `RECORD_COMPONENT` | Record component (Java 16+) |

Without `@Target`, an annotation is permitted across standard declaration contexts per language rules. For shared annotation APIs, declaring an explicit `@Target` lets the compiler catch misplaced annotations.

### 4.1. Declaration annotations vs. type-use annotations

A declaration annotation describes a declaration:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.FIELD)
@interface Sensitive {
}

class Account {
    @Sensitive
    String accessToken;
}
```

A type-use annotation describes a specific use of a type:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface NonNull {
}

class Account {
    java.util.List<@NonNull String> roles;
}
```

In the second example, `@NonNull` attaches to the `String` element type inside `List`. It does not validate list contents on its own; another tool or runtime check must read the metadata and enforce the rule.

### 4.2. `TYPE_PARAMETER` vs. `TYPE_USE`

```java
@Target(ElementType.TYPE_PARAMETER)
@interface StableTypeParameter {
}

@Target(ElementType.TYPE_USE)
@interface NonNullType {
}

class Box<@StableTypeParameter T> {
    @NonNullType T value;
}
```

`TYPE_PARAMETER` marks the **declaration of type variable `T`**. `TYPE_USE` marks **a site where type `T` is used**. An annotation can support both targets if needed, though avoid merging distinct meanings if consumers must tell them apart.

## 5. Common Meta-Annotations

Meta-annotations are annotations applied to annotation declarations themselves.

### 5.1. `@Documented`

`@Documented` instructs Javadoc to include the annotation in generated API documentation. It is useful when library users should see the annotation in public contracts.

### 5.2. `@Inherited`

`@Inherited` allows a class-level annotation to be inherited when querying subclasses with `getAnnotation()`/`getAnnotations()`.

Critical limitations:

- Applies only to annotations targeting `TYPE`.
- Follows only the superclass chain.
- Never inherits annotations from interfaces.
- Never propagates annotations on methods, fields, parameters, or constructors.
- `getDeclaredAnnotation()` reads only annotations declared directly on the current class.

Do not confuse `@Inherited` with method overriding. When a subclass overrides a method, annotations on the superclass method do not automatically appear on the subclass method.

### 5.3. `@Repeatable`

`@Repeatable` allows applying the same annotation multiple times on one element. A container annotation holding an array of the repeatable annotation must be declared.

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@Repeatable(Labels.class)
@interface Label {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Labels {
    Label[] value();
}

@Label("domain")
@Label("audited")
class InvoiceService {
}
```

The container's target and retention must be compatible with the repeatable annotation; the container must declare a `value()` element returning an array of that annotation.

When reading repeatable annotations, prefer `getAnnotationsByType(Label.class)` or `getDeclaredAnnotationsByType(...)`. Avoid calling only `getAnnotation(Labels.class)`, which depends on how the compiler wrapped multiple occurrences into the container.

### 5.4. `@Native`

`@Native` marks constant fields referenced from native code. It is a specialized annotation for Java/native interop; never use it as a general-purpose constant marker.

## 6. Example 1 — Designing Annotations, Inheritance, and Repeatable Annotations

**AnnotationBasicsDemo.java**

```java
import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Target;
import java.util.Arrays;

@Documented
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Component {
    String value();
}

@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
@Repeatable(Labels.class)
@interface Label {
    String value();
}

@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
@interface Labels {
    Label[] value();
}

@Component("billing")
@Label("domain")
@Label("audited")
class BaseHandler {
}

class ChildHandler extends BaseHandler {
}

public class AnnotationBasicsDemo {
    public static void main(String[] args) {
        Component inherited =
            ChildHandler.class.getAnnotation(Component.class);

        Label[] labels =
            BaseHandler.class.getAnnotationsByType(Label.class);

        System.out.println("inheritedComponent=" + inherited.value());
        System.out.println(
            "repeatableLabels=" +
            Arrays.toString(
                Arrays.stream(labels)
                    .map(Label::value)
                    .toArray(String[]::new)
            )
        );
        System.out.println("labelCount=" + labels.length);
    }
}
```

Run:

```bash
javac AnnotationBasicsDemo.java
java AnnotationBasicsDemo
```

Stdout:

```text
inheritedComponent=billing
repeatableLabels=[domain, audited]
labelCount=2
```

`Component` is found on the subclass because it carries `@Inherited`. Both `Label` annotations are returned as an array in declaration order. Calling `ChildHandler.class.getDeclaredAnnotation(Component.class)` returns `null` because the subclass did not declare it directly.

## 7. Reading Annotations via Reflection

Core reflection APIs live in `java.lang.reflect` and `java.lang.Class`. Many reflective objects implement `AnnotatedElement`, allowing annotation lookup on classes, fields, methods, constructors, parameters, and packages.

| API | Meaning |
| --- | --- |
| `getAnnotation(A.class)` | Reads annotation, including inherited ones per annotation rules |
| `getDeclaredAnnotation(A.class)` | Reads only directly declared annotation |
| `getAnnotations()` | Annotations visible per element rules |
| `getDeclaredAnnotations()` | Directly declared annotations |
| `getAnnotationsByType(A.class)` | Reads repeatable annotations, including through containers |
| `getDeclaredAnnotationsByType(A.class)` | Directly declared repeatable annotations |
| `getDeclaredFields()` | Fields declared directly on the class |
| `getDeclaredMethods()` | Methods declared directly on the class |
| `getDeclaredConstructors()` | Constructors declared directly on the class |

`getFields()` and `getMethods()` include inherited public members; `getDeclaredFields()` and `getDeclaredMethods()` return only members declared directly on the queried class. Choose the API matching the scope your framework needs to scan.

### 7.1. Reading field and method metadata

```java
Field field = Settings.class.getDeclaredField("port");
ConfigKey configKey = field.getAnnotation(ConfigKey.class);

Method method = Settings.class.getDeclaredMethod(
    "endpoints", String.class, int.class
);

System.out.println(configKey.value());
System.out.println(method.getReturnType());
System.out.println(method.getParameterCount());
```

`getReturnType()` returns the raw `Class`. To inspect a generic return type like `List<String>`, use `getGenericReturnType()`.

### 7.2. Example 2 — Reading declaration metadata and generic signatures

**ReflectionMetadataDemo.java**

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.ParameterizedType;
import java.util.Arrays;
import java.util.List;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.FIELD)
@interface SettingKey {
    String value();
}

class AppSettings {
    @SettingKey("http.port")
    private int port = 8080;

    @SettingKey("http.host")
    private String host = "127.0.0.1";

    public List<String> endpoints(String region, int limit) {
        return List.of(region + "-api", region + "-admin")
            .subList(0, Math.min(limit, 2));
    }
}

public class ReflectionMetadataDemo {
    public static void main(String[] args) throws Exception {
        Field port = AppSettings.class.getDeclaredField("port");
        SettingKey key = port.getAnnotation(SettingKey.class);

        Method method = AppSettings.class.getDeclaredMethod(
            "endpoints", String.class, int.class
        );

        System.out.println("fieldKey=" + key.value());
        System.out.println("fieldType=" + port.getType().getTypeName());
        System.out.println("method=" + method.getName());
        System.out.println(
            "returnType=" +
            method.getGenericReturnType().getTypeName()
        );
        System.out.println(
            "returnIsParameterized=" +
            (method.getGenericReturnType() instanceof ParameterizedType)
        );
        System.out.println("parameterCount=" + method.getParameterCount());
        System.out.println(
            "parameterTypes=" +
            Arrays.toString(method.getParameterTypes())
        );
    }
}
```

Run:

```bash
javac ReflectionMetadataDemo.java
java ReflectionMetadataDemo
```

Stdout:

```text
fieldKey=http.port
fieldType=int
method=endpoints
returnType=java.util.List<java.lang.String>
returnIsParameterized=true
parameterCount=2
parameterTypes=[class java.lang.String, int]
```

The method returns `List<String>`, so `getReturnType()` reports only `List.class`, whereas `getGenericReturnType()` preserves the generic signature stored in class-file metadata.

## 8. Reading Generic Types and Understanding Type Erasure

Reflection represents generic signatures via `java.lang.reflect.Type`. Common subtypes:

| `Type` implementation | Example |
| --- | --- |
| `Class<?>` | `String`, `int`, `String[]` |
| `ParameterizedType` | `List<String>`, `Map<String, Integer>` |
| `TypeVariable<?>` | `T` in `class Box<T>` |
| `WildcardType` | `? extends Number`, `? super Integer` |
| `GenericArrayType` | `T[]` when `T` is a type variable |

Example:

```java
Type type = method.getGenericReturnType();

if (type instanceof ParameterizedType) {
    ParameterizedType parameterized = (ParameterizedType) type;
    Type raw = parameterized.getRawType();
    Type[] arguments = parameterized.getActualTypeArguments();

    System.out.println(raw.getTypeName());
    System.out.println(arguments[0].getTypeName());
}
```

Java generics use **type erasure**. At runtime, an instance created via `new ArrayList<String>()` does not carry a separate runtime class `ArrayList<String>`. `getClass()` returns `ArrayList.class`.

However, the compiler records generic declaration signatures in the class file. Reflection can inspect declared signatures of fields, methods, and classes:

- `Field.getGenericType()`
- `Method.getGenericReturnType()`
- `Method.getGenericParameterTypes()`
- `Class.getTypeParameters()`
- `Class.getGenericSuperclass()`
- `Class.getGenericInterfaces()`

You cannot inspect a runtime `List` object alone and prove every element inside matches a declared generic type. To validate elements, iterate and check each value.

`List.class` is a raw class; there is no literal `List<String>.class`. When APIs need a generic type representation, they typically take `Type`, `ParameterizedType`, or use a type-token pattern with an anonymous subclass to capture a generic superclass signature. A type token cannot recover erased type arguments from an arbitrary existing object.

## 9. Type-Use Annotations and `AnnotatedType`

To read annotations placed at a type-use site, use `AnnotatedType` APIs rather than just `Field.getAnnotation(...)`.

Key APIs:

- `Field.getAnnotatedType()`
- `Method.getAnnotatedReturnType()`
- `Method.getAnnotatedParameterTypes()`
- `Method.getAnnotatedReceiverType()`
- `Executable.getAnnotatedExceptionTypes()`
- `Class.getAnnotatedSuperclass()`
- `Class.getAnnotatedInterfaces()`

Specialized subinterfaces include `AnnotatedParameterizedType`, `AnnotatedArrayType`, `AnnotatedTypeVariable`, and `AnnotatedWildcardType`.

### 9.1. Example 3 — Reading annotations on generic arguments and array components

**TypeUseMetadataDemo.java**

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedArrayType;
import java.lang.reflect.AnnotatedParameterizedType;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.Field;
import java.util.List;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface NonNull {
}

class TypedConfig {
    List<@NonNull String> names = List.of("api", "worker");
    @NonNull String[] labels = {"production", "internal"};
}

public class TypeUseMetadataDemo {
    public static void main(String[] args) throws Exception {
        Field names = TypedConfig.class.getDeclaredField("names");

        AnnotatedParameterizedType parameterized =
            (AnnotatedParameterizedType) names.getAnnotatedType();

        AnnotatedType elementType =
            parameterized.getAnnotatedActualTypeArguments()[0];

        Field labels = TypedConfig.class.getDeclaredField("labels");

        AnnotatedArrayType arrayType =
            (AnnotatedArrayType) labels.getAnnotatedType();

        AnnotatedType componentType =
            arrayType.getAnnotatedGenericComponentType();

        System.out.println(
            "genericElementIsNonNull=" +
            elementType.isAnnotationPresent(NonNull.class)
        );
        System.out.println(
            "arrayComponentIsNonNull=" +
            componentType.isAnnotationPresent(NonNull.class)
        );
        System.out.println(
            "genericType=" + names.getGenericType().getTypeName()
        );
    }
}
```

Run:

```bash
javac TypeUseMetadataDemo.java
java TypeUseMetadataDemo
```

Stdout:

```text
genericElementIsNonNull=true
arrayComponentIsNonNull=true
genericType=java.util.List<java.lang.String>
```

This is purely metadata. `@NonNull` neither makes the compiler reject `null` nor validates items added to the list. Null-safety requires static analysis, an annotation processor, or explicit runtime checks.

## 10. Checking Type Contracts at Runtime

An annotation declares a contract; your program must read and enforce it. For methods, a contract may cover parameter count and types, return type, per-position nullability, generic arguments, required annotations on parameters/return types, or domain rules such as range, format, and permissions.

Distinguish **declared types** from **actual runtime object types**. Reflection inspects parameter and return `Class<?>` types; runtime arguments must be checked explicitly.

### 10.1. Checking type compatibility in the right direction

To test whether an object can be passed to a parameter:

```java
Class<?> parameterType = method.getParameterTypes()[0];
boolean accepts = parameterType.isInstance(argument);
```

If `argument` is `null`, `isInstance(null)` returns `false`; the application must decide whether `null` is permitted. For primitive parameters, reflective invocation unboxes the corresponding wrapper; reject `null` and accept only the matching boxable wrapper.

When checking subtype relationships between two classes, keep the direction of `isAssignableFrom` straight:

```java
boolean acceptsString =
    CharSequence.class.isAssignableFrom(String.class);
```

This checks whether `CharSequence` can accept an instance of `String`. Reversing it as `String.class.isAssignableFrom(CharSequence.class)` is wrong for this intent.

### 10.2. Example 4 — Annotation describing a method contract

The example below checks method signature, runtime arguments, `null` for primitives, and return value type. This is a simple contract using exact signatures; it does not yet validate generic element types or business rules.

**RuntimeContractDemo.java**

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;
import java.util.Arrays;
import java.util.List;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface MethodContract {
    Class<?>[] parameters();
    Class<?> returns();
}

class CatalogService {
    @MethodContract(
        parameters = {String.class, int.class},
        returns = List.class
    )
    public List<String> search(String prefix, int limit) {
        return List.of(prefix + "-one", prefix + "-two")
            .subList(0, Math.min(limit, 2));
    }
}

public class RuntimeContractDemo {
    static Class<?> boxed(Class<?> type) {
        if (!type.isPrimitive()) return type;
        if (type == int.class) return Integer.class;
        if (type == long.class) return Long.class;
        if (type == boolean.class) return Boolean.class;
        if (type == double.class) return Double.class;
        if (type == float.class) return Float.class;
        if (type == short.class) return Short.class;
        if (type == byte.class) return Byte.class;
        if (type == char.class) return Character.class;
        return Void.class;
    }

    static boolean signatureMatches(
        Method method,
        MethodContract contract
    ) {
        return Arrays.equals(
                method.getParameterTypes(),
                contract.parameters()
            )
            && method.getReturnType().equals(contract.returns());
    }

    static boolean argumentsMatch(
        Method method,
        Object[] args
    ) {
        Class<?>[] parameters = method.getParameterTypes();

        if (args == null) args = new Object[0];
        if (parameters.length != args.length) return false;

        for (int i = 0; i < parameters.length; i++) {
            if (args[i] == null) {
                if (parameters[i].isPrimitive()) return false;
            } else if (!boxed(parameters[i]).isInstance(args[i])) {
                return false;
            }
        }
        return true;
    }

    static Object invokeChecked(
        Object target,
        Method method,
        Object[] args
    ) throws Exception {
        MethodContract contract =
            method.getAnnotation(MethodContract.class);

        if (contract == null
                || !signatureMatches(method, contract)) {
            throw new IllegalStateException("method contract mismatch");
        }

        if (!argumentsMatch(method, args)) {
            throw new IllegalArgumentException("argument contract mismatch");
        }

        Object result = method.invoke(target, args);

        if (result != null
                && !boxed(contract.returns()).isInstance(result)) {
            throw new IllegalStateException("return contract mismatch");
        }

        return result;
    }

    public static void main(String[] args) throws Exception {
        CatalogService service = new CatalogService();

        Method method = CatalogService.class.getMethod(
            "search", String.class, int.class
        );

        MethodContract contract =
            method.getAnnotation(MethodContract.class);

        Object result = invokeChecked(
            service, method, new Object[] {"java", 2}
        );

        System.out.println(
            "signatureContractValid=" +
            signatureMatches(method, contract)
        );
        System.out.println(
            "validArgumentsAccepted=" +
            argumentsMatch(method, new Object[] {"java", 2})
        );
        System.out.println(
            "wrongArgumentRejected=" +
            !argumentsMatch(method, new Object[] {"java", "two"})
        );
        System.out.println(
            "nullPrimitiveRejected=" +
            !argumentsMatch(method, new Object[] {"java", null})
        );
        System.out.println(
            "resultSize=" + ((List<?>) result).size()
        );
    }
}
```

Run:

```bash
javac RuntimeContractDemo.java
java RuntimeContractDemo
```

Stdout:

```text
signatureContractValid=true
validArgumentsAccepted=true
wrongArgumentRejected=true
nullPrimitiveRejected=true
resultSize=2
```

In a real framework, avoid scanning and parsing annotations on every invocation. Read metadata once, cache the parsed contract per `Class`/`Method`, and manage cache invalidation/classloader lifecycles properly. Avoid unbounded strong caches in hot-reloading applications or plugin architectures with separate classloaders.

## 11. Checking Contracts at Compile Time with an Annotation Processor

Runtime validation catches mistakes when the application runs or a method is invoked. Certain rules can be caught earlier during compilation:

- Annotated fields must declare explicit generic types rather than raw `List`.
- Annotations may only sit on methods with specific modifiers.
- Annotated methods must return supported types.
- Key names, routes, or schema names must be unique within a module.
- Declarative configurations must adhere to conventions.

An annotation processor implements `javax.annotation.processing.Processor`, typically extending `AbstractProcessor`. It reads annotation metadata through `RoundEnvironment`, inspects types via `TypeMirror`/`TypeElement`, and reports diagnostics through `Messager`.

Processors can emit `Diagnostic.Kind.ERROR` (fails compilation), `WARNING`, or `NOTE`. Use `Types` and `Elements` to compare types through the compiler model rather than parsing source text manually. When generating source or resource files, use `Filer`.

### 11.1. Example 5 — Annotation requiring explicit generic type arguments

This example comprises the annotation, processor, a valid source, and an invalid source. The annotation uses `SOURCE` retention; the processor inspects it during compile rounds.

**RequireTypeArguments.java**

```java
package demo;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.SOURCE)
@Target({ElementType.FIELD, ElementType.PARAMETER})
public @interface RequireTypeArguments {
}
```

**RequireTypeArgumentsProcessor.java**

```java
package demo;

import java.util.Set;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.TypeElement;
import javax.lang.model.type.DeclaredType;
import javax.lang.model.type.TypeKind;
import javax.lang.model.type.TypeMirror;
import javax.lang.model.element.ElementKind;
import javax.tools.Diagnostic;

public final class RequireTypeArgumentsProcessor
        extends AbstractProcessor {

    @Override
    public SourceVersion getSupportedSourceVersion() {
        return SourceVersion.latestSupported();
    }

    @Override
    public Set<String> getSupportedAnnotationTypes() {
        return Set.of("demo.RequireTypeArguments");
    }

    @Override
    public boolean process(
        Set<? extends TypeElement> annotations,
        RoundEnvironment roundEnv
    ) {
        for (Element element :
                roundEnv.getElementsAnnotatedWith(
                    demo.RequireTypeArguments.class
                )) {

            if (element.getKind() != ElementKind.FIELD
                    && element.getKind() != ElementKind.PARAMETER) {
                continue;
            }

            TypeMirror mirror = element.asType();

            if (mirror.getKind() != TypeKind.DECLARED) {
                processingEnv.getMessager().printMessage(
                    Diagnostic.Kind.ERROR,
                    "@RequireTypeArguments needs a declared generic type",
                    element
                );
                continue;
            }

            DeclaredType declared = (DeclaredType) mirror;
            TypeElement declaredElement =
                (TypeElement) declared.asElement();

            int declaredParameters =
                declaredElement.getTypeParameters().size();

            if (declaredParameters == 0
                    || declared.getTypeArguments().size()
                        != declaredParameters) {
                processingEnv.getMessager().printMessage(
                    Diagnostic.Kind.ERROR,
                    "raw or non-generic type: write explicit type arguments",
                    element
                );
            }
        }

        return true;
    }
}
```

**ValidTypedCatalog.java**

```java
package demo;

import java.util.List;

final class ValidTypedCatalog {
    @RequireTypeArguments
    List<String> names;
}
```

**InvalidTypedCatalog.java**

```java
package demo;

import java.util.List;

final class InvalidTypedCatalog {
    @RequireTypeArguments
    List names;
}
```

Compile the annotation and processor first:

```bash
javac -d out RequireTypeArguments.java RequireTypeArgumentsProcessor.java
```

Compile the valid source, specifying the processor explicitly:

```bash
javac -cp out -processorpath out -processor demo.RequireTypeArgumentsProcessor -d out ValidTypedCatalog.java
```

Result:

```text
validGenericAccepted=true
```

Compile the raw-type source:

```bash
javac -cp out -processorpath out -processor demo.RequireTypeArgumentsProcessor -d out InvalidTypedCatalog.java
```

The compiler rejects it with a diagnostic like:

```text
InvalidTypedCatalog.java:7: error: raw or non-generic type: write explicit type arguments
    List names;
         ^
1 error
rawGenericRejected=true
```

The processor illustrates enforcing that annotated declarations use declared generic types with complete type arguments. In a real project, add tests for nested types, wildcards, generic subclasses, type variables, and every allowed declaration kind.

### 11.2. Why specify the processor explicitly?

Use `-processor` and `-processorpath` (or the corresponding processor module path) to declare which processors run. This is explicit, reproducible, and fits modern JDKs; never rely on `javac` auto-discovering processors on the application classpath.

You can package processors into a JAR with a service provider entry in `META-INF/services/javax.annotation.processing.Processor`, while build configurations should still specify the processor path/processor per project policy. Annotation processing can execute across multiple rounds; processors must handle the final round properly and avoid generating duplicate sources.

## 12. Runtime Reflection vs. Compile-Time Processor?

| Criterion | Reflection / Runtime Validator | Annotation Processor |
| --- | --- | --- |
| Timing | At runtime or framework startup | During compilation |
| Available data | Class metadata, runtime objects | Compiler element/type model |
| Checking object values | Can inspect actual instances/arguments | No runtime objects exist |
| Checking source contracts | Limited to compiled metadata | Suits declaration/type rules |
| Error outcome | Runtime exception / validation failure | Compile error / warning |
| Cost | Can repeat if uncached | Adds compile time |
| Best suited for | Plugins, frameworks, dynamic configuration | Compile-time rules, code generation, schemas |

Use a processor for rules verifiable from declarations. Use a runtime validator when inspecting real objects, runtime configuration, plugins, or dynamically loaded classes. Both can work together: the processor catches mistakes early, while runtime checks still validate external inputs and mutable configuration.

## 13. Reading Annotations in Frameworks: Subtle Pitfalls

### 13.1. `getAnnotation` and `getDeclaredAnnotation`

If an annotation has `@Inherited`, `getAnnotation()` on a subclass can return an annotation from a superclass. `getDeclaredAnnotation()` returns only annotations written directly on that class.

When scanning methods, `@Inherited` does not apply. A framework must define its own method-override rules if superclass method annotations should apply to subclasses.

### 13.2. Bridge methods and synthetic members

The compiler may emit bridge methods to preserve polymorphism after type erasure, and synthetic members for certain language constructs. When scanning methods to register routes or handlers, consider:

```java
for (Method method : type.getDeclaredMethods()) {
    if (method.isBridge() || method.isSynthetic()) {
        continue;
    }

    // Read annotations from real methods.
}
```

Do not strip synthetic or bridge methods blindly if your framework builds bytecode tools or must support generic overrides. Define explicitly which methods qualify as handlers.

### 13.3. Parameter names are not always present in reflection

`Parameter.getName()` may return synthesized names like `arg0`, `arg1` unless compiled with parameter name metadata. If a framework relies on parameter names, compile with `-parameters`:

```bash
javac -parameters MyService.java
```

Never rely on parameter names as stable identifiers unless the build enforces that flag.

### 13.4. Module encapsulation and accessing private members

`setAccessible(true)` is not guaranteed to cross module boundaries. The Java Platform Module System enforces exports/opens rules; reflective access into closed packages can be rejected. `trySetAccessible()` lets you check whether access could be opened rather than assuming success.

Prefer public APIs and framework-friendly constructors/methods. If deep reflective access is required, the owning module must open the package per policy. Never design libraries assuming unrestricted access to private state in every module.

### 13.5. Annotation proxies and array values

Annotation instances returned by reflection act as proxies. Array values returned by annotation elements are defensive copies; mutating a returned array does not alter the underlying metadata. Annotation metadata is an immutable description of a declaration.

## 14. Designing Clean Annotation APIs

An annotation should have one clear purpose, a name expressing its contract, and the minimal necessary target scope.

Design checklist:

- Pick descriptive names, e.g. `@Route`, `@ConfigKey`, `@RequiresRole`.
- Choose `RetentionPolicy` matching the consumer: processor, bytecode tool, or runtime.
- Declare `@Target` to constrain valid placement.
- Add `@Documented` if API users should see the annotation in Javadoc.
- Use `@Inherited` only when class-level inheritance matches semantics.
- Use `@Repeatable` when multiple occurrences are genuinely meaningful.
- Provide sensible defaults while avoiding defaults that hide critical configuration.
- Never put large, mutable, or runtime values in annotations.
- Keep annotation elements strongly typed; use enums instead of free-form strings for finite sets.
- Write a processor/validator and test both valid and invalid cases.
- Define behavior when an annotation is missing, repeated, conflicting, or misplaced.
- Account for binary/source compatibility when evolving released public annotations.

### 14.1. Do not turn annotations into a sprawling configuration language

Annotations suit small, static metadata tightly bound to code. When configuration needs dynamic expressions, large lists, secrets, environment overrides, or changes without recompiling, use dedicated config files or services. Never store passwords, tokens, or private keys in annotations because values can reside in source and bytecode.

### 14.2. Annotations do not replace the type system

Custom `@NonNull`, `@Range`, `@Immutable`, or `@ThreadSafe` annotations create no compiler or runtime guarantees on their own. Metadata produces enforcement only when a tool understands the annotation and checks the rules. Document clearly which consumer enforces each contract.

## 15. Common Mistakes

1. **Forgetting `@Retention(RUNTIME)`:** reflection cannot read annotations after compile if retention is `SOURCE`/`CLASS`.
2. **Omitting retention:** defaults to `CLASS`, causing runtime frameworks to miss annotations.
3. **Using `RUNTIME` for every annotation:** retains unneeded metadata; choose per consumer.
4. **Using `@Inherited` on methods:** method annotations are never inherited automatically.
5. **Thinking interface annotations propagate to classes:** `@Inherited` follows superclasses only.
6. **Calling `getDeclaredAnnotation` expecting superclass annotations:** that API inspects only the current declaration.
7. **Reading the container directly instead of `getAnnotationsByType`:** misses how repeatable annotations are stored/resolved.
8. **Overly broad or wrong `@Target`:** compiler rejects annotations in disallowed contexts or fails to catch misplacement.
9. **Confusing `TYPE_PARAMETER` with `TYPE_USE`:** one marks a type variable declaration, the other marks a type usage site.
10. **Thinking `@NonNull` blocks `null` automatically:** annotations add no runtime/static checks by themselves.
11. **Using invalid element types:** annotation elements cannot take `List`/`Map`/arbitrary objects.
12. **Treating `default` as a caller-supplied runtime value:** defaults belong to the annotation definition.
13. **Using `getReturnType` to read generics:** use `getGenericReturnType`.
14. **Using `getGenericReturnType` to verify actual runtime list elements:** type erasure does not preserve per-instance runtime element types.
15. **Scanning `getMethods` without understanding inheritance:** can mix inherited public methods with directly declared ones.
16. **Not filtering bridge/synthetic methods:** frameworks may register one logical method twice.
17. **Assuming `Parameter.getName` always returns source names:** compilation requires `-parameters`.
18. **Calling `setAccessible(true)` and assuming success:** module encapsulation can block it.
19. **Holding strong unbounded caches of `Method`/`Field`:** can leak classloaders/plugins.
20. **Running reflection per request:** parse metadata once and cache contracts properly.
21. **Checking `isAssignableFrom` backward:** call `targetType.isAssignableFrom(actualType)`.
22. **Mishandling primitives and wrappers:** reflective invocation expects matching wrappers, and primitives reject `null`.
23. **Using processors without declaring processor path:** modern builds may skip unconfigured classpath processors.
24. **Testing processors only on valid cases:** include negative compile tests to prove diagnostics fire.
25. **Parsing raw source text inside processors:** prefer `Element`, `TypeMirror`, `Types`, and `Elements`.
26. **Emitting a diagnostic yet letting compilation pass:** contract violations require `Diagnostic.Kind.ERROR`.
27. **Ignoring multi-round processing:** processors can run across multiple rounds; avoid duplicate outputs.
28. **Putting secrets into annotations:** metadata can appear in source, binaries, and docs.

## 16. Contract Verification Checklist

- Does the annotation have a clear name and purpose?
- Are element types valid and defaults sensible?
- Does retention match the consumer?
- Does `@Target` restrict allowed sites appropriately?
- Are `@Documented`, `@Inherited`, or `@Repeatable` needed?
- Does a repeatable container match its element annotation's target and retention?
- Does the framework distinguish `getAnnotation()` from `getDeclaredAnnotation()`?
- Is generic metadata read via `getGeneric...()` instead of raw types?
- Is type-use metadata read via `AnnotatedType`?
- Are type erasure limits explicitly accounted for?
- Does the runtime validator check `null`, primitive-wrapper mapping, and assignability direction?
- Are actual collection elements validated when required by business rules?
- Is metadata cached without leaking classloaders beyond their lifecycle?
- Does the processor emit `Diagnostic.Kind.ERROR` for invalid declarations?
- Does the build declare the processor explicitly?
- Are both compile-success and compile-failure cases tested?
- Are module access, parameter names, and bridge/synthetic members handled per contract?

## 17. Review Questions

**1.** What are annotations used for?

**Answer:** Attaching typed metadata to declarations or type-use sites for compilers, processors, frameworks, or reflection to inspect and act upon.

**2.** Do annotations validate runtime values on their own?

**Answer:** No; a processor, static analyzer, or runtime code must interpret and enforce the metadata.

**3.** What is the default retention if omitted?

**Answer:** `CLASS`.

**4.** When is `RUNTIME` retention required?

**Answer:** When an application or framework reads annotations via reflection after compilation.

**5.** Can `SOURCE` annotations be read by an annotation processor?

**Answer:** Yes, during compilation processing rounds.

**6.** How does `TYPE_PARAMETER` differ from `TYPE_USE`?

**Answer:** `TYPE_PARAMETER` marks a type variable declaration; `TYPE_USE` marks a site where a type is used.

**7.** Does `@Inherited` apply to methods?

**Answer:** No; only class-level annotations along the superclass chain.

**8.** How do you read repeatable annotations?

**Answer:** Use `getAnnotationsByType` or `getDeclaredAnnotationsByType`.

**9.** What types are valid for annotation elements?

**Answer:** Primitives, `String`, `Class`, enums, annotations, and one-dimensional arrays of those types.

**10.** How do `getReturnType` and `getGenericReturnType` differ?

**Answer:** One returns a raw `Class`; the other returns a `Type` preserving generic signatures.

**11.** How does type erasure affect `List<String>`?

**Answer:** Runtime objects carry no separate class for `List<String>`; reflection can read generic declaration signatures but cannot infer every element of an arbitrary runtime instance.

**12.** Which interfaces represent generic declaration metadata?

**Answer:** `java.lang.reflect.Type` along with `ParameterizedType`, `TypeVariable`, `WildcardType`, and `GenericArrayType`.

**13.** Which API reads type-use annotations on a field?

**Answer:** `Field.getAnnotatedType()`.

**14.** Does `@NonNull` prevent `null` assignments on its own?

**Answer:** No, a tool or runtime validator must enforce it.

**15.** What is the right direction for `isAssignableFrom` when checking whether a target accepts an actual type?

**Answer:** `targetType.isAssignableFrom(actualType)`.

**16.** Why must `null` be handled specially when a parameter is primitive?

**Answer:** Primitives cannot hold `null`, and reflective invocation cannot unbox `null`.

**17.** Which APIs does an annotation processor use to inspect the source model?

**Answer:** `Element`, `TypeMirror`, `TypeElement`, `Types`, `Elements`, and `RoundEnvironment`.

**18.** What does `Messager` `Diagnostic.Kind.ERROR` do?

**Answer:** Reports a compile error for declarations violating the contract.

**19.** Why specify `-processor` and `-processorpath` explicitly?

**Answer:** So builds deterministically run the intended processors rather than relying on classpath auto-discovery.

**20.** When choose a runtime validator instead of a processor?

**Answer:** When validating runtime objects/configuration, plugins, or data known only while the application runs.

## 18. Official Documentation

- [Oracle Java SE 25 — Annotation Interface](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Annotation.html): annotation model and base API.
- [Oracle Java SE 25 — Retention](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Retention.html): retention policies.
- [Oracle Java SE 25 — Target](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Target.html): element targets.
- [Oracle Java SE 25 — ElementType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/ElementType.html): permitted annotation locations.
- [Oracle Java SE 25 — AnnotatedType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedType.html): type-use annotation metadata.
- [Oracle Java SE 25 — Type](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Type.html): generic type reflection model.
- [Oracle Java SE 25 — ParameterizedType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/ParameterizedType.html): generic type arguments.
- [Oracle Java SE 25 — AbstractProcessor](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/annotation/processing/AbstractProcessor.html): building annotation processors.
- [Oracle Java SE 25 — RoundEnvironment](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/annotation/processing/RoundEnvironment.html): reading annotated elements in processing rounds.
- [Oracle Java SE 25 — Messager](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/annotation/processing/Messager.html): emitting compile-time diagnostics.
- [Oracle Java SE 25 — TypeMirror](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/lang/model/type/TypeMirror.html): compiler type model.
- [Oracle Java SE 25 — javac](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): compiler flags and annotation processing options.
- [Oracle Java SE 25 — Java Language Specification, Annotations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html): rules for declaring annotation types.

**Key takeaway:** Annotations are only metadata; retention determines where metadata survives, target determines where it can appear, and a processor or runtime framework enforces the contract. Reflection can inspect generic declarations and type-use metadata, while type erasure limits what can be inferred from runtime objects alone. Use annotation processors to catch invalid declarations at compile time, runtime validators when checking actual runtime values, and write negative tests for both verification paths.