# Automated Formatting and Coding Conventions Checks

A pull request changes exactly three business conditions yet drags in hundreds of lines differing only in whitespace, brace placement, or import order. Reviewers spend time separating presentation from behavior. In another case, each developer names variables and classes according to personal habit, making it hard for newcomers to recognize where the same concept appears.

In the **Automated Checks** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we examine how to automate checking **formatting** and **coding conventions** so Java source code stays readable, consistent, and low-noise across changes. This is part of the goal to make code **reliable, understandable, and easy to change**, while keeping in mind: **well-formatted code is not necessarily business-correct**.

## 1. Distinguishing formatting, conventions, and correctness

Three groups of requirements are often mentioned together but are not equivalent:

| Category | What it aims to control | Examples | Appropriate tools |
| --- | --- | --- | --- |
| **Formatting** | How code is presented consistently | Indentation, whitespace, line breaks, brace layout | Formatter |
| **Coding conventions** | How code is named and organized by shared rules | Class, method, constant names; import ordering; avoiding unused imports | Linter, style checker, partially formatter |
| **Correctness and behavioral quality** | Whether the system does what the business requires | Using `>=` instead of `>` at a free-shipping threshold; not charging twice | Testing, review, appropriate static analysis |

Boundaries between tool types can overlap. For instance, **Checkstyle** can check both naming conventions and certain layout rules; **Spotless** can orchestrate formatters and format checks. However, **a formatter is not a correctness prover**, and the label "static analyzer" does not guarantee every business issue will be detected.

### 1.1. Why does consistency have value?

Consistent formatting brings practical benefits:

- **Lower reading cost:** readers do not have to relearn the presentation style of every file.
- **Less diff noise:** when everyone uses the same formatter, behavioral changes are less obscured by accidental presentation edits.
- **Fewer subjective debates:** the team can focus reviews on design, contracts, and failure cases instead of indentation width.
- **Automation support:** machines enforce the same rules across development environments and CI.
- **Helps onboarding:** newcomers have a clear basis for naming and formatting code rather than guessing by author.

These benefits **do not appear automatically** just by adding a tool. Rules must be published, applied steadily, tailored to the project environment, and avoid generating excessive useless warnings.

## 2. Formatting: changing appearance without intentionally changing behavior

Consider a Java 17 shipping fee example. This is an **illustrative policy**: valid orders have `payableVnd >= 0`; members with merchandise payable of 500,000 VND or more receive free shipping, while other cases pay 15,000 VND.

### 2.1. Hard-to-read yet syntactically valid code

```java
package com.example.shipping;
public final class ShippingFeePolicy{private static final long LIMIT=500_000L;
private ShippingFeePolicy(){}
public static long calculate(long payableVnd,boolean member){
if(payableVnd<0){throw new IllegalArgumentException("negative amount");}
return member&&payableVnd>=LIMIT?0L:15_000L;
}}
```

Braces, whitespace, and line breaks make the structure difficult to read. Yet in Java semantics, the code may correctly implement the hypothetical policy stated above.

### 2.2. Same behavior with more consistent presentation

```java
package com.example.shipping;

public final class ShippingFeePolicy {
    private static final long LIMIT = 500_000L;

    private ShippingFeePolicy() {}

    public static long calculate(long payableVnd, boolean member) {
        if (payableVnd < 0) {
            throw new IllegalArgumentException("negative amount");
        }

        return member && payableVnd >= LIMIT ? 0L : 15_000L;
    }
}
```

The second version exposes its parts clearly: class name, constant, constructor, input guard, and return value. **No business rule had to change** when only adjusting whitespace and line breaks.

A formatter can automate most of those changes. Exact formatting details—line length, brace placement, expression wrapping—depend on the formatter and configuration chosen by the team. There is no single line-wrapping style suited to every project.

**Note:** some "format" pipelines also automatically sort or remove imports. Therefore, you should still inspect diffs and run tests after applying them, especially right after upgrading a formatter or its configuration. Do not assume every tool-generated edit is harmless.

### 2.3. Is renaming a formatter's job?

Changing `LIMIT` to `FREE_SHIPPING_THRESHOLD_VND` to convey exact meaning and units is **naming improvement**, not mere whitespace adjustment:

```java
private static final long FREE_SHIPPING_THRESHOLD_VND = 500_000L;
```

An ordinary formatter cannot know what the constant `LIMIT` means in the business domain. Naming decisions must rely on **domain definitions** and agreed conventions. Name checkers can flag violations of *syntactic patterns*, but cannot fully understand the semantics of a word on their own.

## 3. Establishing Java coding conventions clear enough to check

A useful convention turns vague feedback like "names should be clear" into actionable parts, without replacing business reasoning.

| Element | Common Java convention | Suitable example | Risk when overused |
| --- | --- | --- | --- |
| Package | Lowercase, meaningful and stable name | `com.example.shipping` | Overly deep packages or generic names |
| Class/interface/record | `UpperCamelCase` | `ShippingFeePolicy`, `OrderRepository` | Syntactically valid yet vague names like `DataManager` |
| Method | `lowerCamelCase`, describes the operation | `calculateShippingFeeVnd` | Pretty name that hides side effects |
| Variables and parameters | `lowerCamelCase`, expresses role | `discountAmountVnd` | Using `value`, `data`, `x` in broad business scopes |
| `static final` constants | `UPPER_SNAKE_CASE` when a constant by team convention | `MAX_BATCH_SIZE` | Enforcing rigidly on every `final` field, even non-constant objects |
| Enum | `UpperCamelCase` type, `UPPER_SNAKE_CASE` elements | `PaymentStatus.PAID` | One generic `Status` reused across unrelated workflows |
| Boolean | Name suggesting a true/false answer | `hasOutstandingBalance` | `flag` or `status` leaving meaning unclear |
| Units | Reflected in the name or data type | `timeoutMillis`, `amountVnd` | Confusing ms with seconds, money with quantity |

These patterns are **common conventions**, not mandatory Java syntax constraints. A team may choose different conventions with good reason, provided they are **consistent and clearly documented**.

### 3.1. A name can be syntactically right yet semantically wrong

```java
long total = subtotal - discount;
long remaining = total - paid;
```

A linter may accept all those names because they conform to `lowerCamelCase`. Yet readers still do not know whether `total` means **merchandise subtotal**, **amount due**, or **remaining balance**.

If the business domain defines them clearly:

```java
long amountDueVnd = merchandiseSubtotalVnd - discountAmountVnd;
long outstandingAmountVnd = amountDueVnd - paidAmountVnd;
```

The names communicate meaning far better. **Automatically checkable conventions** and **accurate domain vocabulary** are two complementary layers: a machine can flag `amount_due_vnd` as violating Java naming conventions, while humans still must confirm the formula and meaning of `amountDueVnd`.

### 3.2. Do not turn conventions into context-blind mandates

The name `i` in a short loop can be appropriate. `x` in a geometric calculation can be standard notation. But `x` as a monetary parameter in a public payment API is error-prone.

Good conventions specify **allowed exceptions**, instead of generating warnings the whole team must constantly ignore. Nor should an entire project be forced to rename variables purely to satisfy a regex if renaming introduces major risk to public APIs or schemas.

## 4. What do automated tools do and not do?

Common tool categories in the Java ecosystem:

| Category | Examples | Well-suited to delegate to tool | What still needs other verification |
| --- | --- | --- | --- |
| Formatter | google-java-format, Eclipse Java formatter | Whitespace, line breaks, code layout | Business rules, side-effect ordering |
| Format orchestrator | Spotless | Integrating formatters and format checks in the build | Ensuring formatter config matches team convention |
| Style checker / linter | Checkstyle | Naming conventions, imports, and configured style rules | Name semantics and logical correctness |
| Broader static analysis | PMD, certain Error Prone rules | Suspicious code patterns, specific code-quality rules | System behavior under real data and state |
| Compilation and testing | `javac`, JUnit 5 | Syntax/types, contracts encoded into tests | Untested paths and unclear specifications |
| Human review | Code review with checklists | Domain naming, API design, rule appropriateness | Does not replace repetitive automated checks |

A tool's name does not determine the outcome; **enabled rules, version, scan scope, and how warnings are handled** tell you what a pipeline actually verifies. A project that "has Checkstyle" configured with only two naming rules cannot claim to check all coding conventions.

### 4.1. Formatters and linters are used differently

- **Formatter:** can bring code to a standard presentation. Usually has two modes: *apply formatting* and *check whether code is already formatted*.
- **Style checker:** reports cases violating rules; some rules support auto-fix, while many only emit warnings or errors.
- **Static analyzer:** attempts to spot patterns likely to cause bugs or maintainability problems; not every warning is an actual bug.

In CI, prefer **check mode without modifying code**. If CI auto-formats and reports green without creating any commit, the repository can still store unformatted source. Developers should apply formatting locally or via a reviewed commit.

## 5. Shareable formatting configuration

One way to unify basic conventions across editors is placing an `.editorconfig` file in the project. For example:

```ini
root = true

[*]
charset = utf-8
end_of_line = lf
insert_final_newline = true
trim_trailing_whitespace = true

[*.java]
indent_style = space
indent_size = 4

[*.md]
trim_trailing_whitespace = false
```

This file describes foundational conventions such as encoding, line endings, and indentation. **Not every editor or formatter honors every property fully**, and `.editorconfig` **does not replace a Java syntax-aware formatter**. For example, it does not decide how to wrap a long `switch` expression.

Two configuration layers can work together:

1. **EditorConfig** sets basic file rules during editing.
2. **A version-pinned, configured formatter** standardizes Java code at the syntax level.

The rules must **not conflict**. If the formatter expects one indentation style while an editor automatically converts to another, files will continuously show diffs even when developers have not changed any logic.

### 5.1. Choose a single source of truth for formatting

For a repository, document clearly:

- Which formatter is chosen and how to use it in the IDE.
- Whether the formatter version and configuration are pinned in the build.
- The command to apply formatting on a developer machine.
- The command to check formatting in CI.
- Which file types are checked; how generated or vendored code is handled.
- Policy when upgrading formatter versions: separating mechanical formatting commits from business changes when needed.

Some projects run the formatter before commit, while others provide a manual command; both approaches can work well. What matters is that **everyone and CI use the same rules**, rather than each machine having an ad-hoc format.

## 6. Example: checking Java naming with Checkstyle

To illustrate the difference between *checking name patterns* and *checking meaning*, suppose a project integrates Checkstyle and wants reminders about type, method, field, and constant names.

A minimal configuration snippet in `config/checkstyle/checkstyle.xml` might be:

```xml
<?xml version="1.0"?>
<!DOCTYPE module PUBLIC
    "-//Checkstyle//DTD Checkstyle Configuration 1.3//EN"
    "https://checkstyle.org/dtds/configuration_1_3.dtd">
<module name="Checker">
    <module name="TreeWalker">
        <module name="TypeName"/>
        <module name="MethodName"/>
        <module name="MemberName"/>
        <module name="ConstantName"/>
    </module>
</module>
```

This is an **illustrative configuration for a few rule groups**, not a complete quality checklist. A project needs to pick a compatible Checkstyle version, bind the configuration file to the build, and verify the rules actually run on the desired code set. The checkers above use their own rules and offer further configuration; consult the documentation for the tool version in use.

For instance, a class named `shippingfee`, method `Calculate`, or constant `maxCount` can be flagged depending on configuration. Yet the name `TOTAL` can still pass constant checking despite being vague in the business domain.

### 6.1. Avoid equating "good naming" with "good design"

An `OrderManager` class may fully comply with casing rules while handling pricing, order persistence, payment calls, and email sending all at once. A style checker cannot judge whether a class's responsibilities are sound. A "zero convention violations" result only proves **the enabled rules found no violations** within the analyzed scope.

### 6.2. Every rule needs a reason

A constant-naming convention can protect consistency, but if a rule requires every local `final` variable to be written in `UPPER_SNAKE_CASE`, it easily creates noise. Rules can be tuned to the semantics and scope the team wants to protect. Never choose a configuration simply because "more rules are better."

## 7. From IDE to CI: a repeatable checking workflow

An automated workflow typically includes:

```mermaid
flowchart LR
    A["Developer edits code"] --> B["Local formatter / IDE"]
    B --> C["Pre-commit style check"]
    C --> D["Pull request"]
    D --> E["CI: format check"]
    E --> F["CI: coding convention check"]
    F --> G["CI: compile and test"]
    G --> H["Review semantics, design, security"]
```

The steps above are a **suggested workflow structure**. In practice, a pipeline can run independent steps in parallel to save time. When a formatter or style check fails, the system should report clear locations and remediation steps rather than dumping thousands of unreadable log lines.

### 7.1. Example commands with Gradle

Assuming the project has **configured the corresponding plugins** to provide these tasks:

```bash
# Apply formatting on a dev machine, if Spotless is installed:
./gradlew spotlessApply

# Check formatting without modifying files:
./gradlew spotlessCheck

# Check Java conventions, if Checkstyle is installed:
./gradlew checkstyleMain checkstyleTest

# Run standard build/test verification cycle:
./gradlew check
```

Task names are **examples dependent on build configuration**, not a guarantee that every Java project has `spotlessApply` or `checkstyleMain`. On Windows, projects typically use the Gradle Wrapper `gradlew.bat` instead of `./gradlew`. Avoid uncontrolled Gradle or plugin versions that yield different results between local machines and CI.

### 7.2. Difference between "apply" and "check"

| Mode | Behavior | Where to use? |
| --- | --- | --- |
| **Apply / format** | Modifies files to comply with rules | Developer machines, reviewed formatting commits |
| **Check / verify** | Reads files and reports pass/fail without editing | CI, pre-commit when fast verification is needed |
| **Lint report** | Reports rule violations by file and line | Local, CI, review |
| **Compile / test** | Detects syntax/type errors and tested regressions | CI alongside style checks |

If CI runs `spotlessApply` to mutate files and still reports green, the repository can still contain non-compliant code since CI's edits are not committed. Thus, as a **quality gate**, use the corresponding check task.

### 7.3. Enforceable checks need exit criteria

A simple policy:

```text
A pull request passes style checks only when:
- There are no formatting differences against the standard formatter.
- There are no new convention violations in mandatory code scope.
- Required builds and tests still pass.
- Any exceptions have a documented reason, scope, and reviewer.
```

This is a **policy proposal**, not a mandatory standard for every organization. Define *mandatory scope* and the exception approval mechanism clearly. A long-lived repository may need a transition period before enforcing strict gates across all files.

## 8. Formatting and coding conventions do not replace testing

Returning to `ShippingFeePolicy.calculate(...)`, both expressions below can be accepted by a formatter and style checker:

```java
// Suppose business requires "from 500,000 VND and up".
return member && payableVnd > LIMIT ? 0L : 15_000L;

// Correct per the example's assumption:
return member && payableVnd >= LIMIT ? 0L : 15_000L;
```

The first line is **wrong at the boundary condition** if the confirmed policy includes exactly 500,000 VND. No formatting tool knows to replace `>` with `>=` based on business intent.

Behavioral testing can protect this:

```java
package com.example.shipping;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    @Test
    void memberAtInclusiveThresholdGetsFreeShipping() {
        assertEquals(0L,
                ShippingFeePolicy.calculate(500_000L, true));
    }

    @Test
    void memberBelowThresholdPaysStandardFee() {
        assertEquals(15_000L,
                ShippingFeePolicy.calculate(499_999L, true));
    }

    @Test
    void nonMemberPaysStandardFee() {
        assertEquals(15_000L,
                ShippingFeePolicy.calculate(600_000L, false));
    }

    @Test
    void negativeAmountIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> ShippingFeePolicy.calculate(-1L, true));
    }
}
```

Thus, **a formatter makes code readable**, **conventions keep names and layout consistent**, and **tests verify specified behavior**. They complement each other but cannot replace one another.

## 9. Adopting in a legacy project without creating a "giant diff"

When enabling a formatter for the first time in an established repository, many files can change purely for presentation style. Mixing those changes with bug fixes makes reviewing and tracing history harder.

A cautious roadmap:

1. **Measure the current state:** count violating files, violation types, and generated or unowned code.
2. **Lock down rules and versions:** choose formatter, style rules, CI workflow, and legitimate exceptions.
3. **Trial on a small scope:** run checks in a representative module; inspect reports and CI runtime.
4. **Separate pure formatting commits:** if formatting everything, create a dedicated mechanical change without mixing business edits.
5. **Gate new and touched code:** if legacy debt is large, enforce only on changed files or use a managed baseline.
6. **Pay down debt intentionally:** resolve rule violations gradually, recording approved exceptions and removal goals.
7. **Re-evaluate effectiveness:** has review noise dropped; has the rate of new violations fallen; are too many warnings being suppressed?

### 9.1. Format everything or only changed files?

| Option | Benefits | Risks / things to watch |
| --- | --- | --- |
| **Whole repository at once** | Achieves consistency quickly, simple gate | Large diff, history noise, conflicts with open branches |
| **Only changed files** | Limits immediate diff scope | Repository may retain mixed styles long-term |
| **Only changed lines** | Minimal noise | Some formatters reformat whole constructs so line-scoping is hard; rules may feel inconsistent |
| **Style-debt baseline** | Gates new violations | Requires mechanisms to prevent baseline from silently growing |

No single option fits every organization. In projects with many active feature branches, time a full-repo reformat carefully; in smaller projects, a dedicated format commit can be simpler than maintaining line-level rules.

### 9.2. Exclude generated code and third-party code

A directory holding code generated from OpenAPI, protobuf, or other tools is usually **not meant for manual editing**. Formatting generated code inconsistently can cause the next generation run to produce repeated diffs.

Define clearly: does generated code pass through the formatter during generation, is it checked like handwritten code, or is it exempted; which artifact is the source of truth? Avoid imposing new rules on vendored libraries the team does not own and whose updates it cannot control.

## 10. When should a warning be suppressed?

A check can report a **false positive**, be overly strict for the context, or conflict with real business constraints. Suppression should only be a **controlled exception**, not the default way to turn a pipeline green.

A reasonable suppression should record:

- Which rule is suppressed and at what location/scope.
- Specific reason, e.g., a public API name must stay for client compatibility.
- Who reviewed and approved the exception.
- When to revisit, such as upon deprecating a legacy API.

Example guideline:

```text
Rule: MethodName
Exception: Public v1 API has a method named legacyCall.
Reason: Existing clients depend on this name.
Scope: Exactly one method.
Review: When v1 API support is retired.
```

This is a **documentation template**, not specific Checkstyle suppression syntax. Each tool has its own exception syntax; consult the documentation for the version in use.

**Do not disable a rule project-wide** just because one file has a valid exception, if a narrower exception is possible. Conversely, if most warnings from a rule provide no value, discuss tuning or removing the rule instead of asking developers to add hundreds of suppressions.

## 11. Evaluating effectiveness and limits of automation

Formatting and conventions yield the best results when measured by **how effectively they support the team**, not merely by maximizing warning counts.

| Signal | Question to ask | Interpretation limits |
| --- | --- | --- |
| New violations count | Are rules applied steadily? | Few violations do not prove few business bugs |
| CI style check duration | Is the gate too slow, tempting workarounds? | Fast does not mean the rules are useful |
| Suppressed warning rate | Is a rule too noisy? | Some exceptions reflect genuine compatibility needs |
| Formatting-only diff | Are pull requests carrying too many mechanical edits? | Lines changed do not directly measure quality |
| Review time, onboarding feedback | Is code easier for the team to understand and edit? | Influenced by many factors beyond the formatter |
| Regressions | Do tests and reviews still catch wrong behavior? | Style checks cannot replace testing |

Good outcomes usually mean **fewer style arguments**, **fewer avoidable naming errors**, **repeatable CI**, and **reviewers focusing on important decisions**. If a rule set produces thousands of unread warnings, nominal automation no longer improves real quality.

### 11.1. Choose pipeline blocking levels by risk

Levels can be categorized as:

- **Must fix:** formatting errors against the source of truth, agreed baseline naming rules, clear contract-impacting mistakes.
- **Warn for review:** rules prone to false positives or dependent on context.
- **Track, do not block:** legacy violations in scope of ongoing debt reduction.

Leveling rules must be documented clearly so everyone can predict outcomes. Never flip a rule from "informational" to "merge-blocking" without notice and a path to address existing debt.

## 12. Practice exercise

A team building a course registration system faces these issues:

- Each developer machine has different IDE settings, causing whitespace and line breaks to constantly change.
- Class `studentservice`, method `Register`, and constant `maxStudents` do not follow a consistent convention.
- A legacy public API named `get_student_list()` is still used by external clients.
- The repository has hundreds of handwritten Java files, an OpenAPI-generated code directory, and many open branches.
- CI only runs unit tests; it checks neither formatting nor style.
- There is a business bug: maximum capacity is 30 students, yet the code checks `count > 30` instead of the proper condition before adding a new student.

**Tasks:**

1. Build a table classifying the issues into **formatting**, **coding conventions**, **API compatibility**, and **business correctness**. Explain why a formatter cannot fix all of them.
2. Propose Java naming rules for classes, methods, constants, enums, and packages; state a justified exception for `get_student_list()`.
3. Write a minimal `.editorconfig` configuration for Java; describe the formatter and style checker tools to standardize in the build.
4. Plan how to add checks into CI **without auto-modifying files**, including violation reporting and how to ship separate formatting changes.
5. Analyze three options for legacy code: format all, changed files only, or baseline; choose one option with justification based on the number of open branches.
6. Design two boundary test cases for the 30-student limit and explain why a green style pipeline can still contain a bug when adding the 31st student.

**Self-check guide:** formatting solves whitespace and layout; a style checker helps verify naming rules; legacy API names require compatibility review before renaming. For the 30-student limit, the admission condition must be based on the count **before the operation** and remaining capacity, alongside concurrency checks if multiple users register simultaneously. That cannot be proven by a `MethodName` rule. Generated code needs a separate policy to prevent useless diffs.

## 13. Key takeaways

- **Formatters standardize presentation**, keeping diffs and reviews focused; they do not decide business correctness.
- **Coding conventions** cover naming, layout structure, and shared rules; machines check part of them, while humans still verify semantics.
- **Tool configurations and versions must stay consistent** across IDEs, local builds, and CI.
- **CI should check, not silently edit source code**; formatting and code changes must go into reviewable commits.
- **Adopt incrementally in legacy projects**, distinguishing style debt, generated code, and compatibility-bound APIs; suppressions need reasons and scope.
- **Quality is not zero warnings**: continue behavioral testing, design review, and contract verification.

Automating formatting and conventions works best when it handles repetitive machine-checkable work so developers can focus on **correctness, understandability, and change impact**. A clear, repeatable rule set with controlled exceptions is far more useful than a long checklist nobody actually uses.
