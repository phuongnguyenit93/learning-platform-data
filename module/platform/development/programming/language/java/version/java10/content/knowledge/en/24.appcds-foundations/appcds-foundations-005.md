# AppCDS: Distinguishing Class Metadata From Business Object State (Java 10+)

## 1. Core Conclusion

**Application Class-Data Sharing (AppCDS)**, introduced in **Java 10 via JEP 310**, helps the JVM **reuse class-related data** that has been processed and stored in an archive. That can reduce class loading work at startup and save memory when multiple Java processes share compatible archive pages.

AppCDS **is not** a mechanism to **persist/restore business data**. It does not automatically save shopping carts, orders, login states, account balances, sessions, or request counters from a previous run to reload in a subsequent run.

**Distinguish immediately with a small example:**

~~~java
final class Order {
    private String status = "NEW";

    void pay() {
        status = "PAID";
    }
}
~~~

- **Class metadata**: the class name `Order`, structure of field `status`, method signature `pay()`, bytecode information, and data helping the JVM load/link/execute the class.
- **Instance state**: the `status` value of **one specific `new Order()`**. Before calling `pay()`, it is `NEW`; after calling it, it is `PAID`.
- **Persistent business data**: order state **actively written by the application to a database or trusted data store**, which can then be recovered when the process terminates.

An `Order` class can be loaded from an AppCDS archive while many `Order` instances are still created and mutated **freshly** in each run.

## 2. CDS, AppCDS, and AOT Cache Used Today

| Name | Role | Limit to Remember |
| --- | --- | --- |
| **CDS** (*Class Data Sharing*) | Stores core class data and eligible classes in an archive, reused across compatible startups | Not a database |
| **AppCDS** (*Application CDS*) | Extends the CDS mechanism to include application/library class data | Does not automatically save all runtime instances |
| **AOT Cache** (JDK 24+) | Pre-prepared optimization artifact cache, including loaded/linked class data; in newer JDKs may also hold **selected heap objects** | Not a general business heap snapshot for all JVMs |

**Just enough history to apply correctly today:**

- Java 10: JEP 310 introduced **AppCDS** into OpenJDK/HotSpot.
- Subsequent JDKs expanded archive creation and usage capabilities; **dynamic CDS archive** remains a supported mechanism.
- JDK 24: JEP 483 introduced **Ahead-of-Time Class Loading & Linking** and AOT cache; the AOT direction continues evolving in newer JDKs.
- **Java SE 26** launcher documentation still describes CDS/AppCDS, `-XX:SharedArchiveFile`, and `-XX:ArchiveClassesAtExit`, alongside AOT cache.

**Important exception:** one should not claim "no CDS/AOT mechanism can ever contain heap objects." The AOT cache in modern HotSpot **can contain heap objects selected by the JVM for optimization**. That does not mean any `Order`, `Cart`, or `UserSession` being mutated by the application automatically becomes persistent business data. **This lesson draws the boundary of purpose and contract**: class/AOT artifacts are JVM optimization assets; business state must be managed by the application's data architecture.

## 3. What Is Class Metadata?

When a class file is loaded, the JVM must understand a suite of type information:

- Class name, package, superclass, interfaces.
- Field descriptors: name, type, access flags, and related structures.
- Constructor and method descriptors, signatures, and bytecode.
- Constant pool, symbolic references, and linking data.
- HotSpot internal information serving loading, verification, linking, and execution of the class.

Example:

~~~java
final class Product {
    private final String code;
    private int stock;

    Product(String code, int stock) {
        this.code = code;
        this.stock = stock;
    }

    int stock() {
        return stock;
    }
}
~~~

Whether the application creates one, one thousand, or one million `Product` instances, the **class definition** still describes the `code`, `stock` fields and methods above. AppCDS can store a **pre-prepared class representation** tailored to the HotSpot version to avoid repeating part of class loading work in subsequent JVMs.

Conversely:

~~~java
Product a = new Product("SKU-A", 10);
Product b = new Product("SKU-B", 50);
~~~

The values `SKU-A`, `10`, `SKU-B`, and `50` are **instance data**, not shared metadata of the `Product` class definition. `a.stock()` returning `10` and `b.stock()` returning `50` does not require two different class definitions.

### Is `Product.class` itself the entirety of metadata?

No. `Product.class` yields a `java.lang.Class<?>` object used with reflection:

~~~java
Class<Product> type = Product.class;
System.out.println(type.getSimpleName()); // Product
~~~

A `Class<?>` object **represents a type**, not a `Product` instance and not synonymous with all VM data stored for that type. In HotSpot, internal metadata may involve metaspace/CDS and other structures. Exact layout can change across JDKs; do not use a rigid internal memory diagram to infer object state persistence.

## 4. What Is Business Object State?

**Business state** comprises values generated or modified while the application runs:

~~~java
final class Order {
    private final String id;
    private String status;

    Order(String id) {
        this.id = id;
        this.status = "NEW";
    }

    void markPaid() {
        this.status = "PAID";
    }

    String status() {
        return status;
    }
}
~~~

~~~java
Order first = new Order("A-1");
Order second = new Order("B-2");

first.markPaid();

System.out.println(first.status());  // PAID
System.out.println(second.status()); // NEW
~~~

These are **two separate objects**, even though they share the same class metadata. One instance can change while the other remains unaffected.

Other examples:

- `Map<String, Order> orders` holding orders in application memory.
- `List<CartItem> cart` representing a shopping cart being processed.
- `UserSession session` holding login timestamp, current permissions, session expiration.
- `AtomicInteger activeConnections` storing connection count for a specific JVM.
- `ConcurrentHashMap<Key, Value> cache` holding application data computed at runtime.
- A `static int requestCount` variable incremented per request in a process.

None of these are **automatically** treated by AppCDS as "state to restore after restart" merely because their enclosing classes are archived.

## 5. Diagram Distinguishing Two JVMs Sharing an Archive

~~~text
             app.jsa (CDS archive)
         +-----------------------------+
         | Processed class data        |
         | Type information / metadata |
         +-----------------------------+
                    |         |
         memory-map |         | memory-map
                    v         v
          +---------------+ +---------------+
          | JVM process A | | JVM process B |
          |---------------| |---------------|
          | Class context | | Class context |
          | Heap A:       | | Heap B:       |
          |   Order A     | |   Order B     |
          |   session A   | |   session B   |
          |   cache A     | |   cache B     |
          | static vars A | | static vars B |
          +---------------+ +---------------+
                    |         |
                    v         v
         Database / external storage
         (only if app explicitly connects)
~~~

**What is shared:** pages containing **eligible class/archive data** can be mapped into multiple JVMs, helping the OS save physical memory for identical data.

**What is not automatically shared:** JVM A's mutable heap with JVM B's mutable heap. Two JVMs do not automatically share the same `Order` object just by running the same bytecode and the same archive file. Mutable `static` states also **do not become a machine-wide application memory region**.

Whatever an application genuinely needs to share across processes must be explicitly designed: database, shared cache, queue, external service, IPC, or an appropriate synchronization protocol.

## 6. `static` Fields Belong to a Class but Are Not Persistent AppCDS Data

A common misconception: "`static` is a property of the class, AppCDS stores class data, therefore AppCDS must save `static` values too."

Not true for **ordinary mutable static state**.

~~~java
final class RequestMetrics {
    private static int processed = 0;

    static int record() {
        return ++processed;
    }
}
~~~

Within **the same JVM**:

~~~java
System.out.println(RequestMetrics.record()); // 1
System.out.println(RequestMetrics.record()); // 2
~~~

If the JVM stops and the application restarts without a mechanism reading data from storage, the new process's `processed` field starts from the program's logical initial value. The first `record()` call will return `1`, **not `3` thanks to the archive**.

### Is `static final` different?

~~~java
static final String STATUS_NEW = "NEW";
static final java.util.Map<String, Order> ORDERS =
        new java.util.concurrent.ConcurrentHashMap<>();
~~~

`STATUS_NEW` is a constant. The JVM can optimize constant representations, and certain modern AOT mechanisms can cache eligible objects. However:

- `final` on `ORDERS` only prevents changing the **field reference**.
- `ORDERS.put(...)` still updates the contents of the mutable map.
- Entries added to the map at runtime are not automatically saved as an **order database** inside AppCDS.

**Concurrency note:** `static` also does not automatically guarantee thread safety within the same JVM. `processed++` can race if multiple threads update concurrently. Use atomics/locking when needed; AppCDS does not replace the Java Memory Model or synchronization primitives.

## 7. Which Data Actually Needs a Database or State Store?

| Requirement | AppCDS | Proper Design Approach |
| --- | --- | --- |
| Fast loading of application class metadata | Can assist | AppCDS/AOT cache |
| Reusing class data across multiple JVMs | Can assist | CDS archive + compatible configuration |
| Saving paid orders across restarts | Does not do this automatically | Database + transactions/persistence |
| Keeping user sessions across pod/JVM replacements | No | Session store or suitable token/session architecture |
| Synchronizing cache across multiple service instances | No | Distributed cache or shared data store |
| Restoring account balances | No | Transactional/ledger system with consistency guarantees |
| Coordinating two writers updating an order | No | Transactions, locks, optimistic versioning |
| Protecting data when a process is killed | No | Durable storage, recovery, idempotency |
| Improving application startup time | Goal of CDS/AOT | Measure and compare on real workloads |

Business-layer illustration:

~~~java
// Pseudocode: repository and orderId are application components.
Order order = repository.findById(orderId);
order.markPaid();
repository.save(order);
~~~

`repository.save(order)` here **is not a built-in standard API**: the application needs an actual implementation with commit and error handling. AppCDS does not replace it, even if classes `Order` or `Repository` are loaded from the archive.

**Architectural rule:** AppCDS solves **runtime code/class preparation cost**; persistence solves **data lifecycle**.

## 8. Conceptual AppCDS Mechanism

A typical workflow:

1. **Representative application run:** the JVM loads classes actually used during the observation/training phase.
2. **Archive preparation:** eligible class info is saved into `.jsa` or corresponding AOT artifacts.
3. **New JVM launch:** if compatible, the JVM uses pre-prepared data to avoid repeating part of class loading/processing steps.
4. **Normal application execution:** `main` and business logic operate on the new session's objects and data.
5. **Application restores state if needed:** queries databases, loads config, builds caches, initializes sessions... according to its own code.

An archive **is not a full-heap snapshot** at the end of a training run. That a training run transitioned an order to `PAID` does not cause every subsequent run to automatically see that order in its heap.

### Why can startup be faster?

Application classes often carry substantial bytecode/structural information for the JVM to prepare. With a valid archive, HotSpot can load part of the data in processed form, reducing repeated work and reducing duplicated metadata. Eligible read-only data pages can also be **physically shared** by the OS across JVMs.

However, the JVM still needs to execute other runtime work such as allocating business heap, starting threads, configuring services, or connecting to databases. Effectiveness depends on the application, JDK, and OS cache state.

## 9. Runnable Java Program: Same Class, Fresh State in Each JVM

Save the file **`AppCdsBoundaryDemo.java`**:

~~~java
public final class AppCdsBoundaryDemo {

    // Mutable static variable of the running JVM.
    private static int processRequestCount = 0;

    static final class Order {
        private String status;

        Order(String status) {
            this.status = status;
        }

        String status() {
            return status;
        }

        void markPaid() {
            status = "PAID";
        }
    }

    public static void main(String[] args) {
        // Class information; not order state.
        System.out.println("class="
                + Order.class.getSimpleName());

        // Current process state.
        System.out.println("requestCount="
                + ++processRequestCount);

        // Fresh business instance.
        Order order = new Order("NEW");

        System.out.println("orderBefore="
                + order.status());

        order.markPaid();

        System.out.println("orderAfter="
                + order.status());

        // Two ways of checking the same type within this JVM.
        System.out.println("orderClassSame="
                + (order.getClass() == Order.class));
    }
}
~~~

Compile and run with **JDK 17+**:

~~~bash
javac AppCdsBoundaryDemo.java
java AppCdsBoundaryDemo
~~~

**Program `stdout`:**

~~~text
class=Order
requestCount=1
orderBefore=NEW
orderAfter=PAID
orderClassSame=true
~~~

If you invoke `java AppCdsBoundaryDemo` a **second time**, the output is still those exact five lines. That is a **new JVM**: `processRequestCount` does not continue from 1 to 2 and a new `Order` starts at `NEW`.

### Why is `orderClassSame=true`?

`order.getClass() == Order.class` is true within the same JVM because both expressions refer to the same class definition. This result **does not** mean two JVMs share the same object, or prove that class `Order` was loaded from the archive. You must inspect class loading logs when checking archive usage.

### Does object creation order matter?

In `main`, `new Order("NEW")` executes **every time**. The `markPaid()` method only updates the newly created object. Metadata of `Order` can be reused from the archive, while instance instantiation retains normal Java semantics.

## 10. Creating a `.jsa` Archive With Still-Supported Options

**Dynamic CDS archive** is a convenient method on current JDKs. The commands here illustrate using **JDK 17+**; do not claim every dynamic archive step was available identically in the original Java 10 release.

### Step A: package classes into a JAR

From the directory containing the source:

~~~bash
javac AppCdsBoundaryDemo.java
jar --create --file app.jar AppCdsBoundaryDemo.class 'AppCdsBoundaryDemo$Order.class'
~~~

The nested class `Order` produces `AppCdsBoundaryDemo$Order.class`. Single quotes in the command above suit **bash, zsh, and PowerShell**, preventing the shell from expanding `$`. For **Windows cmd.exe**, use double quotes:

~~~text
jar --create --file app.jar AppCdsBoundaryDemo.class "AppCdsBoundaryDemo$Order.class"
~~~

**Why a JAR?** Current Java launcher documentation imposes specific requirements on CDS classpath/module path; for instance, **non-empty directories** in the classpath can make an AppCDS archive ineligible. Packaging into a JAR keeps the example aligned with real-world workflows.

### Step B: training run and create dynamic archive

~~~bash
java -XX:ArchiveClassesAtExit=app.jsa -cp app.jar AppCdsBoundaryDemo
~~~

During this run, the JVM executes the program and creates archive `app.jsa` on clean exit, if configuration permits.

**Application `stdout`:**

~~~text
class=Order
requestCount=1
orderBefore=NEW
orderAfter=PAID
orderClassSame=true
~~~

Then verify the `app.jsa` file exists. However, **the file existing does not automatically prove every application class is loaded from the archive in every subsequent run**.

### Step C: new JVM running with the archive

~~~bash
java -XX:SharedArchiveFile=app.jsa -cp app.jar AppCdsBoundaryDemo
~~~

**Application `stdout`:**

~~~text
class=Order
requestCount=1
orderBefore=NEW
orderAfter=PAID
orderClassSame=true
~~~

Even though the JVM may use archived classes, **runtime state is still initialized per code**. Each run creates `Order("NEW")`, then transitions it to `PAID` within that same process.

### Step D: disable CDS to compare behavior

~~~bash
java -Xshare:off -cp app.jar AppCdsBoundaryDemo
~~~

**Application `stdout`:**

~~~text
class=Order
requestCount=1
orderBefore=NEW
orderAfter=PAID
orderClassSame=true
~~~

**Actual verification:** these steps were run on **JDK 24**; archive `app.jsa` was created, and all three ways of running produced the exact output above.

**Do not infer from identical output that CDS is useless.** AppCDS optimizes **class data loading time and footprint**; it is not designed to alter business logic. Performance and archive verification use different methods.

## 11. Verifying the Archive Using JVM Logs

To find out whether the JVM actually uses the archive:

~~~bash
java -Xlog:cds=info -XX:SharedArchiveFile=app.jsa -cp app.jar AppCdsBoundaryDemo
~~~

Or view the loading source of each class:

~~~bash
java -Xlog:class+load=info -XX:SharedArchiveFile=app.jsa -cp app.jar AppCdsBoundaryDemo
~~~

A line like:

~~~text
[info][class,load] java.lang.Object source: shared objects file
~~~

shows that class was loaded from the shared archive. Similar lines can appear for archived **application classes**, depending on the JDK and run conditions.

**That is an illustrative log format**, not fixed stdout: timestamps, class names, class sources, and archive usage degree can vary. If automated testing is needed, filter by class name and the phrase `shared objects file` in actual logs, while accommodating different diagnostic lines across JDKs.

### Three distinct kinds of evidence

| Check | What Does It Prove? |
| --- | --- |
| File `app.jsa` created | An archive was created |
| Log records class source from shared archive | Class data of that class was used from the archive |
| Order output still `NEW → PAID` | Business state runs according to normal code |
| Measured startup is faster | Optimization yields a benefit on the measured workload |
| JVM B does not see JVM A's state | Two processes do not automatically share mutable business state via CDS |

Do not use `orderClassSame=true` or the mere existence of a `.jsa` file as a substitute for checking archive logs.

## 12. The Truth About Heap Objects in Modern AOT

This is an important section to avoid learning outdated information.

**Java SE 26** documentation describes the **AOT cache**, introduced in JDK 24, as capable of containing **Java classes and heap objects**. Some earlier HotSpot mechanisms also utilized selectively archived heap data.

Therefore:

- **True:** classic AppCDS primarily aims to **share class-related metadata and structures**.
- **True:** current AOT optimizations can cache **eligible heap objects**, per JVM rules.
- **False:** "Every `new` application object will automatically be saved in the archive."
- **False:** "One JVM run can modify another JVM's business state via AppCDS."
- **False:** "AOT cache means a database snapshot or serialization of the entire heap."
- **Too absolute:** "HotSpot never has any archived heap objects."

Consider purpose: the JVM can keep immutable/selective data to reduce startup work; meanwhile balances, orders, sessions, and transactions require **data lifecycles, update rules, commits, and recovery** designed by the application.

**If in a newer HotSpot release the AOT mechanism stores additional object kinds**, that does not implicitly alter the business contract. The application still must not rely on the archive as the source of truth for mutable data.

## 13. Ensuring Correctness, Security, and Archive Lifecycle

### Compatibility controls

A CDS/AOT archive is tied to the environment that created it. Changes that can prevent the cache from being used:

- Incompatible JDK/runtime build.
- Classpath or a JAR used at archive creation time changed.
- Module path, JVM options, or other class-loading conditions do not match.
- Different platform/architecture for newer AOT caches.

For CDS archives, **`-XX:SharedArchiveFile`** specifies the file. An option that can create a dynamic archive is **`-XX:ArchiveClassesAtExit`**. For JDK 24+ AOT cache, launcher docs provide options such as **`-XX:AOTCache`** and **`-XX:AOTMode`**. Do not mix the two workflows arbitrarily; choose based on JDK, application, and current documentation.

### `-Xshare` modes

| Option | Purpose |
| --- | --- |
| `-Xshare:auto` | Uses shared archive when possible; allows fallback |
| `-Xshare:off` | Disables CDS, useful for measurement/investigation |
| `-Xshare:on` | Requires using CDS; can fail startup if archive is unusable |

Oracle documentation states **`-Xshare:on` is for testing**, and should not be forced indiscriminately in production. Applications must still start safely when the optimization is unavailable.

### Protecting archive files

`.jsa`/AOT cache files are **JVM-related execution artifacts**, and should not be left editable by unauthorized parties. Control build origin, write permissions, and deployment workflow, especially when multiple processes share an archive.

**Do not place personal data or business secrets in an archive under the mistaken belief it is a secure config store.** Nor does an archive replace data encryption or database access controls.

## 14. Performance: Benefits and Limits

AppCDS can help when an application loads many classes and multiple JVMs share the archive. However, do not promise a fixed speedup figure:

- The number of classes actually archived may be smaller than total classes in the application.
- HotSpot still allocates objects, performs GC, connects to networks/databases, and initializes services.
- Some archive memory pages are mapped shared, yet each JVM's heap remains private.
- When measuring per-process RSS, shared mapped pages can make interpreting total RAM harder; on supported systems, PSS or multi-process totals may be more useful.
- An incompatible archive may be skipped or cause application failure depending on configured mode.

**Recommended measurement process:**

1. Keep JDK, machine, classpath, parameter set, and workload identical.
2. Compare startup with matching CDS against `-Xshare:off` configuration.
3. Measure startup from launch to the **ready-to-serve-requests milestone**, not just loading a single class.
4. Check CDS/class loading logs to confirm the archive was genuinely used.
5. Measure footprint accounting for shared pages and multiple JVMs.
6. Feed experimental results into deployment decisions; do not assume "enabling CDS improves all performance."

**Two things can both be true:** AppCDS makes startup faster, **and** order state is still created fresh from `NEW`. The first is a JVM optimization; the second is business semantics.

## 15. Application Design Scenarios

### A. Order microservice running multiple replicas

Replicas running the same JAR build can use a compatible CDS/AOT archive to reduce class loading overhead. Yet each replica's `Order` instances, map caches, and request counts remain independent.

To let all replicas see an order's `PAID` status, you must write the state to a **shared database** and define consistent read mechanics.

### B. Price data cache in RAM

A `ConcurrentHashMap<String, Price>` holds data after queries. On JVM restart, the cache needs to be **rebuilt** or have a separate cache persistence mechanism. AppCDS does not automatically remember recently accessed prices.

If the system uses a distributed cache, data can be shared because of the **distributed cache**, not because of a class archive.

### C. Request counter

`static int requestCount` only represents a runtime variable within a process. To count total requests across multiple replicas, use a monitoring/metrics service, storage, or an aggregation protocol.

Even within one JVM, if multiple threads increment the variable concurrently, use thread-safe primitives like `AtomicLong` or proper metrics tools. CDS does not solve race conditions.

### D. Session recovery

Login sessions require designing token/session lifecycles, timeouts, locking, and authentication. Never treat "same application, same archive" as a reason a user logged into replica A will automatically be recognized on replica B.

### E. Starting Spring or large frameworks

Frameworks can load very many classes; CDS/AOT optimizations can be helpful. However, building the dependency injection graph, reading secrets, connecting to DB, loading configs, creating bean state, and checking schemas remain **runtime steps** with their own contracts. A framework may provide its own AOT processing, yet that does not replace business persistence.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Archiving a class means archiving all instances." | Class metadata and individual object state are two different things. |
| "`static` belongs to the class so it gets saved across restarts." | Mutable `static` does not automatically become persistent data. |
| "Two JVMs using `app.jsa` share a single `HashMap`." | Heaps are separate; CDS creates no shared mutable map. |
| "`Order.class` is an actual order." | It is the type representation; `new Order()` creates an instance. |
| "The training run paid an order, so next time the order must be `PAID`." | Archives do not record transaction state. |
| "Having an archive file guarantees all classes come from it." | Logs and compatibility checks are required. |
| "CDS replaces databases/serialization." | CDS optimizes class loading; it has no transactions or business persistence. |
| "CDS shares the entire mutable heap across JVMs." | Sharing metadata/selected artifacts does not mean sharing business state. |
| "CDS/AOT never contains heap objects." | Modern AOT caches can contain selected heap objects. |
| "`-Xshare:on` fits every production setup." | This option can cause JVM startup failure; Oracle recommends testing only. |
| "Output running with CDS must differ from without CDS." | Correct business semantics must stay identical; performance may differ. |
| "Enabling CDS automatically fixes race conditions." | Synchronization across threads is a separate concern. |
| "Changing JDK/JAR does not affect the archive." | Archives have compatibility constraints and may need regeneration. |
| "CDS makes every program twice as fast." | Benefits depend on application, JDK, and environment; must measure. |

## 17. Self-Check Knowledge

**Question 1.** Class `Product` has field `int stock`. What metadata can be shared?

**Answer:** `Product` class structure, `stock` field descriptor, methods/bytecode... are class-related data. The value `stock=20` of an instance is runtime data.

**Question 2.** Training run creates `Order("NEW")`, calls `markPaid()`, and produces `app.jsa`. Next run creates `new Order("NEW")` again; what is the value before `markPaid()`?

**Answer:** `NEW`. A new object receives state from its constructor, without restoring mutable orders from the archive.

**Question 3.** One JVM increments `static int count` to 100 and stops. Does a new JVM running the same JAR and archive start with count=100?

**Answer:** Not automatically. If code initializes `count=0` and does not load from persistence, the new runtime value starts at 0.

**Question 4.** Two JVMs share an AppCDS archive. JVM A modifies a `Map` in heap. Does JVM B automatically see the change?

**Answer:** Not via AppCDS. An application data communication/recovery/sharing mechanism must be used.

**Question 5.** If an archive contains classes, is it guaranteed to contain zero heap objects?

**Answer:** Cannot be stated absolutely for modern AOT/CDS; newer JDKs have selected archived heap objects. However, the archive **does not** automatically contain arbitrary mutable business state.

**Question 6.** How do you confirm a class was loaded from the archive?

**Answer:** Inspect `-Xlog:class+load=info` or CDS diagnostics. A line `source: shared objects file` for the corresponding class is evidence class data was loaded from the archive.

**Question 7.** Does AppCDS prevent losing orders when a JVM is killed?

**Answer:** No. Persistence with transaction/commit handling, recovery, and consistency measures are needed.

**Question 8.** Is getting identical `stdout` with and without CDS a test error?

**Answer:** No. That is the right expectation for business logic; CDS effectiveness must be measured separately for startup/memory.

**Question 9.** Does mutable static state inside a single JVM require thread safety?

**Answer:** Yes, if multiple threads access it in a pattern where races can occur. AppCDS does not automatically lock or synchronize variables.

**Question 10.** Can a `.jsa` file be carried over to a different JDK version and used unconditionally?

**Answer:** No. Archive compatibility depends on JDK/build and various options/classpath; it must be verified or regenerated per deployed runtime documentation.

## 18. Design Checklist for Doing It Right

**JVM optimization part:**

- Identify JDK version, current CDS/AppCDS or AOT cache choice.
- Build archive/cache with compatible app/JDK/config.
- Verify class data is used from the archive at startup.
- Measure startup and footprint on real workloads.
- Allow fallback when the archive cannot be used, except in intentional test suites.

**Business part:**

- Identify durable data sources: appropriate database/event store/object storage.
- Distinguish in-memory state from committed data.
- Design recovery mechanisms when the JVM restarts.
- Design communication across multiple replicas/processes.
- Verify concurrent writes, transactions, idempotency, retries, and security.
- Do not place transaction state inside AppCDS expectations.

## 19. Conclusions and Official Sources

- **AppCDS since Java 10 (JEP 310)** extends **Class Data Sharing** optimizations to application classes; the targets are startup and class-data footprint.
- **Class metadata** describes type, methods, fields, bytecode, and related VM data; it differs from **the state of each instance**.
- Mutable `static` **does not automatically become persistent data across restarts**. Two JVMs using the same archive **do not automatically share mutable business state**.
- **Selected archived heap objects** exist in some newer AOT/CDS mechanisms; that **does not turn the archive into a database or business snapshot**.
- Demos creating `app.jsa`, running with `-XX:SharedArchiveFile` and `-Xshare:off` confirmed identical application behavior on JDK 24.
- When needing to recover orders, carts, sessions, or counters, **separate application persistence and synchronization** are required.

**Valid official documentation:**

1. [Oracle Java SE 26 — java launcher: Application Class Data Sharing](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html#application-class-data-sharing) — CDS archive, create/read commands, classpath restrictions, logs.
2. [Oracle Java SE 26 — java launcher: Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html#ahead-of-time-cache) — AOT cache from JDK 24 and artifacts containing selected classes/heap objects.
3. [Oracle Java SE 25 — Class Data Sharing](https://docs.oracle.com/en/java/javase/25/vm/class-data-sharing.html) — metadata sharing and memory mapping across JVMs.
4. [OpenJDK JEP 310 — Application Class-Data Sharing](https://openjdk.org/jeps/310) — origin of AppCDS in Java 10.
5. [OpenJDK JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483) — AOT class loading/linking and JDK 24.
6. [dev.java — CDS and AppCDS](https://dev.java/learn/jvm/cps-appcds/) — official guide for Java learners.