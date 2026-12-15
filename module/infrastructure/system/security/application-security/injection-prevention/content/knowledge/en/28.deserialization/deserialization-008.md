# Java Serialization: Mechanisms, Deserialization Risks, and Trust-Boundary Defenses

## 1. What Is Java Serialization?

**Java serialization** is the Java platform mechanism for converting **the state of an object graph** into a sequential data form (*serialized stream*) and restoring objects from that stream. The traditional native mechanism uses `java.io.ObjectOutputStream` for writing and `java.io.ObjectInputStream` for reading; serialized classes ordinarily implement `java.io.Serializable`, or `java.io.Externalizable` when controlling state reading/writing manually.

In the **Injection Prevention** module, the critical issue is not merely "reading a file format." Unlike many pure data parsers, **Java native deserialization can trigger code from classes already available in the runtime** during object instantiation/restoration. If an attacker can influence serialized bytes, untrusted input can **choose the graph structure, object types, and callbacks** executed, violating the assumption that the stream holds only data.

Example with a legitimate purpose:

```java
import java.io.ByteArrayOutputStream;
import java.io.ObjectOutputStream;
import java.io.Serializable;

record Note(String title, String body) implements Serializable {
    private static final long serialVersionUID = 1L;
}

class WriterExample {
    static byte[] encode(Note note) throws Exception {
        var bytes = new ByteArrayOutputStream();
        try (var output = new ObjectOutputStream(bytes)) {
            output.writeObject(note);
        }
        return bytes.toByteArray();
    }
}
```

`Note` is a very simple object, yet the Java serialization format **is not a neutral schema like JSON**. The receiving software must understand the corresponding classes and serialization rules. Calling `readObject()` on a stream from an untrusted source is a **top-priority security review point**.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain `Serializable`, `Externalizable`, `ObjectOutputStream`, `ObjectInputStream`, and object graphs.
2. Distinguish stream headers, class descriptors, field values, and serialization callbacks.
3. Identify the **untrusted bytes -> object construction / callback execution** boundary and why gadget chains can arise.
4. Distinguish **deserialization RCE**, business-logic injection, DoS, integrity flaws, and **mass assignment** without conflating them.
5. Understand the roles and limitations of `ObjectInputFilter`, JEP 290, and JEP 415 in supporting Java environments.
6. Design priority mitigations that **avoid deserializing native Java object streams from clients**, replacing them with DTOs/schemas and plain data where appropriate.
7. Write negative tests for invalid streams, unpermitted classes, deep/large graphs, version mismatches, and object-level permission checks.

## 2. Why Does Java Serialization Differ from Ordinary Data Parsing?

With an ordinary JSON request:

```json
{
  "orderId": "order-42",
  "quantity": 2
}
```

the application can pick **a fixed DTO**, parse primitive fields, validate types/ranges, and apply business policies. In Java native serialization, streams carry **class descriptors**, reference handles, arrays, objects, and linked graphs. `ObjectInputStream` interacts with **class definitions on the classpath/module path**, rather than simply building a map from JSON.

Differences in attack surface:

| Aspect | DTO/JSON with Concrete Target Type | Native Java Object Serialization |
| --- | --- | --- |
| Format | Structured data independent of Java class metadata | Java serialization stream coupled to class descriptors |
| Mapping | Application chooses target schema/type | Stream participates in describing graphs and classes to resolve |
| Read behavior | Parser/library + constructors/setters per config | `readObject`, `readResolve`, `readExternal`, and other hooks may be called |
| Classpath dependency | Needs DTO / mapper classes | Risk shifts with classes/gadgets present in runtime |
| Data limits | Schema, length/depth/size enforceable in parser | Requires object filters, graph limits, and stream controls |
| Remaining risks | Polymorphic typing, setters, mass assignment, resource limits | Gadget chains, lifecycle callbacks, DoS, invariant violations |

**Never conclude JSON deserialization is always harmless.** Jackson default typing, uncontrolled polymorphic deserialization, or side-effecting setters can still be dangerous. The difference lies in **the format and control over class instantiation**; when receiving external data, fixed-schema DTOs are typically far easier to audit than native object graphs.

## 3. `Serializable`, `Externalizable`, and Object Graphs

### `Serializable`: Marking a Class as Serializable

`java.io.Serializable` is a **marker interface** requiring no methods. An object implementing it can be written via `ObjectOutputStream` provided the graph contains suitably serializable components.

```java
import java.io.Serializable;

public final class UserPreferences implements Serializable {
    private static final long serialVersionUID = 1L;

    private final String language;
    private final boolean emailNotifications;

    public UserPreferences(String language, boolean emailNotifications) {
        this.language = language;
        this.emailNotifications = emailNotifications;
    }

    public String language() {
        return language;
    }
}
```

**Do not assume a `Serializable` class's public constructor is always invoked when restoring from a stream.** In native deserialization, the runtime has a distinct object-reconstruction mechanism; the no-arg constructor of the **first non-Serializable superclass** is called per protocol rules, while constructors of `Serializable` classes themselves typically do not run like normal object creation.

This has a critical consequence: if an invariant is checked only in the constructor, **deserialization may fail to re-enforce that invariant**. Classes may need appropriate validation inside `readObject` or use the serialization proxy pattern; however, **never treat callbacks as sufficient to safely accept untrusted object streams**.

### `Externalizable`: Class Reads and Writes Its Own Data

`Externalizable` extends `Serializable` and requires `writeExternal(ObjectOutput)` / `readExternal(ObjectInput)`. During valid native deserialization of an `Externalizable` class, the runtime typically invokes the **public no-argument constructor** and then calls `readExternal`.

```java
import java.io.Externalizable;
import java.io.IOException;
import java.io.ObjectInput;
import java.io.ObjectOutput;

public class SmallCounter implements Externalizable {
    private static final long serialVersionUID = 1L;
    private int count;

    public SmallCounter() { }

    public SmallCounter(int count) {
        this.count = count;
    }

    @Override
    public void writeExternal(ObjectOutput out) throws IOException {
        out.writeInt(count);
    }

    @Override
    public void readExternal(ObjectInput in) throws IOException {
        int value = in.readInt();
        if (value < 0 || value > 1000) {
            throw new IOException("INVALID_COUNT");
        }
        count = value;
    }
}
```

The example illustrates validation within a class's custom format. **Do not accept client streams merely because `readExternal` checks ranges**: callback code still executes, nested objects can still be restored, and other classes on the classpath can still expose attack surfaces.

### Object Graphs and Cyclic References

A serialized stream does not store only **a single flat object**. One object can reference collections, nested DTOs, arrays, the same object via multiple paths, or cyclic graphs. Java serialization supports **reference handles** to restore reference relationships; this makes bounding **depth, reference counts, object/array counts, and total bytes** more important than a check like "file smaller than X KB."

## 4. Stream Format: Identification and Limits of Inferring from Magic Bytes

A conventionally created native Java object stream starts with a stream header containing the bytes:

```text
AC ED 00 05
```

Here `AC ED` is the magic value and `00 05` is the version of the traditional serialization stream protocol. Subsequent bytes can include tokens like class descriptors, strings, objects, arrays, references, block data, and format-compliant structures.

**Never treat magic bytes as a safety certificate or source authentication.** Two distinct aspects:

- **Format detection:** a file starting with `AC ED 00 05` suggests it is a Java serialization stream.
- **Trust/authentication:** nothing in those four bytes proves the stream came from a trusted service, has a safe class graph, or belongs to a valid tenant.

Input with a valid header may be corrupted, class-version incompatible, or contain an out-of-policy object graph. Conversely, lacking this header does not prove an application never uses Java serialization; content may be wrapped, compressed, or carried inside another protocol.

### Native Serialization Should Not Be the Default Interchange Protocol

Especially on public APIs, native Java serialization is typically **harder to version and audit** than DTO schemas decoupled from the Java classpath. In new systems, prefer explicit-contract formats such as JSON, CBOR, Protocol Buffers, or Avro where suitable, with properly configured parsers and limits.

## 5. Trust Boundary During Deserialization: Where Data Can Trigger Behavior

A request received from the network, message broker, or file import starts as **bytes**. When fed into `ObjectInputStream`, the runtime may resolve classes, instantiate objects, invoke lifecycle callbacks, and wire graph references.

```mermaid
flowchart TD
    A["HTTP / queue / cache / file / DB bytes"] --> B["Byte limits + provenance verification"]
    B --> C{"Native ObjectInputStream?"}
    C -->|"Yes"| D["Resolve classes / graph / callbacks"]
    D --> E["Potential side effects before object validation"]
    E --> F["Business authorization still required"]
    C -->|"No: DTO parser"| G["Fixed schema + type/size validation"]
    G --> H["Business validation + authorization"]
    H --> I["Use structured API"]
    D -.-> J["ObjectInputFilter + class/depth/refs/bytes limits"]
```

### Why Checking Type After `readObject` Can Be Too Late

```java
Object value = input.readObject();
if (!(value instanceof OrderMessage)) {
    throw new IllegalArgumentException("WRONG_TYPE");
}
```

Checking `instanceof` **after** `readObject()` verifies the returned root object's type. Yet **graph restoration has already taken place**, including potential execution of callbacks on classes inside the stream beforehand. That is why "deserialize first, check class afterward" **is insufficient as a defensive measure**.

Earlier defensive layers must constrain **the class graph before/while it is restored**, and the preferred option is **keeping untrusted input out of native deserializers altogether**.

## 6. Serialization Callbacks and Execution Hooks

Related mechanisms frequently encountered in Java deserialization reviews:

| Mechanism | Legitimate Role | Why It Needs Review |
| --- | --- | --- |
| Private `readObject(ObjectInputStream)` | Customize reading `Serializable` state | Can contain logic executed during deserialization |
| Private `writeObject(ObjectOutputStream)` | Customize writing state | Can write abnormal/sensitive data |
| `readResolve()` | Replace deserialized object per serialization rules | Can cause side effects and alter semantics |
| `writeReplace()` | Substitute object representation prior to serialization | Can produce an unexpected class in the stream |
| `readExternal(ObjectInput)` | Restore `Externalizable` state | Application code invoked during reading |
| `readObjectNoData()` | Handle missing superclass data under specific conditions | Can initialize state outside constructors |
| `ObjectInputValidation.validateObject()` | Validate graph after restoration steps | Not a barrier ahead of all callbacks |
| `ObjectInputStream.resolveClass()/resolveProxyClass()` | Resolve class descriptors/proxy classes | Can widen class selection if misconfigured |

### Example Callback Self-Checking an Invariant

```java
import java.io.IOException;
import java.io.InvalidObjectException;
import java.io.ObjectInputStream;
import java.io.Serializable;

public final class PositiveLimit implements Serializable {
    private static final long serialVersionUID = 1L;
    private int limit;

    public PositiveLimit(int limit) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("INVALID_LIMIT");
        }
        this.limit = limit;
    }

    private void readObject(ObjectInputStream in)
            throws IOException, ClassNotFoundException {
        in.defaultReadObject();
        if (limit < 1 || limit > 100) {
            throw new InvalidObjectException("INVALID_LIMIT");
        }
    }
}
```

This check helps **maintain invariants of a restored class** in systems already accepting native serialization. However, **it runs during deserialization** and does not prevent other classes in the graph from executing earlier. Never turn a validating `readObject` into a justification for accepting object streams from the Internet.

## 7. Gadget Chains: When the Classpath Becomes Part of the Attack Surface

In deserialization, a **gadget** is an existing piece of behavior in a class/method that, when triggered via object structure and callbacks, can contribute to unintended effects. A **gadget chain** combines behaviors so that the graph and deserialization interactions reach a sensitive sink.

Key point: a serialized stream does not need to carry **new Java code**. It can control **data and relationships among classes the application already has**. When libraries or the application contain classes with complex callbacks/setters/comparators/collection behaviors, object-graph behavior can become unpredictable.

### Conditions Required for Real Risk

| Condition | Must Verify |
| --- | --- |
| Stream source is controllable | Does an attacker control raw bytes or a record serialized later? |
| Native deserialize sink exists | `ObjectInputStream.readObject` or framework/transport equivalent? |
| Suitable classes/gadgets exist | Which exact classes and versions are on the classpath? |
| Filter lets graph pass | Which `ObjectInputFilter`, global/filter factory, and stream limits apply? |
| Impactful callbacks/sinks exist | Which callbacks run during deserialization, with what side effects? |
| Execution privileges | What filesystem/network/DB permissions does the process hold? |
| Topology | Does the stream traverse caches, brokers, app servers, or native connectors? |

You cannot declare an application **guaranteed RCE** simply because it calls `readObject()`. Impact depends on classpath, configuration, attacker-controlled data, runtime, and process privileges. Conversely, **do not relax simply because the final root object is cast to a DTO** — prior effects may already have run.

### Impact Categories

- **Remote Code Execution (RCE):** under certain conditions, a gadget chain can trigger sensitive execution with the process's privileges.
- **Denial of Service (DoS):** deep graphs, excessive references, large arrays, or complex structures exhausting CPU/heap/stack.
- **Integrity violation:** invalid state or object graphs breaking business invariants.
- **Data exposure:** callbacks/services processing out-of-scope data.
- **Unexpected network/file operations:** class behaviors interacting with filesystems or outbound networks when triggered.

**Scope note for this lesson:** To learn defense, you do not need to craft payloads targeting specific libraries or run OS commands. Better proof in a safe lab is confirming **untrusted input is never deserialized**, out-of-allowlist classes are rejected, and test callbacks never run.

## 8. Why "Signed," "Compressed," or "Stored in DB" Is Still Not Enough

Processing layers can help one aspect without solving the whole problem:

| Measure | What It Can Protect | Does Not Solve By Itself |
| --- | --- | --- |
| TLS | Channel confidentiality and peer identity per config | Unsafe graphs/callbacks from an authenticated or compromised peer |
| MAC/signature | Verifies byte integrity and origin when keys/processes are sound | Whether trusted senders build dangerous objects or mistakenly sign attacker-controlled data |
| Base64 | Represents bytes as text | **Not** security encryption or validation |
| GZIP/ZIP compression | Reduces storage/wire size | Does not make class graphs safe; adds decompression bomb risk |
| Database/cache | Persists streams | Does not elevate initial input trust |
| Antivirus/WAF | Supplemental detection/protection layers | Does not replace class allowlists and removing native deserialization at boundaries |
| `serialVersionUID` | Assists class compatibility during serialization | Not an identity check, MAC, or safety proof |
| Final root-type cast | Checks object type after reading | Does not stop side effects during graph reading |

**The decisive factor is trust provenance and action authority**, not the container holding bytes. An internal broker may carry messages from multiple users/services, and a cache may hold data shaped by earlier requests.

## 9. Commonly Overlooked Sources of Java Native Serialization

When auditing, do not search only for HTTP endpoints accepting `application/x-java-serialized-object`. Serialized bytes can travel through many systems:

1. **Java RMI:** remote method invocation relying on specific serialization/marshalling mechanisms; risk depends on interfaces and runtime classes.
2. **JMX/remoting/management endpoints:** management methods or adapters may accept serialized objects; restrict network/admin access tightly.
3. **JMS `ObjectMessage`:** sends serializable objects through brokers; some consumers/providers have dedicated class-allowlist policies.
4. **Distributed session replication:** application/servlet containers may serialize state for session failover.
5. **Caches:** Redis or cache frameworks may store Java object bytes using default serializers.
6. **Persistent blobs:** BLOB columns holding serialized streams from older application versions.
7. **File import/migration:** reading `.ser` dumps from customers or backups.
8. **Legacy RPC/websockets:** transports not using HTTP object MIME types yet calling `readObject` internally.
9. **Spring/Java ecosystem libraries:** certain serializers/caches/message converters can select Java serialization via configuration.
10. **Tests or admin tools:** internal utilities reading "trusted" files from user-writable locations.

### "Inside the Internal Network" Does Not Make Bytes Trusted

An internal broker may have a compromised producer, shared queue, or overly broad service account. When a consumer uses native deserialization, **the consumer bears risk** proportional to its own classpath and privileges. Producer permissions, message schemas, network segmentation, and filters only help if enforced **on the real execution path**.

### `ObjectMessage` and Provider Policies

Some JMS implementations support allowlisting/whitelisting **packages/classes** permitted for deserialization on `ObjectMessage`. APIs and config names vary by provider/version. Never assume "JMS has broker authentication" means object graphs are safe. Inspect **consumer code** and class-filter behavior; if object graphs are unneeded, prefer `TextMessage`/`BytesMessage` carrying explicit DTO formats.

### Session Serialization

If an object is placed into a session and the container serializes it for failover, risks can arise if session data/stores are tampered with or the deserializer encounters unexpected graphs. Never store arbitrary user-controlled Java objects in sessions; keep session state small with controlled types, permissions, and lifecycles.

## 10. What to Search When Reviewing `ObjectInputStream` Usage

Useful search terms when auditing a codebase:

```text
new ObjectInputStream(...)
readObject()
readUnshared()
ObjectInputStream.resolveClass(...)
ObjectInputStream.resolveProxyClass(...)
Externalizable.readExternal(...)
readResolve()
readObjectNoData()
ObjectMessage.getObject()
ObjectInputFilter
JDK / framework serialization configuration
Cache serializer / message converter / session serializer
```

**`readObject` is not always the same API:** many custom classes define a method with this name that is not native Java deserialization. During review, verify **the receiver type**, data source, and how the framework picks serializers. Never conclude from a single grep hit alone.

### Essential Review Question

> Is there any way a party outside the trust boundary can **influence bytes/graphs before `ObjectInputStream` reads them**?

If so, the preferred fix is **switching formats**, or at minimum isolating the processing path and locking down class graphs and resources—not merely adding `instanceof` after reading.

## 11. `serialVersionUID` and Versioning: Compatibility Is Not Security

`serialVersionUID` identifies the serialization shape/class version to support compatibility checks during deserialization. Example:

```java
import java.io.Serializable;

public final class ShipmentState implements Serializable {
    private static final long serialVersionUID = 3L;

    private String trackingCode;
    private int step;
}
```

A mismatch between the stream's class descriptor and the local class can raise `InvalidClassException` or compatibility errors depending on the scenario. However, attackers do not have to "break a digital signature" merely to match `serialVersionUID`:

- `serialVersionUID` is **not** a cryptographic signature.
- It does not prove bytes came from a trusted version.
- It does not restrict other classes inside the object graph.
- It does not protect constructor invariants/authorization.
- Changing it is not a general patch for deserialization vulnerabilities.

### Versioning Characteristics

Java serialization defines compatibility rules for adding/removing fields, class hierarchies, and custom serialization. Yet successful stream restoration **does not guarantee** a business-valid object. When changing class versions, add regression tests for legacy streams, invariants, and migrations; for long-lived message exchange systems, a **schema-based format** is usually easier to govern.

## 12. `transient`, `static`, and Sensitive Data

`transient` marks an instance field normally **excluded from the default serialized form** of the class. `static` is a class-level field and likewise excluded from ordinary per-instance serialization.

```java
import java.io.Serializable;

public final class ProfileSnapshot implements Serializable {
    private static final long serialVersionUID = 1L;

    private String displayName;
    private transient String sessionSecret;

    public ProfileSnapshot(String displayName, String sessionSecret) {
        this.displayName = displayName;
        this.sessionSecret = sessionSecret;
    }
}
```

However:

- `transient` is not secret encryption and does not prevent exposure in logs, memory dumps, or custom `writeObject`/`writeExternal`.
- Classes with custom serialization can **actively write any data** their code chooses.
- A `transient` field upon deserialization may hold a default value, causing application code to make wrong state assumptions.
- When using serialization for caches/sessions, **data minimization and access controls** remain mandatory.

### Never Serialize Privilege- or Credential-Bearing Objects Simply Because They Implement `Serializable`

For instance, a `Principal`/`SecurityContext` or service object may carry sensitive data, references, and complex semantics. Avoid storing entire object graphs when only `userId` and a few verified values are needed; minimize fields and **re-verify permissions** at action points.

## 13. Why Is a Class Allowlist Better Than a Denylist — Yet Still Not Enough?

A denylist typically tries to exclude known-dangerous classes. Problems:

1. The classpath shifts across dependencies and versions.
2. Gadget chains can arise via unlisted classes.
3. Class/collection/proxy combinations make graphs unpredictable.
4. A class "safe in isolation" can enter a dangerous state when paired with another class.
5. Denylists react after vulnerabilities are published rather than describing valid graphs per business contract.

An **allowlist** defines **exactly which classes/packages are needed** for a reviewed use case. Combine with limits on **depth, references, arrays, and bytes** to mitigate DoS.

### Four Criteria a Filter Should Answer

| Criterion | Question |
| --- | --- |
| Class | Is the stream allowed to restore this class? |
| Array | Are arrays of this type allowed and up to what length? |
| Graph | Do depth and reference counts stay within budget? |
| Bytes | Do total bytes read by the stream stay within quota? |

**Limitations:** Even an exact class-name allowlist does not verify **field values, resource permissions, or business validity**. An allowed class can still carry a wrong `tenantId` or `price`. Nor should filters be treated as sandboxes; callbacks on permitted classes can still have side effects.

## 14. JEP 290 and `ObjectInputFilter`: Filtering While Restoring the Graph

Java provides **serialization filtering** allowing applications to decide which classes and graph properties are permitted during deserialization. The central API is `java.io.ObjectInputFilter`. JEP 290 introduced the filter mechanism and capabilities to set **process-wide filters** or **stream-specific filters** on supporting Java versions.

A filter returns one of three statuses:

| Value | Meaning at the Inspection Step |
| --- | --- |
| `ALLOWED` | Permits the inspected element/condition |
| `REJECTED` | Rejects; deserialization fails |
| `UNDECIDED` | This filter has not decided; depends on composition/subsequent handling strategy |

**Critical trap:** `UNDECIDED` **does not mean `REJECTED`**. A strict allowlist must **deny unrecognized classes** according to how the filter factory/chain is configured. If other classes all return `UNDECIDED` and no downstream filter rejects them, unintended graphs may still pass.

### When Is the Filter Called?

Filter invocations occur at specific points in the Java deserialization algorithm: e.g., when evaluating classes, arrays, or reference/graph limits. **Do not assume the filter is called for every primitive field, String value, or input byte.** For Strings and primitives, still validate schema/length/semantics in message-reading logic and enforce body-size limits beforehand.

### Filter Structure Too, Not Just Classes

Allowing a single DTO class can still suffer DoS if the stream carries excessive depth, objects/arrays, or bytes. Check `FilterInfo.depth()`, `references()`, `streamBytes()`, and `arrayLength()` against workload-appropriate budgets.

## 15. Java Example: Class Filter + Graph Budgets Before `readObject`

The following example illustrates **one small application-managed object type** with **size-bounded payload bytes**. We do not recommend accepting streams from public requests; this is a **minimum defensive layer** for a legacy path that genuinely cannot remove native serialization yet.

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InvalidObjectException;
import java.io.ObjectInputFilter;
import java.io.ObjectInputStream;
import java.io.Serializable;

public final class LegacyOrderReader {
    private static final int MAX_INPUT_BYTES = 64 * 1024;

    public static final class OrderMessage implements Serializable {
        private static final long serialVersionUID = 1L;

        String orderId;
        int quantity;
    }

    private static ObjectInputFilter newFilter() {
        return info -> {
            if (info.depth() > 8 ||
                info.references() > 512 ||
                info.streamBytes() > MAX_INPUT_BYTES ||
                info.arrayLength() > 256) {
                return ObjectInputFilter.Status.REJECTED;
            }

            Class<?> type = info.serialClass();
            if (type == null) {
                // Invocation checking depth/refs/bytes only,
                // no concrete class at this event.
                return ObjectInputFilter.Status.UNDECIDED;
            }

            // Illustrative DTO needs no arrays or nested object classes.
            if (type == OrderMessage.class ||
                type == String.class) {
                return ObjectInputFilter.Status.ALLOWED;
            }
            return ObjectInputFilter.Status.REJECTED;
        };
    }

    public static OrderMessage decode(byte[] serialized)
            throws IOException, ClassNotFoundException {
        if (serialized == null ||
            serialized.length < 1 ||
            serialized.length > MAX_INPUT_BYTES) {
            throw new InvalidObjectException("INVALID_STREAM_SIZE");
        }

        try (var input = new ObjectInputStream(
                new ByteArrayInputStream(serialized))) {
            // Attach filter before reading the first object.
            input.setObjectInputFilter(newFilter());

            Object root = input.readObject();
            if (!(root instanceof OrderMessage)) {
                throw new InvalidObjectException("WRONG_ROOT_TYPE");
            }
            OrderMessage order = (OrderMessage) root;
            if (order.orderId == null ||
                !order.orderId.matches("[A-Za-z0-9_-]{1,64}") ||
                order.quantity < 1 || order.quantity > 20) {
                throw new InvalidObjectException("INVALID_ORDER_DATA");
            }
            return order;
        }
    }
}
```

**Learning points in the code**:

1. Input-size cap is checked **before creating `ObjectInputStream`**.
2. Filter is registered **before the first `readObject`** on the stream.
3. Filter enforces a policy **rejecting all classes outside the permitted set** rather than merely a denylist.
4. Graph budgets mitigate several forms of DoS.
5. Post-deserialization checks still verify **root type, field values, and business constraints**.
6. Actual resource operations still require separate authorization, never executed solely because `orderId` matches the regex.

### Limitations of the Example

- Java versions and filter-factory mechanisms may **combine stream filters with process-wide filters differently** per configuration. Verify the **final effective filter** rather than assuming `setObjectInputFilter` automatically aligns with global policy.
- Certain data, especially **String values** and primitive fields, are not filtered like normal class-graph events; post-read validation remains essential.
- The example permits `OrderMessage` because it is simple and **has no custom deserialization callbacks**. Never allowlist by broad package if any class in that package carries dangerous callbacks.
- Reading bytes into `byte[]` is suitable only when ingress already enforces **body-size limits**, avoiding allocating huge buffers before checking.
- This is a **legacy containment example**, not an endorsement of `ObjectInputStream` for new HTTP endpoints. Whenever replaceable, use DTO parsers without native Java object semantics.

## 16. Pattern-Based `ObjectInputFilter` and Configuration Traps

Java supports creating filters from pattern strings via `ObjectInputFilter.Config.createFilter`. A narrow legacy application example:

```java
import java.io.ObjectInputFilter;

ObjectInputFilter filter = ObjectInputFilter.Config.createFilter(
    "maxdepth=8;maxrefs=512;maxbytes=65536;maxarray=256;" +
    "com.example.messages.OrderMessage;!*"
);
```

The string specifies budgets and permits `com.example.messages.OrderMessage`; the `!*` segment is intended to **reject all other classes** per the API's pattern matching. Real libraries/code must verify **exact package-qualified class names**, all nested types, arrays, and how the filter applies to Strings/primitives. Never copy the illustrative string verbatim if the real DTO belongs to a different package.

### Pattern Ordering and Breadth Matter

A general pattern like `com.example.**` can permit classes never intended for deserialization. If the classpath contains classes with side effects, a broad package allowlist can defeat the control's goal. Use the **minimal set of classes** needed per message format and test actual graphs.

### Do Not Rely on Pattern Filters to Parse Data Contracts

`maxarray=256` and `maxbytes=65536` do not enforce that `orderId` is at most 64 ASCII characters or that `quantity` is 1–20. Those checks belong to **business/schema validation**. Moreover, an upstream decompressed buffer can consume resources before the stream filter ever sees bytes; place quotas directly at transport/ingress.

### Global Configuration

A JVM can be configured with an application/process-wide serialization filter via mechanisms like system property `jdk.serialFilter` on supporting JDKs. For example (conceptual only, not a one-size-fits-all deployment policy):

```text
-Djdk.serialFilter=maxdepth=8;maxrefs=512;maxbytes=65536;maxarray=256;!*
```

This policy **rejects every class without an allow rule**, so enabling it without evaluating workloads can break legitimate application serialization features. Never hard-apply a configuration onto a service using multiple message types without mapping out graphs and behaviors. Security configurations must be tested on the exact JVM, container/app server, and libraries deployed.

## 17. JEP 415: Context-Specific Filters and Factories

In JDK versions supporting JEP 415, the **filter factory** mechanism selects/combines filters by context rather than relying on one static default global filter. Typical problem:

- Endpoint/cache A needs to deserialize **one simple DTO**.
- Legacy transport B uses a different graph.
- An overly broad process-wide filter serving B could weaken A's protection.

With a filter factory, the application defines **policy-combination logic** based on the stream, call context, or other API parameters. Most importantly, **never allow a per-stream filter to accidentally weaken the global policy**.

### Lifecycle and Configuration Warnings

- Filter factories must be registered/configured **at JVM/application initialization** according to JDK constraints.
- Never assume code can freely swap global filter factories after the runtime has started.
- Verify whether frameworks that open `ObjectInputStream` internally pass through the expected factory/policy.
- Test all serialization paths within the same JVM to prevent one use case's policy from leaking to or bypassing another.
- Process-wide configs must have clear ownership; prevent multiple independent libraries from overwriting them.

**JEP 290 and JEP 415 are defense in depth, not proof that "native deserialization is safe."** An allowed class can still contain buggy logic, and untrusted stream sources should not be allowed to build arbitrary graphs if business requirements can use a safer DTO format.

## 18. Controlling Graph Complexity and DoS

Deserialization can consume excessive resources via:

- **Large arrays:** memory allocation spikes rapidly.
- **Overly deep graphs:** stack/recursion and repeated validation.
- **Many references/objects:** GC, heap, and CPU pressure.
- **Large strings/byte arrays:** even when not filtered per value as expected by class filters.
- **Chained nested collections:** many small objects creating large overhead.
- **Compressed streams:** small compressed size does not prove small uncompressed size.
- **Expensive callbacks:** sorting, hashing, or costly business logic.

### Multi-Limit Defenses

| Layer | Limits |
| --- | --- |
| Gateway/network | Maximum request bytes, read timeouts, concurrency |
| Base64/compression | Post-decode/decompression byte limits, compression ratios, nesting |
| Native deserializer | `maxdepth`, `maxrefs`, `maxarray`, `maxbytes`, and class allowlist |
| Business validator | Field lengths, value ranges, collection sizes, uniqueness |
| Service execution | CPU/memory budgets, deadlines, rate limits |
| Authorization | Principal/resource/tenant policy before side effects |
| Isolation | Least-privilege filesystem/network/process permissions |

**A stream-byte filter does not replace gateway quotas** if the entire request was already buffered into RAM beforehand. Similarly, an HTTP request timeout in a Java server does not guarantee a callback on the same thread stops immediately; design resource budgets and choose appropriate architectures.

### Do Not Benchmark ReDoS-Like Exhaustion with Huge Payloads

You do not need streams with millions of references to verify risk. A bounded test suite with an out-of-allowlist class, an array slightly above a low threshold, and a valid nested graph suffices to catch misconfigured policies; intensive load testing belongs in isolated environments with approved quotas and authorization.

## 19. Preferred Alternative: DTOs and Schema-Based Serialization

For APIs receiving data from browsers, mobile apps, webhooks, or third parties, the best design is typically **accepting data only**, never letting bytes determine Java object graphs:

```json
{
  "orderId": "order-42",
  "quantity": 2
}
```

The application proactively chooses target type `OrderRequest`, parses JSON per schema, and verifies business rules/authorization. This removes input control over the class graph, though parser limits and unsafe polymorphic typing must still be avoided.

### Java Example with Jackson and Explicit Type Checks

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;

public final class OrderJsonReader {
    private static final ObjectMapper JSON = new ObjectMapper();
    private static final int MAX_BYTES = 16 * 1024;

    public record OrderRequest(String orderId, int quantity) {}

    public static OrderRequest decode(byte[] bytes) throws IOException {
        if (bytes == null || bytes.length < 1 || bytes.length > MAX_BYTES) {
            throw new IOException("INVALID_INPUT_SIZE");
        }

        JsonNode root = JSON.readTree(bytes);
        if (root == null || !root.isObject() ||
            root.size() != 2 ||
            !root.has("orderId") || !root.has("quantity") ||
            !root.get("orderId").isTextual() ||
            !root.get("quantity").isInt()) {
            throw new IOException("INVALID_INPUT_SHAPE");
        }

        String orderId = root.get("orderId").textValue();
        int quantity = root.get("quantity").intValue();
        if (orderId == null ||
            !orderId.matches("[A-Za-z0-9_-]{1,64}") ||
            quantity < 1 || quantity > 20) {
            throw new IOException("INVALID_ORDER_VALUES");
        }
        return new OrderRequest(orderId, quantity);
    }
}
```

This example uses a **JSON tree + field type checks** to clearly express the business contract without letting input specify Java classes. This is educational code; in production:

- Enforce **request size limits** at ingress before creating `byte[]`.
- Use a maintained Jackson version with **stream/depth/string-length constraints** suited to your data load.
- If duplicate JSON keys must be forbidden, enable parser-level duplicate-detection policies and test duplicate-key behavior.
- Explicitly define unknown fields, enum values, number coercion, and date/time parsing.
- Do not enable **default typing** or broad polymorphic resolution for untrusted JSON.
- Validate permissions and resource existence **after parsing yet before side effects**.
- Do not share a single `ObjectMapper` whose configuration is mutated concurrently across requests; configure it completely before use.

### "JSON Has No Gadget Chains" Is Too Broad a Claim

Some JSON libraries/object mappers support **polymorphic deserialization**, setter injection, custom deserializers, or constructor hooks. If an application accepts `@class`, `@type`, or discriminators allowing out-of-allowlist class selection, similar **class selection** risks can reappear. Therefore avoid generic `Object.class` + default typing on external input; prefer **fixed DTOs** and reviewed subtype lists.

## 20. DTOs, Business Invariants, and Post-Parsing Authorization

A syntactically valid DTO does not prove the operation is authorized:

```json
{
  "orderId": "order-other-tenant",
  "quantity": 2
}
```

`orderId` may match the regex yet belong to another user. The pipeline must verify principal and object:

```java
// Business service pseudocode; repository/policy supplied by application.
OrderJsonReader.OrderRequest request = OrderJsonReader.decode(body);

Order order = orderRepository.findById(request.orderId());
if (order == null) {
    throw new NotFoundException();
}
if (!accessPolicy.canUpdate(authenticatedPrincipal, order)) {
    throw new ForbiddenException();
}
orderService.updateQuantityWithPolicy(
    order.id(), request.quantity(), authenticatedPrincipal
);
```

In multi-tenant systems, policies must evaluate **principal + action + resource + tenant + state** and verify permissions at write time where needed. Never trust a client-supplied `tenantId` or `role` merely because the DTO validator accepted a string.

### Mass Assignment Differs from Native Deserialization RCE

Generic code reading a JSON object and copying all fields into an entity can let input alter `isAdmin`, `ownerId`, or `unitPrice`. That is **mass assignment / over-posting**, without necessarily involving a gadget chain. Defend using write-model DTOs with field allowlists and service policies. Native serialization additionally carries **graph-restoration callback risks**; both require tailored defenses.

### Avoid Side Effects Inside Constructors/Setters

Even in DTO parsers, avoid constructors/setters making network calls, writing files, or granting privileges solely because a field was parsed. It is safer to parse into a **side-effect-free data object**, validate, authorize, and invoke a specific service command afterward.

## 21. When Legacy Systems Must Continue Using Java Native Serialization

Some systems cannot immediately migrate formats due to legacy storage, session replication, or partner protocols. In those cases apply a **migration/containment plan** rather than treating `ObjectInputFilter` as the end of the job.

### Recommended Priority Order

1. **Scope sinks:** inventory every `ObjectInputStream` or framework deserializer call, byte source, and owner.
2. **Eliminate public paths:** reject streams from HTTP clients/partners wherever DTO/JSON/Protobuf can be adopted.
3. **Restrict senders:** authenticated producer identities, mTLS/authorization where applicable, tenant/queue policies; never confuse internal networks with trusted sources.
4. **Lock down the graph:** stream/filter factories allowlisting **only genuinely required classes**, rejecting others.
5. **Set budgets:** max input bytes, depth, references, arrays, decompressed sizes, and execution limits.
6. **Reduce runtime privileges:** processes/containers without unnecessary filesystem/network/secret access.
7. **Separate validation from side effects:** post-deserialization, check fields, object state, permissions, and business contracts.
8. **Observe failures:** audit rejected classes/limits as structured events without logging raw secret-bearing streams.
9. **Versioning/migration:** define new schema formats, test reading legacy records in isolated/quarantined workers, and rewrite in the new format.
10. **Phase out native formats:** stop writing new streams, track legacy read rates, and retire final dependencies/sinks.

### Do Not Automatically Convert All Legacy Blobs

A "migration job" reading millions of DB blobs via `readObject` is also a **deserialization sink**, even after HTTP endpoints are turned off. If historical data could have been influenced by attackers, the converter needs **the same filters, quotas, and isolation**, plus policies on output records. Never run converters with broad admin privileges just for "maintenance."

### Keep Read Paths Separate

During migration, new APIs should accept **new schema-validated formats**; a restricted worker can process **legacy records** from managed sources and write sanitized/validated results to the new store. Avoid endpoints guessing formats and calling native deserializers if JSON parsing fails — that is an **unsafe fallback**.

## 22. Serialization Proxy Pattern for Class Invariants

The **serialization proxy pattern** lets a Java class control its serialized and restored representation via appropriate `writeReplace` and `readResolve` methods. This is a technique for **enforcing class invariants/versioning**, not a license to accept arbitrary native streams.

Minimal conceptual example:

```java
import java.io.InvalidObjectException;
import java.io.ObjectInputStream;
import java.io.Serializable;

public final class SafeRange implements Serializable {
    private static final long serialVersionUID = 1L;
    private final int min;
    private final int max;

    public SafeRange(int min, int max) {
        if (min < 0 || max < min || max > 1000) {
            throw new IllegalArgumentException("INVALID_RANGE");
        }
        this.min = min;
        this.max = max;
    }

    private Object writeReplace() {
        return new Proxy(min, max);
    }

    private void readObject(ObjectInputStream stream)
            throws InvalidObjectException {
        throw new InvalidObjectException("PROXY_REQUIRED");
    }

    private static final class Proxy implements Serializable {
        private static final long serialVersionUID = 1L;
        private final int min;
        private final int max;

        Proxy(int min, int max) {
            this.min = min;
            this.max = max;
        }

        private Object readResolve() {
            return new SafeRange(min, max);
        }
    }
}
```

Values are restored via the `SafeRange` constructor, so invariants are checked. Still keep in mind:

- The stream can contain **other classes** unprotected by `SafeRange`'s proxy.
- `readResolve` is a callback invoked during deserialization; if callback code causes side effects, risk remains.
- Filter allowlists for serialization proxies must allow the valid **Proxy class** rather than only `SafeRange`, and test real graphs carefully.
- `SafeRange` is a value object; this pattern does not replace authorization on privileged resources.
- Migrating to DTO formats remains preferred for untrusted inputs.

## 23. Assessing Libraries, Classpath, and Dependency Risk

Java serialization risk can shift **without changing a single line of `readObject` code** when dependencies add classes or upgrade versions. This is the *transitive dependency surface* issue.

### Points to Check in Dependency Reviews

- Do any libraries pull in classes with custom `readObject`, `readResolve`, `Externalizable`, or complex collection/comparator behaviors?
- Does the framework enable native Java serialization by default in any component?
- Do JMS/RMI/session/cache serializers maintain separate class-filtering policies that get bypassed across environments?
- Does a JDK update change serialization filter factory/default behavior?
- Could an overly broad package allowlist inadvertently admit new classes after an upgrade?
- Does the runtime still use Java native serialization **anywhere user-controllable bytes enter**?

### Evidence-Based Verification

SCA/dependency scanning and advisories help identify vulnerable versions. Yet a package in the dependency tree **does not prove exploitability by itself**: you need **a reachable sink, attacker control, filter bypass, and runtime conditions**. Conversely, "no known advisory" is no reason to feed untrusted streams into `ObjectInputStream`.

**Do not use a popular gadget payload as the sole test unit.** One payload may fail due to a missing class, version mismatch, or filter while other risky paths remain. Verifying the invariant **never deserialize out-of-allowlist classes** is more durable.

## 24. Logging, Errors, and Observability When Filters Reject Data

Applications may catch `IOException`, `InvalidClassException`, `ClassNotFoundException`, or errors raised during deserialization. **Never catch errors and keep trusting a partially read object.** On invalid streams or filter rejections, treat the request/message as **invalid** and perform zero side effects.

| Scenario | Appropriate Behavior |
| --- | --- |
| No bytes, invalid stream header | Reject; no fallback to dangerous parsers |
| Class rejected by filter | Reject with stable error code; never auto-widen allowlist |
| Graph exceeds limits | Reject; apply quotas and curtail resource consumption |
| Incompatible `serialVersionUID` | Schema/versioning error; route to migration/quarantine if allowed |
| Data fields fail invariants | Reject; never save faulty objects or emit business events |
| AuthN/AuthZ failure | Never read/modify out-of-scope resources |
| Cache/queue writes unpermitted object | Halt job per policy, alert operations, and isolate source |
| Filter factory fails to initialize | Startup/config failure per policy rather than silently running unfiltered |

### Log Just Enough, Avoid Secrets

Instead of logging raw serialized bytes, full stack traces in responses, or object graphs holding private data, log a **structured event**:

```json
{
  "eventType": "serialization.input.rejected",
  "reason": "CLASS_NOT_ALLOWED",
  "component": "legacy-import",
  "requestId": "req-8f1a",
  "filterPolicyVersion": "legacy-order-v4"
}
```

Never place raw class names or serialized field values into unbounded metric labels. If forensic detail is needed, restrict read permissions and retention; avoid logging tokens, session objects, or secrets inadvertently carried in graphs.

### Error Details Are Not for Public Responses

Clients do not need your full classpath or internal gadget class names to fix requests. Return simple error codes without leaking class definitions, stack traces, filesystem paths, credentials, or network addresses.

## 25. Trust-Boundary Testing Matrix for Java Serialization

A test suite should not begin with command-executing gadget payloads. Verify **safely testable invariants**: untrusted streams are rejected if forbidden by policy, out-of-allowlist classes are rejected before callbacks, over-budget graphs do not pass, and business actions do not occur on rejected messages.

| Category | Input/Condition | Expected Result |
| --- | --- | --- |
| Valid stream | Small `OrderMessage` created by test server | Deserializes per policy |
| Empty stream | Empty byte array | Reject, zero side effects |
| Truncated header | Cut off before full stream header | Controlled error rejection |
| Wrong format | JSON bytes passed to Java deserializer | Reject, no arbitrary fallback |
| Unpermitted class | Test class other than `OrderMessage` | Filter REJECTS before callback |
| Wrong root type | Format-valid serialized string/primitive wrapper, not DTO root | Reject |
| Unpermitted array | Test array of non-policy class | Reject |
| Array exceeding threshold | Lab array larger than `maxarray` | Reject before business use |
| Graph depth exceeding threshold | Short test nested graph exceeding policy depth | Reject |
| References exceeding threshold | Graph with more references than quota | Reject |
| Stream bytes exceeding threshold | Payload exceeding small test cap | Reject before creating stream |
| Overlong String data | `orderId` exceeding business schema | Reject post-parse or early in new format |
| Out-of-range field | `quantity = -1` or `quantity = 999` | Reject, do not update order |
| Missing field/default value | Legacy stream missing required state | Rejected by validation or deliberate migration |
| Mismatched `serialVersionUID` | Fixture generated from different version | Classified compatibility error |
| Matching version, invalid invariant | Format-valid graph, out-of-policy fields | Reject, do not trust version ID |
| Out-of-allowlist class in nested graph | Valid root, unfamiliar child class | Reject graph; do not check root only |
| Non-policy proxy class | Dynamic proxy test | Reject per filter behavior |
| Forgotten stream filter | One code path missing filter registration | Test fails; no unfiltered input allowed |
| Misconfigured filter factory | Per-stream policy weakens global filter | Test fails on class blocked by global policy |
| Bytes from unauthenticated producer | Message from unauthorized queue producer | Reject prior to deserialization if required by policy |
| Same object, different tenant | Valid DTO pointing to another tenant's resource | Authorization denies |
| Legacy cache blob | Cache data influenced by prior user input | Same policy applied when re-read |
| Compressed input | Compressed data expanding beyond quota | Blocked before or during decompression |
| Retry on error | Rejected stream retried by service | Never switches to less safe reader |
| Logging | Rejected stream | No secrets/raw graph logged, correlation ID present |
| JDK/library upgrade | Runtime/cache serializer upgraded | Security regression tests continue passing |
| Migration to JSON | New schema-valid message | Read via DTO parser, no native fallback |

### Three Conclusion Groups Must Stay Separate

**Format safety:** does the stream match serialization grammar and class compatibility?

**Class/graph policy:** are the classes, arrays, depths, references, and bytes permitted?

**Business security:** does the principal have permission to operate on the object, is state valid, and are there zero unintended side effects?

A test merely returning `InvalidClassException` proves the filter rejected that class on the tested path, **not that the entire service has no other sinks or that all gadgets are neutralized**. Returning `200` on a valid DTO similarly does not prove authorization.

## 26. JUnit Tests: Filter Must Block Other Classes Before Callbacks

The JUnit 5 example below assumes `LegacyOrderReader` from section 15 is in the same test package so test messages can be constructed and passed to `decode`. This is a **benign test fixture**, not an exploitation gadget chain.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;
import java.io.Serializable;
import org.junit.jupiter.api.Test;

final class SerializationPolicyTest {
    private static byte[] serialize(Serializable obj) throws IOException {
        var bytes = new ByteArrayOutputStream();
        try (var out = new ObjectOutputStream(bytes)) {
            out.writeObject(obj);
        }
        return bytes.toByteArray();
    }

    private static class UnapprovedEvent implements Serializable {
        private static final long serialVersionUID = 1L;
        static int callbacks = 0;

        private void readObject(ObjectInputStream input)
                throws IOException, ClassNotFoundException {
            callbacks++;
            input.defaultReadObject();
        }
    }

    @Test
    void acceptsSmallAllowedMessage() throws Exception {
        var message = new LegacyOrderReader.OrderMessage();
        message.orderId = "order-42";
        message.quantity = 2;

        var decoded = LegacyOrderReader.decode(serialize(message));
        assertEquals("order-42", decoded.orderId);
        assertEquals(2, decoded.quantity);
    }

    @Test
    void rejectsUnapprovedClassBeforeItsCallback() throws Exception {
        UnapprovedEvent.callbacks = 0;
        byte[] stream = serialize(new UnapprovedEvent());

        assertThrows(IOException.class,
            () -> LegacyOrderReader.decode(stream));
        assertEquals(0, UnapprovedEvent.callbacks);
    }

    @Test
    void rejectsInvalidRootOrStreamSize() throws Exception {
        assertThrows(IOException.class,
            () -> LegacyOrderReader.decode(new byte[0]));
        assertThrows(IOException.class,
            () -> LegacyOrderReader.decode(serialize("not-an-order")));
        assertThrows(IOException.class,
            () -> LegacyOrderReader.decode(new byte[70_000]));
    }

    @Test
    void rejectsBusinessInvariantAfterParsing() throws Exception {
        var message = new LegacyOrderReader.OrderMessage();
        message.orderId = "order-42";
        message.quantity = -1;

        assertThrows(IOException.class,
            () -> LegacyOrderReader.decode(serialize(message)));
    }
}
```

### What the Tests Actually Prove

- A valid DTO passes the filter **on the tested path**.
- An unapproved test class is rejected, and its callback counter never increments.
- Streams with wrong type/size are not accepted as `OrderMessage`.
- Business rule validating `quantity` still executes post-deserialization.

### What the Tests Do Not Prove

- Do not prove every framework or nested stream in the service applies the same filter.
- Do not prove zero gadgets remain across the entire classpath.
- Do not test network egress, DB authorization, or session expiry.
- Do not directly test deep graphs or arrays — those require dedicated fixtures with small limits.
- Do not test logging/proxy/cache/queue integration.

**When testing real projects**, use real DTOs and packages, exact JUnit/runtime versions, and run under CI with limits. Avoid tests with destructive side-effecting classes; a counter or callback writing to a test spy suffices to observe filtering conditions.

## 27. Integration Testing: Byte Sources, Filter Factories, and Access Permissions

Unit tests on `LegacyOrderReader` do not cover framework deserialization inside JMS, RMI, or session managers. Test **the actual paths the application uses**, especially across multiple tiers.

```mermaid
flowchart TD
    T["Test producer / HTTP client"] --> G["Gateway / broker / cache"]
    G --> V["Byte limits + principal"]
    V --> D["Select serializer and ObjectInputFilter"]
    D --> R["Resolve graph in sandbox/service"]
    R --> B["Schema + object authorization"]
    B --> S["DB/storage/side effect"]
    D -.-> N["Rejected class/graph -> zero callbacks invoked"]
    B -.-> X["Cross-tenant -> zero mutations"]
    S --> O["Logs/metrics and test outcome"]
```

### Staging Practice Workflow

1. **List consumers:** HTTP endpoints, queue consumers, cache readers, session deserializers, batch migration jobs.
2. **Record real serializers:** native Java serialization or JSON/Protobuf; never guess from `.bin` filenames.
3. **Determine caller authority:** producer identity, broker ACLs, network boundaries, and who can alter serialized bytes.
4. **Send an allowed DTO fixture** and verify valid business flow.
5. **Send an out-of-allowlist test class** (harmless callback counter) and confirm rejection before the callback.
6. **Use bounded fixtures** to verify `maxdepth`/`maxarray`/`maxrefs`/`maxbytes` operate on the real transport path.
7. **Check stream-specific + process filters** when the app has multiple code paths; ensure filter factories do not weaken policy.
8. **Verify object authorization** with two test principals/tenants, ensuring zero DB mutations when unauthorized.
9. **Test failure paths:** truncated/corrupt streams, message retries, dead-letter queues, and logs leaking zero serialized secrets.
10. **Record evidence:** JDK version, dependency versions, class allowlist, filter policy version, resource limits, and untested paths.

### Placing Messages into a Dead-Letter Queue Also Needs Policy

If a consumer rejects a message, the framework may retry repeatedly or route raw bytes to a **dead-letter queue (DLQ)**. A DLQ must not be automatically deserialized unfiltered by another high-privilege service. Restrict access permissions, retention, and sensitive data; when operators inspect a blocked message, prefer **sanitized metadata/diagnostics** rather than opening serialized objects in arbitrary desktop tools.

### Never Use Production to Test DoS Payloads

To test graph limits, use small sizes in isolated/staging environments with timeouts and resource caps. Never build giant streams or run command-executing gadget chains just to "prove" filters are enabled. The goal is **proving invariants stay within policy**, not disrupting service.

## 28. Common Misconceptions to Eliminate

| Misconception | Accurate Understanding |
| --- | --- |
| "`readObject` only parses bytes and executes no logic." | Native deserialization can invoke callbacks/construct graphs with class behaviors |
| "Only classes implementing Serializable can execute any code." | Risks also involve native object graphs, resolve/proxy, callbacks, and dependent classes; examine each mechanism |
| "Casting after `readObject` stops exploits." | Side effects can happen **before casting** |
| "Streams with `AC ED 00 05` are trustworthy." | Header indicates format only, not source authentication |
| "`serialVersionUID` is a security signature." | It is a version compatibility identifier, not cryptographic authentication |
| "Base64 is secure encryption." | Base64 is merely encoding |
| "Data from internal Redis/DB is no longer untrusted." | Storage does not elevate initial data trust |
| "TLS is enough to accept any object graph." | Authenticated producers can still send out-of-policy graphs |
| "Blocking one known gadget class finishes the fix." | Classpath and gadget surface shift; prefer denying native input or strict allowlists |
| "Package allowlist `com.example.**` is always safe." | Broad packages can contain classes with unexpected callbacks/side effects |
| "`ObjectInputFilter` validates all string fields." | Filter callbacks have specific semantics/coverage; business schema validation is still needed |
| "`ObjectInputFilter` verifies tenant ownership." | No; authorization is a business responsibility |
| "`UNDECIDED` means reject." | Inspect composition/factories; never assume |
| "Having a filter eliminates the need for size limits." | Block request bytes before allocation and decompression |
| "Switching to JSON fixes all vulnerabilities." | JSON polymorphic typing, coercion, mass assignment, and side effects still need control |
| "Migration jobs have admin privileges so they can read all legacy blobs." | Jobs are also deserialization sinks; require filters, isolation, quotas, and provenance |
| "No CVE means no risk." | Code paths and policies can still hold distinct flaws |

## 29. Self-Assessment Scenarios

### Scenario A — API receives Base64 bytes then calls `readObject`

An endpoint receives JSON containing `payloadBase64`, decodes to bytes, calls `ObjectInputStream.readObject`, then casts to `OrderMessage`.

**Analysis:** Base64 neither authenticates the source nor makes object streams safe; casting runs after the graph has been read. The preferred design is accepting a fixed-schema JSON DTO. If legacy is unavoidable, limit bytes prior to decoding, verify provenance, filter graphs, and isolate logic; still enforce authorization.

### Scenario B — Producer and consumer sit inside a private network

A producer service can write `ObjectMessage` to a queue. The consumer holds broad DB privileges and reads objects freely because it is "internal only."

**Analysis:** Private networks do not prove producer bytes are trusted, especially when producers handle client data or can be compromised. Use schema-based messages or class filters, broker ACLs, mTLS/identity, service least privilege, and quotas.

### Scenario C — `serialVersionUID` changed to "patch the vulnerability"

A developer increments `serialVersionUID` and concludes older dangerous streams can no longer be read.

**Analysis:** Not a security mechanism. It may break compatibility with old data without blocking streams carrying matching class descriptors/versions or other sinks. Fix the untrusted deserialization boundary, class filters, and classpath rather than merely bumping a version number.

### Scenario D — Filter uses a package wildcard

The application permits `com.company.**` to avoid frequent config updates. One class in that package has a custom `readObject` doing network I/O.

**Analysis:** Overly broad package filters admit unnecessary classes. Switch to a reviewed concrete class set, bound graphs, and remove callback side effects; best is using DTO parsers instead of native streams for external sources.

### Scenario E — Filter returns `UNDECIDED` for unfamiliar classes

A custom filter checks `maxdepth` yet returns `UNDECIDED` for non-allowlisted classes, with no final deny policy.

**Analysis:** `UNDECIDED` is not guaranteed rejection. Inspect composition/factories and test that unfamiliar classes are actually rejected. In a narrow allowlist, return `REJECTED` for out-of-set classes per the filter mechanism in use.

### Scenario F — Updating dependencies without touching the deserializer

After upgrading a transitive library, the classpath gains complex types. The `readObject` endpoint stays unchanged, and the team skips security tests.

**Analysis:** The gadget surface can shift with the classpath. Dependency reviews and filter/graph regression tests must run on updates. Still, a library's mere presence **does not prove** a reachable exploit; check source-to-sink paths.

### Scenario G — JSON request lets clients choose `@class`

The application retired `ObjectInputStream` yet enabled polymorphic mapping allowing users to send arbitrary class names.

**Analysis:** The goal of reducing native class-graph control is unmet if JSON still lets users select arbitrary types. Use fixed target DTOs, explicit subtype allowlists, and avoid broad default typing.

### Scenario H — Legacy import runs with admin privileges

A batch job imports `.ser` files saved years ago and reads them in a process with read access to the entire database.

**Analysis:** Storage and age do not make streams trustworthy. Move into an isolated worker with class filters, quotas, and least privilege; convert to a new format after validation and audit rejected entries.

### Scenario I — Valid root type yet wrong tenant

A message successfully deserializes to `OrderMessage` with valid `quantity = 2`; `orderId` belongs to another tenant.

**Analysis:** This is an **object authorization failure**, not filter failure. The filter kept the graph within policy, while the service must verify principal/resource/tenant before updating.

### Scenario J — `ObjectInputFilter` enabled in one test yet missing in cache

Direct APIs use a per-stream filter, while the framework's cache serializer uses `ObjectInputStream` internally without the same configuration.

**Analysis:** Reviewing just one code path is insufficient. Inspect all sinks, process/global factories, and framework integrations; if uncontrollable, swap serializers or isolate components.

## 30. Edge Cases Commonly Overlooked

### Valid Root Class Does Not Guarantee Valid Nested Graph

An `OrderMessage` may gain an `Object` field or a collection of other objects as DTOs evolve. If checks only examine **root type** after `readObject`, nested objects are already restored before the root check runs. Test **the classes across the entire graph**, including classes added during DTO edits or dependency upgrades.

### Arrays and Collections Need Explicit Policies

A DTO containing `List<LineItem>` involves collection implementation classes in the stream. Do not allowlist only `LineItem` and assume all graph objects are `LineItem`. When native serialization is mandatory, account for **collection classes, array types, element types, and size limits**, avoiding allowlisting all of `java.*` just to make streams pass.

### Dynamic Proxies and Interfaces Are Not Simple Class Lists

A proxy object carries interfaces, an invocation handler, and a dependent graph. If the application does not need proxy objects in serialized messages, **block them**. If a legacy integration requires valid proxies, thoroughly review the class graph and filter factory behavior; never assume "the interface is allowed" means the handler is safe.

### Object Identity and Shared References

Java serialization can restore shared or cyclic references. Business code must not assume a graph is always an alias-free tree unless guaranteed by format/schema. For privileged domain objects, two fields pointing to the same instance can affect state updates if processed directly; prefer **copying DTO values into server-managed domain models** rather than using the deserialized graph directly as an entity.

### Validation Inside `readObject` Does Not Solve Nested Callbacks

A class whose `readObject` checks `quantity` and rejects invalid values may still have nested objects restored during `defaultReadObject()`. Validation callbacks are therefore useful for **object invariants**, not substitutes for **pre-graph class filtering** or deciding against native streams.

### Reverse Serialization Also Needs Review

`ObjectOutputStream.writeObject` can invoke `writeObject` or `writeReplace`, and graphs may carry secrets or unintended references. While code-execution risks center on **deserialization**, output flows must also restrict serialized fields, storage locations, and retention lifecycles.

### Never Reuse a Stream Twice After an Error

Once `ObjectInputStream` errors on format/class/filter checks, the stream may be in an inconsistent state for further reading. Never call `readObject` again or fall back to a looser parser. Close the stream, route the message to policy-driven error/DLQ handling, and prevent infinite reprocessing.

## 31. Implementation and Code Review Checklist

### Scope and Source Identification

1. Are **all** `ObjectInputStream`, `readObject`, `readUnshared`, `ObjectMessage`, RMI/JMX/session/cache serializers, and legacy import paths inventoried?
2. Is it known **who can create/modify bytes** before each sink, including data from DBs, caches, queues, or file exports?
3. Is it possible to **drop native Java serialization** on client-facing endpoints in favor of DTO/schema-based formats?
4. Is native deserialization treated as a high-risk boundary even when the classpath holds "only internal libraries"?
5. Is **format detection** clearly separated from byte-source authentication/integrity?
6. Are runtime/JDK, framework, serializer versions, and paths across proxies/queues documented?

### Filtering and Resources

7. Does every native deserialization sink have an **actually effective** `ObjectInputFilter`/framework class filter?
8. Does the filter use a **narrow allowlist** of reviewed classes rather than a denylist of a few known gadgets?
9. Do permitted classes contain `readObject`/`readResolve`/`readExternal` callbacks or side effects needing control?
10. Are out-of-allowlist classes genuinely **REJECTED**, rather than left `UNDECIDED` without a final deny?
11. Are pattern filter syntax, class names, and ordering verified, avoiding overly broad package wildcards?
12. Are **depth, refs, arrays, stream bytes**, and input body/decompressed bytes bounded **before** allocation?
13. Are **nested objects**, dynamic proxies, arrays, collection implementations, references, and object-graph cycles checked?
14. Are global filters and per-stream filters properly combined via a **filter factory** on the deployed JDK/runtime?
15. Is there clear ownership for filter configurations, versioning, and updates when the classpath changes?
16. Do callback or parser errors **fail closed**, with zero fallback to unfiltered readers?

### Data and Authorization

17. Are DTO/root types, field types, lengths, ranges, enum values, collection sizes, and object invariants validated?
18. Is it understood that **String/primitive field values are not checked by `ObjectInputFilter` like a schema validator**?
19. Post-parse, are **principal, action, resource, tenant, and state** verified prior to side effects?
20. Is passing deserialized graphs directly as domain entities or high-privilege service objects avoided?
21. Is **accepting data** separated from invoking command, query, template, filesystem, or network sinks?
22. Are broad Jackson default typing/polymorphic class selections avoided if migrating to JSON?
23. Is mass assignment of `role`, `isAdmin`, `ownerId`, `price`, `status` prevented?

### Deployment, Operations, and Testing

24. Do processes reading legacy streams run with **least privilege**, with network egress and filesystem access restricted to necessities?
25. Are concurrency quotas, timeouts, memory/CPU budgets, and rate limits enforced against DoS?
26. Do queue/cache/session providers enforce class filters, ACLs, and serializer policies consistent with the service?
27. Do DLQ/retry/backup/migration jobs avoid reading raw streams with high-privilege tools?
28. Do logs exclude raw serialized bytes, credentials, session state, and classpath internals?
29. Do error responses return stable codes without disclosing stack traces or implementation details?
30. Do unit tests cover **allowed DTOs**, wrong root types, out-of-allowlist classes, callback counters, invalid fields, stream sizes, and corrupt streams?
31. Do integration tests verify the exact **serializer chosen by the framework** and filter factory in production topology?
32. Do negative tests verify **zero DB writes, filesystem/network side effects, or cross-tenant mutations**?
33. When upgrading JDK, dependencies, class definitions, and serializer configs, are class/graph policy regression suites run?
34. If legacy formats remain, is there a **migration plan and sunset criteria for `ObjectInputStream`**?
35. Do review reports distinguish **"sink exists,"** **"attacker controls bytes,"** **"graph passes filter,"** and **"proven impact"**?

## 32. Summary

**Java serialization is a mechanism for storing/restoring object graphs, not merely parsing plain data.** When `ObjectInputStream` reads a stream, the runtime can resolve classes, instantiate objects, restore references, and trigger callbacks. When bytes originate from untrusted sources, these behaviors can violate the assumption that input is merely data, leading to gadget chains, DoS, or invalid state.

Prioritize defenses in order:

1. **Avoid accepting native Java object streams from clients/untrusted sources** whenever DTOs with explicit formats/schemas can be used.
2. When native serialization cannot yet be removed, **restrict senders** and isolate import/legacy paths in minimal-privilege environments.
3. **Filter class graphs with `ObjectInputFilter`**, JEP 290/JEP 415 where JDK-supported; use narrow allowlists and budgets for depth/references/arrays/bytes.
4. **Validate business data post-parse**, never treating filters, class casts, or `serialVersionUID` as proof of valid object authorization.
5. **Enforce authorization where side effects happen**, across files, orders, tenants, workflows, and service-to-service calls.
6. **Maintain defenses across the pipeline:** ingress limits, broker/cache/session serializers, migration/DLQ, logging, dependency upgrades, and regression tests.

**Key takeaway:** *In Java deserialization, a stream can be interpreted as an instruction to restore a system of objects with class behaviors, not just a data record.* Security must therefore begin **before `readObject`**, continue through **class/graph filtering**, and finish with **schema validation, authorization, and interpreter-safe APIs**. A successfully parsed stream or matching class version never suffices to prove safety.
