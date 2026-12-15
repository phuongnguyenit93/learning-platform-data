# Comparing Type Patterns and Record Patterns on the Same Record

In Java 21, both type patterns and record patterns can test whether an object belongs to a record type. The difference lies in the data bound after matching: a type pattern keeps a reference to the entire object, whereas a record pattern deconstructs the record into its components for direct use by the program.

The examples throughout this article use the same type:

~~~java
record Point(int x, int y) {}
~~~

Given a value with a broad declared type such as Object, both of the following forms recognize a Point:

~~~java
if (value instanceof Point point) {
    System.out.println(point.x() + ", " + point.y());
}

if (value instanceof Point(int x, int y)) {
    System.out.println(x + ", " + y);
}
~~~

The first condition creates the variable point holding a reference to the record. The second condition checks the record type, then extracts the two components in declaration order, creating the variables x and y.

## 1. Type pattern: check the type and keep the whole object

A type pattern combines a type test with the declaration of a variable of the corresponding type. When the expression on the left-hand side of instanceof matches the specified type, the pattern variable is assigned that object and can be used within the scope determined to be safe by the compiler.

~~~java
record Point(int x, int y) {}

static void printPoint(Object value) {
    if (value instanceof Point point) {
        System.out.println("Point = " + point);
        System.out.println("x = " + point.x());
        System.out.println("y = " + point.y());
    }
}
~~~

Here:

- value instanceof Point checks whether the object is a Point.
- point is the pattern variable, with type Point, referencing the matched object itself.
- The program calls point.x() and point.y() when it needs to read the components.
- You can continue calling other methods on the record or pass the entire point to another method.

A type pattern fits when processing needs to keep the object as a single unit: passing the record to another layer, calling multiple methods, or using the object in a more complex expression.

## 2. Record pattern: check the type and deconstruct components

A record pattern also tests the record type, but simultaneously matches its components against the patterns written inside parentheses. The component variables receive the corresponding values and have either the declared component type or the inferred type when var is used.

~~~java
record Point(int x, int y) {}

static void printPoint(Object value) {
    if (value instanceof Point(int x, int y)) {
        System.out.println("x = " + x);
        System.out.println("y = " + y);
        System.out.println("sum = " + (x + y));
    }
}
~~~

In the pattern Point(int x, int y):

1. Point identifies the record type to match.
2. int x matches the first component and creates the variable x.
3. int y matches the second component and creates the variable y.
4. The entire record pattern matches only when the object is a Point and all inner component patterns match.

A record pattern reads components through the record's corresponding accessors. For Point, the values are obtained via x() and y(), but the accessor calls are expressed directly in the pattern so the processing code does not need to repeat those calls.

If you want the compiler to infer the component types, you can write:

~~~java
if (value instanceof Point(var x, var y)) {
    // x and y both have type int
    System.out.println(x + y);
}
~~~

A record pattern does not create a copy of Point; it binds variables to the component values of the matched object. If your processing needs a reference to the record itself, a type pattern usually expresses that intent more directly.

## 3. Placing both patterns side by side on the same data

The following program runs both approaches on the same Point value, making it clear which variables are created and which data can be accessed:

~~~java
public class PatternComparison {
    record Point(int x, int y) {}

    static void describe(Object value) {
        if (value instanceof Point point) {
            System.out.println("Type pattern:");
            System.out.println("  record = " + point);
            System.out.println("  coordinates = " + point.x() + ", " + point.y());
        }

        if (value instanceof Point(int x, int y)) {
            System.out.println("Record pattern:");
            System.out.println("  x = " + x);
            System.out.println("  y = " + y);
        }
    }

    public static void main(String[] args) {
        describe(new Point(3, 4));
        describe("not a point");
        describe(null);
    }
}
~~~

Compile with a JDK that supports Java 21:

~~~shell
javac --release 21 PatternComparison.java
java PatternComparison
~~~

With new Point(3, 4), both conditions match. The type pattern provides point, while the record pattern provides x and y. With a string or null, neither condition matches and the corresponding bodies do not run.

| Criterion | Type pattern Point point | Record pattern Point(int x, int y) |
|---|---|---|
| Purpose | Check the type and bind the entire object | Check the type and deconstruct components |
| Variables created | One variable point of type Point | Component variables x, y |
| Reading components | Call point.x(), point.y() as needed | Component values are bound directly in the pattern |
| Keeping record reference | Yes, via point | No variable representing the whole record is created |
| Nested patterns | Need to access component and then check further | Can write patterns directly for nested records |
| Best suited when | You need to use the object as a single unit | You mainly need the component values for processing |

The two approaches are not mutually exclusive across a program. Choose the pattern according to the data the processing block needs to use.

## 4. Deconstructing nested records

The difference becomes clearer when one record contains another record. With a type pattern, the program retrieves the nested component and then continues type checking. With a record pattern, you can describe the entire structure to match in one pattern.

~~~java
record Address(String city, String country) {}
record Customer(String name, Address address) {}

static void printCustomer(Object value) {
    // Type pattern: keep Customer, then access Address.
    if (value instanceof Customer customer
            && customer.address() instanceof Address address) {
        System.out.println(customer.name());
        System.out.println(address.city());
        System.out.println(address.country());
    }

    // Record pattern: deconstruct Customer and Address directly in the condition.
    if (value instanceof Customer(
            String name,
            Address(String city, String country))) {
        System.out.println(name);
        System.out.println(city);
        System.out.println(country);
    }
}
~~~

A nested pattern clearly expresses the data structure required by the processing branch. The compiler validates the record types and component counts against each record declaration. Each component pattern must continue to match its corresponding component value.

If you need both the Customer reference and the nested values, you can use a type pattern for Customer, then use a record pattern in the component check expression:

~~~java
if (value instanceof Customer customer
        && customer.address() instanceof Address(String city, String country)) {
    // Use customer for the whole object,
    // while using the deconstructed city and country.
    System.out.println(customer.name() + " lives in " + city + ", " + country);
}
~~~

## 5. Pattern variable scope

Variables declared in both type patterns and record patterns follow flow scoping: a variable can only be used at locations where control flow guarantees the pattern has matched.

Example with a type pattern:

~~~java
if (value instanceof Point point && point.x() > 0) {
    System.out.println(point.y());
}
~~~

The right-hand side of && is evaluated only when the left-hand side is true, so point is initialized and usable there. Inside the if body, the variable also remains in valid scope.

A record pattern works the same way:

~~~java
if (value instanceof Point(int x, int y) && x < y) {
    System.out.println("x is smaller than y");
}
~~~

The variables x and y are available only after the record pattern matches. They cannot be used after a condition that could complete without establishing that the pattern matched.

You can use a negated form with an early exit:

~~~java
if (!(value instanceof Point(int x, int y))) {
    return;
}

System.out.println(x + y);
~~~

After the if statement, control flow continues only when the pattern has matched, so x and y can be used.

## 6. Things to check when using record patterns

- **Valid record type:** a record pattern applies only to a declared record type; it is not a structural matching mechanism for arbitrary classes that happen to have similar accessors.
- **Correct component order:** inner patterns correspond to components in their declaration order in the record. Check the record declaration when reading a long pattern.
- **Complete component list:** the pattern must reflect the number of components matching the record type. When explicit types are not needed for components, use var to keep the code concise.
- **Null values:** an instanceof expression does not match null. Therefore, both value instanceof Point point and value instanceof Point(int x, int y) skip the branch when value is null.
- **Record accessors:** deconstruction retrieves values through the component accessors. If a record declares a custom accessor, that accessor is still the code invoked when the component is read; keep accessors simple and stable.
- **Do not confuse deconstruction with copying:** component variables receive the values returned by the accessors; a record pattern neither creates a new record nor mutates the original object.

## 7. Record patterns in switch

Java 21 also supports record patterns in pattern matching for switch. This is useful when selecting a branch based on record structure and processing components directly inside the branch:

~~~java
static String describe(Object value) {
    return switch (value) {
        case Point(int x, int y) -> "Point(" + x + ", " + y + ")";
        case null -> "null";
        default -> "another value";
    };
}
~~~

If a branch only needs the whole record, you can use a type pattern:

~~~java
static String describePoint(Object value) {
    return switch (value) {
        case Point point -> "Point(" + point.x() + ", " + point.y() + ")";
        case null -> "null";
        default -> "another value";
    };
}
~~~

The two examples are two independent ways of writing it. Within the same switch, you cannot place a type pattern covering every Point before a record pattern that also matches every Point, because the later branch will be dominated by the earlier branch. Order patterns by specificity and ensure each branch remains reachable.

## 8. Choosing the right pattern

| Processing Need | Preferred Syntax |
|---|---|
| Only need to confirm the value is a Point and keep the object | value instanceof Point point |
| Need the two coordinates for calculation or comparison | value instanceof Point(int x, int y) |
| Need to call multiple methods or pass the whole record elsewhere | Type pattern |
| Need to check a nested record structure | Nested record pattern |
| Need to keep the parent record while extracting child record components | Combine type pattern and record pattern |
| Need to branch by components in a switch | Record pattern in case |

A type pattern focuses on type identity and a reference to the object. A record pattern adds the ability to deconstruct data according to the record's structure. Once you understand clearly which variables are created and which components are matched, you can choose a concise form that accurately expresses the data your branch needs.
