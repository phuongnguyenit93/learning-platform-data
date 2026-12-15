# Matching classes, interfaces, subtypes, and array references

## 1. How `instanceof` determines whether a type matches

The `instanceof` type pattern checks the actual runtime reference type of the object. The type written in the pattern can be a class, an interface, or an array type. If the object matches, the pattern variable is bound to that same object under the declared static type.

Example:

~~~java
Object candidate = "Java";

if (candidate instanceof String text) {
    System.out.println(text.toUpperCase());
}
~~~

`candidate` has static type `Object`, while the actual object is a `String`. The check matches and the variable `text` has static type `String`.

Pattern matching for `instanceof` is an official syntax introduced in Java 16 (JEP 394). The matching rules for classes, interfaces, and arrays below are Java's reference-type rules, which continue to apply in modern versions.

## 2. Matching classes and subclasses

### 2.1. A superclass-type pattern accepts subclass objects as well

Suppose there is a document hierarchy:

~~~java
abstract class Document {
    String title;
}

final class Invoice extends Document {
    int invoiceNumber;
}
~~~

An `Invoice` object is also a `Document`, because `Invoice` extends `Document`:

~~~java
Object candidate = new Invoice();

if (candidate instanceof Document document) {
    System.out.println("This is a document");
}
~~~

The pattern `Document document` matches the `Invoice` object. The variable `document` has static type `Document`; it does not automatically take on the type `Invoice` just because the object's runtime class is `Invoice`.

If you need members specific to the subclass, check with a more specific pattern:

~~~java
if (candidate instanceof Invoice invoice) {
    System.out.println(invoice.invoiceNumber);
}
~~~

Thus, a superclass pattern is typically used to handle shared behavior; a subclass pattern is used when you genuinely need behavior specific to that class.

### 2.2. Branching across subtypes

When you need to handle certain subtypes differently, place more specific patterns before more general ones:

~~~java
static String describe(Object candidate) {
    if (candidate instanceof Invoice invoice) {
        return "Invoice number " + invoice.invoiceNumber;
    }
    if (candidate instanceof Document document) {
        return "Document: " + document.title;
    }
    return "Other object";
}
~~~

If you place the `Document` branch first, an `Invoice` matches that branch immediately and never reaches the `Invoice` branch. Therefore, when branching down an inheritance tree, handle specific subtypes first, then the general parent type.

### 2.3. `instanceof` does not require an exact runtime class match

`candidate instanceof Document document` means the object is assignable to type `Document`, including instances of subclasses. It is not an exact runtime class comparison requiring the object to have class `Document` itself.

If business logic genuinely requires an exact runtime class, you can compare `getClass()` after handling `null`:

~~~java
Object candidate = new Invoice();

if (candidate != null && candidate.getClass() == Invoice.class) {
    System.out.println("Exactly class Invoice");
}
~~~

Comparing `getClass()` is a different requirement from checking a subtype. In object-oriented design, prefer `instanceof` when you want to accept subclasses and leverage polymorphism.

## 3. Matching interfaces and implementing classes

### 3.1. An object matches an interface implemented by its class

A pattern can declare an interface type. An object matches if its actual class implements that interface, either directly or through a superclass:

~~~java
interface Exportable {
    void export();
}

class Report implements Exportable {
    @Override
    public void export() {
        System.out.println("Export report");
    }
}

class ArchivedReport extends Report {
}
~~~

Usage:

~~~java
Object candidate = new ArchivedReport();

if (candidate instanceof Exportable exportable) {
    exportable.export();
}
~~~

`ArchivedReport` extends `Report`, and `Report` implements `Exportable`. Consequently, an `ArchivedReport` object also matches the pattern `Exportable exportable`. The variable `exportable` has static type `Exportable`, so only members declared in the interface can be called.

### 3.2. Matching a superinterface of a subinterface

Interfaces also have inheritance relationships:

~~~java
interface Resource {
}

interface ReadableResource extends Resource {
    String read();
}

class FileResource implements ReadableResource {
    @Override
    public String read() {
        return "File content";
    }
}
~~~

A `FileResource` can match both patterns:

~~~java
Object candidate = new FileResource();

if (candidate instanceof Resource resource) {
    System.out.println("Is a resource");
}

if (candidate instanceof ReadableResource readable) {
    System.out.println(readable.read());
}
~~~

`ReadableResource` is a subtype of `Resource`, so an object implementing `ReadableResource` can also be viewed as a `Resource`. The static type of each pattern variable remains the type written in its corresponding pattern.

### 3.3. A class can implement multiple interfaces

Interfaces without a direct inheritance relationship can still both match the same object if the object's class implements both:

~~~java
interface Printable {
}

interface Auditable {
    void audit();
}

class ReportDocument implements Printable, Auditable {
    @Override
    public void audit() {
        System.out.println("Audit report");
    }
}
~~~

~~~java
Object candidate = new ReportDocument();

if (candidate instanceof Printable printable) {
    System.out.println("Printable");
}

if (candidate instanceof Auditable auditable) {
    auditable.audit();
}
~~~

Do not conclude that two interfaces cannot match simply because they do not extend each other. A class can implement multiple interfaces simultaneously, so the same object can satisfy multiple type patterns.

### 3.4. When can a class and interface type not match?

Whether a match is possible also depends on the static type of the source expression and valid type relationships. If the source type is a `final` class that does not implement a given interface, no subclass can extend that class to add the interface:

~~~java
final class FixedValue {
}

interface RunnableTask {
}

FixedValue candidate = new FixedValue();

// Invalid: FixedValue is final and does not implement RunnableTask.
// if (candidate instanceof RunnableTask task) {
//     ...
// }
~~~

Conversely, if the source type is a non-`final` class, a subclass could additionally implement the interface; the check may be valid if Java's type conversion rules permit that possibility. Therefore, consider the static type, inheritance relationships, and whether the class can be extended.

## 4. Matching array references

Arrays in Java are objects. Therefore, an expression of type `Object` can be tested with a pattern bearing an array type:

~~~java
Object candidate = new String[] { "Java", "16" };

if (candidate instanceof String[] words) {
    System.out.println(words.length);
    System.out.println(words[0]);
}
~~~

The variable `words` has static type `String[]`. After matching, you can access its length, elements, and operations for string arrays.

### 4.1. Reference arrays are covariant (*array covariance*)

Java allows an array of a reference type to be assigned to an array of the corresponding supertype. For instance, `String[]` is a subtype of `Object[]`:

~~~java
Object candidate = new String[] { "A", "B" };

if (candidate instanceof Object[] elements) {
    System.out.println(elements[0]);
}
~~~

The pattern `Object[] elements` matches a `String[]` object, because every `String` element is also an `Object`. The variable `elements` has static type `Object[]`, even though the runtime type of the array remains `String[]`.

Array covariance has a consequence worth noting:

~~~java
Object candidate = new String[] { "A", "B" };

if (candidate instanceof Object[] elements) {
    elements[0] = "Java"; // Valid
    // elements[1] = 16;  // Compiles but throws ArrayStoreException
}
~~~

The pattern check confirms that the object is an `Object[]` by subtype relationship, but it does not turn the actual `String[]` array into an array that can hold arbitrary `Object` instances. The JVM still checks the element type on writes; writing an `Integer` into a `String[]` array throws `ArrayStoreException`.

### 4.2. Primitive arrays are not `Object[]`

Arrays with primitive elements are still objects, but `int[]` is not a subtype of `Object[]`:

~~~java
Object candidate = new int[] { 10, 20, 30 };

if (candidate instanceof int[] numbers) {
    System.out.println(numbers[0]);
}

// Does not match: int[] is not Object[].
if (candidate instanceof Object[] objects) {
    // Not executed.
}
~~~

`int` is a primitive type, not a reference subtype of `Object`. Therefore, an `int[]` array cannot be treated as an `Object[]`. This differs from `String[]`, because `String` is a reference type.

If you need to handle an arbitrary array generically, you can check `Object` or the interfaces implemented by all arrays, rather than assuming every array is an `Object[]`.

### 4.3. Multidimensional arrays are arrays of arrays

Multidimensional arrays in Java are actually arrays whose elements can each be another array:

~~~java
Object matrix = new int[][] {
    { 1, 2 },
    { 3, 4 }
};

if (matrix instanceof Object[] rows) {
    System.out.println(rows.length);
    if (rows[0] instanceof int[] firstRow) {
        System.out.println(firstRow[0]);
    }
}
~~~

`int[][]` is an array whose elements have type `int[]`. Each `int[]` is an object, so `int[][]` can match `Object[]`. However, `int[][]` is not `Object[][]`, because `int[]` is not a subtype of `Object[]`.

With a two-dimensional string array, the relationship is different:

~~~java
Object matrix = new String[][] {
    { "A", "B" },
    { "C" }
};

if (matrix instanceof Object[][] rows) {
    System.out.println(rows[0][0]);
}
~~~

`String[][]` can match `Object[][]`, because `String[]` is a subtype of `Object[]`.

### 4.4. Every array is an Object and implements Cloneable and Serializable

In Java, all array types are reference subtypes of `Object` and implement the two marker interfaces `Cloneable` and `java.io.Serializable`. This is true even for primitive arrays:

~~~java
Object candidate = new int[] { 1, 2, 3 };

if (candidate instanceof Cloneable cloneable) {
    System.out.println("Array supports cloning");
}

if (candidate instanceof java.io.Serializable serializable) {
    System.out.println("Array can be serialized by Java's mechanism");
}
~~~

The patterns above check the interfaces implemented by the array object. They do not mean `int[]` can match `Object[]`; those two type relationships are distinct.

## 5. Summary of matching relationships

| Actual object type | Pattern | Result |
| --- | --- | --- |
| `Invoice` extending `Document` | `Document document` | Matches |
| `ArchivedReport` extending a class implementing `Exportable` | `Exportable exportable` | Matches |
| `FileResource` implementing `ReadableResource`, which extends `Resource` | `Resource resource` | Matches |
| `ReportDocument` implementing two interfaces | `Printable printable` or `Auditable auditable` | Both match |
| `String[]` | `Object[] elements` | Matches due to array covariance |
| `int[]` | `Object[] elements` | Does not match |
| `int[][]` | `Object[] rows` | Matches |
| `int[][]` | `Object[][] rows` | Does not match |
| Any array | `Cloneable value` | Matches |

## 6. How to choose the right pattern

- Use a superclass pattern when you want to handle all subtypes via shared behavior.
- Use a subclass pattern when you need members or behavior specific to that subtype; place specific branches before general ones.
- Use an interface pattern when you only care about the capability/contract the object provides, even when multiple classes are not in the same inheritance branch.
- Use a concrete array pattern such as `String[]` or `int[]` when you need to work with elements in their exact type.
- Use `Object[]` only when accepting any array whose elements are reference types; one-dimensional primitive arrays such as `int[]` do not match.
- Remember that array covariance can lead to `ArrayStoreException` when writing an element of the wrong runtime type.

**Remember:** a type pattern matches according to the object's type relationships and does not require the runtime class name to match the pattern type. Inheritance, interface implementation, and array subtyping rules govern the match; the type declared in the pattern determines which members the pattern variable can use.
