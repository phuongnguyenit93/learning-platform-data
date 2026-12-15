# Using Text Blocks in Expressions, Arguments, and String Constants (Java 15+)

## Objectives

Learn how to use **text blocks** when a Java expression needs a multi-line string, when passing strings directly into methods or constructors, and when declaring string constants. The usages below are official syntax since Java 15 and continue to work in Java 17 and newer releases.

## 1. What Is a Text Block?

A text block is a **literal of type String**: you write multi-line content between two pairs of triple double quotes ("""). It can appear anywhere a regular string literal can appear. A text block is not a new data type, not a raw string, and does not automatically replace variable names with their values.

The opening delimiter """ **must be followed by a line terminator**; whitespace may precede the line terminator. The compiler normalizes line endings, strips common incidental indentation, and processes escape sequences. As a result, the actual content may differ from how the code appears aligned in source.

The following example consists of statements inside a method, such as main:

~~~java
String withFinalNewline = """
        A
        B
        """;
String withoutFinalNewline = """
        A
        B""";

System.out.println(withFinalNewline.equals("A\nB\n")); // true
System.out.println(withoutFinalNewline.equals("A\nB")); // true
~~~

When the closing delimiter is on a **separate line**, the newline immediately before it becomes part of the string. When the closing delimiter is placed **immediately after the last character**, no trailing newline is generated. This matters for print statements, network payloads, and string comparisons.

## 2. Using Text Blocks as Expressions

Because the result is a String, a text block can appear on the right-hand side of an assignment, in branches of a conditional operator, in string concatenation, and as the receiver of String method calls.

- **Assignment and conditional selection**: each branch of a conditional expression can evaluate to a text block.
- **String concatenation**: use the + operator when combining with a label or another string; keep track of newlines at the concatenation point.
- **Transformation and formatting**: call String methods such as .contains(), .strip(), .replace(), or .formatted() on the result of a text block.

Example:

~~~java
boolean detailed = true;
String description = detailed
        ? """
          Chế độ đầy đủ
          Hiện toàn bộ trường dữ liệu.
          """
        : """
          Chế độ ngắn gọn
          """;

String message = """
        Xin chào, %s!
        Bạn có %d thông báo.
        """.formatted("Lan", 3);

String report = "Báo cáo:\n" + description;
~~~

**.formatted(...)** is a String method introduced in Java 15; in the template above, %s is replaced by a string and %d by an integer at runtime. This method returns a new string. Text blocks **do not have automatic variable interpolation**: writing a variable name inside the content simply produces those literal characters. When you want a literal percent sign in a string used with .formatted(), write %%.

## 3. Passing Directly as an Argument

A text block can be passed **directly** to any compatible String parameter, such as print methods, text-processing methods, or constructors taking a String:

~~~java
System.out.print("""
        Hướng dẫn:
        1. Đăng nhập.
        2. Chọn tài liệu.
        """);
~~~

There is no need to create a temporary variable if the content is used only once. When a method accepts a single string, the entire text block is **one String argument**, regardless of how many lines it spans. If the print method appends a newline itself, consider whether the text block already ends with one: use print when you do not want println to add another newline.

Static JSON, HTML, or SQL content can also be passed as an argument this way. The text block only creates the string; parsing, escaping, and format validity remain the responsibility of the receiving API.

## 4. Using as String Constants

A text block is a **string literal**, so it is a **compile-time constant expression**. A String variable declared final and initialized with a text block or a concatenation of string constants can be a Java *constant variable*.

~~~java
static final String COMMAND = """
        RUN""";

static final String SQL = """
        SELECT id, name
        FROM users
        WHERE active = ?
        """;
~~~

COMMAND has the exact value "RUN" (with no trailing newline). It can be used in places requiring a compile-time String constant, such as switch case labels. SQL preserves newlines between lines and at the end of the string; the ? placeholder is intended for a PreparedStatement parameter when using JDBC.

**Distinguishing final from compile-time constants:** a static final String initialized by a call such as .formatted(...) is a reference that cannot be reassigned after initialization, yet **its value is not a constant expression**. Therefore, it cannot be used as a switch case label that requires a compile-time constant. Simply adding final does not turn a runtime computation into a compile-time constant.

## 5. Complete Java 17+ Example

Save the code below in **`TextBlockDemo.java`**. The program demonstrates a conditional expression, a method call accepting a String argument, string formatting, and a String constant used in a switch.

~~~java
public class TextBlockDemo {
    private static final String COMMAND = """
            RUN""";
    private static final String SQL = """
            SELECT id, name
            FROM users
            WHERE active = ?
            """;

    static void show(String text) {
        System.out.print(text);
    }

    public static void main(String[] args) {
        boolean full = true;
        String view = full
                ? """
                  Chế độ: đầy đủ
                  """
                : """
                  Chế độ: gọn
                  """;
        show(view);

        show("""
                Truyền trực tiếp text block.
                """);

        String greeting = """
                Xin chào, %s!
                """.formatted("Lan");
        show(greeting);

        System.out.println("SQL có xuống dòng: " + SQL.contains("\n"));

        switch ("RUN") {
            case COMMAND -> System.out.println("Khớp hằng chuỗi.");
            default -> System.out.println("Không khớp.");
        }
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac -encoding UTF-8 TextBlockDemo.java
java TextBlockDemo
~~~

Stdout output:

~~~text
Chế độ: đầy đủ
Truyền trực tiếp text block.
Xin chào, Lan!
SQL có xuống dòng: true
Khớp hằng chuỗi.
~~~

Explanation: the true branch of the conditional operator yields the string "Chế độ: đầy đủ" with a trailing newline; show prints that string verbatim. The next text block argument is passed directly to show. Calling .formatted("Lan") fills the name into the template and returns a String. SQL contains newline characters, so contains("\n") returns true. Finally, COMMAND is a compile-time constant with value "RUN", so the case COMMAND label is valid and matched. This example was compiled and run with JDK 24; the syntax used is also valid on Java 17.

## 6. Practical Notes and Common Mistakes

1. **Forgetting the newline after the opening delimiter.** You cannot write a whole text block on one line by opening with triple quotes and putting content right after them. If you only need a short single line, a regular double-quoted string is usually clearer.
2. **Misunderstanding whitespace and newlines.** Do not deduce the final value from the number of indentation spaces visible in your editor; Java automatically strips common indentation. The closing delimiter's position determines the trailing newline. When exact verification is needed, compare against a literal with \n as in Section 1.
3. **Mistaking text blocks for raw strings.** Escapes such as \n, \t, and \\ remain active. You can use \s to preserve a needed space and a trailing \ at the end of a line to suppress the adjacent newline; use them only when display requirements truly demand it. Single double-quote characters inside a text block generally do not need escaping.
4. **Assuming variable interpolation exists.** A text block containing %s is just a literal character template until .formatted(...) or String.format(...) is called. The formatted result depends on runtime arguments, so it is not a compile-time constant.
5. **Confusing text blocks with safe data handling.** For SQL with user-supplied values, use PreparedStatement and bind parameters via its API; do not use .formatted(...) to inject input directly into SQL queries. For JSON/HTML, use an appropriate encoding/escaping library for dynamic data.
6. **Adding or missing a newline when passing arguments.** Many APIs treat whitespace as data. Verify the content and target API requirements before sending strings, especially for protocols, exact matching, or snapshot tests.
7. **Using constants in the wrong context.** A standalone text block can be a String constant, but the result of .formatted(), another method call, or concatenation with a runtime variable does not become a constant expression, even when stored in a final variable.

## 7. Quick Selection Guide

Use a **text block** when content is inherently multi-line and preserving layout makes code easier to read; use a regular string literal when there is only one short line. Use it directly in **expressions** to select, concatenate, or transform strings; pass it directly as an **argument** if used only once; use **static final String** when a shared multi-line template is needed. Always check indentation, trailing newlines, and the difference between compile-time constants and runtime-generated strings.
