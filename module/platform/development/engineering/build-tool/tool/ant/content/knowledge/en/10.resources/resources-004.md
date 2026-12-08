# Restricting Resources with `restrict` and Resource Selectors

In Apache Ant, many tasks operate on a collection of *resources*: files in directories, entries inside ZIP files, classpath elements, or resources assembled from multiple sources. A `ResourceCollection` describes the set of resources a task can process. When you want to pass only a subset of that collection into a build step, you can use `restrict` combined with `ResourceSelector`s.

`restrict` is a type of `ResourceCollection` that filters an input resource collection. Nested selectors decide which resources are kept. This organization separates the resource source from the selection criteria, allowing a single filtering rule to apply across different source types and different tasks.

## 1. ResourceCollection and ResourceSelector

Two concepts to distinguish:

| Component | Role |
|---|---|
| `ResourceCollection` | Supplies a set of resources for a task to process |
| `ResourceSelector` | Evaluates each resource and determines whether it is selected |
| `restrict` | Combines an input `ResourceCollection` with selectors to produce a subset |

A `FileSet` is a `ResourceCollection`: it provides selected files under a root directory. `Path` can also supply resources, typically classpath entries. Types such as `zipfileset`, `union`, `difference`, or `intersect` can also participate in building resource sets.

A `ResourceSelector` does not locate files on its own. It receives a resource from the collection and decides whether to keep it. For example, a name selector can keep only resources whose names match `**/*.xml`; a type selector can keep only file resources; a size selector can keep only resources exceeding a given threshold.

`restrict` connects both sides: the collection provides the candidates, and the selectors filter them. It is a resource data type, not a standalone executable task. Therefore, `restrict` is usually placed inside a task that accepts a ResourceCollection, such as `copy` or `zip`, or inside another ResourceCollection configuration.

## 2. Basic Syntax of `restrict`

A `restrict` requires one ResourceCollection as its source and can contain one or more selectors:

```xml
<restrict>
    <fileset dir="src" />
    <name name="**/*.java" />
</restrict>
```

This example takes the resources supplied by `FileSet` under the `src` directory and keeps only those whose names match `**/*.java`.

You can place `restrict` inside the `copy` task:

```xml
<copy todir="build/java-sources">
    <restrict>
        <fileset dir="src" />
        <name name="**/*.java" />
    </restrict>
</copy>
```

The `copy` task receives the output of `restrict` as the source set to copy. Files not matching the pattern are excluded from the copy operation's source set.

The key point to remember is that the `fileset` element determines where Ant gets resources, while the `name` element determines which resources are kept. If you change the source directory while keeping the same selector, the filtering rule can be reused with the new source.

## 3. How Multiple Selectors Are Combined

When multiple selectors are placed directly inside `restrict`, a resource must satisfy all selectors to be kept. This is a logical AND combination.

```xml
<restrict>
    <fileset dir="artifacts" />
    <type type="file" />
    <name name="**/*.jar" />
    <size value="1024" when="more" />
</restrict>
```

The resulting set includes resources that simultaneously satisfy all conditions:

- The resource is a file.
- The resource name matches `**/*.jar`.
- The size is greater than 1024 bytes.

If a resource is a JAR but is less than or equal to 1024 bytes, it is excluded. If a resource is larger than 1024 bytes but its name does not end with `.jar`, it is also excluded.

To express OR or negation conditions, use logical selectors such as `or`, `and`, and `not`:

```xml
<restrict>
    <fileset dir="docs" />
    <or>
        <name name="**/*.html" />
        <name name="**/*.md" />
    </or>
    <not>
        <name name="**/draft/**" />
    </not>
</restrict>
```

In this example, a resource must be HTML or Markdown, and must not reside under a `draft` directory. The expression can be read as:

```text
(name matches **/*.html OR name matches **/*.md)
AND
NOT (name matches **/draft/**)
```

Logical selectors keep configuration readable when conditions have multiple branches. Instead of trying to craft an overly complex name pattern, you can separate each criterion into its own selector and group them with `and`, `or`, or `not`.

## 4. Common ResourceSelectors

Ant provides selectors to inspect resource names, types, sizes, or contents. Some common selectors:

| Selector | Purpose | Configuration Example |
|---|---|---|
| `name` | Selects by resource name or path pattern | `<name name="**/*.xml" />` |
| `type` | Selects by resource type, such as file or directory | `<type type="file" />` |
| `size` | Selects by resource size | `<size value="1024" when="more" />` |
| `contains` | Selects resources whose content contains a specified string | `<contains text="production" />` |
| `date` | Selects by resource modification timestamp | `<date datetime="2025-01-01 00:00" when="after" />` |

Selectors have their own attributes to describe conditions. Consult the documentation for the selector you are using to choose the correct attributes, units, and comparison modes. For example, `size` can use `value` and `when` to define a threshold; `date` uses a timestamp and comparison direction.

Not every selector can inspect every type of resource. A name selector requires named resources; a size selector requires resources that report size; a content-reading selector requires resources that can be opened for reading. When applying `restrict` to a special ResourceCollection, verify that the selector is compatible with the resource types produced by the collection.

## 5. Filtering Resources by Name and Type

The `name` selector is useful when selecting by file extension or directory structure. For example, selecting only XML configuration files:

```xml
<restrict>
    <fileset dir="config" />
    <type type="file" />
    <name name="**/*.xml" />
</restrict>
```

Here, `FileSet` supplies resources under `config`, `type` excludes non-file resources, and `name` restricts the result to XML paths.

You can combine multiple name patterns using `or`:

```xml
<restrict>
    <fileset dir="config" />
    <type type="file" />
    <or>
        <name name="**/*.yml" />
        <name name="**/*.yaml" />
        <name name="**/*.properties" />
    </or>
</restrict>
```

The name selector operates on the resource name supplied by the collection. For a `FileSet`, the name is typically the path relative to the `FileSet`'s root directory. Thus, if `dir="config"`, the pattern `**/*.yml` is matched against names such as `application.yml` or `env/production.yml`.

## 6. Filtering by Size and Content

The `size` selector helps limit resources by size. For example, keeping only files larger than 1 KiB (1024 bytes):

```xml
<restrict>
    <fileset dir="logs" />
    <type type="file" />
    <size value="1024" when="more" />
</restrict>
```

The `when` attribute determines the comparison relationship against the threshold, typically `more`, `less`, or `equal`. The `value` in the example is measured in bytes since no other unit is specified. Choose an appropriate threshold for your filtering goal and check the corresponding Ant documentation if you need other size units.

The `contains` selector can be used when filtering by text content:

```xml
<restrict>
    <fileset dir="config" />
    <name name="**/*.properties" />
    <contains text="feature.enabled" casesensitive="false" />
</restrict>
```

This example keeps properties files containing the string `feature.enabled`, case-insensitively. Because a content selector must read resources, using it can incur higher I/O cost than filtering based solely on names or metadata.

For large resource sets, apply cheap criteria that eliminate many resources before reading content. For example, filter by extension with `name` first, and only then check `contains` on the remaining files.

## 7. Sharing a `restrict` Using `id` and `refid`

If multiple tasks need the same filtered set of resources, you can define `restrict` once with an `id`, then reference it with `refid`:

```xml
<project name="shared-resource-filter" default="copy-config">

    <restrict id="public.config">
        <fileset dir="config" />
        <name name="**/*.properties" />
        <not>
            <name name="**/local/**" />
        </not>
    </restrict>

    <target name="copy-config">
        <copy todir="build/config">
            <restrict refid="public.config" />
        </copy>

        <zip destfile="build/public-config.zip">
            <restrict refid="public.config" />
        </zip>
    </target>

</project>
```

In this configuration:

- `public.config` is the identifier of the filtered ResourceCollection.
- The input collection comes from the `config` directory.
- Only resources whose names match `**/*.properties` are kept.
- Resources under the `local` directory are excluded.
- Both `copy` and `zip` reuse the same rule.

If the rule changes—for example, needing to also exclude `**/secret/**`—you only need to update the `public.config` definition. Tasks referencing this collection receive the same change.

`id` and `refid` allow sharing a configuration, though they do not freeze the resources into the exact same physical set at every point in time. A ResourceCollection may be evaluated when a task uses it; the actual result depends on the resource source and when the build runs.

## 8. Combining `restrict` with Other ResourceCollections

The strength of `restrict` is that it filters any ResourceCollection, not just `FileSet`. For example, you can merge multiple sources first and then filter the resulting set with a shared selector.

```xml
<restrict>
    <union>
        <fileset dir="module-a/resources" />
        <fileset dir="module-b/resources" />
    </union>
    <name name="**/*.properties" />
</restrict>
```

`union` creates one ResourceCollection from its child sources; `restrict` keeps resources whose names match `**/*.properties`. This organization is useful when multiple modules provide the same kind of resources and downstream tasks need to process them with a single rule.

Other collections may represent archive contents or classpath entries. When using them with `restrict`, pay attention to the names provided by the collection and whether the selector can read the resource's metadata or content. Do not assume every selector behaves identically on filesystem files, archive entries, and classpath elements.

## 9. How Does `restrict` Differ from `FileSet` `include`/`exclude`?

`FileSet` already supports `include` and `exclude`. For a typical source directory, direct configuration is usually concise:

```xml
<fileset dir="src">
    <include name="**/*.java" />
    <exclude name="**/generated/**" />
</fileset>
```

`restrict` is useful when you want to represent a filter as a standalone ResourceCollection, use ResourceSelectors, or filter a collection that is not a `FileSet`.

| Need | Appropriate Approach |
|---|---|
| Selecting files in a directory using simple path patterns | `FileSet` with `include` and `exclude` |
| Filtering a ResourceCollection using multiple selector criteria | `restrict` |
| Sharing a filtered set of resources across multiple tasks | Define `restrict` with `id`, reference with `refid` |
| Merging resources from multiple sources then filtering | A collection such as `union` combined with `restrict` |
| Selecting by resource content or metadata | `restrict` with the corresponding selector, if the selector supports that resource type |

There is no need to wrap every `FileSet` inside `restrict`. Choose the simplest structure that meets your needs; use `restrict` when the benefit of separating and reusing the filter is clear.

## 10. Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| Empty result even though the source has resources | Selector is too strict or resource names differ from expected patterns | Check relative names provided by the ResourceCollection and relax conditions appropriately |
| Resource matches one selector but is still excluded | Multiple direct selectors inside `restrict` are combined with AND | Check each selector; use `or` if conditions are alternatives |
| Content selector slows down the build | Ant has to read many resources to inspect content | Filter first by name, type, or metadata before checking content |
| `refid` is not found | `id` is undeclared, misspelled, or reference is not in the right project scope | Check the identifier and declaration location of the ResourceCollection |
| Selector fails to work on a special collection | Resource type does not provide the information the selector needs | Choose a compatible selector or switch to a collection providing suitable resources |
| Name pattern does not match the expected path | Pattern is matched against the resource name, which may differ from the machine's absolute path | Check relative names from the collection and write patterns matching that structure |
| Using `restrict` for a simple FileSet makes config harder to read | The filter does not need to be separated into its own ResourceCollection | Use `include`/`exclude` directly in `FileSet` if only filtering by path patterns |

When results are incorrect, verify the source ResourceCollection first, then check actual resource names and metadata, and finally inspect each selector. With multiple selectors, checking AND/OR and negation conditions usually reveals why a resource was excluded.

## 11. Workflow for Building a Resource Filter

When you need to restrict resources in a buildfile, you can proceed in the following order:

1. Identify which resources the final task needs to receive and where they originate.
2. Choose an appropriate ResourceCollection, such as `fileset`, `zipfileset`, `path`, or a composite collection.
3. Choose selectors based on actual criteria: name, type, size, date, or content.
4. Place selectors directly if all must be true; use `and`, `or`, and `not` to express logic clearly.
5. If multiple tasks need the same filtered set, define `restrict` with an `id` and reference it with `refid`.
6. Check selector compatibility with resource types and consider performance costs when selectors must read content.
7. Run the target on representative data and inspect the output list or artifacts to confirm the selected resource set.

`restrict` lets you separate resource sources from resource selection logic. ResourceCollection supplies the candidates, ResourceSelector describes the retention conditions, and `restrict` produces the subset for subsequent tasks to use. When a filter needs to be shared, `id` and `refid` help build steps share one definition and keep resource selection rules consistent.
