# Performance Limits and Unsuitability for Complex Format Parsing

## 1. What Kind of Work Is Scanner Suitable For?

Scanner is a convenient API for reading input into tokens and converting tokens into data types such as int, long, double, or BigDecimal. It is suitable for:

- Interactive console input.
- Small or medium files with simple token structure.
- Command-line tools and internal utilities.
- Problems needing immediate typed token validation while reading.
- Data with simple delimiters and clear locale rules.

Scanner is not the default choice for every data stream. When processing millions of records, protocols with complex grammars, or data requiring high streaming throughput, weigh the cost of tokenization, regex, and conversion.

This lesson distinguishes two limitations: Scanner's processing overhead and the semantic limitation of using delimiter/token APIs to parse a structured format. The Scanner APIs introduced in Java 5 remain useful; the alternative choices focus on current APIs and libraries.

## 2. Scanner Performs Multiple Steps per Token

A token-reading call typically has to perform several tasks:

1. Read more data from the source when the buffer is insufficient.
2. Determine token boundaries using the delimiter pattern.
3. Find the next token.
4. Check whether the token fits the requested conversion.
5. Convert the token to the target type such as int, double, or BigDecimal.

Scanner supports regular-expression delimiters, and token checks are also pattern-based. This convenience incurs overhead compared to simple character-reading loops or line reading.

This should not be taken to mean Scanner is always slow in every case. For small, readable inputs not on a hot path, the cost is usually negligible compared to the benefit of clear code. Performance must be measured on actual workloads.

## 3. Factors Affecting Performance

Actual cost depends on several factors:

| Factor | Possible impact |
| --- | --- |
| Number of tokens | Many tokens increase the number of delimiter searches and conversions |
| Token length | Long tokens require reading and processing more characters |
| Delimiter regex | Complex patterns increase matching cost |
| Type checking | hasNextInt/hasNextDouble and conversion must validate the token |
| Locale | Localized number parsing adds decimal and grouping rules |
| Numeric type | BigDecimal/BigInteger require object allocation and multi-digit handling |
| Input source | File, network, String, or Reader have different I/O characteristics |
| Consumption pattern | Repeated checks, reads, config changes, or continuous Scanner creation can add overhead |

These are factors for designing benchmarks, not a formula for predicting speed. Optimizing one factor while changing the input source, record size, or parsing approach can skew comparison results.

## 4. Why Do Regex Delimiters Have Overhead?

By default, Scanner splits tokens by whitespace. When calling useDelimiter, the application can supply another regular expression. Each token boundary must be identified against that pattern.

Example of a simple delimiter:

~~~java
Scanner scanner = new Scanner("red,green,blue");
scanner.useDelimiter(",");

while (scanner.hasNext()) {
    System.out.println(scanner.next());
}
~~~

The comma delimiter here is simple. However, if a delimiter contains multiple alternations, lookarounds, or complex quantifiers, matching can consume extra CPU and become hard to predict.

Do not use complex regexes to simulate the entire grammar of a format. Regex can suit simple tokens; nested or stateful grammars require a clearly structured parser.

## 5. Do Not Create a New Scanner for Each Token

Creating a Scanner per token loses buffering benefits and repeats initialization of configuration, patterns, and read state.

Avoid:

~~~java
for (String token : tokens) {
    Scanner scanner = new Scanner(token);
    int value = scanner.nextInt();
    process(value);
    scanner.close();
}
~~~

If data has already been split into tokens, use a direct parser for the desired type:

~~~java
for (String token : tokens) {
    int value = Integer.parseInt(token);
    process(value);
}
~~~

If you need to parse a continuous input source, create one Scanner for that source and reuse it within the reading scope. You must still manage Scanner and underlying source lifecycles according to proper ownership.

## 6. BufferedReader Suits Line Reading with Lower Overhead

If the format is one record per line and the application handles fields itself, BufferedReader is usually a leaner and more efficient choice than Scanner.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("records.txt");

try (BufferedReader reader =
             Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line;

    while ((line = reader.readLine()) != null) {
        processLine(line);
    }
}
~~~

The example uses Path.of and Files.newBufferedReader with an explicit charset, requiring JDK 11+ for Path.of. Files.newBufferedReader(Path, Charset) has existed since Java 7.

BufferedReader reads lines and does not automatically parse numeric tokens. The application can use a specialized parser or convert individual fields with Integer.parseInt, Long.parseLong, or BigDecimal.

Do not switch to BufferedReader solely because you heard it is faster. If input is small and token logic is simple, Scanner may be easier to read and fast enough.

## 7. Splitting Lines and Parsing Simple Fields

For simple internal formats without quotes, escapes, or delimiters appearing inside field contents, you can read lines and split by the specified delimiter.

~~~java
import java.math.BigDecimal;

String line = "42|An|125.50";
String[] fields = line.split("\\|", -1);

if (fields.length != 3) {
    throw new IllegalArgumentException("Invalid record");
}

int id = Integer.parseInt(fields[0]);
String name = fields[1];
BigDecimal amount = new BigDecimal(fields[2]);
~~~

A negative limit parameter preserves trailing empty fields on the line. For example, "42|An|" still has three fields, with the last field being an empty string.

This approach only fits when the delimiter is disallowed inside fields or has a very simple defined escaping rule. String.split also uses regex; for very large data or complex grammars, choose an appropriate parser instead of assuming split is optimal.

## 8. A Delimiter Is Not a Grammar Parser

A delimiter only describes where to split tokens. A complex format may also have:

- Separators appearing inside quoted fields.
- Escape sequences to represent quotes or special characters.
- Fields that can contain newlines.
- Nested structures such as objects, arrays, or expressions.
- Rules for order, types, cardinality, and cross-field validation.

Scanner does not automatically understand those rules. If the delimiter is a comma, it will not automatically know whether a comma inside a quoted string is content or a field boundary.

CSV example:

~~~text
id,name,note
1,An,"works in Hanoi, Viet Nam"
2,Binh,"said ""hello"""
~~~

Splitting every line by comma will give the first record an extra spurious field and fail to handle the escaped quotes in the second record. A CSV parser that understands quoting and escaping per the chosen dialect is needed.

## 9. Example of Why Scanner Is Insufficient for Quoted CSV

The snippet below illustrates the wrong approach:

~~~java
String line = "1,An,\"works in Hanoi, Viet Nam\"";
String[] fields = line.split(",");
~~~

The split result has more parts than the three expected fields because the comma inside the note field is treated as a delimiter.

Using Scanner with useDelimiter(",") has the same semantic limitation. Replacing the delimiter regex with a complex regex to guess quotes does not create a complete CSV parser; it easily breaks on escaped quotes, newlines in fields, and differing dialects.

For real-world CSV, use a maintained CSV parser library configured with the right dialect, quote, escape, and charset. Only write your own parser when the grammar is small, fully specified, and backed by a test suite covering edge cases.

## 10. Nested Formats Require Grammar-Based Parsers

JSON, XML, parenthesized expressions, or configuration languages have nested structures. A flat delimiter is insufficient to determine the boundaries of every value.

JSON example:

~~~json
{
  "user": {
    "name": "An",
    "roles": ["reader", "reviewer"]
  },
  "active": true
}
~~~

A comma in JSON can separate array elements, object properties, or appear inside a string. Closing braces also depend on nesting depth. Scanner can read tokens or lines, but it does not automatically validate JSON structure.

Use a current JSON parser for JSON, an XML parser for XML, and a grammar-driven parser for custom languages. The parser must handle syntax, escaping, nesting, errors, and error locations according to the specification.

## 11. Complex Regexes Can Create Unpredictable Cost

Some regular expressions can exhibit heavy backtracking when input fails to match near the end of the pattern. If a delimiter or token pattern is built from untrusted input, a crafted string can cause matching to take significant time.

Safety principles:

- Prefer simple and provable delimiters.
- Avoid unnecessary nested repeating groups or ambiguous alternations.
- Do not concatenate user strings directly into a regex without quoting/validating.
- Bound record size at the reading layer before running complex patterns.
- Use resource-bounded parsers when grammars are complex or input is untrusted.

Not every regex has backtracking issues. Evaluate the specific pattern and test with large, invalid, and near-matching inputs.

## 12. Locale and Numeric Conversion Also Have Overhead

Scanner can parse numbers by locale via useLocale. Recognizing decimal separators, grouping, and localized numeric tokens is more complex than parsing an integer with fixed syntax.

For machine-readable protocols with canonical decimals, define a fixed grammar, such as dot as decimal separator and no grouping. After validating the token, use BigDecimal(String) if decimal accuracy is needed.

~~~java
String token = "12345.67";

if (!token.matches("-?\\d+(\\.\\d+)?")) {
    throw new IllegalArgumentException("Invalid decimal");
}

BigDecimal amount = new BigDecimal(token);
~~~

The regex above is only a simple illustrative grammar; it does not support exponents, leading plus signs, whitespace, or all decimal forms. Adjust according to the actual schema. If input is localized user data, use NumberFormat/DecimalFormat appropriately and verify the entire token was parsed, rather than guessing the locale.

Do not use double for monetary amounts or decimal data requiring exact precision to decimal digits.

## 13. BigDecimal and Large Numbers Are Not Free

BigDecimal and BigInteger preserve arbitrary precision within memory limits, yet usually require object allocation and handling more digits than primitive types.

Choose types per the data contract:

| Data | Usually suitable type |
| --- | --- |
| Small counters, values fitting in int | int |
| Integer values larger than int but fitting in long | long |
| Integers exceeding long range | BigInteger |
| Decimals requiring scale/rounding control | BigDecimal |
| Scientific measurements accepting binary error | double |

Do not parse everything into BigDecimal merely out of a desire for "accuracy" if business logic does not require decimal precision. Conversely, do not choose double merely for convenience when monetary amounts require controlled scale and rounding.

Numeric type costs must be weighed alongside correctness requirements; never sacrifice data meaning for a short-term benchmark win.

## 14. hasNext Then next Has a Purpose, But Should Not Be Overused

Scanner has method pairs such as hasNextInt()/nextInt() and hasNext(Pattern)/next(Pattern). Pre-checking is useful when input is heterogeneous and the application needs to pick a processing branch.

~~~java
while (scanner.hasNext()) {
    if (scanner.hasNextInt()) {
        process(scanner.nextInt());
    } else {
        String invalid = scanner.next();
        reportInvalid(invalid);
    }
}
~~~

If the schema guarantees every token is a valid integer, you can read directly with nextInt() and handle InputMismatchException at an appropriate record boundary. If input is untrusted, pre-checking helps handle errors without getting the loop stuck on an unconsumed token.

Do not redundantly call multiple different hasNext checks on the same token. Each check may have to re-examine the token and corresponding pattern. Pick the single validation matching the decision to be made.

## 15. Bad Tokens Are Not Skipped Automatically

When nextInt() encounters an unparseable token, Scanner throws InputMismatchException and the invalid token remains at the front of input. If you catch the exception and repeat nextInt() without consuming or handling that token, the program can hit the same error infinitely.

~~~java
while (scanner.hasNext()) {
    if (scanner.hasNextInt()) {
        int value = scanner.nextInt();
        process(value);
    } else {
        String token = scanner.next();
        reportInvalid(token);
    }
}
~~~

In a record-based parser, it is usually better to read a complete record, validate all fields, and return an error with specific line/field numbers. Do not let a single bad token desynchronize the entire read state without a recovery strategy.

## 16. Scanner Is Not the Choice for Every Streaming Flow

Scanner can read from Reader, InputStream, File, or other sources. It does not necessarily store the whole input source in memory, yet it still manages internal buffers and tokenization. Extremely long tokens or complex patterns can increase memory and CPU demand.

For continuous data streams or large records:

- Read in chunks or line by line with appropriate buffered APIs.
- Avoid holding an entire large file in one String unless needed.
- Parse and process each record, then release references when done.
- Enforce record/token size limits at the reading layer.
- Have a policy for handling bad records without desynchronizing the whole stream.
- Use streaming parsers if the format has large structure.

For large JSON, a streaming parser avoids building the entire object tree in memory. For large CSV, a streaming parser can emit each record to the consumer.

## 17. I/O Error Handling and Resource Management

Scanner has an ioException() method to retrieve the latest IOException raised from the underlying Readable. Scanner does not always throw IOException directly from read operations; if the application needs to distinguish normal EOF from a source error, check ioException() after scanning.

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Scanner;

Path path = Path.of("records.txt"); // Path.of cần JDK 11+

try (Scanner scanner = new Scanner(
        Files.newBufferedReader(path, StandardCharsets.UTF_8))) {
    while (scanner.hasNextLine()) {
        processLine(scanner.nextLine());
    }

    IOException failure = scanner.ioException();
    if (failure != null) {
        throw failure;
    }
}
~~~

The example requires importing IOException, Files, StandardCharsets, Path, and Scanner. Scanner closes the underlying source when closing Scanner. Only let Scanner own and close the Reader if source ownership belongs to the method scope.

With shared console input like System.in, avoid closing Scanner inside a helper if other parts of the application still need to read from the same source.

## 18. Scanner Is Not Thread-Safe

Do not share one Scanner across multiple threads reading concurrently without external synchronization. Threads can race to consume tokens and alter locale/delimiter/radix settings unexpectedly.

A better design:

- One thread owns the input source and Scanner.
- The reading thread passes extracted records to workers via a BlockingQueue.
- Workers process records independently.
- If sharing Scanner is unavoidable, lock the entire check-and-read sequence; do not lock only a single call.

Do not use a shared Scanner as a token-distribution source for a worker pool. Separating reading and processing boundaries makes ordering, backpressure, and error control clearer.

## 19. When to Use Scanner, When to Pick Another Parser?

| Situation | Usually suitable choice | Reason |
| --- | --- | --- |
| Console input or small file, simple tokens | Scanner | Concise code, built-in locale and typed tokens |
| Large file, one record per line | BufferedReader or streaming API | Controls read loop and per-record parsing |
| Lines with simple delimiter, no quotes/escapes | BufferedReader + simple field parser | Clearly separates I/O and validation |
| CSV with quotes, escapes, or newlines in fields | CSV parser library | Properly understands CSV grammar/dialect |
| JSON or XML | Dedicated JSON/XML parser | Supports nesting, escaping, and schema/structure |
| Protocol with custom grammar | Grammar-based lexer/parser | Has state, precedence, and error location |
| Localized numeric input | Scanner with locale or NumberFormat | Uses regional conventions intentionally |
| Canonical decimal in protocol | Validate token + BigDecimal(String) | Does not depend on environment locale |

No single API wins in every scenario. Choose the abstraction based on grammar, input size, latency requirements, error recovery, and maintainability.

## 20. Benchmarking Performance Properly

If Scanner is on a hot path, measure before replacing it. Benchmarks should reflect:

- The exact same input and the exact same parsed output.
- The same charset, locale, delimiter, and validation rules.
- Short, long, valid, and invalid records in realistic distributions.
- Warmup and multiple measurement iterations to avoid concluding from a single run.
- Allocation and garbage collection, not only total wall time.
- Concurrency level and input source type matching the deployment environment.

JMH is a popular JVM benchmarking framework, better suited than hand-written timing loops because it handles warmup, forking, and controls several benchmark biases. Do not compare a file-reading Scanner with a String-reading parser and conclude which parser is faster; keep conditions equivalent.

A benchmark only answers questions for the measured workload. If the JDK, locale, data, or pattern changes, re-measure.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using Scanner for millions of tokens without measuring | Can create unnecessary overhead | Benchmark and consider buffered reader/streaming parser |
| Creating a new Scanner for every token | Repeats initialization and configuration | Reuse one Scanner for one source |
| Using a delimiter regex to parse quoted CSV | Splits fields containing delimiters wrongly | Use a dialect-aware CSV parser |
| Using Scanner to parse nested JSON/XML | Fails to validate nesting and escaping | Use a specialized format parser |
| Writing overly complex delimiter regexes | Hard to maintain and can burn CPU | Simplify or use a grammar-based parser |
| Using String.split as a full CSV parser | Does not handle quotes, escapes, and multiline | Only use for simple specified delimiters |
| Using double for business decimals | Can suffer binary rounding error | Use BigDecimal per data contract |
| Ignoring source locale | Decimal/grouping separators are misinterpreted | Set locale or schema explicitly |
| Catching InputMismatchException and re-reading the same token | Can loop infinitely | Consume the bad token or stop the record |
| Not checking ioException() | Can mistake I/O error for EOF | Check source error after scanning |
| Sharing Scanner across multiple threads | Contention over tokens and configuration | One thread owns Scanner, distributes records via queue |
| Non-equivalent benchmarks | Wrong performance conclusions | Keep input, conversion, charset, and warmup identical |

## 22. Practice Exercises

**Exercise 1 — Comparing Scanner and BufferedReader.** Read the same file of integer lines using Scanner and BufferedReader combined with Integer.parseInt. Ensure both versions process the same data and error rules; measure using JMH or a warmup-aware benchmark procedure.

**Exercise 2 — Simple Delimiters.** Read records separated by pipe where pipe does not appear in field content. Compare Scanner.useDelimiter with BufferedReader and String.split. Explain why the results do not apply to quoted CSV.

**Exercise 3 — Quoted CSV.** Test records containing commas inside quoted fields and escaped quotes. Demonstrate that split or a comma-delimiter Scanner is insufficient, then handle with a maintained CSV parser.

**Exercise 4 — Untrusted Regex.** Create a simple delimiter pattern and a pattern with significant backtracking. Test valid, invalid, and near-matching inputs; record timings and bound input size.

**Exercise 5 — Numeric Parsing.** Compare nextDouble, nextBigDecimal, and parsing primitives after reading lines. Choose types according to precision, locale, and allocation requirements.

**Exercise 6 — Error Recovery.** Given input with invalid tokens among valid tokens, write a loop that does not get stuck on the bad token and reports the invalid record/field.

**Exercise 7 — Streaming.** Process a large file line by line using BufferedReader. Do not keep all processed records in a collection; monitor memory footprint and backpressure policy if handing records off to workers.

**Exercise 8 — Choosing a Parser.** For console input, CSV, JSON, canonical decimals, and nested grammars, choose Scanner, BufferedReader, NumberFormat/BigDecimal, or a specialized parser. State the rationale based on grammar and lifecycle.

## 23. Key Takeaways

- Scanner is convenient for small/medium input, simple tokens, and direct type conversion; do not assume by default it is the best choice for high throughput.
- Cost depends on token count, token length, delimiter regex, locale, numeric type, and input source; measure with equivalent workloads.
- Scanner uses delimiter/token matching, not a general-purpose grammar parser.
- Regex delimiters and String.split do not automatically handle CSV quoting, escaping, multiline fields, or nested structures.
- Use BufferedReader when line reading and custom parsing control are needed; use CSV/JSON/XML or grammar-based parsers for complex formats.
- Use BigDecimal for decimals requiring exactness; use primitives when value range and semantics allow.
- hasNext is useful when validation branching is needed; invalid tokens remain in input until consumed.
- Check ioException() when you need to distinguish underlying source read errors from EOF; manage charset and close sources per ownership.
- Scanner is not thread-safe; prefer one thread owning input and passing extracted records via a queue.
- Benchmark with equivalent data, charset, locale, conversions, and warmup; optimize according to measurements and correctness requirements.
