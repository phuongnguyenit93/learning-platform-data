# Pass-by-Value Parameter Passing and Object State Mutation

When a Java method is invoked, the arguments are evaluated and their values are passed into the corresponding parameters. Java always **passes parameters by value** (*pass-by-value*). For primitive types, the copied value is a number, character, or boolean value. For reference types, the copied value is the reference to the object.

This distinction explains a common source of confusion: a method can mutate the state of an object held by the caller, yet it cannot reassign the caller's reference variable by assigning to the parameter inside the method. This lesson covers that mechanism, how to avoid unintended side effects, and how to design APIs with clear contracts in Java 27.

## 1. Java Passes Arguments by Value

When a method is called, Java creates local parameters for that invocation. Each parameter receives a copy of the corresponding argument's value. A parameter is a local variable of the method; it is not an alias for the variable on the caller side.

### 1.1. With Primitive Types

The following example passes an `int` value into a method:

```java
public class PrimitiveArgumentDemo {
    static void increase(int value) {
        value++;
        System.out.println("Inside method: " + value);
    }

    public static void main(String[] args) {
        int score = 10;

        increase(score);

        System.out.println("After call: " + score);
    }
}
```

Output:

```text
Inside method: 11
After call: 10
```

When `increase(score)` is called, the value `10` is copied into the `value` parameter. The `value++` operation only updates that local variable. The `score` variable in `main` still holds `10`.

The same applies to the remaining primitive types: `byte`, `short`, `char`, `long`, `float`, `double`, and `boolean`. Passing an array does not fall under this case because arrays in Java are objects and array variables are reference variables.

### 1.2. With Reference Types

A reference variable does not directly contain an object's state. It holds a reference value used to access the object. When passing a reference variable to a method, **the reference value is copied** into the parameter.

Because both the caller's variable and the parameter can refer to the same object, the method can invoke methods that mutate that object's state. However, the two reference variables remain two independent variables.

```java
class Person {
    private String name;

    Person(String name) {
        this.name = name;
    }

    String getName() {
        return name;
    }

    void setName(String name) {
        this.name = name;
    }
}

public class ReferenceArgumentDemo {

    static void rename(Person person) {
        person.setName("Binh");
    }

    static void replaceParameter(Person person) {
        person = new Person("Chi");
    }

    public static void main(String[] args) {
        Person original = new Person("An");

        rename(original);
        System.out.println(original.getName());

        replaceParameter(original);
        System.out.println(original.getName());
    }
}
```

Output:

```text
Binh
Binh
```

In `rename`, the `person` parameter and the `original` variable refer to the same `Person` object. Calling `setName` modifies that object's state, so `original.getName()` sees the new name.

In `replaceParameter`, `new Person("Chi")` creates a different object and assigns the new reference only to the local variable `person`. The `original` variable in `main` still refers to the initial object. When the method finishes, the local parameter is no longer used.

This is why it is inaccurate to say Java passes objects by reference. Java passes by value; the value copied in this case is the reference itself.

## 2. Distinguishing Object Mutation from Parameter Reassignment

The following operations have different meanings:

| Operation inside the method | Effect on the caller |
| --- | --- |
| `person.setName("Binh")` | Mutates the object both references point to; caller observes the change |
| `person = new Person("Chi")` | Changes only the local reference; caller's reference variable is unchanged |
| `person = null` | Assigns null only to the local parameter; caller's variable is unchanged |
| `person.name = "Binh"` (if accessible) | Mutates the object's field; caller observes the change |

Example with assigning null:

```java
static void clearLocalReference(Person person) {
    person = null;
}

Person person = new Person("An");
clearLocalReference(person);
System.out.println(person.getName()); // Still An
```

Assigning `null` to a parameter neither deletes the object nor clears the reference on the caller side. An object is only eligible for garbage collection when there are no longer reachable reference paths from the program (along with related reachability conditions).

### Visualizing Two Reference Variables

Suppose the caller has a `customer` variable referring to object `Person A`. When calling `rename(customer)`, Java copies that reference value into the `person` parameter:

```text
Before the call:
customer ───────┐
               v
             Person A

Inside the method:
customer ───────┐
               v
             Person A
               ^
person ─────────┘
```

If `person.setName(...)` is called, object `Person A` changes. If `person = new Person(...)` is executed, only the arrow from `person` moves to the new object; `customer` still points to `Person A`.

## 3. Observable Object State Mutation

An object with mutable state (*mutable*) allows methods to update its internal data. When multiple reference variables point to that object, all of them observe the new state.

```java
public class AccountDemo {
    static class Account {
        private int balance;

        Account(int balance) {
            this.balance = balance;
        }

        void deposit(int amount) {
            if (amount <= 0) {
                throw new IllegalArgumentException("amount must be positive");
            }
            balance = Math.addExact(balance, amount);
        }

        int getBalance() {
            return balance;
        }
    }

    static void depositBonus(Account account, int bonus) {
        account.deposit(bonus);
    }

    public static void main(String[] args) {
        Account account = new Account(1_000);

        depositBonus(account, 250);

        System.out.println(account.getBalance()); // 1250
    }
}
```

The `depositBonus` method does not replace the caller's `account` variable. It receives a copy of the reference and calls `deposit` on the same object. The balance state changes, so the caller reads the new balance.

This also means a method can produce a *side effect* beyond its return value: modifying an object that the caller is using. When designing an API, explicitly state whether the method modifies passed-in objects.

### 3.1. Multiple Parameters Can Refer to the Same Object

Two parameters do not necessarily represent two distinct objects. A caller can pass the same variable into both positions:

```java
static void copyName(Person source, Person target) {
    target.setName(source.getName());
}

Person person = new Person("An");
copyName(person, person);
```

In this example, `source` and `target` refer to the same object. Reading the name and writing back that same name does not create a copy of the object. If an algorithm assumes two parameters are always distinct, results can be incorrect when the caller passes the same object.

When a method accepts multiple references that may alias (point to the same object), account for this case in your design and testing. If aliasing is not permitted, specify and validate that condition in the API contract.

## 4. Immutable Objects and Parameters

An *immutable* object does not allow its observable state to change after creation. Common examples in Java include `String`, wrapper classes such as `Integer`, `Long`, `Boolean`, and `BigDecimal`.

With immutable objects, a method typically creates a new object and reassigns the local parameter. This does not change the reference variable on the caller side:

```java
static void appendSuffix(String text) {
    text = text + " Java";
    System.out.println(text);
}

String language = "Learn";
appendSuffix(language);
System.out.println(language);
```

Output:

```text
Learn Java
Learn
```

String concatenation creates a new `String` value. The `text` parameter is assigned the new reference, while `language` still refers to the original string.

Similarly, operations on wrapper types typically unbox the value, compute a primitive result, and then autobox if needed:

```java
static void increase(Integer count) {
    count = count + 1;
}

Integer count = 10;
increase(count);
System.out.println(count); // 10
```

`Integer` does not change its internal value. The expression `count + 1` produces a new `int` value, which is then autoboxed into an `Integer` for the local parameter. The caller's `count` variable retains its original value.

### Records Do Not Automatically Make All Inner Data Immutable

A record is a data type describing data components; the generated component fields are `private final`. However, if a component is a reference to a mutable object, that object's state can still change:

```java
import java.util.ArrayList;
import java.util.List;

record Team(List<String> members) { }

List<String> names = new ArrayList<>(List.of("An", "Binh"));
Team team = new Team(names);

names.add("Chi");
System.out.println(team.members()); // [An, Binh, Chi]
```

The `members` component cannot be reassigned directly after the record is created, but it refers to a mutable `List`. Therefore, a record is only *shallowly immutable* if its components refer to mutable objects.

## 5. Arrays and Collections: References Are Passed by Value

Arrays are objects. When passing an array into a method, the parameter receives a copy of the reference to the same array. The method can modify the array's elements, but assigning a new array to the parameter does not change the caller's array.

```java
import java.util.Arrays;

static void updateFirst(int[] values) {
    values[0] = 99; // Modifies the array referenced by the caller
}

static void replaceArray(int[] values) {
    values = new int[] {7, 8, 9}; // Changes only the local reference
}

int[] numbers = {1, 2, 3};
updateFirst(numbers);
replaceArray(numbers);

System.out.println(Arrays.toString(numbers)); // [99, 2, 3]
```

Collections are also objects. If a method adds or removes elements on the passed-in collection itself, the caller observes the changes:

```java
import java.util.ArrayList;
import java.util.List;

static void addMember(List<String> members) {
    members.add("Chi");
}

List<String> members = new ArrayList<>(List.of("An", "Binh"));
addMember(members);
System.out.println(members); // [An, Binh, Chi]
```

If the method only assigns a new collection to the parameter, the caller's variable does not change:

```java
static void replaceMembers(List<String> members) {
    members = new ArrayList<>(List.of("Dung"));
}
```

### 5.1. Varargs Are Also Represented as Arrays

A varargs parameter such as `String... names` is handled as an array inside the method. If the caller passes an existing array, the method receives a reference to that array and can modify its elements:

```java
import java.util.Arrays;

static void renameFirst(String... names) {
    if (names.length > 0) {
        names[0] = "New member";
    }
}

String[] names = {"An", "Binh"};
renameFirst(names);
System.out.println(Arrays.toString(names)); // [New member, Binh]
```

When calling `renameFirst("An", "Binh")`, the compiler creates an argument array for that call. In either case, the parameter-passing rule remains pass-by-value of the array reference. If the varargs elements are mutable objects, mutating the state of those element objects themselves can also be observed by the caller.

## 6. Why Cannot Two Caller Variables Be Swapped via Parameters?

A classic example used to illustrate pass-by-value is a method that attempts to swap two parameters:

```java
static void swap(Person first, Person second) {
    Person temporary = first;
    first = second;
    second = temporary;
}

Person a = new Person("An");
Person b = new Person("Binh");

swap(a, b);
System.out.println(a.getName()); // An
System.out.println(b.getName()); // Binh
```

`first` and `second` are two local reference variables receiving copies of the values from `a` and `b`. Swapping them only swaps the local references. The caller's `a` and `b` variables are not modified.

If you want to return two swapped values, represent the result with a data type and return it:

```java
record PersonPair(Person first, Person second) { }

static PersonPair swapped(Person first, Person second) {
    return new PersonPair(second, first);
}

PersonPair result = swapped(a, b);
a = result.first();
b = result.second();
```

The caller explicitly assigns the new results to `a` and `b`. This is a clear way for a method to provide multiple results without assuming pass-by-reference parameters.

## 7. API Design When Data Needs to Change

When writing a method, determine the purpose of each parameter: read-only, mutating object state, or producing a new result. The following options make APIs easier to understand and less prone to unexpected side effects.

### 7.1. Return a New Value When the Caller Should Receive Changes

If you want a variable on the caller side to receive a new reference, return the result and have the caller reassign it:

```java
static String normalizeName(String name) {
    return name == null ? "" : name.strip();
}

String name = "  An  ";
name = normalizeName(name);
```

For arrays or collections, you can also return an updated copy:

```java
import java.util.Arrays;

static int[] withUpdatedFirst(int[] source, int value) {
    int[] copy = Arrays.copyOf(source, source.length);
    if (copy.length > 0) {
        copy[0] = value;
    }
    return copy;
}

int[] values = {1, 2, 3};
values = withUpdatedFirst(values, 99);
```

This approach makes it clear that the method produces a new result; the input array is not modified.

### 7.2. Use a Named Result Type for Multiple Values

If you need to return multiple results, use a record or a result class instead of passing parameters and expecting the method to reassign them:

```java
import java.util.List;

record ValidationResult(boolean valid, List<String> errors) { }

static ValidationResult validate(String email) {
    if (email == null || email.isBlank()) {
        return new ValidationResult(false, List.of("Email is required"));
    }

    return new ValidationResult(true, List.of());
}
```

The caller receives a structured result value with meaningful field names. If a component contains a collection or mutable object, consider making a defensive copy in the constructor and when exposing data externally.

### 7.3. Be Explicit When a Method Mutates Input Objects

If state mutation is intentional, name the method and write API documentation to indicate that behavior. For example, `deposit`, `addMember`, `clear`, and `sortInPlace` suggest that the input object may be modified. Conversely, names like `withName`, `normalized`, or `copyOf` typically suggest that the method returns a new result.

Avoid mutating an input collection if the caller might be sharing it with other parts of the program without the API contract stating so clearly. Unexpected side effects easily cause hard-to-reproduce bugs, especially when multiple components refer to the same object.

## 8. Defensive Copies and Data Ownership

If a class retains a reference to an array or collection supplied by the caller, the caller can still modify that object after the constructor finishes. When a class needs to control its internal state, make a *defensive copy*.

### 8.1. Copying Arrays

```java
import java.util.Arrays;

public final class CodeSet {
    private final int[] codes;

    public CodeSet(int[] codes) {
        this.codes = Arrays.copyOf(codes, codes.length);
    }

    public int[] codes() {
        return Arrays.copyOf(codes, codes.length);
    }
}
```

The constructor copies the input data so the caller cannot mutate the internal array through the old reference. The `codes()` method also returns a copy so the caller cannot modify the internal array via the returned result.

Example:

```java
int[] source = {1, 2, 3};
CodeSet codeSet = new CodeSet(source);

source[0] = 99;
int[] exported = codeSet.codes();
exported[1] = 88;

System.out.println(Arrays.toString(codeSet.codes())); // [1, 2, 3]
```

### 8.2. Unmodifiable Collections

For collections, `List.copyOf` creates an unmodifiable list that does not reflect subsequent structural changes to the source collection:

```java
import java.util.ArrayList;
import java.util.List;

public final class TeamDirectory {
    private final List<String> names;

    public TeamDirectory(List<String> names) {
        this.names = List.copyOf(names);
    }

    public List<String> names() {
        return names;
    }
}
```

`List.copyOf` rejects a null collection and null elements. The result is a list to which elements cannot be added, removed, or replaced. In this example, the elements are immutable `String`s, so sharing the elements is safe.

Another option is `Collections.unmodifiableList`. That method creates a view that disallows modification through the view itself, but the view still reflects changes to the backing collection if the backing collection is modified elsewhere. If you need an independent snapshot, copy first and then wrap with an unmodifiable view, or use `List.copyOf` when its null rules fit.

### 8.3. Shallow Copy and Deep Copy

Copying an array or collection usually copies only the outer structure. Elements referring to mutable objects can still be shared:

```java
import java.util.ArrayList;
import java.util.List;

List<StringBuilder> source = new ArrayList<>();
source.add(new StringBuilder("Java"));

List<StringBuilder> copy = List.copyOf(source);
copy.get(0).append(" 27");

System.out.println(source.get(0)); // Java 27
```

`List.copyOf` does not copy each `StringBuilder`. Both lists still refer to the same element. If complete independence is needed, create copies of each mutable object according to your domain rules. Java does not provide a general-purpose deep-copy operation that is right for every type of object.

## 9. Null Parameters and Input Validation

Reference-type parameters can receive `null`, unless the API contract or validation mechanism ensures a non-null value. If a method does not accept null, validate right at the beginning of the method:

```java
import java.util.Objects;

static String normalize(String input) {
    Objects.requireNonNull(input, "input must not be null");
    return input.strip();
}
```

If null has a valid meaning, handle it in an explicit branch:

```java
static String displayName(String input) {
    if (input == null || input.isBlank()) {
        return "Name not provided";
    }
    return input.strip();
}
```

Null checking helps prevent NPEs when invoking methods or accessing fields. It does not change the parameter-passing rule: a null reference is simply a value copied into the parameter.

For mutable parameters, clearly define ownership: whether the method only reads, is allowed to modify, or needs to retain a copy. For public APIs, document these conditions clearly in Javadoc so callers know whether they can reuse the object after the call.

## 10. `final` Parameters Do Not Make Objects Immutable

A parameter can be declared `final` to prevent reassigning the parameter variable inside the method body:

```java
static void update(final Person person) {
    person.setName("Binh"); // Valid: mutates object state
    // person = new Person("Chi"); // Does not compile: final parameter
}
```

`final` locks reassignment of the reference variable `person`; it does not lock the state of the object that the variable refers to. If the object is mutable, the object's methods can still change its state.

Similarly, declaring a `final` reference variable on the caller side only prevents reassigning that variable:

```java
import java.util.ArrayList;
import java.util.List;

final List<String> names = new ArrayList<>();
names.add("An"); // Valid
// names = new ArrayList<>(); // Does not compile
```

To protect data, use immutable designs, defensive copies, or APIs that do not expose mutating operations. Simply adding `final` to a parameter is not enough to guarantee that.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| Java passes objects by reference | Java passes a copy of the reference value to the object |
| Assigning `parameter = new Object()` changes the caller's object | Only the local parameter receives the new reference |
| A method cannot alter an object on the caller side | A method can mutate the state of a shared mutable object |
| Passing an array copies all its elements | The parameter receives a copy of the reference to the same array |
| A `final` parameter makes the object immutable | `final` only prevents reassigning the parameter variable |
| Records are always deeply immutable | Reference components can point to mutable objects |
| `List.copyOf` deep-copies every element | It creates an unmodifiable list; referenced elements can still be shared |
| You can write `swap(a, b)` to swap two caller variables | Reassigning two parameters only swaps local references; return a result instead |

## 12. Comprehensive Example: Mutating an Object vs. Returning a New Object

The following example illustrates two different API contracts: `renameInPlace` mutates the state of the passed-in object; `renamedCopy` creates and returns a new object.

```java
public class PersonUpdateDemo {
    static final class Person {
        private final String id;
        private String name;

        Person(String id, String name) {
            this.id = id;
            this.name = name;
        }

        String id() {
            return id;
        }

        String name() {
            return name;
        }

        void rename(String name) {
            this.name = name;
        }
    }

    static void renameInPlace(Person person, String newName) {
        person.rename(newName);
    }

    static Person renamedCopy(Person person, String newName) {
        return new Person(person.id(), newName);
    }

    static void replaceOnlyParameter(Person person) {
        person = new Person("temporary", "Does not change caller");
    }

    public static void main(String[] args) {
        Person original = new Person("P-01", "An");

        renameInPlace(original, "Binh");
        System.out.println(original.name()); // Binh

        Person copy = renamedCopy(original, "Chi");
        System.out.println(original.name()); // Binh
        System.out.println(copy.name());     // Chi

        replaceOnlyParameter(original);
        System.out.println(original.name()); // Binh
    }
}
```

`renameInPlace` mutates the original object; `renamedCopy` returns an independent object; `replaceOnlyParameter` only reassigns the local parameter. Method names and return conventions help callers recognize the effect of each API.

## 13. Practical Principles

- Remember that Java always passes parameters by value, for both primitive types and reference types.
- Distinguish the copied reference value from the object that the reference points to.
- Determine whether a method mutates input object state or only produces a new result.
- Do not expect parameter reassignment to change the caller's reference variable.
- Consider the case where two parameters refer to the same object.
- Use a result type, record, or result class when multiple values need to be returned.
- Make defensive copies when a class needs to control input and output arrays or collections.
- Remember that copying a collection is typically a shallow copy; mutable objects inside can still be shared.
- Use `final` to prevent variable reassignment when appropriate, but do not treat it as a mechanism for making objects immutable.
- Validate null and clearly document ownership and side effects in the API contract.

## References

- [Java Language Specification 27 — Chapter 15: Expressions, including method invocation and argument evaluation](https://docs.oracle.com/javase/specs/jls/se27/html/jls-15.html)
- [Java Language Specification 27 — §4.3.1 Objects](https://docs.oracle.com/javase/specs/jls/se27/html/jls-4.html#jls-4.3.1)
- [Java SE 27 API — List.copyOf](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection))
- [Java SE 27 API — Arrays.copyOf](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Arrays.html#copyOf(int[],int))
- [Java SE 27 API — Objects.requireNonNull](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Objects.html#requireNonNull(T,java.lang.String))
- [Java SE 27 API — Collections.unmodifiableList](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Collections.html#unmodifiableList(java.util.List))
