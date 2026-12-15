# Documenting Overridden Methods Under Inherited Contracts in Javadoc

> **Java 10 — Javadoc.** When a class overrides a superclass method or implements an interface method, **the contract seen by callers is defined by the parent type's API and the constraints in force**. Javadoc on the overriding method should neither copy-paste mechanically nor silently alter input conditions, results, exceptions, or state guarantees. The `javadoc` tool provides a **method description inheritance** mechanism supporting `{@inheritDoc}`, while `@Override` is an annotation that lets `javac` verify overriding. This lesson explains how to write contracts in the right place, inherit documentation safely, add implementation details, and verify generated HTML using `-Xdoclint:all -Werror` on modern JDKs. Only currently valid knowledge is used; examples run on JDK 17+.

## 1. What Should You Be Able to Do After This Lesson?

1. Distinguish **behavior/contract inheritance** of Java methods from **Javadoc content inheritance** performed by the standard doclet.
2. Place API contracts on the appropriate **interface** or superclass rather than letting implementations drift in their descriptions.
3. Clearly write **preconditions**, **postconditions**, nullability, return values, checked/unchecked exceptions, side effects, and ordering/thread-safety guarantees where relevant.
4. Know how to use `@Override` for compiler override verification without confusing that annotation with `{@inheritDoc}`.
5. Understand how the standard doclet inherits descriptions when an override **has no doc comment** or uses `{@inheritDoc}`.
6. Know that `@param`, `@return`, and `@throws` have specific inheritance rules; checked/unchecked exceptions are evaluated by **missing documentation items**, not simply by a "checked" label.
7. Understand parameter documentation matching by **position**, even when parameter names differ in the implementation.
8. Use `@implSpec`, `@implNote`, and `@apiNote` to separate public contracts from implementation details, and know how to register custom tags when generating HTML.
9. Spot mistakes such as strengthening preconditions, weakening postconditions, throwing unexpected exceptions, changing an empty result to `null`, or altering thread-safety without authorization.
10. Understand `{@inheritDoc}` applies only to **overriding method docs** in valid positions; never treat constructors, fields, overloads, or static-method hiding as overrides.
11. Create and verify three complete Java files `NameLookup.java`, `MapNameLookup.java`, and `LookupDemo.java`; the program produces **5 verified lines of stdout**.
12. Run `javadoc` to generate HTML and verify that the contract actually appears on the implementation page, rather than relying only on IDE tooltips.
13. Distinguish traditional Javadoc syntax `/** ... */` from **Markdown documentation comments `///`** introduced in JDK 23; do not put newer syntax into code required to run on Java 17.
14. Know review and CI workflows for API changes: contract tests, Javadoc DocLint, binary/source compatibility, and semantic compatibility evaluation.
15. Answer exercises on contract inheritance, documentation inheritance, and common mistakes.

## 2. Two Different Kinds of Inheritance: Contract vs. Documentation

Suppose there is an interface `NameLookup`:

```java
public interface NameLookup {
    Optional<String> find(String id);
}
```

This is an **illustrative snippet**, missing `import java.util.Optional`, so it is not a standalone file. The complete runnable version is in Section 7.

A class `MapNameLookup implements NameLookup` can override `find`. The Java compiler checks things such as:
- whether the method has a valid signature for overriding;
- whether it violates access modifier restrictions;
- whether the return type complies with covariant return type rules;
- whether declared checked exceptions violate parent type limits;
- whether a final/static/private method can be overridden.

Those are **Java language rules**. They exist even if neither method **has any Javadoc at all**.

Meanwhile, `javadoc`'s standard doclet can pull descriptions from the **overridden** method to display in the HTML of the **overriding** method. This is a **documentation generation rule**, not a JVM runtime operation or how Java performs dynamic dispatch.

| Aspect | Overriding in Java | Javadoc Inheritance |
| --- | --- | --- |
| Who performs it? | Language + compiler/JVM per JLS | `javadoc` standard doclet |
| Effect | Defines method overriding/dynamic dispatch, checked-exception and type rules | Populates description, `Parameters`, `Returns`, `Throws` in docs |
| Happens without Javadoc? | Yes | Docs may be empty or pulled from supertype |
| Is `{@inheritDoc}` needed for JVM to call the right method? | **No** | Tag inserts documentation text |
| Is `@Override` required to inherit Javadoc? | `@Override` is useful and recommended for compiler checks | The annotation **does not** control docs |
| What if an implementation breaks the contract? | Some violations are blocked by compiler; semantic violations can still compile | Docs cannot fix behavior; tests and review are needed |

### 2.1. Put Contracts at the Right Layer

For APIs with multiple implementations, the interface is the proper place to record **commitments every implementation must obey**:
- What are valid inputs? Is `null` accepted?
- If data is missing, return `Optional.empty()`, an empty list, or throw an exception?
- Can the output ever be `null`?
- Does it mutate state, perform I/O, caching, or transactions?
- Is it idempotent or thread-safe? State only if genuinely guaranteed.
- What exceptions are promised/defined, and when?
- Does parameter validation occur before or after side effects, if the contract considers order important?

If a subclass only changes the algorithm, **it must not silently alter the contract** just because it wrote fresh Javadoc.

### 2.2. Preconditions and Postconditions

A **precondition** is what the caller must satisfy before calling the API. For example: `id` must be non-null and non-blank.

A **postcondition** is what the API promises after processing valid input. For example: `find(id)` **never returns `null`**, returning `Optional.empty()` when no result exists.

For the exact same contract:
- Can an implementation **accept additional inputs** that the interface did not promise? In principle, widening accepted inputs does not break contract-compliant callers, though consistency/docs must be considered; callers should not rely on widened behavior through the shared API.
- An implementation **must not secretly reject inputs valid per the interface**, because that strengthens the precondition.
- An implementation **must not weaken output guarantees**, such as returning `null` instead of `Optional.empty()` or smuggling null via an unchecked cast.
- An implementation must respect published exception, side-effect, ordering, and concurrency guarantees.

This applies the substitution principle (behavioral subtyping). Java's type checker cannot automatically catch all such semantic violations.

## 3. Writing Contracts on the Interface and Adding Implementation Details

### 3.1. Example of an Accurate Contract

```java
/**
 * Finds a display name for a person identifier.
 *
 * <p>Identifiers are case-sensitive. A missing ID produces
 * {@link Optional#empty()}, never a {@code null} return value.
 *
 * @param id a non-null, non-blank identifier
 * @return the display name if found; otherwise an empty optional
 * @throws NullPointerException if {@code id} is null
 * @throws IllegalArgumentException if {@code id} is blank
 * @since 1.0
 */
Optional<String> find(String id);
```

This is an **illustrative method declaration inside an interface**, not a standalone file. It uses:
- an opening sentence describing the **meaning** of the method;
- `<p>` for a new paragraph in a **traditional Javadoc comment**;
- `{@link Optional#empty()}` creating a link to a real API;
- `{@code null}` rendering the `null` token safely without HTML escaping issues;
- `@param` stating input constraints;
- `@return` stating the result type and meaning;
- `@throws` for two unchecked exceptions intentionally published by the API;
- `@since` recording the version **of the library's API**, not automatically the Java version.

**Important:** `@throws` in Javadoc **does not create exceptions**. Actual code must throw the corresponding exception when the contract requires it. Also, omitting `throws NullPointerException` from the method signature is valid because it is an unchecked exception.

### 3.2. Where to Place Javadoc?

```java
/**
 * Finds a display name.
 */
@Override
public Optional<String> find(String id) {
    // ...
}
```

A comment starting with `/**` must stand **immediately before the declaration**, before annotations like `@Override` and modifiers. Do not put Javadoc after `@Override` expecting the standard doclet to attach it to the method cleanly.

For an implementation that already has a full interface contract, repeating "Finds a display name" is often **redundant**. Keep the supertype contract via `{@inheritDoc}` and add only what is genuinely specific to the implementation.

### 3.3. Contracts Are More Valuable When They State Edge Cases

Avoid writing only:
- "Gets name."
- "Returns a name."
- "Throws exception on invalid input."

Those sentences leave questions unanswered:
- What happens if the ID is missing?
- Are null/blank inputs valid?
- Is lookup case-sensitive?
- Can it ever return null?
- If missing due to timeout, is that conflated with "does not exist"?
- Can it be called concurrently?
- Is the result a snapshot or a mutable view?

Document only commitments that have been designed and tested; do not invent fake promises just to make Javadoc look "thorough".

## 4. `@Override`: Great for the Compiler, Does Not Create Contract Docs

`@Override` is a Java annotation (with `SOURCE` retention per JLS) that makes the compiler error if a declaration does not truly override/implement per language rules.

Example:

```java
@Override
public Optional<String> find(String id) {
    return Optional.empty();
}
```

This is an illustrative method snippet inside a class implementing `NameLookup`. The annotation helps catch typos like `findd` or mismatched signatures.

Yet `@Override` **does not**:
- copy every `@param` into the source comment;
- replace `{@inheritDoc}` where you want text inserted;
- guarantee that the code actually fulfills the interface's promises;
- require the JVM to emit a runtime artifact containing Javadoc;
- let a subclass override `private`, `static`, or `final` methods against language rules.

**Remember:** **`@Override` checks the declaration relationship; `{@inheritDoc}` works with documentation text**.

### 4.1. Overloading Is Not Overriding

Two methods `find(String id)` and `find(long id)` are **overloads** when both appear on the same class. A new method does not inherit another method's Javadoc contract **merely by sharing a name**. Putting `@Override` on an overload that does not match a supertype causes compilation to fail.

### 4.2. Constructors, Static Methods, and Fields

- **Constructors do not override** superclass constructors; do not put `{@inheritDoc}` in constructor Javadoc hoping to copy a contract.
- **Static methods** can undergo *hiding*, not instance overriding.
- **Fields** can undergo *hiding*, not method overriding.
- **Private methods** are not overridden in the sense of Java method contract inheritance.
- **Final methods** cannot be overridden.

For these reasons, never sprinkle `{@inheritDoc}` onto arbitrary declarations; the standard doclet will fail to find valid inherited content.

## 5. Which Parts of a Method Does the Standard Doclet Inherit?

Distinguish a **completely absent doc comment** from **partially omitted comment items**.

### 5.1. Omitting Javadoc on an Override

Illustrative example:

```java
@Override
public Optional<String> find(String id) {
    // ...
}
```

If this truly overrides `NameLookup.find`, the standard doclet **can look up and display documentation** from the corresponding supertype. This is **automatic inheritance by omission**. There is no requirement to add an empty comment to every override just to enable it.

However, for documentation to be copied, the description text **must be accessible in the source/documentation model**. If the interface exists only as a compiled binary classfile with no source doc comments for the standard doclet to read, do not expect the tool to fetch prose from a dependency's website automatically.

### 5.2. `{@inheritDoc}` in the Main Description

When an implementation needs extra description after the shared contract:

```java
/**
 * {@inheritDoc}
 *
 * <p>This implementation reads from a stable map snapshot.
 */
@Override
public Optional<String> find(String id) {
    // ...
}
```

The `{@inheritDoc}` tag inserts the **main description** from the parent method, and the supplemental text appears below it. The sentence "This implementation..." must be truthful and must not alter the meaning of "return empty if missing".

You can also **omit adding** main text and use `{@inheritDoc}` alone to express intentional reuse, as in the Section 7 lab.

### 5.3. `@param`, `@return`, and `@throws`

Per the **JDK 25 Documentation Comment Specification**:
- On an overriding method, missing documentation items can be treated as having a corresponding `{@inheritDoc}`.
- `@param` for parameters and type parameters can be inherited when validly omitted.
- `@return` is inherited when the method returns a value and the super method has a return description.
- `@throws` depends on **whether the exception is declared in the overriding method's `throws` clause**, and whether a corresponding description exists on the source method.
- For unchecked exceptions **absent from the `throws` clause**, the doclet **does not treat their `@throws` as missing items** to automatically copy down to the override.
- When you intentionally want unchecked exception descriptions displayed on the override's page, write **`@throws NullPointerException {@inheritDoc}`** and similarly for others.

Lab example:

```java
/**
 * {@inheritDoc}
 *
 * @throws NullPointerException {@inheritDoc}
 * @throws IllegalArgumentException {@inheritDoc}
 */
@Override
public Optional<String> find(String id) {
    // ...
}
```

This is an illustrative method inside a class implementing `NameLookup`; the complete runnable version is in Section 7. The main description and both `@throws` descriptions are inherited from the interface. `@param` and `@return` were automatically pulled by the doclet as eligible missing items. This was verified in real Javadoc HTML on JDK 24.

**Do not oversimplify this to "checked inherits automatically while unchecked does not".** The current rule is based on **documentation items** missing from the overriding declaration and how exceptions are declared, not simply the checked/unchecked distinction.

### 5.4. Parameter Inheritance When Names Change

Suppose an interface declares `search(String key, int limit)` and a subclass renames parameters to `search(String q, int size)`. Per the specification, `@param` documentation is **matched by position**, not by the name strings `key` or `limit`.

Still, if prose inside the comment mentions "`key` must...", that prose is not automatically rewritten to "`q`". Keep parameter names consistent whenever possible; if names differ, check the generated HTML and link references to avoid confusing prose.

### 5.5. `{@inheritDoc}` Has Specific Valid Positions

Per the JDK 25 spec, `{@inheritDoc}` is valid only within an **overriding method's documentation** in:
- main description;
- `@param` description;
- `@return` description;
- `@throws` description.

Do not use it in:
- Javadoc of a constructor, field, or class hoping to copy a parent class's description;
- `@since`, `@see`, or `@deprecated` assuming every block tag supports `inheritDoc`;
- a new method that overrides no matching declaration;
- an override whose supertype lacks the corresponding documentation item to insert.

**Important:** JDK 22 added the optional syntax `{@inheritDoc Supertype}` to name a specific supertype in certain cases. The classic **`{@inheritDoc}`** syntax remains the portable choice for codebases targeting Java 17; do not use JDK 22 syntax in examples run on JDK 17.

### 5.6. Multiple Superinterfaces or Superclass

When multiple supertypes have different descriptions, the standard doclet must choose an inheritance source. **Search rules can evolve across `javadoc` releases**; the JDK 25 spec defines the algorithm clearly, including searching superclasses, interfaces, and `Object` in a specified order.

Do not rely on an assumption like "interfaces always beat superclasses" across every Javadoc version. Safe practices:
1. Write non-conflicting contracts across supertypes.
2. If multiple types declare the method, clarify the contract on the highest appropriate type.
3. Write an explicit doc comment on the overriding method when disambiguation is needed.
4. Generate docs with the CI JDK and **inspect the HTML to confirm the right contract was chosen**.
5. Avoid writing an override implementing a contract incompatible with another superinterface.

## 6. Adding Implementation Details Without Changing the Contract

### 6.1. Distinguishing API Contract from Implementation Details

| Information | Where Should It Go? | Reason |
| --- | --- | --- |
| Valid parameters, result definition, errors | Interface/superclass contract Javadoc | Every implementation must obey |
| Choice of data structure | Implementation's `@implSpec` or `@implNote` | Does not force every implementation to use that structure |
| Cache, snapshot optimization details | `@implNote` or internal docs when appropriate | Not a shared public guarantee unless intentional |
| Guidance for callers using the API | Main description or `@apiNote` | Helpful to API users, not necessarily a runtime rule |
| Versioning/public lifecycle policy | `@since`, `@deprecated`, and changelogs | Never fabricate API history |
| Input/output examples | `{@code}`, `{@link}`, or `{@snippet}` on supporting JDKs | Avoid examples contradicting reality |

### 6.2. `@implSpec` and `@implNote` Are Custom Tags in the Standard Doclet

JDK sources and many projects use the tags:
- `@implSpec`: **Implementation Requirements** section, or describing the algorithm a specific implementation follows.
- `@implNote`: **Implementation Note** adding rationale, performance, or storage details.
- `@apiNote`: **API Note**, explaining usage guidance or caveats useful to callers.

These tags are **not Java keywords**, and in many setups they are **user-defined Javadoc tags** needing registration via the `-tag` option. Without registration, JDK 24 `javadoc -Xdoclint:all` may report **unknown tag. Unregistered custom tag?**, even though `javac` still compiles the Java source.

When using custom tags in this lab, the documentation tool is invoked with:

```bash
javadoc -quiet -Xdoclint:all -Werror -encoding UTF-8 \
  -tag "implSpec:a:Implementation Requirements" \
  -tag "implNote:a:Implementation Note" \
  -d docs -sourcepath src -subpackages demo.docs
```

This is **POSIX shell syntax** using `\` line continuations. On Windows PowerShell, run it on a single line (Section 7 gives the full command). The `a` flag here allows the custom tag on all declarations; larger projects can restrict locations per the `javadoc` manual. Colons `:` separate tag name, allowed locations, and heading title.

**Do not mix `@implSpec` in an interface contract Javadoc with a new constraint from one implementation that callers were never warned about.** Every implementation must still uphold the public contract, even while describing its own optimizations.

### 6.3. State Enough, Without Exposing Encapsulation-Breaking Details

Reasonable implementation notes:
- "This implementation searches a snapshot copied in the constructor."
- "Subsequent changes to the input map are not observed."

Unnecessary to publish:
- unstable internal buffer sizes;
- bucket counts or rehashing implementation details that may change;
- internal order of `Map.copyOf` (which makes no iteration-order guarantee);
- strict `O(1)` complexity unless backed by API contract/hardware guarantees;
- "never allocates" promises if GC/JIT/runtime can allocate during the call.

If a detail causes users to depend on internal implementation, evaluate whether it truly belongs in the public contract.

## 7. Complete Example Compiled and Verified with Javadoc HTML

The example set contains **three files in package `demo.docs`**, using JDK 17+ with only Java SE dependencies:
- `NameLookup` declares a single-method contract.
- `MapNameLookup` overrides `find`, using `{@inheritDoc}` and two `@throws ... {@inheritDoc}`; `@implSpec`/`@implNote` describe the **snapshot** without changing the contract.
- `LookupDemo` verifies results and snapshot lifecycle.

Below are **the complete files**, not imaginary snippets. This code compiled with **`javac --release 17 -Xlint:all`**, ran cleanly, and generated Javadoc HTML with **`-Xdoclint:all -Werror`** on OpenJDK 24.0.2.

### 7.1. NameLookup.java

Create `src/demo/docs/NameLookup.java`:

```java
package demo.docs;
import java.util.Optional;

/**
 * Provides lookup services for display names.
 * @since 1.0
 */
public interface NameLookup {
    /**
     * Finds a display name for a person identifier.
     *
     * <p>Identifiers are case-sensitive. A missing ID produces
     * {@link Optional#empty()}, never a {@code null} return value.
     *
     * @param id a non-null, non-blank identifier
     * @return the display name if found; otherwise an empty optional
     * @throws NullPointerException if {@code id} is null
     * @throws IllegalArgumentException if {@code id} is blank
     * @since 1.0
     */
    Optional<String> find(String id);
}
```

**This is where the contract is defined:** non-null, non-blank; when not found, `Optional.empty()`; return type `Optional<String>` and return value never null. `@since 1.0` here indicates the version of this sample API, **not Java 1.0**.

### 7.2. MapNameLookup.java

Create `src/demo/docs/MapNameLookup.java`:

```java
package demo.docs;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

/**
 * A lookup backed by an immutable snapshot of a map.
 * @since 1.0
 */
public final class MapNameLookup implements NameLookup {
    private final Map<String, String> names;
    /**
     * Copies the supplied name entries.
     *
     * @param source a map with non-null keys and values
     * @throws NullPointerException if the map, a key, or a value is null
     */
    public MapNameLookup(Map<String, String> source) {
        this.names = Map.copyOf(Objects.requireNonNull(source, "source"));
    }

    /**
     * {@inheritDoc}
     *
     * @implSpec This implementation searches the snapshot using
     * {@link Map#get(Object)}.
     * @implNote Later changes to the original input map do not affect
     * this lookup.
     * @throws NullPointerException {@inheritDoc}
     * @throws IllegalArgumentException {@inheritDoc}
     */
    @Override
    public Optional<String> find(String id) {
        Objects.requireNonNull(id, "id");
        if (id.isBlank()) {
            throw new IllegalArgumentException("blank id");
        }
        return Optional.ofNullable(names.get(id));
    }
}
```

Analysis:
- `@Override` lets `javac` verify method overriding.
- `{@inheritDoc}` pulls the main description from the interface.
- `@param` and `@return` are omitted because the standard doclet inherits them automatically.
- Both `@throws ... {@inheritDoc}` tags are written explicitly to pull unchecked exception descriptions into the override HTML.
- `@implSpec` describes `Map#get` on the snapshot; `@implNote` notes the effect when the caller mutates the original map.
- `Map.copyOf` creates an unmodifiable map holding the same entries at copy time, **not a deep copy of every object**. Here, keys and values are immutable `String`s, so there is no shared mutable value issue.
- `String.isBlank()` was added in Java 11; hence **this lab runs on JDK 17+**, and must not be advertised as Java 10-compatible source code.
- If ID is null, `Objects.requireNonNull` throws `NullPointerException`; if ID is blank, code throws `IllegalArgumentException`; if ID is missing, `Optional.ofNullable` returns `Optional.empty()`. Fully compliant with the interface contract.

### 7.3. LookupDemo.java

Create `src/demo/docs/LookupDemo.java`:

```java
package demo.docs;
import java.util.HashMap;
import java.util.Map;

/** Demonstrates a lookup whose contract is documented in an interface. */
public final class LookupDemo {
    private LookupDemo() {}
    /**
     * Runs a deterministic example.
     * @param args ignored command-line arguments
     */
    public static void main(String[] args) {
        Map<String, String> input = new HashMap<>();
        input.put("u1", "An");
        NameLookup lookup = new MapNameLookup(input);
        input.put("u1", "Binh");
        System.out.println("found: " + lookup.find("u1").orElse("none"));
        System.out.println("missing: " + lookup.find("u2").isEmpty());
        try {
            lookup.find(" ");
            System.out.println("blank rejected: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("blank rejected: true");
        }
        try {
            lookup.find(null);
            System.out.println("null rejected: false");
        } catch (NullPointerException expected) {
            System.out.println("null rejected: true");
        }
        System.out.println("caller map changed: " + input.get("u1"));
    }
}
```

**Why is this example valuable?** Callers use a **`NameLookup` reference** without needing to know the implementing class. They receive `Optional` matching the contract. After the caller changes `input` from `An` to `Binh`, `MapNameLookup` still returns `An` because of the map snapshot — an explicitly documented implementation detail that does not break the shared contract.

### 7.4. Directory Structure

```text
project/
└── src/
    └── demo/
        └── docs/
            ├── NameLookup.java
            ├── MapNameLookup.java
            └── LookupDemo.java
```

Create the matching directories before saving sources. No Maven/Gradle is needed for the lab. Invoke `javac` from `project`, where `src` resides.

### 7.5. Compile Commands

A command **independent of shell globbing** that runs in Bash or PowerShell when JDK 17+ is on `PATH`:

```bash
javac --release 17 -Xlint:all -d out src/demo/docs/NameLookup.java src/demo/docs/MapNameLookup.java src/demo/docs/LookupDemo.java
java -cp out demo.docs.LookupDemo
```

`javac` creates `out` automatically if the environment permits directory creation (create it beforehand if your build environment requires). Here the Windows classpath has only **one directory**, so there is no need to distinguish `:` vs `;` path separators.

### 7.6. Exact Stdout — 5 Lines

```text
found: An
missing: true
blank rejected: true
null rejected: true
caller map changed: Binh
```

These are the **exact 5 lines tested** on Java 24.0.2 with that exact source. Independent of locale, timezone, thread scheduling, or network. If you modify the source behavior, verify against the contract.

### 7.7. Generating Javadoc HTML, Checking DocLint and Custom Tags

On Bash/PowerShell, use a **single line** to avoid OS-specific line continuation differences:

```bash
javadoc -quiet -Xdoclint:all -Werror -encoding UTF-8 -tag "implSpec:a:Implementation Requirements" -tag "implNote:a:Implementation Note" -d docs -sourcepath src -subpackages demo.docs
```

This command was verified with **javadoc 24.0.2**:
- zero compiler or DocLint errors;
- generated `docs/demo/docs/NameLookup.html`;
- generated `docs/demo/docs/MapNameLookup.html`;
- contains the inherited description "Finds a display name...";
- contains `Parameters` and `Returns` accurately from the interface;
- contains `Throws` for `NullPointerException`/`IllegalArgumentException` with inherited text;
- contains **Implementation Requirements** and **Implementation Note** sections;
- contains a "Specified by" link back to `NameLookup.find`.

If you forget `-tag` on a Javadoc tool that has not pre-registered `@implSpec`/`@implNote`, it may report **unknown tag**. Add the docs build configuration rather than **deleting valid contract docs** to silence the warning.

### 7.8. HTML Output to Verify

| Component in `MapNameLookup.html` | Source | Meaning |
| --- | --- | --- |
| "Finds a display name..." | `NameLookup.find` | Main contract inherited |
| "non-null, non-blank identifier" | Interface `@param id` | Accurate caller restriction |
| "the display name if found..." | Interface `@return` | Non-null, empty semantics |
| `Throws: NullPointerException` | `@throws ... {@inheritDoc}` | Null input verification |
| `Throws: IllegalArgumentException` | `@throws ... {@inheritDoc}` | Blank input verification |
| Implementation Requirements | Local `@implSpec` | Snapshot lookup approach |
| Implementation Note | Local `@implNote` | Mutating original map has no effect |
| "Specified by" | Method override link | Clarifies interface relationship |
| Generated HTML location | `docs/demo/docs/MapNameLookup.html` | Can be opened in browser for QA |

**Do not just look at stdout** and assume Javadoc is finished. Runtime can pass while Javadoc is missing `@return`, has broken links, bad tags, or fails to build under `-Werror`.

## 8. Choosing Documentation Style Based on How Much the Override Differs

### 8.1. Case A — Implementation Has No Extra Information

If a simple method preserves the contract with no obligations/details worth publishing, you can **omit Javadoc on the override**; the standard doclet pulls docs from the supertype if reachable.

```java
@Override
public Optional<String> find(String id) {
    // Implementation compliant with the NameLookup contract.
}
```

This is only a structural sketch, **not a runnable method**: a comment is not a `return`. In real code, implement the full contract. This avoids copy-pasting prose that becomes stale when the interface changes.

### 8.2. Case B — Implementation Characteristics Need Explanation

Use `{@inheritDoc}` for the contract, plus `@implSpec`/`@implNote` or a **non-conflicting** extra paragraph for details:

```java
/**
 * {@inheritDoc}
 *
 * @implNote Results come from a stable snapshot taken at construction.
 */
@Override
public Optional<String> find(String id) {
    // ...
}
```

This snippet is **not standalone**, because `@implNote` requires custom-tag registration and the method is unimplemented. The complete version is in Section 7.

### 8.3. Case C — Clarifying Part of `@param`/`@return`

For instance, if an override preserves the contract yet wants a concrete example in `@return`:

```java
/**
 * {@inheritDoc}
 *
 * @return {@inheritDoc} For example, a missing ID yields
 *         {@code Optional.empty()}.
 */
@Override
public Optional<String> find(String id) {
    // ...
}
```

This is a **documentation illustration**, not a program. The added text merely illustrates with an example **compatible** with the return contract. Never write "returns null if missing", as that **changes the meaning** of the interface.

### 8.4. Case D — Interface Has a Broad Contract, Implementation Wants to Tighten It

Suppose the interface says "accepts any non-null ID", yet one implementation only handles IDs starting with `U-` and throws `IllegalArgumentException` on others. If `U-` is not a valid constraint in the interface, the implementation has **strengthened the precondition** and broken substitutability.

You cannot fix it with a sentence like:
```java
/**
 * {@inheritDoc}
 * Only accepts identifiers with prefix U-.
 */
```

Even if Javadoc builds, the code still violates the contract expected by clients programming to the interface. Architectural options:
- change the interface contract (as a managed breaking change) if all implementations and clients agree;
- design a new subtype/API with a distinct contract and do not substitute it for the interface where unsatisfied;
- or make the implementation handle/normalize all inputs valid under the interface.

Javadoc expresses contracts; **it does not substitute for contract design**.

## 9. Exception Contracts, Nullability, and Generic Return Types

### 9.1. Checked Exceptions Cannot Be Widened Arbitrarily

Suppose a supertype declares:
```java
interface Source {
    String read() throws java.io.IOException;
}
```

This is standalone Java type-declaration code without a `main`. An implementation may:
- keep `throws IOException`;
- throw a narrower checked subtype (within Java override rules);
- omit checked exceptions if none can be thrown.

However, it may not change to `throws Exception` or a broader/unrelated checked exception outside what the contract allows. `javac` blocks these violations. Javadoc should explain **when** `IOException` is thrown if the public method can throw it.

### 9.2. Unchecked Exceptions Can Break the Contract Even While Compiling

Exceptions like `IllegalArgumentException` and `NullPointerException` are unchecked, so the compiler does not require declaring them in the `throws` clause. That does not license implementations to arbitrarily:
- throw NPE on inputs the interface deems valid;
- throw IAE where the interface promises to return empty;
- skip null checks when the contract consistently promises NPE;
- reorder side effects and validation in ways that compromise caller safety, when order is part of the contract.

For publicly meaningful unchecked exceptions, document `@throws` right on the contract and **ensure the override's Javadoc exposes them fully** with appropriate tags.

### 9.3. Covariant Return Types Do Not Mean Changing Postconditions

Java permits certain covariant return types on overrides. Even so, a subtype must not return values violating the API's guarantees.

For example, if an interface returns `Collection<String>`, a subclass returning `List<String>` is type-valid in some declarations; yet if the interface guarantees an immutable snapshot, the subclass must not return a live mutable view against that promise.

With generic `Optional<String>`, an override returning `null` — even though the type system allows null references — breaks the `never null` postcondition. That is why **contract tests** are needed.

### 9.4. Do Not Confuse Javadoc `@throws` with Java's `throws` Clause

| Element | Purpose |
| --- | --- |
| `throws IOException` in signature | Part of **Java language type rules** |
| `@throws IOException ...` in Javadoc | Documents when the exception occurs |
| `{@inheritDoc}` inside `@throws` | Copies description from the matching supertype |
| `throw new IOException(...)` in code | Actually throws the exception at runtime |
| `@Override` | Verifies the declaration is an override |
| `@implSpec`/`@implNote` | Implementation docs; never throws exceptions by itself |

These elements are independent yet must stay consistent.

## 10. Class Hierarchies, Default Methods, and Multiple Implementations

### 10.1. Interface Default Methods Have Documentation Contracts

A `default method` carries an implementation, yet remains an API seen by callers. You can document the contract on the interface, and if an implementing class overrides it, it should preserve public behavior or publish intentional differences.

Illustrative example:

```java
interface Counter {
    /**
     * Returns a non-negative count of processed items.
     * @return count at the observation point
     */
    default long count() {
        return 0L;
    }
}
```

This is valid interface code. If an implementation wants `count` to reflect real counts, it can override it, yet **must not return negative numbers** or promise a linearizable snapshot if unguaranteed.

`@implSpec` on a default method often describes the default algorithm; if a subclass overrides with another approach, do not copy that `@implSpec` as if the old algorithm were still used. That is why **contract** and **implementation details** must be kept separate.

### 10.2. A Method Can Be Declared in Both a Superclass and an Interface

If a class extends a superclass and implements interfaces, method contracts can intersect. The standard doclet has rules for searching doc sources across the hierarchy depending on release and override shape. **Do not rely on matching method names alone** to assume documentation will definitely be inherited from your preferred source.

If two contracts conflict:
- review the type hierarchy design;
- resolve the API semantic conflict first;
- document the override explicitly when needed;
- inspect `javadoc` generated HTML after building.

### 10.3. Why Not Copy-Paste Descriptions onto Every Override?

Copy-pasting brings three risks:
1. **Drift:** the supertype updates its contract while old implementation docs do not update automatically.
2. **Contradiction:** two Javadoc pages describe `find`, yet one says return empty while the other says return null.
3. **Noise:** implementation docs become bloated, making real differences hard for readers to spot.

Even so, **`{@inheritDoc}` alone is not always enough**. When a class has notable behavior within contract scope or a specific guarantee worth publishing (snapshot, caching, concurrency), add it in the proper place.

## 11. Javadoc Toolchain and Modern Documentation

### 11.1. Traditional Javadoc Remains Valid on Current JDKs

Syntax:
```java
/**
 * Returns the number of active items.
 *
 * @return number of active items
 */
public long count() {
    return 0L;
}
```

This is an illustrative method inside a class. `/** ... */` is traditional, still supported by **JDK 25**; it is not legacy simply because newer syntax exists.

### 11.2. Markdown Documentation Comments Exist Since JDK 23

**JEP 467** brought Javadoc Markdown comments to **JDK 23**: using consecutive lines starting with `///`.

Example **applicable only when compiler/Javadoc are new enough (JDK 23+)**:

```java
/// Returns a display name.
///
/// {@inheritDoc}
///
/// @implNote This implementation uses a snapshot.
/// @param id a person identifier
public Optional<String> find(String id) {
    // ...
}
```

**This is only a syntax illustration, not a full implementation**, and must not be copied verbatim into a class built with `--release 17` because:
- `///` docs are supported only by JDK 23+ standard doclets.
- `{@inheritDoc}` must apply to a **genuinely overriding method** with a matching doc source.
- `@implNote` still requires custom-tag registration in the toolchain if used.
- `@param` entries must match the actual Java declaration.
- The code lacks a `return`, so the body must be completed before compiling.

For projects on JDK 17/21 compilers, **keep traditional `/** ... */`**; it remains sound and portable. Do not upgrade the JDK merely to change comment style unless the organization has a reason.

### 11.3. Do Not Use Javadoc to Replace Formal Specifications and Tests

Javadoc is a public documentation surface; it is valuable yet does not by itself guarantee:
- thread-safety, lock-freedom, or wait-freedom;
- absence of data leaks or side effects;
- transaction atomicity or rollback;
- `O(1)` performance;
- freedom from reflection/JNI/serialization bugs;
- library ABI compatibility;
- valid response data across all network/error cases.

High-risk commitments require corresponding **tests, invariants, and observability**.

### 11.4. When to Use `{@link}`, `{@code}`, and `{@snippet}`?

- `{@link SomeType#method()}` links to a valid declaration.
- `{@code null}`, `{@code Optional.empty()}` display literal code; they do not generate hyperlinks.
- `{@snippet ...}` is available on supporting JDKs (JEP 413 since JDK 18) for code examples with Javadoc toolchain validation/formatting.
- When running `javadoc` on JDK 17, do not use `{@snippet}` as if it existed there.
- Do not embed broken runtime examples inside snippets merely because Javadoc renders them nicely.

In the main runnable lesson, only traditional comments + `{@link}`/`{@code}` are used, compatible with JDK 17+.

## 12. Automating Javadoc Quality in CI

### 12.1. Recommended Quality Gate

| Step | Tool | What to Check |
| --- | --- | --- |
| Compile | `javac --release 17 -Xlint:all` | Override signatures, type safety, warnings |
| Unit/contract tests | JUnit or Java `main` assertions | Preconditions, postconditions, exception types |
| Javadoc generation | `javadoc -Xdoclint:all -Werror` | Links, syntax, missing tags, comment structure |
| Custom tag registration | `-tag implSpec...`/`-tag implNote...` | No unknown tags; sections displayed |
| HTML inspection | Generated docs / CI snapshot | `Parameters`, `Returns`, `Throws`, "Specified by" |
| API compatibility | Chosen compatibility tool + dependency review | Source/binary breakages |
| Runtime matrix | Supported JDK versions | Behavioral compatibility |
| Review | Maintainers/API owners | Contracts not silently loosened/tightened |

Do not treat `-Xdoclint:all -Werror` as proof of semantic correctness. It catches **documentation and reference issues** checkable by the doclet; it does not know which business behavior is "right".

### 12.2. Risk When Inheriting Docs from Dependencies

If you only have binary `.class` files for an interface from a dependency, generated docs of an implementation may **lack the main description** to inherit. This depends on whether sources are present on `sourcepath` and the doclet's documentation model. API project builds should provide:
- sources of interfaces/supertypes to document;
- properly configured `sourcepath`/`module-source-path`;
- verified links to external docs;
- a CI stage catching missing inherited descriptions.

**Do not assume `-link https://...` automatically downloads and inserts every Javadoc sentence from parent methods** the way real sources on `sourcepath` do.

### 12.3. A Method with Multiple Parameters

Generic example:

```java
interface Copier<T> {
    /**
     * Copies a value.
     *
     * @param source source object, never null
     * @param repeat number of copies, positive
     * @return the copied result
     * @throws IllegalArgumentException if repeat is not positive
     */
    T copy(T source, int repeat);
}
```

This is a **complete interface declaration**, while implementations depend on `T`. If an override renames `source` to `value` and `repeat` to `count`, inheritance matches by position. Do not copy `@param` prose manually and accidentally swap the order.

**Do not require every method to carry `@throws`** if it has no publicly meaningful exceptions; documentation should reflect reality rather than "hitting a tag quota".

### 12.4. Reviewing Changes to an Interface Contract

Suppose you change the contract of `find(null)` from "throw NPE" to "return empty":
- That is a **semantic API change**; even though the method signature is unchanged, existing implementations may continue throwing NPE.
- Never merely edit one Javadoc sentence on the interface and consider the task done.
- Assess compatibility impact on callers and implementations.
- Update contract tests run against all implementations.
- Update release notes/semver per library policy.
- Test behavior on supported JDKs.
- Consider introducing a new method if backward compatibility must be preserved.

Javadoc must follow design and testing, never jump ahead of code in a way that falsifies the contract.

## 13. Common Mistakes and Fixes

| Wrong Claim or Usage | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| “`@Override` copies Javadoc from the interface” | Annotation is not a doc inheritance mechanism | Use standard doclet + `{@inheritDoc}` or omission |
| “Every override must copy the full contract” | Prone to drift and contradictions | Document contract on supertype, inherit shared parts |
| “`{@inheritDoc}` makes an implementation compliant” | Docs do not alter runtime behavior | Contract tests and API review |
| “Just put `{@inheritDoc}` in constructors” | Constructors do not override | Write dedicated constructor docs |
| “Overload `find(long)` inherits `find(String)`” | Different signature, not an override | Write docs for the overload |
| “Static method hiding is overriding” | No instance override dispatch | Do not use `inheritDoc` as if overriding a method |
| “`{@inheritDoc}` works in any block tag” | Spec allows only main/param/return/throws | Place only in valid spots |
| “Unchecked `@throws` always auto-inherits with `{@inheritDoc}`” | Missing-item rule does not treat undeclared unchecked exceptions as missing | Write `@throws X {@inheritDoc}` when needed |
| “Renaming parameters loses docs” | Doclet matches `@param` by position | Check prose wording after inheritance |
| “Without interface source, Javadoc pulls text from classfiles” | Source doc prose is normally absent from bytecode | Supply sources when generating docs |
| “`@implNote` is a built-in tag always recognized” | Must be registered in many toolchains | Configure `-tag` before running |
| “Class HTML lacks `Specified by`, so compiler didn't override” | Javadoc model/source scope affects HTML | Compile with `@Override` and verify doc inputs |
| “Implementations can tighten inputs freely” | Breaks behavioral substitutability | Keep preconditions no stricter |
| “`Optional.empty` and `null` are alike” | `Optional` contract is not equivalent to null | Return empty when missing |
| “Having `@throws` in Javadoc makes code throw it” | Tag is prose only | Test actual exception throwing |
| “If source omits checked exceptions, override can throw any checked one” | Java override checked-exception constraints | Follow compiler rules |
| “`@since 1.0` means Java 1.0” | Can mean library API version | Clarify versioning policy |
| “`@implSpec` permits breaking the interface contract” | Implementation notes do not alter public API | Never describe contradictory behavior |
| “`-Xdoclint:all` proves thread-safety” | DocLint does not verify semantics | Concurrency tests / review |
| “JDK 17 already understands `///` Markdown Javadoc” | JEP 467 arrived in JDK 23 | Traditional docs for JDK 17/21 |
| “Every JDK shares the same supertype-search order” | Standard doclet spec can change by release | Pin CI Javadoc toolchain |
| “Every `@param` must be rewritten in subclasses” | Inheritance by omission exists | Add only genuinely needed notes |
| “`Map.copyOf` is a deep copy” | Creates an unmodifiable map, does not deep-clone values | Never promise mutable values are cloned |
| “Editing interface contract leaves implementations unaffected” | Documentation and behavior can diverge | Review contract tests for all classes |
| “Javadoc warnings should always be ignored in CI” | Can hide missing docs, broken links | Gate relevant warnings with `-Werror` |

## 14. Exercises with Answers

### Exercise 1 — Distinguishing Annotation and Inline Tag

**Prompt:** Is `@Override` a Javadoc tag that performs documentation inheritance?

**Answer:** No. `@Override` is a compiler-checked annotation; `{@inheritDoc}` is an inline Javadoc tag processed by the standard doclet.

### Exercise 2 — Omitting Comments on an Override

**Prompt:** An implementation keeps the exact contract and has no Javadoc on the overriding method. Will the standard doclet inherit method docs?

**Answer:** Yes, when a genuine override relationship exists and supertype source documentation is reachable. This is automatic inheritance by omission.

### Exercise 3 — `{@inheritDoc}` in Main

**Prompt:** An implementation has `/** {@inheritDoc} */`. Does this force the Java runtime to alter method dispatch?

**Answer:** No. It only tells `javadoc` to insert the main description. Runtime dispatch and compatibility follow Java language/JVM rules.

### Exercise 4 — Inheriting `@param`/`@return`

**Prompt:** The interface documents `@param id` and `@return`; the override uses `{@inheritDoc}` without declaring those two tags. Will the docs be pulled in?

**Answer:** Per the JDK 25 standard doclet, missing inheritable documentation items are treated as having `{@inheritDoc}`. In the JDK 24 lab, the HTML included both sections.

### Exercise 5 — Unchecked `@throws`

**Prompt:** The interface documents `@throws NullPointerException` without declaring it in Java's `throws` clause. The override has only main `{@inheritDoc}`. Is the NPE description guaranteed to appear on the override page?

**Answer:** Do not assume so. An unchecked exception is not treated as a missing `@throws` item if undeclared. Explicitly write `@throws NullPointerException {@inheritDoc}` when you need that text on the override HTML.

### Exercise 6 — Renaming Parameters

**Prompt:** The interface accepts `String key`; the implementation renames it to `String id`. Does the standard doclet match `@param` by name or position when inheriting?

**Answer:** By **position**. However, free-form prose in the description will not automatically replace every `key` with `id`; review the phrasing.

### Exercise 7 — Constructors

**Prompt:** Can you put `{@inheritDoc}` in a subclass constructor to pull docs from the superclass constructor?

**Answer:** No. Constructors do not override superclass methods. Write fresh docs for the constructor.

### Exercise 8 — `@implSpec` and `@implNote`

**Prompt:** The lab uses two custom tags; `javadoc -Xdoclint:all -Werror` reports `unknown tag`. How do you fix it?

**Answer:** Add `-tag "implSpec:a:Implementation Requirements"` and `-tag "implNote:a:Implementation Note"` to the Javadoc command or equivalent build plugin config. Avoid mechanically deleting useful content.

### Exercise 9 — Violating Postconditions

**Prompt:** The interface promises `Optional.empty()` when missing; the subclass returns `null`. Can `{@inheritDoc}` fix this?

**Answer:** No. The implementation violates the contract. Fix the code to return `Optional.empty()`; add a `missing` test case and inspect generated docs.

### Exercise 10 — Tightening Preconditions

**Prompt:** The interface accepts any non-null, non-blank ID. A subclass accepts only IDs starting with `U-` and throws on all other valid IDs. Is it substitutable?

**Answer:** Not under the existing contract. That strengthens the precondition. Either perform a managed contract/design change or make the implementation accept all valid inputs.

### Exercise 11 — Checked Exceptions

**Prompt:** The interface declares `read() throws IOException`. Can the override declare `throws Exception`?

**Answer:** No, because `Exception` is broader and violates Java override checked-exception rules. It may keep `IOException`, use an eligible subtype, or declare no checked exception.

### Exercise 12 — Same Method Name

**Prompt:** Do two methods sharing a name yet taking different parameters automatically inherit Javadoc from each other?

**Answer:** No, that is overloading. Javadoc method inheritance requires a genuine override relationship.

### Exercise 13 — `Map.copyOf` in the Lab

**Prompt:** The caller updates the input map from `u1→An` to `u1→Binh` after constructing `MapNameLookup`. What does `find("u1")` return in the lab?

**Answer:** Still `Optional.of("An")`; output `found: An`. `Map.copyOf` creates a snapshot of entries at construction time, not a live view of the original map.

### Exercise 14 — JDK 17 and Markdown Docs

**Prompt:** A project compiles on JDK 17. Should you write `///` Markdown Javadoc in new code expecting `javadoc 17` to understand it?

**Answer:** No. JEP 467 Markdown documentation comments arrived in JDK 23. For compiler/Javadoc 17 or 21, use traditional `/** ... */`.

### Exercise 15 — DocLint and Testing

**Prompt:** `javadoc -Xdoclint:all -Werror` succeeds. Can you conclude the code implements thread-safety and business semantics accurately?

**Answer:** No. DocLint verifies doc structure/links; contracts must be verified via tests, code reviews, and runtime monitoring where appropriate.

### Exercise 16 — Supertype Docs Outside `sourcepath`

**Prompt:** `javadoc` sees only the interface binary from a dependency; overriding methods lack expected docs. Next action?

**Answer:** Supply matching supertype sources/documentation model on `sourcepath`/module source path or write explicit descriptions on overrides, then inspect generated HTML. Do not assume external website links automatically copy prose text.

### Exercise 17 — Changing a Contract as a Breaking Change?

**Prompt:** Updating interface Javadoc from `find(null) throws NPE` to `find(null) returns empty` without changing the signature. Can this be a breaking change?

**Answer:** Yes, a **semantic breaking change**, because clients and implementations rely on the prior behavior. Requires API review, contract tests, versioning policy, and migration planning.

### Exercise 18 — Choosing the Best Documentation Strategy

**Prompt:** The interface has a complete contract; the implementation uses a map snapshot. Should you rewrite all `@param`/`@return` tags on the implementation or inherit docs and append notes?

**Answer:** Inherit shared content via `{@inheritDoc}`/omission, document the snapshot with `@implSpec`/`@implNote`, and add explicit `@throws ... {@inheritDoc}` for unchecked exceptions that need displaying. Then generate HTML and review.

## 15. Review and QA Checklist

- [ ] Method contracts live on the appropriate shared type (interface/superclass).
- [ ] Main description accurately states **behavior**, not just repeating the method name.
- [ ] `@param` states input constraints, nullability, and edge cases.
- [ ] `@return` clarifies results and missing/empty/null cases.
- [ ] `@throws` documents only exceptions belonging to the contract/implementation properly.
- [ ] Implementations neither tighten preconditions nor weaken postconditions.
- [ ] Public checked-exception declarations obey Java overriding rules.
- [ ] Overriding methods carry `@Override` for compiler verification.
- [ ] `@Override` is not confused with `{@inheritDoc}`.
- [ ] Automatic inheritance is used when there is nothing extra to publish.
- [ ] When using `{@inheritDoc}`, it appears in main/param/return/throws of an overriding method.
- [ ] Unchecked `@throws` needing visibility on override docs use explicit inheritance.
- [ ] Renamed parameters are reviewed because Javadoc matches by position.
- [ ] `{@inheritDoc}` is not used on constructors, fields, non-overriding overloads, or static hiding.
- [ ] Docs across two superinterfaces do not conflict.
- [ ] `@implSpec`/`@implNote`/`@apiNote` have matching `-tag`/tooling configuration.
- [ ] Implementation details do not accidentally become public guarantees.
- [ ] `{@link}` references point to real APIs with no broken links.
- [ ] Projects on JDK 17/21 do not treat `///` Markdown docs as already supported.
- [ ] Sources compiled with `javac --release 17 -Xlint:all`.
- [ ] `LookupDemo` runs producing the **exact 5 lines of stdout**.
- [ ] `javadoc -Xdoclint:all -Werror` builds docs cleanly when custom tags are registered.
- [ ] `MapNameLookup` HTML includes main description, Parameters, Returns, Throws, implementation notes, and "Specified by".
- [ ] Unit/contract tests cover null, blank, missing, and snapshot cases.
- [ ] DocLint results are not substituted for runtime tests or compatibility reviews.
- [ ] Supertype interface source docs are available in CI when inheritance is required.
- [ ] When contracts change, all implementations and clients are audited before release.

## 16. Summary

**Properly documenting overridden methods starts with designing a stable inherited contract.** An interface or superclass should specify what callers can rely on: valid inputs, results, exceptions, side effects, and key guarantees. Subclasses may swap algorithms, yet must never break those promises.

**`@Override` and `{@inheritDoc}` serve two distinct roles**: the compiler verifies the override relationship, while the standard doclet builds documentation by finding/inserting descriptions from supertypes. `@param`, `@return`, and `@throws` follow specific inheritance rules — especially for unchecked exceptions, never assume every `Throws` entry appears automatically if you only write `{@inheritDoc}` in the main description.

On the implementation, **record distinct details using `@implSpec`/`@implNote`** (registering custom tags when the toolchain requires) instead of copying the whole contract. Complete the workflow with **source compilation, generated HTML inspection, DocLint, and contract tests**. This practice remains valid on modern JDKs whether you use traditional Javadoc or Javadoc Markdown comments introduced in JDK 23.

## 17. Official References

1. [Oracle Java SE 25 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html): comment inheritance by omission, `{@inheritDoc}` in main/param/return/throws, missing items, and supertype search.
2. [Oracle Java SE 25 — The javadoc Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html): `-tag`, `-Xdoclint`, `-Werror`, `-sourcepath`/`-subpackages`, and standardizing generated docs.
3. [Oracle Java SE 25 — JavaDoc Guide](https://docs.oracle.com/en/java/javase/25/javadoc/javadoc-guide.pdf): traditional/Markdown docs, Javadoc tag kinds, and `{@inheritDoc}` examples.
4. [Oracle Java Language Specification 25 — Overriding (by Instance Methods)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.8.1): method overriding and signature/return/throws rules in class hierarchies.
5. [Oracle Java Language Specification 25 — @Override](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6.4.4): annotation verifying method overriding.
6. [Oracle — How to Write Doc Comments for the Javadoc Tool](https://www.oracle.com/java/technologies/javase/writing-doc-comments.html): style guide, preconditions, postconditions, exceptions, and doc consistency.
7. [OpenJDK JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467): `///` syntax since JDK 23, not required for JDK 17 codebases.
8. [Oracle Java SE 24 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/24/javadoc/using-markdown-documentation-comments.html): Javadoc Markdown and Javadoc tags in documentation.
9. [Oracle Java SE 25 API — Map.copyOf](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map)): snapshot contract of unmodifiable maps, does not deep-copy objects.
10. [Oracle Java SE 25 API — Optional.empty](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Optional.html#empty()): return value for missing-value cases.
