# Testing matching type, different type, and null cases

## 1. Goals of testing type patterns

Pattern matching for instanceof was standardized in Java 16. When testing code that uses type patterns, both aspects must be verified: the type check returns the right result and the pattern variable is used only on paths where the pattern matched.

A test suite should include at least three input groups:

- **Matching type:** the object belongs to the pattern type or a suitable subtype; the true branch must execute and the pattern variable must read the expected data.
- **Different type:** the source expression has a static type general enough for the check to be valid, yet the actual object does not belong to the pattern type; the true branch must not execute.
- **null:** the check returns false, does not throw NullPointerException, and the program follows the default branch or the designed null-handling branch.

For example, a variable with static type Object can hold a string, a number, a StringBuilder object, or null. This is an appropriate boundary for testing the different outcomes of a type pattern.

## 2. Distinguishing runtime non-matching from compile-time errors

A different-type case can still be a valid runtime test case:

~~~java
Object value = Integer.valueOf(16);

if (value instanceof String text) {
    System.out.println(text.length());
} else {
    System.out.println("Not a string");
}
~~~

This snippet compiles because the static type of value is Object. At runtime, the object is an Integer, so the pattern does not match and the else branch executes.

Cases where the source already has a static type that cannot undergo reference casting conversion to the pattern type are compile-time errors, not runtime test cases:

~~~java
Integer value = 16;

// Does not compile: Integer cannot match String.
// if (value instanceof String text) {
//     ...
// }
~~~

Similarly, patterns that are always true given the static source type are also rejected:

~~~java
String value = "Java";

// Does not compile: String is already a subtype of CharSequence.
// if (value instanceof CharSequence chars) {
//     ...
// }
~~~

Distinguish the two types of verification:

| Situation type | How to verify |
| --- | --- |
| Valid pattern but runtime object has a different type | Run a test with a source having a general static type such as Object |
| Source is null | Run a test and verify the pattern returns false |
| No casting conversion or always-true pattern | Check compilation using a separate fixture expected to fail |

Do not put intentionally failing compilation snippets in the same file as the runnable test suite. If you want to test compiler rules, place that example in a separate file and verify the compile command fails; do not depend on exact error message text because messages can vary across JDK versions.

## 3. Writing a small function to verify matching, different-type, and null results

The example below classifies a value. The branches are ordered specifically: String, Number, then CharSequence. A string matches both String and CharSequence, so it must be caught in the String branch first.

~~~java
class ValueClassifier {
    static String classify(Object value) {
        if (value instanceof String text) {
            return "text:" + text;
        } else if (value instanceof Number number) {
            return "number:" + number;
        } else if (value instanceof CharSequence sequence) {
            return "sequence:" + sequence.length();
        } else if (value == null) {
            return "null";
        } else {
            return "other:" + value.getClass().getSimpleName();
        }
    }
}
~~~

Expected results:

| Input | Selected pattern | Result |
| --- | --- | --- |
| "Java" | String text | text:Java |
| Integer.valueOf(16) | Number number | number:16 |
| new StringBuilder("Code") | CharSequence sequence | sequence:4 |
| Boolean.TRUE | No pattern matches | other:Boolean |
| null | No pattern matches | null |

The StringBuilder case confirms the interface branch works. The string case catches ordering bugs: if CharSequence appeared before String, the result for the string would change to sequence:4.

## 4. A Java 16 test suite with no external libraries

You can create a small test program that runs directly with the JDK. This approach works well for learning examples or quickly testing a function before putting it into a project with JUnit.

~~~java
import java.util.List;
import java.util.Objects;

public class InstanceofPatternTests {
    interface Printable {
        String print();
    }

    interface Auditable {
        String audit();
    }

    static final class Report implements Printable, Auditable {
        @Override
        public String print() {
            return "printed";
        }

        @Override
        public String audit() {
            return "audited";
        }
    }

    static class Document {
        String title() {
            return "document";
        }
    }

    static final class Invoice extends Document {
        String invoiceNumber() {
            return "INV-16";
        }
    }

    static String classify(Object value) {
        if (value instanceof String text) {
            return "text:" + text;
        } else if (value instanceof Number number) {
            return "number:" + number;
        } else if (value instanceof CharSequence sequence) {
            return "sequence:" + sequence.length();
        } else if (value == null) {
            return "null";
        } else {
            return "other:" + value.getClass().getSimpleName();
        }
    }

    static String dispatch(Object value) {
        if (value instanceof Printable printable) {
            return printable.print();
        } else if (value instanceof Auditable auditable) {
            return auditable.audit();
        }
        return "unsupported";
    }

    static String describeDocument(Object value) {
        if (value instanceof Invoice invoice) {
            return "invoice:" + invoice.invoiceNumber();
        } else if (value instanceof Document document) {
            return "document:" + document.title();
        }
        return value == null ? "null" : "other";
    }

    static String inspectArray(Object value) {
        if (value instanceof String[] words) {
            return "strings:" + words.length;
        } else if (value instanceof int[] numbers) {
            return "ints:" + numbers.length;
        } else if (value instanceof Object[] objects) {
            return "objects:" + objects.length;
        }
        return value == null ? "null" : "other";
    }

    static String inspectList(Object value) {
        if (value instanceof List<?> items) {
            if (items.isEmpty()) {
                return "list:empty";
            }

            Object first = items.get(0);
            if (first instanceof String text) {
                return "list:text:" + text;
            } else if (first instanceof Number number) {
                return "list:number:" + number;
            }
            return "list:other";
        }
        return value == null ? "null" : "other";
    }

    static String requireText(Object value) {
        if (!(value instanceof String text)) {
            throw new IllegalArgumentException("Expected a non-null String");
        }
        return text.strip();
    }

    static boolean isUsefulText(Object value) {
        return value instanceof String text
                && !text.isBlank()
                && text.length() <= 20;
    }

    static void checkEquals(String label, Object expected, Object actual) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(label + ": expected <" + expected
                    + "> but was <" + actual + ">");
        }
    }

    static void expectIllegalArgument(String label, Runnable action) {
        try {
            action.run();
        } catch (IllegalArgumentException expected) {
            return;
        }
        throw new AssertionError(label + ": expected IllegalArgumentException");
    }

    static final class CountingSource {
        private int calls;

        Object next() {
            calls++;
            return calls == 1 ? Integer.valueOf(16) : Integer.valueOf(17);
        }

        int calls() {
            return calls;
        }
    }

    static void checkEvaluationCount() {
        CountingSource source = new CountingSource();

        if (source.next() instanceof String text) {
            System.out.println(text);
        } else if (source.next() instanceof Number number) {
            System.out.println(number);
        }

        checkEquals("Repeated source evaluation", 2, source.calls());
    }

    public static void main(String[] args) {
        Object[][] classifierCases = {
                {"String matches", "Java", "text:Java"},
                {"Integer matches Number", Integer.valueOf(16), "number:16"},
                {"StringBuilder matches interface", new StringBuilder("Code"), "sequence:4"},
                {"Boolean is different type", Boolean.TRUE, "other:Boolean"},
                {"null does not match", null, "null"}
        };

        for (Object[] testCase : classifierCases) {
            checkEquals((String) testCase[0], testCase[2],
                    classify(testCase[1]));
        }

        checkEquals("Invoice prioritized before Document",
                "invoice:INV-16", describeDocument(new Invoice()));
        checkEquals("Document matches supertype",
                "document:document", describeDocument(new Document()));
        checkEquals("Document null",
                "null", describeDocument(null));

        Report report = new Report();
        checkEquals("else-if selects only first branch",
                "printed", dispatch(report));
        checkEquals("Does not match interface",
                "unsupported", dispatch("plain text"));
        checkEquals("null does not match interface",
                "unsupported", dispatch(null));

        checkEquals("String array",
                "strings:2", inspectArray(new String[] {"A", "B"}));
        checkEquals("Primitive array",
                "ints:3", inspectArray(new int[] {1, 2, 3}));
        checkEquals("Object array",
                "objects:1", inspectArray(new Object[] {"A"}));
        checkEquals("Array null",
                "null", inspectArray(null));

        checkEquals("List of String",
                "list:text:Java", inspectList(List.of("Java", "16")));
        checkEquals("List of Number",
                "list:number:16", inspectList(List.of(16, 17)));
        checkEquals("Empty list",
                "list:empty", inspectList(List.of()));
        checkEquals("List input null",
                "null", inspectList(null));
        checkEquals("Not a list",
                "other", inspectList("Java"));

        checkEquals("Guard clause accepts String",
                "Java", requireText(" Java "));
        expectIllegalArgument("Guard clause rejects Integer",
                () -> requireText(Integer.valueOf(16)));
        expectIllegalArgument("Guard clause rejects null",
                () -> requireText(null));

        checkEquals("&& accepts useful text",
                true, isUsefulText("Java"));
        checkEquals("&& rejects blank text",
                false, isUsefulText("   "));
        checkEquals("&& rejects wrong type",
                false, isUsefulText(16));
        checkEquals("&& rejects null",
                false, isUsefulText(null));

        checkEvaluationCount();
        System.out.println("All instanceof pattern checks passed.");
    }
}
~~~

The test class uses checkEquals and expectIllegalArgument to always catch failures at runtime without depending on Java assert being enabled or disabled. The test cases cover:

- Exact match with String and match through superclass Number.
- Match through interface CharSequence.
- Wrong-type objects and null sources.
- Subtype Invoice must be checked before supertype Document.
- An object implementing two interfaces where the else-if chain runs only the first branch.
- Reference arrays, primitive arrays, and Object arrays.
- List<?> with string elements, numbers, an empty list, and a non-list value.
- Guard clauses and && conditions with valid, wrong-type, blank-string, or null inputs.
- Evaluation count of the source expression when a method call appears in multiple branches.

## 5. Compiling and running the test suite

Save the example as InstanceofPatternTests.java, then use JDK 16 or newer:

~~~bash
javac --release 16 InstanceofPatternTests.java
java InstanceofPatternTests
~~~

Output when all test cases pass:

~~~text
17
All instanceof pattern checks passed.
~~~

The javac command with --release 16 instructs the compiler to check syntax and APIs against the Java 16 platform. The generated bytecode can be run with JDK 16 or a newer JDK.

In a real project, migrate these test cases to the framework in use, such as JUnit 5, to integrate with builds and test reports. Keep the input groups and expected results intact; replace only the hand-written harness with the framework's assertions and test cases.

## 6. Designing a test table for multiple inputs

When a function accepts Object, a test-case table helps ensure no different value groups are missed:

| Group | Example | What to verify |
| --- | --- | --- |
| Direct match | String | Pattern variable has the right type and accessors/methods work |
| Subtype match | Integer with Number pattern | Superclass branch receives the subclass |
| Interface match | StringBuilder with CharSequence | Interface pattern works with implementing class |
| Multiple matching types | Invoice which is also Document | Specific branch is checked first |
| Different type | Boolean with string/number patterns | Does not enter the wrong branch |
| Null | null | Pattern returns false, no NPE arises from the check |
| Generic | List<?> | List is recognized; each element is checked individually |
| Array | String[], int[], Object[] | Distinguish reference arrays and primitive arrays |

For each classification function, define expected results before writing tests. If an object can match multiple patterns, the test must verify the exact branch chosen, not merely that the result is non-null.

## 7. Testing side effects and evaluation order

If branches call methods with side effects, verify both call counts and call order. For instance, when the source expression is a method call, an else-if chain can call the method again in a later branch if the earlier branch did not match.

In the test suite above, CountingSource returns one Integer on the first call and a different Integer on the second call. The String branch does not match on the first call, so the Number branch calls next() again and prints 17. The test verifies that the call counter equals two.

If the design is changed to store the result in an Object variable and test the same object, deliberately update the expectation to one call. Do not let evaluation counts change silently while merely replacing casts with type patterns.

## 8. Common mistakes when writing tests

- **Testing only matching cases:** omitting wrong-type objects and null leaves the default branch or guard clauses unverified.
- **Checking only a boolean result:** fails to confirm which branch was selected when an object matches multiple types.
- **Using an overly specific source type:** writing a test with a String variable and then trying a String or CharSequence pattern hits an unconditional compile error; use Object if the goal is to test patterns at runtime.
- **Confusing compile-time errors with runtime behavior:** a pattern without a casting conversion cannot be tested by expecting it to return false.
- **Ignoring null inside collections:** List<?> can contain null elements if the implementation allows it; checking elements with instanceof will return false for those elements.
- **Relying on Java assert without enabling assertions:** the program can run without executing the checks. The harness above uses an explicit AssertionError to avoid this issue.
- **Not testing ordering:** testing an Invoice must prove the Invoice branch is chosen before Document, not merely that the function returns some string.

**Remember:** A good test suite for instanceof type patterns needs matching, wrong-type, and null cases; add subtype, overlapping-interface, generic, array, and flow-scope cases when the function uses those constructs. Test runtime behavior with inputs of a general static type, while uncompilable rules must be verified separately at the compiler step.
