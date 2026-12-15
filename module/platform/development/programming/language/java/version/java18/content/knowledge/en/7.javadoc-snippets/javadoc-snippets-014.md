# Choosing Inline, External, or Hybrid Based on Example Size and Testability

## 1. Objectives and Context

JEP 413 added the `{@snippet ...}` tag to Javadoc starting in **JDK 18**. This feature continues to be supported by the Standard Doclet on modern JDKs for displaying code and structured text in API documentation. There are three ways to provide snippet content:

- **Inline:** write the entire content directly inside the Javadoc comment.
- **External:** reference a file or Java class outside the comment.
- **Hybrid:** write inline content while also referencing a corresponding external source.

Your choice affects source readability, reusability, and how examples are tested. There is no fixed line-count threshold to decide. Consider whether the example is short and self-contained, needs to run, is reused across places, and whether maintainers need to see the content right beside the API description.

After this lesson, you will be able to:

- Choose inline for short, simple examples easy to understand in place.
- Choose external for long examples, multiple regions, or code that needs compiling/running with standard tools.
- Choose hybrid when you want to keep the example in the comment while having the Standard Doclet verify its processed output against an external source.
- Understand inline limitations and hybrid synchronization costs.
- Organize sources, regions, and markup so examples remain testable.
- Distinguish Javadoc generating HTML from compilers/tests verifying that code works.

## 2. Three Ways to Provide Snippet Content

The general syntax of the snippet tag permits either omitting or including a body:

~~~text
{@snippet attributes}
{@snippet attributes :
    body
}
~~~

This yields three styles:

| Style | Source Attribute | Body After Colon | Where Content Lives |
| --- | --- | --- | --- |
| Inline | No `file` or `class` needed | Yes | Javadoc comment |
| External | Has `file` or `class` | Not needed | Separate source file |
| Hybrid | Has `file` or `class` | Yes | Both comment and external file |

All three styles are processed by the Standard Doclet to render code blocks in HTML. They can all use `lang`, `id`, markup comments, and appropriate snippet presentation features.

## 3. Inline: Short Examples Sitting Right Next to the API Description

An inline snippet puts content directly inside the comment:

~~~java
/**
 * Creates a retry policy with three attempts and a 250 ms delay:
 *
 * {@snippet lang="java" :
 *     var delay = Duration.ofMillis(250);
 *     var policy = new RetryPolicy(3, delay);
 *     System.out.println(policy);
 *     }
 */
public class RetryService {
}
~~~

Readers of the source file see the example directly beside the API explanation. When viewing HTML, the Standard Doclet displays the content between the first newline after the colon and the tag's closing curly brace.

### When Inline Fits Best

Choose inline when:

- The example has only a few statements and makes sense without many imports or helper classes.
- The code illustrates a concrete operation of the API being documented.
- Authors want to edit the example alongside the API comment.
- Content does not need reuse across multiple pages.
- Visual inspection and documentation review suffice, or the project already has a mechanism to extract and test inline snippets.

Good candidates include a method call, constructing an object, a conversion, or a short conditional check.

### Limitations to Consider

Inline content sits inside a documentation comment and is therefore bound by comment and inline tag syntax rules:

- Cannot contain `*/`, as it terminates a traditional documentation comment.
- Unicode escapes in Java source are translated before Javadoc reads the comment.
- Curly braces must be balanced and properly nested so the parser finds the tag's closing brace.
- Leading/trailing whitespace is processed using rules equivalent to `String.stripIndent()`.

Examples containing string literals with `*/`, complex regexes, or Java block comments should usually be moved to external files.

Another critical point: **Javadoc does not compile or run inline snippets.** A short block can render nicely in HTML yet still have a wrong method name, wrong type, or fail to run. If the example matters to the API contract, establish a separate check.

## 4. External: Separate Sources for Reuse and Testing

An external snippet references a Java file via `class` or a file path via `file`:

~~~java
/**
 * Example testing retry policy:
 *
 * {@snippet class=RetryExample region=policy}
 */
public class RetryService {
}
~~~

The file `RetryExample.java` can live in the `snippet-files` directory of the package containing the comment (e.g., `src/p/snippet-files/RetryExample.java` if the commented class is in package `p`), or in a search directory configured with `--snippet-path`.

Example source file:

~~~java
import java.time.Duration;

public class RetryExample {
    record RetryPolicy(int attempts, Duration initialDelay) {
    }

    public static void main(String... args) {
        // @start region=policy
        var delay = Duration.ofMillis(250);
        var policy = new RetryPolicy(3, delay);
        System.out.println(policy);
        // @end region=policy
    }
}
~~~

`region=policy` instructs the Standard Doclet to extract only the content between the two matching markup comments. The rest of the file can hold imports, helper types, a `main` method, and other examples.

For non-Java content, use `file`:

~~~java
/**
 * Server configuration:
 *
 * {@snippet file="application.properties" lang="properties" region=server}
 */
~~~

### When External Fits Best

Choose external when:

- The example is long, multi-step, or needs imports/helper classes.
- One file holds multiple examples and can be divided into regions.
- Code needs to be compiled, run, or tested during the build.
- Content contains block comments, `*/` sequences, or constructs unsuitable for inline comments.
- One example is reused across multiple documentation pages.
- Configuration files, JSON, XML, or text data should be kept as standalone sources.

### Testability

External snippets are easier to plug into testing workflows because their content already lives in files. A project can:

- Compile Java files with `javac` or the build tool.
- Run example programs and verify output.
- Incorporate the code into unit tests or integration tests.
- Load Properties/JSON files with appropriate parsers to validate structure and values.
- Inspect the regions intended for documentation display.

However, Javadoc still only reads and renders content. Having an external file does not automatically get code tested. You must wire compilers, tests, or parsers into the project build.

## 5. Hybrid: Readable in Place and Cross-Checked Against an External Source

A hybrid snippet combines an inline body with attributes pointing to an external source:

~~~java
/**
 * Example joining arguments with spaces:
 *
 * {@snippet class=JoinExample region=join :
 *     var delimiter = ... ;
 *     var result = String.join(delimiter, args);
 *     System.out.println(result);
 *     }
 */
~~~

Place `JoinExample.java` in `snippet-files` for the package containing the hybrid tag comment, or in a snippet root configured with `--snippet-path`.

File `JoinExample.java`:

~~~java
public class JoinExample {
    public static void main(String... args) {
        // @start region=join
        var delimiter = " "; // @replace substring='" "' replacement="..."
        var result = String.join(delimiter, args);
        System.out.println(result);
        // @end region=join
    }
}
~~~

In the external file, the statement uses a real space string so the program compiles and runs. `@replace` markup swaps that string with ellipses when displaying the snippet. The inline body is already written in that shortened display form with ellipses.

When processing a hybrid snippet, the Standard Doclet produces output from both sources:

1. Processes the body as an inline snippet.
2. Reads the external source, selects the region, and applies markup.
3. Compares the two processed outputs.

**Mandatory condition:** the processed inline and external results must be identical. If they do not match, Javadoc reports an error.

Therefore, the raw text of the two sources does not need to match character-for-character. They must produce **the same result after applying regions, markup, and snippet processing rules**. The example above uses `@replace` so the external source stays runnable while the inline display stays concise.

### When Hybrid Fits Best

Choose hybrid when:

- Readers of source files need to see the example right beside the API description.
- The project still needs an external Java file for compiler/test verification.
- The example has stabilized and maintaining two representations is manageable.
- You want a concise display while keeping full runnable details in the external source.

Hybrid is particularly useful for key public API examples where both comment readability and code verifiability matter.

### Maintenance Cost

Because hybrid maintains two representations, upkeep costs more:

- Editing the inline example while forgetting the external file causes Javadoc to fail with a mismatch error.
- Modifying external regions or markup can alter the compared result.
- Fixing source code for testing while forgetting to update inline text also breaks the doc build.

Consequently, Javadoc guides recommend developing examples as inline or external first, then converting to hybrid once the content stabilizes.

## 6. Choosing by Example Size and Complexity

There is no rule like "under 5 lines use inline, over 5 lines use external." Line count is only one signal. A three-line snippet with a regex containing `*/` may still need external; a ten-line self-contained, readable snippet needing no execution may still fit inline.

Weigh the following factors:

| Factor | Inline | External | Hybrid |
| --- | --- | --- | --- |
| Very short, self-contained example | Very suitable | May be unnecessarily heavy | Usually two copies aren't needed |
| Long or multi-step example | Hard to read in comment | Suitable | Usable if inline visibility is needed |
| Contains block comments or `*/` | Unsuitable in traditional comments | Suitable | Inline side still faces this limit |
| Needs compiling/running as real code | Needs custom extraction mechanism | Easy to integrate with compiler/tests | Easy to test external source and verify match |
| Multiple examples in one file | Inconvenient to reuse | Fits nicely with multiple regions | Can be used for key individual examples |
| Must see content right in source comment | Very suitable | Must open another file | Very suitable |
| Content sync cost | Single place | Single source of truth | Both representations must stay matched |
| Unstable / evolving example | Easy to edit in place | Easy to edit and test source | Prone to mismatch errors |

Practical rule of thumb:

- Prefer **inline** if the example is short, readable, and needs no independent executable source.
- Prefer **external** if the example belongs to testable code, uses multiple regions, or has complex structure.
- Use **hybrid** if you need both benefits and the team can maintain sync after the example stabilizes.

## 7. Choosing by Testability

Testability should be treated as a design requirement, not an afterthought once docs are written.

### Case 1: Only Syntax Illustration Needed

Example:

~~~java
/**
 * Checks for an empty string:
 *
 * {@snippet :
 * if (name.isEmpty()) {
 *     throw new IllegalArgumentException("name must not be empty");
 * }
 *     }
 */
~~~

This is a short fragment illustrating a condition and exception. If the API description already states the contract and the project does not need to execute this exact fragment, inline is clean and concise.

### Case 2: Needs to Run as a Standalone Example

A program with imports, configuration, input data, and expected results belongs in a separate Java file. The example can run in CI to detect API changes or unexpected behavior.

~~~sh
javac -d build/classes src/p/snippet-files/RetryExample.java
java -cp build/classes RetryExample
~~~

If the program depends on project libraries or modules, use the appropriate classpath/module path and build tool. The snippet file must compile within the exact dependency context the example uses.

### Case 3: Needs Short Display While Source Must Run

Here hybrid shines. The external file holds valid testable code; markup can abbreviate display using `@replace`; the inline side holds the output readers should see. Javadoc ensures the two rendered outputs match.

### Inline Snippets Can Still Be Tested

Inline snippets are harder to test because content sits inside documentation comments. Javadoc guides describe using the Compiler API and DocTrees to locate snippets in source files, then processing or inserting code into test templates. This approach suits projects with large-scale snippet testing requirements.

For typical projects, external snippets are simpler to integrate into builds. Never assume that a clean Javadoc build implies all examples compile or run properly.

## 8. Selection and Implementation Workflow

Apply this workflow to each API example:

1. **Identify purpose:** is the example explaining syntax, showing an API call, or proving behavior?
2. **Assess size and structure:** is it short, self-contained, minimal on imports, and free of inline-restricting characters?
3. **Determine testing needs:** does it require a compiler, runtime, unit test, or parser to verify?
4. **Pick the primary source:** inline for simple content; external for testable sources.
5. **Adopt hybrid once stable:** duplicate representations only when in-place reading outweighs sync cost.
6. **Split regions:** for external files with multiple examples, name regions by purpose.
7. **Add purposeful markup:** use highlight/link/replace to clarify key parts; never use markup to mask broken code.
8. **Generate Javadoc:** verify external paths, regions, markup, and hybrid match conditions.
9. **Test sources:** compile/run Java or validate data formats appropriately.
10. **Integrate into CI:** ensure API or snippet changes re-run both code checks and doc generation.

## 9. Common Mistakes When Picking the Wrong Style

| Symptom | Cause | Fix |
| --- | --- | --- |
| Javadoc comment is hard to read due to a huge code block. | Used inline for a multi-step example with many imports. | Move content to external and extract needed regions. |
| Cannot write an example containing `*/`. | Tried embedding string or block comment inside inline traditional comment. | Use an external snippet. |
| Example looks great, yet API changed and code is wrong. | Only checked HTML; never compiled/ran example. | Feed external source into compiler/tests or build inline testing. |
| External file is long and doc page shows too much code. | Did not select a region. | Mark regions and reference only the needed part. |
| Javadoc reports hybrid snippet mismatch. | Inline and processed external output differ. | Compare rendered output, check regions and `@replace` markup. |
| Hybrid is painful to edit during design phase. | Adopted hybrid too early while the example was still changing. | Develop with inline or external first; switch to hybrid when stable. |
| External code compiles, yet snippet displays wrongly. | Markup or region altered content unexpectedly. | Inspect generated HTML and snippet processing output. |
| Same example appears on multiple pages and quickly drifts. | Copied inline snippet into separate places. | Use one external file with clearly named regions. |

## 10. Hands-On Practice

### Exercise 1: Pick the Style for Three Scenarios

Choose inline, external, or hybrid and explain:

1. A single `Files.readString(path)` call illustrating an API.
2. A 40-line Java program with imports, input data, and result checks.
3. A critical example needed right inside the comment, while the team also wants to compile and run the source in CI.

**Hint:** (1) usually fits inline; (2) usually fits external; (3) can use hybrid once the example stabilizes.

### Exercise 2: Convert Inline to External

Start with a three-statement inline snippet. Create a separate Java file, move the code into a region named `read-file`, and replace the inline tag with `{@snippet class=FileExample region=read-file}`. Generate Javadoc and compare before/after display.

### Exercise 3: Build a Hybrid Snippet with @replace

Create `JoinExample.java` with region `join`. Inside the file, use a valid delimiter value like `" "` and add `@replace` markup to display `...`. Write the hybrid body with the matching display output. Generate Javadoc and observe what happens if you alter one character in the inline part.

### Exercise 4: Verify Independently of Javadoc

Create an external snippet with `main` and an assertion. Run Javadoc, then compile/run the program. Intentionally change the expected value so the program fails. Explain why Javadoc still builds HTML even though runtime verification fails.

### Exercise 5: Define Team Guidelines

Write a short convention for your API team: which examples must be external, when hybrid is used, how regions are named, and mandatory CI checks. Specify who is responsible for keeping both copies in sync when hybrid snippets change.

**Self-check:** choices reflect complexity and test needs; inline limits understood; external has clear sources; hybrid produces identical post-processed output; compiler/tests run separately from Javadoc.

## 11. Key Takeaways

- **Inline fits short, self-contained examples easy to read in place.** Content sits directly in the Javadoc comment but faces inline tag and traditional comment limits.
- **External fits long examples, multiple regions, or code needing testing.** Sources reside in separate files and can be compiled, run, or validated with standard tools.
- **Hybrid combines inline content with an external source.** The Standard Doclet requires post-processed outputs of both sources to match.
- **There is no fixed line-count cutoff.** Weigh structure, special characters, reusability, and testing requirements.
- **Develop inline or external first, then switch to hybrid once stable.** This lowers synchronization overhead during design.
- **Javadoc does not compile or run snippets.** Clean HTML generation does not prove an example is correct; run appropriate compilers, runtimes, tests, or parsers.
- **Include snippet testing in CI.** Important documentation examples should be maintained in step with the APIs they illustrate.

## Official References

- [OpenJDK – JEP 413: Code Snippets in Java API Documentation](https://openjdk.org/jeps/413).
- [Oracle – JDK 26 Javadoc Snippets Guide, Inline, External, Hybrid, and Testing Snippets](https://docs.oracle.com/en/java/javase/26/javadoc/snippets.html).
- [Oracle – JDK 26 Documentation Comment Specification, Standard Doclet snippet tag](https://docs.oracle.com/en/java/javase/26/docs/specs/javadoc/doc-comment-spec.html).
