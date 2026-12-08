# Processing Text Streams with FilterChain

In Apache Ant, `FilterChain` allows transforming text content as a task reads and writes data. You can chain multiple filters to filter lines, replace tokens, expand properties, normalize whitespace, add prefixes, or extract only part of the content. Filters execute in the order they are declared, so a single filter chain can perform multiple sequential processing steps within one operation.

`FilterChain` is commonly used with tasks such as `<copy>`, `<loadfile>`, `<loadproperties>`, `<loadresource>`, `<concat>`, and `<move>`. This lets the build file process text content during the build without writing a separate auxiliary program for each transformation.

## 1. What Is FilterChain?

`<filterchain>` is a datatype containing a sequence of filter readers. Each filter receives a character stream from the previous step, performs a transformation, and passes the result to the next filter. The final filter supplies the processed content to the task using the FilterChain.

Example of a processing pipeline:

```text
Source text file
       |
       v
  HeadFilter
       |
       v
  LineContains
       |
       v
  PrefixLines
       |
       v
Output text file
```

With the chain above, Ant takes a number of leading lines, keeps lines matching a condition, and then adds a prefix to each remaining line.

FilterChain is not a standalone task. It is a nested configuration inside a task that supports text stream processing. The task is responsible for reading the source, passing the content through the filter chain, and writing or storing the result.

## 2. Basic Syntax

Example of using FilterChain inside the `<copy>` task:

```xml
<copy file="input.txt" tofile="build/output.txt">
    <filterchain>
        <prefixlines prefix="[BUILD] "/>
    </filterchain>
</copy>
```

The `<copy>` task reads `input.txt`, passes each line through the `prefixlines` filter, and writes the transformed content into `build/output.txt`. Each line receives the string `[BUILD] ` at the beginning.

A FilterChain can contain multiple filters:

```xml
<filterchain>
    <headfilter lines="100"/>
    <linecontains>
        <contains value="ERROR"/>
    </linecontains>
    <prefixlines prefix="[LOG] "/>
</filterchain>
```

Filters are applied sequentially from top to bottom. Changing the filter order can change the output. In the example, `headfilter` limits the input to 100 lines before `linecontains` filters lines containing `ERROR`; finally, `prefixlines` adds a prefix to the retained lines.

### 2.1. Tasks That Support FilterChain

According to the Apache Ant documentation, built-in tasks that support a nested `<filterchain>` include:

| Task | How FilterChain Is Used |
|---|---|
| `<copy>` | Transforms file content while copying to another location |
| `<move>` | Transforms content during a file move operation |
| `<loadfile>` | Reads filtered content into an Ant property |
| `<loadproperties>` | Filters content before loading key-value pairs as properties |
| `<loadresource>` | Reads a resource and stores filtered content in a property |
| `<concat>` | Concatenates content from resources with a filtering step |

Not every task accepts `<filterchain>`. Check the documentation of the task in use before adding the nested element. If the task does not support this datatype, Ant reports a configuration error rather than automatically applying filters.

### 2.2. Using FilterChain with `loadfile`

`<loadfile>` reads a file's content and stores the result in a property. With a FilterChain, the content is transformed before the property receives its value:

```xml
<loadfile srcfile="README.txt" property="readme.preview">
    <filterchain>
        <headfilter lines="5"/>
    </filterchain>
</loadfile>

<echo message="${readme.preview}"/>
```

The example saves the first five lines of `README.txt` into `readme.preview`. The `<echo>` task then displays the property value. This is a convenient way to extract part of a file for notifications or further build processing.

## 3. Commonly Used Filters

Ant provides many built-in filter readers. Some filters have a short syntax, such as `<headfilter/>`; this syntax is equivalent to declaring a `<filterreader>` pointing to the filter's implementation class.

| Filter | Purpose |
|---|---|
| `headfilter` | Reads a number of leading lines, optionally skipping initial lines |
| `tailfilter` | Reads a number of trailing lines, optionally skipping trailing lines |
| `linecontains` | Keeps only lines containing specified strings |
| `linecontainsregexp` | Keeps only lines matching a regular expression |
| `replacetokens` | Replaces marked tokens in content with configured values |
| `expandproperties` | Replaces `${property}` expressions in content with Ant property values |
| `prefixlines`, `suffixlines` | Adds a prefix or suffix to each line |
| `striplinecomments` | Removes lines starting with declared comment strings |
| `stripjavacomments` | Removes Java-style comments |
| `striplinebreaks` | Deletes specified line break characters |
| `tabstospaces` | Replaces tab characters with a specified number of spaces |
| `sortfilter` | Sorts lines in the stream |
| `tokenfilter` | Splits content into tokens and filters or modifies each token |

Not every filter suits every kind of data. For example, `stripjavacomments` understands Java comment syntax, whereas `striplinecomments` only removes lines starting with declared comment prefixes.

## 4. Filtering Lines by Content

### 4.1. `linecontains`

`linecontains` retains lines containing specified strings. Example:

```xml
<copy file="application.log" tofile="build/errors.log">
    <filterchain>
        <linecontains>
            <contains value="ERROR"/>
        </linecontains>
    </filterchain>
</copy>
```

Only lines containing the string `ERROR` are written to `build/errors.log`. Other lines are dropped from the stream.

Multiple search strings can be declared:

```xml
<linecontains>
    <contains value="ERROR"/>
    <contains value="database"/>
</linecontains>
```

By default, a line must contain all declared strings to be kept. Since Ant 1.10.4, the `matchAny="true"` attribute changes the rule to require at least one string:

```xml
<linecontains matchAny="true">
    <contains value="ERROR"/>
    <contains value="WARN"/>
</linecontains>
```

The `negate="true"` attribute inverts the condition, keeping non-matching lines:

```xml
<linecontains negate="true">
    <contains value="DEBUG"/>
</linecontains>
```

This example removes lines containing `DEBUG` and retains the remaining lines.

### 4.2. `linecontainsregexp`

To filter by a more complex pattern, use `linecontainsregexp`:

```xml
<copy file="application.log" tofile="build/http-errors.log">
    <filterchain>
        <linecontainsregexp>
            <regexp pattern="HTTP/[0-9.]+ 5[0-9][0-9]"/>
        </linecontainsregexp>
    </filterchain>
</copy>
```

The pattern above selects lines with HTTP status codes in the 500 range. `negate="true"` can be used to keep non-matching lines. Matching is case-sensitive by default; the `casesensitive` attribute lets you adjust this behavior.

Since Ant 1.10.2, `regexp` can be declared directly as the `regexp` attribute on `linecontainsregexp`. For older versions, use nested `<regexp pattern="..."/>` as shown above for broader syntax compatibility.

## 5. Replacing Tokens in Content with `replacetokens`

`replacetokens` replaces tokens located between opening and closing delimiters with declared values. By default, tokens use `@` on both ends, such as `@APP_NAME@`.

Suppose template file `app.properties.template` contains:

```properties
app.name=@APP_NAME@
app.version=@APP_VERSION@
app.environment=@ENVIRONMENT@
```

The build file can replace the tokens with Ant properties:

```xml
<project name="filterchain-demo" default="prepare-config" basedir=".">
    <property name="app.name" value="inventory"/>
    <property name="app.version" value="2.4.0"/>
    <property name="environment" value="staging"/>

    <target name="prepare-config">
        <copy file="app.properties.template"
              tofile="build/app.properties">
            <filterchain>
                <replacetokens>
                    <token key="APP_NAME" value="${app.name}"/>
                    <token key="APP_VERSION" value="${app.version}"/>
                    <token key="ENVIRONMENT" value="${environment}"/>
                </replacetokens>
            </filterchain>
        </copy>
    </target>
</project>
```

Result in `build/app.properties`:

```properties
app.name=inventory
app.version=2.4.0
app.environment=staging
```

### 5.1. Changing Token Delimiters

If the template uses `{{` and `}}`, custom opening and closing delimiters can be declared:

```xml
<replacetokens begintoken="{{" endtoken="}}">
    <token key="APP_NAME" value="${app.name}"/>
</replacetokens>
```

Then `{{APP_NAME}}` is replaced with the value of `${app.name}`.

### 5.2. Reading Tokens from a Properties File

If there are many tokens, key-value pairs can be stored in a separate properties file:

```properties
APP_NAME=inventory
APP_VERSION=2.4.0
ENVIRONMENT=staging
```

With the general FilterReader form, the properties file can be loaded directly using the `propertiesfile` parameter:

```xml
<copy file="app.properties.template" tofile="build/app.properties">
    <filterchain>
        <filterreader classname="org.apache.tools.ant.filters.ReplaceTokens">
            <param type="propertiesfile" value="tokens.properties"/>
        </filterreader>
    </filterchain>
</copy>
```

The `tokens.properties` file contains pairs such as `APP_NAME=inventory` and `APP_VERSION=2.4.0`. In the convenient `<replacetokens>` syntax, the `propertiesResource` attribute can be used to read tokens from an Ant resource. When the number of tokens is large or varies by environment, separate the replacement table into an independently managed file for easier updates.

## 6. Expanding Ant Properties in Text

`expandproperties` replaces Ant property expressions such as `${app.version}` inside file content with the current property values.

Example file `message.txt`:

```text
Application: ${app.name}
Version: ${app.version}
```

Build file:

```xml
<project name="expand-demo" default="expand-message">
    <property name="app.name" value="inventory"/>
    <property name="app.version" value="2.4.0"/>

    <target name="expand-message">
        <copy file="message.txt" tofile="build/message.txt">
            <filterchain>
                <expandproperties/>
            </filterchain>
        </copy>
    </target>
</project>
```

Output content:

```text
Application: inventory
Version: 2.4.0
```

Since Ant 1.8.3, `expandproperties` can accept a nested `<propertyset>` to restrict which properties may be expanded. This is useful when you only want to substitute a specific group of properties in the content.

Do not confuse `expandproperties` with `replacetokens`. `expandproperties` looks for Ant's `${...}` syntax; `replacetokens` looks for tokens with user-defined delimiters, defaulting to `@...@`.

## 7. Normalizing Lines and Whitespace

### 7.1. `prefixlines` and `suffixlines`

`prefixlines` adds a string to the beginning of each line:

```xml
<filterchain>
    <prefixlines prefix="// Generated: "/>
</filterchain>
```

`suffixlines` adds a string to the end of each line (available since Ant 1.8.0):

```xml
<filterchain>
    <suffixlines suffix=" ;"/>
</filterchain>
```

These filters are useful when generating text files with source markers, formatting lines, or adding syntax around every line. Make sure the added string matches the output format; for example, adding `//` only fits formats that support that comment syntax.

### 7.2. `tabstospaces`

The `tabstospaces` filter replaces tab characters with spaces. The `tablength` attribute sets how many spaces replace one tab; the default is 8:

```xml
<filterchain>
    <tabstospaces tablength="4"/>
</filterchain>
```

This filter can normalize indentation in text files. However, it does not understand programming language syntax and does not guarantee full source code formatting according to a style guide.

### 7.3. `striplinebreaks`

`striplinebreaks` removes line break characters. By default, the filter removes `\r` and `\n`:

```xml
<filterchain>
    <striplinebreaks/>
</filterchain>
```

A custom set of characters to remove can be specified via the `linebreaks` attribute/parameter when using the general filter reader form. For example, removing parentheses:

```xml
<filterreader classname="org.apache.tools.ant.filters.StripLineBreaks">
    <param name="linebreaks" value="()"/>
</filterreader>
```

Be careful: removing line breaks joins lines together. This can break the structure of properties files, CSV, Java, or formats where line boundaries are meaningful.

### 7.4. `striplinecomments` and `stripjavacomments`

`striplinecomments` removes lines starting with declared comment strings:

```xml
<filterchain>
    <striplinecomments>
        <comment value="#"/>
        <comment value="//"/>
    </striplinecomments>
</filterchain>
```

This filter is suitable for simple configuration formats where comment lines start with `#` or `//`. It does not automatically strip mid-line comments and does not parse language syntax.

`stripjavacomments` strips comments using Java syntax:

```xml
<filterchain>
    <stripjavacomments/>
</filterchain>
```

Use this filter only for appropriate Java data. Do not use it arbitrarily on XML, properties, JavaScript, or other languages with different comment rules.

## 8. Selecting a Portion of Content with HeadFilter and TailFilter

`headfilter` takes a number of lines from the start of the stream. By default it takes 10 lines; the `lines` attribute changes the number of lines to keep. The `skip` attribute skips a number of initial lines before reading data.

Example taking lines 3 through 17:

```xml
<filterchain>
    <headfilter lines="15" skip="2"/>
</filterchain>
```

`tailfilter` takes a number of lines from the end of the stream and can skip a number of trailing lines:

```xml
<filterchain>
    <tailfilter lines="10" skip="2"/>
</filterchain>
```

This example takes the last 10 lines after skipping the final two lines of data.

The two filters can be combined to extract a middle slice. For example, taking the last five lines of the first 15 lines:

```xml
<filterchain>
    <headfilter lines="15"/>
    <tailfilter lines="5"/>
</filterchain>
```

A value of `lines="-1"` means passing through all remaining lines, which is often useful when you only want to skip some lines with `skip`.

## 9. Processing Tokens with TokenFilter

`tokenfilter` splits the input stream into tokens and applies string filters to each token. By default, `LineTokenizer` splits data by line. A different tokenizer can be chosen if you want to process the entire content or split by whitespace.

Example removing blank lines, deleting tabs, and trimming leading/trailing whitespace on each line:

```xml
<filterchain>
    <tokenfilter>
        <deletecharacters chars="\t"/>
        <trim/>
        <ignoreblank/>
    </tokenfilter>
</filterchain>
```

Filters inside `tokenfilter` are applied sequentially to each token:

- `deletecharacters` deletes specified characters.
- `trim` removes leading and trailing whitespace from a token.
- `ignoreblank` discards empty tokens.
- `replacestring` replaces a fixed string.
- `replaceregex` replaces strings matching a regular expression.
- `containsstring` or `containsregex` keeps only tokens matching a condition.
- `uniqfilter` removes tokens that duplicate the preceding token; often useful after sorting.

### 9.1. Replacing Strings with `replacestring`

Example replacing `localhost` with `staging.example.com` in each line:

```xml
<filterchain>
    <tokenfilter>
        <replacestring from="localhost" to="staging.example.com"/>
    </tokenfilter>
</filterchain>
```

### 9.2. Replacing with Regular Expressions

`replaceregex` replaces parts matching a regex pattern. For example, changing `version=1.0` to `version=2.0`:

```xml
<filterchain>
    <tokenfilter>
        <replaceregex pattern="version=[0-9.]+"
                      replace="version=2.0"/>
    </tokenfilter>
</filterchain>
```

Regex flags such as `i` for case-insensitivity and `g` to replace all matches can be used according to the filter's behavior. Regex syntax and flags are described in Ant's Regexp/ReplaceRegexp documentation.

### 9.3. Choosing the Right Tokenizer

`tokenfilter` supports one tokenizer. If none is declared, `LineTokenizer` is the default:

| Tokenizer | How Data Is Split | When to Use |
|---|---|---|
| `linetokenizer` | Splits by line, recognizing `\r`, `\n`, or `\r\n` | Filtering logs, configuration lines, or text lists |
| `filetokenizer` | Treats the entire input as one token | Transforming text patterns across the whole file; avoid on very large files |
| `stringtokenizer` | Splits by whitespace or a set of delimiter characters | Processing lists of tokens or words |

Example wrapping every non-whitespace token in square brackets:

```xml
<filterchain>
    <tokenfilter>
        <stringtokenizer/>
        <replaceregex pattern="(.+)" replace="[\1]"/>
    </tokenfilter>
</filterchain>
```

`filetokenizer` treats the entire data as one token and therefore may need to hold a large amount of content in memory. Do not choose it for very large files unless processing the entire content as a single string is strictly necessary.

## 10. Filter Order Affects Results

FilterChain processes filters in the order declared. Two chains with the same filters in different orders can produce different results.

Example chain A:

```xml
<filterchain>
    <headfilter lines="20"/>
    <linecontains>
        <contains value="ERROR"/>
    </linecontains>
</filterchain>
```

This chain searches for `ERROR` only within the first 20 lines.

Chain B:

```xml
<filterchain>
    <linecontains>
        <contains value="ERROR"/>
    </linecontains>
    <headfilter lines="20"/>
</filterchain>
```

This chain first keeps all lines containing `ERROR`, and then takes only the first 20 lines of the filtered result. The two chains are not equivalent if error lines exceed 20 or are scattered throughout the file.

When designing a chain, clearly determine:

1. Does the data need filtering by line, by token, or across the whole content?
2. Which step must happen first so later steps receive the right data?
3. Does any filter delete lines, alter line boundaries, or modify content that a subsequent condition needs to read?
4. Does the final output still match the format expected by the target task?

## 11. Reusing a FilterChain with `refid`

If multiple tasks need the same processing chain, a FilterChain can be declared once and referenced via `refid`:

```xml
<project name="shared-filterchain" default="copy-text">

    <filterchain id="normalize-text">
        <tokenfilter>
            <trim/>
            <ignoreblank/>
        </tokenfilter>
        <prefixlines prefix="[NORMALIZED] "/>
    </filterchain>

    <target name="copy-text">
        <copy file="input.txt" tofile="build/input.txt">
            <filterchain refid="normalize-text"/>
        </copy>
    </target>

</project>
```

When a FilterChain uses `refid`, it references an already declared FilterChain. Do not place additional filters or other attributes inside the referencing element. This reuse lets tasks apply the same processing rules and reduces duplicated configuration.

## 12. Writing a Custom FilterReader

If the built-in filters do not meet requirements, a custom FilterReader can be written in Java. A custom FilterReader must extend `java.io.FilterReader` and can be declared in the build file using `<filterreader classname="..."/>`.

Example declaration structure:

```xml
<copy file="input.txt" tofile="build/output.txt">
    <filterchain>
        <filterreader classname="com.example.ant.UppercaseFilter">
            <classpath>
                <pathelement location="lib/custom-filters.jar"/>
            </classpath>
            <param name="locale" value="vi-VN"/>
        </filterreader>
    </filterchain>
</copy>
```

The class name, JAR, and parameter in the example are illustrative. The specified class must be available on the filter's classpath; if configuration parameters are needed, the implementation must support the `Parameterizable` mechanism Ant requires for FilterReaders.

For token-level filtering instead of direct Reader processing, Ant also allows creating custom filters by implementing `TokenFilter.Filter` and registering via `<typedef>`. This approach suits transformations that operate on individual token strings.

## 13. Notes on Text, Encoding, and Binary Data

FilterChain operates on character streams. Use it for text files such as `.txt`, `.properties`, `.xml`, `.csv`, logs, or templates. Do not apply text filters to JARs, images, archives, or other binary data, because converting bytes to characters and transforming them can corrupt the content.

When processing text with non-ASCII characters, pay attention to the reading and writing encoding of the task. If the source and destination use different encodings, configure appropriate encodings using the attributes of the task in use. Do not assume FilterChain automatically detects every encoding accurately.

Some filters alter line counts, whitespace, or tokens. They can lose the original formatting. For example, `striplinebreaks` joins lines together, `trim` strips leading and trailing whitespace on tokens, and `sortfilter` reorders lines. Use them only when the output format permits those changes.

For content containing secrets, access tokens, or personal data, avoid writing expanded values to logs or broadly accessible output files. In particular, `expandproperties` can insert property values into content, so expand only the necessary properties.

## 14. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Ant reports invalid nested `filterchain` | Task in use does not support FilterChain or it is misplaced | Check task documentation and place FilterChain at the correct nesting level |
| Tokens are not replaced | Tokens in the file do not match keys or opening/closing delimiters | Verify exact token text, `begintoken`, `endtoken`, and declared keys |
| `${property}` remains unchanged in output | `expandproperties` was not used or the property is undeclared | Add the appropriate filter and ensure the property has a value before filtering |
| No lines remain after filtering | `linecontains` or regex condition is too strict | Check source data, patterns, and `matchAny`/`negate` rules |
| Results differ when filter order changes | Each filter receives transformed data from the preceding filter | Reorder the chain to match the desired processing sequence |
| Output file loses line breaks | `striplinebreaks` or an unsuitable tokenizer/delimiter is used | Remove the line-stripping filter or set an appropriate output delimiter |
| Output file is corrupted | FilterChain applied to binary data or wrong encoding used | Filter only text files and configure the correct encoding on the task |
| Custom FilterReader not found | Class or dependency is missing from the filter classpath | Declare a nested `<classpath>` or the appropriate library path |
| Processing large files is slow or memory-heavy | Using filters that read the entire content, such as `filetokenizer` or `sortfilter` | Choose line-based filters when possible and avoid holding the whole file in memory |

## 15. Complete Example: Filtering Logs and Generating Configuration

The following example performs two distinct tasks using FilterChain: extracting error lines from logs and generating a configuration file from a template.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="filterchain-example" default="prepare-output" basedir=".">

    <property name="app.name" value="inventory"/>
    <property name="app.version" value="2.4.0"/>
    <property name="app.environment" value="staging"/>

    <target name="filter-log">
        <copy file="logs/application.log"
              tofile="build/application-errors.log">
            <filterchain>
                <linecontains matchAny="true">
                    <contains value="ERROR"/>
                    <contains value="FATAL"/>
                </linecontains>
                <prefixlines prefix="[REVIEW] "/>
            </filterchain>
        </copy>
    </target>

    <target name="prepare-config">
        <copy file="config/app.properties.template"
              tofile="build/app.properties">
            <filterchain>
                <replacetokens>
                    <token key="APP_NAME" value="${app.name}"/>
                    <token key="APP_VERSION" value="${app.version}"/>
                    <token key="ENVIRONMENT" value="${app.environment}"/>
                </replacetokens>
            </filterchain>
        </copy>
    </target>

    <target name="prepare-output" depends="filter-log,prepare-config">
        <echo message="Filtered log and application configuration are ready."/>
    </target>

</project>
```

Template file `config/app.properties.template`:

```properties
app.name=@APP_NAME@
app.version=@APP_VERSION@
app.environment=@ENVIRONMENT@
```

When running `ant prepare-output`, Ant executes both dependent targets. `filter-log` keeps only lines containing `ERROR` or `FATAL`, then adds the prefix `[REVIEW] `. `prepare-config` replaces three tokens in the template file with build properties. Both tasks write their output to the `build` directory.

The example assumes the source directories and input files already exist. If the `build` directory needs to be created first, add a `<mkdir dir="build"/>` task to a preparation target or create a `prepare-directories` dependency for both processing targets.

## 16. Checklist for Using FilterChain

- [ ] The task in use supports nested `<filterchain>`.
- [ ] FilterChain processes only text data with an appropriate encoding.
- [ ] Filters are ordered in the desired transformation sequence.
- [ ] Line filters and regex patterns are chosen based on real data.
- [ ] Replacement tokens match opening delimiters, closing delimiters, and keys exactly.
- [ ] Properties to expand are declared before FilterChain runs.
- [ ] The impact of removing lines, whitespace, or line breaks has been considered.
- [ ] Output is written to an appropriate location without accidentally overwriting source files.
- [ ] Shared FilterChains are reused via `refid` when appropriate.
- [ ] Secrets are not printed or expanded into logs or unprotected outputs.

FilterChain turns text-processing operations into composable and reusable steps inside an Ant build file. By choosing the right task, the right filters, and the right order, you can filter logs, generate configurations from templates, normalize content, and prepare resources for subsequent build stages while keeping the workflow clearly described in `build.xml`.

Reference: [Apache Ant Manual — FilterChains and FilterReaders](https://ant.apache.org/manual/Types/filterchain.html).