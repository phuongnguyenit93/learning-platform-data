# Reference Types, null, and the Difference Between Values and Objects

In Java 27, a variable with a reference type stores a **reference value** that can be used to access an object. The variable itself and the object are two distinct concepts. Multiple variables can reference the same object; a variable can also reference no object at all, when its value is **null**.

Understanding this difference clearly helps you read and design Java programs more accurately, especially when working with comparisons, assignments, method parameters, potentially absent data, and **NullPointerException** errors.

## 1. Values and objects are two different concepts

Java has two broad groups of data types: primitive types and reference types.

| Characteristic | Primitive types | Reference types |
|---|---|---|
| Example types | **int**, **long**, **double**, **boolean** | **String**, **Person**, **int[]**, **List<String>** |
| Value stored by a variable | A primitive value of that type | A reference value pointing to an object or **null** |
| Can hold null | No | Yes |
| The **==** operator | Compares primitive values | Compares two reference values by object identity |
| Can invoke methods | Cannot invoke methods on the primitive value itself | Can invoke methods through a non-null reference |

Example:

~~~java
int age = 27;
String name = "An";
~~~

**age** is a primitive-type variable. The value **27** is stored according to the language model of type **int**.

**name** is a reference-type variable. The value of **name** is a reference to a **String** object representing the content "An".

This can be visualized as follows:

~~~text
age
 |
 +----> int value: 27


name
 |
 +----> reference to String object "An"
~~~

The diagram only illustrates the relationship at a conceptual level. Java does not specify that a reference value must be a memory address readable from Java code. Programmers cannot perform pointer arithmetic on references as in some other languages.

### 1.1. Which types are reference types?

Reference types include:

- **Class types:** String, Object, Integer, and classes you define.
- **Interface types:** Runnable, List<E>, and interfaces you define. A variable of an interface type can reference an object of a class that implements that interface.
- **Array types:** such as int[], String[], and Person[][]. Arrays are also objects in Java.
- **Enum types:** enumerated types you declare with the `enum` keyword.
- **Record types:** record classes declared with the `record` keyword.

Example:

~~~java
class ReferenceTypeExamples {
    enum Status {
        NEW, IN_PROGRESS, DONE
    }

    void show() {
        String title = "Java";
        int[] scores = {8, 9, 10};
        Runnable task = () -> System.out.println("Running");
        Status status = Status.NEW;
    }
}
~~~

The variables **title**, **scores**, **task**, and **status** are all reference-type variables. They can hold the value `null` if declared with a reference type and not yet assigned another valid reference.

### 1.2. Objects have state and identity

An object typically has:

- **State:** the current data of its fields and the data that the object manages.
- **Behavior:** the methods that the object provides.
- **Identity:** the ability to distinguish one specific object from another object, even when they have the same state.

For example, two Person objects with the same name can still be two distinct objects:

~~~java
class Person {
    String name;

    Person(String name) {
        this.name = name;
    }
}

Person first = new Person("An");
Person second = new Person("An");
~~~

The two objects have the same initial state (both have `name` equal to "An"), but are created by two separate `new` invocations. Therefore, **first** and **second** reference two different objects.

This creates an important distinction between **equality of content** and **being the same object**. The following section analyzes how to check these two cases.

## 2. Reference variables and assignment

When assigning one reference variable to another reference variable, Java copies the **reference value**. Assignment does not automatically create a copy of the object.

~~~java
Person first = new Person("An");
Person second = first;
~~~

After the assignment, the two variables reference the same object:

~~~text
first  ----+
           |
           +------> Person object { name = "An" }
           |
second ----+
~~~

You can observe the object sharing:

~~~java
second.name = "Binh";

System.out.println(first.name);  // Binh
System.out.println(second.name); // Binh
~~~

Changes made through **second** are visible when accessed through **first**, because both reference the same object.

### 2.1. Reassigning a variable does not mean modifying the old object

Consider further:

~~~java
Person first = new Person("An");
Person second = first;

first = new Person("Binh");

System.out.println(first.name);  // Binh
System.out.println(second.name); // An
~~~

After the reassignment statement, **first** references the new object. **second** still references the old object.

~~~text
first  --------> New Person object { name = "Binh" }

second --------> Old Person object { name = "An" }
~~~

Reassigning a variable only changes the reference value stored by that variable. It does not automatically alter other variables and does not modify the state of the old object.

### 2.2. final with reference variables

The **final** keyword can prevent a reference variable from being reassigned after it has been initialized:

~~~java
final Person person = new Person("An");

person.name = "Binh"; // Valid: modifies object state
// person = new Person("Lan"); // Compilation error: cannot reassign a final variable
~~~

Here, **final** protects the variable's reference value from reassignment. It does not by itself make the object immutable.

If you want an immutable object, the class design must control the state of the object itself—for example, using **private final** fields, providing no mutator methods, and not exposing mutable data that can be changed from outside.

## 3. What is the null value?

**null** is a special literal representing **no reference to an object**. It can be assigned to any variable with a reference type.

~~~java
String name = null;
Person person = null;
int[] numbers = null;
~~~

The three variables above have reference types, but currently do not reference any object.

**null** is not:

- The number **0**.
- The empty string **""**.
- The value **false**.
- A special object on which you can invoke methods.
- A value that can be directly assigned to a primitive-type variable.

Example:

~~~java
String empty = "";
String missing = null;

System.out.println(empty.isEmpty()); // true
System.out.println(missing == null); // true
~~~

An empty string is a String object of length 0. **null** indicates the absence of a reference to a String object.

### 3.1. null is only used with reference types

Valid examples:

~~~java
String text = null;
Object value = null;
Integer count = null;
~~~

Invalid examples:

~~~java
// int count = null;       // Compilation error
// boolean active = null;  // Compilation error
~~~

You also cannot use **null** as an explicit declared type:

~~~java
// null value; // There is no declared type named null
~~~

For local variables using **var**, the compiler needs to infer the type from the initializer expression. **null** standing alone does not provide enough type information for inference:

~~~java
// var value = null; // Compilation error
String value = null;  // Valid because the type is explicitly declared
~~~

### 3.2. Default values of reference variables

If a field with a reference type is not explicitly initialized, Java assigns a default value of **null**.

~~~java
class Account {
    String owner;       // Defaults to null
    Integer balance;    // Defaults to null
    int retryCount;     // Defaults to 0
    boolean enabled;    // Defaults to false
}
~~~

Conversely, a local variable must be assigned a value before being read:

~~~java
void printName() {
    String name;
    // System.out.println(name); // Compilation error: local variable has not been initialized
}
~~~

Do not rely on the default `null` value as a way to model missing data states if the program can represent that state more explicitly. Define the contract of fields and methods: whether data is required, and how absence should be handled.

## 4. Comparing two reference values: == and equals

One of the common mistakes when working with objects is using **==** to check whether two objects have the same content.

In Java, distinguish between:

- **Identity:** two references point to the same object.
- **Logical equality:** two objects are considered equal according to rules defined by their type.

### 4.1. The == operator

For primitive types, **==** compares values:

~~~java
int a = 10;
int b = 10;

System.out.println(a == b); // true
~~~

For reference types, **==** checks whether two reference values point to the same object (or whether both are `null`, in which case the result is also `true`).

~~~java
Person first = new Person("An");
Person second = first;
Person third = new Person("An");

System.out.println(first == second); // true
System.out.println(first == third);  // false
System.out.println(first == null);   // false
System.out.println((Person) null == null); // true
~~~

**first** and **second** reference the same object. **third** references a different object, even though the two objects may have the same content.

### 4.2. The equals method

**equals** is a method inherited from the **Object** class. The default implementation in Object behaves identically to identity comparison. Classes can override this method to define what it means for two objects to be logically equal.

Example with String:

~~~java
String first = new String("Java");
String second = new String("Java");

System.out.println(first == second);      // false
System.out.println(first.equals(second)); // true
~~~

These are two different String objects, yet they have the same sequence of characters. String defines `equals` to compare string contents.

When you want to compare contents, use the equality method provided by the data type instead of defaulting to **==**.

### 4.3. Why should you not compare strings with ==?

String literals can be stored in the string pool. Therefore, two variables initialized from the same literal may reference the same object:

~~~java
String a = "Java";
String b = "Java";

System.out.println(a == b);      // May be true due to string interning
System.out.println(a.equals(b)); // true
~~~

However, that does not turn **==** into a way to check string contents. The result of **==** depends on whether the two variables hold the same reference.

Always use **equals** to compare string contents:

~~~java
if ("Java".equals(language)) {
    System.out.println("Learning Java");
}
~~~

Writing it this way also avoids a NullPointerException if **language** is `null`, because the receiver of the method call is a non-null string literal.

### 4.4. The contract of equals and hashCode

When overriding **equals**, a class must adhere to the method's contract. Key properties include:

- **Reflexive:** `x.equals(x)` must be `true`.
- **Symmetric:** if `x.equals(y)` is `true`, then `y.equals(x)` must also be `true`.
- **Transitive:** if `x.equals(y)` and `y.equals(z)` are `true`, then `x.equals(z)` must also be `true`.
- **Consistent:** if the state relevant to comparison has not changed, repeated calls must return consistent results.
- For any non-null object, `x.equals(null)` must be `false`.

If two objects are equal according to `equals`, they must have the same `hashCode` value. The converse is not required: two objects with the same `hashCode` are not necessarily equal.

This rule is especially important when objects are used as keys in a **HashMap** or elements in a **HashSet**.

For example, if a class defines `equals` based on an account ID, `hashCode` must also be computed based on that account ID. Do not let the two methods use different criteria.

### 4.5. Safe comparison when a value may be null

Calling a method on a variable that is currently `null` causes a NullPointerException:

~~~java
String input = null;

// input.equals("Java"); // NullPointerException
~~~

If either value may be `null`, use **Objects.equals**:

~~~java
import java.util.Objects;

String first = null;
String second = null;

System.out.println(Objects.equals(first, second)); // true
System.out.println(Objects.equals(first, "Java"));  // false
~~~

**Objects.equals(a, b)** handles the cases:

| a | b | Result |
|---|---|---|
| null | null | true |
| null | "Java" | false |
| "Java" | null | false |
| "Java" | "Java" | true if the two strings have equal contents |

For arrays, the `equals` inherited from Object does not compare element contents. Use **Arrays.equals** for one-dimensional arrays or **Arrays.deepEquals** when you need deep comparison of nested arrays:

~~~java
import java.util.Arrays;

int[] first = {1, 2, 3};
int[] second = {1, 2, 3};

System.out.println(first == second);              // false
System.out.println(first.equals(second));         // false
System.out.println(Arrays.equals(first, second)); // true
~~~

## 5. Passing reference variables to methods

Java always passes arguments by value (pass-by-value). When an argument is a reference variable, the **reference value is copied** into the method's formal parameter.

Example:

~~~java
class Box {
    String label;

    Box(String label) {
        this.label = label;
    }
}

public class Main {
    static void changeLabel(Box box) {
        box.label = "Changed";
    }

    public static void main(String[] args) {
        Box original = new Box("Initial");

        changeLabel(original);

        System.out.println(original.label); // Changed
    }
}
~~~

The **box** parameter and the **original** variable are two separate reference variables, but initially both hold a reference value pointing to the same object. Thus, modifying the object's state through **box** is observed through **original**.

This does not mean Java uses pass-by-reference. That can be demonstrated by reassigning the parameter:

~~~java
static void replace(Box box) {
    box = new Box("New object");
}

public static void main(String[] args) {
    Box original = new Box("Initial object");

    replace(original);

    System.out.println(original.label); // Initial object
}
~~~

The assignment **box = new Box(...)** only changes the local parameter variable **box**. It does not change the **original** variable at the call site.

Points to remember:

- An object's state can be modified if the parameter and the outer variable reference the same mutable object.
- The local parameter reference variable can be changed by reassigning the parameter.
- You cannot directly change the reference value stored in the caller's variable by reassigning the parameter.
- If the object is immutable, a method cannot modify that object's state through normal APIs; the method may return a new object instead.

## 6. Aliases and the consequences of multiple variables referencing the same object

When multiple variables reference the same object, they are called aliases of that object.

~~~java
List<String> first = new ArrayList<>();
List<String> second = first;

second.add("Java");

System.out.println(first); // [Java]
~~~

Two differently named variables access the same list. This is valid behavior and is commonly used when passing objects between methods. However, aliasing can make state changes hard to track if multiple parts of a program hold references to a mutable object.

### 6.1. Distinguishing copying a reference from copying an object

~~~java
List<String> source = new ArrayList<>();
source.add("Java");

List<String> alias = source; // Only copies the reference value

List<String> copy = new ArrayList<>(source); // Creates a new list
~~~

Then:

~~~java
alias.add("Kotlin");
copy.add("Go");

System.out.println(source); // [Java, Kotlin]
System.out.println(alias);  // [Java, Kotlin]
System.out.println(copy);   // [Java, Go]
~~~

**alias** shares the list with **source**. **copy** is a different list.

However, **new ArrayList<>(source)** only creates a **shallow copy**. The elements inside the list are still copied references. If an element is a mutable object, the new list and the old list can still reference the same element objects.

Example:

~~~java
List<Person> people = new ArrayList<>();
people.add(new Person("An"));

List<Person> copiedPeople = new ArrayList<>(people);

copiedPeople.get(0).name = "Binh";

System.out.println(people.get(0).name); // Binh
~~~

The list was copied, but the Person object inside was not copied. If a deep copy is needed, you must explicitly determine which objects need copying and how each object's state should be copied. Java does not automatically perform a deep copy when assigning references or constructing a new collection from an existing one.

### 6.2. Immutable objects help reduce aliasing risks

An immutable object does not allow its observable state to change after initialization. Common examples include **String**, wrapper classes such as **Integer**, and many date-time classes in **java.time**.

If multiple parts of a program reference an immutable object, they can read data without worrying about another part modifying that object's state.

Records also help create immutable data types conveniently, though note that a record only makes its components `final` fields; it does not automatically guarantee that every object referenced by a component is immutable.

~~~java
import java.util.ArrayList;
import java.util.List;

record Team(List<String> members) {
}
~~~

The **members** field of the record cannot be reassigned after initialization, but the list passed in may still be mutable:

~~~java
List<String> names = new ArrayList<>();
names.add("An");

Team team = new Team(names);

names.add("Binh");
System.out.println(team.members()); // [An, Binh]
~~~

If data protection is needed, create an appropriate copy and expose an unmodifiable read view. That must be done intentionally in the constructor or accessor; records do not automatically perform deep copies.

## 7. null and NullPointerException

**NullPointerException (NPE)** occurs when a program attempts an operation requiring access to an object through a null reference value.

Example:

~~~java
String name = null;
System.out.println(name.length()); // NullPointerException
~~~

Some common cases:

| Operation | Example that can cause NPE |
|---|---|
| Invoking an instance method | `name.length()` when `name` is null |
| Accessing an instance field | `person.name` when `person` is null |
| Accessing an array element | `items[0]` when `items` is null |
| Getting array length | `items.length` when `items` is null |
| Unboxing a null wrapper | `int count = boxedCount;` when `boxedCount` is null |
| Synchronizing on a null monitor | `synchronized (lock)` when `lock` is null |

An NPE typically occurs at the point where the program uses the null value. Therefore, when reading a stack trace, locate the first line belonging to application code and inspect the reference expressions used on that line.

### 7.1. null when unboxing wrapper types

Classes such as **Integer**, **Long**, **Double**, and **Boolean** are reference types that wrap primitive values. When converting a wrapper to a primitive, Java performs unboxing.

~~~java
Integer quantity = null;
int count = quantity; // NullPointerException
~~~

There is no primitive value corresponding to `null`, so the unboxing operation cannot complete.

If a value may be absent, check before unboxing:

~~~java
Integer quantity = null;

if (quantity != null) {
    int count = quantity;
    System.out.println(count);
}
~~~

### 7.2. Checking for null with conditionals

The simplest approach is checking before use:

~~~java
String name = null;

if (name != null) {
    System.out.println(name.length());
} else {
    System.out.println("No name provided");
}
~~~

The **&&** and **||** operators use short-circuit evaluation. Thus, you can write a null check before invoking a method:

~~~java
String name = null;

if (name != null && name.startsWith("A")) {
    System.out.println("Name starts with A");
}
~~~

The right-hand side of **&&** is evaluated only when the left-hand side is `true`, so **name.startsWith** is not called if **name** is `null`.

### 7.3. Using Objects.requireNonNull to enforce contracts

If a method requires a mandatory argument to be non-null, check it immediately at the method boundary:

~~~java
import java.util.Objects;

class UserService {
    void register(String username) {
        Objects.requireNonNull(username, "username must not be null");

        System.out.println("Registering: " + username);
    }
}
~~~

**Objects.requireNonNull** returns the reference if the value is non-null; if the value is `null`, the method throws NullPointerException. This makes input preconditions explicit and causes errors to surface close to where data enters the system.

### 7.4. Using default values when appropriate

If `null` means an optional value was not provided and business rules allow a default, you can use the ternary operator or **Objects** utilities.

~~~java
import java.util.Objects;

String name = null;
String displayName = Objects.requireNonNullElse(name, "Guest");
~~~

**Objects.requireNonNullElse** returns the first argument if non-null; otherwise it returns the fallback value. When the first argument is `null`, the fallback value must also be non-null; if both are `null`, the method throws NullPointerException.

If creating the default value is expensive or should happen conditionally, use **Objects.requireNonNullElseGet** with a Supplier:

~~~java
String name = null;
String displayName =
        Objects.requireNonNullElseGet(name, () -> "Guest");
~~~

Do not mechanically replace every `null` with an empty string or zero. Choose defaults based on business meaning; for example, having no account balance is different from a balance of 0.

## 8. Using Optional to represent potentially absent results

**Optional<T>** is a reference type used to represent a result that may or may not have a value. It is useful when a method needs to communicate clearly that the result might be absent.

~~~java
import java.util.Optional;

class UserRepository {
    Optional<String> findUsernameById(long id) {
        if (id == 1L) {
            return Optional.of("An");
        }

        return Optional.empty();
    }
}
~~~

Callers can handle the result:

~~~java
UserRepository repository = new UserRepository();
Optional<String> result = repository.findUsernameById(1L);

String username = result.orElse("Anonymous user");
System.out.println(username);
~~~

Commonly used methods:

| Method | Purpose |
|---|---|
| **Optional.empty()** | Creates an Optional containing no value |
| **Optional.of(value)** | Creates an Optional containing a non-null value; throws NPE if null |
| **Optional.ofNullable(value)** | Creates an empty Optional if the value is null |
| **isPresent()** | Checks whether a value is present |
| **ifPresent(action)** | Performs an action if a value is present |
| **map(function)** | Transforms the contained value if present |
| **orElse(other)** | Gets the contained value or a fallback value |
| **orElseGet(supplier)** | Gets the contained value or invokes a supplier to produce a fallback |
| **orElseThrow()** | Gets the value or throws NoSuchElementException if empty |

Example with **map**:

~~~java
Optional<String> username = Optional.of("An");

String upperName = username
        .map(String::toUpperCase)
        .orElse("UNKNOWN");

System.out.println(upperName); // AN
~~~

Do not call **get()** without checking the Optional's state. If the Optional is empty, `get()` throws NoSuchElementException. Typically, use **map**, **orElse**, **orElseGet**, **orElseThrow**, or **ifPresent** to express handling clearly.

**Optional** is generally best suited as the return type for methods whose result may not exist. Do not automatically wrap every field, parameter, or collection element in Optional; follow API contracts and project conventions.

Also remember that an Optional variable itself is still a reference variable. A method designed to return Optional should return **Optional.empty()** rather than returning `null` to represent an absent result.

## 9. Special cases to remember

### 9.1. Wrapper classes and comparison

Wrapper classes such as **Integer** are reference types. When using **==** between two wrappers, you are comparing references, not the wrapped numeric values.

~~~java
Integer first = Integer.valueOf(1000);
Integer second = Integer.valueOf(1000);

System.out.println(first.equals(second)); // true
~~~

Do not rely on **==** to compare wrappers. Certain boxed values may be reused from a cache under Java's rules, causing **==** to sometimes return `true` even when you did not intend to compare identity. Use **equals** to compare wrapper values, or convert to primitives when guaranteed non-null.

~~~java
Integer first = 1000;
Integer second = 1000;

boolean sameValue = first.equals(second);
~~~

If a wrapper can be `null`, check for null or use **Objects.equals** before unboxing.

### 9.2. Records: equal by components, yet still objects

Records automatically generate methods such as **equals**, **hashCode**, and **toString** based on the declared components.

~~~java
record Point(int x, int y) {
}

Point first = new Point(3, 4);
Point second = new Point(3, 4);

System.out.println(first.equals(second)); // true
System.out.println(first == second);      // false
~~~

Two records with equal components under record rules can be considered equal according to `equals`, but each `new` invocation still creates a distinct object. Thus, **==** and **equals** still have different meanings.

If a component is an array, note that component comparison via array `equals` does not automatically compare element contents. Consider component data types and define equality matching your requirements.

### 9.3. Arrays are objects

Arrays in Java are reference types and can hold `null`:

~~~java
String[] names = {"An", "Binh"};
String[] missingNames = null;

System.out.println(names.length); // 2
// System.out.println(missingNames.length); // NPE
~~~

When assigning arrays:

~~~java
int[] first = {1, 2};
int[] second = first;

second[0] = 99;

System.out.println(first[0]); // 99
~~~

The two variables reference the same array. If you need to copy a one-dimensional array, you can use **Arrays.copyOf** or **clone**:

~~~java
import java.util.Arrays;

int[] original = {1, 2, 3};
int[] copy = Arrays.copyOf(original, original.length);

copy[0] = 99;

System.out.println(original[0]); // 1
System.out.println(copy[0]);     // 99
~~~

For multidimensional arrays, copying the outer array does not automatically deep-copy the subarrays.

### 9.4. instanceof with null

The **instanceof** type check returns `false` if the left-hand expression is `null`:

~~~java
Object value = null;

System.out.println(value instanceof String); // false
~~~

With pattern matching for `instanceof`, the pattern variable is only in scope/available when the object is non-null and matches the checked type:

~~~java
Object value = "Java";

if (value instanceof String text) {
    System.out.println(text.toUpperCase());
}
~~~

This syntax both checks the type and binds the **text** variable of type String in the matching branch.

## 10. Choosing how to represent absent data

Not every case of missing data should use `null`. Determine the meaning of that state before choosing a representation.

| Case | Typically suitable representation | Meaning |
|---|---|---|
| An object that must exist | Require non-null and validate at API boundaries | Missing object is an input error or invalid state |
| Search result that may not exist | **Optional<T>** as return type | Not found is a valid outcome |
| A required text field that is invalid | Validate and report validation error | Empty string and null need to be distinguished |
| A list with no elements | Empty collection | A list exists, currently containing zero elements |
| An optional parameter with a valid default | Default value or **Objects.requireNonNullElse** | Missing input is replaced by a default rule |
| Uninitialized state in an object model | null only when the contract permits and checks exist | No object reference yet |

Certain collection factories such as **List.of(...)**, **Set.of(...)**, and **Map.of(...)** do not accept null elements or null keys/values. Other collection implementations may permit null. Read the specific API contract rather than assuming all collections handle null identically.

## 11. Comprehensive example

The following example combines reference types, null, comparisons, and Optional in a user lookup scenario.

~~~java
import java.util.Objects;
import java.util.Optional;

record User(long id, String name) {
    User {
        Objects.requireNonNull(name, "name must not be null");
    }
}

class UserService {
    private final User user = new User(1L, "An");

    Optional<User> findById(long id) {
        if (user.id() == id) {
            return Optional.of(user);
        }

        return Optional.empty();
    }

    String displayName(long id) {
        return findById(id)
                .map(User::name)
                .orElse("User not found");
    }
}

public class Main {
    public static void main(String[] args) {
        UserService service = new UserService();

        System.out.println(service.displayName(1L));
        System.out.println(service.displayName(2L));

        User first = new User(10L, "Binh");
        User second = new User(10L, "Binh");

        System.out.println(first == second);
        System.out.println(first.equals(second));
    }
}
~~~

Output:

~~~text
An
User not found
false
true
~~~

In the example:

1. **User** is a record, a reference type.
2. The record constructor validates that **name** is not null.
3. **findById** returns **Optional<User>** to represent found or not found cases.
4. **displayName** uses **map** and **orElse** to transform the result into display text.
5. Two User objects are created separately, so **first == second** is `false`.
6. Records generate **equals** based on components, so two objects with equal components return `true` when calling **equals**.

## 12. Checklist when working with reference types

When designing or reading Java code, verify:

- Is the variable a primitive type or a reference type?
- Can the reference value be `null` under the program's contract?
- Does the assignment copy a reference value or create a new object?
- Can two variables reference the same mutable object?
- When comparing, do you want to check object identity (**==**) or content equality (**equals**)?
- If using **equals**, does that class define appropriate equality and implement **hashCode** consistently?
- Could an NPE occur when calling methods, accessing fields, indexing arrays, or unboxing?
- Should an absent state be represented by `null`, `Optional`, an empty collection, or an explicit status type?
- If copying a collection or array, is it a shallow copy or a deep copy?
- Does the object need to be immutable to reduce risks when multiple parts of the program share references?

## Official references

- [Java Language Specification, Java SE 27 — Types, Values, and Variables (Chapter 4)](https://docs.oracle.com/javase/specs/jls/se27/html/jls-4.html)
- [Java Language Specification, Java SE 27 — Expressions (Chapter 15), Equality Operators](https://docs.oracle.com/javase/specs/jls/se27/html/jls-15.html)
- [Object API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Object.html)
- [Objects API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Objects.html)
- [Optional API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Optional.html)
- [Arrays API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Arrays.html)
- [Record API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Record.html)
