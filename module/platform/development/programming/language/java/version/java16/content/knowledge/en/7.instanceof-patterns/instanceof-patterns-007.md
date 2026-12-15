# Compile-time error when the source type is already a subtype of the pattern type

## 1. When is a type pattern considered always-matching?

In pattern matching for instanceof, the compiler inspects the **static type of the source expression** and the type declared in the pattern. If the static source type is already a subtype of the pattern type, the pattern is considered *unconditional* (always matching according to the type relationship) and Java rejects that type pattern expression.

Example:

~~~java
String title = "Java";

// Compile-time error: source type String is already String.
// if (title instanceof String text) {
//     System.out.println(text);
// }
~~~

Both the source type and the pattern type are String. The variable title already has a sufficiently specific static type, so the pattern provides no additional type information. Pattern matching for instanceof was standardized in Java 16 by JEP 394 and enforces this rule in its stable syntax.

## 2. Not only identical types are rejected

The error does not occur only when the source type equals the pattern type. If the source type is a subtype of the pattern type, the pattern is also always true according to the type relationship and is rejected.

~~~java
String title = "Java";

// Compile-time error: String implements CharSequence.
// if (title instanceof CharSequence chars) {
//     System.out.println(chars.length());
// }

// Compile-time error: every String is an Object.
// if (title instanceof Object object) {
//     System.out.println(object);
// }
~~~

The type relationships in this example:

- String is itself.
- String implements CharSequence.
- Every String is an Object.

Therefore, by type relationship, every non-null value of String title belongs to all three types. The unconditional rule is determined from the static type; the compiler does not allow using a type pattern to redeclare a type that is already guaranteed, even if the reference variable may still hold null. If the goal is to check for null, use an explicit null condition.

Another example with a subclass and superclass:

~~~java
Integer count = 10;

// Compile-time error: Integer is a subtype of Number.
// if (count instanceof Number number) {
//     System.out.println(number.doubleValue());
// }
~~~

Integer extends Number, so the variable Integer count can already use Number's members. If you want a variable of type Number to pass to an API or use a different name, declare/assign a regular variable:

~~~java
Number number = count;
System.out.println(number.doubleValue());
~~~

## 3. The direction of the type relationship determines the outcome

The important thing is identifying which type is a subtype of which. A pattern is not rejected simply because two types are related; it is rejected when the source type is already a subtype of the pattern type.

### 3.1. Source broader than pattern: can be valid

~~~java
Object candidate = "Java";

if (candidate instanceof String text) {
    System.out.println(text.toUpperCase());
}
~~~

The static source type is Object, while the pattern type is String. An Object variable can refer to a String, but it can also refer to non-string objects. Thus, the check is meaningful and compiles; the actual object decides whether the condition is true or false.

Similarly, a source with a broader interface type can be checked against an implementing class:

~~~java
CharSequence input = new StringBuilder("Java");

if (input instanceof String text) {
    System.out.println(text.toUpperCase());
} else {
    System.out.println("Not a String");
}
~~~

CharSequence can be implemented by StringBuilder, StringBuffer, and String. Therefore, the static type CharSequence does not guarantee the source is a String; the pattern String text may or may not match at runtime.

### 3.2. Source narrower than pattern: rejected

~~~java
String input = "Java";

// Compile-time error: String is a subtype of CharSequence.
// if (input instanceof CharSequence chars) { ... }
~~~

Here the relationship direction is reversed compared to the previous example. The source is already a String, a subtype of CharSequence. There is no need to re-check something the static type already guarantees.

### 3.3. Subinterface and superinterface

The same rule applies to inheritance between interfaces:

~~~java
interface Resource {
}

interface ReadableResource extends Resource {
}

class ResourceExample {
    static void inspect(ReadableResource resource) {
        // Compile-time error: ReadableResource is a subtype of Resource.
        // if (resource instanceof Resource parent) { ... }
    }
}
~~~

Every ReadableResource is a Resource. If a method accepts a ReadableResource, the parameter variable can already be used where Resource is required:

~~~java
interface Resource {
}

interface ReadableResource extends Resource {
}

class ResourceUsageExample {
    static void acceptResource(Resource resource) {
        System.out.println("Received resource");
    }

    static void useReadable(ReadableResource readable) {
        acceptResource(readable);
    }
}
~~~

### 3.4. Relationship direction table

| Source static type | Pattern type | Result |
| --- | --- | --- |
| Object | String text | Valid; source is broader than pattern |
| CharSequence | String text | Valid; may or may not match at runtime |
| String | String text | Compile-time error; identical types |
| String | CharSequence chars | Compile-time error; source is a subtype |
| String | Object object | Compile-time error; source is a subtype |
| Number | Integer number | Valid; may be Integer or another subtype |
| Integer | Number number | Compile-time error; source is a subtype |
| ReadableResource | Resource parent | Compile-time error; source interface extends pattern interface |

## 4. Distinguishing type patterns from boolean-only instanceof

A common point of confusion is that the traditional instanceof check without a pattern variable can still be used when the source type is a subtype of the checked type:

~~~java
class InstanceofBooleanDemo {
    static boolean isText(String value) {
        return value instanceof String;
    }

    static boolean isSequence(String value) {
        return value instanceof CharSequence;
    }
}
~~~

Both methods above are valid. They return false if value is null and true if the value is a non-null string.

However, when a pattern variable is added, the expression follows a different rule:

~~~java
class InvalidPatternExample {
    static void printText(String value) {
        // Compile-time error: pattern String text is unconditional for source String.
        // if (value instanceof String text) {
        //     System.out.println(text);
        // }
    }
}
~~~

The reason is that a type pattern does not only compute a boolean value; it also declares a new variable with a concrete type whose scope is controlled by control flow. If the source type is already a subtype of the pattern type, the new variable brings no additional type information. Java 16's rule rejects this case to avoid redundant pattern bindings.

Note: the check value instanceof String still checks for null, while whether a pattern is considered unconditional is determined by Java's static type relationship. Do not infer that a type pattern is permitted merely because the source variable might hold null.

## 5. If the goal is to check for null, check for null

In many cases, developers write a redundant pattern because they want to ensure a variable has a non-null value. If the source type is already String, the clear way is:

~~~java
class NullCheckDemo {
    static void printText(String value) {
        if (value != null) {
            System.out.println(value.toUpperCase());
        }
    }
}
~~~

Or combined with business conditions:

~~~java
class TextValidation {
    static boolean isUsefulText(String value) {
        return value != null
                && !value.isBlank()
                && value.length() <= 100;
    }
}
~~~

The && operator uses short-circuit evaluation. If value == null, the subsequent conditions are not evaluated, so there is no method call on a null reference.

If you need to use an interface that the source type already implements, assign or pass it directly:

~~~java
class InterfaceUseDemo {
    static void write(CharSequence text) {
        System.out.println(text.length());
    }

    static void process(String value) {
        if (value != null) {
            write(value);
        }
    }
}
~~~

String already implements CharSequence; no pattern is needed to re-prove that relationship.

## 6. When the source truly has a general type, type patterns remain useful

A type pattern is appropriate when the static source type does not yet tell you the concrete type:

~~~java
class GenericFormatDemo {
    static String format(Object value) {
        if (value instanceof String text) {
            return text.strip();
        }
        if (value instanceof Number number) {
            return number.toString();
        }
        return "Other type";
    }
}
~~~

Here value has type Object. The patterns String text and Number number can each test specific possibilities at runtime.

If the original data already has type String, converting it to Object just to force the compiler to accept a pattern usually makes the code harder to understand:

~~~java
String value = "Java";
Object candidate = value;

if (candidate instanceof String text) {
    System.out.println(text);
}
~~~

This snippet is valid because the static type of candidate is Object. However, if the goal is simply checking null or using the string, operate directly on value. Keep a general type only when an API boundary or data model truly requires it.

## 7. How to read and fix compiler errors

When you encounter an error with a pattern variable, check in order:

1. Identify the static type of the expression directly to the left of instanceof. Do not look only at its initialization value or the runtime class you expect.
2. Identify the pattern type on the right.
3. Check the subtype relationship: if the source type is already a subtype of the pattern type, the pattern is considered unconditional and is invalid.
4. If you only need to exclude null, replace the pattern with the condition value != null.
5. If you need behavior from an interface or superclass, use the source variable directly in a call or assignment.
6. If the source is genuinely Object or a general type, keep the pattern to check the concrete type at runtime.

| Goal | Suitable way to write |
| --- | --- |
| Confirm an Object is a string and obtain a String variable | value instanceof String text |
| Check that a String variable is non-null | value != null |
| Invoke CharSequence behavior from a String | Pass the String directly to a CharSequence parameter |
| Convert an Integer variable to a Number view | Number number = integer; |
| Check whether a CharSequence is actually a String | value instanceof String text |

**Remember:** A type pattern is rejected when the static type of the source is already a subtype of the pattern type, even when the two types are not identical and are related through a superclass or interface. If you only need to check for null, check for null; if you need to check the concrete type of general data, a type pattern remains the right tool.
