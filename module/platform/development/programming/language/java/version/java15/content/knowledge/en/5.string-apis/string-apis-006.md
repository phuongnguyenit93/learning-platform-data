# String.stripIndent() with Externally Received Text (Java 15+)

## Objectives

Know when to use **String.stripIndent()** to normalize shared indentation in multi-line text read from **files, network responses, or external data sources**; understand the exact whitespace-removal and line-ending normalization mechanics; distinguish this method from **strip()**, **stripTrailing()**, and source-code text block processing. In particular, recognize the case where input data **has a trailing newline character**, because it can prevent common indentation from being removed.

**String.stripIndent()** has existed since Java 15 and remains an official API in Java 17 and later. The method takes no parameters, returns a **String**, and does not mutate the original string.

## 1. Scenario: Multi-Line Data Coming from Outside

Suppose an application reads an XML snippet for display from a UTF-8 file. The file content might look like:

~~~text
    <list>
      <item>Tea</item>
    </list>
~~~

The four leading spaces on each line may be indentation added during storage, while the two extra spaces before the item tag represent relative structure to preserve. If the data is received as a String variable and **has no trailing newline**, it can be normalized:

~~~java
String incoming = "    <list>\n      <item>Tea</item>\n    </list>";
String normalized = incoming.stripIndent();
~~~

Then normalized is equivalent to:

~~~text
<list>
  <item>Tea</item>
</list>
~~~

**How it differs from text blocks:** Text blocks in Java source code have incidental indentation stripped by the compiler when creating the literal. Data read at runtime from a file or network is an **already existing String**; text block syntax cannot automatically process that data. Calling **incoming.stripIndent()** applies the processing at runtime to the received string itself.

The goal is to shift **the entire block** left by an appropriate amount while preserving the **relative indentation** among the remaining lines. This is not an operation that strips all leading spaces from every line.

## 2. How Does stripIndent() Work?

Per the Java API contract, the method processes content in these steps:

1. **Split into lines.** Line terminators recognized are LF, CR, or the CRLF pair. Line terminators are normalized to **LF (the \n character)** in the resulting string.
2. **Find the minimum common indentation.** Count leading whitespace characters on each **non-blank** line. The last line is also considered, even if the last line is blank. This is why data with a trailing line terminator can produce a different result.
3. **Reduce indentation.** Remove that common amount from the beginning of non-blank lines; the remaining **relative indentation structure** is preserved.
4. **Process line endings.** Trailing whitespace on each non-blank line is removed; lines containing only whitespace become empty lines.
5. **Rejoin the lines.** The result uses LF. The number of line terminators is preserved; if the input ended with a line terminator, the output also ends with a line terminator.

For example, consider the following content, representing leading spaces with dots for easy counting:

~~~text
....A
......B
....C
~~~

The non-blank lines are indented by 4, 6, and 4 spaces respectively; the common amount is 4. After stripIndent(), lines A and C sit flush against the left margin, while B remains indented by 2 spaces.

**Do not assume the method only removes ASCII spaces.** The API relies on **Character.isWhitespace**; a tab is also counted as **one character**, rather than automatically expanding into multiple display columns. If data mixes tabs and spaces inconsistently, the result may still look misaligned in an editor.

## 3. Important Caveat: External Text Ending with a Newline

An ordinary text file often has a trailing line terminator, such as:

~~~java
String withoutFinalNewline = "    A\n      B";
String withFinalNewline = "    A\n      B\n";
~~~

Results:

~~~text
withoutFinalNewline.stripIndent() -> "A\n  B"
withFinalNewline.stripIndent()    -> "    A\n      B\n"
~~~

In the second case, the string ends with a newline character. The empty last line makes the common indentation **0**, so the **leading** spaces remain. The method still normalizes line-ending styles, strips trailing whitespace from non-blank lines, and preserves the final line terminator.

**Practical consequence:** if an API or file typically ends with CRLF/LF, calling **raw.stripIndent()** may fail to "shift the whole block left" as desired, even when the passage visibly has clear common indentation. When writing code, inspect whether input data ends with a newline rather than just looking at content lines on screen.

If **business requirements allow discarding all trailing whitespace at the end of the text**, you can call:

~~~java
String normalized = raw.stripTrailing().stripIndent();
~~~

This strips whitespace at the **end of the entire String first**, including trailing newlines or blank lines, before computing the common indentation. **Do not use this** if you must preserve the exact number of trailing blank lines, a trailing newline, or meaningful spaces. When you need to preserve exact trailing lines while stripping indentation, write custom rules, clearly define how many lines to preserve, and test each case.

Additional note: when a blank last line contains spaces, the whitespace count of that final line itself can also limit how much indentation is removed. Thus, the same visible content may be processed differently depending on the end of the string.

## 4. Complete Java 17+ Example: Reading Data from a File

This example creates a temporary UTF-8 file to simulate external data, reads it back with **Files.readString(...)**, applies **stripIndent()**, and compares the case with a trailing CRLF. The **visible(...)** method renders line breaks as slash-and-letter `n`/`r` rather than real line breaks, making results easy to verify.

Save the code as **ExternalStripIndentDemo.java**:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class ExternalStripIndentDemo {
    static String visible(String text) {
        return "[" + text.replace("\\", "\\\\")
                         .replace("\r", "\\r")
                         .replace("\n", "\\n")
                         .replace("\t", "\\t") + "]";
    }

    public static void main(String[] args) throws IOException {
        String dataFromOutside =
                "    <list>\r\n      <item>Tea</item>   \r\n    </list>";
        Path file = Files.createTempFile("indent-input-", ".txt");

        try {
            Files.writeString(file, dataFromOutside, StandardCharsets.UTF_8);
            String received = Files.readString(file, StandardCharsets.UTF_8);

            System.out.println("raw: " + visible(received));
            System.out.println("stripIndent: " + visible(received.stripIndent()));

            String withFinalNewline = received + "\r\n";
            System.out.println("final CRLF: "
                    + visible(withFinalNewline.stripIndent()));
            System.out.println("trailing removed first: "
                    + visible(withFinalNewline.stripTrailing().stripIndent()));

            String spaced = "    A\n      B";
            System.out.println("strip: " + visible(spaced.strip()));
            System.out.println("stripIndent 2: " + visible(spaced.stripIndent()));
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac -encoding UTF-8 ExternalStripIndentDemo.java
java ExternalStripIndentDemo
~~~

**Exact stdout:**

~~~text
raw: [    <list>\r\n      <item>Tea</item>   \r\n    </list>]
stripIndent: [<list>\n  <item>Tea</item>\n</list>]
final CRLF: [    <list>\n      <item>Tea</item>\n    </list>\n]
trailing removed first: [<list>\n  <item>Tea</item>\n</list>]
strip: [A\n      B]
stripIndent 2: [A\n  B]
~~~

Analysis of the output lines:

- **raw:** preserves the exact content read from the file, including CRLF and three trailing spaces on the item line.
- **stripIndent:** removes the 4 common leading spaces; the item line stays indented by 2 spaces; trailing spaces on the item line are removed; CRLF turns into LF.
- **final CRLF:** when data ends with CRLF, the effective common indentation is 0, so the entire block stays indented; the trailing CRLF becomes LF.
- **trailing removed first:** removing trailing whitespace from the text before stripping indentation shifts the block left; in return, the final line break is lost.
- **strip / stripIndent 2:** strip() only removes whitespace **at the two ends of the entire String**; it does not uniformly strip common indentation per line. stripIndent() removes the common level and preserves line B's relative indentation.

The program was compiled with **javac --release 17** and run on JDK 24. The temporary file is deleted in the finally block even if an IOException occurs during reading or writing.

## 5. Choosing the Right API for Received Data

| Need | API / Approach | What to Watch Out For |
| --- | --- | --- |
| Remove whitespace at **both ends of the entire** text | **strip()** | Does not handle the start of every line uniformly; may strip trailing newlines. |
| Remove whitespace at the **end of the entire** text | **stripTrailing()** | Loses trailing blank lines or newlines; only use if allowed. |
| Remove **common indentation** of a multi-line block | **stripIndent()** | A trailing newline can make common indentation 0; trailing whitespace per line is removed. |
| Add or remove a **fixed number of indent characters** per line | **indent(int n)** | Different rules from stripIndent(); check its effect on newlines carefully. |
| Keep text intact for signature verification, byte comparison, legal logging, or protocol parsing | **Do not alter arbitrarily** | Store/verify the original; normalize only when the data format permits. |

Specifically, **stripIndent() is not an algorithm for arbitrarily reformatting content**. With YAML, Markdown, Python source code, column-aligned data, or text where whitespace carries semantics, indentation and trailing whitespace may be part of valid content. Automatic transformation can corrupt data.

## 6. Cases Requiring Caution with External Sources

**Strings that are not multi-line text:** a short String or one without common indentation usually does not need stripIndent(). Calling the method does not replace schema and format validation.

**Content containing tabs:** Character.isWhitespace counts each tab as one whitespace unit, not by visual display width. Do not expect it to align columns mixing tabs and spaces accurately.

**CRLF data from Windows:** stripIndent() normalizes line breaks to LF. This is convenient for display and internal processing, but unsuitable if original file bytes must be preserved or resent over a protocol requiring CRLF.

**Blank lines and trailing spaces:** blank lines become empty strings; trailing whitespace on non-blank lines is removed. If trailing spaces are meaningful (such as certain Markdown syntax or fixed-format text), consider carefully before processing.

**Large text:** Files.readString and String transformations process data in memory. If inputs are very large, enforce size limits and consider multi-line processing algorithms with explicit rules; finding the minimum indentation across a whole block generally requires inspecting all the data.

**Untrusted data:** stripIndent() only processes whitespace. It **does not** escape HTML, prevent SQL injection, or sanitize scripts. To place user data into SQL, HTML, or JSON, use parameterized APIs or corresponding encoding/serialization libraries.

**Null strings or I/O errors:** the method is invoked on a String; if the receiving variable is null, calling it directly causes a NullPointerException. File read/write operations can throw IOException, so proper error and resource handling is required.

**Backslash and the letter n:** when reading real text from a file, the two characters backslash + n do not automatically become a newline character. stripIndent() does not recompile Java language escape sequences. It only sees the actual characters already inside the String.

## 7. Application Workflow

1. **Know the exact text source.** Use an explicit charset when reading files and understand whether network APIs return decoded content.
2. **Identify which whitespace is purely presentational.** Only strip common indentation if the format and consumers permit it.
3. **Inspect the end of the string.** Distinguish between no trailing newline, one trailing newline, multiple trailing blank lines, and a last line containing only whitespace.
4. **Pick the right normalization approach.** stripIndent() fits blocks with common indentation; stripTrailing().stripIndent() fits only when trailing whitespace at the end of the entire string may be discarded.
5. **Test using strings with visible newlines and whitespace.** Compare with equals against expected values or render `\r`, `\n`, `\t` characters in tests. Test CRLF and LF files, empty lines, tabs, and empty strings.
6. **Keep the original if verification or recovery is needed.** The method returns a different String value when changes occur; store the original separately when audit, signatures, or reprocessing are required.

## 8. Takeaway

**String.stripIndent()** removes incidental indentation from a **multi-line String received at runtime**. It computes common indentation, preserves relative indentation, drops trailing whitespace on each non-blank line, and normalizes CR/LF/CRLF to LF. With external data, **pay special attention to a trailing newline**, as it can prevent the block from shifting left. Use only when the data's rules allow whitespace modification.

## References

- Oracle Official Documentation, **String.stripIndent()**, Java 17: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html#stripIndent()
- Oracle Official Documentation, **Text Blocks**, Java 17: https://docs.oracle.com/en/java/javase/17/text-blocks/index.html