# Java 14: Distinguishing Introduction Milestones from Permanent Feature Milestones

## Objectives

After this lesson, you will be able to:
- Explain why the statement "feature X exists in Java 14" is not enough to conclude that X was already a standard feature in Java 14.
- Distinguish **first appearance**, **first/subsequent preview**, and **permanent (standard) release** based on release documentation and JEPs.
- Correctly identify the milestones for `switch expressions`, `records`, pattern matching for `instanceof`, and `text blocks`.
- Read modern Java code based on the version in which each feature became standard, avoiding reapplying outdated preview syntax.

## 1. "Introduced" does not mean "permanent"

A feature can go through multiple releases before becoming a standard part of the language or API:

1. **First appearance**: the first JDK release that provides the feature for users to try or use. Its status at that time—such as **Preview**—must be noted alongside it.
2. **Preview**: the feature has a specification and implementation for experimentation, but its design may still be adjusted after feedback. Language/VM preview features must be explicitly enabled when compiling and running. A preview may be re-previewed, standardized, or withdrawn; there is no guarantee every preview will become permanent.
3. **Standard / Permanent**: the language version that accepts the feature as a standard component. Code targeting the permanent version no longer needs preview flags for that feature. From this point on, standard Java compatibility rules apply to the standardized feature.

Therefore, ask two separate questions:

- **In which JDK was the feature first introduced, and with what status?**
- **In which JDK did the feature become standard?**

For example, "`records` appeared in Java 14" is accurate if understood as **first preview**; saying "`records` has been a standard feature since Java 14" is wrong. The standard milestone is **Java 16**.

**Terminology note:** Java 14 also included library, tooling, VM changes, and APIs in various experimental states. You cannot deduce the preview/standard status of every JEP from the version number alone; you must check **the title, status, and history of that specific JEP**.

## 2. Key milestones to remember when looking back at Java 14

| Feature | First appearance | Status in Java 14 | Milestone when standardized | JEP confirming standard milestone |
|---|---|---|---|---|
| **Switch expressions** (`switch` returning a value) | Java 12 — Preview; Java 13 — Second Preview | **Permanent right in Java 14** | **Java 14** | [JEP 361](https://openjdk.org/jeps/361) |
| **Records** (`record`) | **Java 14 — First Preview** | Preview; Java 15 continued Preview | **Java 16** | [JEP 395](https://openjdk.org/jeps/395) |
| **Pattern matching for `instanceof`** | **Java 14 — First Preview** | Preview; Java 15 continued Preview | **Java 16** | [JEP 394](https://openjdk.org/jeps/394) |
| **Text blocks** (multi-line strings `"""`) | Java 13 — First Preview | **Second Preview in Java 14** | **Java 15** | [JEP 378](https://openjdk.org/jeps/378) |

Three different conclusions can all be true about Java 14:

- **"Introduced in Java 14"**: true for `records` and pattern matching for `instanceof`, provided **preview** is explicitly noted.
- **"Refined / re-previewed in Java 14"**: true for `text blocks`, which had previously appeared in Java 13.
- **"Became permanent in Java 14"**: true for `switch expressions`, which had been in preview since Java 12.

### 2.1. Switch expressions — Java 14 is the permanent milestone, not the first milestone

- Java 12: [JEP 325](https://openjdk.org/jeps/325) — First Preview.
- Java 13: [JEP 354](https://openjdk.org/jeps/354) — Second Preview; value-returning mechanism adjusted toward `yield`.
- **Java 14: [JEP 361](https://openjdk.org/jeps/361) — standardized.**

Current standard syntax:

~~~java
String level = switch (score) {
    case 10 -> "Excellent";
    case 9, 8 -> "Good";
    default -> "Other";
};
~~~

This is an **illustrative snippet**, assuming the variable `score` is an already-declared `int`. Here `switch` is an expression that returns a value; the arrow form `->` does not fall through. When a branch uses a block and needs to return a value, use `yield`. Do not use syntax variants from the Java 12 preview in new code.

### 2.2. Records — introduced in Java 14, permanent in Java 16

- **Java 14: [JEP 359](https://openjdk.org/jeps/359) — First Preview.**
- Java 15: [JEP 384](https://openjdk.org/jeps/384) — Second Preview.
- **Java 16: [JEP 395](https://openjdk.org/jeps/395) — permanent.**

`record` lets you declare data-carrying classes concisely. The compiler generates a canonical constructor, component accessor methods, `equals`, `hashCode`, and an appropriate `toString`. Records have immutability at the component structure level (**shallow immutability**): component references cannot be reassigned after initialization, though mutable objects referenced inside can still change.

~~~java
record Point(int x, int y) {}

Point p = new Point(3, 5);
System.out.println(p.x()); // 3
~~~

This is an **illustrative snippet** to be placed inside an appropriate method or class, not a standalone Java file. Use `record` as a **standard feature from Java 16 onward**; no preview flag is needed on modern JDKs.

### 2.3. Pattern matching for instanceof — introduced in Java 14, permanent in Java 16

- **Java 14: [JEP 305](https://openjdk.org/jeps/305) — First Preview.**
- Java 15: [JEP 375](https://openjdk.org/jeps/375) — Second Preview.
- **Java 16: [JEP 394](https://openjdk.org/jeps/394) — permanent.**

The standard syntax combines a type check and the declaration of a type-checked variable:

~~~java
Object value = "Java";
if (value instanceof String text) {
    System.out.println(text.length()); // 4
}
~~~

The variable `text` is only available within the scope where the compiler determines the type check has succeeded (**flow scoping**). This syntax avoids repetitive explicit casts. Only pattern matching for `instanceof` has **Java 16** as its permanent milestone; do not equate it with all other forms of pattern matching in Java, which have their own lifecycles.

### 2.4. Text blocks — existed since Java 13, permanent in Java 15

- Java 13: [JEP 355](https://openjdk.org/jeps/355) — First Preview.
- **Java 14: [JEP 368](https://openjdk.org/jeps/368) — Second Preview.**
- **Java 15: [JEP 378](https://openjdk.org/jeps/378) — permanent.**

Text blocks use `"""` to represent multi-line strings with well-defined indentation and line-ending rules. Standard code example (within a valid variable declaration scope):

~~~java
String json = """
        {
          "name": "Java"
        }
        """;
~~~

Because text blocks have been a standard feature since Java 15, they should not be presented as a "new feature exclusive to Java 14" or require preview flags on current JDKs.

## 3. Complete runnable example using permanent syntax

The file **`Java14Milestones.java`** below uses all four constructs from the table, but in their **standard versions**, without depending on Java 14 previews. Use **JDK 17 or later**; `--release 17` specifies the source/API compatibility level of the build.

~~~java
public class Java14Milestones {
    record Invoice(String code, int amount) {}

    public static void main(String[] args) {
        Object value = new Invoice("A-14", 200);

        if (value instanceof Invoice invoice) {
            String category = switch (invoice.amount()) {
                case 0 -> "Free";
                default -> "Paid";
            };

            String template = """
                    %s | %s | %d
                    """;

            System.out.print(template.formatted(
                    invoice.code(), category, invoice.amount()));
        }
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 Java14Milestones.java
java Java14Milestones
~~~

Exact output:

~~~text
A-14 | Paid | 200
~~~

**Why does the example run without `--enable-preview`?** `switch expressions` have been standard since 14, `text blocks` since 15, and `records` and `instanceof` pattern matching since 16. All of them are standard in the Java 17 language. In addition, `String.formatted(...)` has been available since Java 15, so it works with `--release 17` as well.

**Do not extrapolate backward:** This example **will not** compile as-is with `--release 14`, because `records`, `instanceof` pattern matching, and `text blocks` were not yet standard features at that milestone.

## 4. How to verify a feature milestone when reading documentation

When encountering the statement "Java 14 introduced X", follow these steps in order:

1. **Identify X accurately** and its corresponding JEP; avoid conflating similarly named features, such as `instanceof` pattern matching and pattern matching for `switch`.
2. **Find the JEP of its first appearance**; check for labels like `Preview`, `Second Preview`, `Incubator`, or the absence of such labels. "Present in the JDK" is not enough to infer "standard".
3. **Follow subsequent JEPs** for the same feature through to the `Standard` / `Permanent` milestone; syntax or API changes may occur between stages.
4. **Cross-check the Java Language Changes by Release documentation** to confirm the officially supported release.
5. **Choose a `--release` level matching the standard versions your code uses**. For example: if your code uses both `record` and `instanceof String s` in standard form, the minimum level for those two features is **Java 16**; if a Java 17 environment is required, `--release 17` is the clear choice.

### What do preview flags still mean today?

For **a feature currently in Preview on the JDK you are using**, the current mechanism is to enable `--enable-preview` at compile time along with `--release N` (or `-source N`) matching **that exact JDK N**, and enable `--enable-preview` when running bytecode that depends on the preview. A preview from an older JDK does not automatically become a "compatibility mode" that can be enabled on every newer JDK.

For the four **now-permanent** constructs in the table above, use the standard language and compile normally; **do not add `--enable-preview` just because historical Java 14 articles once called them previews**. If you are studying a different, newer preview, consult the documentation for that specific JDK version.

## 5. Common misinterpretations and how to fix them

| Common misinterpretation | Accurate interpretation |
|---|---|
| "Java 14 introduced records, so records have been permanent since Java 14." | Java 14 was the **first preview**; Java 16 is the **standard milestone**. |
| "Switch expressions originated in Java 14." | Java 12 was the **first preview**; Java 14 was the **standard milestone**. |
| "Text blocks were a brand-new first-time feature in Java 14." | Java 13 first preview, Java 14 second preview, Java 15 standard. |
| "`instanceof String s` existed in Java 14, so it works in Java 14 without flags." | Java 14 was a preview; the flag-free standard version starts in Java 16. |
| "A preview feature is guaranteed to become standard unchanged." | A preview can be modified, repeated, or withdrawn in subsequent releases. |
| "Enabling `--enable-preview` lets you use Java 14 preview syntax on any newer JDK." | Previews are tied to a specific JDK release; new code should target standardized syntax. |

## 6. Self-check

**Q1.** A tutorial states "Records are a Java 14 feature." What is missing from that statement?

**Answer:** It omits the **status at introduction** (First Preview in Java 14) and the **standard milestone** (Java 16).

**Q2.** Which of the four features above became **permanent right in Java 14**?

**Answer:** **Switch expressions**, after two preview rounds in Java 12 and Java 13.

**Q3.** What Java milestone is required to use `record`, `instanceof String s`, `switch` expressions, and text blocks **together**, all in **standard** form?

**Answer:** **Java 16** is the earliest milestone for all four as language features. Use JDK 17 or later when practicing as in the examples.

## Reference documentation

- [Oracle — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): status table of features across Java releases.
- [Oracle — Preview Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html): preview lifecycle and current mechanism for enabling previews.
- [JEP 12 — Preview Features](https://openjdk.org/jeps/12): the preview process.
- [JEP 361 — Switch Expressions](https://openjdk.org/jeps/361); [JEP 395 — Records](https://openjdk.org/jeps/395); [JEP 394 — Pattern Matching for instanceof](https://openjdk.org/jeps/394); [JEP 378 — Text Blocks](https://openjdk.org/jeps/378): the permanent milestone JEPs.

**Remember:** Always state **version + status**. "Introduced in Java 14" and "permanent as of Java 14" are **two different pieces of information**; verify the JEP history before drawing a conclusion.