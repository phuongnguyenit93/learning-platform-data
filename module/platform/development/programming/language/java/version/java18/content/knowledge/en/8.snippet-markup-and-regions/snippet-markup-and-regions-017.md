# Hybrid Snippets: Rules for Matching Inline Content with External Content After Markup Processing

## Lesson Objectives

Since Java 18, Javadoc supports `{@snippet}` for presenting code examples in API documentation. There are three usage forms: **inline** (code inside the documentation comment), **external** (code pulled from a separate file), and **hybrid** (combining both in a single tag).

Hybrid snippets fit situations where authors want readers to see the example right beside API prose while maintaining a separate Java file for compiling and testing. The Standard Doclet keeps both representations consistent via one rule: **the result of processing the hybrid tag as an inline snippet must match the result of processing it as an external snippet**. If they do not match, Javadoc reports an error.

This check applies to the **post-markup-processing result**, not simply the two raw initial source strings. For instance, an external file can use a valid numeric literal alongside `@replace`, while the inline body writes an ellipsis `...` directly. After processing, both sources produce the exact same rendered output.

This lesson belongs to the **Markup and Regions** chapter of module `JAVA_VERSION_JAVA18`. The module explores Java 18 changes that remain useful on modern JDKs, including default UTF-8, Simple Web Server, and snippets in Javadoc; this lesson uses only the hybrid mechanism still supported today, omitting obsolete or legacy practices.

After this lesson, you will be able to:

- Write `{@snippet file="..." region="..." : ...}` combining both an inline body and an external file.
- Distinguish raw initial source from post-markup-processing content.
- Explain why two different sources can still match after `@replace`.
- Identify mismatch causes arising from a code line, region, markup, or whitespace.
- Understand the role of `String.stripIndent` on inline bodies.
- Combine `@highlight`, `@link`, and `@replace` in ways that keep both branches consistent.
- Use `javac` and `javadoc` to verify two distinct goals.

## 1. Inline, External, and Hybrid

### 1.1. Inline Snippet

Code resides directly inside the documentation comment:

~~~java
/**
 * Normalizes a string:
 * {@snippet :
 *     String text = " Java ".strip();
 *     System.out.println(text);
 *     }
 */
public class InlineExample {
}
~~~

The colon after `{@snippet` opens the inline body. Javadoc reads content up to the closing brace of the tag, normalizes indentation, and processes markup. The example is convenient to read in place, yet `javac` does not compile lines inside a documentation comment as a standalone program.

### 1.2. External Snippet

Javadoc extracts from a separate file:

~~~java
/**
 * Normalizes a string:
 * {@snippet file="TextExample.java" region="usage"}
 */
public class ExternalExample {
}
~~~

`TextExample.java` can be a complete Java compilation unit. Region `usage` is delimited by `@start` and `@end`. If the file is valid, the author can run a compiler or test runner to verify the example.

### 1.3. Hybrid Snippet

~~~java
/**
 * Normalizes a string:
 * {@snippet file="TextExample.java" region="usage" :
 *     String text = " Java ".strip();
 *     System.out.println(text);
 *     }
 */
public class HybridExampleDoc {
}
~~~

This is **one** `{@snippet}` tag carrying both `file` and a body after the colon. The Standard Doclet processes both branches independently and compares the outcomes.

| Feature | Inline | External | Hybrid |
| --- | --- | --- | --- |
| Code inside doc comment | Yes | Not needed | Yes |
| Separate source file | No | Yes | Yes |
| External source compilable | No file | Yes, if source is valid | Yes, if source is valid |
| Cross-checks two branches | No | No | Yes |
| Maintenance effort | One copy | One copy | Two representations to keep in sync |
| Best suited for | Short examples | Long or tested examples | Stable examples wanting both benefits |

Hybrid **does not execute example code**. The Standard Doclet verifies a presentation contract; running, compiling, and verifying program behavior still require appropriate tools.

## 2. Hybrid Processing Pipeline

Basic syntax:

~~~java
{@snippet file="Example.java" region="example" :
    // rendered inline content
    }
~~~

For Java class sources, you can also reference via the `class` attribute when the class name resolves:

~~~java
{@snippet class=ExternalExamples region=join :
    // inline content
    }
~~~

Conceptual workflow:

~~~mermaid
flowchart TD
    A["Hybrid snippet"] --> B["Read and process inline body"]
    A --> C["Locate external file or class and select region"]
    B --> D["Normalize indentation, apply markup"]
    C --> E["Apply markup on selected external slice"]
    D --> F{"Do both results match?"}
    E --> F
    F -->|Yes| G["Emit snippet in HTML"]
    F -->|No| H["Report Javadoc error"]
~~~

The Standard Doclet can process `@highlight`, `@link`, `@replace`, and region markers in each branch. Valid markup comments do not appear as code text, yet they can alter text or affect presentation styling and links.

**Do not confuse this comparison with Java semantic equivalence.** Calls `strip()` and `trim()` are not identical text even if they return the same result on some inputs. Two files compiling cleanly likewise does not guarantee Javadoc will accept the hybrid tag.

## 3. Complete Example: Valid External Source, Ellipsis in Inline

File layout:

~~~text
src/
└── demo/
    ├── HybridApiDoc.java
    └── snippet-files/
        └── HybridUsage.java
~~~

### 3.1. External File `HybridUsage.java`

~~~java
package demo;

public final class HybridUsage {
    private HybridUsage() {
    }

    public static void main(String[] args) {
        // @start region="usage"
        String raw = "  Java  ";
        String text = raw.strip();
        int limit = 3; // @replace substring="3" replacement="..."
        System.out.println(text);
        // @end region="usage"
    }
}
~~~

The source is valid Java: `int limit = 3;` is a variable declaration with an integer literal. The compiler treats markers and `@replace` as comments.

When Javadoc extracts region `usage`, it strips markers and applies replacement to the declaration line. The rendered line becomes:

~~~java
int limit = ...;
~~~

### 3.2. File `HybridApiDoc.java`

~~~java
package demo;

/**
 * String normalization example:
 *
 * {@snippet file="HybridUsage.java" region="usage" :
 *     String raw = "  Java  ";
 *     String text = raw.strip();
 *     int limit = ...;
 *     System.out.println(text);
 *     }
 */
public final class HybridApiDoc {
}
~~~

The inline body writes `int limit = ...;` directly. It does not need to repeat the `@replace` comment from the external file.

### 3.3. Post-Markup Comparison

| Stage | Inline Branch | External Branch |
| --- | --- | --- |
| Initial source | `int limit = ...;` | `int limit = 3;` with `@replace` |
| After processing | `int limit = ...;` | `int limit = ...;` |
| Conclusion | Both results match | Both results match |

Expected snippet:

~~~java
String raw = "  Java  ";
String text = raw.strip();
int limit = ...;
System.out.println(text);
~~~

This is the exact use case illustrated by Oracle: **the external source keeps compilable code, while the inline source uses a more readable ellipsis directly**.

## 4. Matching Rule: Same Result, Not Necessarily Same Source

| Situation | Expectation | Reason |
| --- | --- | --- |
| Both branches yield identical text after processing. | Valid | Results match. |
| External uses `@replace` turning `3` into `...`; inline writes `...`. | Valid | Different sources, identical result. |
| Inline has `strip()`, external has `trim()` without replacement. | Mismatch | The two resulting strings differ. |
| Inline omits a line present in the external region. | Mismatch | Extracted content is inconsistent. |
| External contains valid `@start`/`@end` markers. | Markers add no displayed lines | Markup comments are processed while extracting the region. |
| External has an ordinary comment missing in inline. | Likely mismatch | Ordinary comments can remain in the result. |
| Whitespace differences remain after processing. | Likely mismatch | Not all whitespace differences are guaranteed to be ignored. |
| External file or region is missing. | Javadoc error | Cannot produce external result for comparison. |

A hybrid snippet can differ in raw source characters yet must not arbitrarily diverge in final rendered output. Do not assume the checker uses a Java AST or semantic equivalence: the specification defines comparing the **results of processing the snippets**.

### 4.1. Results Match Thanks to Replacement

External:

~~~java
int retries = 3; // @replace substring="3" replacement="..."
~~~

Inline:

~~~java
int retries = ...;
~~~

After processing, both yield `int retries = ...;`. This passes as long as the remaining lines in the region also match.

### 4.2. Results Differ Due to Wrong Selector

External:

~~~java
int retries = 3; // @replace substring="30" replacement="..."
~~~

Inline:

~~~java
int retries = ...;
~~~

Selector `"30"` fails to match `3`. The external branch retains `int retries = 3;`, whereas the inline branch has `int retries = ...;`. The two results diverge. Fix the selector to `"3"`, or update the inline body to match the intended output.

### 4.3. Results Differ Due to Different Code

External:

~~~java
String text = raw.strip();
~~~

Inline:

~~~java
String text = raw.trim();
~~~

This is a mismatch, even if both methods produce the same string for some inputs. Javadoc does not check whether two snippets behave equivalently.

## 5. Regions and Markup Comments Determine External Content

The hybrid tag in Section 3 selects:

~~~java
{@snippet file="HybridUsage.java" region="usage" :
    // matching inline body
    }
~~~

In the external file, markers are named:

~~~java
// @start region="usage"
String raw = "  Java  ";
String text = raw.strip();
int limit = 3; // @replace substring="3" replacement="..."
System.out.println(text);
// @end region="usage"
~~~

`@start` and `@end` markers define **the extracted slice**. They do not appear as statements in HTML. The four lines in between are processed and compared against the inline body.

If you change the tag's region from `usage` to a nonexistent name, the external branch cannot produce valid content to compare. If you shift `@start` up a line or `@end` down a line, the new region may pull extra lines and trigger a hybrid mismatch.

### 5.1. Extraction Regions Differ from Action Regions

| Notation | Effect |
| --- | --- |
| `@start region="usage"` ... `@end region="usage"` | Marks a slice in an external file for extraction. |
| `@highlight region="focus"` ... `@end region="focus"` | Opens a multi-line scope for highlighting. |
| `@replace region="detail"` ... `@end region="detail"` | Opens a multi-line scope for replacement. |
| `{@snippet file="Example.java" region="usage"}` | Selects region `usage` to display. |

An action region does not automatically replace the external slice delimited by `@start`. When both mechanisms are needed, use clear names and matching end markers.

### 5.2. Ordinary Comments Differ from Markup Comments

External:

~~~java
// @start region="usage"
String text = raw.strip(); // normalize string
// @end region="usage"
~~~

Inline:

~~~java
String text = raw.strip();
~~~

`// normalize string` is not a recognized markup tag; it can remain in the rendered code. That causes the two branches to mismatch. If you only want to explain the line's meaning, place the explanation in documentation prose outside the snippet or use a supported markup comment purposefully.

## 6. Indentation, Blank Lines, and `stripIndent`

The inline body is not taken with raw absolute source margins. Javadoc normalizes incidental leading whitespace similarly to `String.stripIndent`. Hence the indentation of the snippet's opening/closing markers and body lines affects the compared result.

Example:

~~~java
/**
 * {@snippet file="SimpleExample.java" region="one" :
 *     System.out.println("Hello");
 *     }
 */
public class IndentExample {
}
~~~

The closing `}` of the snippet is aligned at the same indentation level as the statement in the body after stripping the decorative doc-comment prefix. This is a common convention to control incidental indentation.

Do not generalize that Javadoc ignores all whitespace. Two statements:

~~~java
System.out.println("Hello");
~~~

and:

~~~java
System.out.println( "Hello" );
~~~

have identical runtime behavior yet **different text**. After processing, remaining whitespace differences can cause a mismatch.

When comparison fails, inspect:

- Blank lines immediately after the colon or before the tag's closing `}`.
- Leading/trailing blank lines in the external region.
- Indentation levels and placement of the inline snippet's closing `}`.
- Spaces around operators, parentheses, and semicolons.
- Tabs, trailing whitespace, and spaces introduced by replacements.
- Lines outside the region accidentally pulled due to misplaced start/end boundaries.

As a rule, trust Javadoc's output on your current JDK. Do not mentally strip characters that the spec does not guarantee to ignore.

## 7. `@highlight` and `@link` in Hybrid Snippets

`@replace` alters displayed text, while `@highlight` and `@link` are also supported markup for both inline and external snippets. Those two tags alter presentation such as emphasis styling or API links. When equivalent effects are desired on both branches, configure markup consistently.

### 7.1. Highlighting the Same Span in Both Branches

External file:

~~~java
// @start region="focus"
String normalized = raw.strip(); // @highlight substring="strip()" type=bold
// @end region="focus"
~~~

Inline inside the hybrid tag:

~~~java
{@snippet file="HighlightExample.java" region="focus" :
    String normalized = raw.strip(); // @highlight substring="strip()" type=bold
    }
~~~

Both branches request bolding `strip()`. Markup comments do not appear in the code block, yet rendered output carries the highlight effect. If one side selects `strip()` and the other selects `raw`, do not assume they produce the same result.

### 7.2. Linking the Same API in Both Branches

External file:

~~~java
// @start region="link"
String normalized = raw.strip(); // @link substring="strip()" target="java.lang.String#strip()"
// @end region="link"
~~~

Inline:

~~~java
{@snippet file="LinkExample.java" region="link" :
    String normalized = raw.strip(); // @link substring="strip()" target="java.lang.String#strip()"
    }
~~~

Both branches use the same selector and target. The target path `java.lang.String#strip()` must resolve in Javadoc to a valid API declaration.

The specification refers to matching **processed results**, not simply pre-markup character strings. Thus, when using actions that apply highlights or hyperlinks, keep them identical on both branches and verify output on your current JDK.

### 7.3. Safe Practices When Combining Multiple Markups

- Use `@replace` when you want compilable external source alongside condensed notation inline.
- For `@highlight` and `@link`, apply identical selectors, targets, and scopes in both branches when identical formatting is intended.
- When a markup comment stands on its own line ending with `:`, the tag applies to the **immediately following line**. Ensure target lines correspond in both branches.
- For multi-line action regions, close with the exact `@end region="name"` to prevent leaking out of scope.
- Check Javadoc output; never assume compiling source code implies valid markup.

## 8. Low-Error Workflow for Building Hybrid Snippets

Oracle recommends developing an example as either inline **or** external first, then converting to hybrid once the code is relatively stable. Hybrids require maintaining two representations, so introducing them too early adds synchronization overhead.

Practical workflow:

1. **Write complete external source.** Create a Java file with properly typed literals and valid classes/methods.
2. **Mark the segment to display.** Add `@start region="usage"` and `@end region="usage"`.
3. **Compile/test the source.** Verify the example works on your current JDK.
4. **Add presentation markup.** Use `@replace` for placeholders; add `@highlight` and `@link` as needed.
5. **Generate documentation as an external snippet first.** Inspect HTML to see the exact processed output.
6. **Copy the rendered result into the inline body.** Preserve all lines, paying attention to indentation and whitespace.
7. **Add the inline part to the external tag.** Add a colon after attributes and insert the body content.
8. **Run Javadoc.** Confirm the hybrid produces no mismatch errors.
9. **Keep both copies synchronized.** Whenever source or markup changes, update inline and rebuild docs.
10. **Include Javadoc in CI where appropriate.** This catches sync drift during future edits.

When code changes frequently, a pure external snippet is easier to maintain. Hybrid snippets fit stable examples where reading code right inside the doc comment brings clear value.

## 9. Verifying with `javac` and `javadoc`

Use the two files from Section 3:

~~~text
src/
└── demo/
    ├── HybridApiDoc.java
    └── snippet-files/
        └── HybridUsage.java
~~~

### 9.1. Compiling External Source

From the root directory:

~~~bash
javac -d out src/demo/snippet-files/HybridUsage.java
~~~

This checks a real Java compilation unit. `@start`, `@end`, and `@replace` markers are comments and do not alter Java syntax.

### 9.2. Generating Documentation and Checking Hybrid Output

~~~bash
javadoc -d docs -sourcepath src demo
~~~

Open `docs/demo/HybridApiDoc.html` and confirm:

- Only the four lines from region `usage` are displayed.
- `int limit = ...;` appears as the condensed form.
- `@start`, `@end`, and `@replace` markers do not appear in the code block.
- Javadoc reports no mismatch errors between the inline body and external region.

If the file resides outside `snippet-files`, specify search directories with `--snippet-path`:

~~~bash
javadoc -d docs -sourcepath src --snippet-path snippets demo
~~~

The `file` attribute uses a path relative to the searched snippet directories.

### 9.3. Trying an Intentional Mismatch Scenario

In the inline body of `HybridApiDoc.java`, change only:

~~~java
int limit = ...;
~~~

to:

~~~java
int limit = 999;
~~~

Leave the external file untouched. After `@replace`, the external branch still yields `int limit = ...;`, while the inline branch yields `int limit = 999;`. Re-running `javadoc` fails with an error because the two results differ.

Exact error messages and diff displays may vary across JDK versions. Read the tool's actual diagnostic rather than relying on a fixed error string. After testing, restore the inline line back to `int limit = ...;`.

### 9.4. Three Different Verification Checks

| Tool | Purpose |
| --- | --- |
| `javac` | Verifies syntax and types of external Java source. |
| Unit tests or running the program | Verifies runtime behavior meets requirements. |
| `javadoc` | Verifies the presentation contract and agreement between hybrid branches. |

The Standard Doclet **does not compile or run snippets**. Hybrids only catch inconsistencies between the two documentation representations.

## 10. Inline Body Limitations Still Apply in Hybrids

Although a hybrid has an external file, the inline part still lives inside a Java documentation comment. Inline snippet limits do not vanish:

| Limitation | Impact |
| --- | --- |
| Sequence `*/` | Cannot be embedded directly in a `/** ... */` comment because it closes the documentation comment. |
| Braces `{` and `}` | Must balance so Javadoc can locate the closing brace of `{@snippet}`. |
| Unicode escapes | Java processes escapes during source parsing; escaped characters are not always distinguishable from literal characters. |
| `String.stripIndent` | Inline bodies have incidental indentation stripped; comparison uses final processed results. |
| Long, frequently changing examples | Requires updating two copies, inviting mismatches when out of sync. |

When an example contains constructs unsafe to embed in a doc comment—such as nested block comments or strings that could terminate the comment—an external snippet is the better choice. Do not force every example into hybrid form if inline reading in source is unnecessary.

## 11. Common Mistakes and How to Fix Them

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Hybrid mismatch even though external source compiles. | `javac` does not check inline content. | Run `javadoc` and compare outputs of both branches. |
| External shows `3` while inline shows `...`. | Missing `@replace` or wrong selector. | Check `substring`/`regex` and `replacement`. |
| Hybrid extracts extra lines. | Region markers open or close at the wrong positions. | Compare `@start`/`@end` against inline content. |
| Javadoc cannot find file or region. | Wrong `file`, `region`, or `--snippet-path`. | Verify filename, file location, and search directories. |
| Two blocks look identical yet mismatch. | Differences in whitespace, blank lines, or indentation. | Read Javadoc diagnostics; inspect every character remaining after processing. |
| One side has an ordinary comment the other lacks. | Ordinary comments can appear in output. | Align source/inline or move explanations outside the snippet. |
| Only one side has highlight/link. | Rendered results may diverge. | Configure identical selectors, types, and targets in both branches. |
| Inline tag terminates prematurely. | Unbalanced curly braces or comment-closing text. | Check syntax and inline snippet limits. |
| `@replace` used to hide secrets. | The external file still contains the original secret. | Do not place sensitive data in sample source. |
| After editing source, HTML remains stale. | Documentation was not regenerated. | Re-run `javadoc` and inspect the new output files. |

If Javadoc reports a mismatch error, decide first **which version reflects current intent**. Fix external source if the API changed; then update markup and the inline body. Avoid editing inline solely to silence errors when the external example is actually wrong.

## 12. Self-Check Exercises

### Exercise 1 — Post-Processing Comparison

External:

~~~java
int retries = 3; // @replace substring="3" replacement="..."
~~~

Inline:

~~~java
int retries = ...;
~~~

Can both results match?

**Answer:** Yes. External replaces literal `3` with `...`. Both branches pass as long as all remaining lines in the region also match.

### Exercise 2 — Comparing by Java Semantics?

External:

~~~java
String value = text.strip();
~~~

Inline:

~~~java
String value = text.trim();
~~~

Suppose both calls return the same string on one input. Is the hybrid guaranteed valid?

**Answer:** No. Javadoc compares processed snippet results, not runtime behavioral equivalence; these two lines differ textually.

### Exercise 3 — Fixing the Selector

External:

~~~java
int limit = 3; // @replace substring="30" replacement="..."
~~~

Inline:

~~~java
int limit = ...;
~~~

**Answer:** Selector `"30"` does not match `3`. Fix it to `substring="3"`, then run Javadoc to verify.

### Exercise 4 — Which Region?

An external file has two regions, `setup` and `run`. Hybrid tag:

~~~java
{@snippet file="Examples.java" region="run" :
    // inline content matching run
    }
~~~

Should Javadoc compare inline against the whole file or only region `run`?

**Answer:** Against the processed result of region `run`. Inline must match the exact output produced by that region, not just any single line in the file.

### Exercise 5 — Compiler and Javadoc

The external file compiles cleanly, yet the hybrid reports a mismatch. Do the two results contradict each other?

**Answer:** No. The compiler checks Java source; Javadoc checks agreement between the two documentation sources.

### Exercise 6 — Indentation

Inline and external share the same statement yet differ in spaces between tokens after processing. Can you assume the Standard Doclet accepts it?

**Answer:** No. `stripIndent` removes only incidental leading indentation on the inline body. Javadoc does not promise to ignore arbitrary whitespace inside code.

### Exercise 7 — When to Adopt Hybrid

A long Java example changes constantly. Should you convert it to hybrid right away or stabilize the external source first?

**Answer:** Develop and test the external source first; once code stabilizes and inline readability in source is valuable, convert to hybrid and let Javadoc enforce synchronization.

## Summary

- A hybrid snippet holds both an **inline body** and an **external reference** inside one `{@snippet}` tag.
- The Standard Doclet compares the **results after processing snippets and markup**; any mismatch is an error.
- Both initial sources can differ: external `@replace` turns valid Java literals into `...` to match the inline text.
- `@start`/`@end` delimit the extracted external region; valid markers are not rendered as source code.
- `@highlight` and `@link` affect presentation; keep both branches consistent and verify with Javadoc.
- Watch out for `stripIndent`, blank lines, whitespace, ordinary comments, selectors, and region names.
- `javac` checks Java source; tests check runtime behavior; `javadoc` checks the hybrid documentation contract.
- Hybrids fit relatively stable examples so dual-maintenance costs stay low.

## Official References

1. [Oracle — JavaDoc Guide: Snippets, JDK 26, section Hybrid Snippets](https://docs.oracle.com/en/java/javase/26/javadoc/snippets.html): guide to comparing branches post-markup, `@replace` example, and recommendation to adopt hybrids once code stabilizes.
2. [Oracle — JavaDoc Documentation Comment Specification, JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/javadoc/doc-comment-spec.html): inline, external, and hybrid syntax, region markers, and mismatch rules.
3. [Oracle — JavaDoc Guide: Testing Snippets, JDK 26](https://docs.oracle.com/en/java/javase/26/javadoc/snippets.html): Standard Doclet does not compile or test snippets, and using external tools to verify.
4. [Oracle — String.stripIndent(), Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html#stripIndent()): rules for stripping incidental indentation from text.
5. [OpenJDK — JEP 413: Code Snippets in Java API Documentation](https://openjdk.org/jeps/413): basis for snippets introduced in Java 18 and continuing support in modern JDKs.
