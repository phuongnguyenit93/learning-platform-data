# Compact Strings and Their Impact on String Content Representation

Java strings expose familiar APIs such as length(), charAt(), substring(), and getBytes(). However, how the JVM stores string content in memory changed significantly in JDK 9. With Compact Strings, HotSpot can store a String using one byte per character in the Latin-1 set, rather than always using two bytes per UTF-16 code unit as in the previously common representation.

This change reduces heap usage for many applications with abundant English text, numbers, identifiers, Latin-1 names, and protocol data. At the same time, it raises important questions: how are Unicode strings represented, why can a single non-Latin-1 character force an entire string to use UTF-16, and how does memory savings affect CPU, GC, and application performance?

This lesson belongs to the **Objects and References** chapter of the **RUNTIME_JVM_RUNTIME** module. The module explores JVM internals from class loading, bytecode execution, JIT, memory model, and GC to threading and resource management, while practicing reading GC logs, thread dumps, heap dumps, and Java Flight Recorder to explain errors and tune the runtime.

After this lesson, you will be able to:

- Explain the goal and general mechanism of Compact Strings introduced in JDK 9.
- Distinguish char[]-based string representation from byte[] plus coder representation.
- Determine when string content can use Latin-1 and when it requires UTF-16.
- Distinguish UTF-8 used for external data encoding from how String is stored internally.
- Explain the relationship between UTF-16 code units, Unicode code points, and String.length().
- Evaluate the impact of Compact Strings on heap, GC, cache locality, and processing cost.
- Measure the impact using JOL, heap dumps, JFR, and controlled benchmarks.

## 1. Why did the JVM change how Strings are stored?

String is a data type appearing in nearly every Java application: usernames, URLs, JSON, logs, SQL, HTTP headers, messages, identifiers, and configuration data. A server application can create and retain millions of Strings in the heap.

In many applications, most strings contain only ASCII characters or characters within the Latin-1 set. If every character always occupied two bytes in memory, applications would allocate more space than necessary for this common category of data.

JEP 254, implemented in JDK 9, introduced **Compact Strings** to reduce the memory footprint of String. The core change in HotSpot is using a byte[] array paired with an encoding field (coder) that specifies how to decode the content:

- If every character in the string can be represented in Latin-1, store each code unit in one byte.
- If any character cannot be represented in Latin-1, store the string in UTF-16, using two bytes per code unit.

This representation lets many strings use half the payload space compared to two-byte-per-unit UTF-16 storage.

### Before and after Compact Strings

Conceptual illustration with the string Hello:

~~~text
Before Compact Strings (char[] UTF-16 model)
String
  |
  +--> char[]
       [ H ][ e ][ l ][ l ][ o ]
        2B   2B  2B  2B  2B
       Payload: 10 bytes

Compact Strings when content is Latin-1
String
  |
  +--> byte[]  + coder = LATIN1
       [ H ][ e ][ l ][ l ][ o ]
        1B   1B  1B  1B  1B
       Payload: 5 bytes
~~~

This compares the data payload inside the array. Total object size in the heap also includes headers, the reference to the array, alignment metadata, and other implementation details. Therefore, you cannot conclude that the entire String object shrinks by exactly 50%.

### Compact Strings does not change the String API

Programs still operate through the same public API:

~~~java
String message = "Hello";
System.out.println(message.length());
System.out.println(message.charAt(0));
~~~

Source code does not need to know whether a String uses Latin-1 or UTF-16. The JVM and class libraries handle the coder internally. This is an implementation detail, not a guarantee that every JVM or every Java version must use the exact same byte[] and coder field as HotSpot.

## 2. Latin-1 and UTF-16 in Compact Strings

### What is Latin-1?

Latin-1, also known as ISO-8859-1, comprises 256 character values with code points from U+0000 to U+00FF. This set includes:

- Basic ASCII characters such as English letters, digits, and punctuation.
- Certain control characters.
- Accented Latin characters such as é, ñ, ö, and à.
- Certain symbols such as £, ©, and °.

For example, the following strings can be represented in Latin-1:

~~~java
String a = "Hello";
String b = "café";
String c = "Price: 25 £";
~~~

ASCII is a subset of Latin-1. Hence, strings containing only ASCII also qualify for Latin-1 storage.

Latin-1 does not contain all of Unicode. For example:

~~~java
String euro = "€";       // U+20AC
String vietnamese = "Tiếng Việt";
String emoji = "🙂";     // U+1F642
~~~

Characters such as the Euro sign, many Vietnamese characters, and emojis cannot be represented in Latin-1. Strings containing these characters must use the UTF-16 representation in HotSpot's Compact Strings model.

### The coder rule applies to the entire string

Compact Strings chooses a representation per String. If all content falls within the Latin-1 range, the string can use the Latin-1 coder. As soon as even one code unit cannot be represented in Latin-1, the entire string content must use the UTF-16 coder.

Example:

~~~java
String first = "Server-01";
String second = "Server-01 €";
~~~

first can use Latin-1. second contains the Euro character, so it requires UTF-16 for the whole content. The ASCII characters inside second are also stored in the array in UTF-16 form, rather than being split into a separate Latin-1 region.

This means a single non-Latin-1 character can double the payload of an entire string compared to when every character fits in Latin-1.

### Coder is an internal detail

In HotSpot, the String implementation has a coder field to distinguish how the byte array is decoded. Internal names and values such as LATIN1 or UTF16 are implementation details. Do not access them via reflection, Unsafe, or assumptions about object layout in normal application code.

Rely on String's public API and memory measurement tools to observe outcomes. You should not write business logic that depends on the internal coder.

## 3. Compact Strings and Unicode: code units differ from code points

A common point of confusion is that Java String does not define length() as the number of characters visible to a user. The String API exposes content as a sequence of UTF-16 code units.

- **Code unit:** a 16-bit unit in UTF-16 representation.
- **Code point:** a Unicode value identifying a character in the Unicode codespace.
- **Grapheme cluster:** a unit of text perceived by users as one displayed character; it may consist of multiple code points.

### BMP characters

Code points in the Basic Multilingual Plane (BMP), from U+0000 to U+FFFF, are typically represented by a single UTF-16 code unit, excluding the surrogate range reserved for surrogate pairs.

Example:

~~~java
String text = "Aé€";
System.out.println(text.length()); // 3
~~~

The string has three code units. However, under Compact Strings, A and é belong to Latin-1 while € does not, so the whole String requires the UTF-16 coder.

### Supplementary characters and surrogate pairs

Code points outside the BMP, such as emojis, are represented by two UTF-16 code units: a high surrogate and a low surrogate.

~~~java
String face = "🙂";

System.out.println(face.length());                       // 2
System.out.println(face.codePointCount(0, face.length())); // 1
System.out.println(face.charAt(0));                      // high surrogate
System.out.println(face.charAt(1));                      // low surrogate
~~~

Therefore:

- length() returns the number of UTF-16 code units.
- charAt(index) returns a char value, i.e., one code unit.
- codePointCount() counts Unicode code points in a range.
- codePoints() produces an IntStream of code points.

Compact Strings does not alter these API rules. Whether a String is stored internally in Latin-1 or UTF-16, programs observe identical String semantics.

### Code points are still not displayed characters

A Vietnamese character can be represented by a precomposed code point or by a sequence of a base letter and combining marks. For instance, an accented character can take the form of:

- A precomposed code point.
- A letter code point plus one or more combining marks.

Two strings can render identically yet have different numbers of code points and code units if not Unicode-normalized. Compact Strings does not normalize content automatically and does not turn those two forms into the same string.

If business logic requires Unicode comparison or normalization, use java.text.Normalizer per business rules. Do not use storage size to deduce how many user-visible characters a string contains.

## 4. Estimating memory impact

Suppose a string has N UTF-16 code units and contains only Latin-1 characters:

| Representation | Data array payload |
|---|---:|
| char[] two bytes per code unit | Approximately 2 × N bytes |
| Compact Strings Latin-1 | Approximately N bytes |
| Compact Strings UTF-16 | Approximately 2 × N bytes |

For Latin-1 strings, the data payload can be cut roughly in half. For strings needing UTF-16, the payload still needs roughly two bytes per code unit.

### Estimation example

Suppose an application holds 1,000,000 strings, each having 40 code units and all within Latin-1.

Under the char[] model:

~~~text
1,000,000 × 40 × 2 bytes
= 80,000,000 bytes
≈ 76.3 MiB payload
~~~

Under the Compact Strings Latin-1 model:

~~~text
1,000,000 × 40 × 1 byte
= 40,000,000 bytes
≈ 38.1 MiB payload
~~~

Theoretical payload savings are around 38.1 MiB. This calculation excludes each String's header, each array's header, references, object alignment, and other structures. Actual total heap will differ.

### Why can't payload be treated as the entire String size?

A String typically has:

- An object header.
- A reference to the data array.
- Fields storing hash or internal state depending on version.
- A byte or char array with its own header.
- JVM alignment/padding.

If strings are very short, headers and object overhead can outweigh the payload. Saving one byte per character does not mean the total footprint of a short String drops by half.

### Impact depends on data distribution

The largest benefits typically appear when:

- The application holds many ASCII/Latin-1 strings.
- Strings are moderate or long in length.
- Many String objects are retained concurrently in the heap.
- Text data forms a high proportion of the object graph.

Benefits are smaller if most strings contain non-Latin-1 characters or are very short. For applications with rich multilingual data, measure the actual distribution rather than assuming every string saves half its memory.

## 5. Compact Strings and CPU cost

Reducing memory consumption is the primary goal, yet changing representation also affects how libraries process strings.

### Reading characters from Latin-1

When a program calls charAt(), the API must return a char, i.e., a UTF-16 code unit. If the content is stored in Latin-1, the implementation must widen/interpret the byte into the appropriate char value.

### Processing UTF-16 strings

With the UTF-16 coder, the implementation reads code units from the byte array according to internal rules. Comparisons, searches, copies, and substrings can have coder-specialized execution paths.

### Comparing and concatenating strings

Operations such as equals, compareTo, indexOf, substring, concat, and replace can use coder-optimized implementations. When a result can be represented in Latin-1, the runtime can produce a compact result; if the result contains a non-Latin-1 character, the result needs UTF-16.

You should not infer that Compact Strings always makes every operation faster or slower. Performance depends on:

- The ratio of Latin-1 to UTF-16 strings.
- String lengths and operation frequencies.
- How the application constructs, concatenates, compares, and searches strings.
- The JIT compiler and intrinsics used by the runtime.
- CPU, JDK vendor, and specific version.
- Allocation pressure and GC across the entire application.

### Impact on cache locality and GC

Smaller payloads can allow more string data to fit in the same CPU cache region or the same heap space. They can also reduce the number of bytes scanned, copied, or reclaimed in certain workloads.

If an application holds many Latin-1 strings, a smaller heap footprint can reduce GC pressure and increase how much data fits in the heap. However, outcomes depend on the collector, allocation rate, object lifetimes, and the rest of the object graph.

Compact Strings does not replace proper object lifecycle design, cache bounding, or avoiding unnecessary retained references.

## 6. Compact Strings is not UTF-8

This is an important distinction to keep clear:

- **UTF-8** is commonly used to encode text when saving files, transmitting over the network, or writing to a data format.
- **Compact Strings** is how HotSpot optimizes String's internal representation, choosing Latin-1 or UTF-16 based on content.

Example reading a UTF-8 file:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

String text = Files.readString(
        Path.of("message.txt"),
        StandardCharsets.UTF_8);
~~~

Here, UTF-8 is the charset used to decode bytes from the file into String content. After decoding, HotSpot can store the String in Latin-1 if every character falls in that range; otherwise, it uses UTF-16.

When writing a file:

~~~java
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
Files.write(Path.of("output.txt"), bytes);
~~~

getBytes(UTF_8) produces a UTF-8 byte sequence for external data. The number of bytes in this array is not the number of bytes the String occupies in the heap.

### Example of differing lengths

~~~java
String value = "café";

int codeUnits = value.length();
int utf8Bytes = value.getBytes(StandardCharsets.UTF_8).length;
~~~

For this string:

- The String has 4 UTF-16 code units.
- UTF-8 needs 5 bytes for the encoded external data.
- Compact Strings can store the internal payload in 4 Latin-1 bytes.

These three numbers answer three different questions. Do not use getBytes(UTF_8).length to deduce the size of a String object in the heap.

## 7. StringBuilder and StringBuffer

Repeatedly concatenating strings with the + operator inside a loop can create many intermediate objects. StringBuilder is a common choice when building strings on a single thread.

~~~java
StringBuilder builder = new StringBuilder();
builder.append("Order-");
builder.append(12345);
builder.append("-paid");

String result = builder.toString();
~~~

In modern HotSpot releases, string-builder classes can also use a similar compact representation to reduce memory for eligible content. This remains an implementation detail, not something programs should access directly.

### Builders may need to widen representation

If a builder initially contains only Latin-1 content and then a non-Latin-1 character is appended, its backing storage may have to convert to UTF-16 to represent the full content.

~~~java
StringBuilder builder = new StringBuilder();
builder.append("Order-123");
builder.append(" €");
String result = builder.toString();
~~~

After adding the Euro character, the content is no longer exclusively Latin-1. The implementation needs a representation capable of holding all code units.

Conversion can incur extra work and allocation. However, do not prematurely optimize by splitting strings just to keep the Latin-1 coder if that complicates logic or increases object counts. Measure the actual workload.

### Choosing StringBuilder or StringBuffer

- StringBuilder does not synchronize each operation and is suitable when the builder is used by a single thread.
- StringBuffer has synchronized methods to support concurrent access, though shared-state design should still be reviewed.

Compact Strings does not alter the thread-safety rules of either class.

## 8. Compact Strings differs from String Pool and String Deduplication

These three mechanisms are often confused because all three can reduce string-related memory, yet they solve different problems.

### Compact Strings

Compact Strings reduces the payload required to store a String when its content can be represented in Latin-1. Each String object remains a separate object.

### String.intern() and String Pool

The String Pool holds canonical strings so different parts of an application can obtain the same reference for an interned string.

~~~java
String first = new String("service");
String second = new String("service");

String canonical = first.intern();
~~~

Interning concerns canonicalizing string identity/references. It is not a content-encoding compression algorithm. Calling intern indiscriminately on arbitrary strings is not always beneficial; consider string count, lifetimes, and pool management costs.

### String Deduplication

Some garbage collectors have a String Deduplication mechanism so Strings with identical content can share their underlying data array. String objects themselves can remain distinct objects, while backing storage may be shared by the collector.

For example, two independent String objects with identical content can share the same backing data after deduplication. This mechanism differs from Compact Strings:

| Mechanism | Goal | What is shared or optimized |
|---|---|---|
| Compact Strings | Use fewer bytes per Latin-1 content | Payload encoding of an individual String |
| String.intern() | Canonicalize strings and references | References to canonical Strings |
| String Deduplication | Avoid keeping multiple copies of content | Underlying data arrays across Strings |

String Deduplication depends on collector and JDK configuration. For example, HotSpot G1 provides options related to String Deduplication. Do not assume every collector or every JVM supports the same configuration options.

## 9. Checking Compact Strings on HotSpot

Compact Strings is enabled by default in HotSpot starting in JDK 9. You can check the flag on the JVM in use:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Look for the flag:

~~~text
CompactStrings
~~~

On HotSpot builds supporting this flag, you can test launching the JVM with Compact Strings disabled:

~~~bash
java -XX:-CompactStrings -jar application.jar
~~~

Or enable it explicitly:

~~~bash
java -XX:+CompactStrings -jar application.jar
~~~

This is a HotSpot option, not a portable flag guaranteed across every JVM implementation. Check the output and documentation of the exact JDK running before using it.

### When should you test disabling it?

Disabling Compact Strings can be useful in a controlled benchmark experiment to compare footprint or processing time. It is not a default recommendation for production. Disabling it can significantly increase memory usage for workloads with many Latin-1 strings.

If a specific workload is slower with Compact Strings enabled, investigate the root cause via benchmarks and profiling before changing flags. Do not conclude from a single short measurement or one run.

## 10. Measuring footprint and performance

To evaluate Compact Strings, measure the right quantities. Payload size, retained heap, allocation rate, and CPU time are distinct metrics.

### 10.1. Creating datasets with clear distributions

Example creating Latin-1 strings and strings requiring UTF-16:

~~~java
import java.util.ArrayList;
import java.util.List;

public class StringDataset {
    public static List<String> latin1(int count) {
        List<String> values = new ArrayList<>(count);

        for (int i = 0; i < count; i++) {
            values.add("user-" + i + "-cafe");
        }

        return values;
    }

    public static List<String> utf16(int count) {
        List<String> values = new ArrayList<>(count);

        for (int i = 0; i < count; i++) {
            values.add("user-" + i + "-€");
        }

        return values;
    }
}
~~~

Both datasets should have comparable lengths and structures for a meaningful comparison. For more exact comparisons, control code unit counts, object counts, lengths, and how strings are constructed.

### 10.2. Using Java Object Layout (JOL)

JOL helps observe object layout on a specific JVM:

~~~java
import org.openjdk.jol.info.ClassLayout;
import org.openjdk.jol.info.GraphLayout;

String value = "Hello";

System.out.println(ClassLayout.parseInstance(value).toPrintable());
System.out.println(GraphLayout.parseInstance(value).toFootprint());
~~~

ClassLayout shows the layout of the String object. GraphLayout helps inspect the referenced object graph, including the backing array.

Results depend on JDK, VM flags, compressed references, object alignment, and architecture. JOL is a tool for observing runtime layout, not a specification of fixed sizes across all machines.

### 10.3. Using heap histograms and heap dumps

You can capture a histogram from a running process:

~~~bash
jcmd <pid> GC.class_histogram
~~~

A histogram reports instance counts and sizes by class. It can help identify large numbers of Strings or byte/char arrays, though it does not reveal individual string contents or why objects are retained.

When deeper analysis is needed:

~~~bash
jcmd <pid> GC.heap_dump /tmp/strings.hprof
~~~

Open the heap dump in a tool such as Eclipse MAT to inspect:

- Number of String instances.
- Count and size of backing arrays.
- Retained heap of caches or collections holding Strings.
- Paths to GC roots.
- Objects retaining many duplicate strings.

Heap dumps can contain sensitive application data and may pause the process; follow appropriate operational procedures.

### 10.4. Using Java Flight Recorder

JFR helps view allocations and runtime activity over time:

~~~bash
jcmd <pid> JFR.start name=string-study settings=profile duration=60s filename=/tmp/string-study.jfr
~~~

After recording, inspect the summary:

~~~bash
jfr summary /tmp/string-study.jfr
~~~

In JDK Mission Control or an appropriate JFR reader, inspect allocation pressure, allocation sites, GC, and related events. JFR does not directly show the internal coder of every String; it helps understand when and where the application creates many strings.

### 10.5. Benchmarking with JMH

When comparing performance, use JMH instead of timing a simple loop with System.nanoTime(). Benchmarks should:

- Warm up so the JIT reaches a steady state.
- Use multiple forks to reduce variance from prior JVM state.
- Control inputs and avoid dead-code elimination.
- Measure both time and allocation when appropriate.
- Run on the same JDK, hardware, and heap/GC configuration.
- Separate Latin-1 and UTF-16 workloads.
- Compare Compact Strings enabled/disabled in separate JVMs if needed.

Do not let a concatenation-only benchmark represent all String operations. Real applications may spend most time reading, comparing, parsing, searching, or caching strings.

## 11. Practical scenario: server application holding many Strings

Suppose a Java service holds millions of keys, headers, usernames, URLs, and messages. The heap grows rapidly even though each business record looks small.

Investigation workflow:

1. Use metrics to examine heap used and post-GC trends.
2. Take a class histogram to see which Strings, byte[], and collections dominate.
3. Capture a heap dump to locate caches, maps, or object graphs retaining Strings.
4. Inspect data sources: proportion of ASCII/Latin-1, non-Latin-1 characters, and duplicate strings.
5. Use JFR to identify allocation sites generating many Strings.
6. Verify whether Compact Strings is enabled or disabled on the exact process.
7. Evaluate optimizing cache lifetimes, avoiding intermediate strings, or streaming data.
8. Use representative benchmarks to confirm whether changes improve heap or CPU.

If data is mostly ASCII/Latin-1 and Compact Strings was disabled, restoring the default flag can reduce footprint. However, if the heap is dominated by other objects, or strings already use UTF-16 due to many non-Latin-1 characters, Compact Strings may not solve the primary issue.

### Distinguishing memory footprint from a memory leak

Compact Strings reduces storage footprint for eligible Strings. It does not fix memory leaks caused by lingering references.

For instance, a static map retains every request key since application startup. Even though each key uses Latin-1 and has a smaller payload, the number of keys grows unboundedly. You must fix the cache policy or data lifecycle.

## 12. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Compact Strings stores every String in UTF-8. | HotSpot uses Latin-1 or UTF-16 for internal representation; UTF-8 is typically an external encoding. |
| JDK 9 changed String.length(). | length() still counts UTF-16 code units. |
| An English String always takes half the total object size. | Payload may shrink by half; object headers, array headers, references, and alignment remain. |
| Only ASCII characters qualify for Latin-1. | Latin-1 covers U+0000 to U+00FF, which is broader than ASCII. |
| A string with one non-Latin-1 character uses UTF-16 only for that character. | The entire string requires the UTF-16 coder in Compact Strings. |
| Emojis have length() equal to 1. | Many non-BMP emojis use two UTF-16 code units; length() typically returns 2 for such a code point. |
| getBytes(UTF_8).length is the String size in the heap. | That is the byte count after UTF-8 encoding for external exchange or storage. |
| Compact Strings replaces the String Pool. | Compact Strings optimizes payload; the String Pool canonicalizes references. |
| String Deduplication and Compact Strings are the same mechanism. | Deduplication shares backing storage across duplicate-content strings; Compact Strings picks a more compact encoding per string. |
| Compact Strings always makes every operation faster. | CPU outcomes depend on workload, JIT, coder, and implementation; measure. |
| Disabling Compact Strings fixes Unicode bugs. | It is a representation/performance option, not a fix for charset, normalization, or code-point handling bugs. |

## 13. Self-check exercises

### Exercise 1: Identifying the appropriate coder

Consider these strings:

~~~java
String a = "Java-21";
String b = "café";
String c = "Price €";
String d = "🙂";
~~~

**Question:** Which strings can use Latin-1 representation in HotSpot Compact Strings? Which require UTF-16? Explain by Unicode range.

**Hint:** Latin-1 covers U+0000 to U+00FF. The Euro sign and emoji lie outside this range.

### Exercise 2: Calculating payload size

A collection holds 500,000 strings, each having 32 code units and all within Latin-1.

**Question:** What is the payload under the two-byte-per-unit char[] model? What is the payload under Compact Strings Latin-1? Why does total heap not drop by exactly half?

**Hint:** Calculate the array payload first, then consider headers, references, and alignment.

### Exercise 3: Distinguishing length and code points

~~~java
String value = "A🙂B";
System.out.println(value.length());
System.out.println(value.codePointCount(0, value.length()));
~~~

**Question:** How do the two outputs differ and why?

**Hint:** Non-BMP emojis are represented by a surrogate pair in UTF-16.

### Exercise 4: External UTF-8, internal Compact Strings

An application reads a UTF-8 file containing the string café and then calls getBytes(UTF_8) to write it back out.

**Question:** In which steps is UTF-8 used? Which coder can the String on the heap use? Why does the UTF-8 byte count not tell you the internal footprint?

**Hint:** Distinguish input byte decoding, String representation, and output byte encoding.

### Exercise 5: Distinguishing three optimization mechanisms

An application has many duplicate Strings, mostly ASCII.

**Question:** Which problems do Compact Strings, String.intern(), and String Deduplication solve? How can they work together?

**Hint:** One optimizes encoding, one canonicalizes references, and one shares backing storage.

### Exercise 6: Measuring a real workload

A service exhibits continuously growing heap and many Strings in its histogram.

**Question:** Design a workflow combining GC metrics, class histograms, heap dumps, JFR, and benchmarks to determine whether Compact Strings has a significant effect or a memory leak is the primary cause.

**Hint:** Examine retained heap and GC root paths, not just String counts.

## 14. Takeaways when analyzing Compact Strings

When evaluating string representation, distinguish four layers of information:

1. **Unicode content:** code points and UTF-16 code unit representation.
2. **External encoding:** UTF-8 or another charset used when reading files, writing files, and transmitting data.
3. **Internal representation:** Latin-1 or UTF-16 in HotSpot Compact Strings.
4. **Runtime footprint:** String size, backing array, object graph, retained heap, and allocation rate.

Compact Strings reduces the payload of Strings representable in Latin-1, without altering the String API, Unicode semantics, or external charsets. To know the actual benefit, check JVM version and configuration, measure data distributions, inspect the heap, and benchmark a representative workload. When investigating memory pressure, also examine reference lifetimes and retained heap, because shrinking a single object cannot fix an unbounded cache.
