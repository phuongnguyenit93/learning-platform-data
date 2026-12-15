# Testing Metadata, Annotations, and Componentless Records

When writing a library or tool that uses Java Reflection to process records, testing only a record with a few components is not enough. The test suite needs to verify component order, data types, accessors, canonical constructors, annotations in their proper locations, and edge cases such as records with no components.

An easily confused point is that **an empty record is still a record**. For `record EmptyRecord() {}`, `Class.isRecord()` returns `true` and `getRecordComponents()` returns an empty array. For an ordinary class, `isRecord()` returns `false` and `getRecordComponents()` returns `null`. These two results have different meanings and must be tested separately.

This lesson belongs to the **Record Metadata** chapter of the **JAVA_VERSION_JAVA16** module. The record and reflection APIs were officially introduced in Java 16 and remain in use in modern Java. Testing examples use the JUnit Jupiter API, a common choice for testing Java code; the tests do not depend on collection entry ordering or constructor parameter names stored in bytecode.

## 1. Metadata Behaviors That Need Testing

For a record:

```java
record Person(String name, int age) {}
```

You can verify the following behaviors:

| Behavior | API | What to assert |
| --- | --- | --- |
| Identify record | `Class.isRecord()` | Returns `true` for a record |
| Read components | `Class.getRecordComponents()` | Returns array in record header order |
| Read component name | `RecordComponent.getName()` | Name matches declaration |
| Read component type | `RecordComponent.getType()` | `Class<?>` type matches, including primitives |
| Read accessor | `RecordComponent.getAccessor()` | Accessor has matching name, zero parameters, and matching return type |
| Find canonical constructor | `Class.getDeclaredConstructor(...)` | Signature has parameter types and order matching components |
| Read annotation | `getAnnotation(...)` | Annotation appears in the proper declaration context |
| Read type annotation | `getAnnotatedType()` | Type-use annotation is read from the proper type layer |
| Componentless record | `getRecordComponents()` | Returns non-null array of length 0 |

A good test suite should assert both expected valid results and cases that must not be confused.

## 2. Distinguishing Empty Records and Non-Record Types

The following two declarations are different:

```java
record EmptyRecord() {}

class PlainClass {}
```

Reflection results:

| Type | `isRecord()` | `getRecordComponents()` |
| --- | :---: | --- |
| `EmptyRecord.class` | `true` | Empty array, not `null` |
| `PlainClass.class` | `false` | `null` |

An empty record still has a parameterless canonical constructor. It has no component accessors because it has no components.

Verification example:

```java
import java.lang.reflect.Constructor;
import java.lang.reflect.RecordComponent;

record EmptyRecord() {}

RecordComponent[] components =
        EmptyRecord.class.getRecordComponents();
Constructor<?> constructor =
        EmptyRecord.class.getDeclaredConstructor();

System.out.println(EmptyRecord.class.isRecord()); // true
System.out.println(components != null);           // true
System.out.println(components.length);            // 0
System.out.println(constructor.getParameterCount()); // 0
```

Do not write logic like:

```java
if (type.getRecordComponents().length > 0) {
    // Conclude this is a record
}
```

For ordinary classes, `getRecordComponents()` returns `null`, so accessing `length` can throw `NullPointerException`. For an empty record, the length is `0` even though the type is still a record. Use `isRecord()` to identify, then read components:

```java
if (type == null || !type.isRecord()) {
    throw new IllegalArgumentException("Expected a record class");
}

RecordComponent[] components = type.getRecordComponents();
// For a valid record, components is non-null; length may be 0.
```

## 3. Testing Component Order, Types, and Accessors

Declare a sample record:

```java
record Person(String name, int age) {}
```

Tests should verify:

- There are exactly two components.
- The first component is `name`, type `String.class`.
- The second component is `age`, type `int.class`.
- Corresponding accessors are `name()` and `age()`.
- Accessors take no parameters and return the exact component types.

Example:

```java
import java.lang.reflect.Method;
import java.lang.reflect.RecordComponent;

RecordComponent[] components = Person.class.getRecordComponents();

assert components.length == 2;
assert components[0].getName().equals("name");
assert components[0].getType() == String.class;
assert components[1].getName().equals("age");
assert components[1].getType() == int.class;

Method nameAccessor = components[0].getAccessor();
Method ageAccessor = components[1].getAccessor();

assert nameAccessor.getName().equals("name");
assert nameAccessor.getParameterCount() == 0;
assert nameAccessor.getReturnType() == String.class;
assert ageAccessor.getName().equals("age");
assert ageAccessor.getReturnType() == int.class;
```

Java `assert` statements only take effect when the JVM is run with the `-ea` option. In automated test suites, use your test framework's assertions to avoid depending on runtime flags.

## 4. Testing the Canonical Constructor

The canonical constructor accepts components in exact record header order. For `Person`, the runtime signature is:

```java
Person(String.class, int.class)
```

You can construct the signature from metadata rather than hardcoding it:

```java
RecordComponent[] components = Person.class.getRecordComponents();
Class<?>[] parameterTypes = new Class<?>[components.length];

for (int i = 0; i < components.length; i++) {
    parameterTypes[i] = components[i].getType();
}

Constructor<?> constructor =
        Person.class.getDeclaredConstructor(parameterTypes);

assert constructor.getParameterCount() == 2;
assert constructor.getParameterTypes()[0] == String.class;
assert constructor.getParameterTypes()[1] == int.class;
```

After finding the constructor, you can create an instance and check the accessors:

```java
Person person = (Person) constructor.newInstance("Mai", 28);

assert person.name().equals("Mai");
assert person.age() == 28;
```

This test also confirms that the primitive type `int` must be preserved in the constructor signature. Do not replace `int.class` with `Integer.class`.

Do not choose the constructor by taking the first element of `getDeclaredConstructors()`: a record can declare overloaded constructors and the constructor array order is not a rule for identifying the canonical constructor.

## 5. Testing Annotations in the Right Locations

Annotations used for runtime reflection need `RetentionPolicy.RUNTIME` retention. Targets must match the locations the test intends to verify.

Example of an annotation that can appear on the component, field, accessor, and canonical constructor parameter:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target({
        ElementType.RECORD_COMPONENT,
        ElementType.FIELD,
        ElementType.METHOD,
        ElementType.PARAMETER
})
@interface Trace {
    String value();
}

record TracedPerson(@Trace("person-name") String name) {}
```

Because the record does not explicitly declare an accessor or canonical constructor, the corresponding members are implicitly declared by the compiler. Annotations with matching targets apply at those locations.

Example reading each location:

```java
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.Parameter;
import java.lang.reflect.RecordComponent;

RecordComponent component =
        TracedPerson.class.getRecordComponents()[0];
Field field = TracedPerson.class.getDeclaredField("name");
Method accessor = component.getAccessor();
Constructor<?> constructor =
        TracedPerson.class.getDeclaredConstructor(String.class);
Parameter parameter = constructor.getParameters()[0];

assert component.getAnnotation(Trace.class) != null;
assert field.getAnnotation(Trace.class) != null;
assert accessor.getAnnotation(Trace.class) != null;
assert parameter.getAnnotation(Trace.class) != null;
```

If the goal is solely to verify annotations on the component, `RecordComponent.getAnnotation(...)` is enough. Field, method, and parameter sites should be tested separately because they are distinct metadata contexts.

## 6. Testing Declaration Annotations and Type-Use Annotations

An annotation with only the `TYPE_USE` target describes the data type, not the record component declaration:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface Sensitive {}

record Account(@Sensitive String secret) {}
```

Proper test:

```java
RecordComponent component =
        Account.class.getRecordComponents()[0];

assert component.getAnnotation(Sensitive.class) == null;
assert component.getAnnotatedType()
        .isAnnotationPresent(Sensitive.class);
```

If an annotation has both `RECORD_COMPONENT` and `TYPE_USE` targets, an annotation placed at the component site can apply simultaneously to the declaration and the type:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target({
        ElementType.RECORD_COMPONENT,
        ElementType.TYPE_USE
})
@interface DualTag {}

record TaggedAccount(@DualTag String secret) {}
```

In that case, both checks must find the annotation:

```java
RecordComponent component =
        TaggedAccount.class.getRecordComponents()[0];

assert component.getAnnotation(DualTag.class) != null;
assert component.getAnnotatedType()
        .isAnnotationPresent(DualTag.class);
```

This is a case where both APIs must be tested. Do not infer annotation placement solely from writing the annotation before the type.

## 7. Testing Annotations in Generic Types

An annotation may sit on a type argument rather than on the outermost type. For example:

```java
import java.util.List;
import java.util.Map;

record SearchIndex(
        List<Map<String, @Sensitive Integer>> entries
) {}
```

To verify the annotation on `Integer`, you need to traverse the `AnnotatedType` structure:

```java
import java.lang.reflect.AnnotatedParameterizedType;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.RecordComponent;

RecordComponent component =
        SearchIndex.class.getRecordComponents()[0];

AnnotatedParameterizedType listType =
        (AnnotatedParameterizedType) component.getAnnotatedType();
AnnotatedParameterizedType mapType =
        (AnnotatedParameterizedType)
                listType.getAnnotatedActualTypeArguments()[0];
AnnotatedType valueType =
        mapType.getAnnotatedActualTypeArguments()[1];

assert valueType.isAnnotationPresent(Sensitive.class);
```

Calling only `component.getAnnotatedType().getAnnotation(Sensitive.class)` will not find the annotation on the nested generic layer. The test must follow the exact type argument path.

For generic types without annotations, `getGenericType()` remains useful to verify the declared structure such as `List<Map<String, Integer>>`; whereas `getAnnotatedType()` is used when checking annotations on individual type layers.

## 8. Testing Retention

If `@Retention` is omitted, the default retention of an annotation is `CLASS`. The annotation may be stored in the class file, yet cannot be read via runtime Reflection.

You can create an annotation to verify this behavior:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.RECORD_COMPONENT)
@interface ClassRetentionTag {
    String value();
}

record RetentionSample(@ClassRetentionTag("internal") String name) {}
```

Test:

```java
RecordComponent component =
        RetentionSample.class.getRecordComponents()[0];

assert component.getAnnotation(ClassRetentionTag.class) == null;
```

When runtime reading is needed, explicitly declare:

```java
@Retention(RetentionPolicy.RUNTIME)
```

In tests, distinguish between the case where an annotation does not exist and the case where an annotation has the right target but its retention does not allow runtime Reflection to read it.

## 9. Comprehensive Test Suite with JUnit Jupiter

JUnit Jupiter provides assertions and a test lifecycle suitable for automated testing. To run the example, the project needs the JUnit Jupiter dependency in its test configuration and a corresponding test runner. The code below combines the key scenarios into one test class.

Save as `RecordMetadataTest.java`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedParameterizedType;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.Parameter;
import java.lang.reflect.RecordComponent;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

class RecordMetadataTest {

    @Retention(RetentionPolicy.RUNTIME)
    @Target({
            ElementType.RECORD_COMPONENT,
            ElementType.FIELD,
            ElementType.METHOD,
            ElementType.PARAMETER
    })
    @interface Trace {
        String value();
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target({
            ElementType.RECORD_COMPONENT,
            ElementType.TYPE_USE
    })
    @interface DualTag {}

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE_USE)
    @interface Sensitive {}

    @Target(ElementType.RECORD_COMPONENT)
    @interface ClassRetentionTag {}

    record Person(String name, int age) {}
    record EmptyRecord() {}
    record TracedPerson(@Trace("person-name") String name) {}
    record TaggedAccount(@DualTag String secret) {}
    record Account(@Sensitive String secret) {}
    record SearchIndex(
            List<Map<String, @Sensitive Integer>> entries
    ) {}
    record RetentionSample(
            @ClassRetentionTag String name
    ) {}

    static class PlainClass {}

    @Test
    void identifiesRecordAndOrdinaryClass() {
        assertTrue(Person.class.isRecord());
        assertFalse(PlainClass.class.isRecord());
        assertNull(PlainClass.class.getRecordComponents());
    }

    @Test
    void readsComponentsInDeclarationOrder()
            throws ReflectiveOperationException {
        RecordComponent[] components =
                Person.class.getRecordComponents();

        assertEquals(2, components.length);
        assertEquals("name", components[0].getName());
        assertEquals(String.class, components[0].getType());
        assertEquals("age", components[1].getName());
        assertEquals(int.class, components[1].getType());

        Method nameAccessor = components[0].getAccessor();
        Method ageAccessor = components[1].getAccessor();

        assertEquals("name", nameAccessor.getName());
        assertEquals(0, nameAccessor.getParameterCount());
        assertEquals(String.class, nameAccessor.getReturnType());
        assertEquals("age", ageAccessor.getName());
        assertEquals(int.class, ageAccessor.getReturnType());

        Constructor<?> constructor =
                Person.class.getDeclaredConstructor(
                        String.class, int.class);
        assertEquals(String.class, constructor.getParameterTypes()[0]);
        assertEquals(int.class, constructor.getParameterTypes()[1]);

        Person person = (Person) constructor.newInstance("Mai", 28);
        assertEquals("Mai", nameAccessor.invoke(person));
        assertEquals(28, ageAccessor.invoke(person));
    }

    @Test
    void treatsEmptyRecordAsRecordWithEmptyComponentArray()
            throws ReflectiveOperationException {
        assertTrue(EmptyRecord.class.isRecord());

        RecordComponent[] components =
                EmptyRecord.class.getRecordComponents();
        assertNotNull(components);
        assertEquals(0, components.length);

        Constructor<?> constructor =
                EmptyRecord.class.getDeclaredConstructor();
        assertEquals(0, constructor.getParameterCount());
        assertNotNull(constructor.newInstance());
    }

    @Test
    void readsRuntimeAnnotationAtEachApplicableDeclaration()
            throws ReflectiveOperationException {
        RecordComponent component =
                TracedPerson.class.getRecordComponents()[0];
        Field field = TracedPerson.class.getDeclaredField("name");
        Method accessor = component.getAccessor();
        Constructor<?> constructor =
                TracedPerson.class.getDeclaredConstructor(String.class);
        Parameter parameter = constructor.getParameters()[0];

        assertEquals(
                "person-name",
                component.getAnnotation(Trace.class).value());
        assertEquals(
                "person-name",
                field.getAnnotation(Trace.class).value());
        assertEquals(
                "person-name",
                accessor.getAnnotation(Trace.class).value());
        assertEquals(
                "person-name",
                parameter.getAnnotation(Trace.class).value());
    }

    @Test
    void distinguishesDeclarationAndTypeUseAnnotations() {
        RecordComponent typeUseComponent =
                Account.class.getRecordComponents()[0];
        assertNull(typeUseComponent.getAnnotation(Sensitive.class));
        assertTrue(typeUseComponent.getAnnotatedType()
                .isAnnotationPresent(Sensitive.class));

        RecordComponent dualComponent =
                TaggedAccount.class.getRecordComponents()[0];
        assertNotNull(dualComponent.getAnnotation(DualTag.class));
        assertTrue(dualComponent.getAnnotatedType()
                .isAnnotationPresent(DualTag.class));
    }

    @Test
    void findsAnnotationOnNestedGenericTypeArgument() {
        RecordComponent component =
                SearchIndex.class.getRecordComponents()[0];

        AnnotatedParameterizedType listType =
                (AnnotatedParameterizedType) component.getAnnotatedType();
        AnnotatedParameterizedType mapType =
                (AnnotatedParameterizedType)
                        listType.getAnnotatedActualTypeArguments()[0];
        AnnotatedType valueType =
                mapType.getAnnotatedActualTypeArguments()[1];

        assertTrue(valueType.isAnnotationPresent(Sensitive.class));
    }

    @Test
    void doesNotExposeClassRetentionAnnotationAtRuntime() {
        RecordComponent component =
                RetentionSample.class.getRecordComponents()[0];
        assertNull(component.getAnnotation(ClassRetentionTag.class));
    }
}
```

The tests above verify each metadata contract independently. When adding new records to an application, you can add corresponding tests rather than checking `isRecord()` only once.

## 10. Test Scenario Matrix

| Case | Expected result | Bug to catch |
| --- | --- | --- |
| Record with multiple components | Metadata array in header order | Erroneously sorting by name or type |
| Component with primitive type | `getType()` returns `int.class`, `long.class`, etc. | Confusing primitive with wrapper |
| Empty record | `isRecord() == true`, empty component array | Treating empty array as non-record |
| Ordinary class | `isRecord() == false`, component array is `null` | Calling `.length` on `null` |
| Runtime declaration annotation | Readable via `RecordComponent.getAnnotation()` | Wrong target or retention |
| Runtime type-use annotation | Readable via `getAnnotatedType()` | Erroneously reading via `getAnnotation()` |
| Annotation with both targets | Readable in both contexts | Checking only one API |
| Default retention annotation | Not readable via runtime Reflection | Assuming default is `RUNTIME` |
| Nested generics | Traverses `AnnotatedType` layers properly | Checking only the outermost type |
| Record with overloaded constructors | Locates canonical via component type list | Picking constructor by array position |

## 11. Principles for a Resilient Test Suite

- **Test contracts, not unguaranteed compiler details.** For example, verify component names and order without depending on how the compiler orders other methods in the class.
- **Do not rely on listed constructor order.** Locate the constructor via `getDeclaredConstructor(parameterTypes)`.
- **Do not rely on reflective parameter names.** These tests do not require the `-parameters` compiler option; parameter indices and types are enough to verify the canonical signature.
- **Distinguish null from an empty array.** Ordinary classes and empty records have different `getRecordComponents()` results.
- **Read annotations in the proper context.** Use `RecordComponent`, `Field`, `Method`, `Parameter`, or `AnnotatedType` according to target.
- **Keep runtime retention for Reflection tests.** Annotations with `CLASS` or `SOURCE` retention cannot be verified via runtime Reflection like `RUNTIME` annotations.
- **Run tests on JDK 16 or later.** Record metadata APIs do not exist in JDKs prior to Java 16.

## 12. Self-Check Exercise

Given the types:

```java
record Empty() {}
record Pair(String left, String right) {}
class Ordinary {}
```

Answer the following:

1. What does `Empty.class.isRecord()` return?
2. Is `Empty.class.getRecordComponents()` `null` or an empty array?
3. What does `Ordinary.class.getRecordComponents()` return?
4. What does `Pair.class.getRecordComponents()[1].getName()` return?
5. What parameter type order does `Pair`'s canonical constructor have?
6. Why shouldn't `getDeclaredConstructors()[0]` be used to find the canonical constructor?

**Answers:**

1. `true`.
2. An empty array of length `0`.
3. `null`, because `Ordinary` is not a record.
4. `"right"`.
5. `String.class`, `String.class`, in the order `left`, `right`.
6. Because a record can have overloaded constructors and constructor order in the array is not a rule for identifying the canonical constructor.

## Key Takeaways

**A record metadata test suite must distinguish empty records from ordinary classes, verify component order and constructors, and read annotations in their proper context.** An empty record has `isRecord() == true` and `getRecordComponents()` returning an empty array; an ordinary class has `false` and `null`. For annotations, check target, retention, and choose properly between `RecordComponent.getAnnotation()` and `getAnnotatedType()`. JUnit Jupiter helps package these contracts into automated tests that are easy to re-run when reflection or mapper libraries change.

## References

- [Oracle Java SE API — `Class.isRecord()` and `Class.getRecordComponents()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html)
- [Oracle Java SE API — `RecordComponent`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/RecordComponent.html)
- [Oracle Java SE API — `AnnotatedType` and `AnnotatedParameterizedType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedType.html)
- [Oracle Java SE API — `Constructor`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Constructor.html)
- [Oracle Java SE API — `ElementType` and `RetentionPolicy`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/ElementType.html)
- [JUnit 5 User Guide — JUnit Jupiter](https://junit.org/junit5/docs/current/user-guide/)
- [Java Language Specification — Record Classes](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10)
