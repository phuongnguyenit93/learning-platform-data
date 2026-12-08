# Encoding Conversion and Handling Vietnamese Text in Apache Ant

When a buildfile copies or filters text content, Apache Ant must read bytes from source files as characters, process the content, and write characters out to destination files. If the input or output charset does not match how a file is actually encoded, accented Vietnamese characters can turn into unreadable strings like `Tiáº¿ng Viá»‡t` or question marks `????`.

To handle Vietnamese text reliably, distinguish three things: **encoding** determines how bytes represent characters; **filtering** replaces tokens or transforms content; **normalization** standardizes how Unicode sequences are represented. These three are related but do not replace one another. For new projects, standardize on UTF-8 across the buildfile, text resources, and outputs, and declare encodings explicitly on read/write steps that process content.

## 1. Charsets, Unicode, and UTF-8

Unicode assigns code points to characters. For example, the letter `ế` has Unicode code point U+1EBF. An encoding is the rule that maps character code points to bytes for storage or transmission. UTF-8 is a widely used Unicode encoding capable of representing Vietnamese and other languages completely.

A text file does not carry reliable encoding metadata merely because its filename ends in `.txt`, `.xml`, or `.properties`. The actual encoding must be agreed upon between the writer and the reader. XML may include an encoding declaration in its header, yet that declaration must also match the file's actual bytes.

For example, the same Vietnamese string:

```text
Xin chào, tôi đang học Apache Ant.
```

can be saved in UTF-8 or in an older charset such as `windows-1258`. If UTF-8 bytes are mistakenly read as `windows-1252`, accented characters turn into mojibake. If data cannot be represented in the output charset, characters may be replaced with question marks or replacement characters.

| Concept | Meaning |
|---|---|
| Unicode | Character encoding standard, e.g., U+1EBF for `ế` |
| UTF-8 | Encoding that represents Unicode code points as bytes |
| `windows-1258` | An older Windows charset sometimes found in legacy Vietnamese data |
| Mojibake | Text decoded with the wrong charset, e.g., `Tiáº¿ng Viá»‡t` |
| Unicode normalization | Standardizing equivalent character sequences into a uniform representation |

UTF-8 should be the default choice for new resources. For legacy data, identify the true source encoding before converting; changing an encoding label without converting bytes does not fix the content.

## 2. Encoding in the `copy` Task When Filtering

The `copy` task supports two important attributes when processing text content:

- `encoding`: charset used to read the source file during filtering.
- `outputencoding`: charset used to write the destination file after filtering. If omitted, Ant uses the value of `encoding` as the default for output.

For example, a source file `src/messages.properties` containing tokens:

```properties
app.title=@app.title@
app.greeting=@app.greeting@
```

A buildfile replacing tokens with Vietnamese values while preserving UTF-8 on both sides:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="encoding-demo" default="filter-messages">

    <property name="app.title" value="Quản lý kho hàng"/>
    <property name="app.greeting" value="Xin chào, chúc bạn học tốt!"/>

    <target name="filter-messages">
        <mkdir dir="build/config"/>
        <copy file="src/messages.properties"
              tofile="build/config/messages.properties"
              encoding="UTF-8"
              outputencoding="UTF-8">
            <filterset>
                <filter token="app.title" value="${app.title}"/>
                <filter token="app.greeting" value="${app.greeting}"/>
            </filterset>
        </copy>
    </target>

</project>
```

Resulting destination file:

```properties
app.title=Quản lý kho hàng
app.greeting=Xin chào, chúc bạn học tốt!
```

Ant reads the source file using UTF-8, replaces the tokens in the text content, and writes the destination file using UTF-8. The buildfile `build.xml` must also be saved in UTF-8 so that values such as `Quản lý kho hàng` and `Xin chào` are read properly by the XML parser.

`encoding` and `outputencoding` apply to text processing and filtering streams. When simply copying binary files or copying bytes verbatim without filters, do not treat these two attributes as a general-purpose transcoder. JARs, images, PDFs, and binary files must be copied byte-for-byte without passing through text filters.

## 3. Converting from Legacy Encodings to UTF-8

Some long-lived projects may store Vietnamese text in a Windows charset such as `windows-1258`. If the source file genuinely uses that charset and the copy step performs filtering, separate source and output charsets can be specified:

```xml
<copy file="legacy/messages.txt"
      tofile="build/messages.txt"
      encoding="windows-1258"
      outputencoding="UTF-8">
    <filterset>
        <filter token="build.version" value="${build.version}"/>
    </filterset>
</copy>
```

In this example, Ant decodes the source bytes using `windows-1258`, performs token substitution, and then writes characters in UTF-8. Use only a charset name that matches the actual data and is supported by the JVM running Ant. Never declare `encoding="UTF-8"` for a file actually stored in `windows-1258`, because the reader will decode bytes incorrectly from the very start.

If the goal is solely encoding conversion without token replacement, use a dedicated text conversion step—such as the `concat` task in text mode with `encoding` and `outputencoding`, or an appropriate transcoding tool. Do not assume `copy` transcodes bytes merely because both encoding attributes were set when no filtering is active.

Example using `concat` to convert a text file from `windows-1258` to UTF-8:

```xml
<target name="convert-legacy-text">
    <mkdir dir="build/utf8"/>
    <concat destfile="build/utf8/messages.txt"
            encoding="windows-1258"
            outputencoding="UTF-8">
        <filelist dir="legacy" files="messages.txt"/>
    </concat>
</target>
```

`concat` is a task that concatenates text resources. With a single input file, it can be used to read with the source charset and write with the target charset. Check your Ant version and task documentation if the buildfile must run across multiple environments.

### Do Not Guess Encoding from Display Appearance

When seeing `Tiáº¿ng Viá»‡t`, do not randomly cycle through encodings repeatedly. Trace the tool that created the file, editor settings, or legacy system to identify the original charset. A string that has been misdecoded and re-saved multiple times may already have lost information; changing encoding again cannot automatically restore the original bytes.

Charsets such as TCVN3 or VNI may appear in legacy data, but their names and converters differ across tools. Only use charsets actually supported by the JVM or install a dedicated converter intentionally. Never blindly substitute `TCVN3` for `windows-1258` just because both files contain Vietnamese text.

## 4. Encoding of Buildfiles and XML Files

An Ant buildfile is itself XML. If it contains Vietnamese text directly in attributes or element content, declare the encoding at the top of the file and save the bytes in that exact encoding:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="vietnamese-build" default="show-message">
    <property name="message" value="Xin chào, các bạn!"/>

    <target name="show-message">
        <echo message="${message}"/>
    </target>
</project>
```

Do not declare `encoding="UTF-8"` in XML if the file is actually saved in another charset. XML parsers rely on the BOM, XML rules, and the encoding declaration to determine how to decode bytes; mismatched metadata can cause parser errors or garbled characters.

### Copied and Filtered XML Files

Suppose a source XML file has the declaration:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<message>Xin chào</message>
```

If the output is also UTF-8, keep the declaration as above. If converting the file to a different encoding, the XML declaration at the top of the file must reflect the output encoding. If only `outputencoding` is changed while leaving the old XML declaration intact, a downstream XML parser may decode the file incorrectly.

For HTML, the meta charset tag must also match the output file's bytes, for example:

```html
<meta charset="UTF-8">
```

For JSON, follow the encoding required by the consuming system; UTF-8 is the standard choice and should be applied consistently across the project.

## 5. Reading Text Files and Properties with Explicit Encoding

When Ant loads file contents into a property, specify the encoding if the task supports it. For example, using `loadfile` to read a UTF-8 text file:

```xml
<target name="show-notice">
    <loadfile property="release.notice"
              srcFile="src/notice.txt"
              encoding="UTF-8"/>
    <echo message="${release.notice}"/>
</target>
```

`loadfile` reads the file content into a property. If the file contains Vietnamese text without an explicit encoding, the result may depend on the default charset of the JVM or host running Ant. Avoid using properties to hold binary files or very large contents.

For `.properties` configuration files, consider both the encoding Ant uses to read them and how the Java application reads them. For example:

```xml
<target name="load-build-properties">
    <loadproperties srcFile="config/build.properties"
                    encoding="UTF-8"/>
</target>
```

`loadproperties` loads key/value pairs into Ant properties. On the application side, `java.util.Properties.load(InputStream)` traditionally reads data in ISO-8859-1 and uses `\\uXXXX` escapes for characters outside that range; `Properties.load(Reader)` reads using the charset chosen by the Reader. Some frameworks or configuration APIs have their own UTF-8 conventions. Therefore, the file generated by Ant must match how the runtime actually reads it, not just how an editor displays it.

Example of a Unicode value represented with escapes in a traditional properties file:

```properties
app.greeting=Ch\u00E0o m\u1EEBng b\u1EA1n
```

When read via `Properties.load(InputStream)`, those escapes are converted into the Unicode string. If the application reads the file via a UTF-8 Reader, Vietnamese characters can be stored directly in UTF-8, provided the producer and consumer agree on the convention.

## 6. Encoding When Compiling Java Source

Java source encoding is separate from the encoding of copied resource files. The `javac` task provides the `encoding` attribute to specify the charset of `.java` files:

```xml
<target name="compile">
    <mkdir dir="build/classes"/>
    <javac srcdir="src/main/java"
           destdir="build/classes"
           encoding="UTF-8"
           includeantruntime="false"/>
</target>
```

If source code contains Vietnamese literals:

```java
public class Greeting {
    public static void main(String[] args) {
        System.out.println("Xin chào các bạn!");
    }
}
```

then the compiler must read `.java` files using the exact encoding in which they were saved. Declaring `encoding="UTF-8"` keeps builds consistent between developer machines and CI even when their default OS charsets differ.

The `encoding` attribute on `javac` controls how the compiler reads source files; it does not determine what encoding the application uses at runtime when reading configuration files or writing to the console.

## 7. Filtering with `filterset` and `filterchain`

Ant provides two common ways to transform content during copying:

- `filterset`: replaces tokens by token/value pairs. By default tokens are surrounded by `@`, such as `@app.name@`.
- `filterchain`: applies a chain of text filters, such as string replacement, line filtering, or more complex token processing.

Example of `filterset`, suited when only a few known placeholders need replacement:

```xml
<copy file="src/config/app.yml"
      tofile="build/config/app.yml"
      encoding="UTF-8"
      outputencoding="UTF-8">
    <filterset begintoken="@{" endtoken="}">
        <filter token="application.name" value="dịch vụ quản lý kho"/>
        <filter token="application.owner" value="Nhóm Nền tảng"/>
    </filterset>
</copy>
```

The corresponding source uses tokens `@{application.name}` and `@{application.owner}`. Delimiters can be customized to avoid conflicts with placeholder syntax of other frameworks or template engines.

Example of `filterchain` using `replacetokens`:

```xml
<copy file="src/messages.txt"
      tofile="build/messages.txt"
      encoding="UTF-8"
      outputencoding="UTF-8">
    <filterchain>
        <replacetokens begintoken="@{" endtoken="}">
            <token key="user.name" value="Nguyễn An"/>
            <token key="message" value="Chào mừng bạn đến với hệ thống"/>
        </replacetokens>
    </filterchain>
</copy>
```

The corresponding source uses tokens `@{user.name}` and `@{message}`. Choose delimiters unlikely to appear in natural text to avoid unintended replacements. Do not run multiple filters that replace the same token simultaneously without clearly establishing the processing order.

## 8. Unicode Normalization and Vietnamese Diacritics

A Vietnamese character can have multiple equivalent Unicode representations. For example, an accented letter may be stored as a single precomposed code point or as a base letter combined with a separate combining mark. Two strings can look identical visually yet consist of different code point sequences.

This is not an encoding error; UTF-8 can encode both forms. However, string comparisons, token lookups, or filename handling may yield different results if two sides use different normalization forms.

- NFC is commonly used to combine sequences into precomposed characters where possible.
- NFD represents characters as base letters plus combining marks.
- Ant's `copy` and `filterset` do not automatically normalize Unicode across all content.

If a Vietnamese token is not replaced despite looking visually identical, inspect both the bytes/charset and the actual Unicode code point sequence. Normalize input data at creation time or with a dedicated Unicode processing tool before feeding it into the build. Do not try to fix normalization differences by changing `encoding`.

## 9. Distinguishing Encoding Errors from Terminal Display Issues

Not every case where Vietnamese looks wrong in logs means the output file is corrupted. The file bytes may be valid UTF-8 while the terminal is decoding output using another code page, or the terminal font lacks the corresponding glyphs.

| Symptom | Likely Cause | How to Check |
|---|---|---|
| Opening the file in an editor also shows `Tiáº¿ng Viá»‡t` | UTF-8 bytes were read with a different charset | Reopen the file explicitly selecting UTF-8 and inspect the true encoding |
| File looks right in editor but Ant log is garbled | JVM output encoding or terminal encoding mismatch | Check terminal/JVM configuration; do not alter source files just to make logs look right |
| Some characters turn into `?` after filtering | Output charset cannot represent the characters or decoding already failed | Choose an `outputencoding` that supports Unicode, preferably UTF-8 |
| Token containing Vietnamese is not replaced | Source token and filter token differ in text or Unicode normalization | Compare exact token text, diacritics, whitespace, and code points |
| XML parser reports invalid encoding | XML declaration/BOM mismatches the file bytes | Inspect leading bytes of the file and its encoding declaration |

When diagnosing, view the output file in an editor that lets you choose the encoding, check XML/HTML declarations, and test reading the file with the exact API used by the application. Do not rely on a terminal screenshot as sole proof of a file's encoding.

## 10. Common Errors and Prevention

| Error | Cause | Resolution |
|---|---|---|
| Vietnamese becomes mojibake after copy | `encoding` mismatches the source file's charset | Identify the source charset and declare it accurately |
| Characters turn into question marks | Output charset cannot represent the characters or data was lost earlier | Write as UTF-8 and verify data before filtering |
| Works locally but fails on CI | Different default JVM/OS charsets | Explicitly declare `encoding`, `outputencoding`, and `javac` `encoding` |
| Destination XML cannot be parsed | XML declaration mismatches output bytes | Update the XML declaration in sync with `outputencoding` |
| `.properties` displays wrong text in the app | Ant and runtime follow different charset conventions | Check the properties reading API and choose UTF-8 or Unicode escapes per runtime contract |
| Token is not replaced | Delimiter or token content mismatch | Check `begintoken`, `endtoken`, Vietnamese diacritics, and whitespace |
| Image/JAR file is corrupted | Filtering applied to binary data | Copy bytes verbatim; never attach filterset/filterchain to binary files |
| Identical-looking content fails comparison | Two strings use different Unicode normalization forms | Normalize strings before comparison using an appropriate tool |

Practical principles:

- Save `build.xml`, text source files, and new config files in UTF-8.
- Declare encoding on every task that reads/writes text rather than relying on the machine's default charset.
- For legacy data, determine the source encoding before converting to UTF-8.
- Keep XML declarations and HTML meta charset tags synchronized with output encoding.
- Verify how the runtime reads `.properties`; do not assume all Java APIs read UTF-8 by the same rules.
- Separate text processing from binary file copying.
- If file content is right but logs look wrong, inspect terminal/JVM settings before modifying files.

## 11. Complete Buildfile Example

The following example reads a UTF-8 template file, replaces placeholders with Vietnamese values, and writes UTF-8 output. The file `src/main/resources/banner.txt` contains:

```text
Ứng dụng: @{app.name}
Thông điệp: @{welcome.message}
```

Buildfile `build.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="vietnamese-filtering" default="prepare-text" basedir=".">

    <property name="source.encoding" value="UTF-8"/>
    <property name="target.encoding" value="UTF-8"/>
    <property name="app.name" value="Java Learning"/>
    <property name="welcome.message"
              value="Xin chào, chúc bạn học Apache Ant thật tốt!"/>

    <target name="clean">
        <delete dir="build"/>
    </target>

    <target name="prepare-text">
        <mkdir dir="build/resources"/>
        <copy file="src/main/resources/banner.txt"
              tofile="build/resources/banner.txt"
              encoding="${source.encoding}"
              outputencoding="${target.encoding}">
            <filterset begintoken="@{" endtoken="}">
                <filter token="app.name" value="${app.name}"/>
                <filter token="welcome.message"
                        value="${welcome.message}"/>
            </filterset>
        </copy>
    </target>

</project>
```

Running `ant prepare-text` creates `build/resources/banner.txt` with the substituted values. Because both the source template and the buildfile are UTF-8, Ant reads Vietnamese text properly; `outputencoding` ensures the destination file is written in UTF-8.

## 12. Self-Check Exercises

**Exercise 1.** In a `copy` task with filtering, how do `encoding` and `outputencoding` differ?

**Answer:** `encoding` specifies the charset used to read the source file; `outputencoding` specifies the charset used to write the destination file after processing. If `outputencoding` is omitted, Ant defaults to the value of `encoding`.

**Exercise 2.** A source file is actually UTF-8, but the buildfile sets `encoding="windows-1258"`. What can happen?

**Answer:** Ant decodes bytes using the wrong charset, distorting Vietnamese characters before filtering even runs. You must declare the charset matching the source bytes.

**Exercise 3.** Can `copy encoding="UTF-8" outputencoding="UTF-8"` be used to convert all files in a directory, including JARs and images?

**Answer:** No. These two attributes are meant for text processing/filtering streams. Binary files must be copied byte-for-byte without passing through filters.

**Exercise 4.** A destination XML file is written in UTF-8, yet declares `encoding="windows-1258"`. What is the problem?

**Answer:** XML parsers may decode bytes according to the wrong declaration. The XML declaration must reflect the true encoding of the destination file.

**Exercise 5.** A file displays properly in an editor, but Ant's log displays Vietnamese text incorrectly. Should you convert the source file's encoding?

**Answer:** Not yet. Check the JVM and terminal encoding first; the file may be valid while the log is merely being decoded incorrectly on display.

## Conclusion

Handling Vietnamese text in Apache Ant requires consistent encoding from saving the buildfile, reading sources, and filtering to writing outputs. With `copy`, `encoding` specifies the input charset and `outputencoding` specifies the output charset during text processing. Tasks that read properties and `javac` also require encodings matching their data. When you clearly distinguish charsets, filtering, and Unicode normalization—and verify the conventions of the consuming application—builds produce consistent Vietnamese resources on both developer machines and CI.
