# Reading jcmd VM.metaspace and VM.classloader_stats on the Target JVM

When investigating growing Metaspace, you need to know how memory is being used at the whole-JVM level and which class loaders hold metadata. HotSpot provides two appropriate diagnostic commands: `jcmd <pid> VM.metaspace` reports Metaspace state, while `jcmd <pid> VM.classloader_stats` summarizes class loaders, class counts, and allocated chunks/blocks.

These two commands complement each other. `VM.metaspace` provides the overall picture, chunk types, and per-loader usage; `VM.classloader_stats` cross-checks each ClassLoaderData, class count, and chunk/block sizes. Taking multiple snapshots under the same load conditions reveals abnormal growth trends after each deploy or plugin reload.

This lesson focuses on running commands against the exact target JVM, reading key fields, comparing results over time, and understanding metric limitations. These are current HotSpot diagnostic commands on modern JDKs; exact syntax may vary by vendor and runtime version.

## 1. Two Commands Answering Two Different Questions

| Command | Primary Question | Useful Information |
|---|---|---|
| `jcmd <pid> VM.metaspace` | What state is the JVM's Metaspace in? | Reserved, committed, used, per-loader stats, chunk type, space type, and virtual space |
| `jcmd <pid> VM.classloader_stats` | Which class loaders hold class metadata and how much is allocated? | ClassLoader, parent, CLD, class count, ChunkSz, BlockSz, and loader type |

`VM.metaspace` is suitable for starting an investigation because it shows the overall picture. `VM.classloader_stats` is helpful when you need to identify which loader has a rising class count or chunk volume over time.

Both commands are HotSpot diagnostic commands. Do not assume every JVM vendor or runtime provides the exact same command set. Query the target JVM itself with `jcmd <pid> help` before relying on a specific option.

## 2. Requirements to Attach to the Target JVM

`jcmd` sends diagnostic requests to a running Java process. The tool must run on the same machine as the target JVM and typically requires the same effective user and group used to launch the JVM.

Before running, check:

- Access permissions to the target process and the temporary directory used by the attach mechanism.
- A JDK containing the `jcmd` tool; prefer the tool from the same JDK distribution/version as the target JVM.
- The target JVM is HotSpot and has not disabled the attach mechanism.
- The exact PID within the JVM's process namespace.
- Security policies and container configuration permit attaching.

Some applications intentionally launch with `-XX:+DisableAttachMechanism`. In that case, attach tools like `jcmd` may not connect. Do not alter production configuration solely to run a diagnostic command without evaluating impact and restart procedures.

### JVMs Running in Containers

`jcmd -l` does not list JVMs running in a separate Docker process. If the JVM runs inside a container, find the PID in the appropriate namespace, typically by running `ps` and `jcmd` inside the container or using a host PID verified to match the exact process.

Host PIDs and in-container PIDs can differ. Do not pick a PID based merely on application name or an outdated list.

## 3. Identifying the Exact PID and JVM Version

List JVMs visible to `jcmd`:

~~~text
jcmd -l
~~~

Output typically includes the PID, main class name, and part of the command line. Once the PID is identified, check the process version:

~~~text
jcmd <pid> VM.version
~~~

Ask the target JVM which diagnostic commands it supports:

~~~text
jcmd <pid> help
~~~

Query the syntax of each command:

~~~text
jcmd <pid> help VM.metaspace
jcmd <pid> help VM.classloader_stats
~~~

This is an essential step because `jcmd` lists the commands the target JVM actually supports. Do not copy an option from another JDK's documentation if `help` on the running JVM lacks that option.

Do not use PID `0` in routine investigations. PID `0` sends commands to all JVMs accessible to the tool, creating a broader scope of impact than intended.

## 4. Taking an Overview Metaspace Snapshot

Basic command:

~~~text
jcmd <pid> VM.metaspace
~~~

This prints Metaspace statistics for the process. On modern JDKs, you can use `scale` to select units:

~~~text
jcmd <pid> VM.metaspace scale=MB
~~~

To retrieve a basic summary:

~~~text
jcmd <pid> VM.metaspace basic=true scale=MB
~~~

`basic=true` requests a basic summary without requiring a safepoint. This is suitable for an initial snapshot or when you want to limit the impact of diagnostics. JDK 26 documentation classifies `VM.metaspace` as medium impact depending on loaded class count; the basic form reduces the work required, yet should still be run intentionally.

Current scale values documented for JDK 26 include `1`, `KB`, `MB`, `GB`, and `dynamic`. If unspecified, the JVM picks dynamic scaling.

## 5. Reading Core VM.metaspace Metrics

Exact field names and layout can vary by HotSpot version, but the concepts to distinguish include:

| Metric | Meaning | How to Read |
|---|---|---|
| Reserved | Virtual address region the JVM has reserved for Metaspace | Does not mean the entire region occupies physical RAM |
| Committed | Portion of the region committed for JVM use | Amount of backing memory the JVM has requested for Metaspace |
| Used | Portion of metadata/blocks currently in use | Reflects current metadata demand better than reserved |
| Free or waste | Unused space within committed regions or waste per output classification | Read according to the specific JVM version's labels |
| Class space | Portion related to compressed class space when enabled | Do not add or compare against total Metaspace while ignoring how the JVM categorizes it |

Do not treat `reserved` as RAM occupied by the application. The JVM can reserve a large address region while committing only part of it. Likewise, `committed` can exceed `used` because chunks with free room are held for subsequent allocations.

When `used` drops after class unloading while `committed` does not drop immediately, that alone is insufficient to prove a memory leak. The JVM may retain chunks for reuse, and uncommitting depends on region state and allocator policy.

## 6. Viewing Metaspace by Class Loader

To inspect usage breakdown by loader:

~~~text
jcmd <pid> VM.metaspace show-loaders=true scale=MB
~~~

This is helpful when total `used` increases and you need to identify which group of loaders contributes most metadata. Output may include loader details, class count, and related usage metrics depending on JDK version.

You can request a breakdown by chunk type:

~~~text
jcmd <pid> VM.metaspace by-chunktype=true scale=MB
~~~

Or a breakdown by space/loader type:

~~~text
jcmd <pid> VM.metaspace by-spacetype=true scale=MB
~~~

Combine options if multiple dimensions are needed in the same snapshot:

~~~text
jcmd <pid> VM.metaspace show-loaders=true by-chunktype=true by-spacetype=true scale=MB
~~~

To inspect virtual address regions and the free chunk list more deeply:

~~~text
jcmd <pid> VM.metaspace vslist=true scale=MB
jcmd <pid> VM.metaspace chunkfreelist=true scale=MB
~~~

`vslist` and `chunkfreelist` are appropriate once you have a hypothesis about virtual space regions or the chunk manager. There is no need to enable all options on the first check.

### When to Use show-classes?

You can list classes per loader:

~~~text
jcmd <pid> VM.metaspace show-loaders=true show-classes=true scale=MB
~~~

Output can be very large if the application loads many classes. JDK 26 documentation rates `VM.metaspace` at medium impact depending on loaded class count; enable `show-classes` only when isolating a specific issue, save output carefully, and avoid running it repeatedly during peak traffic hours.

## 7. Reading Per-Loader Statistics with VM.classloader_stats

Command:

~~~text
jcmd <pid> VM.classloader_stats
~~~

This command prints statistics on class loaders in the JVM. In HotSpot, output typically has these columns:

| Column | Meaning |
|---|---|
| ClassLoader | Address of the ClassLoader object; bootstrap loader may have no corresponding Java object |
| Parent | Address of the parent class loader |
| CLD* | Address of HotSpot's internal ClassLoaderData structure |
| Classes | Number of classes recorded for the entry |
| ChunkSz | Total size of allocated Metaspace chunks |
| BlockSz | Total size of blocks allocated inside chunks |
| Type | Class name of the class loader implementation |

Abbreviated illustrative example:

~~~text
ClassLoader          Parent              CLD*                Classes   ChunkSz   BlockSz  Type
0x...                0x...                0x...                     120     65536     48200  jdk.internal.loader.ClassLoaders$AppClassLoader
0x...                0x...                0x...                      48     32768     19400  com.example.PluginClassLoader
0x...                0x...                0x...                      36     32768     15200  com.example.PluginClassLoader
Total = 3                                                           204    131072     82800
~~~

The addresses and numbers above are examples explaining how to read the table, not standard output for every application. Column names, grouping, and hidden class details may vary by HotSpot version.

`ChunkSz` is the total Metaspace chunk capacity allocated to the entry; `BlockSz` is the total block capacity allocated inside those chunks. Neither value is the heap size of the class loader nor the total bytecode size of the classes.

In HotSpot output, `ChunkSz` and `BlockSz` are typically printed in bytes. `VM.classloader_stats` does not have a `scale` option like `VM.metaspace`, so convert units when comparing with MB/GB numbers in overview snapshots. These are allocated capacity statistics, not an exact measurement of live metadata alone.

Some outputs may display additional lines for hidden classes. Read the summary section of the output itself to understand how the JVM adds these lines to total class counts and capacity.

### ClassLoader and CLD Addresses Are Not Stable Identifiers

Values like `0x...` are internal addresses of the current process. They can change across restarts and should not be stored as persistent IDs in dashboards or business systems.

Do not infer a plugin name solely from an address. The `Type` column shows the loader implementation class; multiple plugins may use the same class loader type. To determine which plugin or deployment a loader belongs to, correlate deployment timestamps, application logs, module names, and tracking info logged by the application when creating the loader.

## 8. Combining Both Commands to Narrow Down Issues

A basic workflow:

1. Run `VM.metaspace basic=true scale=MB` to record total reserved, committed, and used.
2. Run `VM.metaspace show-loaders=true scale=MB` to inspect per-loader distribution.
3. Run `VM.classloader_stats` to cross-check class counts and chunk/block sizes of each loader.
4. Record timestamp, PID, JVM version, and workload state alongside the output.
5. Repeat after a similar workload or deployment cycle.

Example command sequence:

~~~text
jcmd <pid> VM.version
jcmd <pid> VM.metaspace basic=true scale=MB
jcmd <pid> VM.metaspace show-loaders=true scale=MB
jcmd <pid> VM.classloader_stats
~~~

If results show a loader whose class count or `BlockSz` grows rapidly, capture another snapshot after an equivalent workload. Do not draw conclusions from a single row or a startup timestamp.

## 9. Comparing Snapshots Before and After Deploy/Reload

To detect a class loader leak, compare snapshots at equivalent points:

| Point | Action | What to Record |
|---|---|---|
| T0 | After startup and when application stabilizes | Baseline for loaders, classes, used, and committed |
| T1 | After loading a plugin or deploying a module | New loaders/classes created and Metaspace increase |
| T2 | After unloading the plugin or undeploying the application | Which loaders disappear, which class counts drop |
| T3 | After GC/class unloading has had a chance to run and workload settles | Remaining used, committed, and loader stats |
| T4 | After the next deploy/reload cycle | Whether the trend repeats and accumulates |

Do not require committed memory to return to the exact T0 value. Elastic Metaspace may keep freed chunks for reuse. More importantly, check whether old class loaders are still listed, whether allocated class and block counts keep climbing across cycles, and whether `used` tends to stabilize once the workload finishes.

Do not run `GC.run` before every snapshot just to force numbers down. That command requests GC to run and can alter application behavior/timing. Observe under natural GC cycles first; only run forced-GC experiments in controlled test environments.

## 10. Interpreting Common Result Patterns

| Observed Result | Initial Interpretation | Next Step |
|---|---|---|
| Used rises alongside class count | The application may be loading legitimate additional classes | Identify the newly loaded feature, module, or plugin |
| After each redeploy, loader count grows and old loaders remain | Suspected retained references to old loaders | Check threads, ThreadLocals, context class loaders, caches, and registries |
| Classes/BlockSz drop while Committed does not drop correspondingly | Free chunks may be retained for reuse | Capture more snapshots; compare chunk free list and committed |
| Reserved is large while Committed is low | JVM keeps address space without committing all of it | Do not conclude physical RAM is occupied proportionally |
| A loader has large ChunkSz yet few Classes | Loader may hold chunks with substantial unused space | Monitor after the loader finishes; do not treat one snapshot as a leak |
| Total Metaspace grows while loader statistics change little | May need to check class space, hidden classes, or other breakdowns | Use `VM.metaspace` with by-chunktype/by-spacetype and inspect the specific runtime |

These patterns are investigative hints, not automatic conclusion rules. Usage depends on frameworks, class count, class loader types, hidden classes, and how the application generates proxies or dynamic bytecode.

## 11. Distinguishing a Class Loader Leak from Legitimate Growth

A class loader leak usually shows up as old loaders continuing to exist after a module/plugin has been unloaded. Signs to combine:

- Loader count or class count increases across similar deployment cycles.
- Loaders from old deployments still appear in `VM.classloader_stats`.
- Allocated block/chunk counts keep accumulating.
- `used` does not return to a stable range after the workload subsides.
- The application has threads, ThreadLocals, callbacks, caches, or context class loaders holding references to old loaders.

Conversely, Metaspace growth during startup, loading new plugins, or framework warm-up can be normal. If loader count and class count stabilize after initialization, that is not yet a sign of a leak.

These two diagnostic commands only provide statistics; they do not show which reference path keeps a loader alive. If a leak is suspected, the next step requires a heap dump and path-to-GC-root analysis, or instrumenting class loader lifecycles in the application.

## 12. Distinguishing VM.classloader_stats from VM.classloaders

Modern JDKs also have the `VM.classloaders` command, which is a different command:

~~~text
jcmd <pid> VM.classloaders
~~~

`VM.classloader_stats` focuses on class loader statistics. `VM.classloaders` prints the loader hierarchy tree and can accept options such as `show-classes`, `verbose`, and `fold` on supported versions.

When the question is which loader has many classes or allocates many chunks/blocks, start with `VM.classloader_stats`. When you need parent/child relationships or loader hierarchy details, check `help VM.classloaders` on the target JVM and then use that separate command.

Do not confuse `VM.classloaders` with `VM.classloader_stats`, and do not assume both commands share the same options.

## 13. Troubleshooting When jcmd Cannot Attach

| Symptom | Possible Cause | What to Check |
|---|---|---|
| PID not found | JVM is in a container or different namespace | Run `ps` in the exact namespace; verify host/container PID |
| Attach refused | Different user/group or restricted permissions | Run tool with the same effective account that started the JVM |
| No response | JVM is busy, attach mechanism disabled, or process unresponsive | Check process state and startup configuration |
| No `VM.metaspace` command | Non-HotSpot JVM or unsupported version/vendor | Run `jcmd <pid> help` on target |
| Invalid option | Syntax differs between JDKs or typo | Run `jcmd <pid> help VM.metaspace` |
| Output differs from examples | Different VM version, vendor, or configuration | Rely on target's `help` and actual output labels |

`jcmd` is a local attach tool, not a remote diagnostic protocol. When managing JVMs on remote machines, use properly configured monitoring/management solutions rather than assuming `jcmd` can run directly over the network.

## 14. Impact Level and Safe Execution Practices

Oracle JDK 26 documentation describes:

- `VM.classloader_stats`: Impact Low.
- `VM.metaspace`: Impact Medium, depending on loaded class count.
- `VM.metaspace basic=true`: basic summary without requiring a safepoint.

Recommended practices:

1. Start with `VM.metaspace basic=true`.
2. Run `VM.classloader_stats` to get loader statistics.
3. Enable `show-loaders`, `by-chunktype`, `by-spacetype` only when additional analytical dimensions are needed.
4. Enable `show-classes` only for a targeted investigation because output can be large.
5. Save output with timestamps and restrict access since class names, loader types, and internal addresses can reveal application structure.
6. Avoid tight polling loops or collecting excessive output during peak hours.

Do not treat numbers in output as a stable API for application self-tuning. These are HotSpot diagnostic metrics useful for operations and investigation.

## 15. Runbook for Investigating Growing Metaspace

When receiving an alert about growing Metaspace, proceed in order:

1. Verify target JVM, PID, version, and attach account.
2. Capture snapshot `VM.metaspace basic=true scale=MB`.
3. Capture `VM.classloader_stats`.
4. If needed, capture `VM.metaspace show-loaders=true scale=MB`.
5. Correlate growth timestamps with deploys, plugin loads, proxy generation, and framework activity.
6. Wait for workload stabilization and class unloading opportunities; capture the next snapshot.
7. Compare loaders, class counts, ChunkSz, BlockSz, used, and committed.
8. If old loaders persist across cycles, find strong references via heap dump or analysis tools.
9. After identifying the root cause, fix lifecycles or caches; adjust Metaspace limits only if data shows legitimate workloads need more native memory.

This runbook helps collect comparable data and avoids reacting based on a single total capacity number.

## 16. Review Checklist

- [ ] Verified exact target JVM and PID in the right namespace.
- [ ] Checked JVM version and commands via `jcmd <pid> help`.
- [ ] Attached using the appropriate effective user/group.
- [ ] Captured a basic snapshot using `VM.metaspace basic=true`.
- [ ] Read `VM.classloader_stats` and understood ClassLoader, Parent, CLD*, Classes, ChunkSz, BlockSz, Type.
- [ ] Distinguished reserved, committed, and used.
- [ ] Inspected per-loader stats before enabling `show-classes`.
- [ ] Recorded timestamp, PID, version, and workload state for each snapshot.
- [ ] Compared across multiple deploy/reload cycles under equivalent conditions.
- [ ] Did not conclude a leak solely from committed memory not dropping.
- [ ] Did not mistake pointer addresses for stable loader identifiers.
- [ ] Did not use `VM.classloaders` in place of `VM.classloader_stats` when chunk/block statistics are needed.
- [ ] Protected output since it can contain class names and internal details.

## 17. Key Takeaways

- `jcmd <pid> VM.metaspace` reports Metaspace state; `VM.classloader_stats` breaks statistics down by class loader.
- Use `jcmd -l` to find PIDs in visible namespaces; containers may require finding the PID inside with `ps`.
- `jcmd` must run on the same machine and typically under the same effective user/group as the target JVM.
- `VM.metaspace basic=true` is a basic summary without requiring a safepoint.
- `show-loaders`, `by-chunktype`, `by-spacetype`, `vslist`, and `chunkfreelist` provide deeper visibility when needed.
- `show-classes` can produce large output; enable it only with a clear goal.
- `VM.classloader_stats` reports class counts and chunk/block sizes per entry; ChunkSz and BlockSz are not heap sizes.
- Reserved, committed, and used are three distinct metrics.
- ClassLoader/CLD pointers are internal process addresses, not persistent IDs.
- A single snapshot is insufficient to conclude a class loader leak; compare multiple workload/deploy cycles.
- Statistics commands do not reveal reference paths retaining a loader; a heap dump or GC root analysis may be needed next.

Combining `VM.metaspace` and `VM.classloader_stats` lets you move from overall symptoms to the specific loader contributing to metadata usage. Pick the exact JVM, use an appropriate detail level, record snapshots over time, and correlate with deploy/unload lifecycles to distinguish legitimate growth from a class loader leak.

## References

- [The jcmd Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html) — jcmd syntax, attach requirements, command list, options, and impact levels of VM.metaspace/VM.classloader_stats.
- [Java SE 26 Troubleshooting Guide — Class Loader Statistics](https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshooting-guide.pdf) — using jcmd to collect class loader statistics during Metaspace investigations.
- [JEP 387: Elastic Metaspace](https://openjdk.org/jeps/387) — Metaspace management context introduced in Java 16.
