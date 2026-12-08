# Mapping Names with `globmapper`, `regexpmapper`, `flattenmapper`, and Composite Mappers

In Apache Ant, many file operations require selecting sources and then determining destination names or paths. For example, when copying source code, you may want to change the `.java` extension to `.java.bak`; when gathering reports from multiple directories, you may want to strip directory paths; or when creating multiple copies under different naming rules, you need to apply multiple mappings to the same file.

Ant handles this with a **mapper**. A mapper takes a source path name and returns one or more destination path names. Mappers are typically nested inside tasks such as `copy` or `move`, where Ant performs the file operation after computing the destination names.

This lesson covers the commonly used mappers: `globmapper`, `regexpmapper`, `flattenmapper`, along with two ways to combine mappers: `chainedmapper` and `compositemapper`. You will also see how to choose an appropriate mapper, avoid name collisions, and verify mapping results.

## 1. What Is a Mapper?

A mapper describes a rule for transforming a source filename into a destination filename. The mapper itself only determines destination names; the enclosing task performs the copying, moving, or file processing.

For example, a project has:

```text
project/
├── src/
│   ├── Main.java
│   └── com/example/Service.java
└── dist/
```

If you want to copy the Java files to the `dist` directory and change the extension to `.java.bak`, a mapper can generate the destination names:

| Relative source name | Mapped destination name |
|---|---|
| `Main.java` | `Main.java.bak` |
| `com/example/Service.java` | `com/example/Service.java.bak` |

In the `copy` task, `fileset` decides which source files are selected, while the mapper decides the corresponding destination names. These two concerns are independent:

- `include` and `exclude` filter the source file set.
- The mapper transforms the path names of the selected files.
- `copy` or `move` executes the filesystem operation.

A mapper is typically declared inside the task:

```xml
<copy todir="dist">
    <fileset dir="src">
        <include name="**/*.java"/>
    </fileset>
    <mapper>
        <globmapper from="*.java" to="*.java.bak"/>
    </mapper>
</copy>
```

`todir` is the destination root directory. Names returned by the mapper are placed beneath this directory, preserving path components that the mapping rule does not remove.

## 2. `globmapper`: Mapping with Glob Patterns

`globmapper` uses `from` and `to` patterns to alter filenames. It is a simple choice when the renaming rule has a clear structure, such as changing an extension or adding a suffix.

Basic syntax:

```xml
<mapper>
    <globmapper from="*.java" to="*.class"/>
</mapper>
```

The `*` in the source pattern represents the preserved portion of the name, which is substituted into the `*` position in the destination pattern. With the example above:

| Source | Destination |
|---|---|
| `Main.java` | `Main.class` |
| `Service.java` | `Service.class` |

You can append a suffix:

```xml
<mapper>
    <globmapper from="*.txt" to="*.txt.bak"/>
</mapper>
```

Example usage inside the `copy` task:

```xml
<project name="glob-mapper-demo" default="backup">

    <target name="backup">
        <mkdir dir="dist"/>

        <copy todir="dist">
            <fileset dir="src">
                <include name="**/*.txt"/>
            </fileset>
            <mapper>
                <globmapper from="*.txt" to="*.txt.bak"/>
            </mapper>
        </copy>
    </target>

</project>
```

If `src/docs/readme.txt` is a source, the corresponding destination name will be `dist/docs/readme.txt.bak`. The mapper processes the relative name within the source set; `todir` provides the destination root directory.

### When to Use `globmapper`

Use `globmapper` when the renaming rule is simple and can be expressed via a portion matched by `*`, such as:

- Adding or changing a file extension.
- Adding a prefix or suffix.
- Transforming a group of files according to a uniform naming rule.

If the rule requires multiple capture groups, complex name validation, or regular-expression-based transformations, consider `regexpmapper`.

## 3. `regexpmapper`: Mapping with Regular Expressions

`regexpmapper` uses regular expressions to describe source name patterns and capture groups to construct destination names. It is suitable when renaming rules are more complex than a single `*` substitution.

For example, changing the `.java` extension to `.class`:

```xml
<mapper>
    <regexpmapper
        from="^(.*)\.java$"
        to="\1.class"/>
</mapper>
```

Explanation:

- `^` marks the start of the string.
- `(.*)` captures the path name portion.
- `\.` matches a literal dot before the extension.
- `java$` requires the string to end with `.java`.
- `\1` in the destination pattern references the first capture group.

Result:

| Source | Destination |
|---|---|
| `Main.java` | `Main.class` |
| `com/example/Service.java` | `com/example/Service.class` |

More complex naming conventions can be transformed. For example, adding a `compiled-` prefix to `.xml` files:

```xml
<mapper>
    <regexpmapper
        from="^(.*)\.xml$"
        to="compiled-\1.xml"/>
</mapper>
```

For source `config/app.xml`, the mapped name is `compiled-config/app.xml`.

### Capture Groups and Replacement Patterns

If an expression has multiple groups, you can reference each group in the destination pattern:

```xml
<mapper>
    <regexpmapper
        from="^([a-z]+)-([0-9]+)\.log$"
        to="archive/\2/\1.log"/>
</mapper>
```

Example:

| Source | Group 1 | Group 2 | Destination |
|---|---|---|---|
| `service-2026.log` | `service` | `2026` | `archive/2026/service.log` |
| `worker-17.log` | `worker` | `17` | `archive/17/worker.log` |

When writing regular expressions in XML, backslashes `\` do not need to be escaped according to Java string rules because they are XML attribute values. Still, the expression must conform to the regex syntax used by the mapper in your version of Ant. Carefully check special characters and path separators when renaming paths.

### Notes When Using `regexpmapper`

- Anchor expressions with `^` and `$` when matching the whole source name to avoid unintended partial matches.
- Use `\.` to match a literal dot in an extension.
- Define capture groups clearly so the destination pattern remains readable.
- Test cases where a source name does not match the regex; the mapper may produce no destination name for such cases.
- Avoid overly broad expressions if multiple source names could map to the same destination.

## 4. `flattenmapper`: Removing Directory Paths

`flattenmapper` removes directory components from the source path name and keeps only the final filename.

Example:

| Source | Result |
|---|---|
| `src/com/example/Main.java` | `Main.java` |
| `reports/2026/test.xml` | `test.xml` |
| `docs/setup/readme.txt` | `readme.txt` |

Declaration:

```xml
<mapper>
    <flattenmapper/>
</mapper>
```

Example gathering all XML reports from subdirectories into one directory:

```xml
<copy todir="dist/reports">
    <fileset dir="reports">
        <include name="**/*.xml"/>
    </fileset>
    <mapper>
        <flattenmapper/>
    </mapper>
</copy>
```

With this mapper, `reports/unit/test.xml` and `reports/integration/test.xml` are both mapped to `test.xml` in `dist/reports`.

### Name Collision Risk When Flattening

Removing directories can cause multiple source files with the same basename to map to the same destination name. For example:

```text
reports/
├── unit/test.xml
└── integration/test.xml
```

Both become `test.xml`. In that case, the task may overwrite or encounter conflicts depending on implementation and configuration. Do not rely on scan order to decide which content is kept.

Before using `flattenmapper`, ensure filenames are unique or choose another rule that preserves distinguishing information, such as retaining part of the directory structure with an appropriate mapper.

## 5. Other Common Mappers

In addition to the three primary mappers, Ant provides several other useful mappers:

| Mapper | Purpose |
|---|---|
| `identitymapper` | Leaves the source path name unchanged |
| `mergemapper` | Maps multiple source names to a single fixed destination name |
| `packagemapper` | Converts path-style Java package names to package format according to mapper rules |
| `unpackagemapper` | Converts dotted package names into directory path structures |
| `chainedmapper` | Passes the output of the previous mapper to the next mapper |
| `compositemapper` | Combines the results of multiple mappers applied independently to the same source name |

Example of `identitymapper`:

```xml
<mapper>
    <identitymapper/>
</mapper>
```

This mapper returns the source name as is. It is useful when a shared configuration requires a mapper element, while one processing branch does not need to rename files.

Example of `mergemapper`:

```xml
<mapper>
    <mergemapper to="all-reports.xml"/>
</mapper>
```

Sources are mapped to the same name `all-reports.xml`. The mapper only determines the destination name; whether contents are concatenated, overwritten, or otherwise handled depends on the task using the mapper. Do not assume `mergemapper` automatically merges file contents.

## 6. `chainedmapper`: Sequential Composition

`chainedmapper` executes a sequence of mappings. The output of the first mapper becomes the input of the second mapper, continuing in declared order.

For example, suppose you want to:

1. Strip directories to leave only the basename.
2. Change the `.java` extension to `.class`.

You can write:

```xml
<mapper>
    <chainedmapper>
        <flattenmapper/>
        <globmapper from="*.java" to="*.class"/>
    </chainedmapper>
</mapper>
```

With source `src/com/example/Main.java`, the process proceeds as follows:

```text
src/com/example/Main.java
          |
          v
flattenmapper
          |
          v
Main.java
          |
          v
globmapper (*.java -> *.class)
          |
          v
Main.class
```

Usage example:

```xml
<copy todir="dist/classes">
    <fileset dir="src">
        <include name="**/*.java"/>
    </fileset>
    <mapper>
        <chainedmapper>
            <flattenmapper/>
            <globmapper from="*.java" to="*.class"/>
        </chainedmapper>
    </mapper>
</copy>
```

Results of the source files are placed directly into `dist/classes` as basenames with the updated extension. If two packages share the same class name, the results will collide; only use this approach when flattening the structure is intentional.

### Order in `chainedmapper` Matters

These two chains are not equivalent:

```xml
<chainedmapper>
    <flattenmapper/>
    <globmapper from="*.java" to="*.class"/>
</chainedmapper>
```

and:

```xml
<chainedmapper>
    <globmapper from="*.java" to="*.class"/>
    <flattenmapper/>
</chainedmapper>
```

The first chain drops directories first, then changes the extension. The second chain changes the extension while the name still contains the path, and only then drops directories. In simple cases both may yield the same final result, but with directory-dependent patterns or more complex rules, order determines what input subsequent mappers receive.

Trace the input and output of each step when building a chain to avoid discrepancies.

## 7. `compositemapper`: Combining Multiple Results in Parallel

`compositemapper` also contains multiple mappers, but combines them differently from `chainedmapper`. Each child mapper is applied independently to the original source name; results are combined into a list of mapped results.

For example, suppose you want to create two copies from each Java file:

- One copy preserving directory structure and appending a `.bak` suffix.
- One copy keeping only the basename.

Declaration:

```xml
<mapper>
    <compositemapper>
        <globmapper from="*.java" to="*.java.bak"/>
        <flattenmapper/>
    </compositemapper>
</mapper>
```

For source `src/com/example/Main.java`, the two results are:

| Child mapper | Destination name |
|---|---|
| `globmapper` | `src/com/example/Main.java.bak` |
| `flattenmapper` | `Main.java` |

In the `copy` task, you must enable `enablemultiplemappings="true"` to use all results returned by the composite mapper:

```xml
<copy todir="dist" enablemultiplemappings="true">
    <fileset dir="src">
        <include name="**/*.java"/>
    </fileset>
    <mapper>
        <compositemapper>
            <globmapper from="*.java" to="*.java.bak"/>
            <flattenmapper/>
        </compositemapper>
    </mapper>
</copy>
```

The `enablemultiplemappings` attribute on `copy` defaults to `false`. At its default, the task uses only one mapping per source file. Set `true` when you genuinely want to copy a source to multiple destination names. Check the documentation of other tasks if using a composite mapper outside `copy`, as handling multiple results depends on the task.

### Distinguishing `chainedmapper` and `compositemapper`

| Criterion | `chainedmapper` | `compositemapper` |
|---|---|---|
| Processing model | Sequential | Parallel on the original source name |
| Input to next mapper | Output of previous mapper | Original source name |
| Result | Series of chained transformations | List of results from child mappers |
| Purpose | Multiple consecutive renaming steps | Producing multiple destination names from one source |
| Example | Flatten then change extension | Create both a backup copy and a flattened copy |

This is the most important distinction when choosing a combined mapper. If you need multi-step transformations, use chained; if you need multiple independent outputs, use composite.

## 8. Generic Mapper and Nested Mapper in Tasks

Ant allows declaring a mapper by type name or using a specialized mapper element. Example using the generic mapper with the `type` attribute:

```xml
<copy todir="dist">
    <fileset dir="src">
        <include name="**/*.java"/>
    </fileset>
    <mapper type="glob" from="*.java" to="*.java.bak"/>
</copy>
```

This syntax is concise for a single simple mapper. When combining mappers or when you want the buildfile to express the mapper type explicitly, you can use specialized elements:

```xml
<copy todir="dist">
    <fileset dir="src">
        <include name="**/*.java"/>
    </fileset>
    <mapper>
        <globmapper from="*.java" to="*.java.bak"/>
    </mapper>
</copy>
```

Combined mappers are typically nested inside `<mapper>` so the task receives a single mapper configuration:

```xml
<mapper>
    <chainedmapper>
        <flattenmapper/>
        <globmapper from="*.txt" to="*.txt.bak"/>
    </chainedmapper>
</mapper>
```

Element names and attributes must match the mapper type and task being used. Not every task supports every mapper or every attribute; consult the task documentation before using advanced configurations.

## 9. Combining Mappers with `fileset` and `copy`/`move` Tasks

A mapper does not locate files on its own. The source set is usually defined via `fileset`, and the mapper then transforms the name of each selected file.

Example copying configuration files into a release structure:

```xml
<target name="copy-config">
    <copy todir="dist/config">
        <fileset dir="src">
            <include name="**/*.yml"/>
            <exclude name="**/local-*.yml"/>
        </fileset>
        <mapper>
            <regexpmapper
                from="^(.*)\.yml$"
                to="\1.production.yml"/>
        </mapper>
    </copy>
</target>
```

The FileSet selects only YAML files and excludes local configurations. The mapper preserves the entire relative path before the extension and adds the `.production` suffix; this also handles YAML files located directly in the FileSet root directory.

With the `move` task, mapper declaration is similar:

```xml
<move todir="archive">
    <fileset dir="reports">
        <include name="**/*.xml"/>
    </fileset>
    <mapper>
        <flattenmapper/>
    </mapper>
</move>
```

The `move` task transfers sources to the mapped destination names. Be careful with `flattenmapper` because multiple sources may share the same destination name; moving can lose or overwrite data if collisions are not resolved beforehand.

## 10. Handling Multiple Mappings and Name Collisions

A mapper may return no destination name if the source name does not match the rule. Another mapper may return multiple destination names. Furthermore, multiple distinct source files may map to the same destination name.

Before running a task across the entire project, check for these scenarios:

- **No match:** source does not match `from` or the regex, so there is no destination name under that rule.
- **Multiple results:** a composite mapper returns multiple paths for one source; the task must permit multiple mappings.
- **Duplicate destinations:** two different sources map to the same destination name, commonly seen with `flattenmapper` or `mergemapper`.
- **Unintended destinations:** overly broad regex or glob expressions alter paths differently from what was expected.
- **Invalid destination paths:** replacement patterns produce names with characters or structures incompatible with the operating system.

To reduce risk:

1. Start with a small FileSet containing a few representative files.
2. Write down the relative source names and expected destination names for each mapper.
3. Test individual mappers before combining them.
4. Ensure unique destination outputs unless the task intentionally writes multiple sources to one location.
5. Only enable `enablemultiplemappings` when you want one source to produce multiple copies.
6. Do not use `flattenmapper` if basenames are not unique.

## 11. Diagnosing When a Mapper Does Not Yield Expected Results

| Symptom | Possible cause | Resolution |
|---|---|---|
| Files copied without name changes | Mapper does not match source names or task does not use mapper as expected | Check `from`, `to`, and where the mapper is declared |
| No destination files created | Pattern or regex does not match; FileSet selected no sources | Check `include`, `exclude`, and relative paths |
| Only one of several destination names created | `enablemultiplemappings` is at default `false` or task uses a single mapping | Check task support for multiple mappings and enable as needed |
| Files overwritten after flattening | Multiple sources share the same basename | Retain directories in destination names or create a unique naming rule |
| Regex does not transform name part as expected | Wrong capture group or `\1`, `\2` reference | Check regex, anchors, and capture group ordering |
| Incorrect `chainedmapper` output | Wrong mapper order or later mapper does not match earlier output | Trace intermediate output after each mapper |
| Destination path repeats or misses directories | Confused relative paths with `todir` or flattening | Compute the name returned by the mapper before joining with the destination directory |

A good practice is to test each mapper individually in a test target before moving to chained or composite mappers. When results are wrong, isolating each step reveals exactly which mapper produces the unexpected name.

## 12. Key Takeaways

- A mapper transforms source path names into destination path names; tasks like `copy` or `move` carry out the file operation.
- `globmapper` suits simple renaming rules using `from` and `to` patterns.
- `regexpmapper` uses regular expressions and capture groups for flexible destination naming.
- `flattenmapper` drops directory parts and keeps only the basename; watch out for duplicate source filenames.
- `chainedmapper` applies mappers sequentially, feeding the previous step's output into the next step.
- `compositemapper` applies child mappers independently to the same source and combines the results.
- For the `copy` task, `enablemultiplemappings="true"` enables using multiple destination names returned by a mapper.
- FileSet filters sources; mapper renames; task performs copy or move.
- Always check destination names and collisions before applying a mapper across the entire directory tree.

When you need to rename files during a build, choose a mapper matching the transformation's structure: glob for simple patterns, regex for complex rules, flatten to drop directories, chained for sequential steps, and composite when one source must generate multiple independent results.