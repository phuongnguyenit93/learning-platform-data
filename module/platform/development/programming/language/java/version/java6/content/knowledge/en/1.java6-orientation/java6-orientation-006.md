# Choosing APIs by Need and Verifying Usage Limits

## 1. Start from the Task at Hand, Not from a Version Name

When learning APIs introduced in Java 6, the goal is not to cram as many new classes into a program as possible. An API is useful when it directly expresses the requirement, has a suitable contract, and works in the deployment environment.

For example, the requirement "find the reward tier with the greatest threshold not exceeding the current score" differs from "look up an element by key." Both involve key–value tables, yet the required operation differs. Choosing the right API reduces hand-written code and makes rules clearer.

A reasoning chain to follow:

```text
need
  -> operation and data
    -> API contract
      -> required implementation component
        -> environmental conditions
          -> test happy path, boundaries, and errors
```

This lesson focuses on selecting APIs that remain useful in modern Java. Examples use Java 17+; the group name "Java 6" only indicates the learning context of capabilities introduced in that era, not a requirement to deploy on JDK 6.

## 2. State Requirements Specifically Enough to Choose an API

Before looking up classes, answer these questions:

| Question | Example |
| --- | --- |
| What are the inputs/outputs? | Integer score and reward tier name |
| What is the primary operation? | Find closest threshold on the less-than-or-equal side |
| Is ordering required? | Thresholds must be ordered numerically |
| What if no match exists? | Report unsupported, do not silently pick the first tier |
| Is there concurrent use? | Single configuration thread or multiple threads reading and updating |
| Are there environment dependencies? | Need database driver, compiler, script engine, or GUI |
| Are there resource limits? | Data size, connection count, timeouts, memory |
| Who closes resources and handles errors? | Usage scope must manage corresponding connections/streams/files |

If the requirement is simply exact-key lookup, a regular `Map` may suffice. If ordered neighbor key lookup is needed, `NavigableMap` expresses the problem accurately. Do not pick a more complex structure just because it appears on a study list.

Requirements may also reveal that an API is unnecessary: evaluating a fixed expression does not necessarily require embedding an entire scripting language; reading simple config does not necessarily require compiling Java code at runtime.

## 3. Separate API Contracts from Implementation Components

A capability can be understood in three layers:

1. **API contract:** types, methods, parameters, and behavior promised by documentation.
2. **Implementation component (provider):** code fulfilling that capability.
3. **Runtime environment:** modules, libraries, OS, class loaders, configuration, and permissions.

A call that compiles only proves the API is present at compile time. It does not prove a provider is present, connections succeed, or input data is supported.

For example:

- Having `java.sql` does not mean the JDK includes drivers for every database management system.
- Having `javax.script` does not mean an engine exists for the language name you request.
- Having `javax.tools.JavaCompiler` does not mean every runtime image contains a compiler.
- Having `Desktop` does not mean a server has a GUI and associated applications for every file type.

Thus, providers and environments must be identified as part of design rather than handled only when deployment errors occur.

## 4. Selection Map for Several API Groups

| Practical Need | Suitable API/Capability to Explore | Limits to Verify |
| --- | --- | --- |
| Find neighbor keys or ranges by order | `NavigableMap`, `NavigableSet` | Inclusive/exclusive bounds, missing match, comparator, concurrent access |
| Discover multiple implementations of a service | `ServiceLoader` | Provider packaged and visible properly; policy when zero/many providers exist |
| Compile Java code from a Java tool | `JavaCompiler`, `ToolProvider` | Does runtime have compiler; source level, dependencies, and diagnostics |
| Embed a scripting language | `ScriptEngineManager`, `ScriptEngine` | Which engines are installed, lookup name, concurrency, script permissions |
| Work with relational databases | JDBC and corresponding driver | Driver, connection, transactions, SQL, and which features are actually supported |
| Open browser/file with user's desktop app | `Desktop` | Platform, graphical session, action support, and associated application |

This map is a guide, not a replacement for each API's detailed contract. A single lesson does not need to use the whole table. Pick the branch matching the need and verify that branch.

### Example: NavigableMap Instead of a Hand-Written Threshold Loop

With thresholds `0`, `100`, `500`, if the rule is "highest tier not exceeding score":

- `floorEntry(120)` selects threshold `100`.
- `floorEntry(100)` still selects `100`, because equality is included.
- `lowerEntry(100)` selects strictly smaller, giving a different result.
- When no matching threshold exists, `floorEntry` returns `null`.

Choosing between `floor` and `lower` is a business decision, not a method-naming detail. For ordering relation contracts, see [NavigableMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/NavigableMap.html).

## 5. Read Documentation with Verifiable Questions

Do not read only the brief description and happy-path examples. For key methods, check:

- **Input conditions:** does it accept `null`, empty values, negative numbers, or incomparable types?
- **Result when no data matches:** return `null`, empty collection, default value, or throw an exception?
- **Side effects:** does it mutate data, open resources, initialize providers, or execute external code?
- **Ownership relationship:** is the result a copy, a point-in-time snapshot, or a view backed by the original data?
- **Concurrency:** can the object be safely shared, are multi-step operations atomic?
- **Exceptions:** which types represent bad input, missing capability, configuration error, or environment error?
- **Version and module:** since when is the API present, is it deprecated, does the target runtime include the required module?

For example, a range view of a map is not implicitly an independent copy. A library stating "thread-safe" also does not make a "check-then-update" sequence an atomic transaction.

Use documentation for the JDK/driver/provider actually deployed. Do not treat test results on one JDK as a universal contract for all JDKs.

## 6. Check Capabilities Before Use

### Java Compiler

`ToolProvider.getSystemJavaCompiler()` can return `null` if the environment provides no compiler. On the described JDK implementation, this relates to the presence of `jdk.compiler`.

Therefore, tools needing runtime compilation must check this value and have an appropriate message/fallback. Having `javac` on a developer machine does not prove the deployment runtime image has the same capability. See [ToolProvider](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/ToolProvider.html).

Successful compilation also does not mean running that code is safe. If input is untrusted code, separate isolation/permission design is required; the Compiler API does not provide a sandbox.

### Script Engine

`ScriptEngineManager` discovers visible `ScriptEngineFactory` instances via the provider mechanism. `getEngineByName(...)` may find no engine; do not immediately chain `.eval(...)` ignoring missing-engine results.

Do not assume a JavaScript engine is bundled with every modern JDK. If the app needs a specific language, choose and package a maintained provider, verify exact versions, and check how the provider restricts Java/resource access.

A non-empty engine list also does not prove the exact engine you need is present. See [ScriptEngineManager](https://docs.oracle.com/en/java/javase/25/docs/api/java.scripting/javax/script/ScriptEngineManager.html).

### ServiceLoader

`ServiceLoader` helps applications locate implementations of a service; it does not automatically download a missing library from the Internet.

Handle zero providers, multiple providers, or broken provider configuration. If using named modules, verify corresponding `uses`/`provides` declarations. Do not pick the "first provider" if requirements actually call for a specific capability or version. See [ServiceLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ServiceLoader.html).

### JDBC

Automatic driver discovery reduces the need to invoke driver class names manually in properly configured setups; it does not eliminate supplying the driver JAR.

A successful connection does not prove every data type, transaction isolation level, or JDBC feature works. Inspect appropriate metadata and test on the exact driver/database; handle `SQLException` and unsupported features per contract. Applications must also define connection acquisition, timeouts, transactions, and resource closing. See [DriverManager](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/DriverManager.html).

### Desktop

Check Desktop and specific action support before calling. Even when an action is supported, the operation can still fail when no associated application exists or the environment forbids it.

Commands to open a browser/file run on **the machine running the Java application**. A backend calling `Desktop.browse` does not open a remote user's browser. See [Desktop](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/java/awt/Desktop.html).

## 7. Runnable Example: Choosing Operations and Probing the Environment

File `ApiSelectionDemo.java`:

```java
import java.util.Map;
import java.util.NavigableMap;
import java.util.TreeMap;
import javax.script.ScriptEngineManager;
import javax.tools.ToolProvider;

public final class ApiSelectionDemo {
    public static void main(String[] args) {
        NavigableMap<Integer, String> levels = new TreeMap<>();
        levels.put(0, "BASIC");
        levels.put(100, "SILVER");
        levels.put(500, "GOLD");

        System.out.println("score=120 -> " + findLevel(levels, 120));
        System.out.println("score=100 -> " + findLevel(levels, 100));
        System.out.println("score=-1 -> " + findLevel(levels, -1));

        System.out.println(
                "compilerAvailable=" + (ToolProvider.getSystemJavaCompiler() != null));
        System.out.println(
                "scriptFactories=" + new ScriptEngineManager().getEngineFactories().size());
    }

    private static String findLevel(
            NavigableMap<Integer, String> levels, int score) {
        Map.Entry<Integer, String> selected = levels.floorEntry(score);
        return selected == null ? "UNSUPPORTED" : selected.getValue();
    }
}
```

Compile and run with JDK 17 or later:

```shell
javac --release 17 ApiSelectionDemo.java
java ApiSelectionDemo
```

Stdout on Zulu OpenJDK 24.0.2, with no additional script engine library:

```text
score=120 -> SILVER
score=100 -> SILVER
score=-1 -> UNSUPPORTED
compilerAvailable=true
scriptFactories=0
```

The first three lines verify the threshold lookup contract:

- Scores between thresholds use the lower threshold.
- Scores equal to a threshold count toward the corresponding tier.
- Scores below all thresholds are handled explicitly without causing `NullPointerException`.

The last two lines are results **from the test environment**, not fixed stdout across every machine. If the runtime lacks a compiler, the value may be `false`; if a visible script provider is added, the factory count may increase.

Probing a capability does not mean full functional testing: `compilerAvailable=true` does not prove a project with specific dependencies compiles, and `scriptFactories>0` does not prove the engine supports the syntax/configuration you need.

The example avoids databases or launching desktop apps to keep verification self-contained without external services.

## 8. Testing Limits Across Four Categories

After an example succeeds, proceed with meaningful checks:

| Test Group | Question | Example |
| --- | --- | --- |
| Right need | Does the API produce the desired business outcome? | Score `120` selects tier `100` |
| Data boundaries | What happens at or beyond limits? | Exact threshold, below lowest threshold, empty map |
| Missing conditions | What when a provider/resource is absent? | Missing engine, missing compiler, missing suitable driver |
| Operating conditions | Still right in real environments? | Multiple threads, slow network, different runtime image, headless OS |

Do not automatically convert every error into a default value. For example, "no reward tier for negative score" might be invalid input data, whereas "missing required script engine" is a deployment configuration error. The two cases require different messages and responses.

For the map example, `TreeMap` is not a choice for unsynchronized concurrent updates. If requirements change, revisit the access design and choose an appropriate implementation rather than simply adding threads to the sample code.

For APIs holding resources, prove both success and failure paths release them properly. In modern Java, use `try-with-resources` when the object genuinely implements the `AutoCloseable` contract; do not assume every interface fits in that block.

## 9. Recording Decisions So They Can Be Changed at the Right Time

An API selection decision should be brief enough to read yet specific enough to re-verify:

```text
Need: choose tier by greatest threshold not exceeding score.
Choice: NavigableMap.floorEntry on TreeMap.
Rationale: directly expresses <= relation in key order.
Limits: returns null when not found; concurrent access needs separate design.
Evidence: tested between thresholds, on threshold, below lowest threshold, and empty map.
```

This is an example technical record, not program configuration.

If the choice depends on a provider, add provider version, required modules/libraries, and how missing providers are checked. If OS-dependent, record the tested platform scope.

Do not list "chosen because it is from Java 6" as a primary design rationale. The introduction year gives historical orientation; requirements and contracts explain why the API fits.

## 10. Selection Mistakes to Avoid

| Mistake | Fix |
| --- | --- |
| Choosing an API because its name sounds more powerful | Write down the operation and requirements first, then match contracts |
| If it imports, it will definitely run | Check providers, modules, and the actual environment |
| Succeeding once means limits are understood | Test boundaries, missing conditions, and operational failures |
| Using old examples as default deployment config | Verify docs and supported providers on the active JDK |
| Catching all exceptions and returning empty results | Distinguish data errors, missing capabilities, and system failures |
| API has extension hooks so trusting all plugins/scripts | Verify source, permissions, and execution scope of extensions |

Self-practice:

1. Change `floorEntry` to `lowerEntry` in the example; explain why the result for score `100` changes.
2. Remove all thresholds and run; identify why the snippet still handles the no-match case.
3. Write a selection record for a tool needing runtime Java compilation: which environment conditions and failures must be verified?
4. Distinguish "no script factories discovered" from "factories exist but no engine satisfies the needed language/configuration."
5. For an API you plan to use, list one input condition, one environment limit, and one error test before integrating.
