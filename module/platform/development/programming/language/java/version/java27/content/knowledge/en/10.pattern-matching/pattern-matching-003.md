# Record Patterns and Deconstructing Nested Data

## 1. Why Record Patterns?

When processing data in Java, a program often has to determine an object's type, call its accessors, retrieve component values, and then continue inspecting nested objects inside. With a data model composed of multiple records, that chain of operations can become long and obscure the business intent.

A **record pattern** lets you express type checking and *deconstruction* of a record's components right inside a pattern matching expression. You can nest a record pattern inside another record pattern to traverse multiple layers of data following the exact declaration structure.

Example:

~~~java
record Point(int x, int y) {}

Object candidate = new Point(10, 20);

if (candidate instanceof Point(var x, var y)) {
    System.out.println("x=" + x + ", y=" + y);
}
~~~

When the object matches **Point**, the two variables **x** and **y** are declared and receive the values of the two record components. The compiler knows `x` and `y` have type **int**, matching the record declaration.

**Version scope:** Record patterns (JEP 440) became an official feature in Java 21; pattern matching for switch (JEP 441) also became official in Java 21. Unnamed patterns (JEP 456), using the underscore **_**, became official in Java 22. The examples in this lesson use standardized features, remain applicable in Java 27, and do not require enabling preview.

## 2. How Do Record Components Differ from Record Patterns?

A record declares a data structure through its components:

~~~java
record Coordinate(double latitude, double longitude) {}
~~~

That declaration creates a record type with components **latitude** and **longitude**, along with corresponding accessors. A record pattern does not create a new type; it **tests and deconstructs an existing value**:

~~~java
Object input = new Coordinate(10.82, 106.63);

if (input instanceof Coordinate(var lat, var lon)) {
    System.out.printf("%.2f, %.2f%n", lat, lon);
}
~~~

Structural breakdown:

| Syntax Element | Meaning |
|---|---|
| **Coordinate** in the record declaration | Name of the data type |
| **Coordinate(var lat, var lon)** in instanceof | Record pattern to match against |
| **var lat** | Local pattern variable receiving the first component's value |
| **var lon** | Local pattern variable receiving the second component's value |
| Body of **if** | Executes only when the entire pattern matches |

A record pattern uses the component order from the record declaration. Variable names in the pattern are chosen by the programmer and **do not have to match the accessor names**, but the number of subpatterns must equal the number of components. For instance, **Coordinate(var longitude, var latitude)** still compiles, yet the variables get assigned with swapped meanings because they receive values by position, not by name.

This is a major difference from accessor access: a pattern summarizes both the structure to match and the names of the values to use.

## 3. Comparison with instanceof Type Patterns

A **type pattern** tests the type and binds the entire object to one variable:

~~~java
Object candidate = new Coordinate(10.82, 106.63);

if (candidate instanceof Coordinate coordinate) {
    double lat = coordinate.latitude();
    double lon = coordinate.longitude();
    System.out.println(lat + " / " + lon);
}
~~~

A **record pattern** tests the type and then extracts the components directly:

~~~java
if (candidate instanceof Coordinate(var lat, var lon)) {
    System.out.println(lat + " / " + lon);
}
~~~

Both are useful. A type pattern makes sense when you need to keep the whole object to call multiple methods or pass it to another component. A record pattern makes sense when you care about the data structure and want to use the components immediately.

When a record has multiple components but only one value is needed, the record pattern must still provide a slot for every component. You can use the unnamed pattern **_** to ignore components you do not need to read, as explained later.

## 4. Deconstructing a Record Nested Inside Another Record

Suppose a delivery system models addresses and recipients using records:

~~~java
record Address(String city, String country) {}

record Recipient(String name, Address address) {}

record Shipment(String trackingId, Recipient recipient) {}
~~~

A `Shipment` contains a `Recipient`; a `Recipient` in turn contains an `Address`.

~~~mermaid
flowchart TD
    S[Shipment] --> I[trackingId: String]
    S --> R[recipient: Recipient]
    R --> N[name: String]
    R --> A[address: Address]
    A --> C[city: String]
    A --> K[country: String]
~~~

Conventional access approach:

~~~java
Object incoming = new Shipment(
    "S-001",
    new Recipient("Lan", new Address("Ha Noi", "VN"))
);

if (incoming instanceof Shipment shipment
        && shipment.recipient() != null
        && shipment.recipient().address() != null) {
    String city = shipment.recipient().address().city();
    System.out.println(city);
}
~~~

Writing it with a **nested record pattern**:

~~~java
if (incoming instanceof Shipment(
        var id,
        Recipient(var name, Address(var city, var country)))) {
    System.out.println(id + " - " + name + " - " + city);
}
~~~

The pattern directly describes three levels of structure:

1. The outermost value must be a **Shipment**.
2. The second component must match the **Recipient** record.
3. The **address** component of `Recipient` must match the **Address** record.
4. Only when all required parts match are the variables **id**, **name**, **city**, and **country** usable inside the **if** branch.

This eliminates manually chaining **shipment.recipient().address().city()** just to extract a few values. However, a nested record pattern does not replace all business validation steps: if the application needs to ensure non-empty strings, valid country codes, or positive quantities, validate them separately.

## 5. Matching Rules and Deconstruction Order

A record pattern consists of a **record class type** name and a list of subpatterns. This list must correspond in count and order to the record components.

~~~java
record Size(int width, int height) {}

// Valid: two components.
if (candidate instanceof Size(var width, var height)) {
    System.out.println(width * height);
}
~~~

Invalid examples:

~~~java
// Invalid: record Size has two components, but the pattern only has one.
// if (candidate instanceof Size(var width)) { ... }

// Invalid: ArrayList is not a record class type.
// if (candidate instanceof ArrayList(var first)) { ... }
~~~

A record pattern can have an empty component list if the record declares no components:

~~~java
record Ping() {}

Object value = new Ping();
if (value instanceof Ping()) {
    System.out.println("Ping received");
}
~~~

Not every object with accessors can use a record pattern. A regular class, even if it has **getX()** and **getY()** methods, cannot automatically be deconstructed using **ClassName(var x, var y)** syntax. For regular classes, use a type pattern and call the class's methods.

## 6. The var Keyword and Inferred Types

When using **var** in a component pattern, the compiler infers the type from the corresponding record component:

~~~java
record Pixel(int red, int green, int blue) {}

Object input = new Pixel(128, 64, 32);

if (input instanceof Pixel(var r, var g, var b)) {
    int average = (r + g + b) / 3;
    System.out.println(average);
}
~~~

Here `r`, `g`, and `b` are variables of type **int**. **var** does not mean dynamic typing or a generic `Object` type; it simply asks the compiler to infer a valid static type.

If you want to specify the types explicitly, you can write:

~~~java
if (input instanceof Pixel(int r, int g, int b)) {
    System.out.println(r + g + b);
}
~~~

The type declared in a pattern must be applicable to the component's type. If a component is **String**, you cannot arbitrarily write an incompatible pattern type. For a component with a general reference type, a specific type pattern can serve as an additional type check.

~~~java
record Attribute(Object value) {}

Object attribute = new Attribute("active");

if (attribute instanceof Attribute(String text)) {
    System.out.println(text.toUpperCase(java.util.Locale.ROOT));
}
~~~

The pattern **Attribute(String text)** only matches when the `value` component can match `String`. By contrast, **Attribute(var value)** extracts the component with static type `Object` without requiring it to be a `String`.

## 7. Generic Types and Multi-Level Inference

Records can be generic:

~~~java
record Box<T>(T value) {}
~~~

When the data type retains full generic information, the compiler can infer the type arguments of the record pattern:

~~~java
Box<Box<String>> nested =
    new Box<>(new Box<>("java-27"));

if (nested instanceof Box(Box(var text))) {
    System.out.println(text.toUpperCase(java.util.Locale.ROOT));
}
~~~

Here the nested patterns are inferred to match **Box<Box<String>>** and **Box<String>**; `text` is understood as `String`. No manual cast is required.

With generic records, you can also write the type arguments explicitly:

~~~java
Box<String> box = new Box<>("value");

if (box instanceof Box<String>(var content)) {
    System.out.println(content);
}
~~~

**Note on raw types and unchecked conversions:** Not every parameterized record pattern is valid with a raw-type input or insufficiently typed input. If checking requires an unchecked conversion, the compiler can reject the pattern. Maintain concrete generic types throughout the application instead of using raw types and unsafe casts.

Record patterns also do not automatically deconstruct elements inside a `List`, `Map`, or array. For example, **record Batch(List<Order> orders)** can only deconstruct the `orders` component into a `List`; iterating over each `Order` still requires a loop, Stream, or appropriate collection API.

## 8. Record Patterns in switch Expressions

Beyond **instanceof**, record patterns can appear in `switch` case labels. They help select behavior based on both **object type** and **internal data structure**.

~~~java
record Address(String city, String country) {}
record Customer(String name, Address address) {}
record Order(String id, Customer customer) {}

static String destination(Object payload) {
    return switch (payload) {
        case null -> "missing";
        case Order(var id, Customer(var name, Address(var city, var country))) ->
            id + " -> " + name + " @ " + city + ", " + country;
        case Order(var id, _) ->
            "order " + id + " has incomplete customer data";
        default -> "unsupported";
    };
}
~~~

Here, the first branch after **case null** matches `Order` instances that have non-null `Customer` and `Address`. The **Order(var id, _)** branch catches the remaining `Order` instances, including when `customer` is null. Finally, **default** handles objects that are not `Order`.

In a switch expression, branches must produce a value or complete abnormally, and the entire switch must be determined by the compiler to be *exhaustive*. If the selector can accept unlisted object types, add **default** or an appropriate general pattern.

A case pattern can precede another case, but must not render a later case impossible to match. Therefore, place **more specific branches first** and general or fallback branches afterward.

## 9. The when Guard: Checking Additional Business Conditions

A record pattern verifies structure, but does not automatically validate every internal value. The **when** guard lets you add conditions after the pattern has matched and pattern variables have been assigned.

~~~java
record Price(java.math.BigDecimal amount, String currency) {}
record Invoice(String id, Price price) {}

static String classify(Object value) {
    return switch (value) {
        case Invoice(var id, Price(var amount, var currency))
                when amount != null
                    && amount.signum() > 0
                    && "VND".equals(currency) ->
            "valid VND invoice: " + id;

        case Invoice(var id, _) ->
            "invoice needs review: " + id;

        case null -> "no invoice";
        default -> "not an invoice";
    };
}
~~~

Order of reading a guarded branch:

1. Test whether the object matches the record pattern.
2. If it matches, bind the pattern variables from the components.
3. Evaluate the **when** condition.
4. Only when the guard evaluates to true is that branch selected.

The example checks **amount != null** before **amount.signum()** to avoid `NullPointerException`. The **&&** operator uses short-circuit evaluation; the following expression runs only when the preceding condition is true.

**when** is not part of a record declaration. It is syntax belonging to switch labels with patterns. When only using `instanceof` in an `if`, you can combine conditions using **&&** instead of `when`.

~~~java
if (value instanceof Invoice(var id, Price(var amount, var currency))
        && amount != null
        && amount.signum() > 0) {
    System.out.println("Positive invoice: " + id);
}
~~~

A branch with **when** does not necessarily cover the entire record type, since the guard can evaluate to false. Place a fallback branch when the business model requires handling all cases.

## 10. Three Null Scenarios to Distinguish

Handling null is an important part of record patterns.

**Case A — The outermost value is null.** `null` itself **does not match a record pattern**:

~~~java
record Wrapper(String value) {}

Object input = null;
System.out.println(input instanceof Wrapper(var text)); // false
~~~

In a pattern switch, if the selector can be null, handle it with **case null** if null is a valid input. **default** does not replace `case null`.

**Case B — A reference component is null but captured with var.** A type pattern placed directly at a component position that is unconditional with respect to the component's type—such as **var text**—can match null:

~~~java
Object input = new Wrapper(null);

if (input instanceof Wrapper(var text)) {
    System.out.println(text == null); // true
}
~~~

Thus, using **var** does not prove the inner value is non-null. If you need to call methods on the extracted variable, check for null or design the record constructor to enforce invariants.

**Case C — A component must match a nested record pattern.** A nested record pattern likewise does not match null:

~~~java
record Child(String name) {}
record Parent(Child child) {}

Object input = new Parent(null);

System.out.println(input instanceof Parent(var child));        // true
System.out.println(input instanceof Parent(Child(var name))); // false
~~~

Summary:

| Value to Match | Pattern | Result |
|---|---|---|
| null at the outermost level | **Wrapper(var x)** | Does not match |
| Wrapper with a null value component | **Wrapper(var x)** | Matches, `x` receives null |
| Parent with a null child component | **Parent(Child(var name))** | Does not match |
| Parent with a null child component | **Parent(var child)** | Matches, `child` receives null |

In domain modeling, declare and check invariants when constructing the record rather than relying entirely on patterns to detect invalid data.

## 11. Ignoring Components with the Unnamed Pattern _

When a component does not need to be used, you can use **_** to represent an unnamed pattern. This feature has been official since Java 22.

~~~java
record User(String id, String displayName, int age) {}

Object candidate = new User("u-1", "Lan", 28);

if (candidate instanceof User(var id, _, _)) {
    System.out.println("User ID: " + id);
}
~~~

The **_** positions still participate in matching the record's structure without declaring variables that code can reference. When working with multi-component records, this avoids declaring unused names.

**_** in a component list acts as a pattern matching any value at that position, including null. It differs from placing a nested record pattern, which requires the component to be a non-null record object.

Example traversing only one nested branch and ignoring other values:

~~~java
if (incoming instanceof Shipment(
        _, Recipient(_, Address(var city, _)))) {
    System.out.println("Destination city: " + city);
}
~~~

Do not treat **_** as a normal variable name and try to read its value afterward. The underscore is a dedicated token for unnamed variables/patterns and intentionally cannot be referenced by name.

## 12. Scope and Lifetime of Pattern Variables

Pattern variables do not exist unconditionally everywhere. Java determines their scope using **flow scoping**: a variable can only be used where the program knows the pattern has definitely matched.

In `if`:

~~~java
Object value = new Coordinate(1.0, 2.0);

if (value instanceof Coordinate(var lat, var lon)) {
    System.out.println(lat + lon); // Valid
}

// System.out.println(lat); // Invalid outside matching scope
~~~

Short-circuit evaluation with **&&** can use the newly declared variables:

~~~java
if (value instanceof Coordinate(var lat, var lon)
        && lat >= -90 && lat <= 90) {
    System.out.println("Candidate latitude: " + lat);
}
~~~

With a **when** guard, variables from the pattern can be used in the guard itself and in the case body:

~~~java
switch (value) {
    case Coordinate(var lat, var lon) when lat > 0 ->
        System.out.println("Northern hemisphere: " + lon);
    case Coordinate(var lat, var lon) ->
        System.out.println("Other coordinate: " + lat);
    default -> System.out.println("Unknown");
}
~~~

Do not use the same pattern variable name twice in **the same pattern**. Conversely, reusing names across separate switch rules is generally valid because they belong to different branch scopes.

Do not try to access a pattern variable in an `else` branch or outside a block where the variable is no longer definitely assigned. If you need the value after an `if`, move the processing into the matching branch itself, or return an appropriate object/value.

## 13. Sealed Interfaces, Record Patterns, and Exhaustive Switches

When data variants are controlled, combining a **sealed interface** with records is very useful. A switch expression can cover the specific variants and use record patterns to extract their contents.

~~~java
sealed interface PaymentEvent permits Authorized, Declined {}

record Authorized(String paymentId, int amount) implements PaymentEvent {}
record Declined(String paymentId, String reason) implements PaymentEvent {}

static String summarize(PaymentEvent event) {
    return switch (event) {
        case Authorized(var id, var amount) ->
            "Authorized " + id + ", amount=" + amount;
        case Declined(var id, var reason) ->
            "Declined " + id + ": " + reason;
    };
}
~~~

Both direct variants are listed, so the switch expression can be verified as exhaustive without **default**. When a new variant is added to the **permits** clause, the compiler can require updating the switch upon recompilation.

If a general record pattern branch is replaced with an overly specific nested record pattern, note that the nested pattern may fail to match when a component is null or has a different subvariant. In that case, add branches for the remaining cases to preserve exhaustiveness.

Example of proper precedence ordering:

~~~java
record UserInfo(String name) {}
record UserCreated(String id, UserInfo user) {}

static String describe(Object event) {
    return switch (event) {
        case UserCreated(var id, UserInfo(var name))
                when name != null && !name.isBlank() ->
            "Created user " + name + " (" + id + ")";
        case UserCreated(var id, _) ->
            "Created user with incomplete info: " + id;
        case null -> "No event";
        default -> "Unknown event";
    };
}
~~~

If the **UserCreated(var id, _)** branch is moved to the top, the `UserInfo`-checking branch below would be shadowed because every `UserCreated` value is already accepted by the general branch first. The compiler can report a *dominated case label* error.

## 14. Record Accessors and Side Effects During Deconstruction

A record pattern looks like pure data extraction, but at runtime Java retrieves components by invoking the record's **accessors**.

Normal record example:

~~~java
record Person(String name, int age) {}
~~~

The pattern **Person(var name, var age)** requires retrieving values from the **name()** and **age()** accessors. When a record uses generated accessors and components only hold data values, this usage is clear and predictable.

However, Java allows records to declare explicit accessors. If an accessor has side effects, is expensive, or throws an exception, pattern matching can be affected as well. Under Java 27 rules, if invoking an accessor during record-pattern matching throws an exception, matching completes abruptly with **MatchException**, with the original exception as its cause.

Therefore:

- Keep record accessors simple, stable, and free of unnecessary side effects.
- Do not use record patterns to hide I/O operations or network queries inside accessors.
- Do not assume pattern matching always completes cleanly as true or false if an accessor can fail.
- For data containing collections or mutable objects, consider defensive copying and validation in the record constructor.

**Records do not automatically become deeply immutable**: components are final, but a component referencing a mutable `List` can still be modified through that reference if unprotected. Record patterns only read component values; they do not make a deep copy of the object graph.

## 15. Complete Practical Example: Parcel Routing

The example below combines nested records, guards, unnamed patterns, `case null`, and fallback handling. The full code can be saved in **ParcelRoutingDemo.java**.

~~~java
public class ParcelRoutingDemo {
    record Address(String city, String country) {}
    record Recipient(String name, Address address) {}
    record Parcel(String code, Recipient recipient) {}

    static String route(Object payload) {
        return switch (payload) {
            case null -> "MISSING";

            case Parcel(
                    var code,
                    Recipient(var name, Address(var city, var country)))
                    when "VN".equals(country) && "Ha Noi".equals(city) ->
                "LOCAL " + code + " -> " + name;

            case Parcel(
                    var code,
                    Recipient(var name, Address(var city, var country))) ->
                "STANDARD " + code + " -> " + city + ", " + country;

            case Parcel(var code, _) ->
                "INCOMPLETE " + code;

            default -> "UNSUPPORTED";
        };
    }

    public static void main(String[] args) {
        Object[] inputs = {
            new Parcel("P-101",
                new Recipient("Lan", new Address("Ha Noi", "VN"))),
            new Parcel("P-102",
                new Recipient("Minh", new Address("Da Nang", "VN"))),
            new Parcel("P-103", null),
            null,
            "unexpected"
        };

        for (Object input : inputs) {
            System.out.println(route(input));
        }
    }
}
~~~

Compile and run with JDK 27:

~~~bash
javac ParcelRoutingDemo.java
java ParcelRoutingDemo
~~~

Expected output:

~~~text
LOCAL P-101 -> Lan
STANDARD P-102 -> Da Nang, VN
INCOMPLETE P-103
MISSING
UNSUPPORTED
~~~

**Processing flow explanation:**

1. If `payload` is null, the switch selects **case null**.
2. If `payload` is a `Parcel` containing `Recipient` and `Address`, the program deconstructs `code`, `name`, `city`, and `country`.
3. The guard checks the specific local route; when the guard is not satisfied, the next `Parcel` branch can still match.
4. If `Parcel` lacks `Recipient` or `Address`, the nested record pattern does not match, but **Parcel(var code, _)** still matches.
5. Values not of type `Parcel` go to **default**.

The example intentionally allows some null components to illustrate how patterns fail and get handled by fallbacks. In real applications, validate invariants in the record constructor or at input boundaries instead of letting invalid objects travel deep into the system.

## 16. Testing Key Cases

For the `route` method in the previous example, the test suite should cover more than a single happy path. Small checks can be written as follows:

~~~java
static void verifyRouting() {
    Object local = new ParcelRoutingDemo.Parcel(
        "A", new ParcelRoutingDemo.Recipient(
            "An", new ParcelRoutingDemo.Address("Ha Noi", "VN")));

    Object incomplete = new ParcelRoutingDemo.Parcel("B", null);

    if (!ParcelRoutingDemo.route(local).startsWith("LOCAL")) {
        throw new AssertionError("Expected local route");
    }
    if (!"INCOMPLETE B".equals(ParcelRoutingDemo.route(incomplete))) {
        throw new AssertionError("Expected incomplete fallback");
    }
    if (!"MISSING".equals(ParcelRoutingDemo.route(null))) {
        throw new AssertionError("Expected null handling");
    }
    if (!"UNSUPPORTED".equals(ParcelRoutingDemo.route(42))) {
        throw new AssertionError("Expected unsupported type");
    }
}
~~~

When integrating into a test suite, convert these checks into unit tests using your project's testing framework. Also add cases for false guards, null reference components, empty string data, generic records, and sealed hierarchy variant changes if applicable.

If a custom accessor can throw an exception, add tests for that error path instead of assuming patterns always return false when data access fails.

## 17. Common Errors and Limitations to Remember

| Issue | Cause | How to Handle |
|---|---|---|
| Record pattern fails to compile on a regular class | Deconstruction syntax only applies to record class types | Use a type pattern and the class's accessors |
| Wrong component count | The pattern list does not match the declared number of components | Check the record signature and ordering |
| Extracting the wrong component | Patterns match by position, not by variable name | Name variables semantically and write tests |
| NullPointerException after using var | Nested var can receive null for reference components | Validate data or check for null |
| Nested record pattern not selected | Inner component is null or wrong record type | Use a fallback branch or fix input data |
| Later switch branch unreachable | General branch written before specific branch | Move specific/guarded branches earlier |
| Switch expression not exhaustive | Missing cases or guards do not cover the full domain | Add corresponding cases, fallback, or default |
| Pattern variable unusable | Variable is not in the matched flow scope | Move processing into the branch or return a value |
| Cannot inspect List elements via record pattern | Lists and arrays are not record components that can be deconstructed further like records | Extract the List and iterate using collection APIs |
| Generic record pattern requires unsafe cast | Data is a raw type or lacks generic type info | Preserve concrete generic types, avoid unchecked casts |
| Accessor throws during matching | Record accessor has side effects or runtime errors | Simplify accessors and handle exceptions appropriately |

**Do not use record pattern syntax in ordinary variable declarations as a form of destructuring assignment.** Java currently does not support general syntax equivalent to assigning a record directly to a variable list anywhere. Record patterns are used in pattern-matching contexts supported by the language, such as **instanceof** and **switch**.

**Do not use record pattern syntax directly in the variable declaration of an enhanced for loop.** That capability appeared in a preview release and was not retained when the feature was standardized in Java 21. Instead, iterate over elements normally and use `instanceof` or `switch` inside the loop body:

~~~java
for (Object item : items) {
    if (item instanceof Coordinate(var lat, var lon)) {
        System.out.println(lat + ", " + lon);
    }
}
~~~

This usage remains current in Java 27 and does not rely on removed preview syntax.

## 18. When Do Record Patterns Improve Code?

Consider record patterns when:

- Data is modeled with records and has a clear nested structure.
- You need to branch on both type and several data components.
- You have a sealed hierarchy of variant records requiring exhaustive handling.
- You want to reduce repetitive type checks and component accesses.
- You want changes to a record's structure to surface as compile errors at deconstruction sites that need updating.

Prefer simple accessors or type patterns when:

- You need to keep the entire object, call multiple methods, or pass the object to another component.
- Deep nesting makes the pattern longer and harder to read than the business logic.
- Components contain complex mutable structures requiring specialized validation.
- You must handle collections, maps, arrays, or a non-record class.
- The system lacks a clear null contract and nested patterns make failure paths hard to trace.

A practical rule of thumb: use record patterns to clarify **data structure**, not to turn every condition into one long pattern. Sometimes creating a method that expresses business meaning and using a short pattern is easier to maintain.

## 19. Practice Exercises

**Exercise 1 — Data Extraction.** Declare **record Point(int x, int y)** and **record Rectangle(Point topLeft, Point bottomRight)**. Write a method taking `Object` and using a nested record pattern to compute the width and height of `Rectangle`; compute only when the data is valid.

**Exercise 2 — Order Classification.** Declare **Order(String id, Customer customer)**, **Customer(String name, Address address)**, and **Address(String city, String country)**. Use a switch expression with guards to classify orders into intra-city, domestic, and international. Add a fallback for records with null components and `case null` for the selector.

**Exercise 3 — Sealed Hierarchy.** Define a sealed interface **CommandResult** with three records **Success**, **Failure**, and **Pending**. Use a switch expression matching each record and producing descriptive messages. Then add a new variant and observe the compiler requiring a new branch when `default` is absent.

**Exercise 4 — Generic Records.** Declare **Box<T>(T value)**, create a **Box<Box<String>>**, and use a nested record pattern to extract the string. Try replacing the inner component with null to understand the difference between a **var** pattern and a nested record pattern.

## 20. Pre-Production Checklist

- [ ] Apply record patterns only to appropriate record types.
- [ ] Verify the count and order of components in every pattern.
- [ ] Use **var** when type inference keeps code clear; use explicit types when deeper type checking is needed.
- [ ] Keep nested record patterns at a moderate nesting depth.
- [ ] Distinguish outer null, null components, and null nested records.
- [ ] **when** guards always check for null before calling methods that could throw NPE.
- [ ] Place specific switch patterns before general patterns.
- [ ] Ensure switch expressions are exhaustive, especially with guards or sealed hierarchies.
- [ ] Use the unnamed pattern **_** for components genuinely not needed.
- [ ] Keep accessors side-effect-free and enforce record invariants.
- [ ] Do not depend on removed legacy preview syntax.
- [ ] Write tests for null, false guards, fallbacks, and new variants.

Record patterns help Java code express data structure directly, especially when records are nested inside other records. By combining **instanceof**, **switch**, **when**, **sealed interface**, and **_**, programs can process data more concisely and declaratively while retaining static type checking. To use them effectively in Java 27, pay special attention to null handling, switch exhaustiveness, data boundaries, and accessor side effects.

## References

- [Java Language Specification 27 — §14.30 Patterns](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-14.html#jls-14.30): syntax, types, how record patterns match values, and null rules.
- [Java Language Specification 27 — §8.10 Record Classes](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.10): record declarations, record components, and accessors.
- [Oracle Java SE 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): status of standardized features.
- [Oracle — Record Patterns](https://docs.oracle.com/en/java/javase/21/language/record-patterns.html): basic examples, nested record patterns, and generic type inference.
- [Oracle Java SE 22 — Java Language Changes](https://docs.oracle.com/en/java/javase/22/language/java-language-changes.html): unnamed patterns standardized in Java 22.
