# Replacing Content with `replace` and `replaceregexp`

During a build, projects frequently need to update the contents of configuration files, resources, or documents. For example, you might change an old service address, update a version, flip a configuration flag, or normalize text formatting. Apache Ant provides two useful tasks for this job: `<replace>` and `<replaceregexp>`.

`<replace>` searches for a specific character string and replaces it with another string. `<replaceregexp>` searches for content using a regular expression (regex), allowing replacement of strings that vary according to a pattern. Understanding the difference helps you pick the right task, avoid unintended replacements, and keep builds repeatable.

## 1. Choosing a Task by Replacement Type

| Need | Suitable Task | How Content Is Matched |
|---|---|---|
| Replace a fixed token such as `@app.name@` | `<replace>` | Literal string matching |
| Change a fixed URL to a new URL | `<replace>` | Exact match of the old string |
| Replace all versions of the form `version=x.y.z` | `<replaceregexp>` | Pattern matching with regex |
| Rewrite codes such as `INV-1234` to `1234-INV` | `<replaceregexp>` | Using capture groups |
| Delete a fixed string | `<replace>` | Replace the target string with an empty string |
| Normalize multiple text variants under one rule | `<replaceregexp>` | Using a regex pattern and appropriate flags |

Both tasks can process a single file or multiple files via supported attributes and resource collections. The file scope should be clearly bounded to avoid modifying unrelated data by mistake.

## 2. Replacing Literal Strings with `<replace>`

The `<replace>` task searches for the string specified in the `token` attribute and replaces it with the value in `value`. The search string is literal text and is not interpreted as a regex.

For example, the file `src/config/application.properties` contains:

```properties
application.name=@app.name@
service.url=http://old.example.internal/api
feature.preview=true
```

You can replace the token and URL with:

```xml
<replace file="src/config/application.properties"
         token="@app.name@"
         value="Inventory Service"/>

<replace file="src/config/application.properties"
         token="http://old.example.internal/api"
         value="https://api.example.com"/>
```

After running the target containing these two tasks, the corresponding content becomes:

```properties
application.name=Inventory Service
service.url=https://api.example.com
feature.preview=true
```

Key attributes:

- `file`: path to a single file to process.
- `token`: literal string to find.
- `value`: replacement string. Set to an empty string to delete the token.
- `dir`: base directory when processing a group of files.
- `includes` and `excludes`: patterns to select or exclude files when working with a directory.

When `file` is used, the task processes the specified file. When `dir` is used together with include/exclude patterns, the task can apply replacements to the matching group of files. Do not combine conflicting input specifications; consult the task documentation for the Ant version in use if you also need to combine nested resources.

## 3. Using `<replace>` in a Buildfile Target

Complete example creating an updated configuration copy in the build directory:

```xml
<project name="replace-demo" default="prepare-config" basedir=".">

    <property name="source.file" location="src/config/application.properties"/>
    <property name="output.dir" location="build/config"/>
    <property name="output.file" location="${output.dir}/application.properties"/>

    <target name="prepare-config">
        <mkdir dir="${output.dir}"/>
        <copy file="${source.file}" tofile="${output.file}"/>
        <replace file="${output.file}"
                 token="@app.name@"
                 value="Inventory Service"/>
        <replace file="${output.file}"
                 token="@app.version@"
                 value="2.1.0"/>
    </target>

</project>
```

This workflow copies the template file first, then replaces content on the copy in `build/config`. As a result, each build can regenerate the output from the source template without accumulating applied changes in the original file.

Run the target:

```sh
ant prepare-config
```

If you need to modify a source file directly, `file` can point straight to that file. However, for repeatable build pipelines, it is generally better to create an output copy and perform replacements on that copy so the source data remains intact.

## 4. Replacing Multiple Tokens with Nested `<replacefilter>`

When one file requires replacing multiple tokens, token/value pairs can be grouped inside a single `<replace>` task using nested `<replacefilter>` elements:

```xml
<replace file="build/config/application.properties">
    <replacefilter token="@app.name@" value="Inventory Service"/>
    <replacefilter token="@app.version@" value="2.1.0"/>
    <replacefilter token="@service.url@" value="https://api.example.com"/>
</replace>
```

This declaration keeps replacements for the same file side by side, making them easy to read and update. You can combine this with a properties file or Ant properties if you want to separate configuration data from the buildfile; in that case, use the exact `replacefilter` attributes supported by your Ant version.

If you need to replace a token across multiple files, you can use the directory form:

```xml
<replace dir="build/config"
         includes="**/*.properties"
         token="@service.url@"
         value="https://api.example.com"/>
```

The task applies only to `.properties` files matching the pattern under `build/config`. The pattern `**/*.properties` selects files with the `.properties` extension in the root directory and subdirectories.

## 5. Deleting Strings with `<replace>`

To delete a literal string, set `value` to an empty string:

```xml
<replace file="build/config/application.properties"
         token="@temporary.comment@"
         value=""/>
```

For example, if the file has the line:

```properties
# @temporary.comment@
application.name=Inventory Service
```

the token `@temporary.comment@` is deleted. The rest of the line, including the `#` character and whitespace, is preserved. If you want to delete an entire line or varying formats, a regex may be more suitable.

## 6. Pattern-Based Replacement with `<replaceregexp>`

The `<replaceregexp>` task uses regular expressions to match content by pattern. This is useful when old values may differ yet follow the same format.

For example, a file may contain the lines:

```properties
application.name=Inventory Service
application.version=1.4.0
build.version=1.4.0
```

To update every line with the key `application.version` or `build.version` to `2.1.0`, you can use:

```xml
<replaceregexp file="build/config/application.properties"
               match="^(application\.version|build\.version)=.*$"
               replace="\1=2.1.0"
               flags="gm"/>
```

Here:

- `match` is the regex expression to search for.
- `replace` is the replacement content.
- `flags` controls matching behavior; `g` replaces all matches, and `m` enables multiline mode for line start/end anchors.
- `\.` in the XML attribute is passed to the regex so that the dot is treated as a literal dot. An unescaped dot in regex matches any single character.
- `\1` references the first capture group in the expression.

In Java regex, capture groups are numbered starting from 1 in order of opening parentheses. In the example, the first group is `application.version` or `build.version`, so `\1=2.1.0` preserves the key name and replaces the value part.

Note: inside an XML attribute, the backslash is not an XML escape character. The `\1` syntax in the example is passed verbatim to Ant/Java's regex engine. If the expression contains XML special characters such as `&` or `<`, they must be escaped according to XML rules, such as `&amp;` or `&lt;`.

## 7. Meaning of Regex Flags

The `flags` attribute adjusts replacement behavior. Common flags include:

| Flag | Meaning |
|---|---|
| `g` | Replace all matches within the processing scope |
| `i` | Case-insensitive matching |
| `m` | Enable multiline mode so `^` and `$` operate per line |
| `s` | Enable dotall mode so `.` can also match newline characters |

Flags are combined into a single string, such as `flags="gi"` to replace all matches case-insensitively. Ant's regex support is based on Java regular expression syntax; use syntax and flags supported by Java.

Without the `g` flag, replacement typically affects only the first match per processing unit. When all occurrences must be replaced, declare `g` explicitly.

## 8. Replacing with Capture Groups

Capture groups let you preserve part of the matched content while modifying the rest.

For example, changing codes like `INV-1234` to `1234-INV`:

```xml
<replaceregexp file="build/orders.txt"
               match="([A-Z]+)-([0-9]+)"
               replace="\2-\1"
               flags="g"/>
```

If the file contains:

```text
INV-1234
ORD-5678
```

the output is:

```text
1234-INV
5678-ORD
```

The group `([A-Z]+)` captures the letters; the group `([0-9]+)` captures the digits. The replacement string `\2-\1` swaps the two groups. This handles structured data patterns that literal `<replace>` cannot express directly.

## 9. Processing Multiple Files with Nested `<fileset>`

`<replaceregexp>` can process a specific file or a collection of files via `fileset`:

```xml
<replaceregexp match="http://old\.example\.com"
               replace="https://example.com"
               flags="g">
    <fileset dir="build/resources">
        <include name="**/*.properties"/>
        <include name="**/*.xml"/>
        <exclude name="**/third-party/**"/>
    </fileset>
</replaceregexp>
```

This example replaces the URL in `.properties` and `.xml` files under `build/resources` while excluding the `third-party` directory. Using `fileset` controls scope and avoids applying replacements across the entire repository.

With `<replace>`, `dir`, `includes`, and `excludes` can be used to select multiple files. With `<replaceregexp>`, a nested `fileset` is usually the clearest way to specify multiple sources.

## 10. Line-by-Line Processing with `byline`

`<replaceregexp>` provides the `byline` attribute. When `byline="true"` is enabled, the task processes the file line by line instead of reading the entire content as a single block. This is helpful when the regex only needs to match within individual lines and the file is large.

Example replacing only the value of the `debug` key:

```xml
<replaceregexp file="build/config/application.properties"
               match="^debug=.*$"
               replace="debug=false"
               byline="true"/>
```

With `byline="true"`, the expression cannot match a pattern spanning multiple lines because each line is processed separately. If the regex needs to see multi-line content, use whole-content processing mode and choose appropriate regex flags.

## 11. A Complete Buildfile Combining Both Tasks

The example below copies a template file into the build directory, replaces literal tokens with `<replace>`, and then normalizes the version with regex:

```xml
<project name="content-replacement" default="prepare-resources" basedir=".">

    <property name="source.file" location="src/main/resources/application.properties"/>
    <property name="output.dir" location="build/resources"/>
    <property name="output.file" location="${output.dir}/application.properties"/>

    <target name="prepare-resources">
        <mkdir dir="${output.dir}"/>
        <copy file="${source.file}" tofile="${output.file}"/>

        <replace file="${output.file}">
            <replacefilter token="@app.name@" value="Inventory Service"/>
            <replacefilter token="@service.url@" value="https://api.example.com"/>
        </replace>

        <replaceregexp file="${output.file}"
                       match="^(application\.version=)[0-9.]+$"
                       replace="\1 2.1.0"
                       flags="m"/>
    </target>

</project>
```

In this example, token substitution is handled literally; the regex step applies to the structured version line. If a capture group is used to preserve `application.version=`, the replacement string must match the exact desired format. For example, to avoid adding a space between `=` and the value, one might write:

```xml
<replaceregexp file="${output.file}"
               match="^(application\.version=)[0-9.]+$"
               replace="\12.1.0"
               flags="m"/>
```

When a replacement string places a digit immediately after `$1` (or `\1`), group syntax can become ambiguous or hard to read because the replacement parser may interpret the following digit as part of the group number. You can write the expression to avoid ambiguity, such as capturing up to a separator or replacing the entire line with a fixed string. When the target is simply a fixed version, the clearest approach is:

```xml
<replaceregexp file="${output.file}"
               match="^application\.version=.*$"
               replace="application.version=2.1.0"
               flags="m"/>
```

## 12. XML Escaping and Special Characters in Regex

Regexes are placed inside XML attributes, so they must follow both sets of rules: XML syntax and Java regex syntax.

| Character to Represent | Inside an XML Attribute |
|---|---|
| `&` | `&amp;` |
| `<` | `&lt;` |
| `>` | Can be written directly, or `&gt;` for clarity |
| `"` | Wrap the attribute in single quotes or use `&quot;` |
| Literal dot in regex | `\.` |
| Backslash in regex | Written in Java regex syntax, e.g., `\d` |

Example matching a URL containing `&`:

```xml
<replaceregexp file="build/config/url.txt"
               match="mode=old&amp;active=true"
               replace="mode=new&amp;active=true"/>
```

The XML parser converts `&amp;` into `&` before Ant passes the string to the regex engine. Failing to escape `&` in XML can prevent the buildfile from parsing properly.

## 13. Encoding and Preserving Source Files

Replacement tasks modify file contents. When working with Vietnamese or non-ASCII characters, ensure the reading and writing encodings match the data. Check which encoding attributes are supported by the task in your Ant version and declare the charset when needed.

A build workflow is generally safer when it:

1. Keeps template files in the source directory.
2. Copies files into the build directory.
3. Runs `<replace>` or `<replaceregexp>` on the copy.
4. Verifies the output content before packaging.

Do not apply text replacement to binary files such as images, fonts, JARs, or ZIPs. These files are not text and can be corrupted if a task reads and writes them as character content.

## 14. Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| `<replace>` does not replace content | Token does not match exactly or points to the wrong file | Check token text, whitespace, case sensitivity, and `file`/`dir` paths |
| Regex replaces too much content | Pattern is too broad or `g` is enabled unintentionally | Narrow `match`, use `^`/`$` anchors, and test individual cases |
| Regex replaces only the first match | The `g` flag is not enabled | Add `flags="g"` if all matches should be replaced |
| Fails to match a literal dot or parenthesis | Regex character has special meaning | Escape characters according to Java regex, e.g., `\.` for a literal dot |
| Buildfile XML error when regex has `&` or `<` | Characters not escaped for XML | Use `&amp;`, `&lt;`, or appropriate quotes |
| Capture group replaces the wrong part | Wrong group numbering or `\1`, `\2` reference | Count opening parentheses of capture groups and check the replacement string |
| Regex does not match across multiple lines | `byline` is enabled or multiline flags/patterns are missing | Disable `byline` when whole-file matching is needed and use suitable regex flags |
| Vietnamese characters are corrupted | Read/write encoding mismatch | Check the file's charset and the task's encoding attributes |
| Unexpected files are modified | `dir`, `includes`, or `fileset` scope is too broad | Restrict the file list and exclude directories that do not need processing |

## 15. Checklist for Choosing and Using Replacement Tasks

- [ ] If replacing a fixed string, use `<replace>` with `token` and `value`.
- [ ] If a flexible pattern is needed, use `<replaceregexp>` with `match` and `replace`.
- [ ] Enable the `g` flag only when you want to replace every match.
- [ ] Use capture groups when preserving part of the old content.
- [ ] Choose `byline` based on whether the regex needs line-by-line or whole-content matching.
- [ ] Restrict file scope with `file`, `dir`, include/exclude, or `fileset`.
- [ ] Escape characters according to both XML and Java regex rules.
- [ ] Specify the appropriate encoding for text files.
- [ ] Keep source template files intact if the workflow needs repeatable builds.
- [ ] Inspect the output content to confirm only intended positions were modified.

`<replace>` is suited for clear, readable literal replacements. `<replaceregexp>` is suited when the target content is described by patterns, capture groups, or regex rules. Using the right task, bounding the file scope properly, and verifying output makes content processing in Ant predictable and maintainable.