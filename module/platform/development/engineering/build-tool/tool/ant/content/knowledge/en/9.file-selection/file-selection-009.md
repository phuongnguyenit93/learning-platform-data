# Combining Selectors with `and`, `or`, and `not`

In Apache Ant, `FileSet` helps select files by path and filtering criteria. When a single condition is insufficient to express a requirement, you can combine multiple selectors using three logical operators: **and**, **or**, and **not**. They allow expressing rules such as "Java files that also contain a keyword", "files with a Java or Groovy extension", or "select config files while excluding auto-generated directories".

The `<and>`, `<or>`, and `<not>` elements are selector containers. They do not compile or copy files themselves; they combine the boolean results of child selectors to determine whether a file is selected. Understanding how to nest containers properly helps a buildfile express filtering conditions cleanly so they can be read and changed without writing multiple separate targets.

## 1. How Do Selectors in a FileSet Work?

A `FileSet` represents a set of files selected from a base directory. You can constrain files with `include` and `exclude` patterns, then use selectors to further inspect attributes or contents of each file.

Simple example:

```xml
<fileset dir="src">
    <include name="**/*.java"/>
    <exclude name="**/generated/**"/>
</fileset>
```

This example selects files whose paths match `**/*.java` under `src` while excluding files inside the `generated` branch. Patterns decide which files qualify by path; selectors add other criteria such as filename, content, or size.

A selector typically returns a boolean result for each file:

- `true`: the file satisfies the selector's condition.
- `false`: the file does not satisfy the condition.

When multiple conditions exist, Ant needs to combine these results. That is the job of `<and>`, `<or>`, and `<not>`.

## 2. The `<and>` Selector — All Conditions Must Be True

`<and>` returns true when **all child selectors** return true. If even one child selector does not match, the entire `<and>` group does not match.

You can read `<and>` like the word "and" in a requirement:

> Select a file if it is a Java file **and** contains the string `TODO`.

Example:

```xml
<fileset dir="src">
    <and>
        <filename name="**/*.java"/>
        <contains text="TODO"/>
    </and>
</fileset>
```

In this example:

1. `<filename name="**/*.java"/>` checks whether the file path matches the Java file pattern.
2. `<contains text="TODO"/>` checks whether the file content contains the string `TODO`.
3. `<and>` selects a file only when both conditions are true.

AND truth table:

| Condition A | Condition B | A AND B |
|---|---|---|
| True | True | True |
| True | False | False |
| False | True | False |
| False | False | False |

### 2.1. Using AND to Filter Multiple Attributes

An AND group can contain more than two selectors:

```xml
<fileset dir="src">
    <and>
        <filename name="**/*Service.java"/>
        <contains text="@Service"/>
        <contains text="TODO"/>
    </and>
</fileset>
```

A selected file must match `*Service.java`, contain `@Service`, and also contain `TODO`. If any condition is missing, the file is omitted from the result.

This is useful when compiling a list of files for review, such as finding Java services that still have TODO notes.

### 2.2. Multiple Direct Selectors in a FileSet

When multiple selectors are placed directly inside a FileSet without wrapping them in a container, Ant combines them with an implicit AND: a file must satisfy all of those selectors.

```xml
<fileset dir="src">
    <filename name="**/*.java"/>
    <contains text="TODO"/>
</fileset>
```

Logically, this syntax is equivalent to:

```xml
<fileset dir="src">
    <and>
        <filename name="**/*.java"/>
        <contains text="TODO"/>
    </and>
</fileset>
```

When conditions become complex, writing `<and>` explicitly helps readers see the logical structure and distinguish that condition group from nested OR or NOT groups.

## 3. The `<or>` Selector — Only One Condition Needs to Be True

`<or>` returns true when **at least one child selector** returns true. If all child selectors are false, the OR group does not match.

You can read `<or>` like the word "or":

> Select a file if it is a Java file **or** a Groovy file.

Example:

```xml
<fileset dir="src">
    <or>
        <filename name="**/*.java"/>
        <filename name="**/*.groovy"/>
    </or>
</fileset>
```

Files with either a `.java` or `.groovy` extension can be selected. A file is not required to have both extensions at once.

OR truth table:

| Condition A | Condition B | A OR B |
|---|---|---|
| True | True | True |
| True | False | True |
| False | True | True |
| False | False | False |

### 3.1. OR Across Multiple Content Criteria

OR can also combine content conditions:

```xml
<fileset dir="src">
    <and>
        <filename name="**/*.java"/>
        <or>
            <contains text="@Deprecated"/>
            <contains text="TODO"/>
            <contains text="FIXME"/>
        </or>
    </and>
</fileset>
```

The overall condition is: the file must be Java **and** its content must contain at least one of the three strings `@Deprecated`, `TODO`, or `FIXME`.

If a file contains all three strings, the OR group still evaluates to true once for that file. OR does not produce three duplicate copies of the same file in the FileSet.

### 3.2. When Should You Use OR?

OR fits well when multiple alternatives satisfy the same goal:

- Selecting multiple file extensions, such as `.java` or `.groovy`.
- Selecting files containing any of several keywords to review.
- Accepting multiple filenames or input types.
- Combining alternative conditions inside a single logical group.

If you place multiple selectors directly inside a FileSet and want them to operate as OR, wrap them in `<or>`. Direct selectors are combined by implicit AND.

## 4. The `<not>` Selector — Negating a Condition

`<not>` inverts the result of its child selector:

- If the child selector is true, `<not>` returns false.
- If the child selector is false, `<not>` returns true.

You can read `<not>` as "does not satisfy the condition" or "is not".

Example: select files in `src` while excluding test files ending with `Test.java`:

```xml
<fileset dir="src">
    <and>
        <filename name="**/*.java"/>
        <not>
            <filename name="**/*Test.java"/>
        </not>
    </and>
</fileset>
```

The file must be Java and must not match `**/*Test.java`. `UserService.java` can be selected; `UserServiceTest.java` is excluded.

NOT truth table:

| Condition A | NOT A |
|---|---|
| True | False |
| False | True |

### 4.1. NOT Only Contains One Child Selector

`<not>` is used to negate **a single child selector**. If you want to negate a group of multiple conditions, place that group inside a container like `<and>` or `<or>`, then wrap that container in `<not>`.

For example, excluding files whose names end with `Test.java` **or** `IT.java`:

```xml
<fileset dir="src">
    <not>
        <or>
            <filename name="**/*Test.java"/>
            <filename name="**/*IT.java"/>
        </or>
    </not>
</fileset>
```

The `<or>` group is true if a file matches either pattern. `<not>` inverts the result of the whole group, so only files matching neither pattern are selected.

Do not place multiple sibling selectors directly inside `<not>` intending to negate all of them. Group the conditions first so the expression has clear meaning.

## 5. Nesting Selector Containers to Build Compound Expressions

The strength of selector containers is that they can be nested. One container can hold single selectors or another container, allowing you to describe expressions similar to parentheses in mathematical logic.

Example:

```xml
<fileset dir="src">
    <and>
        <filename name="**/*.java"/>
        <or>
            <contains text="TODO"/>
            <contains text="FIXME"/>
        </or>
        <not>
            <filename name="**/generated/**"/>
        </not>
    </and>
</fileset>
```

The expression above can be read as:

```text
Is a Java file
AND
(Content contains TODO OR content contains FIXME)
AND
NOT (path lies in the generated branch)
```

A file is selected only if it simultaneously satisfies all three parts:

1. Path matches `**/*.java`.
2. Content has `TODO` or `FIXME`.
3. Path does not match `**/generated/**`.

This is cleaner than creating multiple nearly identical FileSets and processing their results across different targets.

### 5.1. File-by-File Analysis Example

Suppose a directory contains these files:

```text
src/
├── main/
│   ├── UserService.java
│   └── OrderService.java
├── test/
│   └── UserServiceTest.java
└── generated/
    └── AutoService.java
```

With the condition:

```xml
<and>
    <filename name="**/*.java"/>
    <contains text="TODO"/>
    <not>
        <filename name="**/generated/**"/>
    </not>
</and>
```

We can analyze the results as follows (assuming only `UserService.java` and `AutoService.java` contain `TODO`):

| File | Is Java? | Has TODO? | Inside generated? | Selected? |
|---|---:|---:|---:|---:|
| `main/UserService.java` | Yes | Yes | No | Yes |
| `main/OrderService.java` | Yes | No | No | No |
| `test/UserServiceTest.java` | Yes | No | No | No |
| `generated/AutoService.java` | Yes | Yes | Yes | No |

The outcome shows that selectors do not merely check each condition independently. The AND container requires all branches to be true together, and NOT removes the `generated` branch even though that file has a Java extension and contains TODO.

## 6. Combining Selectors with Include and Exclude

In a FileSet, `include` and `exclude` patterns act as a path-based filtering layer; selectors act as an additional condition layer. Both can be combined to create manageable file selection rules.

Example:

```xml
<fileset dir="src">
    <!-- Consider only Java files. -->
    <include name="**/*.java"/>

    <!-- Exclude auto-generated files. -->
    <exclude name="**/generated/**"/>

    <!-- Among remaining files, take only services with TODO. -->
    <and>
        <filename name="**/*Service.java"/>
        <contains text="TODO"/>
    </and>
</fileset>
```

The selection flow can be understood in steps:

1. Ant examines files beneath the base directory `src`.
2. The include pattern limits candidates to Java files.
3. The exclude pattern removes paths inside `generated`.
4. The AND group requires remaining files to end with `Service.java` and contain `TODO`.

A file must pass all filtering layers to appear in the FileSet results.

If no include is declared, the FileSet defaults to treating every file under the base directory as a candidate, except those excluded. Selectors still filter those candidates.

### 6.1. Direct Multiple Selectors vs. Selector Containers

The following example has two direct selectors:

```xml
<fileset dir="src">
    <filename name="**/*.java"/>
    <contains text="TODO"/>
</fileset>
```

They are combined by implicit AND. If you want the filename condition to be Java **or** Groovy, you need to write:

```xml
<fileset dir="src">
    <or>
        <filename name="**/*.java"/>
        <filename name="**/*.groovy"/>
    </or>
</fileset>
```

Do not rely on placing two sibling selectors to express OR. Use `<or>` to explicitly state that only one condition needs to be true.

## 7. Commonly Combined Selectors

`and`, `or`, and `not` are containers, not specific file-checking conditions. Inside them, you place selectors that perform the actual checks.

Common selectors:

| Selector | Purpose |
|---|---|
| `<filename>` | Checks path or filename against a pattern |
| `<contains>` | Checks whether a file contains a text string |
| `<size>` | Checks file size against a threshold and comparison relation |
| `<date>` | Checks file modification time against a date-time condition |
| `<type>` | Distinguishes resource types such as file or directory where supported |
| `<modified>` | Compares modification status against corresponding resources per mapper configuration |

Example combining filename and content:

```xml
<fileset dir="logs">
    <and>
        <filename name="**/*.log"/>
        <contains text="ERROR"/>
    </and>
</fileset>
```

This example selects log files containing the string `ERROR`. Other selectors such as `size` or `date` can be used when filtering by size or modification time is needed; containers only combine boolean outcomes and do not change the semantics of child selectors.

Another example using OR to select files with one of two keywords:

```xml
<fileset dir="config">
    <or>
        <contains text="deprecated"/>
        <contains text="legacy"/>
    </or>
</fileset>
```

A file is selected if its contents include `deprecated` or `legacy`. If you want only `.properties` files having one of the two keywords, add a filename condition inside an AND group:

```xml
<fileset dir="config">
    <and>
        <filename name="**/*.properties"/>
        <or>
            <contains text="deprecated"/>
            <contains text="legacy"/>
        </or>
    </and>
</fileset>
```

## 8. Thinking Through Logical Expressions Before Writing XML

Before writing complex selectors, write the requirement out as a short sentence or logical expression. Then convert each group into an XML container.

Example requirement:

> Select XML or properties configuration files, provided they are inside the `config` directory, contain the keyword `endpoint`, and are not template files.

Logical expression:

```text
(XML OR properties)
AND contains(endpoint)
AND NOT(template)
```

One way to express this in Ant:

```xml
<fileset dir=".">
    <and>
        <or>
            <filename name="config/**/*.xml"/>
            <filename name="config/**/*.properties"/>
        </or>
        <contains text="endpoint"/>
        <not>
            <filename name="config/**/*template*"/>
        </not>
    </and>
</fileset>
```

The OR group selects one of the two file types. The AND group additionally requires the `endpoint` content. The NOT group excludes files with `template` in their path according to the declared pattern.

When an expression has multiple layers, indent the XML by container so the parenthesized structure stays visible. Avoid writing all selectors on one long line, as it becomes hard to see which condition is negated or belongs to which OR branch.

## 9. Common Mistakes When Combining Selectors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Result contains zero files | AND contains an overly strict condition or a non-matching pattern | Test each selector individually and recombine step by step |
| File satisfies an OR branch but is still excluded | Another outer AND condition is not satisfied | Write out the logical expression first and check each group |
| File is excluded even though child selector is true | `<not>` is inverting the result | Clarify which condition needs negation and where NOT is placed |
| Used multiple direct selectors expecting OR | Sibling selectors in FileSet are combined with implicit AND | Wrap alternatives inside `<or>` |
| Placed multiple selectors directly inside `<not>` | NOT accepts only one child selector | Wrap multiple conditions in `<and>` or `<or>`, then negate that container |
| File was removed before selectors ran | `include` did not match or `exclude` removed the file | Check include/exclude patterns alongside selectors |
| Filename pattern does not match | Wrong relative path or wildcard | Check base directory and `<filename>` pattern |
| Contains condition does not match | Content lacks search string or case sensitivity behaves unexpectedly | Check file contents and attributes of the `contains` selector |
| Invalid XML | Incorrectly nested containers or missing closing tag | Check that each `<and>`, `<or>`, and `<not>` has valid XML structure |

### 9.1. How to Isolate a Condition Causing Over-Filtering

When a FileSet returns fewer files than expected, temporarily test each condition group:

1. Keep only the include pattern to confirm path-based candidates.
2. Add the first single selector and observe the change.
3. Add remaining selectors step by step.
4. For OR, verify each alternative branch.
5. For NOT, verify the child selector before inverting the result.
6. Once you find the condition filtering files out, adjust the pattern or container structure.

You can use a `copy` target into a test directory or an appropriate resource-listing task to inspect the selected file set. When testing, use a separate output directory to avoid overwriting project data.

## 10. Combined Example: Selecting Source Files for Review

Suppose a project has Java and Groovy source code. The team wants to assemble a list of files needing review with these requirements:

- Select only `.java` or `.groovy` files.
- Content contains `TODO` or `FIXME`.
- Do not select files inside `generated`.
- Do not select test files having a `Test` suffix before the extension.

You can write:

```xml
<project name="selector-demo" default="collect-review-files" basedir=".">

    <property name="source.dir" location="src"/>
    <property name="review.dir" location="build/review"/>

    <target name="collect-review-files">
        <mkdir dir="${review.dir}"/>

        <copy todir="${review.dir}">
            <fileset dir="${source.dir}">
                <and>
                    <or>
                        <filename name="**/*.java"/>
                        <filename name="**/*.groovy"/>
                    </or>

                    <or>
                        <contains text="TODO"/>
                        <contains text="FIXME"/>
                    </or>

                    <not>
                        <filename name="**/generated/**"/>
                    </not>

                    <not>
                        <filename name="**/*Test.java"/>
                    </not>
                    <not>
                        <filename name="**/*Test.groovy"/>
                    </not>
                </and>
            </fileset>
        </copy>
    </target>

</project>
```

The `collect-review-files` target creates the output directory and uses `copy` to copy files satisfying the entire AND group. Inside that group, two OR groups express alternatives; the NOT groups filter out auto-generated files and test files.

This example illustrates how to structure conditions. When applying it to a real project, adjust the source directory, test suffixes, and output directory layout handling to your specific needs. The `copy` task can preserve the relative path structure under the FileSet depending on configuration; if a different output layout is needed, consult the task's attributes and options.

## 11. Conclusion

In Ant, `<and>`, `<or>`, and `<not>` are selector containers used to combine the results of child selectors. `<and>` requires all conditions to be true; `<or>` requires at least one condition to be true; `<not>` inverts the result of one child selector. Containers can be nested to build compound expressions analogous to parentheses in logic.

When building a FileSet, distinguish include/exclude patterns from selectors, remember that sibling selectors are combined with implicit AND, and use explicit containers when OR or NOT is needed. Writing filtering requirements as logical expressions first and then translating them to XML keeps conditions readable, controllable, and less error-prone when a project has many file selection rules.
