# Nested or Overlapping Regions: Naming and Defining Clear Endpoints

## Lesson Objectives

In Javadoc snippets, a region defines a line range for a markup action to operate on or for an external snippet to extract part of a file. When there is a single simple region, unnamed markers can suffice. However, when regions nest or overlap, authors need to know **which region is open, which is closing, and which lines belong to each region**.

The clearest practice for complex structures is giving each region a distinct name and closing it with an explicit `@end region="name"` marker. Region names let Javadoc pair start and end points accurately, even when regions overlap and close out of opening order.

The snippet mechanism was introduced in Java 18 via JEP 413 and remains supported in modern JDKs. This lesson belongs to the **Markup and Regions** chapter of module `JAVA_VERSION_JAVA18`. The module explores Java 18 changes still useful on modern JDKs, including default UTF-8, Simple Web Server, and snippets in Javadoc; this lesson focuses on organizing regions so API documentation selects and presents the right code segments.

After this lesson, you will be able to:

- Distinguish nested regions from overlapping regions.
- Use distinct names to track multiple simultaneously open regions.
- Close the right region using `@end region="name"`.
- Explain why unnamed markers fit only structures that close in nearest-first order.
- Read scope diagrams to determine which lines belong to one or more regions.
- Use named regions for `@highlight`, `@replace`, `@link`, and external snippets.
- Diagnose misspelled names, missing markers, mismatched closes, and HTML output.

## 1. Viewing a Region as a Range of Lines

A region has a starting point and an ending point. You can visualize the scope with two line boundaries:

~~~text
Line 1  ┌── start region A
Line 2  │  Content in A
Line 3  │  Content in A
Line 4  └── end A
Line 5     Content outside A
~~~

For markup actions like `@highlight`, `@replace`, or `@link`, the `region` attribute opens the action's scope; `@end` closes it. For external snippets, `@start region="A"` and `@end region="A"` mark the slice for `{@snippet file="..." region="A"}` to extract.

Crucially, each region can span its own range of lines. When two ranges intersect, a line can belong to both regions. When one range lies completely inside another, you have a nested structure.

### 1.1. Nested Regions

Region B is nested inside region A when B starts after A and ends before A:

~~~text
A:  [--------------------------------]
B:       [---------------]
~~~

Example:

- A starts at line 1 and ends at line 10.
- B starts at line 3 and ends at line 7.
- Lines 3 through 7 belong to both A and B.
- Lines 1 through 2 and 8 through 10 belong only to A.

### 1.2. Overlapping Regions

Two regions overlap when they intersect yet neither completely contains the other:

~~~text
A:  [----------------------]
B:          [----------------------]
             <--- overlap --->
~~~

Example:

- A starts at line 1 and ends at line 6.
- B starts at line 3 and ends at line 9.
- Lines 3 through 6 belong to both A and B.
- Lines 1 through 2 belong only to A.
- Lines 7 through 9 belong only to B.

The decisive difference is **closing order**. In nested structures, the later-opened region closes first. In overlapping structures, the earlier-opened region can close before the later-opened one. Unnamed markers cannot easily express the second case because they always close the most recently opened unclosed region.

## 2. Why Name Regions and Close Explicitly?

An unnamed region opens with an unvalued `region` attribute and closes with `@end`. An unnamed `@end` closes the nearest unclosed region. This works for simple structures or LIFO (last in, first out) nesting.

Example of two unnamed nested regions:

~~~java
// @highlight region substring="request" type=bold :
void send(Request request) {
    if (request == null) { // @highlight region substring="null" type=highlighted
        throw new IllegalArgumentException("request");
    } // @end
    client.send(request);
} // @end
~~~

The first `@end` closes the inner region; the second closes the outer region. Readers must trace open/close order to tell which marker belongs to which region.

With named regions, write:

~~~java
// @highlight region="method" substring="send" type=bold :
void send(Request request) {
    if (request == null) { // @highlight region="validation" substring="null" type=highlighted
        throw new IllegalArgumentException("request");
    } // @end region="validation"
    client.send(request);
} // @end region="method"
~~~

The names `method` and `validation` show clearly which region each marker closes. This stays readable even if lines or regions are later added or markers move.

**Practical rule:** For simple nested regions, unnamed markers remain valid. When multiple regions coexist—especially when they overlap or close out of opening order—assign distinct names and use `@end region="name"`.

## 3. Named Regions in Markup Actions

Markup actions can open a named region via the `region` attribute. General form:

~~~java
// @highlight region="validation" substring="input" type=bold :
...
// @end region="validation"
~~~

Similarly, `@replace` and `@link` can also use regions:

~~~java
// @replace region="implementation" substring="calculateDetailed" replacement="calculate" :
...
// @end region="implementation"
~~~

~~~java
// @link region="apiCalls" substring="strip()" target="java.lang.String#strip()" :
...
// @end region="apiCalls"
~~~

In the examples above:

- The markup comment opens the region and defines the action.
- `region="..."` names the region.
- Selector `substring` or `regex` identifies the text to operate on within the region.
- `@end region="..."` closes the exact named region.
- Opening and closing markers do not appear in the snippet.

Without a selector, the action applies to the full scope according to the markup tag's rules. When you want to highlight only one name or link one method within a multi-line region, keep a specific selector.

### 3.1. A Named Region Spanning Multiple Lines

~~~java
/**
 * Highlights all occurrences of input during validation:
 * {@snippet :
 *     // @highlight region="validation" substring="input" type=bold :
 *     if (input == null) {
 *         throw new IllegalArgumentException("input");
 *     }
 *     boolean blank = input.isBlank();
 *     if (blank) {
 *         throw new IllegalArgumentException("blank input");
 *     }
 *     // @end region="validation"
 * }
 */
public class ValidationDoc {
}
~~~

Region `validation` starts on the first `if` line and ends at `@end region="validation"`. Selector `substring="input"` is searched across the whole scope. Matches inside both variable names and error messages can be highlighted because markup operates on text rather than parsing Java syntax.

### 3.2. Explicitly Closing Action Regions with Sub-Regions

~~~java
/**
 * Example of nested method and validation regions:
 * {@snippet :
 *     public Response handle(Request request) { // @highlight region="method" substring="handle" type=bold
 *         if (request == null) {                 // @highlight region="validation" substring="request" type=highlighted
 *             throw new IllegalArgumentException("request");
 *         }                                      // @end region="validation"
 *         return service.execute(request);
 *     }                                          // @end region="method"
 * }
 */
public class NestedActionDoc {
}
~~~

`method` covers the entire method; `validation` covers only input validation. Named closing markers make it immediately clear that the inner region closes first and the outer region closes last.

## 4. Named Regions When Regions Overlap

When two regions overlap, closing order can differ from opening order. This requires region names.

Diagram example:

~~~text
Line 1  @start A
Line 2  Content A
Line 3  @start B
Line 4  Content A + B
Line 5  Content A + B
Line 6  @end A
Line 7  Content B
Line 8  @end B
~~~

Span A starts first yet ends before B. Span B starts inside A yet ends after A. The two regions intersect across lines 3 to 5.

With unnamed markers, `@end` closes the nearest unclosed region. When A must end before B, that closing order cannot express the two intersecting spans properly. Name A and B and close each by name:

~~~java
// @highlight region="requestFlow" substring="request" type=bold :
validate(request);
// @highlight region="networkFlow" substring="client" type=highlighted :
Response response = client.send(request);
audit(response);
// @end region="requestFlow"
publish(response);
// @end region="networkFlow"
~~~

In this example:

- `requestFlow` opens first.
- `networkFlow` opens next while `requestFlow` is still open.
- `@end region="requestFlow"` closes the earlier-opened region.
- `networkFlow` continues to cover `publish(response)`.
- `@end region="networkFlow"` closes the remaining region.

This is the explicit way to name and close overlapping regions. Never rely on proximity to guess which region closes.

## 5. Complete External Source Example with Two Overlapping Regions

An external snippet file can hold multiple named regions. Let's use a complete Java example that compiles independently.

File `RegionFlows.java`:

~~~java
package demo;

import java.util.Objects;

public final class RegionFlows {
    static final class Request {
    }

    static final class Response {
    }

    static final class Client {
        Response send(Request request) {
            return new Response();
        }
    }

    private static void validate(Request request) {
        if (request == null) {
            throw new IllegalArgumentException("request");
        }
    }

    private static void audit(Response response) {
        Objects.requireNonNull(response);
    }

    private static void publish(Response response) {
        Objects.requireNonNull(response);
    }

    public void process(Request request, Client client) {
        // @start region="requestFlow"
        validate(request);
        // @start region="networkFlow"
        Response response = client.send(request);
        audit(response);
        // @end region="requestFlow"
        publish(response);
        // @end region="networkFlow"
    }
}
~~~

Two regions:

| Region | Start | End | Content |
| --- | --- | --- | --- |
| `requestFlow` | Before `validate(request)` | After `audit(response)` | Validates request, calls client, and audits response. |
| `networkFlow` | Before `Response response = ...` | After `publish(response)` | Calls client, audits, and publishes response. |

The overlap comprises the client call and audit. `requestFlow` ends first; `networkFlow` continues through the publish line.

### 5.1. Referencing Each Region from Javadoc

File `RegionFlowsDoc.java`:

~~~java
package demo;

/**
 * Prepares and validates the request:
 * {@snippet file="RegionFlows.java" region="requestFlow"}
 *
 * Handles network call and publishes the response:
 * {@snippet file="RegionFlows.java" region="networkFlow"}
 */
public final class RegionFlowsDoc {
}
~~~

Result:

- Snippet `requestFlow` contains lines from `validate(request)` through `audit(response)`.
- Snippet `networkFlow` contains lines from the client call through `publish(response)`.
- Both snippets share overlapping lines because both regions encompass the client call and audit lines.
- `@start` and `@end` markers do not appear in HTML.

This is the benefit of named regions: one source can expose different views over intersecting code lines without duplicating content.

## 6. Nested Regions: Using Names to Show Parent/Child Relationships

For nested regions, names are also helpful even though unnamed markers can close in LIFO order. Use role-descriptive names:

~~~java
// @highlight region="requestHandler" substring="handle" type=bold :
public Response handle(Request request) {
    // @highlight region="inputValidation" substring="request" type=highlighted :
    validate(request);
    // @end region="inputValidation"

    // @highlight region="serviceCall" substring="execute" type=italic :
    Response response = service.execute(request);
    // @end region="serviceCall"

    return response;
}
// @end region="requestHandler"
~~~

The structure reads cleanly:

- `requestHandler` is the outer region spanning the method.
- `inputValidation` and `serviceCall` are two sub-regions inside the method.
- Each sub-region closes right after its corresponding code.
- The outer region closes at the end of the method.

Region names do not have to express parent/child hierarchy with dots or prefixes. Still, a consistent convention like `requestHandler`, `requestHandler.validation`, and `requestHandler.serviceCall` can make large sources easier to read. That is a project naming convention, not special Javadoc syntax.

## 7. Marker Matching Rules and What to Avoid

When multiple regions are open simultaneously, verify every pair by name:

| Opening Marker | Matching Closing Marker |
| --- | --- |
| `@highlight region="validation"` | `@end region="validation"` |
| `@replace region="implementation"` | `@end region="implementation"` |
| `@link region="apiCalls"` | `@end region="apiCalls"` |
| `@start region="requestFlow"` | `@end region="requestFlow"` |

Practical rules:

1. The closing marker name must match the opening name, including case.
2. Every open region needs a matching closing marker.
3. For overlapping regions, name every region and use named closing markers.
4. Avoid opening two active regions with the same name; distinct names keep pairing clear.
5. Do not rename one end without updating the other end.
6. Put markers on their own lines when using `@start`/`@end` in external files so boundaries stand out.
7. For markup actions, put the opening marker on the starting line of scope with a selector matching the target text.

### 7.1. Wrong Closing Marker Name

Wrong:

~~~java
// @highlight region="requestFlow" substring="request" type=bold :
validate(request);
// @end region="networkFlow"
~~~

`requestFlow` was opened, yet the closing marker says `networkFlow`. Javadoc cannot pair this closing marker with `requestFlow` as intended.

Fix:

~~~java
// @highlight region="requestFlow" substring="request" type=bold :
validate(request);
// @end region="requestFlow"
~~~

### 7.2. Missing Closing Marker

Wrong:

~~~java
// @highlight region="validation" substring="input" type=bold :
if (input == null) {
    throw new IllegalArgumentException("input");
}
System.out.println(input);
~~~

`@end region="validation"` is missing. The scope is not closed explicitly, which can cause a markup error or an unintended scope.

Fix:

~~~java
// @highlight region="validation" substring="input" type=bold :
if (input == null) {
    throw new IllegalArgumentException("input");
}
// @end region="validation"
System.out.println(input);
~~~

### 7.3. Closing Overlapping Regions with Unnamed Markers

If A opens before B yet A ends before B, do not use two unnamed `@end` markers to express that closing order. Unnamed markers close the nearest unclosed region, suited only to LIFO nesting.

Use instead:

~~~java
// @highlight region="A" substring="request" type=bold :
validate(request);
// @highlight region="B" substring="client" type=highlighted :
client.send(request);
// @end region="A"
publish();
// @end region="B"
~~~

## 8. Distinguishing Markup-Action Regions from External-Snippet-Selecting Regions

`region` appears in two contexts:

| Syntax | Role |
| --- | --- |
| `// @highlight region="validation"` ... `// @end region="validation"` | Opens a scope for an action to highlight text across multiple lines. |
| `// @start region="validation"` ... `// @end region="validation"` | Marks a slice in an external file so it can be referenced. |
| `{@snippet file="Validation.java" region="validation"}` | Selects the marked region to include in the HTML code block. |

Both of the first two use names and closing markers, yet their roles differ. `@highlight region` opens the highlight action's scope; `@start region` marks an external slice for `{@snippet}` to extract.

External file example:

~~~java
package demo;

public final class Validation {
    public static void check(String input) {
        // @start region="validation"
        if (input == null) {
            throw new IllegalArgumentException("input");
        }
        if (input.isBlank()) {
            throw new IllegalArgumentException("blank");
        }
        // @end region="validation"
    }
}
~~~

Javadoc:

~~~java
/**
 * Extracts only the validation check:
 * {@snippet file="Validation.java" region="validation"}
 */
public final class ValidationDoc {
}
~~~

To highlight text inside the extracted slice as well, configure the appropriate markup action. Do not confuse selecting an external region with opening a region for an action.

## 9. Region Design Workflow for Large Sources

For files with many regions, map out scopes before adding markers. This workflow prevents misnamed or mismatched closes:

1. **Define presentation goals.** Decide whether to extract a whole flow, a sub-step, or two intersecting segments.
2. **Mark start and end lines.** Note each region's endpoints before writing comments.
3. **Sketch line ranges.** Identify whether relationships are nested or overlapping.
4. **Assign distinct names.** Choose role-based names such as `requestFlow`, `networkFlow`, `validation`.
5. **Write opening markers.** Use `@start region="name"` for external snippets or a markup action with `region="name"`.
6. **Write explicit closing markers.** Use `@end region="name"` accurately for every region.
7. **Cross-check marker pairs.** Every opened name must have a matching end with the exact name.
8. **Build Javadoc.** Check for warnings or errors on regions and markup.
9. **Inspect HTML.** Confirm each snippet starts/ends on the right lines and includes any expected overlap.
10. **Compile external Java source if needed.** Markers are comments, so complete source files can be validated independently with `javac`.

A tracking table you can use during review:

| Region Name | Start Line | End Line | Relationship | Verified |
| --- | --- | --- | --- | --- |
| `requestHandler` | Method declaration | End of method | Outer | Yes/No |
| `validation` | Start of check | After last condition | Nested inside requestHandler | Yes/No |
| `networkFlow` | Before client.send | After publish | Overlaps requestFlow | Yes/No |

This table is not Javadoc syntax. It is a scope-management aid when source files carry many markers maintained by multiple contributors.

## 10. Verifying with `javadoc` and `javac`

For external snippets, verify two separate layers:

- `javac` confirms the external Java file is syntactically and type-wise valid.
- `javadoc` confirms region markers, `region` attributes, and HTML output are processed properly.

Suppose the layout is:

~~~text
src/
└── demo/
    ├── RegionFlowsDoc.java
    └── snippet-files/
        └── RegionFlows.java
~~~

Compile the external file:

~~~bash
javac -d out src/demo/snippet-files/RegionFlows.java
~~~

Generate documentation:

~~~bash
javadoc -d docs -sourcepath src demo
~~~

Open `docs/demo/RegionFlowsDoc.html` and verify:

1. Snippet `requestFlow` starts at `validate(request)`.
2. Snippet `requestFlow` ends after `audit(response)`.
3. Snippet `networkFlow` starts at `Response response = client.send(...)`.
4. Snippet `networkFlow` ends after `publish(response)`.
5. `client.send` and `audit` appear in both snippets because the two regions overlap.
6. `@start` and `@end` markers do not appear in rendered code.

If using markup actions in an inline snippet, open the HTML for the class holding the doc comment and check each highlighted/linked/replaced span. Do not rely solely on marker names in source; HTML is the final check confirming scope.

### 10.1. When Javadoc Reports an Error

Check in order:

- Are region names identical at start and end?
- Is a closing marker missing?
- Does a marker close the wrong region name?
- Are two regions with the same name open simultaneously, making pairing ambiguous?
- Were external `@start`/`@end` markers mixed unintentionally with markup-action markers?
- Does `{@snippet}`'s `region` attribute match a region name in the external file?
- Does the external file sit inside `snippet-files` or a configured `--snippet-path`?

After fixing, regenerate Javadoc and inspect the fresh HTML. Never use stale HTML to conclude markers were fixed properly.

## 11. Common Mistakes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Using unnamed regions for overlapping spans. | Unnamed `@end` closes the nearest unclosed region and cannot express the desired closing pairs. | Assign distinct names and use `@end region="name"`. |
| Opening A, opening B, closing A with `@end`. | The unnamed marker closes B because B was opened most recently. | Use `@end region="A"` to close A explicitly. |
| Mismatched opening and closing names. | Javadoc cannot pair markers by name. | Match names identically at both ends. |
| Forgetting to close an outer region after closing an inner one. | The outer region remains open. | Add closing markers for every region. |
| Reusing the same name for concurrently open regions. | Hard to pair markers and can produce invalid region structure. | Use distinct names for every active region. |
| Thinking a named region creates a snippet by itself. | A name only identifies a scope; `{@snippet region=...}` must select an external region or a markup action must apply formatting. | Distinguish markers, selectors, and referencing tags. |
| Thinking two overlapping regions cannot both be extracted. | Each named region can be selected separately; overlapping lines appear in both snippets. | Reference each region name with separate `{@snippet}` tags. |
| Checking only the source file. | Markers may look right while HTML extracts the wrong span. | Build Javadoc and inspect content and endpoints in HTML. |
| Checking only HTML while ignoring source. | Rendered snippet may look fine while the external Java file fails to compile. | Run `javac` when source validity must be confirmed. |

## 12. Self-Check Exercises

### Exercise 1 — Distinguishing Nested and Overlapping

A opens at line 1, B opens at line 3, A closes at line 6, and B closes at line 9. What structure is this?

**Answer:** Two overlapping regions. A starts first yet closes before B; B starts inside A and continues after A ends.

### Exercise 2 — Why Are Unnamed Markers Unsuitable?

~~~java
// @highlight region substring="request" type=bold :
validate(request);
// @highlight region substring="client" type=highlighted :
client.send(request);
// @end
publish();
// @end
~~~

If you want the first region to end right after `client.send` and the second to continue past `publish`, does the code above achieve that?

**Answer:** No. The first `@end` closes the most recently opened region, namely the second one. To close the first region before the second, assign names:

~~~java
// @highlight region="A" substring="request" type=bold :
validate(request);
// @highlight region="B" substring="client" type=highlighted :
client.send(request);
// @end region="A"
publish();
// @end region="B"
~~~

### Exercise 3 — Fixing a Misnamed Closing Marker

~~~java
// @replace region="implementation" substring="internalCall" replacement="call" :
internalCall();
// @end region="usage"
~~~

**Answer:** Change the final marker to `@end region="implementation"`.

### Exercise 4 — Selecting External Regions

An external file has two overlapping regions, `setup` and `send`. To display each region in two separate documentation paragraphs, how many snippet tags are needed?

**Answer:** Two `{@snippet}` tags, referencing the same file with `region="setup"` and `region="send"` respectively.

### Exercise 5 — How Do Action Regions and External Regions Differ?

Do `@highlight region="validation"` and `@start region="validation"` perform the same function?

**Answer:** No. `@highlight region` opens a scope for a highlight action. `@start region` marks an external region so a `{@snippet}` tag can select it.

### Exercise 6 — Should Every Region Be Named?

A snippet has only one small region, opened once and closed right afterward. Is naming mandatory?

**Answer:** No. Unnamed regions fit simple scopes and close in LIFO order. Naming is especially useful when there are multiple regions, deep nesting, or overlapping spans.

## Summary

- In nested regions, one region lies completely inside another; overlapping regions intersect without full containment.
- Unnamed regions close with `@end` and follow the nearest-unclosed-region (LIFO) rule.
- Named regions open with `region="name"` and close explicitly with `@end region="name"`.
- When regions overlap and close out of opening order, assign distinct names and close by name.
- Named regions clarify start/end points and reduce marker-pairing errors as source evolves.
- `@highlight`, `@replace`, and `@link` can use named regions for action scopes; `@start`/`@end` mark named regions in external snippets.
- `{@snippet file="..." region="name"}` selects a named region to display; overlapping regions can be extracted independently and share overlapping lines.
- Check markers, run `javadoc`, and inspect HTML; for external Java source, also run `javac` to confirm the source file is valid.

## Official References

1. [Oracle — JavaDoc Guide: Snippets, JDK 26, section Regions](https://docs.oracle.com/en/java/javase/26/javadoc/snippets.html): named regions, unnamed regions, nested regions, and overlapping regions.
2. [Oracle — JavaDoc Documentation Comment Specification, JDK 26, section Snippets and Regions](https://docs.oracle.com/en/java/javase/26/docs/specs/javadoc/doc-comment-spec.html#snippet): markup region syntax, start/end markers, and scope resolution.
3. [Oracle — The javadoc Command, JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javadoc.html): generating docs, external snippets, and snippet search path options.
4. [OpenJDK — JEP 413: Code Snippets in Java API Documentation](https://openjdk.org/jeps/413): snippet and markup comment design introduced in Java 18.
