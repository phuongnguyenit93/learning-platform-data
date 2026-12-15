# Java 7 — Choosing String, Enum, or an Appropriate Lookup Structure

## 1. Problem to solve

Java 7 added the ability to use **`String` as a `switch` selector**. This feature remains useful when selecting behavior based on a small set of command names, states, or codes with fixed content. However, **not every string should be handled with `switch(String)`**. When a problem has a fixed set of business values, `enum` provides clearer typing; when mapping many keys to data or handlers, a `Map`/lookup structure is often more appropriate.

Core decision points:

- **`switch(String)`:** fits when handling a small number of fixed string values, branches are clear, and no runtime-modifiable registration structure is needed.
- **`switch(enum)`:** fits when values belong to **a finite business concept set already defined at the type level** and multiple parts of the program share that set.
- **`Map<K,V>` or a handler table:** fits when the task is inherently a **key → value/action lookup**, the key count grows, the list comes from configuration, or handlers must be registered without writing long `case` chains.
- **`EnumMap<E,V>`:** a combined choice when keys are already an `enum`, yet the task remains a lookup or handler mapping.

This lesson focuses on choosing control and data structures **that remain applicable on modern JDKs**; complete examples use Java 17+. Traditional `switch(String)` syntax dates from Java 7, while **`switch expression` with `->` in the Java 17 examples is a language feature standardized in Java 14**. Do not confuse when the two appeared.

## 2. Understanding `switch(String)` properly before choosing

### 2.1. Familiar syntax example

```java
String channel = "WEB";

switch (channel) {
    case "WEB":
        System.out.println("Browser");
        break;
    case "MOBILE":
        System.out.println("App");
        break;
    default:
        System.out.println("Unknown channel");
}
```

This is an **illustrative code snippet that can be placed inside a method**, not a standalone program. With `channel = "WEB"`, it prints `Browser`.

On Java 17+, when needing to **return a value** rather than execute statements inside each branch, `switch expression` syntax is usually cleaner:

```java
static String labelFor(String channel) {
    return switch (channel) {
        case "WEB" -> "Browser";
        case "MOBILE" -> "App";
        default -> "Unknown channel";
    };
}
```

The method above is an example to place inside a class. The `->` form avoids forgetting `break` / falling through into the next branch (*fall-through*) of traditional `case:` groups. A `switch expression` must have branches covering all cases; with a `String` selector, `default` is normally used.

### 2.2. Four rules that affect the decision

**Matches by string value, case-sensitive.** In `switch(String)`, `"web"` and `"WEB"` are two distinct values. The compiler implements matching that checks **string content**, rather than relying on reference comparison `==` between two `String` objects. Calling `intern()` is unnecessary for switch to work.

**`case` values are compile-time constants.** You can write `case "WEB"` or a `static final String` initialized with a constant expression; you cannot use strings loaded from a database or configuration as dynamic `case` labels. If the key list changes by configuration, consider looking up in a `Map` or a controlled registration mechanism.

**Null needs an explicit policy.** With standard `switch(String)` on Java 17, a `null` selector throws `NullPointerException`. Validate input right at the data boundary and return a meaningful error. Newer `switch` capabilities in other Java versions have their own rules; examples in this lesson intentionally use the stable Java 17 syntax set.

**Unmatched values need intentional handling.** In a switch statement, if `default` is omitted and no branch matches, execution can continue without doing anything. For business commands like cancel/refund/state transition, this silent behavior is often hard to test. Choose an error response, an "unsupported" result, or a fallback value **per the business contract**, rather than implicitly treating unknown values as a valid action.

### 2.3. When should you keep using `String`?

`switch(String)` is especially readable when you **only handle fixed protocol tokens at the system boundary**: for example, `"CREATE"`, `"CANCEL"`, `"STATUS"`. Each branch expresses a concrete rule; changing a token in the input contract should be reviewed alongside the source code.

If multiple business layers have to compare the same strings repeatedly, each place might drift into `"CANCEL"`/`"CANCELED"` or miss a branch. That is the signal to convert raw tokens into a **controlled `enum` type** as soon as they are parsed.

## 3. Using `enum` for a fixed set of business concepts

An `enum` declares the set of valid values at the type level:

```java
enum Command {
    CREATE,
    CANCEL,
    STATUS
}
```

Instead of passing a `String` that could contain anything, business methods accept `Command`:

```java
static String describe(Command command) {
    return switch (command) {
        case CREATE -> "Created";
        case CANCEL -> "Cancelled";
        case STATUS -> "Status requested";
    };
}
```

This is an illustrative method placed **in the same class declaring `Command`**. The `switch expression` on an `enum` covers all declared constants, so no `default` is needed. When a developer adds a new constant to `Command` and recompiles, the compiler can detect switch expressions that no longer cover that constant. This helps avoid forgetting to update a business branch.

Advantages of `enum`:

1. **Named and strongly typed value set:** a signature `process(Command command)` is more self-describing than `process(String command)`.
2. **IDE/compiler support:** autocomplete, refactoring, catching type mix-ups and missing branches in switch expressions.
3. **Can attach data/behavior:** if each value has an external code, description, or specific policy, the `enum` can carry fields and methods instead of scattering strings around.
4. **Safe `==` comparison:** `enum` constants are unique instances of that enum type.
5. **Easier rule consistency across the app:** after parsing at the system boundary, core logic uses `Command` instead of re-parsing `String` multiple times.

Limitation: the `enum` constant set is fixed at compile time; **you cannot arbitrarily add new values from configuration while the application is running**. If a product supports plugins or a key catalog updated frequently without re-releasing the app, `enum` may not fit the **entire key list**.

### 3.1. Do not blindly call `Enum.valueOf` on arbitrary data

`Command.valueOf("CREATE")` returns `Command.CREATE`, whereas `Command.valueOf("create")` throws `IllegalArgumentException` because the name must match exactly; `null` is not accepted either. If the API needs an alias like `"new"` or lowercase input, **validate and convert explicitly at the system boundary**:

```java
static Command parseCommand(String raw) {
    if (raw == null || raw.isBlank()) {
        throw new IllegalArgumentException("Command is required");
    }

    return switch (raw.strip().toUpperCase(java.util.Locale.ROOT)) {
        case "CREATE", "NEW" -> Command.CREATE;
        case "CANCEL" -> Command.CANCEL;
        case "STATUS" -> Command.STATUS;
        default -> throw new IllegalArgumentException("Unknown command: " + raw);
    };
}
```

This is an **illustrative method**, to be placed in a class that has `enum Command`. `strip()` exists since Java 11; `Locale.ROOT` avoids dependence on the default locale when normalizing protocol tokens. Only normalize this way **if the input contract permits trimming whitespace and ignoring case**. For case-sensitive keys or those carrying specific Unicode meaning, keep them verbatim and match as specified.

If an enum constant is renamed during refactoring, `name()` changes as well. **Do not rely on `name()` or `ordinal()` as persistent storage codes in a database or public protocol** without a stability commitment. For external codes, declare a fixed `code` field and an explicit parser so renaming constants does not break legacy data.

### 3.2. Choose `switch(enum)` or put behavior inside the enum?

For a few shared branches, `switch(enum)` is usually transparent. When each constant has a persistent property or policy, you can attach attributes to the enum. If per-branch logic requires many dependencies or changes independently, consider a separate *strategy*/service selected by enum or map. Avoid forcing an enum into a "god class holding all business logic" with complex logic and hard-to-test dependencies.

## 4. Using `Map` when the task is lookup or handler dispatch

When the real question is **"for this key, what is the corresponding data or action?"**, `Map<K,V>` expresses that relationship directly.

### 4.1. Key → value mapping

```java
java.util.Map<String, Integer> priorities = java.util.Map.of(
    "LOW", 1,
    "NORMAL", 2,
    "HIGH", 3
);

Integer priority = priorities.get("NORMAL"); // 2
```

Using a data table is often easier to maintain than adding dozens of switch branches just to return constants. `Map.of` (available on modern JDKs) creates a map **unmodifiable via the map API**; it rejects `null` keys/values and duplicate keys at creation time. `Map.ofEntries` fits when declaring more entries than `Map.of`'s convenience overloads support.

**Do not rely on `Map.of` iteration order:** entry order is not guaranteed. If order matters (such as display priority), store it as explicit data or choose a structure with defined ordering rules.

### 4.2. Key → action mapping

```java
java.util.Map<String, java.util.function.Supplier<String>> actions =
        java.util.Map.of(
            "CREATE", () -> "Created",
            "CANCEL", () -> "Cancelled",
            "STATUS", () -> "Status requested"
        );

java.util.function.Supplier<String> action = actions.get("CREATE");

if (action == null) {
    throw new IllegalArgumentException("Unknown command");
}

System.out.println(action.get()); // Created
```

In this example, `Supplier<String>` is a handler taking no arguments and returning a result. For handlers requiring a request, you can use `Function<Request,Response>` or a clearly named business interface. A map separates the **dispatch table** from the **implementation of each action**. However, only register approved handlers; never instantiate or invoke classes via reflection from arbitrary user strings.

Maps support extensibility, yet **lack compiler exhaustiveness guarantees like a switch expression on an enum**. Missing keys in a map are discovered at runtime or in tests. Verify completeness at startup or via tests against the list of required keys.

### 4.3. Fixed maps, startup-registered maps, and `EnumMap`

- **Fixed lookup tables:** use `Map.of` or `Map.ofEntries`; explicit about declared data, with no need to mutate the registry at runtime.
- **Startup-time registries:** you can use `HashMap` to register handlers, validate key conflicts, and then publish an unmodifiable view with `Map.copyOf`. Avoid letting arbitrary code mutate the registry.
- **Tables that truly change concurrently at runtime:** you must design proper synchronization; `ConcurrentHashMap` is a tool for concurrent access/registration, yet does not automatically solve business consistency or handler execution ordering issues.
- **Enum keys:** consider `EnumMap<Command,Handler>`. It is dedicated to enum keys, representing a lookup table over a known constant set; you still must verify all handlers are registered and manage mutability.

Illustrative example when keys are already an enum:

```java
java.util.EnumMap<Command, String> messages =
        new java.util.EnumMap<>(Command.class);

messages.put(Command.CREATE, "Created");
messages.put(Command.CANCEL, "Cancelled");
messages.put(Command.STATUS, "Status requested");
```

The table above is a **snippet in the class that declared `Command`**, used when the requirement is mapping from an enum to a message. `EnumMap` itself is mutable; if shared across components requiring immutability, manage its lifecycle and mutation permissions accordingly.

## 5. Quick selection table by problem characteristics

| Design Question | `switch(String)` | `enum` + `switch` | `Map` / Lookup Table |
| --- | --- | --- | --- |
| Value set | Small, fixed in source | Finite, fixed by business domain model | Many keys or table built from data/registration |
| Input | String tokens such as commands, protocol codes | Value already parsed into business type | Key to look up data or handler |
| Does compiler catch missing branches? | Switch expression needs `default` for String; cannot infer domain categories | Enum switch expression can verify all enum constants | No; requires separate validation |
| Adding a new key | Edit source `case` | Edit enum declaration and usages | Add entry/handler per registration flow |
| Dynamic at runtime | No; `case` must be constant | Cannot add new enum constants at runtime | Possible, if map/registry is designed for mutation |
| Pure data mapping | Less direct as key count grows | Possible, though not necessarily concise | Best fit |
| Distinct behavior per branch | Good for a few simple branches | Good for finite business states/types | Good when separating independent handlers |
| Primary risks | Repeated literals, null, unknown values, long branches | Parsing external data, renaming constants, tangled dependencies | Missing keys, duplicate keys, mutation, handler authorization |

**There is no absolute `case`-count threshold** deciding which structure is faster/better. Prioritize **data modeling, rate of change, type checking, and code readability**. If performance truly affects the application, measure with a profiler/benchmark on a realistic workload rather than assuming `switch` is faster than `Map` or vice versa.

### Reference decision flow

```text
Is input an external String?
  ├─ Yes → Check null, format, aliases, and normalize per contract.
  │         │
  │         ├─ Closed business value set?
  │         │      └─ Parse String → enum → switch(enum) or EnumMap.
  │         │
  │         ├─ Just a few stable tokens, short logic?
  │         │      └─ Direct switch(String) at system boundary.
  │         │
  │         └─ Need a key → data/handler table?
  │                └─ Controlled Map/registry.
  │
  └─ No → If already an enum, keep the enum type; choose switch or EnumMap
              depending on branching logic vs. data lookup.
```

## 6. Complete Java 17+ example: three ways to solve the same problem

A service receives a command name as a `String`. There are three internal commands: `CREATE`, `CANCEL`, `STATUS`. The API also accepts alias `NEW` for `CREATE`, and in this example allows extra whitespace as well as case differences.

Create the file **`RoutingChoicesDemo.java`**:

```java
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.function.Supplier;

public class RoutingChoicesDemo {
    enum Command { CREATE, CANCEL, STATUS }

    private static final Map<String, Supplier<String>> HANDLERS = Map.of(
        "CREATE", () -> "Created",
        "CANCEL", () -> "Cancelled",
        "STATUS", () -> "Status requested"
    );

    static String normalize(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Command is required");
        }
        String key = raw.strip().toUpperCase(Locale.ROOT);
        if (key.isEmpty()) {
            throw new IllegalArgumentException("Command is required");
        }
        return key;
    }

    // Approach 1: direct switch on String at the data boundary.
    static String byString(String raw) {
        return switch (normalize(raw)) {
            case "CREATE", "NEW" -> "Created";
            case "CANCEL" -> "Cancelled";
            case "STATUS" -> "Status requested";
            default -> throw new IllegalArgumentException(
                    "Unknown command: " + raw);
        };
    }

    // Approach 2: parse String into business type first.
    static Command parseCommand(String raw) {
        return switch (normalize(raw)) {
            case "CREATE", "NEW" -> Command.CREATE;
            case "CANCEL" -> Command.CANCEL;
            case "STATUS" -> Command.STATUS;
            default -> throw new IllegalArgumentException(
                    "Unknown command: " + raw);
        };
    }

    static String byEnum(Command command) {
        return switch (Objects.requireNonNull(command, "command")) {
            case CREATE -> "Created";
            case CANCEL -> "Cancelled";
            case STATUS -> "Status requested";
        };
    }

    // Approach 3: normalize key then find handler in Map.
    static String byMap(String raw) {
        String key = normalize(raw);
        if (key.equals("NEW")) {
            key = "CREATE";
        }
        Supplier<String> action = HANDLERS.get(key);
        if (action == null) {
            throw new IllegalArgumentException("Unknown command: " + raw);
        }
        return action.get();
    }

    public static void main(String[] args) {
        System.out.println("String: " + byString(" new "));
        System.out.println("enum: " + byEnum(parseCommand("status")));
        System.out.println("Map: " + byMap("cancel"));

        try {
            byString("undo");
        } catch (IllegalArgumentException ex) {
            System.out.println("Invalid: " + ex.getMessage());
        }
    }
}
```

Compile and run with **JDK 17 or newer**:

```bash
javac --release 17 RoutingChoicesDemo.java
java RoutingChoicesDemo
```

**Stdout:**

```text
String: Created
enum: Status requested
Map: Cancelled
Invalid: Unknown command: undo
```

### What is happening?

1. **`normalize`** checks `null`, removes leading/trailing whitespace with `strip()`, and uppercases with `Locale.ROOT`. Because the example contract allows these transformations, `" new "` becomes `"NEW"`. If a real system requires exact tokens, **do not transform arbitrarily**.
2. **`byString`** resolves all branches directly on `String` values. For a few stable commands, the code is clear; with too many commands and side effects, the method can bloat.
3. **`parseCommand` then `byEnum`** cleanly separates understanding external data from processing business state. Inside the business layer, only the three valid `Command` values remain.
4. **`byMap`** uses the normalized command name to look up a `Supplier<String>`; the alias `NEW` must be mapped to the canonical key first. If there is no handler, the method reports an explicit error.
5. The `"undo"` case is recognized as an **unsupported** command; the program catches the error to demonstrate, though a real application should turn the error into an appropriate response at the HTTP/UI/CLI boundary.

**Three approaches giving the same result does not mean a project should use all three.** The program intentionally places three approaches side by side for comparison. In real business code, pick one primary structure and combine only when there is clear benefit: for example, a String parser outside, an enum in the core, and an `EnumMap` holding handlers.

## 7. Real-world scenarios and how to choose

### 7.1. API receiving an `action` field from HTTP/JSON

Suppose a request contains `{"action":"cancel"}`; the right flow is validating JSON and field types, confirming the action is permitted, and then **converting to a typed internal command** if it is a closed business concept.

```text
HTTP/JSON action: "cancel"
        |
        v
Validate + normalize per contract
        |
        v
Command.CANCEL
        |
        v
Service handles cancellation with proper permissions and state checks
```

Do not treat `rawAction` as the sole basis for granting authorization: a valid command name **does not mean the caller is allowed to execute it**. Perform authentication, authorization, and business state checks at the proper layer. If the action is invalid, return a clear input error; if valid but unauthorized, handle per the system's security rules.

### 7.2. UI displaying labels from status codes

If the task is purely `"OPEN" → "Open"`, `"CLOSED" → "Closed"` with multiple language entries, a **lookup table or localization mechanism** fits better than writing a large switch per language. If status codes belong to a closed domain and appear throughout the codebase, parse to an enum first and then look up messages by enum or stable code.

### 7.3. Tool with many independent operations

When each command has its own handler, dependencies, and tests, a **registry** such as `Map<String, CommandHandler>` (with an application-defined `CommandHandler` interface) helps manage the handler set. The registry can be constructed at startup from trusted components. If dynamic addition/removal is unnecessary, fixed registration via DI or `Map.of` may be simple enough; use a mutable registry only when genuinely required.

### 7.4. State machine with a known set of states

States `DRAFT`, `PUBLISHED`, `ARCHIVED` usually suit an `enum`. Transition logic can use `switch(enum)` along with pre/post-transition validation rules. If the transition table is large, you can use `EnumMap<State, Set<State>>` or an explicit state-machine model. **Never assume switching to a branch guarantees every transition is valid**; business condition checks are still required.

## 8. Input normalization: an intentional decision

Strings sent by users/APIs differ from constants in source code. Clarify explicitly:

- **Case-sensitive?** `switch(String)` is case-sensitive by default. If the contract specifies case-insensitivity, normalize or map in a controlled way. `toUpperCase(Locale.ROOT)` suits language-independent tokens, yet does not replace validating the allowed character set.
- **Trim whitespace?** `strip()` removes leading/trailing code points recognized by `Character.isWhitespace`; it does not automatically treat every invisible character alike. For exact protocols, extra whitespace may have to be rejected.
- **Which aliases are permitted?** For example, `NEW` and `CREATE` both map to `Command.CREATE`. The alias list must be explicit, avoiding "guess if close enough" when actions have high impact.
- **How are missing/invalid values handled?** Distinguish `null`, blank strings, unsupported commands, and supported commands the user is unauthorized to invoke.
- **Are external codes stable?** If APIs/DBs persist codes, decouple protocol codes from enum names so refactoring does not alter the wire format.

Do not treat normalization as a security layer: `toUpperCase` or `strip` only handles representation. After parsing, the program must still check access rights and resource state for the corresponding action.

### 8.1. Where can `enum.valueOf` be used?

If configuration controlled by **the application itself** guarantees exact enum names, `Command.valueOf(text)` can be concise enough. When receiving strings from users or contracts with aliases/independent codes, an explicit parser gives better error control and protocol stability.

### 8.2. Handling `null` in switch/map

- `switch(String)` with a `null` selector on standard Java 17 throws `NullPointerException`. The main example **never lets null reach switch** because `normalize` already reports an appropriate error.
- With maps, `Map.get(key)` can return `null` when a key is absent; with implementations permitting null values, returning `null` could also represent a stored value. Handler maps should avoid null values and define how missing keys are detected. `Map.of` rejects null at creation time.
- `switch(enum)` also requires a valid enum input; if null is possible, handle it beforehand or enforce data constraints such as `Objects.requireNonNull`.

## 9. Performance and maintainability

**Do not choose purely by Big-O on paper.** For `switch(String)`, the compiler typically generates hash-based matching plus `equals` checks to handle potential hash collisions. With `HashMap`, typical lookup has near-constant average cost; `EnumMap` is optimized for enum keys. Actual performance also depends on JIT, table size, data distribution, string allocation, handlers, and memory. For a handful of commands in a service, **network, I/O, and business logic** usually outweigh differences between dispatch mechanisms.

More important maintainability questions:

1. **When adding a new command, how many places need editing?** If strings must be hunted across layers, move to an enum/domain model or registry.
2. **Are missing handlers caught early?** A `switch expression` on an enum lets the compiler report missing branches; maps need tests/startup checks.
3. **Who owns keys and the input contract?** External tokens should have stable definitions, documentation, and tests.
4. **Could unintended actions execute?** Handlers must be application-registered and authorized before execution.
5. **Who is allowed to mutate the registry?** If truly mutable and concurrent, synchronization and mutation rules are needed; if fixed, an unmodifiable map carries lower risk.
6. **Are many abstraction layers needed?** For three short branches, a clear switch is usually simpler and easier to test than an elaborate plugin/handler-resolution framework.

**Minimum test coverage** should include: each valid key, aliases, case differences if permitted, `null`, empty strings, unsupported keys, unregistered handlers, and actions denied due to insufficient permissions. For enum switches, adding a constant requires recompiling and updating behavior. For handler maps, add a test verifying every required key has a handler.

## 10. Common pitfalls

**Pitfall 1 — Every string uses `switch(String)`.** If strings are merely names of a closed set of business states, converting to an enum expresses that in the type system. If the problem is simply key-value mapping, a map is more direct.

**Pitfall 2 — `enum` cannot accept JSON/HTTP input.** It can, with a parse/mapping step per contract. Avoid scattering `Enum.valueOf` across code and letting cryptic exceptions leak back to clients.

**Pitfall 3 — Switching to `Map` is automatically safe/complete.** A map does not know which keys are required. Missing keys, duplicate keys, null values, misregistered handlers, or mutating the registry across requests all require explicit controls.

**Pitfall 4 — `Map.of` lets you add handlers anytime.** Maps created by `Map.of` do not support mutation methods; if dynamic registration is needed, use an appropriate structure and lifecycle.

**Pitfall 5 — `default` silently ignores all unknown commands.** Unknown commands in critical APIs should produce intentional errors; default fallback is only reasonable when business rules specify that behavior.

**Pitfall 6 — `switch` needs no `null` handling.** On Java 17, standard switches require a non-null selector. Checking right at the data boundary yields clearer errors.

**Pitfall 7 — Calling `raw.toUpperCase()` is completely safe normalization.** Default uppercasing depends on locale and can cause surprises. For language-independent protocol codes, pick `Locale.ROOT` when appropriate and still validate character sets/aliases per contract.

**Pitfall 8 — `enum.ordinal()` is a durable storage code.** Enum order can shift when inserting or reordering constants; if durable codes are needed, use an explicitly defined `code` field.

**Pitfall 9 — Choosing architecture based on an unrepresentative microbenchmark.** Prioritize model clarity and reliability; optimize only when profiling data on a real application points to a bottleneck.

## 11. Self-assessment exercises

**Question 1.** A CLI parser accepts exactly three fixed keywords `start`, `stop`, `status` and only needs to return a short message. What to choose? — `switch(String)` is a sensible choice if logic is small, input is validated, and error branches are clear. If those three commands become concepts used across multiple layers, convert String to enum at the boundary.

**Question 2.** A system has three order states `NEW`, `PAID`, `CANCELLED`; multiple services process based on state. What to choose? — `enum OrderState` and an enum switch (or an appropriate state machine) define a consistent state set; transitions and permissions must still be checked.

**Question 3.** An application must map 300 error codes to descriptive messages configurable via settings. What to choose? — A validated and versioned `Map`/configuration table fits far better than a 300-branch switch or an enum hardcoding every message.

**Question 4.** Code calls `Command.valueOf("create")` when the constant is `CREATE`. Result? — `IllegalArgumentException`. If the contract permits case insensitivity, normalize and parse in a controlled way.

**Question 5.** A `Map<String,Handler>` registry lacks key `"CANCEL"`, yet the API still accepts that command. Who catches it? — The compiler does not automatically check key completeness; startup config validation or completeness tests are required.

**Question 6.** Should every HTTP action string be passed to `Class.forName(action)` to instantiate handlers dynamically? — No. External input must be checked against application-allowed keys and handlers, with authorization checked before execution.

**Question 7.** Should `EnumMap` be used when keys are already an enum and display labels must be looked up? — Yes, it is a suitable choice; manage missing values, localization if any, and mutability rules.

## 12. Authoritative references for verification

- [Oracle Java 17 — Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/17/language/switch-expressions-and-statements.html): differences between switch statements, switch expressions, and coverage requirements.
- [dev.java — Branching with Switch Expressions](https://dev.java/learn/branching-with-switch-expressions/): switch expression examples with enums, default branches, and fall-through.
- [Java SE 17 API — Map](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Map.html): `Map.of`, `Map.ofEntries`, `Map.copyOf`, and null/duplicate contracts.
- [Java SE 17 API — EnumMap](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/EnumMap.html): lookup tables keyed by enum.
- [Java SE 17 API — Enum](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Enum.html): `name()`, `ordinal()`, and `valueOf`.
- [Java SE 17 API — String](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html): `strip()`, `toUpperCase(Locale)`, and string operations.

**Takeaway:** `String` is **text data at the boundary**, `enum` is a **typed set of choices in the business model**, and `Map` is a **lookup relation from keys to values/actions**. Choose the structure based on problem nature, usage scope, extensibility, and error detection; ensure `null`, unsupported commands, and authorization are handled explicitly.