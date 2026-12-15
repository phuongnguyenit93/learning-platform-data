# Choosing a Still-Supported JDK to Learn Standard Java Syntax (Java 14 Context)

> **Scope:** Java 14 is a historical milestone of the language, not a JDK version you should install for new learning. This lesson guides you through choosing a JDK that still receives updates, identifying syntax that became a permanent feature, and verifying code with a modern compiler. Version support information is verified as of **November 2026**.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish the **Java language version**, the **JDK used for development**, and the **Java version a program targets**.
2. Choose a JDK with an appropriate update policy, instead of installing JDK 14 whose regular support lifecycle has ended.
3. Identify which syntax was **already permanent** in Java 14, and which syntax was only in **preview** at the time but became permanent in later releases.
4. Use `java`, `javac`, and `javac --release` to verify examples without enabling experimental features.

## 2. Three concepts to keep separate

- **Java SE / language version:** the set of syntax and APIs specified for a release milestone, such as Java 14, 17, 21, or 25. Syntax standardized in Java 14 generally remains part of modern Java.
- **JDK (Java Development Kit):** the toolset including `javac` for compiling, `java` for running, and other development tools. A newer JDK can compile code using older syntax as long as the target version is still supported by the compiler.
- **Target/release version:** specifies the source code, APIs, and bytecode format permitted during compilation. The installed JDK version can be **newer** than the target version of your exercise.

For example: install **JDK 25**, then compile a `switch` example with `--release 14`. You are using an up-to-date compiler to enforce Java 14 rules; you **do not need** to install or run JDK 14.

**LTS (Long-Term Support)** is an update-maintenance policy offered by a JDK distribution vendor, not a kind of Java syntax. Two distributions carrying the same version number 21 can have different update windows, licenses, and support channels.

## 3. Which JDK should you choose right now?

| Scenario | Choice | Reason |
| --- | --- | --- |
| Starting fresh, wanting a JDK for long-term use | **JDK 25 LTS**, using the latest patch from a reputable vendor | The latest LTS branch as of November 2026; supports permanent syntax from older and modern releases. |
| Curriculum, IDE, or project standardized on Java 21 | **JDK 21 LTS** still updated by the vendor | Sufficient to learn Java 14 `switch` and permanent syntax up through Java 21; avoids changing project versions arbitrarily. |
| Project requiring Java 17 compatibility | **JDK 17 LTS** with active updates | Matches project requirements; no need to upgrade just to learn Java 14 `switch`. |
| Wanting to explore the newest feature release | JDK 27 is currently the short-term feature release | Can be used separately to try new features, but not the default choice for a long-term learning environment. |
| Planning to install JDK 14 because the module is named "Java 14" | **Do not choose as primary JDK** | Java 14 was a 2020 non-LTS release, superseded by subsequent releases in the standard support schedule. |

**Quick selection rule:** if unconstrained by a syllabus or project, choose **JDK 25 LTS**; if your environment requires Java 21, choose **JDK 21 LTS**. Always check the **update policy of the exact distribution** before installing. With Oracle JDK, update licensing terms also depend on the version line; for instance, Oracle JDK 21 updates starting in October 2026 transition to OTN terms. This is why you should read the vendor's terms rather than inferring usage rights solely from the "LTS" label.

Consider **Eclipse Temurin** (Adoptium) or a JDK designated by your project or training provider. Choose the right operating system and machine architecture (`x64` or `ARM64`), the right LTS line, and the **latest security update** of that line. Download from official sites; avoid unmaintained JDK 14 installers just to run old examples.

## 4. Which syntax did Java 14 make permanent?

A **preview** feature may change syntax or be withdrawn in subsequent releases. Therefore, teach and use the **permanent form** in modern Java while noting the exact milestone when it became permanent.

| Syntax / feature | Status in Java 14 | Permanent since | How to understand it when learning today |
| --- | --- | --- | --- |
| `switch` expression, `case ... ->` branches, `yield` | **Permanent** | **Java 14** (JEP 361) | Core permanent new syntax in Java 14; works with JDK 17/21/25. |
| Text block `"""..."""` | Second preview | **Java 15** (JEP 378) | Learn the permanent Java 15+ semantics, rather than copying Java 14 preview guides. |
| `record` | Preview | **Java 16** (JEP 395) | `record` syntax is permanent today, though it must not be claimed as permanent in Java 14. |
| Pattern matching for `instanceof` | Preview | **Java 16** (JEP 394) | Use the permanent syntax when the target version is Java 16 or later. |
| `sealed` class/interface | Not permanent in Java 14 | **Java 17** (JEP 409) | Current syntax; do not misattribute it to features finalized in Java 14. |
| Record patterns and pattern matching for `switch` | Not permanent in Java 14 | **Java 21** (JEP 440, 441) | Distinguish from Java 14 `switch` expressions: same keyword, different language capability. |

**Technical conclusion:** among the notable syntax changes in Java 14, **`switch` expressions is the feature finalized at milestone 14 itself**. The other items in the table remain useful today in their **later permanent forms**, but you should not teach outdated preview syntax or require `--enable-preview` for a lesson focused purely on permanent syntax.

Familiar constructs predating Java 14—such as `var` for local variables (permanent since Java 10), lambdas, and `try-with-resources`—remain useful, though they were not newly finalized by Java 14.

## 5. Checking your installed JDK

Open a terminal or command prompt on your development machine and run:

~~~bash
java --version
javac --version
javac --help
~~~

Interpret the output using these principles:

- `java --version` shows the runtime used by the current `java` command; `javac --version` shows the compiler found on `PATH`. Both commands should belong to the same JDK line you intend to use.
- If `java` exists without `javac`, or the two commands report unexpectedly different versions, check `JAVA_HOME`, `PATH`, and your IDE's JDK configuration.
- `javac --help` lists the `--release` values supported by the installed compiler. Do not assume every future JDK will support compiling for arbitrarily old releases.
- In IntelliJ IDEA, VS Code, or build tools, check both the **Project SDK / Java Toolchain** and the **language level / release target**; installing a JDK in the OS does not automatically change the compilation target of existing projects.

Readiness sign: you clearly know the **JDK in use**, the **target version**, and **how the program is run**. Displayed version numbers may include multiple patch components such as `25.0.x`; they do not have to match identically across machines as long as they belong to a supported line and meet lesson requirements.

## 6. Runnable example: `switch` expression permanent since Java 14

Create the file **`Switch14Demo.java`** with the following content:

~~~java
public class Switch14Demo {
    static String status(int hours) {
        return switch (hours) {
            case 0 -> "free";
            case 1, 2, 3, 4 -> "part-time";
            default -> {
                String label = hours >= 8 ? "full-time" : "other";
                yield label;
            }
        };
    }

    public static void main(String[] args) {
        System.out.println(status(0));
        System.out.println(status(3));
        System.out.println(status(8));
    }
}
~~~

Use a supported JDK (for example, 21 or 25) and compile under Java 14 rules:

~~~bash
javac --release 14 Switch14Demo.java
java Switch14Demo
~~~

Expected output:

~~~text
free
part-time
full-time
~~~

**Explanation:**

1. `return switch (hours) { ... };` uses the entire `switch` as **an expression that returns a value**, unlike the classic `switch` statement which only controls flow.
2. `case 1, 2, 3, 4 ->` groups multiple labels; arrow branches do not fall through to the next branch (no default fall-through).
3. The `default -> { ... yield label; }` branch computes a value inside a block; `yield` returns a value **for the `switch` expression**, not from the method. Do not replace `yield` with `return` in this case.
4. Every input to a `switch` expression must be covered by a matching branch. Here `default` handles the remaining values.
5. The `--release 14` option checks syntax, permitted APIs, and class file format for Java 14. The machine still uses the **current JDK** to compile and run; this option **does not turn the running JDK into JDK 14**.

For Java 14 exercises, the pattern above uses **permanent** syntax and does not need `--enable-preview`. If `javac` reports that `--release 14` is unsupported, inspect `javac --help` and use a supported JDK that provides the needed target level; do not default to installing end-of-life JDK 14.

## 7. Contrasting example: syntax permanent today, not permanent in Java 14

Create the file **`ModernSyntaxDemo.java`**:

~~~java
record Course(String name, int level) {}

public class ModernSyntaxDemo {
    public static void main(String[] args) {
        Object item = new Course("Java", 14);

        if (item instanceof Course course) {
            System.out.println(course.name() + " / " + course.level());
        }
    }
}
~~~

With JDK 21 or 25, compile and run:

~~~bash
javac --release 21 ModernSyntaxDemo.java
java ModernSyntaxDemo
~~~

Expected output:

~~~text
Java / 14
~~~

Why can we learn this snippet yet should not present it as "permanent Java 14 syntax"?

- `record Course(...)` describes a data-carrying class with a constructor and `name()` and `level()` accessors; `record` became a permanent feature in **Java 16**.
- `item instanceof Course course` both tests the type and binds the pattern variable `course`; this feature also became permanent in **Java 16**.
- `--release 21` accepts both because Java 21 already includes their permanent forms. Changing to `--release 14` rejects the code because those constructs **were not yet available as permanent Java 14 syntax**. That is expected behavior, not a JDK installation error.

**Semantic note:** `record` components are `final` at the reference level, but if a component holds a mutable object, `record` does not automatically make the entire object graph deeply immutable. This remains true in modern Java.

## 8. What does `--release` do, and what does it not do?

With `javac`, `--release N` is the right choice when restricting code to a **Java N platform** still supported by the compiler. It checks in coordination:

- Language syntax available in the target version.
- Java SE/JDK APIs supported and exported in the target version.
- Bytecode format compatible with the target version.

This is more effective than setting only `-source N` and `-target N` while ignoring target APIs: code could still accidentally call APIs introduced only in newer JDKs. Do not combine `--release` with `--source`/`--target` in the same command.

Even when class files are compiled for Java 14, **do not deploy or learn on an unpatched Java 14 runtime**. Run examples on a current LTS JDK. If a real-world application is forced to run on an old release, that is a deployment constraint requiring separate evaluation for security and upgrade planning.

## 9. How to choose a version by scenario

**Scenario A — studying Java 14 topics specifically:** install an actively updated JDK 25 LTS; do the `switch` expression exercise in Section 6; compile with `--release 14` to ensure you do not accidentally use syntax or APIs introduced after Java 14.

**Scenario B — course targeting Java 21:** use JDK 21 LTS per class setup or JDK 25 per course policy; set target Java 21. You can learn Java 14 `switch` alongside `record` and pattern matching finalized later.

**Scenario C — project pinned to Java 17:** use a JDK 17 actively updated by its vendor; set toolchain/`--release 17`. Do not introduce pattern matching for `switch` (permanent since Java 21) into Java 17 source code.

**Scenario D — reading an old Java 14 article with `--enable-preview`:** verify the JEP and permanent milestone first. Replace the old instructions with the permanent form matching your target version; do not copy experimental syntax just because an example ran in 2020.

For every scenario, the decision order is: **compatibility requirements → permanent status of syntax → actively updated JDK/vendor → compiler and IDE configuration → compile and run**.

## 10. Common issues and self-checks

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `javac` does not exist even though `java` runs | `PATH` points to a runtime only or JDK is not configured | Install/select a full JDK, verify `JAVA_HOME` and `PATH`. |
| `switch` expression reports syntax error | Compiler target is below Java 14 or IDE uses a different compiler | Select a current JDK and `--release` 14 or higher; check language level. |
| `record` rejected under `--release 14` | `record` was not permanent in Java 14 | Use target 16 or higher when the exercise requires permanent `record`. |
| Old guide requires `--enable-preview` | Guide was written during the experimental stage | Look up the permanent milestone and use finalized syntax without preview flags. |
| Code runs locally but fails to compile in the project environment | IDE/compiler and toolchain use different target versions | Align JDK, target, and build tool settings; verify with the appropriate `javac --release` command. |
| Seeing "LTS" and assuming updates are free in all cases | LTS, maintenance, and licensing are separate commitments | Read the support page, end-of-updates date, and license of your exact vendor. |

## 11. Self-practice and completion criteria

1. Write a `switch` expression that takes a day-of-week number and returns `"weekday"` or `"weekend"`. Use arrow branches and a valid `default`. Compile with `--release 14`. Verify input `6` returns `"weekend"` and `2` returns `"weekday"`.
2. Create a `record` with two components and read values through its accessors. Compile with `--release 21`; explain why this example does not belong to syntax **already permanent in Java 14**.
3. Inspect your actual JDK with `java --version`, `javac --version`, and `javac --help`. Record the **JDK version**, **target version**, and **support source of the distribution** you use.

You meet the objective when you can answer three questions: **(a)** which prominent syntax did Java 14 finalize? **(b)** why can you still learn that syntax on JDK 21/25? **(c)** how do you verify whether a previously previewed feature has become permanent before putting it into project code?

## 12. Authoritative references when versions change

- [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): LTS list, support rules, and timelines.
- [Eclipse Adoptium — Temurin Support](https://adoptium.net/support/): release schedule, patches, and update commitments per line.
- [Oracle — Java SE Language Changes by Release](https://docs.oracle.com/en/java/javase/21/language/java-language-changes-release.html): permanent/preview milestones of `switch`, text blocks, `record`, `instanceof` patterns, and later syntax.
- [Oracle — `javac` (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): purpose and limits of `--release`.
- [Oracle — Java Downloads](https://www.oracle.com/java/technologies/downloads/): confirming current JDK lines and the latest LTS branch.
- [Oracle — JDK 21 licensing update (2026)](https://blogs.oracle.com/java/jdk-21-approaches-end-of-permissive-license): licensing context to consider when choosing **Oracle JDK 21** specifically.

**Principle to keep this lesson valuable long-term:** keep your JDK updated according to patches and vendor policy; compile for the **target version you actually need**; learn **permanent syntax** from current specifications rather than holding onto preview syntax or expired installation guides.