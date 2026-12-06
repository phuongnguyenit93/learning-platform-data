# Evaluating Accelerator Modules by Version Train and Java Environment

Jackson Databind executes several steps when converting objects: introspecting types, discovering properties, building serializers/deserializers, reading or writing tokens, and accessing getters, setters, fields, or constructors. In applications processing heavy JSON volume, property-access cost can become a noticeable portion of CPU time. Jackson offers add-on modules such as Afterburner and Blackbird to optimize some of these access paths.

However, no accelerator module is guaranteed faster in every application. Results depend on Jackson version, Java version, JIT, CPU architecture, model types, payload structure, serialize/deserialize ratio, and mapper configuration. A module may boost throughput on one JDK while making no difference on another; an optimization may be unsuitable for native image, JPMS, or models relying heavily on custom reflection/serializers.

Therefore, evaluating an accelerator module requires three steps: understanding the module's mechanism and compatibility limits, benchmarking on the exact Jackson/JDK train you will deploy, and verifying that conversion results remain faithful to your application's JSON contract. Do not pick a module solely from a generic benchmark figure or an old blog post.

## 1. Where Does Jackson Spend Time?

A deserialization typically traverses these steps:

```text
JSON bytes / InputStream
        |
        v
Jackson Core parser
        |
        v
Databind resolves deserializer for target type
        |
        v
Read tokens and convert data types
        |
        v
Access constructor / setter / field
        |
        v
Java object
```

Serialization goes in the reverse direction:

```text
Java object
     |
     v
Databind resolves serializer
     |
     v
Read getter / field / property accessor
     |
     v
Jackson Core generator
     |
     v
JSON bytes / OutputStream
```

In real applications, time can come from several places:

- Parsing and generating tokens in Jackson Core.
- Introspecting, building, and caching serializers/deserializers.
- Calling getters, setters, field accessors, and constructors.
- Converting date/time, enums, numbers, polymorphic types, or custom values.
- Allocating objects, collections, buffers, and strings.
- Surrounding I/O, compression, network, logging, and business logic.

Afterburner and Blackbird focus primarily on optimizing certain property/creator access operations in Databind. They do not eliminate reading raw bytes, networking, compression, object-graph allocation, or business logic. If an application spends most of its time in I/O or the database, a property-access accelerator module may make very little difference to end-to-end latency.

## 2. Common Accelerator Modules

Two commonly mentioned modules in Jackson 2.x are:

| Module | General Mechanism | Goal |
|---|---|---|
| `jackson-module-afterburner` | Generates optimized bytecode/accessors for certain property operations | Reduce getter/setter/field call overhead and some binding paths |
| `jackson-module-blackbird` | Uses `MethodHandle` and JVM linkage mechanisms to optimize certain accessors | Optimize property access on modern JVMs, especially Java 9 and later |

These are high-level descriptions. Implementation details, optimization scope, supported model types, and maintenance status must be confirmed in the documentation for the exact module version in use.

### 2.1. Afterburner

Afterburner is a long-standing Jackson module designed to speed up Databind by generating bytecode for more direct property access rather than going through some standard reflection paths.

Registering in Jackson 2.x:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.module.afterburner.AfterburnerModule;

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new AfterburnerModule());
```

Afterburner can help bean models with many getters/setters and module-compatible binding paths. However, bytecode generation and member access are affected by class loaders, visibility, and the JVM module system. For classes inside named modules or packages not opened for required reflective/bytecode access, the module may fail to optimize certain properties or raise access warnings/errors depending on configuration.

Do not assume adding broad `--add-opens` flags across the entire application is the right fix. First inspect the exact error, which members need access, and the module's documentation. Opening packages should only be a narrow decision evaluated against security and runtime policies.

### 2.2. Blackbird

Blackbird is a Databind optimization module introduced in modern Jackson 2.x releases (since 2.12). The module uses `MethodHandle` and JVM linkage mechanisms to accelerate certain property-access paths. It is designed for Java 9 and later and is typically the candidate to benchmark on modern Java runtimes.

Registration:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.module.blackbird.BlackbirdModule;

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new BlackbirdModule());
```

Blackbird is not a "make everything faster" switch. Benefits depend on models, JDK, JIT, and how much work actually lies in property access. Specialized binding paths or custom serializers/deserializers may not be optimized the same way as standard bean properties.

### 2.3. Do Not Treat Afterburner and Blackbird as Two Modules to Register Together

Both modules address overlapping optimization areas. Do not register both on the same mapper and then try to deduce which is faster or expect their speedups to stack. Both modules can affect accessor construction and serializer/deserializer caching; registration order and implementation version may alter behavior.

For a fair comparison, build three independent mappers:

1. Baseline: no accelerator module.
2. Afterburner: only Afterburner registered.
3. Blackbird: only Blackbird registered (on a supported JDK).

Only test combining modules if your version's documentation confirms that case is supported and your application has a specific need. When benchmarking, never treat a mapper with both registered as representative of either module individually.

## 3. Check the Exact Jackson Release Train Before Choosing a Module

Jackson comprises multiple related artifacts: `jackson-core`, `jackson-databind`, `jackson-annotations`, and extension modules. An accelerator module must match the release train of the Databind components the application runs.

For Jackson 2.x, manage versions via the Jackson BOM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>${jackson.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
    <dependency>
        <groupId>com.fasterxml.jackson.module</groupId>
        <artifactId>jackson-module-blackbird</artifactId>
    </dependency>
</dependencies>
```

When testing Afterburner, swap in the corresponding artifact or create a separate profile. Do not pin a module to a different release train from Databind simply because Maven resolves the dependency.

### 3.1. Verify the Actual Resolved Dependencies, Not Just the Build File

Versions in `pom.xml` or `build.gradle` can be overridden by transitive dependencies, dependency constraints, or platform BOMs. Before benchmarking, verify the runtime classpath:

```bash
mvn dependency:tree -Dincludes=com.fasterxml.jackson
```

With Gradle:

```bash
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
./gradlew dependencyInsight --dependency jackson-module-blackbird --configuration runtimeClasspath
```

Record the versions of:

- `jackson-core`.
- `jackson-databind`.
- `jackson-annotations`.
- The accelerator module under test.
- Other modules such as Java Time, Kotlin, XML, CBOR, or YAML if they participate in the workload.

If Jackson artifacts have mismatched versions, benchmark results may reflect dependency issues or unsupported behavior rather than module performance. Also verify two versions do not appear simultaneously on the classpath.

### 3.2. Jackson 2.x and 3.x Are Separate Compatibility Boundaries

Do not assume a module built for Jackson 2.x keeps identical dependencies, packages, or APIs on Jackson 3.x. A major version can change Java baselines, package namespaces, artifact coordinates, module availability, and builder APIs.

When moving to Jackson 3.x:

- Use the BOM and migration guide for the exact major version.
- Confirm the accelerator module has a corresponding artifact and is maintained for that line.
- Verify package imports and module-registration APIs against version documentation.
- Re-run all benchmarks on the application's JDK baseline.
- Run correctness tests with real models, especially custom serializers/deserializers and polymorphic binding.

Do not copy `com.fasterxml.jackson...` examples from Jackson 2.x verbatim into a new major version without checking the docs. Identical module names do not guarantee binary compatibility.

## 4. Evaluation Matrix by Java Environment

Module usability and effectiveness depend on the JDK. An initial matrix can look like:

| Environment | Candidates to Consider | Points to Verify |
|---|---|---|
| Java 8 with Jackson 2.x | Baseline, and Afterburner if supported by module/version | Blackbird requires Java 9+; verify bytecode/access behavior and real results |
| Java 11 with Jackson 2.x | Baseline, Afterburner, Blackbird | `MethodHandle` behavior, JPMS access, warmup, and throughput |
| Java 17/21 with Jackson 2.x | Baseline, Blackbird, and Afterburner as a control | Strong encapsulation, class loaders, access warnings, and JIT performance |
| Java 17+ with Jackson 3.x | Baseline and modules supported in the 3.x release train | API/package/artifact changes and new runtime baseline |
| GraalVM Native Image | Native baseline, and a module only with explicit support | Runtime code generation, reflection metadata, build-time analysis, and binary size |
| Container/Serverless | Configurations actually deployed | CPU quota, cold start, memory limit, and concurrency |

This is an experimental selection matrix, not a claim that every combination is supported by every module. Before adding dependencies, check the README/Javadoc/release notes of the exact artifact version and test on the target JDK.

### 4.1. Java 8

Blackbird is designed for Java 9 and later, so it is not an option on Java 8 runtimes. For applications still on Java 8, you can benchmark Afterburner if the Jackson and module versions in use support that combination.

Do not upgrade a standalone module past compatibility with the application's Jackson/JDK versions. If an application remains on Java 8 due to a legacy dependency or platform, the baseline may be a safer choice than an optimization module offering little gain.

### 4.2. Java 11, 17, and Newer Runtimes

On Java 9+, the module system (JPMS) and encapsulation changes can affect how libraries access members. Blackbird uses `MethodHandle` and modern JVM mechanisms; Afterburner uses bytecode generation. You cannot deduce from the JDK version alone which module is always faster.

Benchmarks must run on the exact vendor, version, and flags of the production JVM. For instance, Java 17 HotSpot with G1 can behave differently from Java 21 with ZGC or another JVM build. Watch for reflective-access and package-access warnings/errors as well, rather than ignoring them simply because the benchmark runs.

### 4.3. GraalVM Native Image and AOT Environments

Modules relying on runtime bytecode generation or dynamic reflection may be unsuitable for native image unless explicitly supported or accompanied by required metadata. Native image has a build-time reachability model distinct from standard JVM JIT.

If the application builds natively:

- Check module documentation for Native Image support.
- Build and run the actual native executable; JVM-mode benchmarks are no substitute.
- Check reflection/configuration metadata and dynamic class generation.
- Measure startup time, binary size, memory footprint, and throughput separately.
- Compare the module-free baseline against the module inside the native executable itself.

Do not add an accelerator module solely because it speeds up a HotSpot benchmark. If native builds lack support or demand disproportionate configuration complexity, the baseline may be better.

## 5. Why Does the Same Module Yield Different Results Across JDKs?

JVMs optimize method calls, inline getters/setters, compile hot code, and manage allocations differently across versions, vendors, flags, and workloads. An access path already well-optimized by the JIT can leave smaller room for module gains.

Key factors:

- **JIT warmup:** code is not yet optimally compiled during early iterations.
- **Method inlining:** simple getters may be inlined by the JVM.
- **`MethodHandle` optimization:** gains depend on how the JVM links and optimizes handles.
- **Class loading:** modules generating classes or accessors can add startup overhead.
- **JPMS:** package/member access rules can differ between classpath and module path.
- **GC and allocation:** reducing call overhead does not necessarily reduce created objects.
- **CPU architecture:** x86-64 and ARM64 can exhibit different profiles and performance.
- **Container limits:** CPU quotas and throttling can cause fluctuating results.

Therefore, benchmark with the exact production JDK vendor/version and runtime flags. Never treat laptop measurements as final conclusions for containers running on ARM or low CPU quotas.

## 6. Characterize Your Workload Before Benchmarking

Before picking a module, understand what your application actually does with Jackson. Never benchmark a tiny POJO and assume the whole system will speed up.

Collect characteristics:

- Deserialize/serialize ratio, e.g., 80% read and 20% write.
- Average and p95/p99 payload size in bytes.
- Property count and data types.
- Proportion of collections, nested objects, and polymorphic types.
- Counts of mutable beans, records, immutable constructors, and Kotlin data classes.
- Proportion of custom serializers/deserializers.
- Usage of annotations, mix-ins, views, and naming strategies.
- Whether the mapper is shared or recreated frequently.
- Current throughput and latency.
- Actual CPU percentage spent inside Jackson according to a profiler.

If an application is bounded by network, database, or compression, optimizing getters/setters may not noticeably move request latency. Use profiling to confirm Jackson is a hotspot before adding a module.

## 7. Designing a Fair Benchmark

A meaningful benchmark keeps everything constant except the module under comparison:

1. Same JDK vendor/version and JVM flags.
2. Same Jackson release train and same models.
3. Same payload bytes, object inputs, and feature configuration.
4. Same serialize/deserialize ratio and property counts.
5. Mapper created once in setup, not created per operation.
6. Warmup included so JIT and Jackson serializer/deserializer caches stabilize.
7. Multiple forks used to reduce JVM state interference.
8. Allocation/GC measured alongside throughput or latency.
9. Executed in a production-like environment.
10. Repeated with payloads and models representative of the application.

Do not benchmark like this:

```java
@Benchmark
public byte[] serialize() throws Exception {
    ObjectMapper mapper = new ObjectMapper();
    return mapper.writeValueAsBytes(event);
}
```

That snippet mostly measures mapper construction and cache initialization, not a server reusing its mapper. If startup/cold start is the goal, write a separate, clearly named cold-start benchmark.

## 8. Use JMH Instead of Simple `System.nanoTime()` Timing

JMH is a JVM benchmarking harness supporting warmup, measurement iterations, forks, and safeguards against certain compiler/JIT distortions. Add a dedicated benchmark dependency; never ship JMH inside runtime application artifacts.

Example Maven dependency:

```xml
<dependency>
    <groupId>org.openjdk.jmh</groupId>
    <artifactId>jmh-core</artifactId>
    <version>${jmh.version}</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.openjdk.jmh</groupId>
    <artifactId>jmh-generator-annprocess</artifactId>
    <version>${jmh.version}</version>
    <scope>test</scope>
</dependency>
```

In a real project, configure the annotation processor and runner plugin per JMH documentation. There is no need to place JMH inside production code just to measure performance.

### 8.1. A JSON Read Benchmark

The example below runs the same workload with baseline, Afterburner, or Blackbird mappers. Select `blackbird` only on supported JDK/module versions.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectReader;
import com.fasterxml.jackson.module.afterburner.AfterburnerModule;
import com.fasterxml.jackson.module.blackbird.BlackbirdModule;
import org.openjdk.jmh.annotations.*;

import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class JacksonReadBenchmark {

    @Param({"baseline", "afterburner", "blackbird"})
    public String mode;

    private byte[] json;
    private ObjectReader reader;

    @Setup(Level.Trial)
    public void setup() throws Exception {
        ObjectMapper mapper = switch (mode) {
            case "afterburner" -> new ObjectMapper()
                    .registerModule(new AfterburnerModule());
            case "blackbird" -> new ObjectMapper()
                    .registerModule(new BlackbirdModule());
            default -> new ObjectMapper();
        };

        json = ("""
                {
                  "id": 1001,
                  "name": "An Nguyen",
                  "active": true,
                  "score": 98.5
                }
                """).getBytes(java.nio.charset.StandardCharsets.UTF_8);

        reader = mapper.readerFor(BenchmarkUser.class);

        // Pre-read once to catch configuration errors and populate cache.
        reader.readValue(json);
    }

    @Benchmark
    public BenchmarkUser deserialize() throws Exception {
        return reader.readValue(json);
    }
}
```

Model:

```java
public record BenchmarkUser(
        long id,
        String name,
        boolean active,
        double score) {
}
```

This is a benchmark structural template; when running in practice, verify the module supports `record` models and the JDK in use. To measure mutable beans, add a model with getters/setters. Never conclude for all model styles from a single record.

### 8.2. Separate Serialization Benchmark

Serialization needs its own benchmark with a pre-built object:

```java
@State(Scope.Thread)
@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class JacksonWriteBenchmark {

    @Param({"baseline", "afterburner", "blackbird"})
    public String mode;

    private BenchmarkUser user;
    private ObjectWriter writer;

    @Setup(Level.Trial)
    public void setup() {
        ObjectMapper mapper = switch (mode) {
            case "afterburner" -> new ObjectMapper()
                    .registerModule(new AfterburnerModule());
            case "blackbird" -> new ObjectMapper()
                    .registerModule(new BlackbirdModule());
            default -> new ObjectMapper();
        };

        user = new BenchmarkUser(1001L, "An Nguyen", true, 98.5);
        writer = mapper.writerFor(BenchmarkUser.class);
    }

    @Benchmark
    public byte[] serialize() throws Exception {
        return writer.writeValueAsBytes(user);
    }
}
```

Separate read and write benchmarks show which direction the module actually benefits. A read-heavy application may see different results than a write-heavy application.

### 8.3. Why Use `ObjectReader` and `ObjectWriter`?

Readers/writers are created in setup so configuration-creation cost is excluded from each operation. They also demonstrate how an application can reuse binding configuration.

If production calls `mapper.readValue()` directly, benchmark that path in a separate benchmark. What matters is that every variant uses the same API and reuse pattern.

## 9. Measure Throughput, Latency, and Allocation

Do not look at only one metric:

| Metric | Meaning | How to Read |
|---|---|---|
| Throughput (ops/s) | Conversions per second | Higher is generally better for identical workloads |
| Average time | Mean duration per operation | Lower is generally better, though it hides tail latency |
| Sample time | Distribution of sampled durations | Inspect p50/p90/p99 in suitable benchmarks |
| Allocation bytes/op | Bytes allocated per operation | Lower can reduce GC pressure |
| GC count/time | GC frequency and duration | Check impact on tail latency and CPU |
| Startup/cold time | Cost to create mapper and initialize serializers | Critical for serverless/CLI or short-lived processes |

Run JMH with the GC profiler:

```bash
java -jar target/benchmarks.jar JacksonReadBenchmark -prof gc
```

Measure throughput and average time in separate modes:

```java
@BenchmarkMode({Mode.Throughput, Mode.AverageTime})
```

Run modes separately when clear reporting is needed. For real-system tail latency, JMH microbenchmarks do not replace end-to-end load tests with real servers, networks, and concurrency.

## 10. Separate Cold Start from Steady State

Jackson caches serializers/deserializers after use. The JIT also needs time to optimize hot code. Hence results after warmup differ from the first call.

Measure the two goals separately:

**Cold start:**

- Create factory and mapper.
- Register modules.
- Perform first read/write to build serializers/deserializers.
- Measure initialization time and initial memory.

**Steady state:**

- Mapper configured and caches warmed.
- Run many operations over representative payloads.
- Measure throughput, latency, and allocation.

An accelerator module may add startup cost while improving steady state. For long-running services, this trade-off can be acceptable; for one-off CLI tools or cold-start-sensitive serverless workloads, the trade-off must be weighed differently.

Do not mix mapper initialization time into steady-state benchmarks if production does not recreate mappers per request. Nor ignore cold start if application processes are frequently spawned anew.

## 11. Benchmark Diverse Models and Payloads

A small POJO benchmark covers only one slice of a workload. Build a representative dataset:

| Workload | What to Observe |
|---|---|
| Small bean, many getters/setters | Property access may be a major portion |
| Large bean with many properties | Number of accessor calls and serializer lookups |
| Nested objects | Recursion cost and multiple types |
| Large collections | Parser, allocation, and collection growth |
| Immutable constructors/records | Whether creator paths are optimized by the module |
| Enums/dates/numbers | Custom scalar deserializer/formatter cost |
| Polymorphic types | Type resolution and subtype deserializers |
| Custom serializers/deserializers | Work handled by custom code |
| Small payloads, high frequency | Fixed overhead and throughput |
| Large payloads | Parser, memory bandwidth, and allocation |

Keep payload bytes identical across mappers. If a module produces JSON with different whitespace or property order yet remains valid, do not feed that output as input to another mapper's benchmark unless intentional.

## 12. Verify Correctness Before Trusting Benchmarks

A module only matters if it improves performance without corrupting data. Before benchmarking, run the same test suite against the baseline and each module-enabled mapper.

Cases to check:

- Public, protected, package-private, and private fields per visibility policy.
- Standard getters/setters and annotated accessors.
- Constructor creators, immutable classes, and records.
- `@JsonProperty`, `@JsonIgnore`, `@JsonAlias`, `@JsonFormat`.
- Mix-ins and naming strategies.
- Custom serializers/deserializers and contextual deserializers.
- Polymorphic typing with subtype allowlists.
- Object identity, forward references, and nested graphs if used by the application.
- Java Time, enums, and numeric precision.
- Nulls, missing properties, unknown properties, and coercion.

Pay special attention to models in named modules or packages with restricted visibility. An accelerator module might skip an accessor or fail on certain members depending on runtime; verify actual deserialized objects and JSON outputs.

Do not rely solely on `toString()` or `equals()` if equality omits fields. Use assertions on the JSON tree and key properties; for object identity, use `assertSame()` where appropriate.

## 13. Check Modules on JPMS and Class Loaders

Modern Java applications may run on the classpath or the module path. Member and package access rules differ between unnamed modules and named modules.

When evaluating Afterburner/Blackbird in JPMS:

- Check whether packages containing models are exported/opened as actually required.
- Read warnings or exceptions regarding reflective access and `MethodHandle` access.
- Test both public models and package-private models.
- Avoid adding `--add-opens` for whole system modules unnecessarily.
- Test the application with the production class loader, not only the test runner.
- Test redeploy/hot reload if containers or plugin frameworks use separate class loaders.

Optimization modules may generate accessors/classes bound to class loaders. Plugin apps, application servers, or hot-reload environments have different lifecycles from a standalone executable. Measure memory/class counts and check for classloader leaks if processes repeatedly load/unload modules.

## 14. Check Compatibility with Java Records and Immutable Models

Modern models frequently use `record`s or immutable classes instead of mutable beans. Their deserialization paths rely on constructors/creators and parameter metadata rather than setters.

Do not assume a module that optimizes getter accessors optimizes constructor creators to the same degree. Benchmark separately:

- Serializing records.
- Deserializing records.
- Serializing getter/setter beans.
- Deserializing mutable beans.
- Deserializing constructor-based immutable classes.

If a module makes no difference for records, that does not mean it fails to help beans; conversely, good results on beans do not prove immutable models speed up too.

## 15. Impact of Other Jackson Modules

Applications commonly register multiple modules together:

- `jackson-datatype-jsr310` for Java Time.
- `jackson-module-parameter-names` for parameter names.
- `jackson-module-kotlin` for Kotlin.
- `jackson-dataformat-*` for XML, CBOR, Smile, YAML, BSON, Avro.
- Application custom modules.

Benchmarks must keep these business modules identical between baseline and accelerated variants. If the baseline lacks `JavaTimeModule` while the Blackbird mapper includes it, the comparison is invalid.

Module registration order and how Jackson introspects annotations can influence certain extension points. Use the exact same registration order across variants, adding only the module under evaluation. Do not change naming strategies, features, or serializers between mappers.

## 16. Not Every Application Benefits

An accelerator module may bring no noticeable improvement when:

- Payloads consist mostly of scalars or custom serializers.
- Network/database time far exceeds Databind time.
- The mapper runs only a few times so startup cost dominates.
- Models rely on constructors/records or visibility paths the module does not optimize.
- The JVM JIT already effectively inlines simple accessors.
- Workloads are bound by allocation/GC or parsing rather than method access.
- The module adds class generation, linkage, or memory overhead.

A benchmark showing higher throughput alongside worse allocation and tail latency may be unsuitable for production. Decisions must rest on operational goals, not a single `ops/s` column.

## 17. Reading Benchmark Results Without Over-Interpreting

Example report table (not real measurements):

| Variant | JDK | Jackson line | Deserialize ops/s | Serialize ops/s | Allocation/op | Notes |
|---|---|---|---:|---:|---:|---|
| Baseline | 17 | 2.x | — | — | — | Mapper without accelerator module |
| Afterburner | 17 | 2.x | — | — | — | Afterburner registered only |
| Blackbird | 17 | 2.x | — | — | — | Blackbird registered only |

Fill in numbers from your application's own JMH runs. Do not treat improvement percentages from another article as a guaranteed expectation.

When reading results:

- Compare identical workloads and environments.
- Inspect variance across forks/iterations; large swings warrant investigation.
- Check confidence intervals or JMH-reported errors.
- Inspect allocation and GC, not only throughput.
- Run long enough to avoid conclusions from warmup or brief CPU boosts.
- Run multiple forks and repeat on stable machines/runners.
- Distinguish microbenchmarks from end-to-end load tests.

If gains are smaller than measurement noise or fail to move production p95/p99, the module's operational cost may not be justified.

## 18. Reproducing the Benchmark Environment

Every report should record:

| Component | Information to Record |
|---|---|
| JDK | Vendor, full version, build number |
| JVM flags | Heap, GC, module opens, compiler flags |
| Jackson | Core, Databind, annotations, module versions |
| Accelerator module | Exact artifact and version |
| OS/CPU | OS, architecture, CPU model/core count |
| Container | CPU quota, memory limit, throttling |
| Workload | Payload size, models, read/write ratio, concurrency |
| JMH | Version, warmup, measurement, forks, mode, profilers |
| Result | Throughput, latency, allocation, GC, error |

You can save JMH output in JSON:

```bash
java -jar target/benchmarks.jar -rf json -rff results-jdk17-blackbird.json
```

Filenames should reflect JDK, Jackson line, and module for comparison across upgrades. Never overwrite old results; keep the commit hash or build identifier of the benchmark source.

## 19. Evaluating in Containers and Production-Like Environments

Developer machines usually have uncapped CPUs unlike production containers. In Kubernetes/containers:

- CPU quotas can trigger throttling.
- Memory limits affect GC and heap sizing.
- CPU architecture may differ from local machines.
- Concurrency and request mix affect caches/JIT.
- Logging, compression, and networking can shift bottlenecks.

Run benchmarks on runners/containers configured close to production. Record CPU throttling and heap. If a module helps only on uncapped local machines and yields no gain inside containers, do not rely on local numbers for deployment decisions.

After microbenchmarking, run load tests against real endpoints or message consumers. Compare p50/p95/p99, CPU per request, allocation rate, GC pauses, and error rate. Ensure load tests mirror production payload distributions and concurrency.

## 20. Evaluating Modules by Operational Cost

An accelerator module is an additional dependency. Beyond speed, consider:

- Jackson/JDK compatibility and upgrade cadence.
- Warnings or restrictions on member access.
- Class loader and JPMS behavior.
- Native image/AOT support if used.
- Startup time and generated class count.
- Memory footprint and class metadata.
- Readability of stack traces and profiler output.
- Maintenance status, open issues, and module release cadence.
- Cost of testing across multiple runtimes.

If gains are just a few percent in microbenchmarks without improving service-level objectives, adding a dependency and compatibility matrix may not be worth it. If Databind workloads are heavy and gains are verified in production-like tests, the module can be worthwhile.

## 21. Creating Baseline and Accelerated Mappers Consistently

A factory method ensures mappers share identical settings aside from the module:

```java
public final class MapperVariants {

    public static ObjectMapper baseline() {
        return commonMapper();
    }

    public static ObjectMapper afterburner() {
        ObjectMapper mapper = commonMapper();
        mapper.registerModule(new AfterburnerModule());
        return mapper;
    }

    public static ObjectMapper blackbird() {
        ObjectMapper mapper = commonMapper();
        mapper.registerModule(new BlackbirdModule());
        return mapper;
    }

    private static ObjectMapper commonMapper() {
        ObjectMapper mapper = new ObjectMapper();
        // Register identical JavaTimeModule, custom modules, and features here.
        return mapper;
    }
}
```

For runtimes that do not support Blackbird, do not create benchmark classes referencing the module directly if the dependency cannot load on that JDK. Separate benchmark source sets/profiles or run only variants matching the JDK. Never catch `NoClassDefFoundError` and continue reporting that Blackbird was benchmarked.

Mappers must be created once, configured completely, and reused. Do not swap modules after serializer/deserializer caches are populated.

## 22. Checking Performance in Real Applications

Microbenchmarks compare isolated operations. To assess production benefit, determine what percentage of total request time sits inside Jackson.

For example, if a profiler shows JSON binding accounts for 8% of request CPU, even a module doubling binding speed reduces total CPU by at most a small fraction per Amdahl's law. If binding accounts for 60%, the module has much greater potential impact.

Measure:

- CPU time in parser/databind/accessors.
- Request latency p50/p95/p99.
- Throughput at identical CPU quota.
- Allocation rate and GC pauses.
- Error rate and correctness.
- Startup/cold start if relevant.

Do not enable a module solely from synthetic benchmarks of a single model. Confirm the endpoint or consumer actually has a matching bottleneck.

## 23. Jackson Upgrade and Module Re-Evaluation Process

Whenever upgrading Jackson major/minor versions or the JDK:

1. Record baseline performance on the currently running version.
2. Upgrade Jackson artifacts consistently via the BOM/release train.
3. Check release notes, migration notes, and module compatibility.
4. Build and run correctness tests before benchmarking.
5. Benchmark the new baseline without accelerator modules.
6. Benchmark each applicable module on the target JDK.
7. Compare cold start, steady state, throughput, latency, allocation, and GC.
8. Run production-like load tests.
9. Check warnings, JPMS, class loaders, and native-image behavior if relevant.
10. Keep the module only when measured gains are substantial enough without disproportionately raising operational risk.

Crucially, re-benchmark the baseline after every Jackson/JDK upgrade. Newer Jackson versions or newer JIT compilers may have already sped up standard binding paths; a module that helped on an older version may no longer make a difference.

## 24. Safe Rollout and Rollback Capability

When deciding to deploy a module to a service:

- Add the dependency via BOM and pin the release train.
- Build the configured mapper at startup.
- Run the regression suite across all critical models.
- Run a canary or phased rollout across instance groups if supported.
- Monitor CPU, latency, GC, startup, and mapping errors.
- Keep a clear configuration/build path back to the baseline.

Do not dynamically swap modules on a shared mapper per request. If production A/B testing is needed, deploy two instance groups with two builds/configs and compare metrics on equivalent traffic profiles.

On rollback, ensure the baseline mapper keeps the same JSON contract and compatible dependency set. An accelerator module must never be the sole carrier of custom behavior or business policy.

## 25. Common Mistakes When Evaluating Accelerator Modules

| Mistake | Consequence | Correct Approach |
|---|---|---|
| Choosing a module from old benchmarks | Different JDK, Jackson version, and models | Measure on actual runtime and payloads |
| Comparing modules across different Jackson versions | Fails to isolate module impact | Use the same release train for all variants |
| Registering Afterburner and Blackbird together | Unclear which module drove the effect | Benchmark each module independently |
| Creating mapper inside each benchmark op | Measures startup/cache creation instead of steady state | Create mapper in `@Setup` |
| Omitting JMH warmup/forks | JIT and noise make results unstable | Use warmup, measurement, and multiple forks |
| Measuring only one small POJO | Unrepresentative of workload | Use multiple realistic models/payloads |
| Measuring only throughput | Ignores allocation, GC, and tail latency | Measure multiple metrics and run load tests |
| Skipping correctness checks | Faster yet wrong mapping | Run the same regression suite on every mapper |
| Assuming Blackbird works on Java 8 | Runtime/build failures or incompatibility | Pick modules matching the JDK baseline |
| Assuming Afterburner always works on JPMS | Access warnings or errors on closed packages | Test class/module access on target runtime |
| Applying HotSpot results to Native Image | Wrong conclusions for AOT runtime | Benchmark the native executable separately |
| Failing to check dependency tree | Module/core/databind version mismatch | Use BOM and verify runtime classpath |
| Keeping a module despite zero production gain | Unnecessary dependency and maintenance matrix | Set a clear benefit threshold and decide with evidence |

## 26. Evaluation Report Template

A concise report should capture enough detail for another team to reproduce:

```text
Workload:
  - Model/payload:
  - Read/write ratio:
  - Payload size distribution:

Runtime:
  - JDK vendor/version:
  - OS/architecture:
  - JVM flags/GC:
  - Container CPU/memory limit:

Jackson:
  - Core:
  - Databind:
  - Annotations:
  - Other modules:

Variants:
  - Baseline:
  - Afterburner:
  - Blackbird:

JMH:
  - Version:
  - Warmup/measurement/forks:
  - Benchmark mode/profiler:

Results:
  - Throughput:
  - Latency:
  - Allocation/op:
  - GC:
  - Startup/cold start:

Correctness:
  - Regression tests:
  - Model types covered:
  - JPMS/native checks:

Decision:
  - Chosen variant:
  - Measured benefit:
  - Compatibility constraints:
  - Rollback path:
```

Do not fill in guessed numbers. Reports must state only measured numbers alongside environment, workload, and variance.

## 27. Pre-Selection Checklist

- [ ] Jackson Core, Databind, Annotations, and module use the same release train.
- [ ] Module version is supported by the deployed Jackson line.
- [ ] Production JDK vendor/version falls within the module's supported range.
- [ ] Blackbird is tested only on Java 9+.
- [ ] Afterburner bytecode/access behavior is verified on the target runtime.
- [ ] JPMS/class loader/native image checks are done if applicable.
- [ ] Baseline, Afterburner, and Blackbird share identical mapper configuration aside from the module.
- [ ] Each variant runs on a dedicated mapper without stacking modules.
- [ ] JMH includes warmup, measurement, and multiple forks.
- [ ] Benchmarks separate serialize, deserialize, and cold start.
- [ ] Payloads and models represent production.
- [ ] Throughput, latency, allocation, and GC are all measured.
- [ ] Regression tests confirm JSON contracts and object values.
- [ ] Load tests confirm end-to-end gains.
- [ ] Keep/drop decision rests on a clear benefit threshold.

## 28. Key Takeaways

Afterburner and Blackbird are options for optimizing certain property-access paths in Jackson Databind. Afterburner uses bytecode generation; Blackbird uses `MethodHandle` and is designed for Java 9 and later. Compatibility and effectiveness vary by Jackson release train, JDK, JPMS, class loader, model, and runtime environment. No module is automatically fastest for every application.

Align Jackson artifacts via BOM, check exact module versions, construct baseline and individual accelerator mappers independently, and benchmark with JMH on representative JDKs and payloads. Measure serialize/deserialize, cold start, throughput, latency, allocation, and GC; run a correctness suite before trusting numbers. For Native Image, containers, or runtimes with the module system, verify directly on the deployment environment. Retain an accelerator module only when measured gains in real workloads are large enough to justify dependency, compatibility, and operational costs.
