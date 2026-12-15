# Immutable String, Content Comparison, and the String Pool

In Java 27, **String** is a reference type representing a sequence of characters. It appears in nearly every application: usernames, messages, identifiers, file data, HTTP payloads, and display values. To use String properly, you need to distinguish three concerns:

1. **Immutable String:** once a String object is created, the content of that object does not change.
2. **Content comparison:** use **equals()** to determine whether two strings have the same content; the **==** operator on references checks whether they refer to the same object.
3. **String pool:** Java maintains a mechanism for sharing interned String objects, including string literals and constant string expressions.

These three characteristics are related, yet **not synonymous**. An immutable String does not mean every variable holding a string is final. Two Strings equal in content are not necessarily the same object. And the string pool does not automatically cause every String with the same content to share a single reference.

This lesson uses syntax and APIs that remain applicable in Java 27, without relying on legacy JVM implementation details or deprecated APIs.

## 1. What Is a String?

**java.lang.String** is a **final** class used to represent text as a sequence of UTF-16 code units. Because the class is final, you cannot create a subclass of String using **extends String**.

String is not a primitive type like **int** or **boolean**. A String variable stores a **reference to an object**, or it may hold **null** if it does not yet reference any object.

~~~java
String greeting = "Hello";
String empty = "";
String nothing = null;
~~~

Here:

- **greeting** references a String with the content **"Hello"**.
- **empty** references the empty string, i.e., a valid string with length 0.
- **nothing** has the value **null**, meaning it references no String.

**An empty string is not null.** For example:

~~~java
String empty = "";

System.out.println(empty.isEmpty()); // true
System.out.println(empty.length());  // 0
System.out.println(empty == null);   // false
~~~

Calling a method on a null reference such as **nothing.length()** will throw a **NullPointerException**. Therefore, null-handling rules must be clearly defined at API boundaries.

### Common Ways to Create a String

~~~java
String literal = "Java";
String combined = "Ja" + "va";
String fromNumber = String.valueOf(27);
String repeated = "Hi".repeat(3);
~~~

**String.valueOf(27)** creates a text representation of an **int** value. The **repeat(3)** method produces **"HiHiHi"**, without modifying the original String.

You can create a String using a constructor, for example:

~~~java
String explicit = new String("Java");
~~~

However, this approach is usually **unnecessary** when you simply want the string **"Java"**. Literals are simple, readable, and take advantage of interning. The **new String(...)** constructor is only worth considering when there is a specific object-identity or API requirement; it should not be used as the default way to write strings.

## 2. What Does Immutability Mean?

A **String** object does not allow its content to be modified directly after creation. Methods that appear to "modify" a string actually return another String result in terms of value when a change is needed.

~~~java
String name = "java";

name.toUpperCase();

System.out.println(name); // java
~~~

The **toUpperCase()** call does not change the content of the object that **name** references. Because the return value is not saved, the value the program uses afterward remains **"java"**.

To use the transformed result, reassign the reference or store it in another variable:

~~~java
String name = "java";
String upperName = name.toUpperCase(java.util.Locale.ROOT);

System.out.println(name);      // java
System.out.println(upperName); // JAVA
~~~

The **name** variable still points to the string with content **"java"**. The **upperName** variable points to a String result containing **"JAVA"**.

### Changing a Reference Variable Is Not Changing the Object

~~~java
String title = "Draft";

title = "Published";

System.out.println(title); // Published
~~~

The assignment **title = "Published"** makes the **title** variable reference a different string. It **does not** mutate the content of the String object containing **"Draft"**.

You can visualize it as:

~~~text
Before assignment:  title ──> "Draft"
After assignment:   title ──> "Published"
~~~

The old String object may still be referenced from elsewhere. How long it remains in memory depends on object reachability and JVM memory management, not on the variable assignment.

### Immutable String Differs from final String

**final** is a constraint on reassigning a variable or field; **immutable** is the unchangeable property of an object's content.

~~~java
String first = "A";
first = "B"; // Valid: the variable is not final.

final String second = "A";
// second = "B"; // Compile error: cannot reassign a final variable.
~~~

Both String objects with contents **"A"** and **"B"** are immutable. The difference is that the **first** variable can be reassigned, whereas the **second** variable cannot.

A **final String** does not make the string pool behave differently in the sense that "every final variable is interned." Whether expressions are folded into a compile-time constant expression also depends on Java's **constant variable** rules, which are covered in a later section.

### Not Every Operation Creates a New Object

A String method may return the receiver itself if no change is needed, or return another object. For example, a **replace()** operation that finds no character to replace may return the original string.

Therefore, **do not rely on the == operator to infer whether a string operation executed**, nor assume that every String method call always allocates a new object. What matters is the **content value** and the method's contract.

## 3. Why Is String Designed to Be Immutable?

Immutability is an important design choice, especially when Strings are used as class names, paths, data keys, system parameters, or shared content.

Key benefits:

- **Easy sharing:** multiple variables can reference the same String without worrying that one side might modify the content and alter the value seen by another side.
- **Suitable as Map keys and Set elements:** the content used to compute **equals()** and **hashCode()** does not change throughout the object's lifetime.
- **Supports the string pool:** sharing an interned String object is content-safe because no one can modify that object.
- **Simplifies reasoning:** once you have a String, other code cannot change the String's content through a shared reference.
- **Helpful for concurrency:** the String value itself is immutable, although operations on variables, collections, or objects containing Strings may still require synchronization depending on the design.

Immutability **does not** mean every operation using Strings is automatically thread-safe. For example, multiple threads concurrently updating a String reference variable or modifying a **HashMap<String, ...>** still require proper synchronization.

## 4. == and equals(): Comparing Two Different Things

This is the most common source of confusion when working with Strings.

| Comparison | Meaning when used with String | When to use |
|---|---|---|
| **a == b** | Do the two references point to **the same object**? | Checking object identity or comparing against null |
| **a.equals(b)** | Do the two Strings have **the same sequence of UTF-16 code units**? | Checking whether content is identical |
| **a.equalsIgnoreCase(b)** | Is the content equivalent according to Java's case-insensitive comparison rules? | When you genuinely want case-insensitive comparison per the method contract |
| **a.compareTo(b)** | Lexicographical comparison by Java UTF-16 code units | Sorting in String's natural order, **not** locale-specific language rules |

Example:

~~~java
String a = new String("Java");
String b = new String("Java");

System.out.println(a == b);      // false
System.out.println(a.equals(b)); // true
~~~

The two **new** expressions create two separate objects. Therefore, **a == b** is false. But both contain the same content, so **a.equals(b)** is true.

### String.equals() Is an Exact Value Comparison

~~~java
String expected = "Java";

System.out.println(expected.equals("Java")); // true
System.out.println(expected.equals("java")); // false
System.out.println(expected.equals("Java ")); // false
System.out.println(expected.equals("JAVA")); // false
~~~

**equals()** is sensitive to case, whitespace, and every code unit in the string. It does not automatically trim whitespace, convert case, or normalize Unicode before comparing.

### Do Not Use == to Compare External Input

~~~java
String userInput = new String("admin");

if (userInput.equals("admin")) {
    System.out.println("Same content");
}
~~~

If you write **userInput == "admin"**, the program may return false even when the content is **"admin"**. A string's origin (literal, data read from a file, HTTP, database, concatenation result, or text transformation) affects object identity; content is what most business logic needs to compare.

**Practical rule:** when you want to check whether two Strings have the same content, use **equals()**, not **==**.

## 5. Null-Safe Comparison

Calling **a.equals(b)** requires **a** to be non-null. If **a** is null, Java throws a **NullPointerException**.

~~~java
String input = null;

// System.out.println(input.equals("ready")); // NullPointerException.
~~~

There are three common approaches depending on the contract:

### Put the String Constant on the Left

~~~java
String input = null;

boolean ready = "ready".equals(input);

System.out.println(ready); // false
~~~

The literal **"ready"** is never null, so this call is safe when **input** is null.

### Use Objects.equals()

~~~java
import java.util.Objects;

String first = null;
String second = null;

System.out.println(Objects.equals(first, second)); // true
System.out.println(Objects.equals(first, "Java")); // false
~~~

**Objects.equals(a, b)** checks safely when one or both references are null. When both are null, the result is true; when one is null and the other is non-null, the result is false; when both are non-null, the method performs content comparison via **equals()**.

### Reject Null at the API Boundary

If an input must have a String, check it explicitly:

~~~java
import java.util.Objects;

static void process(String name) {
    Objects.requireNonNull(name, "name");
    System.out.println(name);
}
~~~

When null is an invalid value, rejecting early helps surface errors close to their origin. If null is a valid domain state, document that clearly in the contract and handle it consistently.

## 6. equals(), hashCode(), and Map Keys

**String** overrides **equals()** and **hashCode()** based on content. If two Strings are equal according to **equals()**, they must have the same **hashCode()**. However, **hashCode()** is not a unique identifier: two different Strings can still have a hash code collision.

~~~java
String a = new String("order-001");
String b = "order-001";

System.out.println(a.equals(b));                  // true
System.out.println(a.hashCode() == b.hashCode()); // true
~~~

This allows Strings to be used as keys in data structures like **HashMap** or elements in **HashSet**:

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> stock = new HashMap<>();

stock.put(new String("SKU-01"), 12);

System.out.println(stock.get("SKU-01")); // 12
~~~

Even though the key was created with **new String(...)** and the lookup uses a literal, **HashMap** still finds the right entry because it compares keys according to the hash/equality contract, without requiring the same reference.

You should **not** build your own String lookup logic by comparing hash codes alone, because hash collisions can occur.

## 7. What Is the String Pool?

The **string pool** is a mechanism for managing **interned** Strings so that strings with equal content share a single canonical reference when appropriate.

Java guarantees that string literals with the same content are interned. Strings that are compile-time constant expressions are also interned according to language rules.

~~~java
String first = "Java";
String second = "Java";

System.out.println(first == second); // true
~~~

Both variables reference the same interned String for the literal **"Java"**. Therefore, **==** returns true in this example.

However, **this is not a reason to replace equals() with ==**. A String with the same content created from another source may be a different object and not share the same reference.

### String Literals and new String Differ

~~~java
String literal = "Java";
String created = new String("Java");

System.out.println(literal == created);      // false
System.out.println(literal.equals(created)); // true
~~~

The expression **new String("Java")** creates a separate String object. The literal **"Java"** is interned, while the object explicitly created with **new** does not automatically become the same object as the literal.

Do not interpret this example as a fixed count of **how many objects were allocated across the entire JVM**. The literal may already exist in the pool beforehand, and the JVM can optimize and manage memory depending on the implementation. The contract to remember here is that the identity of the object created with **new** and the literal object differ, while **equals()** remains true.

### Identical Literals Across Multiple Locations

~~~java
class First {
    static final String LABEL = "ready";
}

class Second {
    static final String LABEL = "ready";
}

System.out.println(First.LABEL == Second.LABEL); // true
~~~

In this example, both constant expressions use the same interned content. Even when a program organizes literals across multiple classes, interning rules ensure that string constants with the same content share a canonical reference.

There is no need to call **intern()** manually on ordinary literals.

## 8. Constant Expressions Are Folded at Compile Time

Java has the concept of a **constant expression**. When a string concatenation consists solely of eligible constant components, the result can be determined at compile time and interned.

~~~java
String left = "Java";
String right = "Ja" + "va";

System.out.println(left == right); // true
~~~

The expression **"Ja" + "va"** is a constant expression; Java treats it as a constant string with the content **"Java"**.

### final with a Constant Value

~~~java
final String part = "Ja";

String combined = part + "va";

System.out.println(combined == "Java"); // true
~~~

Here, **part** is a **constant variable**: a final variable of type String initialized with a constant expression. Therefore, the concatenation can be a constant expression.

This **does not** mean every final variable produces a constant expression:

~~~java
final String part = new String("Ja");
String combined = part + "va";

System.out.println(combined.equals("Java")); // true
~~~

The value of **part** is created with **new**, which is not a constant expression by Java's definition. Therefore, do not infer that this concatenation will be interned merely because the variable is declared final.

### String Concatenation at Runtime

~~~java
String prefix = "Ja";
String result = prefix + "va";

System.out.println(result.equals("Java")); // true
System.out.println(result == "Java");      // false
~~~

The **prefix** variable is not a constant variable, so this concatenation expression is not a constant expression. The runtime concatenation result can match the literal in **content**, but it is not the same interned literal object.

Even when the JVM applies different optimization techniques for string concatenation, a program must never rely on the identity of a resulting String to infer its content or how optimal the operation was.

### Summary Reference Table

| Scenario | **equals("Java")** | **== "Java"** |
|---|---|---|
| **"Java"** | true | true |
| **"Ja" + "va"** (constant) | true | true |
| **new String("Java")** | true | false |
| **prefix + "va"**, where **prefix** is a regular variable holding **"Ja"** | true | false |
| **part + "va"**, where **final String part = "Ja"** | true | true |

This table illustrates the rules in the specific code shown; do not overgeneralize it into "concatenation always creates a new object" or "final is always interned."

## 9. String.intern(): Retrieving the Canonical String in the Pool

The **intern()** method returns a canonical reference to a String with the same content in the pool. If the pool already contains an equivalent String, that object is returned; otherwise, the interning mechanism establishes a canonical reference for that content.

~~~java
String literal = "Java";
String generated = new String("Java");

System.out.println(generated == literal);          // false
System.out.println(generated.intern() == literal); // true
~~~

Calling **generated.intern()** does not mutate the content of **generated**. It returns the canonical reference for the content **"Java"**.

### Should You Intern Every String?

No. **intern()** is a specialized mechanism, not the default way to ensure correct string comparison.

Prefer:

~~~java
if (actual.equals(expected)) {
    // Contents are equal.
}
~~~

Instead of:

~~~java
if (actual.intern() == expected.intern()) {
    // May yield the same content result, but unnecessary.
}
~~~

Interning large numbers of dynamic strings, especially strings from untrusted input, can add pool management and memory overhead. Only consider it when there is a clear repetitive data pattern, you have measured performance, and you understand the design's cost.

**The string pool is distinct from internal JVM memory optimizations**, such as mechanisms that deduplicate String backing storage in certain configurations. How the JVM organizes byte arrays, lays out memory, or performs optimizations is not an API contract for comparing strings.

## 10. Strings in Text Blocks and Ways to Produce New Content

A **text block** lets you write readable multi-line text using triple double quotes. It is a form of string literal in modern Java:

~~~java
String message = """
        Hello,
        Java!
        """;

System.out.println(message);
~~~

Output:

~~~text
Hello,
Java!
~~~

Text blocks help represent JSON, SQL, or multi-line content without repeatedly concatenating literals. They are **still immutable Strings**.

Pay attention to trailing newline characters, leading spaces, and text block incidental-indentation stripping rules when exact content comparison is needed. For example, a trailing newline can cause **equals()** to return false compared to a similar-looking string without a newline.

### Transforming with Methods

~~~java
String input = "  Java  ";
String cleaned = input.strip();
String lower = cleaned.toLowerCase(java.util.Locale.ROOT);

System.out.println(input.equals("  Java  ")); // true
System.out.println(cleaned);                  // Java
System.out.println(lower);                    // java
~~~

**strip()** removes leading and trailing whitespace characters according to the Unicode-aware rules of **Character.isWhitespace()**, unlike **trim()**, which uses the criterion of characters with code values not exceeding U+0020. When processing modern Unicode text, **strip()** usually expresses intent better, though not every character a reader perceives as whitespace is removed.

Common methods such as **replace()**, **substring()**, **toLowerCase()**, **toUpperCase()**, and **repeat()** do not modify the original String's content. They return a result according to their respective contracts.

### Concatenating Strings in a Loop

~~~java
StringBuilder builder = new StringBuilder();

for (int number = 1; number <= 3; number++) {
    if (number > 1) {
        builder.append(", ");
    }
    builder.append(number);
}

String result = builder.toString();

System.out.println(result); // 1, 2, 3
~~~

**StringBuilder** is a **mutable** object, well suited when you want to construct a string across multiple steps within the same flow. When you need a String value, call **toString()** to obtain an immutable String.

Not every concatenation with the **+** operator is inefficient. With a few fixed parts, concatenation is often concise and the JVM can optimize it effectively. Prefer **StringBuilder** when iterating to assemble many parts or when you need explicit control over string construction.

### String.join() for Simple Structures

~~~java
String csv = String.join(",", "red", "green", "blue");

System.out.println(csv); // red,green,blue
~~~

When you only need to join elements with a delimiter, **String.join()** expresses intent more directly than writing a manual loop.

## 11. UTF-16: length() Is Not Always the Number of Visible Characters

Strings in Java are represented at the API level as sequences of **UTF-16 code units**. Each **char** value is a 16-bit code unit, which **does not necessarily** correspond to a complete Unicode character perceived by a user.

### ASCII and Common Characters

~~~java
String word = "Java";

System.out.println(word.length()); // 4
System.out.println(word.charAt(0)); // J
~~~

For ASCII letters, one character corresponds to one UTF-16 code unit, so **length()** and the number of visible characters usually match.

### Code Points Outside the Basic Multilingual Plane

Some Unicode characters are represented using a **surrogate pair** consisting of two UTF-16 code units.

~~~java
String rocket = "🚀";

System.out.println(rocket.length()); // 2
System.out.println(rocket.codePointCount(0, rocket.length())); // 1
~~~

Although a human sees one rocket symbol, **length()** equals 2 because it occupies two UTF-16 code units. **codePointCount()** reports one code point in this string.

You can iterate by code point:

~~~java
"🚀A".codePoints().forEach(codePoint -> {
    System.out.println("U+" + Integer.toHexString(codePoint));
});
~~~

**codePoints()** returns an **IntStream** of code point values decoded from the UTF-16 sequence; this approach is more appropriate than assuming every **char** is a complete Unicode character.

### A Code Point Can Still Differ from a Displayed Character

A user-perceived character can be composed of multiple code points, such as the letter **e** together with a combining acute accent. Therefore:

- **length()** measures the number of UTF-16 code units.
- **codePointCount()** measures the number of code points in the UTF-16 sequence.
- The number of user-perceived characters (*grapheme clusters*) can differ from both.

When truncating strings for a UI, counting input characters, or limiting display content, determine the exact unit to count; do not assume **substring()** by **char** index always cuts on user-visible character boundaries.

## 12. Two Strings That Look Identical May Not Satisfy equals()

Unicode can represent the same displayed character with different sequences of code points. **String.equals()** only checks exact UTF-16 code unit content and does not automatically normalize two strings according to Unicode rules.

Example with the letter **é**:

~~~java
String composed = "\u00E9";   // é: one code point.
String decomposed = "e\u0301"; // e + combining acute accent.

System.out.println(composed.equals(decomposed)); // false
~~~

The two strings may render identically, yet their underlying encoding differs, so **equals()** returns false.

If the business domain requires canonically equivalent Unicode representations to be treated as the same value, you can normalize before comparing:

~~~java
import java.text.Normalizer;

String left = Normalizer.normalize(composed, Normalizer.Form.NFC);
String right = Normalizer.normalize(decomposed, Normalizer.Form.NFC);

System.out.println(left.equals(right)); // true
~~~

**NFC** is a common Unicode normalization form. Which normalization rule is appropriate depends on the system: display names, identifiers, search keys, and digitally signed data may have different requirements.

**Do not blindly normalize all data.** If data has byte-level significance or requires exact matching of the original string, transforming before comparison can corrupt the meaning of the data. Define the contract upfront and apply it consistently at creation, storage, and lookup points.

## 13. Case-Insensitive and Locale-Aware Comparison

The **equalsIgnoreCase()** method can be suitable for certain case-insensitive text comparison rules:

~~~java
String first = "JAVA";
String second = "java";

System.out.println(first.equalsIgnoreCase(second)); // true
~~~

However, this **is not a language- or region-aware (locale-aware) comparison**, and you should not assume it covers every case-conversion rule across all of Unicode.

For example, lowercase/uppercase mappings in certain languages have special rules. For user-facing text, comparing or sorting often requires a **Locale** context.

### Explicit-Locale Case Conversion

~~~java
import java.util.Locale;

String input = "Java";

System.out.println(input.toLowerCase(Locale.ROOT)); // java
System.out.println(input.toUpperCase(Locale.ROOT)); // JAVA
~~~

**Locale.ROOT** is suitable when you want consistent transformations independent of the machine's default locale in language-neutral text processing rules. It does not by itself replace designing complete Unicode comparison for all languages or identifiers.

If the semantics involve text in a specific language, pass the appropriate **Locale** instead of assuming every system uses the same rules.

### compareTo() Is Not Linguistic Sorting

~~~java
System.out.println("apple".compareTo("banana") < 0); // true
~~~

String's **compareTo()** applies lexicographical order based on UTF-16 code unit values, which is case-sensitive. It is appropriate when you need a deterministic natural order on Strings, but it is not a linguistic sorting algorithm for users.

When you need to sort text according to a locale, you can use **Collator**:

~~~java
import java.text.Collator;
import java.util.Locale;

Collator collator = Collator.getInstance(Locale.forLanguageTag("vi-VN"));

int comparison = collator.compare("An", "Bình");
System.out.println(comparison);
~~~

**Collator** supports comparisons that account for a locale's collation rules. Configuring sensitivity to accents and case should be based on application goals; collation results should not be used directly as a substitute for exact identifiers across all systems.

## 14. Content Comparison in switch and Collections

### switch on String

In Java, **switch** can use a String as a selector. The **case** branches match by **String value**, without requiring the same object identity.

~~~java
String command = new String("start");

switch (command) {
    case "start" -> System.out.println("Started");
    case "stop" -> System.out.println("Stopped");
    default -> System.out.println("Unknown");
}
~~~

Output:

~~~text
Started
~~~

Even though **command** was created using **new String(...)**, its content matches the **"start"** case. Do not think of String switch as a reference comparison using **==**.

Note on null: an ordinary switch without a suitable null-handling branch can throw a **NullPointerException** if the selector is null. If input can be null, design explicit handling rather than implicitly assuming null is equivalent to the empty string.

### contains(), startsWith(), and endsWith() Are Content Checks

~~~java
String path = "reports/summary.csv";

System.out.println(path.startsWith("reports/")); // true
System.out.println(path.endsWith(".csv"));       // true
System.out.println(path.contains("summary"));    // true
~~~

These methods inspect content according to each method's contract; they do not check object identity.

If the problem involves matching path structures, formats, or security rules, use a domain-specific API rather than over-inferring from plain string checks alone.

## 15. Common Pitfalls

| Symptom | Cause | Solution |
|---|---|---|
| Two Strings have the same content, but **==** returns false | The two references point to different objects | Use **equals()** to compare content |
| Case was changed, but the original string did not change | String is immutable; methods return a result | Store the return value of **toUpperCase()**, **replace()**, **strip()**, etc. |
| **NullPointerException** when calling **equals()** | The receiver variable is null | Use **Objects.equals()**, place the literal on the left, or reject null early |
| Two literals return true for **==**, leading to the belief that all equal Strings are the same object | Literals are interned | Do not use pool behavior as a business comparison rule |
| A **final String** cannot be reassigned | **final** constrains the variable, not just the content | Distinguish a final variable from an immutable String object |
| Concatenating Strings in a loop produces many temporary results | Repeatedly using **+** to accumulate many parts | Consider **StringBuilder** when building strings step by step |
| A single emoji has **length()** equal to 2 | UTF-16 uses a surrogate pair | Use code point APIs or grapheme handling as needed |
| Two pieces of text look identical, yet **equals()** is false | Different Unicode normalization forms or whitespace characters | Define the business domain's normalization/comparison rules |
| **equalsIgnoreCase()** does not give expected results for user language | Not locale-aware collation | Use case mapping/collation rules with the appropriate **Locale** |
| Using **hashCode()** as a unique identifier | Hashes can collide | Use **equals()** and data structures honoring the equality contract |
| Calling **intern()** on every input string | Confusing interning with content comparison | Prefer **equals()**, and intern only with good reason and benchmarks |

## 16. Runnable End-to-End Example

The following example combines immutability, content comparison, the string pool, compile-time constants, **intern()**, whitespace handling, Unicode, and **HashSet**. Save it to **StringSemanticsDemo.java**:

~~~java
import java.text.Normalizer;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;

public class StringSemanticsDemo {
    public static void main(String[] args) {
        // 1. String literals and constant expressions share an interned reference.
        String literal = "Java";
        String folded = "Ja" + "va";

        System.out.println(literal == folded); // true

        // 2. An object created with new has a different reference, but the same content.
        String explicit = new String("Java");

        System.out.println(literal == explicit);      // false
        System.out.println(literal.equals(explicit)); // true

        // 3. Runtime concatenation is not a constant expression.
        String prefix = "Ja";
        String dynamic = prefix + "va";

        System.out.println(literal == dynamic);          // false
        System.out.println(literal.equals(dynamic));     // true
        System.out.println(literal == dynamic.intern()); // true

        // 4. Each transformation returns a result; it does not mutate the original string.
        String original = "  java  ";
        String normalized = original.strip().toUpperCase(Locale.ROOT);

        System.out.println(original.equals("  java  ")); // true
        System.out.println(normalized);                  // JAVA

        // 5. An emoji can occupy two UTF-16 code units.
        String rocket = "🚀";

        System.out.println(rocket.length()); // 2
        System.out.println(
                rocket.codePointCount(0, rocket.length())); // 1

        // 6. Two identical-looking Unicode forms are not automatically equal under equals().
        String composed = "\u00E9";
        String decomposed = "e\u0301";

        System.out.println(composed.equals(decomposed)); // false
        System.out.println(composed.equals(
                Normalizer.normalize(
                        decomposed, Normalizer.Form.NFC))); // true

        // 7. Set uses content equality, not reference equality.
        Set<String> identifiers = new HashSet<>();
        identifiers.add(new String("ticket-01"));

        System.out.println(identifiers.contains("ticket-01")); // true
    }
}
~~~

Output:

~~~text
true
false
true
false
true
true
true
JAVA
2
1
false
true
true
~~~

Key takeaways from the example:

1. Literals and constant string expressions can point to the same interned object.
2. **new String(...)** creates a different object even though the content equals the literal.
3. **equals()** compares content; **==** compares identity.
4. **intern()** returns the canonical reference for the content.
5. **strip()** and **toUpperCase()** do not mutate the original String.
6. **length()** measures UTF-16 code units, not necessarily the number of visible characters.
7. Unicode normalization must be performed explicitly when the contract requires it.
8. **HashSet<String>** uses String's equality rules when looking up elements.

## 17. Checklist for Using String in Java 27

Before finalizing a piece of string-handling code, check:

- When comparing **content**, did you use **equals()** or a comparison strategy with a clear contract?
- Did you distinguish **null**, the empty string, and whitespace-only strings?
- If you called **replace()**, **strip()**, or another transformation method, did you use the return value?
- Are you using **==** just because a test with two literals returned true?
- Are you mistaking **final String** for an object-mutation mechanism or interning guarantee?
- Are you calling **intern()** yourself when you only need to compare with **equals()**?
- When working with Unicode, are **char** indices and **length()** the right unit for your requirement?
- If different Unicode representations or letter cases should be treated as equivalent, have you explicitly specified normalization and locale?
- If building a string through repeated concatenations in a loop, are **StringBuilder** or **String.join()** more appropriate?
- If using String as a data key, are you relying on the **equals()**/**hashCode()** contract rather than reference identity or hash alone?

## Conclusion

**String is immutable**, so transformation operations do not modify the content of an existing object. **equals()** checks content, while **==** checks whether two references point to the same object. The **string pool** is an interning mechanism for constant strings and explicitly interned strings; it enables reference sharing in defined cases, but does not replace content comparison.

In Java 27, choose your comparison based on **problem semantics**, not on the coincidence that two variables share a reference. When processing real-world text, also account for null, UTF-16 code units, Unicode normalization, and locale to obtain accurate, readable, and maintainable results.
