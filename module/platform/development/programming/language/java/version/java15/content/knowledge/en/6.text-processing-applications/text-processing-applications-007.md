# Choosing Text Blocks or External Resources by Data Size (Java 15+)

## Objectives

Know how to decide when multi-line text belongs **inline in Java code as a text block**, when to extract it into a **resource file**, and when to **stream it** instead of loading the entire text into memory. The decision depends on **actual size, stability, editing needs, deployment model, and how the data is used**; there is no universal line-count threshold mandated for every project.

Text blocks have been a standard syntax since **Java 15** and continue working in **Java 17 and later**. Current APIs used in this lesson include **Class.getResourceAsStream**, **InputStream.readAllBytes**, **Files.readString**, **BufferedReader**, and **StandardCharsets.UTF_8**.

## 1. Three Primary Options

### A. Text Block: Small, Fixed Content Closely Tied to Logic

~~~java
private static final String MESSAGE = """
        Gửi người dùng:
        Yêu cầu đã được tiếp nhận.
        Vui lòng kiểm tra email.
        """;
~~~

A text block fits when the text is short, **rarely changes**, is easy to understand right next to the code that uses it, and benefits from being reviewed alongside the source code. A text block produces a **String** value; it is a source-code literal, not a separate file or special streaming mechanism.

Text blocks are especially useful for short fixed SQL queries, small JSON samples used in tests, illustrative HTML, brief multi-line instructions, or notices with few variations. For a **simple single line**, an ordinary string literal is usually easier to read.

Pros: the code is self-contained, requiring no path or file I/O; usages are easy to locate. In exchange, changing the content requires **editing code, recompiling, and redeploying**. Multi-page inline content makes Java classes hard to read, obscures diffs, and mixes data concerns with program logic.

Note: Java strips common incidental indentation and normalizes line terminators in text blocks at compile time. Inspect the actual resulting string if bytes, whitespace, or line endings are significant to the format.

### B. Dedicated Text Resource: Medium or Large Content, Easier to Manage in a Separate File

Example project layout:

~~~text
project/
  ContentChoiceDemo.java
  templates/
    message.txt
~~~

The **templates/message.txt** file is kept separate from Java source code. In JAR-packaged applications, the usual place for resources is **src/main/resources/** in Maven or Gradle projects; the build tool places them on the application's classpath.

Read a resource packaged on the **classpath** with:

~~~java
try (InputStream input =
         ContentChoiceDemo.class.getResourceAsStream("/templates/message.txt")) {
    if (input == null) {
        throw new IOException("Không tìm thấy tài nguyên");
    }
    String text = new String(input.readAllBytes(), StandardCharsets.UTF_8);
}
~~~

*This is an illustrative snippet inside a method that declares or handles IOException; a complete program appears in Section 5.* The leading **/** in the path means starting from the **classpath root**, unlike a relative filesystem path.

Pros: content can be long without making Java classes hard to maintain; files can be viewed in their native format (.txt, .html, .sql, .json), checked with format-specific tools, and referenced by multiple features.

**Important distinction:** a resource **packaged inside a JAR** lies outside `.java` files, yet it is **not freely editable while the application is running**. Updating it in a packaged application still typically requires rebuilding and redeploying. If operations require changing content independently, use an **external configuration/content file outside the deployment artifact**, a database, or an appropriate content management system.

### C. Streaming Processing: When Content Is Too Large to Load Whole

If a file is megabytes to gigabytes in size, or its size is unpredictable, calling **readAllBytes()**, **Files.readString()**, or concatenating all lines into one String can consume excessive memory. For sequential data, read and process incrementally using **BufferedReader** or a byte stream.

~~~java
try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(input, StandardCharsets.UTF_8))) {
    String line;
    while ((line = reader.readLine()) != null) {
        // Process each line without accumulating the entire file into one String.
    }
}
~~~

This is an illustrative snippet assuming an existing **input** variable of type InputStream; the runnable example in Section 5 provides a similar complete method.

Line-by-line reading typically uses less memory when each line is processed and discarded. However, **readLine() strips line terminators** and still must hold **one full line** in memory. For huge single lines or when exact bytes must be preserved, read in **bounded-size byte chunks** and process with an appropriate API.

## 2. How Does Data Size Affect the Decision?

There is no rigid rule like "over N lines must use a file." The following figures are only **starting points for consideration**, not syntax limits:

| Content Type | Usually Reasonable Choice | Reason |
| --- | --- | --- |
| A few lines to a few dozen lines; stable, directly tied to one method | **Text block** | Logic and content can be read in the same place. |
| Multiple paragraphs, multiple pages, or potentially hundreds of lines | **Resource file** | Easier to edit and lint formatting; avoids bloating Java classes. |
| Many email/HTML/SQL templates or translations managed as a content group | **Resources or dedicated template/i18n solution** | Separates content responsibility from logic; changes stay controlled. |
| Large files, logs, multi-MB to GB data, or unbounded size | **Sequential/streaming reads** | Avoids allocating a single String or byte[] holding all data. |
| Content that must change at runtime without recompiling | **External file outside package, DB, or content service** | Classpath resources inside a JAR generally cannot be modified independently at runtime. |

A 20-line text block containing very long lines of Unicode characters can weigh much more than 200 short lines. Therefore, **line count is only a readability signal**, never a substitute for checking actual byte size and usage patterns.

### Compile-Time Technical Limit of String Literals

String literals, including text blocks, are stored in class files. In the JVM class file format, a **CONSTANT_Utf8_info** entry has a **u2 length field**; each entry stores at most **65,535 bytes in modified UTF-8**. An overly long text block can trigger a compile error such as *constant string too long*.

**65,535 bytes does not equal 65,535 Java characters**: accented letters, Unicode characters, and modified UTF-8 encoding may require multiple bytes per character. Do not design text blocks near this limit; for long documents or generated content, extracting to a separate resource is more sensible. Working around the limit by splitting or concatenating multiple literals does not solve maintainability or runtime memory issues when using the full content.

Conversely, moving content to a file **does not automatically guarantee low RAM usage**: if you still read the entire file with **readAllBytes()** into a String, the application still holds all content in memory. **Storage location** (inline vs. file) and **runtime reading strategy** (whole vs. streaming) are two independent decisions.

## 3. Distinguishing Classpath Resources from External Deployment Files

**Classpath resources** suit content tied to a specific software release: default templates, help documentation, test fixtures, or environment-invariant defaults. Use **Class.getResourceAsStream("/path/to/file")** so it works even when packaged inside a JAR. Do not assume a resource URL can always be converted to a filesystem **Path**: a resource inside a JAR is not a regular standalone file.

**External files outside the deployment package** suit content that operations teams need to edit without rebuilding the JAR. Read from a configured filesystem path, as in the snippet below inside a method handling IOException:

~~~java
Path path = Path.of("config", "notice.txt");
String notice = Files.readString(path, StandardCharsets.UTF_8);
~~~

The relative path here is resolved from the **working directory when running the program**, not from the Java class's package. In real applications, configure paths explicitly, check permissions, and report missing-file errors. If files can be very large, replace **Files.readString(...)** with a streaming reader.

Do not confuse the two mechanisms: **getResourceAsStream** searches the **classpath**, whereas **Files.readString** opens a **file on the filesystem**.

## 4. Quick Selection Checklist

1. **Is the content still clear when placed inside Java?** If it is just a few lines and a fixed part of an algorithm, a text block usually fits. If you have to scroll past pages of text to find logic, consider a separate file.
2. **Who edits the content and when?** If technical writers, administrators, or translators need to edit independently, choose external resources and an appropriate deployment workflow.
3. **Must the data be packaged with the software version?** If yes, use a classpath resource. If it must change without rebuilding, use a source outside the JAR.
4. **What is the maximum runtime size?** If the data volume is large or unbounded, design for streaming reads, enforce length limits, and avoid accumulating everything into one String.
5. **Does the format require preserving exact bytes, line endings, or whitespace?** Text blocks normalize indentation and newlines at compile time. Resource files preserve the packaged bytes, though reading and processing steps can still alter representation.
6. **Does the format need a parser or template engine?** JSON, HTML, SQL, YAML, and other languages still require proper processing tools. Text blocks only create a String; they do not validate syntax or safely substitute parameters.

## 5. Complete Java 17+ Program

The example below demonstrates **all three forms in one project layout**: a short notice placed in a text block; a dedicated resource read whole because it is tiny; and the same resource counted line-by-line via streaming to illustrate the processing path for large data.

Create the layout:

~~~text
demo/
  ContentChoiceDemo.java
  templates/
    message.txt
~~~

Contents of **templates/message.txt** (UTF-8 encoded, ending with a single newline):

~~~text
Dòng 1: Mẫu lưu ngoài Java.
Dòng 2: Dễ chỉnh sửa nội dung.
~~~

Contents of **ContentChoiceDemo.java**:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

public class ContentChoiceDemo {
    private static final String INLINE = """
            === DEMO ===
            Text block: thông báo ngắn.
            """;
    private static final String RESOURCE = "/templates/message.txt";

    private static InputStream openResource() throws IOException {
        InputStream input = ContentChoiceDemo.class.getResourceAsStream(RESOURCE);
        if (input == null) {
            throw new IOException("Không tìm thấy resource: " + RESOURCE);
        }
        return input;
    }

    private static String loadWholeText() throws IOException {
        try (InputStream input = openResource()) {
            return new String(input.readAllBytes(), StandardCharsets.UTF_8);
        }
    }

    private static long countLinesStreaming() throws IOException {
        try (BufferedReader reader = new BufferedReader(
                new InputStreamReader(openResource(), StandardCharsets.UTF_8))) {
            long count = 0;
            while (reader.readLine() != null) {
                count++;
            }
            return count;
        }
    }

    public static void main(String[] args) throws IOException {
        System.out.print(INLINE);
        System.out.println("Tài nguyên:");
        System.out.print(loadWholeText());
        System.out.println("Số dòng đọc tuần tự: " + countLinesStreaming());
    }
}
~~~

Open a terminal in the **demo/** directory and run on JDK 17 or newer:

~~~bash
javac --release 17 -encoding UTF-8 ContentChoiceDemo.java
java -cp . ContentChoiceDemo
~~~

**Exact stdout** when `message.txt` contains the two lines shown above:

~~~text
=== DEMO ===
Text block: thông báo ngắn.
Tài nguyên:
Dòng 1: Mẫu lưu ngoài Java.
Dòng 2: Dễ chỉnh sửa nội dung.
Số dòng đọc tuần tự: 2
~~~

**Explanation:**

- **INLINE** is a short, fixed text block located right where the code uses it.
- **RESOURCE** is a path starting from the classpath root. Because we run with **java -cp .**, the `demo/` directory is the classpath root, so `templates/message.txt` is found.
- **loadWholeText()** reads the whole file into `byte[]` and decodes as UTF-8. This suits small resources of controlled size.
- **countLinesStreaming()** uses `BufferedReader` without holding all lines at once; the count is 2. It opens a fresh stream because the previous stream was closed when `loadWholeText()` finished.
- **try-with-resources** closes streams/readers even if errors occur; **openResource()** throws an `IOException` with a specific message if the resource is missing.

This example was **compiled with `--release 17` and verified running on JDK 24**; the code uses no legacy APIs.

When moving to Maven/Gradle, place **message.txt** in **src/main/resources/templates/** so the build packages it onto the classpath. For an already-built JAR, editing the file in the source directory does not automatically change the running JAR.

## 6. When Files Are Truly Large: Decouple Processing from Storage

A resource or file read via a stream can be processed without building one massive String. In the Section 5 example, **countLinesStreaming()** holds only the buffer and the current line being processed. To process millions of lines, apply the same pattern: read, process, write output, and release data step by step.

However, when you must **display everything at once** or **run analytics requiring global state**, streaming alone does not eliminate the output algorithm's memory needs. In such cases, define bounds, pagination, batching, indexing, or disk-backed storage for intermediate results.

For non-text data (images, audio, compressed archives), store them as **binary resources** and use byte-oriented APIs or streams; never turn binary data into a text block.

## 7. Common Mistakes

1. **Picking based on a rigid line count.** Line count reflects neither byte size nor maintainability. Multi-page content that rarely changes may still belong in a separate file.
2. **Thinking a text block is a String "read from a file."** A text block is a literal compiled from source code; reading file contents requires I/O or resource APIs.
3. **Placing resources under `src/main/resources` yet running `java -cp .` from the wrong directory.** Ensure the resource is actually on the **effective runtime classpath**.
4. **Using a filesystem `Path` for resources inside a JAR.** Prefer **getResourceAsStream** for packaged resources.
5. **Assuming resources inside a JAR are hot-editable.** For independent updates, use an external runtime content source.
6. **Loading huge files into RAM with `readAllBytes`/`Files.readString`.** Choose streaming when you do not need the whole content at once; enforce size limits on untrusted inputs.
7. **Omitting the charset.** Specify **StandardCharsets.UTF_8** when decoding UTF-8 text; match the file's actual charset.
8. **Failing to close streams or ignoring missing-resource errors.** Use `try-with-resources` and check for `null` when `getResourceAsStream` does not find the resource.
9. **Assuming text blocks preserve all whitespace unchanged.** Compile-time indentation and newline normalization in text blocks can make the result differ from raw text files.
10. **Embedding dynamic or sensitive secrets into code or JARs.** Use runtime configuration sources and proper secrets management; separating something into a resource file is not a security measure.

## 8. Key Takeaways

**Text blocks** fit **small, fixed multi-line text closely coupled to code**. **Dedicated resources** help manage long text, format-specific content, or files edited by non-developers. **External deployment files** fit when content must change at runtime. For very large or unbounded data, **stream** the data to avoid loading everything into a String. Two questions must be answered independently: **where to store it** and **how to read it**.

## Official Reference Documentation

- Oracle, *Programmer's Guide to Text Blocks* (Java 17): https://docs.oracle.com/en/java/javase/17/text-blocks/index.html
- Oracle, *JVM Specification*, Section 4.4.7 (**CONSTANT_Utf8_info**, Java 25): https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html#jvms-4.4.7
- Oracle, **Class.getResourceAsStream(String)** (Java 17): https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Class.html#getResourceAsStream(java.lang.String)
- Oracle, **InputStream.readAllBytes()** (Java 17): https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/InputStream.html#readAllBytes()
