# Bit Flag Model and String Command Dispatch in Java

## 1. Integrated Practice Problem

A command-line tool needs to manage multiple toggleable states and process user commands as strings. For instance, the tool simulates four independent capabilities: `READ`, `WRITE`, `EXECUTE`, and `ADMIN`. The user types commands such as `grant read`, `revoke write`, `status`, or `deploy`. The program needs to:

1. Store the state of multiple capabilities in **a single integer** using **bit flags** (*bit flags/bitmask*).
2. Set, clear, and check flags **without affecting the remaining flags**.
3. Receive command strings, validate arguments, and route to the appropriate action using **`switch(String)`**, syntax added in Java 7 and still supported on current JDKs.
4. Distinguish between "having **all** required flags" and "having **at least one** flag in a group".
5. Handle empty cases, invalid argument counts, invalid flag names, or invalid command names; reject operations without sufficient conditions.
6. Verify with a standalone Java program, including output results.

This lesson uses **Java 7 language features that remain valid today**: binary literals (`0b...`), bitwise operators, and `switch` on `String`. For practical execution, use a currently supported JDK, such as JDK 17 or later. There is no need to run an end-of-life JDK 7.

> This is an **internal simulation for learning state representation**, not a real authorization system. In a security application, callers must not arbitrarily `grant` permissions to themselves; authentication, authorization, and auditing must be enforced in a trusted layer.

## 2. Representing Multiple Flags with a Bitmask

An `int` integer has 32 bits. With four independent states, place each flag at **a separate bit position**:

```java
private static final int READ    = 0b0001; // 1 << 0
private static final int WRITE   = 0b0010; // 1 << 1
private static final int EXECUTE = 0b0100; // 1 << 2
private static final int ADMIN   = 0b1000; // 1 << 3

private static final int ALL = READ | WRITE | EXECUTE | ADMIN;
```

This is a **declaration snippet inside a class**, not a standalone Java file.

| Flag | Bit index | 4-bit binary form | Decimal value |
| --- | ---: | --- | ---: |
| `READ` | 0 | `0001` | 1 |
| `WRITE` | 1 | `0010` | 2 |
| `EXECUTE` | 2 | `0100` | 4 |
| `ADMIN` | 3 | `1000` | 8 |
| `ALL` | 0–3 | `1111` | 15 |

Choose **powers of two** so each flag occupies a non-overlapping bit. If you use `READ=1` and `WRITE=3`, flag checks will overlap because `3` has two bits set. Name constants to describe domain meaning, avoiding scattering numbers `1`, `2`, `4` throughout the code.

Example `flags = READ | EXECUTE`:

```text
READ     0001
EXECUTE  0100
OR       ----
flags    0101  = 5
```

`flags` does not store a list of strings; it stores a **bit pattern**. Multiple flags can be combined without adding a separate `boolean` variable for each flag, which is useful for protocol/wire formats, standardized storage formats, or APIs requiring numeric masks.

## 3. Bitwise Operations to Know by Heart

Suppose `flags` is the state integer and `bit` is a valid flag:

| Goal | Expression | Example |
| --- | --- | --- |
| **Set** one or more flags | `flags |= bit` | `0101 \| 0010 = 0111` |
| **Clear** one or more flags | `flags &= ~bit` | `0111 & ~0010 = 0101` in low 4 bits |
| **Toggle** a flag | `flags ^= bit` | `0101 ^ 0001 = 0100` |
| Has **all** required flags? | `(flags & required) == required` | `0111 & 0110 == 0110` → `true` |
| Has **any** flag in group? | `(flags & candidates) != 0` | `0101 & 1010 != 0` → `false` |
| Has a single flag? | `(flags & READ) != 0` | `0101 & 0001` is non-zero |
| Clear all flags | `flags = 0` | `0000` |
| Reject out-of-list bits | `(flags & ~ALL) != 0` | Detect undefined bits |

The syntax `|=` is equivalent to `flags = flags | bit`. `&= ~` clears bits because `~bit` flips all bits of `int`, keeping `1` in every position except the positions to be cleared. The remaining bits are preserved under AND. Do not think of `~READ` as a 4-bit positive integer; in fact `~` affects all **32 bits** of `int`.

**Important distinction:** if `flags = READ` and `required = WRITE | EXECUTE`:

```java
boolean all = (flags & required) == required; // false
boolean any = (flags & required) != 0;        // false
```

If `flags = WRITE`:

```java
boolean all = (flags & required) == required; // false
boolean any = (flags & required) != 0;        // true
```

Do not check a required permission group with `(flags & required) != 0`: that operation only requires **one** of several flags. Conversely, `(flags & required) == required` when `required=0` evaluates mathematically to `true`. For "must have permission" checks, a mask of 0 should typically be rejected before execution; the program below actively enforces that policy.

### Binary literals and left shift operator

Java has supported `0b...` since Java 7. Flags can be defined using `1 << index` to generate powers of two. `1 << 3` produces `8`. However, `int` has exactly 32 bits; `1 << 31` sets the sign bit so the result is **negative**, while `1 << 32` actually shifts 0 bits (shift distance is masked to the low 5 bits), so it equals `1` again. For `long`, write `1L << index` and only use valid indices from 0 to 63; `1L << 63` is also the sign bit.

Do not construct flags from an unchecked user-supplied `index`. When there are more flags than fit in an integer and wire-format compatibility is unnecessary, consider `EnumSet` instead of managing bit-indices manually.

## 4. String-Based Command Dispatch

Since Java 7, a `switch` statement can accept `String` as its selector:

```java
switch (action) {
    case "status":
        // Display status
        break;
    case "reset":
        // Clear state
        break;
    default:
        // Unrecognized command
}
```

This is an **illustrative snippet inside a method with an `action` variable**, not a complete program.

String `case` labels are compared by **`String` content**, not by `==` (reference comparison). `case` labels must be suitable constant values. `switch` on `String` is case-sensitive: `"GRANT"` differs from `"grant"` unless normalized beforehand.

In a command-line parser, you should separate:

- **Action name**: `grant`, `revoke`, `has`, `status`, `deploy`, `reset`.
- **Arguments**: such as `read`, `write`; these can be lowercased with `Locale.ROOT` for ASCII command names, avoiding reliance on the machine's default locale.
- **Bitmask state**: mutated only **after** the command name, argument count, and flag name have all been verified as valid.

For example, `"  grant   WRITE  "` is cleaned with `trim()` and `split("\\s+")`; the command becomes `grant` and the flag name becomes `write` for matching. `String.trim()`/`\\s` in the example is sufficient for ASCII command syntax; a command language with quoted paths, escaping, multi-word arguments, or Unicode whitespace needs a dedicated tokenizer rather than trying to use `split` for every case.

**Avoid `switch(null)`** with traditional `switch(String)` syntax: a `null` selector throws `NullPointerException`. Handle `raw == null` before splitting and dispatching. Newer Java versions offer extended switch syntax, but `switch(String)` in the `case ...: break;` style remains valid and fits the scope of this lesson.

## 5. Standalone Integrated Program

To keep the example concise yet functional, the program manages **a 4-flag bitmask in memory** and steps sequentially through a fixed command script. Commands do not come from external input and are **not a production authorization mechanism**.

Create the file **`BitFlagCommandDemo.java`** matching the `public class` name:

```java
import java.util.Locale;

public class BitFlagCommandDemo {
    private static final int READ = 0b0001;
    private static final int WRITE = 0b0010;
    private static final int EXECUTE = 0b0100;
    private static final int ADMIN = 0b1000;
    private static final int ALL = READ | WRITE | EXECUTE | ADMIN;

    private int flags;

    private static boolean hasAll(int actual, int required) {
        return required != 0 && (actual & required) == required;
    }

    private static boolean hasAny(int actual, int candidates) {
        return (actual & candidates) != 0;
    }

    private static int flagOf(String token) {
        switch (token.toLowerCase(Locale.ROOT)) {
            case "read":    return READ;
            case "write":   return WRITE;
            case "execute": return EXECUTE;
            case "admin":   return ADMIN;
            default:        return 0;
        }
    }

    private static String names(int mask) {
        StringBuilder result = new StringBuilder();
        if ((mask & READ) != 0) result.append("READ,");
        if ((mask & WRITE) != 0) result.append("WRITE,");
        if ((mask & EXECUTE) != 0) result.append("EXECUTE,");
        if ((mask & ADMIN) != 0) result.append("ADMIN,");

        if (result.length() == 0) return "NONE";
        return result.substring(0, result.length() - 1);
    }

    private static String bits(int mask) {
        if ((mask & ~ALL) != 0) {
            throw new IllegalArgumentException("unknown bits");
        }

        return "0b" + String.format(
                Locale.ROOT, "%4s", Integer.toBinaryString(mask))
                .replace(' ', '0');
    }

    public void execute(String raw) {
        if (raw == null || raw.trim().isEmpty()) {
            System.out.println("ERROR empty command");
            return;
        }

        String[] parts = raw.trim().split("\\s+");
        String action = parts[0].toLowerCase(Locale.ROOT);

        switch (action) {
            case "grant":
            case "revoke":
            case "has": {
                if (parts.length != 2) {
                    System.out.println(
                            "ERROR usage: " + action + " <flag>");
                    break;
                }

                int bit = flagOf(parts[1]);
                if (bit == 0) {
                    System.out.println(
                            "ERROR unknown flag: " + parts[1]);
                    break;
                }

                if ("grant".equals(action)) {
                    flags |= bit;
                    System.out.println(
                            "GRANT " + names(bit) + " -> " + bits(flags));
                } else if ("revoke".equals(action)) {
                    flags &= ~bit;
                    System.out.println(
                            "REVOKE " + names(bit) + " -> " + bits(flags));
                } else {
                    System.out.println(
                            "HAS " + names(bit) + " = " + hasAll(flags, bit));
                }
                break;
            }

            case "status":
                if (parts.length != 1) {
                    System.out.println("ERROR usage: status");
                    break;
                }
                System.out.println(
                        "STATUS " + bits(flags) + " " + names(flags));
                break;

            case "deploy":
                if (parts.length != 1) {
                    System.out.println("ERROR usage: deploy");
                    break;
                }
                boolean permitted = hasAll(flags, WRITE | EXECUTE);
                System.out.println(permitted
                        ? "DEPLOY allowed"
                        : "DEPLOY denied: needs WRITE and EXECUTE");
                break;

            case "reset":
                if (parts.length != 1) {
                    System.out.println("ERROR usage: reset");
                    break;
                }
                flags = 0;
                System.out.println("RESET " + bits(flags));
                break;

            default:
                System.out.println(
                        "ERROR unknown command: " + parts[0]);
        }
    }

    public static void main(String[] args) {
        BitFlagCommandDemo demo = new BitFlagCommandDemo();
        String[] script = {
            "status", "grant read", "grant WRITE", "status",
            "has read", "has admin", "deploy", "grant execute",
            "deploy", "revoke write", "deploy", "grant unknown",
            "grant", "status", "reset", "dance"
        };

        for (String command : script) {
            demo.execute(command);
        }

        // Check "any" on an example independent of demo.flags.
        System.out.println("ANY write/admin = "
                + hasAny(WRITE, WRITE | ADMIN));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac -encoding UTF-8 BitFlagCommandDemo.java
java BitFlagCommandDemo
```

Verified output with a current Java compiler:

```text
STATUS 0b0000 NONE
GRANT READ -> 0b0001
GRANT WRITE -> 0b0011
STATUS 0b0011 READ,WRITE
HAS READ = true
HAS ADMIN = false
DEPLOY denied: needs WRITE and EXECUTE
GRANT EXECUTE -> 0b0111
DEPLOY allowed
REVOKE WRITE -> 0b0101
DEPLOY denied: needs WRITE and EXECUTE
ERROR unknown flag: unknown
ERROR usage: grant <flag>
STATUS 0b0101 READ,EXECUTE
RESET 0b0000
ERROR unknown command: dance
ANY write/admin = true
```

The final line demonstrates `hasAny(WRITE, WRITE | ADMIN)` using a **separate expression**, not the state of `demo` after `reset`. It returns `true` because the `WRITE` bit is present in the candidate group `WRITE | ADMIN`.

### Step-by-step analysis

1. Initially `flags=0000`, so `status` returns `NONE`.
2. `grant read` applies `|= 0001`, yielding `0001`. `grant WRITE` is lowercased for recognition and additionally sets bit `0010`, yielding `0011`. The two flags do not overwrite each other.
3. `has read` checks `(0011 & 0001)==0001` → `true`; `has admin` checks `(0011 & 1000)==1000` → `false`.
4. `deploy` requires **simultaneously** `WRITE | EXECUTE = 0110`. Initially `0011 & 0110 = 0010`, which is short of `0110`, so it is denied.
5. `grant execute` produces state `0111`; then `0111 & 0110 = 0110`, so `deploy` is allowed.
6. `revoke write` applies `&= ~0010`, returning state to `0101`. The next `deploy` is denied again even though `EXECUTE` remains enabled.
7. `grant unknown` does not map to a valid bit; `grant` is missing an argument, and `dance` is an invalid command name. All three only print an error and **do not update state**.
8. `reset` sets `flags=0`, clearing all flags. The `ADMIN` flag in the demo is **an independent bit**, not automatically permitting `deploy`; if a rule like "admin possesses all capabilities" is desired, you must define the business rule explicitly, implement it, and test it.

## 6. Why Are String Dispatch and Bitmask Updates Separated?

A command processor has three distinct logical layers:

```text
Input string
    |
    v
Check null/empty, split tokens, normalize command name
    |
    v
switch(action) -> validate argument count and map flag name
    |
    v
Execute the appropriate bitwise operation on state
    |
    v
Controlled result or error
```

Layering separates a **valid command** from a **valid argument**. For example, `grant banana` has action `grant` but a nonexistent flag; updating state just by looking at the command name would introduce hard-to-detect bugs. In the program, `flagOf` returns `0` as a signal for "no matching flag", because all real flags are non-zero. For larger APIs, you can return an `enum` or `Optional` and handle errors more explicitly.

`switch` does not automatically guarantee input validation, does not bound token counts, and does not block dangerous actions. Validation checks come **before** state mutation. For unknown commands, use `default` to report a clear error rather than failing silently. With colon-style `:` cases, place `break`/`return` properly: forgetting `break` can cause execution to *fall through* into the next case.

The demo intentionally groups three labels—`grant`, `revoke`, and `has`—into a single block and then selects the operation based on the action name. This is **intentional fall-through only across empty case labels**, ending with `break`. For larger command sets, split into dedicated handlers with single responsibilities to reduce confusion.

## 7. What Properties Do Bit Flags Have and How Should They Be Tested?

Important algebraic properties:

- **Setting the same flag again is idempotent:** `(flags | READ) | READ == flags | READ`.
- **Clearing the same flag again is idempotent:** `(flags & ~READ) & ~READ == flags & ~READ`.
- **Toggling a flag twice restores the previous state:** `(flags ^ READ) ^ READ == flags`. Therefore `^=` is a **toggle** operation, not a substitute for "ensure set" or "ensure cleared".
- **Preserves other flags:** setting/clearing `WRITE` must not alter `READ`/`EXECUTE`/`ADMIN` bits.
- **Valid flag set:** `(flags & ~ALL) == 0`. Use this check when receiving a mask from a file, network, database, or external API.
- **Requiring multiple flags:** `hasAll(flags, WRITE | EXECUTE)` must be `false` if only one of the two is set. Meanwhile `hasAny(...)` can be `true`.

Minimum test table:

| Initial state | Command/check | Expected result |
| --- | --- | --- |
| `0000` | Set `READ` | `0001` |
| `0001` | Set `READ` a second time | `0001`, unchanged |
| `0001` | Set `WRITE` | `0011` |
| `0011` | Clear `READ` | `0010` |
| `0010` | Check `READ \| WRITE` with `hasAll` | `false` |
| `0010` | Check `READ \| WRITE` with `hasAny` | `true` |
| `0110` | Check `WRITE \| EXECUTE` with `hasAll` | `true` |
| `0110` | Clear `WRITE` twice | `0100` |
| `0000` | Empty/invalid command/invalid flag | State unchanged, error reported |
| `1111` | Input mask with bits outside `ALL` | Rejected per system contract |

This table lists **behavioral test cases**, not commands of a single sequential run. When writing unit tests yourself, create a fresh instance for each case and assert the mask/output; avoid test-order dependencies.

## 8. When to Use int/long, When to Use EnumSet?

Using `int` as a bitmask is convenient when you need **fixed numeric values** in standardized protocols/formats, interoperating with APIs that accept bit flags, or very compact storage. `long` provides more flag positions but is still limited to 64 bits and has a sign bit. Limitations of manual bitmasks include difficulty catching mixed-up flag groups and easily forgetting out-of-range bit checks.

For a fixed set of options **used purely within Java code**, `EnumSet` is usually easier to read and more type-safe:

```java
import java.util.EnumSet;

enum Permission {
    READ, WRITE, EXECUTE, ADMIN
}

// Place the following inside a method:
EnumSet<Permission> permissions =
        EnumSet.of(Permission.READ, Permission.WRITE);

permissions.add(Permission.EXECUTE);
boolean mayDeploy = permissions.containsAll(
        EnumSet.of(Permission.WRITE, Permission.EXECUTE));
permissions.remove(Permission.WRITE);
```

These are **illustrative snippets**, not a standalone Java file. `EnumSet` is compactly implemented and optimized for enum values; it avoids manually picking shift indices and naming `int` variables for each flag group. However, `EnumSet` does not automatically replace a standardized numeric mask in an external protocol; if wire-format exchange is required, explicit encoding/decoding must be defined.

**Do not pack multiple unrelated flag meanings into one int** and apply bitwise operators between them: the compiler cannot tell the difference between a "document state" mask and an "operation permission" mask. Place each group in its own wrapper/class, or use enums where appropriate.

## 9. Practical Prerequisites Before Extending the Exercise

**User command input:** the fixed example uses `String[] script`. To read real commands from the console, you can use `BufferedReader` with `InputStreamReader(System.in, StandardCharsets.UTF_8)` inside try-with-resources; read line by line, reject overly long lines or abusive input, and call `execute(line)`. Never concatenate command strings and pass them to a shell or SQL; `switch(String)` is only in-code dispatch, not a sandboxing mechanism.

**Normalization:** `toLowerCase(Locale.ROOT)` fits published ASCII-style keywords (`grant`, `status`...). If command/argument names are required to be case-sensitive, do **not** force lowercase; write the rules explicitly. Never use `==` to compare `String` content.

**Shared state:** the demo uses `private int flags` in a single instance, accessed sequentially from one thread. If multiple threads concurrently toggle flags, `flags |= bit` is a read–modify–write operation and can **lose updates**; merely adding `volatile` does not make this operation atomic. Use synchronization or `AtomicInteger` with appropriate update operations on a current Java runtime, and keep check/modify consistent if business logic requires it.

**Storage/exchange:** when deserializing a numeric mask, verify `(incoming & ~ALL) == 0` before accepting it. Define schema versioning, bit meanings, and handling of unknown bits. Do not reuse the same bit for a different meaning in a later version; that will cause old data to be misinterpreted.

**Security:** `grant` in the example only simulates computation and carries no real authorization authority. Sensitive decisions must rely on permissions established from a trusted source, verified on the backend, and following the principle of least privilege. Never treat a numeric flag arriving from a client or request as proof of valid permission.

**Optimization:** when handling a simple set of 4–10 flags, the cost difference between `switch`/`Map`/`EnumSet` is usually negligible compared to I/O. Prioritize correctness, readability, and testability; do not optimize prematurely by guesswork. As the command set grows with varied arguments and semantics, separate parser, router, and handlers instead of bloating a single `switch`.

## 10. Common Mistakes

1. **Defining non-power-of-two flags:** e.g., `READ=1`, `WRITE=3` causes two flags to share bits; use `1 << n` or disjoint binary literals.
2. **Using `+` instead of `|` to set a flag:** setting the same flag a second time with addition alters other bits; `OR` is the proper bit-setting operation.
3. **Using `^` to "ensure a flag is on":** XOR only flips the bit. Set with `|`, clear with `& ~`.
4. **Using `(flags & required) != 0` for operations requiring all permissions:** this expression only checks at least one bit, leading to over-permissive authorization.
5. **Failing to check for a `0` mask or unknown bits:** `hasAll(flags, 0)` evaluates to `true` by pure arithmetic; reject it if business rules disallow empty requirements.
6. **Forgetting `break` in a `case:`-style `switch`:** a command can unintentionally execute into the next branch.
7. **Not handling `null`:** `switch(String)` on null throws `NullPointerException`; check beforehand.
8. **Trusting input command data:** flag names, argument counts, length/format, and caller permissions must all be verified.
9. **Confusing command dispatch with authorization:** `switch` transfers control flow in code; it does not prove the caller is allowed to execute the command.
10. **Misunderstanding shift distance:** `1 << 32` does not create bit 32 of an `int`—it wraps back to bit 0; use the right type/structure and validate indices.
11. **Sharing unsynchronized mutable state:** updates can be lost when multiple threads execute `|=` or `&=`.
12. **Assuming `String` matching is automatically case-insensitive:** `switch("GRANT")` does not match `case "grant"` without normalization.
13. **Using signed integer bits carelessly:** the highest bit of `int`/`long` makes numeric masks negative; this does not break bitwise logic, but must be understood when storing, displaying, and comparing.

## 11. Self-Practice Exercises with Answers

**Exercise 1.** Given `flags = 0b0101`, execute `flags |= WRITE`, then `flags &= ~READ`. What is the result?

**Answer:** `0101 | 0010 = 0111`, then `0111 & ~0001 = 0110`. `WRITE` and `EXECUTE` remain set.

**Exercise 2.** Given `flags = 0b0010` and `required = WRITE | EXECUTE`, what do `hasAll(flags, required)` and `hasAny(flags, required)` return?

**Answer:** `false` and `true`. `flags` has `WRITE` but lacks `EXECUTE`.

**Exercise 3.** Why must running `grant read` twice never turn the flag into `0b0010`?

**Answer:** `flags |= READ` is a bitwise OR, setting bit 0 to 1 while leaving other bits unchanged. Using addition or XOR would produce wrong results when the flag is already set.

**Exercise 4.** How does the program process the command `" grant    ADMIN "`?

**Answer:** `trim`/`split("\\s+")` produces two tokens, `grant` and `ADMIN`. `flagOf` normalizes using `Locale.ROOT` and returns the `ADMIN` bit; that bit is turned on in state. However, `ADMIN` **does not automatically imply** all other bits.

**Exercise 5.** Should a Java client be allowed to send `flags=0b1111` to prove the user is permitted to `deploy`?

**Answer:** No. A client-supplied numeric mask is spoofable data; the backend must retrieve permissions from a trusted source and verify them. The example only demonstrates state representation and control flow.

**Exercise 6.** When there are hundreds of enum-based states and no numeric mask is needed in a protocol, what structure should be considered?

**Answer:** `EnumSet`, because it provides a strongly typed set API without manual bit-position management.

### Official Java Documentation

- [Java Language Specification — bitwise `&`, `|`, `^` and shift operators](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-15.html)
- [Java Language Specification — `switch` statement](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-14.html)
- [Java SE API — `EnumSet`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/EnumSet.html)
- [Java SE API — `Locale.ROOT`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html)
