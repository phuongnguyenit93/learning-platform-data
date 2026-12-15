# Reflection with classes, record components, and generic metadata

In Java 27, **reflection** is the ability to inspect the structure of data types and, when permitted, interact with members of those types **at runtime**. Through reflection, a framework can read property names and types, detect annotations, determine method signatures, retrieve generic information, and build data-mapping mechanisms without knowing every class ahead of time when writing source code.

This topic is especially useful when working with **records**. A record declares its *components* right in its header, such as **record Product(String sku, List<String> tags)**. Java provides a dedicated API, **java.lang.reflect.RecordComponent**, to query the record model properly rather than trying to infer that structure from ordinary fields.

This lesson uses official APIs still applicable in Java 27: **Class**, **RecordComponent**, **Field**, **Method**, **Constructor**, **Type**, **ParameterizedType**, **TypeVariable**, **WildcardType**, **GenericArrayType**, **AnnotatedType**, **AnnotatedParameterizedType**, and runtime annotations. At the same time, it explains the limits of **type erasure** and **strong encapsulation** in the Java Platform Module System (JPMS).

## 1. When is reflection needed?

In Java, normal access uses **compile-time type checking**:

~~~java
record Customer(String id, String name) {}

Customer customer = new Customer("C-01", "Lan");

System.out.println(customer.name());
~~~

The compiler knows **Customer** has a **name()** accessor, so it catches errors if you call a nonexistent method.

Reflection operates on type descriptions and their members:

~~~java
Class<?> type = Customer.class;

System.out.println(type.getName());
System.out.println(type.isRecord());
~~~

Meaningful output:

~~~text
Customer
true
~~~

A **Class<?>** object describes a type; it is not an instance of the **Customer** record. Using reflection to invoke an accessor or constructor switches from **static access** to **dynamic access**.

Appropriate use cases:

- Data mapping frameworks: reading record components to map JSON, databases, or messages.
- Validation: reading annotations and checking constraints on types or components.
- Dependency injection: discovering constructors and parameter metadata.
- Documentation/schema tools: describing type structures and generic types.
- Plugin systems with clear contracts: locating configured and permitted classes or methods.

**Do not use reflection by default for simple business logic.** When types are known at compile time, calling methods or accessors directly is easier to read, test, and refactor.

## 2. Class<?>: the starting point for reading metadata

Every Java type is represented at runtime by a **Class** object.

Three ways to obtain **Class**:

~~~java
Class<String> fromLiteral = String.class;

String value = "Java 27";
Class<?> fromInstance = value.getClass();

Class<?> fromName = Class.forName("java.lang.String");

System.out.println(fromLiteral == fromInstance); // true
System.out.println(fromLiteral == fromName);     // true
~~~

| Way to obtain | Characteristics |
|---|---|
| **SomeType.class** | Type known at compile time; early type-name checking |
| **object.getClass()** | Gets the actual runtime class of an instance; cannot be used directly on **null** |
| **Class.forName("...")** | Looks up a class by binary name; may throw **ClassNotFoundException**, and the single-argument overload may trigger class initialization |

If class names come from configuration or user input, **do not automatically trust every class name**. Use an allowlist of permitted classes and avoid instantiating classes or executing methods solely from strings originating from untrusted sources.

### 2.1. Basic methods

~~~java
Class<?> type = java.util.ArrayList.class;

System.out.println(type.getName());
System.out.println(type.getSimpleName());
System.out.println(type.getPackageName());
System.out.println(type.isInterface());
System.out.println(type.isRecord());
System.out.println(type.getSuperclass());
~~~

Commonly used methods:

| API | Data provided |
|---|---|
| **getName()** | Binary name of the class, potentially including package |
| **getSimpleName()** | Short name, excluding package |
| **getPackageName()** | Package name |
| **isInterface()**, **isEnum()**, **isRecord()** | Identifies declaration kinds |
| **getSuperclass()**, **getInterfaces()** | Inheritance structure at the **Class** level |
| **getDeclaredFields()** | Fields declared directly in the class, excluding inherited fields |
| **getDeclaredMethods()** | Methods declared directly, possibly including private, synthetic, or bridge methods |
| **getDeclaredConstructors()** | Declared constructors |
| **getFields()**, **getMethods()** | Visible **public** members, including eligible inherited ones |
| **getRecordComponents()** | Components of a record; **null** if the type is not a record |
| **getTypeParameters()** | Generic type variables declared by the class/interface |
| **getGenericSuperclass()** | Superclass with generic information if present |
| **getGenericInterfaces()** | Interfaces with generic information if present |

The arrays returned by **getDeclaredMethods()** and **getDeclaredFields()** make no ordering guarantees. If your tool generates schemas or reports requiring consistent order, sort them explicitly.

**Important exception:** **getRecordComponents()** returns components in the exact **declaration order in the record header**, because that order is significant to the record's structure.

## 3. Record components are not the same as Fields

Consider a record:

~~~java
record Product(String sku, int quantity) {}
~~~

The record has components **sku** and **quantity**, while the compiler generates related members such as private/final fields, accessors, and a canonical constructor.

They are related, but **they are not a single kind of metadata**:

| Concept | Represented by | What to know |
|---|---|---|
| Component in record header | **RecordComponent** | Name, type, generic type, annotations, accessor |
| Backing field storing component | **Field** | Field-level data member, with its own access control |
| Component accessor | **Method** | For example **sku()**, **quantity()** |
| Canonical constructor | **Constructor** | Accepts parameters matching the components in order |

To build metadata from a record, **start with RecordComponent**, rather than merely listing fields. Using **getDeclaredFields()** to infer components can cause tools to confuse implementation details with the record contract.

### 3.1. isRecord and getRecordComponents

~~~java
import java.lang.reflect.RecordComponent;

record Product(String sku, int quantity) {}

Class<?> recordType = Product.class;

if (recordType.isRecord()) {
    RecordComponent[] components = recordType.getRecordComponents();

    for (RecordComponent component : components) {
        System.out.println(component.getName());
    }
}
~~~

Output:

~~~text
sku
quantity
~~~

Important cases:

- For a **record**, **getRecordComponents()** returns an array in declaration order; a record with no components returns a length-**0** array.
- For **regular classes**, **interfaces**, primitives, or non-record arrays, the method returns **null**.
- Therefore, check **isRecord()** or **components != null** before iterating.

~~~java
System.out.println(String.class.isRecord());                 // false
System.out.println(String.class.getRecordComponents() == null); // true
~~~

## 4. Key APIs of RecordComponent

A **RecordComponent** object provides specialized methods:

| Method | Purpose |
|---|---|
| **getName()** | Declared component name |
| **getType()** | Type as **Class<?>** after erasing generic parameters |
| **getGenericType()** | Type as **Type**, preserving declared generic metadata |
| **getAnnotatedType()** | Type including annotations placed at type-use positions |
| **getAccessor()** | **Method** object representing the component's accessor |
| **getDeclaringRecord()** | **Class<?>** object of the record declaring the component |
| **getAnnotation(AnnotationType.class)** | Reads a declaration annotation on the component, if present at runtime |
| **getAnnotations()** | Array of annotations observed on the component |
| **getGenericSignature()** | Generic signature at JVM metadata level, not the primary type-presentation API |

Example:

~~~java
record Basket(String owner, java.util.List<String> items) {}
~~~

For the **items** component:

~~~java
RecordComponent component =
    Basket.class.getRecordComponents()[1];

System.out.println(component.getName());
System.out.println(component.getType().getTypeName());
System.out.println(component.getGenericType().getTypeName());
~~~

Output:

~~~text
items
java.util.List
java.util.List<java.lang.String>
~~~

**getType()** identifies the raw runtime type as **List**. **getGenericType()** accurately describes the **List<String>** declaration retained in compilation metadata. These two questions are different and should not be used interchangeably.

## 5. Complete example: scanning a record and invoking accessors

The following example uses **Class**, **RecordComponent**, runtime annotations, and **Method.invoke**.

Create file **RecordReflectionDemo.java**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;
import java.lang.reflect.RecordComponent;
import java.util.List;

public class RecordReflectionDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.RECORD_COMPONENT)
    public @interface Caption {
        String value();
    }

    public record Product(
        @Caption("Product SKU") String sku,
        @Caption("Tags") List<String> tags
    ) {}

    public static void main(String[] args)
            throws ReflectiveOperationException {

        Class<?> type = Product.class;
        Product example = new Product(
            "P-01",
            List.of("java", "reflection")
        );

        System.out.println("Record: " + type.isRecord());

        for (RecordComponent component : type.getRecordComponents()) {
            System.out.println("Name: " + component.getName());
            System.out.println("Raw: "
                + component.getType().getTypeName());
            System.out.println("Generic: "
                + component.getGenericType().getTypeName());

            Caption caption = component.getAnnotation(Caption.class);

            if (caption != null) {
                System.out.println("Caption: " + caption.value());
            }

            Method accessor = component.getAccessor();
            Object componentValue = accessor.invoke(example);

            System.out.println("Value: " + componentValue);
            System.out.println("---");
        }
    }
}
~~~

Run with JDK 27:

~~~bash
javac RecordReflectionDemo.java
java RecordReflectionDemo
~~~

Sample output:

~~~text
Record: true
Name: sku
Raw: java.lang.String
Generic: java.lang.String
Caption: Product SKU
Value: P-01
---
Name: tags
Raw: java.util.List
Generic: java.util.List<java.lang.String>
Caption: Tags
Value: [java, reflection]
---
~~~

### Step-by-step explanation

1. **Product.class** provides the Class object for the record.
2. **isRecord()** confirms the structure is a record.
3. **getRecordComponents()** returns two components in order: **sku**, **tags**.
4. **getType()** and **getGenericType()** show the raw type and full declared type.
5. **getAnnotation(Caption.class)** reads the label stored under **RUNTIME** policy.
6. **getAccessor()** provides the method corresponding to **sku()** or **tags()**.
7. **accessor.invoke(example)** invokes the accessor on the specific record and returns the result as **Object**.

The snippet invokes the accessor dynamically to **demonstrate metadata**. When you already know the object is a **Product**, calling **example.sku()** or **example.tags()** is usually simpler and more appropriate.

### 5.1. Errors during invoke

**Method.invoke** can encounter:

- **IllegalAccessException** if the caller is not permitted to invoke the method.
- **IllegalArgumentException** if the target/arguments do not match.
- **InvocationTargetException** if the invoked method itself throws an exception; the underlying error is in **getCause()**.

When a framework invokes a user-provided method, do not discard the cause by creating a new error message and dropping the original exception. Preserve the full cause for easier diagnosis.

## 6. Annotations on record components

Annotations attach extra semantics to declarations or type-use positions. However, **not every annotation remains present at runtime**.

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.RECORD_COMPONENT)
@interface DisplayName {
    String value();
}
~~~

Where:

- **@Retention(RetentionPolicy.RUNTIME)** requests storing the annotation so reflection can read it.
- **@Target(ElementType.RECORD_COMPONENT)** specifies that the annotation is used on record components.
- **value()** is an element of the annotation, read via the annotation instance.

Usage:

~~~java
record Employee(
    @DisplayName("Employee ID") String employeeId,
    @DisplayName("Full Name") String fullName
) {}
~~~

Reading metadata:

~~~java
for (RecordComponent component :
        Employee.class.getRecordComponents()) {

    DisplayName displayName =
        component.getAnnotation(DisplayName.class);

    if (displayName != null) {
        System.out.println(
            component.getName() + ": " + displayName.value()
        );
    }
}
~~~

### 6.1. What does Retention mean?

| Retention | Observability |
|---|---|
| **SOURCE** | Annotation exists in source code; not kept in class files |
| **CLASS** | May be stored in class files, but not required to be present via core reflection at runtime |
| **RUNTIME** | Readable via the corresponding reflection annotation APIs |

If you create an annotation for a runtime framework and forget **@Retention(RUNTIME)**, **getAnnotation(...)** can return **null** even though the annotation is clearly visible in source code.

### 6.2. Declaration annotations differ from type-use annotations

The two examples below express two different positions:

~~~java
// Annotation attached to component declaration:
@Caption("Label") String name

// Annotation attached to type use:
List<@NonBlank String> tags
~~~

In the first case, query using **RecordComponent.getAnnotation** if the annotation targets **RECORD_COMPONENT** and has runtime retention.

In the second case, the annotation is on **String**, which is a *type argument* inside **List**. You must go through **getAnnotatedType()** and **AnnotatedParameterizedType** to read its exact position.

### 6.3. Where annotations may propagate

Java has rules for propagating annotations from the record header to corresponding language-generated members, depending on **@Target** and whether the member is declared explicitly or implicitly.

Therefore, do not assume an annotation on a record component automatically appears on **every** accessor, field, or constructor parameter. Determine whether you want to read the annotation on the **component**, **field**, **method**, or **parameter**, and use the matching API and **@Target**.

For frameworks designed specifically for records, reading **RecordComponent** directly is usually more accurate than guessing whether the annotation resides on the field or the accessor.

## 7. Type-use annotations and getAnnotatedType()

Let us create an annotation intended solely for type-use positions:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface NonBlank {}
~~~

Record declaration:

~~~java
record Settings(java.util.List<@NonBlank String> tags) {}
~~~

The **@NonBlank** annotation belongs to the **String element type** in **List<String>**, not a declaration annotation on the **tags** record component.

Retrieving the information:

~~~java
import java.lang.reflect.AnnotatedParameterizedType;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.RecordComponent;

RecordComponent component =
    Settings.class.getRecordComponents()[0];

AnnotatedType annotated = component.getAnnotatedType();

if (annotated instanceof AnnotatedParameterizedType parameterized) {
    AnnotatedType elementType =
        parameterized.getAnnotatedActualTypeArguments()[0];

    boolean isNonBlank =
        elementType.isAnnotationPresent(NonBlank.class);

    System.out.println(isNonBlank); // true
}
~~~

Process:

1. **getAnnotatedType()** retrieves the declared type capable of holding type-use annotations.
2. **AnnotatedParameterizedType** represents a type of the form **List<...>**.
3. **getAnnotatedActualTypeArguments()** retrieves the annotated type arguments.
4. Query **NonBlank** on the appropriate type argument.

The presence of the annotation is purely **metadata**. It does not automatically prevent creating **new Settings(List.of(""))**. Validation code or a validation framework must actually read and enforce that rule.

## 8. Generic metadata: why Type is needed instead of just Class

Java generics use **type erasure**. After compilation, most type argument information of an object is no longer tracked as a distinct runtime type.

Example:

~~~java
java.util.List<String> names = new java.util.ArrayList<>();
java.util.List<Integer> numbers = new java.util.ArrayList<>();

System.out.println(names.getClass() == numbers.getClass()); // true
~~~

Both objects share the same runtime class **ArrayList**; there are no two separate runtime classes for **ArrayList<String>** and **ArrayList<Integer>**.

However, generic information **declared in member or type signatures** can be stored in class files and represented by Java reflection as a **Type**.

~~~java
record SearchResult(
    java.util.List<String> names
) {}
~~~

~~~java
RecordComponent component =
    SearchResult.class.getRecordComponents()[0];

System.out.println(component.getType()); // interface java.util.List
System.out.println(component.getGenericType().getTypeName());
// java.util.List<java.lang.String>
~~~

Core distinction:

- You **cannot** reliably infer the type argument **String** from an ordinary **new ArrayList<String>()** instance via **getClass()**.
- You **can** obtain the **List<String>** metadata from the component declaration **List<String> names** via **getGenericType()**, if metadata is properly preserved.

Reflection reads **declarations**; it does not magically recover every generic parameter of every object.

## 9. The Type hierarchy in java.lang.reflect

**Type** is the common interface for several type representations provided by reflection.

~~~mermaid
flowchart TD
    T["java.lang.reflect.Type"]
    T --> C["Class<?>"]
    T --> P["ParameterizedType"]
    T --> V["TypeVariable"]
    T --> W["WildcardType"]
    T --> A["GenericArrayType"]
~~~

| Type form | Declaration example | Use case |
|---|---|---|
| **Class<?>** | **String**, **int**, **String[]**, raw **List** | Types that do not need type arguments represented |
| **ParameterizedType** | **List<String>**, **Map<String, Integer>** | Types having type arguments |
| **TypeVariable<?>** | **T** in **class Box<T>** | Declared type parameter |
| **WildcardType** | **?**, **? extends Number**, **? super Integer** | Represents wildcards and their bounds |
| **GenericArrayType** | **T[]**, **List<String>[]** in applicable signatures | Arrays whose component type is a type variable or parameterized type |

Both **Class<?>** and the remaining interfaces support **getTypeName()** to produce a descriptive type string.

### 9.1. Accessing type arguments of a List

~~~java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;

record SearchResult(java.util.List<String> names) {}

Type type =
    SearchResult.class.getRecordComponents()[0].getGenericType();

if (type instanceof ParameterizedType parameterized) {
    Type raw = parameterized.getRawType();
    Type[] arguments = parameterized.getActualTypeArguments();

    System.out.println(raw.getTypeName());
    System.out.println(arguments[0].getTypeName());
}
~~~

Output:

~~~text
java.util.List
java.lang.String
~~~

For a record component typed **Map<String, List<Integer>>**, **getGenericType()** also lets you traverse nested **ParameterizedType** structures.

**Do not cast every Type to ParameterizedType.** For a **String name** component, **getGenericType()** can be **String.class**, i.e., **Class<?>**, not ParameterizedType.

### 9.2. TypeVariable of a generic record

~~~java
record Box<T extends Number>(
    T value,
    java.util.List<T> history
) {}
~~~

Retrieving type parameter metadata:

~~~java
import java.lang.reflect.TypeVariable;

TypeVariable<?>[] parameters = Box.class.getTypeParameters();

for (TypeVariable<?> parameter : parameters) {
    System.out.println(parameter.getName());

    for (java.lang.reflect.Type bound : parameter.getBounds()) {
        System.out.println(bound.getTypeName());
    }
}
~~~

Output:

~~~text
T
java.lang.Number
~~~

In **record Box<T extends Number>**, the **value** component has a **getGenericType()** that is a **TypeVariable** representing **T**. The **history** component has a **ParameterizedType List<T>**, whose type argument is also a TypeVariable.

An important point: **Box<Integer>** and **Box<Long>** still share the same **Box.class** at runtime. Given only **Box.class**, you do not know which concrete type argument a specific instance was parameterized with in caller source code.

### 9.3. WildcardType and type bounds

~~~java
record Statistics(
    java.util.List<? extends Number> values
) {}
~~~

~~~java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.lang.reflect.WildcardType;

Type declared =
    Statistics.class.getRecordComponents()[0].getGenericType();

if (declared instanceof ParameterizedType listType) {
    Type argument = listType.getActualTypeArguments()[0];

    if (argument instanceof WildcardType wildcard) {
        for (Type upper : wildcard.getUpperBounds()) {
            System.out.println(upper.getTypeName());
        }

        for (Type lower : wildcard.getLowerBounds()) {
            System.out.println("lower=" + lower.getTypeName());
        }
    }
}
~~~

For **? extends Number**, the upper bound is **java.lang.Number** and the lower bounds list is empty. For a wildcard without an explicit `extends` bound, the default upper bound is **Object**.

Use **getUpperBounds()** and **getLowerBounds()** instead of trying to parse the string returned by **getTypeName()** with regular expressions.

### 9.4. GenericArrayType

~~~java
record ArrayHolder<T>(T[] values) {}
~~~

~~~java
import java.lang.reflect.GenericArrayType;
import java.lang.reflect.Type;

Type declared =
    ArrayHolder.class.getRecordComponents()[0].getGenericType();

if (declared instanceof GenericArrayType arrayType) {
    System.out.println(
        arrayType.getGenericComponentType().getTypeName()
    );
}
~~~

Output:

~~~text
T
~~~

If the component is **String[]**, the declared type can be represented by **Class<?>** of a reifiable array. Thus **GenericArrayType** does not represent every array; it is for arrays whose component type is a type variable or parameterized type.

## 10. Generic metadata of classes, fields, and methods

Record components are not the only declarations with generic metadata. Java reflection provides corresponding APIs on other declarations.

### 10.1. Field

~~~java
import java.lang.reflect.Field;
import java.util.List;

class RepositoryState {
    List<String> keys;
}

Field field =
    RepositoryState.class.getDeclaredField("keys");

System.out.println(field.getType().getTypeName());
// java.util.List

System.out.println(field.getGenericType().getTypeName());
// java.util.List<java.lang.String>
~~~

**getType()** provides the raw type; **getGenericType()** retains the declared generic info.

### 10.2. Method

~~~java
import java.lang.reflect.Method;
import java.util.List;

class SearchService {
    public List<String> search(List<Integer> ids) {
        return List.of();
    }
}

Method method =
    SearchService.class.getDeclaredMethod("search", List.class);

System.out.println(method.getReturnType().getTypeName());
// java.util.List

System.out.println(method.getGenericReturnType().getTypeName());
// java.util.List<java.lang.String>

for (java.lang.reflect.Type parameter :
        method.getGenericParameterTypes()) {
    System.out.println(parameter.getTypeName());
}
// java.util.List<java.lang.Integer>
~~~

**getDeclaredMethod** requires the runtime parameter types, such as **List.class**, rather than passing **List<Integer>.class** directly (no such syntax exists).

### 10.3. Superclasses and interfaces with type arguments

~~~java
class NameList extends java.util.ArrayList<String> {}

java.lang.reflect.Type parent =
    NameList.class.getGenericSuperclass();

System.out.println(parent.getTypeName());
// java.util.ArrayList<java.lang.String>
~~~

This does not contradict type erasure. **NameList** recorded the **String** type argument in its superclass declaration; reflection can read the metadata of that declaration itself.

For interfaces, use **getGenericInterfaces()** and inspect the corresponding **Type** objects.

### 10.4. Metadata of method and constructor parameters

The **Executable.getParameters()** API returns **Parameter** objects. However, ordinary parameter names in class files may not be retained, depending on how they were compiled.

For code that needs to inspect method/constructor parameter names, depending on the situation a compiler option may be required:

~~~bash
javac -parameters Example.java
~~~

Then check **Parameter.isNamePresent()** before relying on **Parameter.getName()**.

**Specifically for record component names**, use **Class.getRecordComponents()** to get the exact names from the record header. Do not conflate record component metadata with parameter-name retention rules of ordinary methods.

## 11. Record constructors and dynamic access

A record has a **canonical constructor** whose parameter list matches the components in declaration order.

Example:

~~~java
record Purchase(String id, int quantity) {}
~~~

You can obtain the constructor using the runtime parameter types:

~~~java
import java.lang.reflect.Constructor;

Constructor<Purchase> constructor =
    Purchase.class.getDeclaredConstructor(
        String.class,
        int.class
    );

Purchase purchase = constructor.newInstance("P-01", 3);

System.out.println(purchase.id());       // P-01
System.out.println(purchase.quantity()); // 3
~~~

This example requires handling the appropriate reflection exceptions, such as declaring **throws ReflectiveOperationException** on the enclosing method.

**Constructor.newInstance** invokes the actual constructor logic of the record. If the canonical constructor validates data and throws an exception, reflection does not skip that validation. Exceptions from the constructor are surfaced via **InvocationTargetException**.

Handling example:

~~~java
try {
    constructor.newInstance("P-01", -1);
} catch (java.lang.reflect.InvocationTargetException wrapper) {
    Throwable root = wrapper.getCause();
    System.err.println("Constructor failed: " + root);
}
~~~

To produce an exception in the example above, the record must have logic rejecting **quantity < 0**. With the empty **Purchase** record at the top of this section, passing **-1** does not automatically fail: **records do not generate validation automatically**.

When an application constructs records from untrusted data, it must both validate structure/types and enforce business constraints in constructors or a validation layer.

### 11.1. Do not mutate final fields of a record via reflection

Record components correspond to **final** fields of the record. The record model is designed for data that remains stable after initialization; code should not attempt to use reflection to “unlock” and modify those fields.

The proper approach is:

- Invoke the canonical constructor to create a new record.
- Use accessors to read values.
- If genuinely mutable state is required, consider a class with an explicit state-mutation design.

Reflection is not a mechanism for bypassing a record's immutability contract.

## 12. Reflection and module encapsulation in Java 27

Since Java introduced modules, reflection permissions depend not only on **public/private** but also on the module containing the class.

Two JPMS concepts to distinguish:

- **exports**: allows other modules to access **public types/members** of a package under language rules.
- **opens**: allows **deep reflection** into non-public members of a package for authorized modules, subject to access rules.

Example illustrating a **module-info.java**:

~~~java
module sample.model {
    exports sample.model.api;

    opens sample.model.internal to sample.mapper;
}
~~~

In this hypothetical example:

- Other modules with appropriate readability can use public APIs in **sample.model.api**.
- Module **sample.mapper** is permitted to perform deep reflection into package **sample.model.internal** within JPMS boundaries.
- **opens** does not mean private or package-private classes automatically become public types in source code.

With public records in an exported package, tools can use public accessors normally without deep reflection. Prefer public contracts over requesting that entire packages be opened just to retrieve data.

### 12.1. trySetAccessible and permission limits

When a **Method**, **Field**, or **Constructor** is inaccessible under normal rules, **AccessibleObject.trySetAccessible()** indicates whether reflective access can be enabled:

~~~java
java.lang.reflect.Method method =
    SomeType.class.getDeclaredMethod("someMethod");

if (method.trySetAccessible()) {
    // Only execute if permission is genuinely granted and deep reflection is needed.
} else {
    // Use public API or adjust design/module configuration.
}
~~~

The snippet above is illustrative only; **SomeType** and **someMethod** must be replaced with actual types/methods in the application.

Important points:

- **trySetAccessible()** returns **false** if reflective access cannot be enabled.
- **setAccessible(true)** can throw **InaccessibleObjectException** if the module does not permit it.
- Deep reflective access is not automatically allowed into another module unless the package is appropriately opened.
- Opening all packages or adding JVM bypass flags should not be treated as the default solution for new designs.

**Do not use reflection to disable authorization or read sensitive data** outside the contract the application is allowed to access.

## 13. Designing a record schema describer

A simplified tool can use metadata to produce a record description without accessing private fields.

~~~java
import java.lang.reflect.RecordComponent;
import java.util.ArrayList;
import java.util.List;

record ComponentInfo(
    String name,
    String rawType,
    String genericType
) {}

static List<ComponentInfo> describeRecord(Class<?> type) {
    if (!type.isRecord()) {
        throw new IllegalArgumentException(
            "Only records are supported: " + type.getName()
        );
    }

    List<ComponentInfo> result = new ArrayList<>();

    for (RecordComponent component : type.getRecordComponents()) {
        result.add(new ComponentInfo(
            component.getName(),
            component.getType().getTypeName(),
            component.getGenericType().getTypeName()
        ));
    }

    return List.copyOf(result);
}
~~~

Usage:

~~~java
record Invoice(String invoiceId, java.util.List<String> lines) {}

for (ComponentInfo component : describeRecord(Invoice.class)) {
    System.out.println(
        component.name() + " => " + component.genericType()
    );
}
~~~

Output:

~~~text
invoiceId => java.lang.String
lines => java.util.List<java.lang.String>
~~~

Advantages of this design:

1. Accepts **Class<?>** rather than being hardcoded to a single record type.
2. **isRecord()** validates the supported declaration kind.
3. Uses **getRecordComponents()** to preserve the exact component list and order.
4. Uses **getGenericType()** to display declared generic parts.
5. Returns an unmodifiable list of **ComponentInfo** disallowing add/remove operations.

This is only a **metadata describer**, not yet a complete serializer or validator. A real schema also needs to handle nullability, value ranges, versioning, type-use annotations, and policies for processing type arguments.

### 13.1. Do not turn every Type into Class<?>

The following code is unsafe:

~~~java
// Can throw ClassCastException:
Class<?> elementType = (Class<?>) component.getGenericType();
~~~

If the component is **List<String>**, **getGenericType()** returns a **ParameterizedType**, not a Class.

The solution is to handle each **Type** form:

~~~java
java.lang.reflect.Type type = component.getGenericType();

if (type instanceof Class<?> raw) {
    System.out.println("Class: " + raw.getName());
} else if (type instanceof java.lang.reflect.ParameterizedType p) {
    System.out.println("Parameterized: " + p.getTypeName());
} else if (type instanceof java.lang.reflect.TypeVariable<?> v) {
    System.out.println("Variable: " + v.getName());
} else if (type instanceof java.lang.reflect.WildcardType w) {
    System.out.println("Wildcard: " + w.getTypeName());
} else if (type instanceof java.lang.reflect.GenericArrayType a) {
    System.out.println("Array: " + a.getTypeName());
}
~~~

Here **component** is a **RecordComponent** obtained from a record. The pattern uses **instanceof** pattern matching and official current Java 27 reflection APIs.

## 14. Limits that should not be overlooked

### 14.1. Type erasure

Reflection reads many **declared** generic signatures, but cannot know the exact type arguments of arbitrary objects at runtime.

~~~java
java.util.List<String> strings = new java.util.ArrayList<>();
Class<?> clazz = strings.getClass();
~~~

**clazz** does not hold “String” on a specific instance as a runtime type argument. If a library needs to know **List<String>** for data mapping, supply a **Type** from an appropriate declaration or a type-token object constructed per the library's contract.

### 14.2. Metadata may be incomplete or inconsistent

Reflection reads loaded class files. Generic data can trigger errors such as:

- **GenericSignatureFormatError** if a generic signature in the class file is malformed.
- **TypeNotPresentException** if a generic signature references an absent type.
- **MalformedParameterizedTypeException** if a parameterized type is invalid.

These errors are rare in consistently compiled Java projects, but worth considering when a framework loads class files from plugins or independent libraries.

### 14.3. Metadata traversal order

**RecordComponent[]** has guaranteed declaration order; ordinary arrays from **getDeclaredMethods()** and **getDeclaredFields()** have no guaranteed stable order.

If generating JSON schemas, API docs, or cache keys from metadata, use record component order or apply an explicit sorting criterion.

### 14.4. Performance and caching

Reflection works with metadata at runtime, and dynamic invocation has different costs/optimization characteristics than direct calls. In frameworks:

- Discover metadata once during adapter initialization.
- Cache **Method**, **Constructor**, **RecordComponent**, or normalized descriptors when appropriate.
- Pay attention to **ClassLoader** and cache lifecycles when an application supports dynamically loading/unloading plugins.
- Optimize only after measuring, instead of assuming every reflective call is a bottleneck.

### 14.5. Trust boundaries

Do not take class names, method names, or field names from users to automatically invoke **Class.forName**, **Method.invoke**, or open access to private members without an allowlist and permission checks.

Reflective metadata can expose internal names, annotations, or application structure. Only expose information permitted by the API contract.

## 15. Comparing commonly confused APIs

| API pair | Distinction to remember |
|---|---|
| **getRecordComponents()** vs. **getDeclaredFields()** | Component is the record contract; Field is the class-level storage member |
| **getType()** vs. **getGenericType()** | Class after type erasure vs. Type describing declared generics |
| **getGenericType()** vs. **getAnnotatedType()** | Generic type vs. type use accompanied by annotations |
| **getAnnotation()** on component vs. **getAnnotation()** on accessor | Two separate metadata positions; depends on target/propagation |
| **getMethods()** vs. **getDeclaredMethods()** | Public/inherited vs. directly declared methods of all access levels |
| **getSuperclass()** vs. **getGenericSuperclass()** | Raw superclass vs. Type potentially carrying type arguments |
| **Parameter.getName()** vs. **RecordComponent.getName()** | Method parameter names depend on compile metadata; record component names live in Record metadata |
| **exports** vs. **opens** | Module-level public API vs. deep reflection permission |
| **Method.invoke()** vs. direct method call | Dynamic invocation vs. compile-time checked call |
| **Class.forName()** vs. **SomeType.class** | Loading/looking up a class by dynamic name vs. compile-time known type |

## 16. Common errors and resolutions

| Error or misconception | Situation | Resolution |
|---|---|---|
| **NullPointerException** iterating record components | Calling **getRecordComponents()** on a non-record class | Check **isRecord()** first |
| **ClassCastException** casting Type to Class | Component typed **List<String>** | Handle **ParameterizedType** |
| Assuming **getClass()** stores an object's generic arguments | Directly instantiated **ArrayList<String>** | Distinguish declared generic signatures from type erasure |
| Annotation not readable at runtime | Annotation defaults to non-RUNTIME retention | Declare **@Retention(RUNTIME)** |
| Reading a type-use annotation with **component.getAnnotation()** | Annotation sits on type argument **List<@A String>** | Use **getAnnotatedType()** and **AnnotatedParameterizedType** |
| Relying on **getDeclaredFields()** order | Order is not guaranteed | For records, use **getRecordComponents()** |
| Calling **getDeclaredMethod("f", List<String>.class)** | No class literal exists for parameterized types | Pass **List.class** to look up the method, then read generic metadata |
| **IllegalAccessException** on invoke | Member is not accessible | Prefer public APIs; check module config |
| **InaccessibleObjectException** on setAccessible | Package not opened for deep reflection | Adjust design or use scoped **opens** |
| Discarding cause of **InvocationTargetException** | Inner method/constructor threw an error | Read **getCause()** and preserve context |
| Trying to mutate a record's final field | Wanting to update a component | Create a new record via constructor |
| Assuming annotations enforce validation automatically | Metadata has not been read by a framework | Build a validator or use an appropriate framework |
| Retrieving arbitrary parameter names after compilation | Class lacks parameter-name metadata | Use **-parameters** when needed; record components have their own API |
| Using reflection in every service class | Increases complexity and loses static checks | Use reflection at framework boundaries where genuinely needed |
| Passing untrusted class names to **Class.forName** | Plugins/config externally controlled | Use an allowlist and validate configuration |

## 17. Practice exercise

Build a schema generator tool for records:

~~~java
record User(
    String userId,
    java.util.List<String> roles,
    java.util.Map<String, Integer> scores
) {}
~~~

Requirements:

1. A **describe(Class<?> type)** method must only accept records; if not a record, report a clear error.
2. For each component, output **name**, **raw type**, and **generic type**, in exact declaration order.
3. For the **roles** component, extract **String** from **List<String>** using **ParameterizedType**.
4. For the **scores** component, extract the two type arguments **String** and **Integer** from **Map<String, Integer>**.
5. Create a declaration annotation **@Label** with **@Target(RECORD_COMPONENT)** and **@Retention(RUNTIME)** to display a localized label.
6. Add a type-use annotation to a generic element, then read it using **AnnotatedParameterizedType**.
7. Write a test for an ordinary class to ensure code does not iterate a **null** array.
8. Verify the framework does not need deep reflection into private fields when only reading record components and invoking public accessors.

This exercise helps build the right mindset: **metadata is modeled with types**, not just arbitrary concatenated strings.

## 18. Key takeaways

- **Reflection** lets you inspect Java types and members at runtime; use it only when dynamic metadata or invocation is genuinely required.
- **Class<?>** is the entry point for checking types and reading method, field, constructor, generic, and record metadata.
- **Class.isRecord()** checks whether a class is a record.
- **Class.getRecordComponents()** returns **RecordComponent** objects in declaration order, or **null** for non-record types.
- **RecordComponent.getName/getType/getGenericType/getAccessor** are the core APIs for describing records.
- **getType()** returns **Class<?>**; **getGenericType()** returns **Type** which may retain declared type arguments.
- **Type** has forms **Class**, **ParameterizedType**, **TypeVariable**, **WildcardType**, and **GenericArrayType**; do not cast everything to Class.
- **Type erasure** means runtime objects do not carry full generic arguments themselves, yet class/method/component signatures can retain generic metadata.
- Annotations meant to be read at runtime must have appropriate retention; **RECORD_COMPONENT** and **TYPE_USE** are distinct positions.
- **getAnnotatedType()** is used to find type-use annotations, including inside parameterized types.
- Reflection must respect module access; **exports** does not mean **opens**, and **setAccessible(true)** does not bypass all module boundaries.
- Avoid modifying record fields via reflection; read via accessors and create new records via constructors.
- Inspect invocation errors via **InvocationTargetException.getCause()**, cache metadata intentionally, and never let untrusted data dictate which classes/methods get called.

## References

- [Java SE 27 API — Class](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Class.html)
- [Java SE 27 API — RecordComponent](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/RecordComponent.html)
- [Java SE 27 API — java.lang.reflect](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/package-summary.html)
- [Java SE 27 API — Type](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Type.html)
- [Java SE 27 API — ParameterizedType](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/ParameterizedType.html)
- [Java SE 27 API — TypeVariable](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/TypeVariable.html)
- [Java SE 27 API — WildcardType](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/WildcardType.html)
- [Java SE 27 API — GenericArrayType](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/GenericArrayType.html)
- [Java SE 27 API — AnnotatedParameterizedType](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/AnnotatedParameterizedType.html)
- [Java SE 27 API — AccessibleObject](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/AccessibleObject.html)
- [Java SE 27 API — Method](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Method.html)
- [Java Language Specification, Java SE 27 — §8.10 Record Classes](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.10)
- [Java Language Specification, Java SE 27 — §9.6.4.1 Annotation Target](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-9.html#jls-9.6.4.1)
