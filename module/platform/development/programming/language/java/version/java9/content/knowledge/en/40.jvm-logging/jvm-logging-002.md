# Tags, Tag Sets, and Verbosity Levels

Unified JVM Logging attaches a **tag set** to every internal JVM log message describing the component or activity that emitted the message. When configuring with `-Xlog`, you select the tag sets to observe and limit verbosity using a **log level**. These two parts determine which messages are emitted; output and decorators are separate configuration parts.

The most important point when reading a tag selection is distinguishing three operators: `+` requires a tag combination, `,` separates independent selections, and the `*` wildcard allows matching tag sets that have additional tags beyond those specified. Without a wildcard, the JVM matches only the exact tag set stated. Log levels act as cumulative thresholds: selecting `info` receives `error`, `warning`, and `info`; selecting `debug` additionally receives `debug`; selecting `trace` receives even the most detailed messages.

## Objectives

- Understand tags and tag sets in Unified JVM Logging.
- Distinguish single tags from multi-tag combinations.
- Correctly interpret `+`, `,`, `*`, and `all`.
- Understand exact matching when no wildcard is present.
- Choose log levels based on cumulative verbosity thresholds.
- Combine multiple selections with separate levels.
- Use `off` to disable a specific log group.
- Choose appropriate tags for GC, class loading, safepoints, and other JVM activities.
- Verify available tags and levels on the actual runtime.
- Avoid enabling overly broad or overly verbose logs in production.

## 1. Tags and Tag Sets

The JVM emits log messages at internal logging sites. Each message is tagged with one or more tags. A tag is a label classifying an activity, such as `gc` for garbage collection or `class` for class-related activity.

A message can carry a single tag or a tag set consisting of multiple tags. Examples:

| Example tag set | Activity group |
| --- | --- |
| `gc` | Garbage collection events tagged `gc` |
| `safepoint` | Safepoint activity |
| `class+load` | Class loading activity |
| `class+init` | Class initialization |
| `gc+heap` | Heap-related GC information |
| `gc+ref` | Reference processing during GC |

In the output, tag sets are typically displayed in the decorators section, such as `[info][class,load]`. Configuration syntax uses `+` to write the corresponding combination: `class+load`.

Tags do not form a fixed hierarchical tree. Do not assume that the `class` tag automatically includes all messages carrying `class` alongside other tags. Whether a selection matches depends on the exact/wildcard rules in the following section.

## 2. Structure of a Tag Selection

The `what` portion of `-Xlog` uses the general form:

~~~text
tag1[+tag2...][*][=level]
~~~

Meaning:

- `tag1`: required tag in the selection.
- `+tag2...`: requires one or more additional tags to form a tag set.
- `*`: wildcard, allowing the tag set to contain other tags beyond those specified.
- `=level`: log level threshold for that selection; if omitted, defaults to `info`.

Examples:

~~~text
-Xlog:gc=info
-Xlog:gc+heap=debug
-Xlog:class+load*=info
~~~

The first selection targets the exact tag set `gc` at threshold `info`. The second requires both `gc` and `heap` at threshold `debug`. The third requires the tag set to contain `class` and `load`, while allowing other tags because of `*`.

## 3. Exact Matching Without a Wildcard

This is the rule most easily misunderstood: **if `*` is not specified, only messages with the exact specified tag set match**.

Example:

~~~text
-Xlog:gc=info
~~~

This selection matches messages whose tag set is strictly `gc`. Messages with tag set `gc+heap` or `gc+ref` do not automatically match simply because they contain the `gc` tag.

Similarly:

~~~text
-Xlog:class+load=info
~~~

This selection matches strictly the `class+load` tag set. If a message has tag set `class+load+unload`, it does not match this exact selection because the tag set contains an extra tag.

Exact matching keeps configurations narrow and predictable. When you only want a specific group of messages, start with a selection without a wildcard.

## 4. Wildcard (*) and Extended Tag Set Matching

The wildcard allows matching any tag set containing the stated tags, even when the message carries additional tags.

~~~text
-Xlog:gc*=info
~~~

This selection matches tag sets `gc`, `gc+heap`, `gc+ref`, and other combinations containing `gc` if emitted by the runtime.

Examples:

~~~text
-Xlog:class+load*=info
-Xlog:gc+heap*=debug
~~~

The first selection matches tag sets containing both `class` and `load`, even with extra tags. The second requires both `gc` and `heap`, allows additional tags, and captures up to level `debug`.

A wildcard does not mean enabling every tag in the JVM. `gc*` is still restricted to tag sets containing `gc`; to select all tag sets, use `all`.

### 4.1. Comparing exact and wildcard matching

| Selection | Matched tag sets |
| --- | --- |
| `gc=info` | Only `{gc}` |
| `gc*=info` | All tag sets containing `gc` |
| `gc+heap=debug` | Only `{gc, heap}` |
| `gc+heap*=debug` | All tag sets containing both `gc` and `heap`, optionally with other tags |
| `class+load=info` | Only `{class, load}` |
| `class+load*=info` | All tag sets containing both `class` and `load` |

Choose a wildcard when you want to observe an entire group of related tag sets. Wildcards usually produce more logs than exact selections, so evaluate log volume before enabling them in production.

## 5. Plus Sign (+): Requiring Combined Tags

The `+` sign indicates that the tags must appear together in the message's tag set.

~~~text
-Xlog:gc+ref=debug
~~~

This selection requires messages to have both `gc` and `ref`. It does not mean selecting messages with `gc` or messages with `ref`.

Other examples:

~~~text
-Xlog:class+load=info
-Xlog:class+init=info
-Xlog:gc+heap=debug
-Xlog:gc+safepoint=info
~~~

A tag combination can include more than two tags. Each added tag makes the selection more specific when there is no wildcard.

Do not use `+` instead of a comma when you want to select multiple independent groups. `gc+ref` requires both tags; `gc,ref` creates two separate selections.

## 6. Comma (,): Multiple Independent Selections

A comma separates multiple tag selections. A message is evaluated against each selection; selections are not merged into a new tag set.

~~~text
-Xlog:gc=info,safepoint=info
~~~

This configuration selects:

- Messages with the exact tag set `gc` at level `info` or more severe according to the chosen threshold.
- Messages with the exact tag set `safepoint` at the same threshold.

A message with tag set `{gc, safepoint}` does not match the two separate exact selections above. If you want to select the exact tag set containing both tags, use:

~~~text
-Xlog:gc+safepoint=info
~~~

If you want to select both tag sets containing `gc` and tag sets containing `safepoint`, including when additional tags are present, use:

~~~text
-Xlog:gc*=info,safepoint*=info
~~~

### 6.1. Each selection can have its own level

~~~text
-Xlog:gc=debug,safepoint=info,class+load=warning
~~~

Here each group has its own threshold:

- `gc=debug`: GC messages up to `debug`.
- `safepoint=info`: safepoint messages up to `info`.
- `class+load=warning`: class-load messages only at `warning` and `error`.

Place the level immediately after its corresponding selection to avoid misunderstanding which selection the level applies to.

## 7. The all Tag and Full Selection

`all` is a special keyword used to match every tag combination:

~~~text
-Xlog:all=info
~~~

This selection enables every tag set at threshold `info` and more severe levels. It is useful for broad exploration in test environments, but can generate massive log volume.

This does not mean `all` is an ordinary tag that can be combined like `gc+all`. Use `all` strictly in its special role in tag selection.

To disable all existing logging configurations, you can use `-Xlog:disable`; this is a global configuration control option, not a tag set. Afterward, you can add the specific selections you need. Use it only when intentionally replacing the entire configuration, as it also turns off default configurations.

## 8. Log Levels and Verbosity Thresholds

Unified Logging has the following levels:

| Level | Meaning |
| --- | --- |
| `off` | Do not log messages for this selection |
| `error` | Errors |
| `warning` | Warnings |
| `info` | Operational information |
| `debug` | Diagnostic details |
| `trace` | Deepest level of detail |

Increasing order of verbosity:

~~~text
off < error < warning < info < debug < trace
~~~

In configuration, the selected level acts as a maximum verbosity threshold. The JVM logs messages at that level and all more severe levels.

| Selection | Messages received |
| --- | --- |
| `gc=error` | `error` |
| `gc=warning` | `error`, `warning` |
| `gc=info` | `error`, `warning`, `info` |
| `gc=debug` | `error`, `warning`, `info`, `debug` |
| `gc=trace` | All levels, including `trace` |
| `gc=off` | No messages from this selection |

Example:

~~~text
-Xlog:gc=warning
~~~

This configuration is suitable when only GC-related warnings and errors are needed. Setting `gc=debug` logs much more detailed information; log volume can grow substantially.

### 8.1. Default level

If `=level` is omitted, the default level is `info`:

~~~text
-Xlog:gc
~~~

Equivalent to:

~~~text
-Xlog:gc=info
~~~

Do not assume every logging framework shares the same defaults as Unified Logging. Levels like `FINE`, `DEBUG`, and `INFO` in application frameworks belong to different scales; here we are speaking specifically about JVM Unified Logging levels.

### 8.2. Disabling a selection with off

You can disable a group within a multi-selection configuration:

~~~text
-Xlog:gc*=info,safepoint*=off
~~~

In this example, tag sets containing `gc` are selected at level `info`; tag sets containing `safepoint` are set to `off`. `off` is useful for excluding a group from a broader configuration. Read the entire selection carefully to avoid enabling one group and accidentally disabling an overlapping group.

## 9. Common Tags in JVM Diagnostics

The exact tag list depends on the JVM version, build, and implementation. Common tags on HotSpot include:

| Tag | Information group |
| --- | --- |
| `gc` | Garbage collection |
| `heap` | Heap and heap-related information |
| `ref` | Reference processing |
| `safepoint` | Safepoints and coordinated stop points |
| `class` | Class-related activity |
| `load` | Loading a class or component |
| `init` | Initializing a class or component |
| `jit` | Just-In-Time compilation |
| `os` | Operating system interactions |
| `container` | Container detection/observation on supported runtimes |
| `metaspace` | Metaspace management |
| `exceptions` | JVM-level exception information |

Selection examples:

~~~text
-Xlog:gc=info
-Xlog:gc+heap=debug
-Xlog:gc+ref=debug
-Xlog:safepoint=info
-Xlog:class+load=info
-Xlog:class+init=info
-Xlog:jit=debug
~~~

These are example tag selections, not a guarantee that every tag or combination emits messages on every version. If a selection produces no messages under the current workload, that does not prove the tag does not exist; relevant events may simply not have occurred.

## 10. Choosing Tags and Levels by Diagnostic Question

Do not start by enabling all logs. Identify the question to answer and pick a narrow selection:

| Question | Starting selection |
| --- | --- |
| Which GC cycles is the JVM running? | `gc=info` |
| Need more heap details during GC? | `gc+heap=debug` |
| Want to see reference processing in GC? | `gc+ref=debug` |
| Need to investigate safepoints? | `safepoint=info` |
| Need to see loaded classes? | `class+load=info` |
| Need to see class initialization? | `class+init=info` |
| Need additional related sub-tags for a group? | Use a wildcard like `gc*=info` after scoping |

Practical workflow:

1. Enable the lowest level sufficient to observe the issue.
2. Run the workload that reproduces the problem.
3. Inspect the tag sets appearing in the output.
4. If detail is lacking, raise the level or widen with a controlled wildcard.
5. Once enough data is gathered, lower the level or disable the diagnostic selection.

## 11. Checking Tags and Levels on the Runtime

Tags and tag sets should not be treated as an immutable list across all JDKs. Check directly:

~~~text
java -Xlog:help
~~~

This command displays:

- Tag selection syntax.
- Supported levels.
- Decorators.
- Available tags on that runtime.
- Described tag sets and configuration examples.

In deployment environments, run `java -Xlog:help` using the exact Java binary the application uses. Do not infer tag availability from a developer machine if production runs a different build or vendor.

To check the version:

~~~text
java -version
~~~

`-Xlog` is HotSpot's Unified Logging mechanism introduced in JDK 9. When using a different JVM implementation, check its corresponding options and documentation.

## 12. Runnable Java 9 Example

The small program below loads a nested class and prints an application line. JVM class-loading logs are configured with `-Xlog`; JVM logs and application output can appear together in stdout, distinguished by tags/decorators.

**File:** `TagLevelDemo.java`

~~~java
public class TagLevelDemo {
    static final class LoadedType {
    }

    public static void main(String[] args) {
        new LoadedType();
        System.out.println("application started");
    }
}
~~~

Compile against the Java 9 API:

~~~text
javac --release 9 TagLevelDemo.java
~~~

Run with an exact selection for the `class+load` tag set:

~~~text
java -Xlog:class+load=info:stdout:uptime,level,tags TagLevelDemo
~~~

Example lines you might see:

~~~text
[0.031s][info][class,load] TagLevelDemo$LoadedType source: file:/.../
application started
~~~

Timestamps, paths, and other class lines depend on the run. The `application started` line is output printed by the program; the line with `[class,load]` is a JVM log.

Try a wildcard:

~~~text
java -Xlog:class+load*=info:stdout:uptime,level,tags TagLevelDemo
~~~

The wildcard matches tag sets containing both `class` and `load`, even with additional tags. On a specific workload, output may look similar to the exact selection if no extra messages occur; wildcard semantics remain broader.

Try lowering the threshold:

~~~text
java -Xlog:class+load=warning:stdout:uptime,level,tags TagLevelDemo
~~~

At threshold `warning`, `info` messages such as ordinary class loading are not logged. The `application started` line still appears because it comes from the application's `System.out.println()`, unaffected by JVM logging levels.

## 13. Distinguishing Tag Selection from Output and Decorators

Tags and levels answer **which messages are selected**. Output and decorators answer two different questions:

| Configuration part | Question | Example |
| --- | --- | --- |
| Tag selection | Which group does the message belong to? | `gc+heap` |
| Level | How much detail is needed? | `=debug` |
| Output | Where should messages be written? | `stdout`, `stderr`, `file=gc.log` |
| Decorators | Which metadata should be displayed? | `uptime,level,tags` |

Complete example:

~~~text
-Xlog:gc+heap=debug:file=logs/heap.log:uptime,pid,level,tags
~~~

Here `gc+heap=debug` is the tag/level selection; `file=logs/heap.log` is the output; the final section specifies decorators. Changing the output does not change which messages are selected, and adding decorators does not broaden the selection.

## 14. Common Pitfalls

| Pitfall | Why it is wrong | Solution |
| --- | --- | --- |
| Thinking `gc` automatically includes `gc+heap` | Without a wildcard, exact tag set matching applies | Use `gc*` if you want tag sets with additional tags |
| Using `gc+ref` to select `gc` or `ref` | `+` requires both tags | Use `gc,ref` for two independent selections |
| Using `gc,heap` to select tag set `gc+heap` | A comma creates two separate selections | Use `gc+heap` |
| Thinking `gc+heap*` and `gc+heap` are identical | The wildcard expands matching to tag sets with extra tags | Omit `*` if only the exact set is needed |
| Thinking `gc=info` logs strictly level info | Level is a cumulative threshold | `info` also receives `warning` and `error` |
| Enabling `trace` in production without bounds | Logs can grow huge and increase I/O | Choose narrow tags and enable higher levels temporarily |
| Omitting level and assuming default is debug | The selection default is info | Explicitly write `=debug` when more detail is needed |
| Using a tag unavailable on the runtime | Tag sets vary by JDK/build | Check `java -Xlog:help` on the target machine |
| Using overly broad wildcards | Can collect many unnecessary messages | Prefer exact selections and widen gradually |
| Confusing JVM tags with application loggers | `-Xlog` controls internal JVM logs | Use a logging framework for business logs |
| Confusing output with selection | Choosing stdout does not alter tag matching | Inspect each part of `-Xlog` syntax separately |

## 15. Best Practices

1. Define the diagnostic question before selecting tags.
2. Use exact matching when only one specific tag set is needed.
3. Use `*` when all tag sets containing the specified tags are needed.
4. Use `+` to require multiple tags to appear together.
5. Use commas to create multiple independent selections; set individual levels as needed.
6. Remember that level is a cumulative threshold: more verbose levels include all less verbose messages.
7. Start with `info` or `warning`; raise to `debug`/`trace` only with justification.
8. Use `off` to exclude unneeded selections from a configuration.
9. Use `all` only when every tag combination is truly needed.
10. Verify tag sets and levels with `java -Xlog:help` on the target runtime.
11. Monitor log volume and I/O under real workloads.
12. Disable or narrow diagnostic configurations once the investigation is complete.

## 16. Self-Check

- What is a tag? A label classifying internal JVM log messages.
- What is a tag set? The set of tags attached to a message.
- What does `gc+heap` mean? Messages must carry both tags.
- What does `gc,heap` mean? Two independent selections for tag sets `gc` and `heap`.
- How does matching work without a wildcard? Only the exact specified tag set matches.
- What does `gc*` mean? Matches tag sets containing `gc`, even with additional tags.
- How does `gc+heap*` differ from `gc+heap`? The wildcard version accepts tag sets with extra tags.
- What does `all=info` do? Selects all tag combinations at threshold info and more severe levels.
- What are the levels? `off`, `error`, `warning`, `info`, `debug`, `trace`.
- Does `info` receive warning and error? Yes.
- Does `warning` receive info? No.
- What is the default if level is omitted? `info`.
- What does `off` mean? Do not log messages for that selection.
- How do you check available tags? Run `java -Xlog:help` on the exact runtime.
- Does tag selection control business loggers? No; it controls internal JVM logging.

Key takeaway: **`+` combines tags, `,` creates independent selections, `*` widens matching, and level sets a cumulative verbosity threshold.** Start with exact selections and minimal sufficient levels, expanding only as the diagnostic question requires.