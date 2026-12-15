# Single, Consecutive Double Quotes, and Delimiters in Java Text Blocks

## Goal

Distinguish between double quotes inside **String content** and the triple double-quote sequence that **marks text block boundaries**. Understand when one or two double quotes are preserved as-is, why three consecutive quotes must be escaped when they are data, and how to write Java code snippets that contain the delimiter itself. This syntax has been standard since **Java 15** and continues to work in current releases such as **Java 17+**.

## 1. Opening Delimiter, Closing Delimiter, and Content

A text block is a way of writing a **String literal**. The opening delimiter consists of exactly three double quotes followed by a line terminator; the closing delimiter also consists of three double quotes.

~~~java
String message = """
        Cô ấy nói: "Xin chào!"
        Hai dấu liền nhau: ""
        """;
~~~

In this example, the triple quotes after the equals sign are the **opening delimiter**; the triple quotes before the semicolon are the **closing delimiter**. The quotes surrounding the spoken phrase and the pair of quotes in the middle are **data characters**, not delimiters.

A line terminator is required after the opening triple quotes. Therefore, the following form is **intentionally invalid and does not compile**:

~~~java
String wrong = """Xin chào""";
~~~

The line terminator after the opening delimiter is part of the opening syntax and does not automatically add a leading empty line to the `String` value. Java also strips incidental common indentation from the text block content.

## 2. Single Double Quote: Used Directly

A single double quote inside a text block **does not need to be escaped**. This is an obvious difference compared to an ordinary string literal delimited by a single pair of double quotes.

~~~java
String quote = """
        Tên sách: "Effective Java".
        Anh ấy nói "OK" rồi rời đi.
        """;
~~~

Both pairs of quotes surrounding the book title or the word `OK` are `String` data. When the closing delimiter is placed on its own line as shown above, each content line ends with a newline; this example produces a string ending with a newline after the second sentence.

Preserving quotes in text blocks makes JSON, HTML, SQL, or Java source code much easier to read. However, a text block only produces a `String`: it does not automatically validate JSON/HTML, execute embedded Java code, or escape dynamic data for the target format.

## 3. Two Consecutive Double Quotes: Still Data

Two adjacent double quotes **do not form a delimiter**; they are simply two characters in the text block string.

~~~java
String pairs = """
        Ký hiệu hai nháy: ""
        Có thể chứa cả ""Java"".
        Ví dụ mã: String empty = "";
        """;
~~~

Here, the line containing the empty `String` declaration statement is just **text** stored in the `pairs` variable. It does not create an `empty` variable in the running program. Also note the distinction:

- **Outside a text block**, two double quotes form an empty Java string literal.
- **Inside text block content**, two double quotes are two consecutive quote characters within a larger `String`.

Single or paired double quotes can usually be written directly; there is no reason to prepend a backslash to every quote.

## 4. Three Consecutive Double Quotes: Avoiding Closing the Text Block

When you need to store **three consecutive double quotes** as data, writing all three unescaped may cause the compiler to interpret them as the **closing delimiter** of the open text block. The code that follows is then no longer inside the `String` and typically causes syntax errors.

The clearest solution is to use a backslash-and-double-quote escape sequence for the **first quote** of the triple:

~~~java
String triple = """
        Ba dấu: \"""
        """;
~~~

The data after "Ba dấu:" has three double quotes: the first is written using the **backslash + double-quote** escape, and the following two are written directly. When the `String` is printed, all three become ordinary double quotes, **with no backslash**.

~~~text
Ba dấu: """
~~~

Escaping happens during Java's string processing. The **backslash + double-quote** escape produces exactly one double-quote character. That is why it can be used to avoid colliding with the delimiter.

If text contains three double quotes inside a comment, JSON snippet, or Java code snippet **embedded in a text block**, it is still subject to this rule. Quotes are not protected just because they appear inside something that "looks like a comment" in another language.

## 5. Four and More Consecutive Quotes

For sequences longer than three quotes, ensure **there is no unescaped sequence of three adjacent quotes left in the content**. You may escape more than one quote for readability.

For example, to store **four** consecutive double quotes:

~~~java
String four = """
        Bốn dấu: \"\"""
        """;
~~~

On the data line, the first two quotes are represented using two **backslash + double-quote** escapes, and the last two are written directly. The result is still exactly four consecutive double quotes:

~~~text
Bốn dấu: """"
~~~

Do not insert spaces between the quotes just to make the program compile: doing so **changes the `String` value**. For very long sequences, use enough escapes so readers can count each quote and no unescaped triple is interpreted as a delimiter.

## 6. Embedding a Java Snippet Containing a Text Block Inside Another Text Block

A common scenario when writing documentation, code examples, or code generators is wanting a `String` to contain a Java snippet that itself uses a text block. You must escape the triple quotes of the **stored snippet** so they do not close the **outer** text block.

~~~java
String nestedCode = """
        String message = \"""
                Xin chào!
                \""";
        """;
~~~

The `String` content above contains a Java snippet equivalent to:

~~~java
String message = """
        Xin chào!
        """;
~~~

This is **not a nested text block at the Java syntax level**. The compiler sees only one outer text block; the delimiter characters of the embedded snippet are data. The escaped opening and closing triples of the embedded snippet are translated into ordinary quote characters in the resulting `String` value. Storing code in a `String` does not cause the inner code to execute automatically.

## 7. Closing Delimiter Placement and Trailing Newline

For text blocks, placing the closing delimiter on its own line usually makes boundaries easiest to distinguish. The closing delimiter's position also determines **whether there is a trailing newline at the end of the `String`**.

~~~java
String withNewline = """
        Hello
        """;
String withoutNewline = """
        Hello""";

System.out.println(withNewline.equals("Hello\n"));  // true
System.out.println(withoutNewline.equals("Hello"));  // true
~~~

When placing the closing delimiter immediately after the content on the same line—especially if the content also ends with a double quote—a sequence of adjacent quotes is very easy to misread. If you need an exact byte/character-level `String` comparison, verify both the delimiter placement and trailing newline characters after compilation.

**Do not use Unicode escapes to dodge delimiters.** For example, a Unicode escape representing a double quote is processed early, before Java tokenizes the source. To prevent a triple quote from closing a text block, use the standard **backslash + double-quote** escape; do not rely on Unicode escapes as a workaround.

## 8. Complete Java 17+ Program

Save the file as **QuoteTextBlockDemo.java**. This example runs with one, two, three, and four double quotes; a Java snippet containing a text block stored in a `String`; and a trailing newline check.

~~~java
public class QuoteTextBlockDemo {
    public static void main(String[] args) {
        String one = """
                Một dấu: "Java"
                """;
        String two = """
                Hai dấu: ""Java""
                """;
        String three = """
                Ba dấu: \"""
                """;
        String four = """
                Bốn dấu: \"\"""
                """;
        String nestedCode = """
                String message = \"""
                        Xin chào!
                        \""";
                """;

        System.out.print(one);
        System.out.print(two);
        System.out.print(three);
        System.out.print(four);
        System.out.println("Có ba dấu nháy: " + nestedCode.contains("\"\"\""));
        System.out.print(nestedCode);

        String noFinalNewline = """
                Kết thúc bằng dấu nháy: "Java" """;
        System.out.println("Có newline cuối: " + noFinalNewline.endsWith("\n"));
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac -encoding UTF-8 QuoteTextBlockDemo.java
java QuoteTextBlockDemo
~~~

Exact stdout:

~~~text
Một dấu: "Java"
Hai dấu: ""Java""
Ba dấu: """
Bốn dấu: """"
Có ba dấu nháy: true
String message = """
        Xin chào!
        """;
Có newline cuối: false
~~~

Explanation: `one` and `two` require no escapes; `three` escapes one quote in the triple; `four` escapes two quotes in the quadruple. `nestedCode` contains the triple double-quote sequence, so `contains` returns `true`. `noFinalNewline` places the closing delimiter on the same line as the content, so there is no newline character at the end of the string.

This program was **compiled targeting Java 17** (`javac --release 17`) and ran successfully on JDK 24; it does not depend on unstandardized Java features.

## 9. Common Mistakes

1. **Mechanically escaping every double quote:** inside a text block, single and paired double quotes are usually written directly; escape only when needed to prevent delimiter recognition or improve readability.
2. **Writing raw triple quotes in data:** an unescaped triple can terminate the text block prematurely. Escape at least one quote in the sequence.
3. **Assuming the backslash remains in the `String` value:** the escape produces a double-quote character without keeping the backslash. If you actually need a backslash character, escape the backslash itself.
4. **Assuming Java code containing a text block inside a `String` gets executed:** embedded code is just text; the outer text block still needs to escape the triple quotes in that text.
5. **Placing content immediately after the opening delimiter:** a text block requires a line terminator after the opening delimiter; for a short single-line string, use a regular string literal instead.
6. **Overlooking trailing newlines and indentation:** when comparing strings or generating documentation, distinguish between newlines, stripped indentation whitespace, and actual quotes in the content.
7. **Interpolating untrusted data directly into JSON/HTML/SQL:** a text block does not make dynamic data safe; use an appropriate serializer API or parameterized query.

## 10. Key Takeaways to Distinguish

- Single double quote in content: **write directly**.
- Two consecutive double quotes in content: **write directly**.
- Three double quotes to store as data: **escape the first quote** of the triple.
- Four double quotes to store as data: you can **escape the first two quotes**.
- A triple quote at the start of the literal followed by a line terminator is the **opening delimiter**; the matching triple ending the content is the **closing delimiter**.
- When embedding Java source code that contains a text block, the triple quotes of the stored code are still **data** and must be escaped so they do not close the outer text block.

These rules are standard text block behavior as of Java 15 and continue to apply in Java 17 and later.

## References

- Oracle, *Programmer's Guide to Text Blocks* (Java 17): https://docs.oracle.com/en/java/javase/17/text-blocks/index.html
- Oracle, *Text Blocks* (Java 25): https://docs.oracle.com/en/java/javase/25/language/text-blocks.html
