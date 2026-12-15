# Scanner with File, Path, and Charset (Java 10+)

## 1. Objective and Summary

When reading a text file with `java.util.Scanner`, there are two separate concerns: **opening the data source** (the file pointed to by `File` or `Path`) and **decoding bytes into characters** (based on `Charset`). Since **Java 10**, `Scanner` provides two constructors that accept a `Charset` object directly:

~~~java
Scanner(File source, Charset charset) throws IOException
Scanner(Path source, Charset charset) throws IOException
~~~

These are **standard library constructor signatures**, not code to redefine. Both are marked **`Since: 10`** in current Java Javadoc.

Short example:

~~~java
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Scanner;

// The following lines go inside a method that throws IOException:
File file = new File("data.txt");
Path path = Paths.get("data.txt");

try (Scanner byFile = new Scanner(file, StandardCharsets.UTF_8)) {
    // Read tokens/lines via byFile.
}

try (Scanner byPath = new Scanner(path, StandardCharsets.UTF_8)) {
    // Read the same file via Path.
}
~~~

Precondition for the example: `data.txt` must exist in the corresponding **working directory** when the program runs. `StandardCharsets.UTF_8` indicates **the bytes in the file must be decoded as UTF-8**.

**Key points:**

- `File` and `Path` are two ways to represent a file location; they **are not the file's contents**.
- `Charset` describes how to convert **bytes to Unicode characters**.
- After decoding, `Scanner` also **parses tokens** into strings, numbers, or other types; charset does not determine delimiters or locale.
- Declaring the charset explicitly avoids relying on the environment's default charset.
- When working with file sources, use **`try-with-resources`** to close `Scanner` and underlying resources.

This lesson uses APIs that remain applicable; the complete example program is designed for **Java 10 and above** and can be run on **JDK 17+**.

## 2. How Do `File`, `Path`, and `Charset` Differ?

| Concept | Java Type | Role |
| --- | --- | --- |
| File | `java.io.File` | Represents a file/directory path under the `java.io` API; does not itself hold data bytes |
| Path | `java.nio.file.Path` | Represents a filesystem path under the NIO.2 API; works naturally with `Files` |
| Charset | `java.nio.charset.Charset` | Defines how stored bytes are decoded into characters, e.g., UTF-8 |
| Scanner | `java.util.Scanner` | Reads a source, splits tokens/lines, and converts tokens into data like `int`, `double`, `String` |

Processing flow when using the two-argument constructors:

~~~text
File on disk (bytes)
     |
     | File / Path: locate and open the source
     v
Byte data
     |
     | Charset: decode
     v
Unicode characters
     |
     | Scanner: split lines/tokens, apply locale, convert types
     v
String / int / double / ... in the application
~~~

**Do not confuse `Charset` with a delimiter.** `UTF_8` does not say whether the file has commas or spaces. After opening successfully, `Scanner` splits tokens on whitespace by default; to use another delimiter, call `useDelimiter(...)`.

**Do not confuse charset with locale.** `StandardCharsets.UTF_8` supports reading accented characters; `Locale.US` affects how `Scanner.nextDouble()` recognizes decimal points and certain numeric conventions. A UTF-8 file can still contain `"1,5"` or `"1.5"` depending on the application's conventions.

## 3. Constructor `Scanner(File, Charset)`

`File` comes from `java.io`. When an application already has a `File` object, it can pass it directly:

~~~java
import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Scanner;

public class ReadFromFile {
    public static void main(String[] args) throws IOException {
        File file = new File("notes.txt");

        try (Scanner scanner =
                     new Scanner(file, StandardCharsets.UTF_8)) {
            while (scanner.hasNextLine()) {
                String line = scanner.nextLine();
                System.out.println(line);
            }
        }
    }
}
~~~

**This is a standalone Java program** saved as `ReadFromFile.java`. Prepare `notes.txt` with UTF-8 content in the working directory. If the file does not exist or cannot be opened, the constructor can throw `IOException`.

Corresponding method declaration:

~~~java
public Scanner(File source, Charset charset) throws IOException
~~~

Notable point: Java 10's `Scanner(File, Charset)` overload declares **`IOException`**; do not assume `FileNotFoundException` is the only checked exception that can appear. `FileNotFoundException` is a subclass of `IOException` and is associated with some other `Scanner(File, ...)` constructors, but when writing code for the `Charset` overload, **`IOException` is the type to handle/declare per the Javadoc**.

### When to Choose `File`?

- Existing APIs return a `File`.
- Code integrates with libraries using `java.io.File`.
- No type conversion is needed just to call the constructor: `new Scanner(file, StandardCharsets.UTF_8)` is valid.

`File` is not considered an object containing file data; `new File("notes.txt")` only creates a path object, while actual opening and reading happen in the corresponding I/O APIs.

## 4. Constructor `Scanner(Path, Charset)`

`Path` belongs to `java.nio.file`. In modern Java code that routinely uses `Files` to work with files, `Path` is the natural choice:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Scanner;

public class ReadFromPath {
    public static void main(String[] args) throws IOException {
        Path path = Paths.get("notes.txt");

        try (Scanner scanner =
                     new Scanner(path, StandardCharsets.UTF_8)) {
            while (scanner.hasNextLine()) {
                System.out.println(scanner.nextLine());
            }
        }
    }
}
~~~

Likewise, `notes.txt` must exist and be encoded in the right charset. Signature:

~~~java
public Scanner(Path source, Charset charset) throws IOException
~~~

**`Paths.get(...)` has worked since before Java 10.** In newer Java versions, `Path.of(...)` is also common, but **`Path.of` appeared in Java 11**, so the program above uses `Paths.get(...)` to maintain Java 10 compatibility.

When you have a `Path`, there is no need to convert it to `File` to read:

~~~java
Path path = Paths.get("notes.txt");
try (Scanner s = new Scanner(path, StandardCharsets.UTF_8)) {
    // ...
}
~~~

For `Path` instances belonging to special filesystems, converting to `File` is not always possible or appropriate. That is another reason to use the overload taking `Path` directly.

### Quick Comparison: `File` vs. `Path`

| Criterion | `Scanner(File, Charset)` | `Scanner(Path, Charset)` |
| --- | --- | --- |
| Source parameter | `java.io.File` | `java.nio.file.Path` |
| Encoding parameter | `java.nio.charset.Charset` | `java.nio.charset.Charset` |
| Added in Java | 10 | 10 |
| Checked exception on open | `IOException` | `IOException` |
| Reading lines/tokens after open | Identical `Scanner` methods | Identical `Scanner` methods |
| Recommendation | Suits code already using `File` | Natural for code using `Path` and `Files` |

There is no difference in token/line units just from choosing `File` instead of `Path`. When both constructors point to **the same file** and receive **the same charset**, decoded characters have the same meaning; token parsing is handled by the same `Scanner`.

## 5. Why Pass `StandardCharsets.UTF_8` Instead of Relying on Defaults?

`StandardCharsets` provides standard charset objects out of the box, such as:

~~~java
StandardCharsets.UTF_8
StandardCharsets.US_ASCII
StandardCharsets.ISO_8859_1
StandardCharsets.UTF_16
StandardCharsets.UTF_16BE
StandardCharsets.UTF_16LE
~~~

`StandardCharsets.UTF_8` is commonly chosen for Vietnamese text and many other languages. When encoding/decoding, the most important rule is that **the file's actual charset** must match the requested charset.

**Do not confuse "supports Vietnamese" with "every Vietnamese file is UTF-8".** A legacy file might use a different charset; you must know the data source, explicitly transcode, or have a charset identification/approval step. If a file is actually UTF-8 yet read as Latin-1, corrupted text (*mojibake*) can appear.

Constructors without an explicit charset, such as:

~~~java
new Scanner(file)
new Scanner(path)
~~~

use the environment's **default charset** under their respective contracts. Since Java 18, JEP 400 standardizes UTF-8 as the default charset in most Java SE configurations, yet there are configuration/environment details and older Java 10 behavior you should not rely upon when consistent data exchange is needed.

**Current recommendation:** when a file has a clear encoding contract, pass the exact `Charset` instead of relying on the host machine's settings. For example:

~~~java
try (Scanner scanner = new Scanner(
        Paths.get("data.txt"), StandardCharsets.UTF_8)) {
    // ...
}
~~~

### `Charset` vs. Charset Name as a `String`

Java has older overloads taking an encoding name:

~~~java
new Scanner(file, "UTF-8")
new Scanner(path, "UTF-8")
~~~

They **still work** and are not removed APIs. However, once you have a `Charset` object, passing it directly is easier to maintain and avoids charset-name typos:

~~~java
Charset charset = StandardCharsets.UTF_8;
Scanner scanner = new Scanner(path, charset);
~~~

When choosing a charset from dynamic configuration, you can use `Charset.forName(name)` to resolve a valid name to a `Charset` object; handle invalid configuration, unsupported charsets, and untrusted external names appropriately.

**Not every `String` passed to `Scanner` is a charset name:** the single-argument constructor `new Scanner("hello")` takes a **single String parameter** and interprets that String as **the content to scan**, not a file name or charset.

## 6. Critical Distinction: `new Scanner(String)` Does Not Open a File!

Common mistake:

~~~java
String filename = "notes.txt";
Scanner scanner = new Scanner(filename);
~~~

The snippet above creates a Scanner reading **the string `"notes.txt"` itself**, **not opening the file `notes.txt`**. Thus:

~~~java
Scanner scanner = new Scanner("100 200");
System.out.println(scanner.nextInt()); // 100
~~~

Here the source is a string literal already in memory. By contrast:

~~~java
Path path = Paths.get("notes.txt");
try (Scanner scanner = new Scanner(path, StandardCharsets.UTF_8)) {
    // Opens the data of the file pointed to by path.
}
~~~

If the user has a String containing a path, first convert it to a path object:

~~~java
String filename = "notes.txt";
Path path = Paths.get(filename);

try (Scanner scanner = new Scanner(path, StandardCharsets.UTF_8)) {
    // ...
}
~~~

Never test a line like `new Scanner(path.toString())` and assume Scanner read the file. The overload here is `Scanner(String)`, completely different from `Scanner(Path, Charset)`.

## 7. Charset Only Handles Decoding; `Scanner` Also Has Delimiters, Locale, and Token Rules

By default, Scanner treats whitespace characters as token separators, so:

~~~java
// Snippet inside a method:
Scanner scanner = new Scanner("42 7 1.5");
scanner.useLocale(java.util.Locale.US);

int a = scanner.nextInt();     // 42
int b = scanner.nextInt();     // 7
double c = scanner.nextDouble(); // 1.5
scanner.close();
~~~

**This does not depend on whether Scanner received a File or a Path.** Once decoded to text, token scanning works identically.

### Delimiter

If simple data is separated by commas:

~~~java
try (Scanner scanner = new Scanner("A,B,C")) {
    scanner.useDelimiter(",");
    while (scanner.hasNext()) {
        System.out.println(scanner.next());
    }
}
~~~

The output lines are `A`, `B`, and `C`. For standard CSV data with quotes, escape characters, and commas inside fields, do not treat `useDelimiter(",")` as a full CSV parser. Use an appropriate CSV library when formats are complex.

### Locale When Reading Numbers

~~~java
try (Scanner scanner = new Scanner("1.5")) {
    scanner.useLocale(java.util.Locale.US);
    double value = scanner.nextDouble(); // 1.5
}
~~~

`Locale` governs how various numeric formats are recognized. A UTF-8 document containing the characters `"1.5"` does not automatically force `Scanner` to treat a dot as the decimal point if the active formatting locale differs. Use `useLocale(...)` when data has a well-defined number format.

### `nextLine` and `nextInt` Do Not Consume Input the Same Way

~~~java
try (Scanner scanner = new Scanner("42 7\nNext line")) {
    int a = scanner.nextInt();
    int b = scanner.nextInt();

    String restOfLine = scanner.nextLine(); // Empty string.
    String nextLine = scanner.nextLine();   // "Next line"
}
~~~

`nextInt` reads a numeric token; the trailing newline at the end of the line may remain waiting for `nextLine`. **The first `nextLine`** in this example consumes the end of the numeric line and returns an empty string. That is text-parsing behavior, **not a UTF-8 bug or a `Path` constructor bug**.

If the goal is line-by-line processing, prefer a `hasNextLine()/nextLine()` loop. If the goal is numeric token processing, use `hasNextInt()/nextInt()` and explicitly manage delimiters, locale, and line boundaries.

## 8. Complete Program: File, Path, UTF-8, and Verifiable Output

This program **creates its own temporary file**, writes UTF-8 data, opens it in turn with `Scanner(Path, Charset)` and `Scanner(File, Charset)`, tests decoding with the wrong charset, and deletes the temporary file. There is no need to download or manually create `notes.txt`.

Save to **`CharsetScannerDemo.java`**:

~~~java
import java.io.IOException;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import java.util.Scanner;

public class CharsetScannerDemo {

    public static void main(String[] args) throws IOException {
        Path path = Files.createTempFile("scanner-java10-", ".txt");

        try {
            // "Café Việt" and two lines of numbers, saved as UTF-8.
            // Unicode escapes keep the Java source file independent of editor charset.
            String content = "Caf\u00E9 Vi\u1EC7t\n42 7\n1.5\n";

            Files.write(path,
                    content.getBytes(StandardCharsets.UTF_8));

            String expectedLine =
                    content.substring(0, content.indexOf('\n'));

            // 1. Use Path + Charset.
            try (Scanner scanner =
                         new Scanner(path, StandardCharsets.UTF_8)) {
                scanner.useLocale(Locale.US);

                String first = scanner.nextLine();
                int a = scanner.nextInt();
                int b = scanner.nextInt();
                boolean emptyRemainder = scanner.nextLine().isEmpty();
                double ratio = scanner.nextDouble();

                System.out.println("pathTextOK="
                        + first.equals(expectedLine));
                System.out.println("utf16Units=" + first.length());
                System.out.println("utf8Bytes="
                        + first.getBytes(StandardCharsets.UTF_8).length);
                System.out.println("pathNumbers=" + a + "," + b);
                System.out.println(
                        "lineRemainderEmpty=" + emptyRemainder);
                System.out.println("pathRatio=" + ratio);
            }

            // 2. Use File + Charset on the exact same file.
            try (Scanner scanner =
                         new Scanner(path.toFile(), StandardCharsets.UTF_8)) {
                System.out.println("fileTextOK="
                        + scanner.nextLine().equals(expectedLine));
                System.out.println(
                        "fileNextLine=" + scanner.nextLine());
            }

            // 3. Decode UTF-8 using a mismatched charset.
            try (Scanner scanner = new Scanner(
                    path, StandardCharsets.ISO_8859_1)) {
                System.out.println("wrongCharsetMatches="
                        + scanner.nextLine().equals(expectedLine));
            }

            // 4. Scanner(String) does NOT read file contents.
            try (Scanner scanner = new Scanner(path.toString())) {
                System.out.println("stringSourceIsPathText="
                        + scanner.nextLine().equals(path.toString()));
            }

            // 5. A null Charset is an invalid argument.
            try (Scanner ignored = new Scanner(path, (Charset) null)) {
                System.out.println("nullCharset=unexpected");
            } catch (NullPointerException ex) {
                System.out.println("nullCharset=NPE");
            }

        } finally {
            Files.deleteIfExists(path);
        }
    }
}
~~~

Compile and run:

~~~bash
javac CharsetScannerDemo.java
java CharsetScannerDemo
~~~

The program uses APIs compilable with **JDK 10 or later**; running on **JDK 17+** is recommended when learning modern Java.

**`stdout` verified on JDK 24:**

~~~text
pathTextOK=true
utf16Units=9
utf8Bytes=12
pathNumbers=42,7
lineRemainderEmpty=true
pathRatio=1.5
fileTextOK=true
fileNextLine=42 7
wrongCharsetMatches=false
stringSourceIsPathText=true
nullCharset=NPE
~~~

### Explanation of Each Result Group

1. `pathTextOK=true`: the file was saved in UTF-8 and read accurately using the same charset.
2. `utf16Units=9`, `utf8Bytes=12`: the line `"Café Việt"` has **9 UTF-16 units** but **12 UTF-8 bytes**. Scanner decodes bytes before parsing; the two numbers measure two different aspects.
3. `pathNumbers=42,7`: `nextInt` reads two numeric tokens from the second line.
4. `lineRemainderEmpty=true`: after two `nextInt` calls, the first `nextLine` consumes the remainder of the numeric line (empty).
5. `pathRatio=1.5`: the decimal number is read under `Locale.US`, independent of the host machine's locale.
6. `fileTextOK=true` and `fileNextLine=42 7`: the `File` overload reads the exact same UTF-8 content.
7. `wrongCharsetMatches=false`: reading UTF-8 bytes as `ISO_8859_1` produces different text. This demonstrates *mojibake*, not that Scanner ignored Charset.
8. `stringSourceIsPathText=true`: the `Scanner(String)` overload scans the path string itself, **without opening the file**.
9. `nullCharset=NPE`: the `Charset` passed to the `Path` constructor cannot be null.

**The temporary file name is not printed** because the path is environment-randomized; the program only prints deterministic conditions and figures. `Files.deleteIfExists(path)` sits in `finally` to clean up the file after all Scanners are closed.

## 9. Resource Management and `try-with-resources`

`Scanner` implements `Closeable`/`AutoCloseable`. When Scanner's source is also closeable, `Scanner.close()` closes it per contract. For file-reading Scanners, you should:

~~~java
try (Scanner scanner = new Scanner(
        Paths.get("data.txt"), StandardCharsets.UTF_8)) {
    while (scanner.hasNextLine()) {
        String line = scanner.nextLine();
        // Process line.
    }
}
~~~

In real programs, place this block inside a method declaring or handling `IOException`, and `data.txt` must exist. The try-with-resources block closes Scanner even if an exception occurs inside the block.

**Do not forget to close a Scanner** created from a file, because it owns the underlying resource. Conversely, a `Scanner` created from `System.in` may also close standard input when the Scanner closes; that is a different lifecycle scenario, not a reason to omit try-with-resources when Scanner opens a file itself.

Once `Scanner` is closed, scanning calls such as `nextLine()` or `hasNext()` throw `IllegalStateException`. Do not reuse a closed Scanner.

### When You Need to Reopen and Read from the Beginning

A Scanner is not a "window" that automatically rewinds to the start. Once you finish iterating through a file and want to read from the beginning again, normally create a **new** Scanner:

~~~java
Path path = Paths.get("data.txt");

try (Scanner first = new Scanner(path, StandardCharsets.UTF_8)) {
    while (first.hasNextLine()) {
        first.nextLine();
    }
}

try (Scanner second = new Scanner(path, StandardCharsets.UTF_8)) {
    // Read from the beginning again.
}
~~~

Keep in mind that file contents may have changed between the two opens. If a fixed snapshot of contents is required, design your processing flow and storage according to that contract.

## 10. Exceptions and Failures When Opening/Reading Files

### `IOException` When Opening the Source

Both Java 10 overloads of interest declare:

~~~java
new Scanner(File source, Charset charset) // throws IOException
new Scanner(Path source, Charset charset) // throws IOException
~~~

Examples include a missing file, inaccessible path, denied read permission, or file-opening I/O error. Do not assume a single fixed exception subclass across all platforms; applications can catch `IOException` for general handling and classify specific causes when needed.

~~~java
try (Scanner scanner =
             new Scanner(Paths.get("missing.txt"), StandardCharsets.UTF_8)) {
    while (scanner.hasNextLine()) {
        System.out.println(scanner.nextLine());
    }
} catch (IOException ex) {
    System.err.println("Cannot open file: " + ex.getMessage());
}
~~~

This example **depends on the real file**: if the file exists, there is no error. Do not use this example for tests expecting fixed `stdout`.

### `null` Arguments

Never pass `null` as `File`/`Path`/`Charset` to these constructors. Invalid `null` arguments can cause `NullPointerException` right when constructing the Scanner.

~~~java
// Intentional error examples:
// new Scanner((Path) null, StandardCharsets.UTF_8);
// new Scanner(Paths.get("data.txt"), (Charset) null);
~~~

A cast is needed in null examples that could cause overload ambiguity, so the compiler knows exactly which constructor is called.

### I/O Errors Occurring While Scanning

An easily overlooked detail of `Scanner`: when the underlying `Readable` raises an `IOException` during reading, Scanner generally treats it as reaching the end of data. **The most recent I/O exception can be queried via `scanner.ioException()`**; if none occurred, the method returns `null`.

~~~java
// scanner is assumed to be an already created and open Scanner.
while (scanner.hasNextLine()) {
    process(scanner.nextLine());
}

IOException ioError = scanner.ioException();
if (ioError != null) {
    throw ioError;
}
~~~

This is an **illustrative snippet inside a method**, where `process(String)` is an application-defined function. The key point: **do not infer solely from `hasNextLine() == false` that all bytes were read successfully** when you need to distinguish normal EOF from I/O failures.

`ioException()` reports the latest error from the `Readable` source while Scanner operates; it does not replace handling `IOException` when **opening the file**.

### Token-Parsing Errors

These errors are **distinct** from charset and file-opening errors:

- `InputMismatchException`: a token is present but does not match the requested type format, e.g., `nextInt()` encountering `"abc"`.
- `NoSuchElementException`: attempting to read a token/line when Scanner has none left to provide.
- `IllegalStateException`: scanning after Scanner has been closed.

Use `hasNextInt()`/`hasNextDouble()`, validate per line, or catch exceptions deliberately depending on the input data. Remember too that `hasNextInt()` also uses the Scanner's locale/radix, rather than guessing the file author's intent automatically.

## 11. Handling BOM, Wrong Encoding, and Invalid Data

If a UTF-8 file has a **BOM** (byte-order mark), the `U+FEFF` character can appear at the start of data after decoding, depending on the API/read path. It can affect the first token or a `nextInt` call if you assume the file begins immediately with digits. Thus, do not assume "reading UTF-8 properly" makes all special prefixes vanish.

When the source data contract includes a BOM, define a BOM-stripping policy at the text-reading layer. The following example only illustrates removing a BOM if the **input string** actually starts with `U+FEFF`:

~~~java
String line = scanner.nextLine();
if (!line.isEmpty() && line.charAt(0) == '\uFEFF') {
    line = line.substring(1);
}
~~~

**Do not blindly strip `U+FEFF` everywhere in text**; this illustrates handling a leading BOM marker, not a general Unicode transformation.

If the wrong charset is used, text may be decoded incorrectly or produce replacement characters. Depending on the decoding pipeline, invalid byte data may be handled by reporting or replacement mechanisms. **Do not rely on `Scanner` as a strict byte/charset validator**. When detecting encoding errors is mandatory, use a `CharsetDecoder` with `CodingErrorAction.REPORT` inside a controlled decoding pipeline.

~~~java
var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(
                java.nio.charset.CodingErrorAction.REPORT)
        .onUnmappableCharacter(
                java.nio.charset.CodingErrorAction.REPORT);
~~~

This is an **illustrative decoder-configuration snippet**, not a complete file-reading program; it must be passed into the corresponding decoding pipeline.

Remember that both `Scanner(File, Charset)` and `Scanner(Path, Charset)` overloads decode bytes according to the specified charset, yet you must still handle input data that violates the file's actual specification.

## 12. When to Use `Scanner` and When to Choose Another API?

`Scanner` makes sense when you need to:

- Read a text file into **tokens**.
- Convert tokens directly to `int`, `long`, `double`, `boolean` with appropriate `Locale`/radix.
- Process line by line via `hasNextLine()/nextLine()` for moderate data sizes.
- Open files with `File` or `Path` and an **explicit charset**.

If the application only needs to read line by line without parsing numbers/tokens, `BufferedReader` is usually simpler:

~~~java
try (var reader = java.nio.file.Files.newBufferedReader(
        java.nio.file.Paths.get("data.txt"),
        StandardCharsets.UTF_8)) {

    String line;
    while ((line = reader.readLine()) != null) {
        System.out.println(line);
    }
}
~~~

This snippet must be placed in a method that handles or declares `IOException`, and the file must exist. In large applications, choose APIs by usage requirements, especially for high-volume data streams: Scanner can be slower than dedicated linear readers due to regex/format token parsing.

If a file has JSON, XML, or full CSV structure, using Scanner with a simple delimiter easily leads to mishandling quoting/escaping rules. Use a parser suited to the format instead of trying to "fix" it by changing the Charset.

### When Is Charset Irrelevant?

~~~java
new Scanner("42 7")
~~~

This is `Scanner(String)`, where input is already **characters in memory**, with no byte-decoding step from a file. Therefore, you cannot "fix a filename issue" by merely changing the charset when you are actually calling the wrong constructor `Scanner(String)`.

## 13. Common Mistakes and Fixes

| Mistake / Misconception | Reality | Fix |
| --- | --- | --- |
| `new Scanner("notes.txt")` opens a file | No: scans the literal `"notes.txt"` | Use `new Scanner(Paths.get("notes.txt"), UTF_8)` or `new Scanner(new File(...), UTF_8)` |
| `File` already contains the contents | `File` represents a path | Pass `File` to an actual open/read API |
| Only `Scanner(File)` can read files | `Scanner(Path, Charset)` also supports it directly | Prefer whichever path type you already have |
| `(File, Charset)` constructor only throws `FileNotFoundException` | Signature declares `IOException` | Handle or declare `IOException` |
| UTF-8 is a delimiter | Charset only decodes bytes | Call `useDelimiter` when needed |
| UTF-8 itself decides the decimal mark | Numbers depend on Scanner's locale/radix | Call the appropriate `useLocale(...)` |
| `nextLine` after `nextInt` is "broken" | Token scanning can leave trailing end-of-line | Explicitly consume the remainder of the line |
| Using `new Scanner(path.toString())` to read a file | That calls `Scanner(String)` | Pass `Path` directly |
| Wrong charset, trying to fix via `nextLine` | Characters were already decoded wrongly | Identify the file's true charset |
| Not closing a file-reading Scanner | Can leak handles/resources | Use try-with-resources |
| Read loop ending means no I/O error | Scanner can treat underlying IOException as EOF | Check `scanner.ioException()` when needed |
| Using `Scanner` to parse complex CSV/JSON | Simple delimiters don't understand quoting/nesting | Use a dedicated format parser |

## 14. Self-Check Questions

### Question 1 — Which constructor reads a file as UTF-8?

~~~java
Path p = Paths.get("notes.txt");
Scanner a = new Scanner(p.toString());
Scanner b = new Scanner(p, StandardCharsets.UTF_8);
~~~

**Answer:** `b` opens the file via `Path` with UTF-8; `a` only scans the path-name string. To run, the file must exist, code must handle `IOException`, and `Scanner` must be closed with try-with-resources or `close()`.

### Question 2 — Do `File` and `Path` decode Unicode differently?

**Answer:** Not inherently. Given the same file and the same `Charset`, both constructors yield character data with the same meaning. Reading numbers/lines still depends on delimiter/locale, not the path object's type.

### Question 3 — What do UTF-8 and `Locale.US` control?

**Answer:** `StandardCharsets.UTF_8` decodes bytes into characters; `Locale.US` governs how numbers like `1.5` are recognized when `nextDouble` is called. The two mechanisms solve two independent problems.

### Question 4 — A file has the line `42 7` followed by a newline; what do two `nextInt` calls and one `nextLine` call return?

**Answer:** The two `nextInt` calls return `42` and `7`. The first `nextLine` typically returns an empty string because it consumes the remainder of the current line after token `7`.

### Question 5 — Will a UTF-8 file read as ISO-8859-1 reliably read Vietnamese accents?

**Answer:** No. For characters outside ASCII, decoding UTF-8 as Latin-1 generally produces a different string. The `"Café Việt"` test yields `wrongCharsetMatches=false`.

### Question 6 — Why use `try-with-resources`?

**Answer:** A file-reading Scanner manages an I/O source that must be closed. `try-with-resources` ensures it closes even when an exception occurs during data parsing.

### Question 7 — If `hasNextLine()` returns false, was the file always read successfully?

**Answer:** Not necessarily. If the `Readable` source hits an I/O error during scanning, Scanner may treat that as the end; `scanner.ioException()` lets you check the most recent I/O exception. Initial file opening can still throw `IOException` separately.

## 15. Summary and Official Sources

- **`Scanner(File, Charset)` and `Scanner(Path, Charset)` were both added in Java 10**, and still apply today.
- Both read **bytes from a file** and decode using an **explicit Charset**, such as `StandardCharsets.UTF_8`.
- **`File`/`Path` describe a file location**, not its content; `Scanner(String)` scans the String's contents and **does not open a file**.
- **Charset does not replace delimiters or locale**. Use `useDelimiter`/`useLocale` when data requires them.
- **Both Charset overloads declare `throws IOException` on open**; use try-with-resources and, if checking read errors is needed, `ioException()`.
- UTF-8 data must be read with the matching charset; wrong charset can cause *mojibake*. When strict validation of invalid bytes is needed, build a decoding pipeline with `CharsetDecoder`.
- **Prefer `Path` with modern NIO** if you already have a `Path`; use `File` when APIs already use `File`; both remain appropriate choices.

### Official Documentation

- [Java SE 26 — `Scanner` constructors and `ioException()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Scanner.html): both `File/Path, Charset` constructors; `Since: 10`, `IOException`, and scanning methods.
- [Java SE 26 — `StandardCharsets`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/StandardCharsets.html): standard encoding constants.
- [Java SE 26 — `CharsetDecoder` and `CodingErrorAction`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CharsetDecoder.html): policies when decoding invalid bytes.
- [OpenJDK JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset change in Java 18; why charsets should still be specified explicitly per the data source contract.
