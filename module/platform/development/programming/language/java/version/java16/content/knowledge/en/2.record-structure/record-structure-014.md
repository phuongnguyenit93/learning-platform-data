# Local Records in Methods and Restrictions on Accessing External Variables

## 1. What Is a Local Record?

Java allows declaring a record directly inside a block, typically within a method or constructor body. This type is called a *local record*. It is useful when an algorithm needs a small data type to group intermediate values, yet that type only makes sense within the current processing scope.

~~~java
import java.util.List;

class CsvParser {
    void parse() {
        record Row(String name, int age) {}

        List<Row> rows = List.of(
            new Row("An", 20),
            new Row("Binh", 22)
        );

        rows.forEach(System.out::println);
    }
}
~~~

`Row` is declared only inside the `parse()` method. Code outside the method cannot use the name `Row` to declare variables or parameters. Each record instance is still a normal Java object, with a constructor, accessors, and record value methods.

Local records are a stable Java feature available since Java 16. They are especially useful when a named, structured data type with component-based equality is needed for a local processing step.

Lesson objectives:

- Declare and use local records inside methods, constructors, or blocks.
- Understand the name scope of a local record.
- Understand why local records are implicitly static.
- Distinguish passing data into components from capturing external variables.
- Recognize that local records have no enclosing instance and cannot directly access instance members of the outer object.
- Compare local records with local classes and lambdas.
- Choose among local records, member records, and top-level records.

## 2. Syntax and Scope of Local Records

Declaration syntax matches regular records:

~~~java
record LocalName(Type component1, Type component2) {
    // Constructors and methods if needed
}
~~~

The difference is declaration placement. A local record must sit inside a block, such as a method or constructor body:

~~~java
class ReportBuilder {
    void build() {
        record Summary(String title, int rowCount) {
            boolean isEmpty() {
                return rowCount == 0;
            }
        }

        Summary summary = new Summary("Monthly report", 12);
        System.out.println(summary.isEmpty());
    }
}
~~~

The name `Summary` is only in scope within the block where it is declared and the remainder of that block. You cannot use a local record's name in another method:

~~~java
class ReportBuilder {
    void build() {
        record Summary(String title, int rowCount) {}
        Summary summary = new Summary("Monthly report", 12);
    }

    void export() {
        // Invalid: Summary is not in scope in export().
        // Summary summary = new Summary("Report", 12);
    }
}
~~~

Local records can also be declared inside constructors:

~~~java
class ImportJob {
    ImportJob(String source, int lineCount) {
        record InputInfo(String source, int lineCount) {}

        InputInfo info = new InputInfo(source, lineCount);
        System.out.println(info);
    }
}
~~~

You can place a local record inside a nested block when the type is only needed in a smaller section:

~~~java
import java.util.List;

class Analyzer {
    void analyze(List<String> values) {
        if (!values.isEmpty()) {
            record FirstValue(String value, int length) {}

            String first = values.get(0);
            FirstValue result = new FirstValue(first, first.length());
            System.out.println(result);
        }
    }
}
~~~

Once execution leaves the declaring block, the local record name is no longer available. This limits the type's scope and avoids creating unnecessary top-level or member types.

## 3. Local Records Are Implicitly Static

A local record is implicitly static. It is not bound to an instance of the enclosing class and has no enclosing instance reference.

~~~java
class ReportService {
    private final String region = "APAC";

    void create() {
        record Report(String title, String region) {}

        // The outer method can read fields of the current object.
        Report report = new Report("Sales", this.region);
        System.out.println(report);
    }
}
~~~

In this example, `create()` reads `this.region` and passes that value to `Report`'s constructor. Once created, `Report` knows only its own `title` and `region` components.

You cannot directly access `ReportService.this` or the `region` instance field from inside the local record:

~~~java
class ReportService {
    private final String region = "APAC";

    void create() {
        record Report(String title) {
            String fullTitle() {
                // Invalid: local record has no enclosing instance.
                // return ReportService.this.region + " - " + title;
                return title;
            }
        }
    }
}
~~~

`Report` knows only what is declared in its components, method parameters, or accessible static members. This is a consequence of implicit static semantics.

## 4. Local Records Do Not Capture Local Variables or Method Parameters

This is the most important point to remember. Regular local classes and lambdas can capture `final` or effectively final local variables within allowed scope. Local records do not capture local variables of the enclosing method.

Invalid example:

~~~java
class LabelBuilder {
    void build(String prefix, String value) {
        record Label(String value) {
            String text() {
                // Invalid: prefix is a variable from the outer method.
                // return prefix + value;
                return value;
            }
        }
    }
}
~~~

Even if `prefix` is not modified after initialization, the local record still does not capture it. Being effectively final does not change this rule.

There are two common ways to supply the needed data.

### Approach 1: Pass the Variable as a Component

If the value should become part of the record's data, declare a corresponding component:

~~~java
class LabelBuilder {
    void build(String prefix, String value) {
        record Label(String prefix, String value) {
            String text() {
                return prefix + value;
            }
        }

        Label label = new Label(prefix, value);
        System.out.println(label.text());
    }
}
~~~

`prefix` and `value` here are components of `Label`. They are passed through the constructor, not captured from the method.

### Approach 2: Pass the Variable as a Method Parameter

If the value is only needed in one computation and does not need to be stored in the record, pass it as a method parameter:

~~~java
class LabelBuilder {
    void build(String prefix, String value) {
        record Label(String value) {
            String textWith(String prefix) {
                return prefix + value;
            }
        }

        Label label = new Label(value);
        System.out.println(label.textWith(prefix));
    }
}
~~~

This keeps the record holding only its own data. `prefix` is only used during the `textWith()` call.

Choose a component when the value belongs to the record's state; choose a method parameter when the value is only temporary context for one operation.

## 5. Local Records Do Not Capture the Enclosing Instance

Even when a local record is declared inside an instance method, it does not have the outer object's `this`. The outer method can read instance fields and then pass values into the record:

~~~java
import java.util.List;

class CsvImporter {
    private final String sourceName;

    CsvImporter(String sourceName) {
        this.sourceName = sourceName;
    }

    void importRows(List<String> names) {
        record ImportedRow(String source, String name) {}

        for (String name : names) {
            ImportedRow row = new ImportedRow(sourceName, name);
            System.out.println(row);
        }
    }
}
~~~

`sourceName` is read in the context of `CsvImporter`. The local record `ImportedRow` does not automatically hold a reference to the `CsvImporter` object. It only holds a `String` value passed into the `source` component.

If you only pass a needed component such as `sourceName`, the record has a clear structure and does not depend on the outer object's lifecycle. If you pass the entire outer object as a component, the record retains that reference as explicit data; consider whether the enclosing object is mutable and its lifecycle.

## 6. Local Records Can Declare Methods and Implement Interfaces

A local record does not only hold components. It can declare constructors, custom accessors, instance methods, and implement interfaces just like other records.

~~~java
interface NamedRow {
    String displayName();
}

class UserImporter {
    void importUser(String firstName, String lastName) {
        record UserRow(String firstName, String lastName)
                implements NamedRow {

            UserRow {
                firstName = firstName.strip();
                lastName = lastName.strip();
            }

            @Override
            public String displayName() {
                return firstName + " " + lastName;
            }
        }

        UserRow row = new UserRow(firstName, lastName);
        System.out.println(row.displayName());
    }
}
~~~

`UserRow` is scoped to the `importUser()` method, yet it can still implement the `NamedRow` interface declared in an outer scope. The compact canonical constructor normalizes components; `displayName()` computes a value from the components.

Local records can also use their own generic type parameters:

~~~java
class PairProcessor {
    void process() {
        record Pair<L, R>(L left, R right) {}

        Pair<String, Integer> pair = new Pair<>("OK", 200);
        System.out.println(pair.left() + " " + pair.right());
    }
}
~~~

The type parameters `L` and `R` belong to the local record itself. If a generic type is needed, declare type parameters directly on the record rather than depending on external variables or instances.

## 7. Comparing Local Records with Local Classes and Lambdas

Local records, local classes, and lambdas can all appear inside a method, yet serve different purposes.

| Characteristic | Local Record | Local Class | Lambda |
| --- | --- | --- | --- |
| Primary purpose | Grouping structured data with value semantics. | Defining a local type with behavior that can hold custom state. | Providing a concise implementation of a functional interface. |
| Has its own type name | Yes | Yes | No explicit class name declared. |
| Auto-generated components/accessors | Yes | No | No |
| Can capture effectively final local variables | No | Yes | Yes |
| Has enclosing instance of outer class | No | Yes if a local inner class in an instance context | Lambdas do not create a new enclosing instance; `this` refers to the enclosing instance. |
| Data-based equality | Yes by default based on components | Not automatic; identity-based by default | Do not rely on lambda equality. |
| Use as intermediate data type | Very suitable | Possible, if custom state/behavior is needed | Unsuitable as a data-carrier replacement. |

Example of a local class able to capture a variable:

~~~java
class Formatter {
    void format(String prefix) {
        class LocalFormatter {
            String apply(String value) {
                return prefix + value;
            }
        }

        LocalFormatter formatter = new LocalFormatter();
        System.out.println(formatter.apply("Java"));
    }
}
~~~

A lambda can also capture effectively final variables:

~~~java
class Formatter {
    void format(String prefix) {
        java.util.function.Function<String, String> formatter =
            value -> prefix + value;

        System.out.println(formatter.apply("Java"));
    }
}
~~~

Local records do not use this capture mechanism. They fit when named data representation is needed, while local classes or lambdas may fit better when behavior must close over local variables.

## 8. Using Local Records in Collection and Stream Processing

Local records are useful when a method needs to group multiple values into a structured element, such as parsing results, grouped data, or intermediate statistics.

Example grouping names and lengths:

~~~java
import java.util.List;

class NameAnalyzer {
    void analyze(List<String> names) {
        record NameInfo(String name, int length) {}

        List<NameInfo> result = names.stream()
            .map(name -> new NameInfo(name, name.length()))
            .toList();

        result.forEach(System.out::println);
    }
}
~~~

`NameInfo` gives each element meaningful component names instead of using an unstructured value pair. `Stream.toList()` has been available since Java 16 and returns an unmodifiable list.

Example grouping data by key:

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

class SalesAnalyzer {
    void summarize(List<Sale> sales) {
        record KeyTotal(String region, long total) {}

        Map<String, Long> totals = sales.stream()
            .collect(Collectors.groupingBy(
                Sale::region,
                Collectors.summingLong(Sale::amount)
            ));

        List<KeyTotal> result = totals.entrySet().stream()
            .map(entry -> new KeyTotal(entry.getKey(), entry.getValue()))
            .toList();

        result.forEach(System.out::println);
    }

    record Sale(String region, long amount) {}
}
~~~

In this example, `KeyTotal` is only needed for the report generation step in `summarize()`. If multiple methods or classes need this type, consider promoting it to a member record or top-level record.

## 9. Local Records Can Be Returned Externally via Interfaces

Because a local record's name is scoped solely to the method, other methods cannot declare the return type directly as that local record. If results must be returned outside the method, use an interface or another public type as the contract.

~~~java
import java.util.List;

interface ParsedRow {
    String name();
    int age();
}

class Parser {
    List<ParsedRow> parse() {
        record Row(String name, int age) implements ParsedRow {}

        return List.of(
            new Row("An", 20),
            new Row("Binh", 22)
        );
    }
}
~~~

Callers can receive results via the interface:

~~~java
List<ParsedRow> rows = new Parser().parse();

for (ParsedRow row : rows) {
    System.out.println(row.name() + ": " + row.age());
}
~~~

Callers do not need to know the local record name `Row`. They depend solely on the `ParsedRow` contract.

If callers need to use constructors, pattern matching by concrete type, reflection on a stably named type, or expose the type in a public API, declare the record at member or top-level scope instead of locally.

## 10. When Should You Use Local, Member, or Top-Level Records?

| Scenario | Appropriate Choice |
| --- | --- |
| Type serves only one method or block | Local record. |
| Multiple methods in the same class need that type | Member nested record. |
| Type belongs to a specific interface or domain type | Nested record in interface/class/record. |
| Type is used across multiple packages or modules | Top-level record. |
| Need to capture effectively final local variables | Consider a local class or lambda; local records do not capture. |
| Need to hold separate mutable instance state or extra fields | A regular class may be more suitable. |
| Need intermediate data with components and value equality | Local record. |

Do not choose a local record merely to reduce file count. The main benefit is limiting the type's scope when it genuinely only makes sense within a single operation. Once a type becomes part of a contract between multiple components, promote it to a broader scope.

## 11. Complete Example: Parsing Data Lines Inside a Method

The following example uses a local record to represent parsed data lines. The `ParsedLine` type exists only inside `parseLines()`:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class Demo {
    private final String source;

    Demo(String source) {
        this.source = Objects.requireNonNull(source, "source");
    }

    List<String> parseLines(List<String> input) {
        record ParsedLine(String source, int lineNumber, String content) {
            ParsedLine {
                source = Objects.requireNonNull(source, "source");
                content = Objects.requireNonNull(content, "content").strip();
                if (lineNumber < 1) {
                    throw new IllegalArgumentException("lineNumber must be positive");
                }
            }

            String display() {
                return source + ":" + lineNumber + ": " + content;
            }
        }

        List<ParsedLine> parsed = new ArrayList<>();

        for (int i = 0; i < input.size(); i++) {
            // Outer method reads this.source and passes it into the component.
            parsed.add(new ParsedLine(source, i + 1, input.get(i)));
        }

        return parsed.stream()
            .map(ParsedLine::display)
            .toList();
    }

    public static void main(String[] args) {
        Demo demo = new Demo("users.csv");

        List<String> lines = List.of(
            "An,20",
            "Binh,22"
        );

        demo.parseLines(lines).forEach(System.out::println);
    }
}
~~~

Compile and run with JDK 16 or later:

~~~bash
javac --release 16 Demo.java
java Demo
~~~

Points to observe:

1. `ParsedLine` is declared only inside the `parseLines()` method.
2. The local record does not capture `this` or `Demo`'s `source` field.
3. The outer method reads `source` and passes that value through a component of the same name.
4. The compact canonical constructor validates and normalizes data.
5. The instance method `display()` operates on the local record's components.
6. After transforming to `List<String>`, the method returns a public type that callers can use without knowing the local type.

## 12. Common Mistakes and Fixes

1. **Assuming local records capture effectively final variables:** incorrect; pass variables as components or method parameters.
2. **Accessing `Outer.this` inside a local record:** local records have no enclosing instance; read the value in the outer method and pass it in.
3. **Using a local record's name in another method:** the name is only in scope within its declaring block; promote the type to member or top-level if sharing is needed.
4. **Thinking local records can only be declared in instance methods:** they can be declared in methods, constructors, or appropriate blocks.
5. **Using a local record to replace a lambda:** records represent data; lambdas represent functional interface behavior.
6. **Confusing components with captured variables:** components are data passed into constructors; captured variables are external variables implicitly held by local classes/lambdas.
7. **Trying to use an outer generic class's type parameter as if the local record had an outer instance:** local records have implicit static semantics; declare separate type parameters or pass suitably typed values.
8. **Exposing a local record in a public API:** callers cannot reference the local type's name; use an interface or move the record to member/top-level scope.

## 13. Practice Exercises

1. Write a `parse()` method with a local record `Token(String text, int position)`. Create a list of tokens from an input string.
2. Write a local record `Summary(String prefix, String value)` and pass the method parameter `prefix` to its constructor. Explain why this is not variable capture.
3. Try referencing an effectively final local variable from inside a local record. Explain why the compiler rejects it.
4. Declare a local record inside a constructor and use it to validate input data.
5. Compare a local record and a local class when both need to use a method's `prefix` variable.
6. Write a `RowView` interface, then declare a local record implementing the interface and return the result via `List<RowView>`.
7. Use a local record in a Stream pipeline to group names and lengths, then collect the result into a list.
8. Identify when a local record should be moved to a member nested record or a top-level record.

## Key Takeaways

A local record is a record declared inside a block, usually a method or constructor, and its name is only in scope within that block. Local records are implicitly static, so they do not capture local variables or method parameters, hold no enclosing instance, and cannot directly access `Outer.this` or instance fields of the outer object. To use external data, read it in the enclosing method and pass it into the constructor as a component, or pass it as a parameter to the local record's method. Compared with local classes and lambdas, local records fit grouping data with names, accessors, and component-based equality; local classes and lambdas can capture effectively final variables. When a type must appear in API signatures or be used across multiple methods, move it to a member record or top-level record. These are stable Java record rules since Java 16, continuing to apply in modern Java.

**Official references:**

- [OpenJDK JEP 395 – Records](https://openjdk.org/jeps/395)
- [Java Language Specification – Local Class and Interface Declarations, Section 14.3](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-14.html#jls-14.3)
- [Java Language Specification – Record Classes, Section 8.10](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.10)
- [Java Language Specification – Inner Classes and Enclosing Instances, Section 8.1.3](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.1.3)
