# Checking Platform Support and Activation Conditions for the CPU Sampler

> **Chapter:** CPU-time profiling  
> **Scope:** JFR CPU-time profiling in JDK 25 (JEP 509, experimental).  
> **Goal:** Determine whether the runtime supports the CPU-time sampler, enable the `jdk.CPUTimeSample` event properly, choose an appropriate sampling level, and verify that the recording has enough samples for analysis.

## 1. Identifying the right CPU sampler

JDK 25 has two method-sampling approaches to distinguish:

- **Execution-time sampling:** the `jdk.ExecutionSample` event samples threads executing Java code at wall-clock intervals. It works across JFR-supported platforms, but does not directly indicate how much CPU time a thread consumed. Threads waiting on I/O, sleeping, or waiting on locks are not sampled; code executing in native is also not represented as a Java execution sample.
- **CPU-time sampling:** JEP 509's `jdk.CPUTimeSample` event samples according to the amount of CPU time a thread actually consumes. This mechanism uses Linux per-thread CPU timers and the `SIGPROF` signal, so it can record samples for threads executing Java code or native code.

A method can take 100 ms wall-clock yet consume only 2 ms of CPU because most of the time is spent waiting on the network. Conversely, a method processing data for 20 ms may consume nearly all 20 ms of CPU. An execution-time profile and a CPU-time profile answer two different questions.

| Mechanism | Event | Sampling basis | Scope |
|---|---|---|---|
| JFR execution-time sampler | `jdk.ExecutionSample` | Wall-clock time intervals | JFR-supported platforms; Java code only |
| JFR CPU-time sampler | `jdk.CPUTimeSample` | Per-thread CPU-time intervals | Linux; Java code and native code |
| Overall CPU usage | `jdk.CPULoad` | Periodic CPU load events | Observes JVM and machine; does not replace method profiles |
| Per-thread CPU load | `jdk.ThreadCPULoad` | Periodic per-thread CPU load events | Observes usage levels; does not replace CPU-time stack samples |

**Key point to remember:** JEP 509 does not replace `jdk.ExecutionSample`. Both events can be recorded concurrently in the same recording; each provides a different perspective.

## 2. Which platforms support the CPU-time sampler?

**Linux only.**

In JDK 25, JEP 509's CPU-time sampler is implemented only on **Linux**. The feature uses Linux CPU-time timers to emit signals based on consumed CPU time rather than sampling on wall-clock intervals.

| JVM execution environment | Supports `jdk.CPUTimeSample` in JDK 25? | Recommended action |
|---|---|---|
| Linux with HotSpot JDK 25 integrating JEP 509 | Yes, if kernel/runtime supports CPU-time timers | Check kernel, enable the event, and verify recording |
| Windows | No | Use `jdk.ExecutionSample`, CPU load, and Windows-compatible profiling tools |
| macOS | No | Use `jdk.ExecutionSample` or a macOS-supported profiler |
| Linux container | Possibly, if JVM actually runs on a suitable Linux kernel | Check the kernel from inside the container and the running JDK image |
| Docker Desktop on macOS/Windows | Depends on the underlying Linux VM of the container | Run `uname` inside the container; do not infer from the host OS |
| Non-HotSpot JVM or vendor build without JEP 509 | Cannot be assumed available | Check JFR metadata and vendor/build documentation |

JEP 509 uses Linux's per-thread CPU timer mechanism. This CPU-time timer mechanism has existed in the Linux kernel since **2.6.12**. That is the baseline kernel milestone for the mechanism; a modern distribution still needs a JDK 25 build with JEP 509 and actual event verification on the target runtime.

Do not assume every platform is supported just because the `java` command can produce a JFR file. Standard JFR recordings can run on Windows/macOS while `jdk.CPUTimeSample` specifically is unavailable there.

## 3. Checking OS, kernel, and JDK before enabling

Run the following commands **in the exact environment where the application JVM will run**:

~~~bash
uname -s
uname -r
uname -m
java --version
jcmd -l
~~~

Expected platform results:

- `uname -s` returns `Linux`.
- `uname -r` reports the kernel release; verify against the Linux CPU-time timer requirement.
- `uname -m` records CPU architecture to match against the installed JDK build.
- `java --version` confirms the actual JVM is JDK 25 or a newer release that includes the feature.
- `jcmd -l` confirms diagnostic tools can see the local JVM when controlling recordings is needed.

You can check JVM runtime properties:

~~~bash
java -XshowSettings:properties -version 2>&1 \
  | grep -E 'java.vm.name|java.runtime.version|os.name|os.arch'
~~~

Verify `java.vm.name`, `java.runtime.version`, `os.name`, and `os.arch`. If the machine has multiple JDKs, use absolute paths to the matching `java`, `jcmd`, and `jfr` binaries from the same JDK. Do not use results from a host terminal to draw conclusions about a JVM running inside a container.

### Checking inside a container

For example:

~~~bash
docker exec <container-name> sh -c 'uname -s; uname -r; uname -m; java --version'
~~~

Replace `<container-name>` with the container name or ID. This command inspects the actual environment hosting the JVM. For containers, the kernel is shared from the host or from the Linux VM used by the container runtime; a Linux container image does not carry an independent kernel inside the image.

If `uname -s` does not return Linux, the JEP 509 CPU-time sampler is not an option for that runtime. If it is Linux but the event does not appear, check the JDK build and event state rather than looking only at the OS name.

## 4. Prerequisites for enabling the sampler

Before running a recording, confirm the following prerequisites:

1. The JVM runs on Linux.
2. A JDK 25 HotSpot build with JEP 509 integrated (or a newer JDK retaining the feature).
3. The kernel provides Linux per-thread CPU-time timers; this mechanism dates from Linux 2.6.12.
4. A JFR recording is started or controlled on that JVM.
5. The `jdk.CPUTimeSample` event is explicitly enabled with `enabled=true`.
6. A workload consumes CPU during the recording to generate samples.
7. The sampling throttle is chosen appropriately for the hardware thread count, recording duration, and size limits.

JEP 509 is marked **experimental**. Its events carry experimental status, yet you do **not** need to add `-XX:+UnlockExperimentalVMOptions` to enable the CPU-time sampler. You must enable the JFR event `jdk.CPUTimeSample` itself.

This is an experimental HotSpot runtime feature, not a Java language preview feature; `--enable-preview` is not needed. The Oracle JDK 26 Migration Guide still lists JFR CPU-time profiling as experimental, so check the event status on the exact target JDK and continue applying an experimental evaluation workflow when deploying.

### The event is disabled by default

`jdk.CPUTimeSample` is not enabled by default. Simply starting a recording with `settings=profile` or `settings=default` does not mean the CPU-time sampler is active. Set explicitly:

~~~text
jdk.CPUTimeSample#enabled=true
~~~

The `jdk.CPUTimeSamplesLost` event records how many samples were lost due to internal sampler limits. When investigating profile reliability, check this event as well rather than only counting `jdk.CPUTimeSample`.

### Do not confuse with `perf_event`

JEP 509 relies on Linux CPU-time timers and `SIGPROF`; this workflow does not require running `perf record` or installing an external JVMTI profiler. Do not start by changing `perf_event_paranoid` or granting root privileges to enable JEP 509. If the runtime fails to emit events, check the kernel, JDK build, recording configuration, and process signal environment.

## 5. Enabling the CPU-time sampler at JVM startup

The simplest method is enabling the event in the JFR option when starting the application.

~~~bash
java '-XX:StartFlightRecording:jdk.CPUTimeSample#enabled=true,filename=cpu-time.jfr' \
  -jar app.jar
~~~

Replace `app.jar` with the actual artifact. This option starts a recording and instructs JFR to write CPU-time events to `cpu-time.jfr`.

### Choosing `throttle` to limit sample volume

You can add `throttle` to the event settings:

~~~bash
java '-XX:StartFlightRecording:jdk.CPUTimeSample#enabled=true,jdk.CPUTimeSample#throttle=500/s,filename=cpu-time.jfr' \
  -jar app.jar
~~~

Or use a CPU-time interval per thread:

~~~bash
java '-XX:StartFlightRecording:jdk.CPUTimeSample#enabled=true,jdk.CPUTimeSample#throttle=10ms,filename=cpu-time.jfr' \
  -jar app.jar
~~~

The two configuration forms have different meanings:

| Throttle value | Meaning | Consequence |
|---|---|---|
| `500/s` | Limits event emission rate to roughly 500 events/second max for the recording | Easier-to-control total ceiling as hardware thread count varies |
| `10ms` | Samples a thread after every 10 ms of CPU time it consumes | Max event count scales with hardware threads; suitable for finer profiling but can generate a lot of data |

For example, with `10ms`, one CPU-bound thread can emit about 100 samples/second. On a machine with many CPU-bound hardware threads running concurrently, total event rate can rise substantially. With `500/s`, the sampler adjusts the period according to hardware threads to maintain the overall rate cap.

Do not pick an overly aggressive throttle straight away in production. Start with a capped rate, measure overhead and file size, and only then increase detail if needed.

## 6. Enabling the event via a JFR configuration file

If you want to save a configuration for reuse in CI or operations environments, create a separate JFC file instead of editing the JDK's bundled configuration files.

~~~bash
jfr configure \
  --input "$JAVA_HOME/lib/jfr/profile.jfc" \
  --output cpu-time-profile.jfc \
  jdk.CPUTimeSample#enabled=true \
  jdk.CPUTimeSample#throttle=500/s
~~~

The file `cpu-time-profile.jfc` contains the profiling configuration with the CPU-time event enabled.

Run the application with the created configuration:

~~~bash
java '-XX:StartFlightRecording:settings=cpu-time-profile.jfc,filename=cpu-time.jfr,duration=60s' \
  -jar app.jar
~~~

If `JAVA_HOME` does not point to the active JDK, use the actual path to JDK 25's `lib/jfr` directory. Do not edit `default.jfc` or `profile.jfc` directly; store custom files alongside deployment configs for inspection and reproducibility.

## 7. Starting a recording on a running JVM

If the application is already running on Linux/JDK 25, you can create a custom JFC first and then use `jcmd` to start the recording:

~~~bash
jcmd -l
jcmd <PID> JFR.start settings=/absolute/path/cpu-time-profile.jfc duration=60s filename=cpu-time-live.jfr
~~~

Replace `<PID>` with the process ID of the target JVM and `/absolute/path/cpu-time-profile.jfc` with an absolute path to the JFC file readable by the target process. `JFR.start` uses the configuration with `jdk.CPUTimeSample` enabled.

Check the active recording:

~~~bash
jcmd <PID> JFR.check
~~~

Once the recording finishes, `cpu-time-live.jfr` can be read with the `jfr` CLI or JDK Mission Control.

If the JVM runs in a container, run `jcmd` inside the same container or matching PID namespace and as the appropriate user for the Java process. Do not use a host PID in place of the PID inside the namespace accessed by the tool.

## 8. Verifying that events are actually recorded

Do not conclude the sampler is working merely because the JVM started cleanly or a `.jfr` file exists. After recording, check in order:

~~~bash
jfr summary cpu-time.jfr
jfr metadata --events jdk.CPUTimeSample cpu-time.jfr
jfr print --events jdk.CPUTimeSample cpu-time.jfr
jfr print --events jdk.CPUTimeSamplesLost cpu-time.jfr
~~~

Use the dedicated JDK 25 views:

~~~bash
jfr view cpu-time-hot-methods cpu-time.jfr
jfr view cpu-time-statistics cpu-time.jfr
~~~

Meaning:

- `cpu-time-hot-methods`: methods appearing most frequently at the top of stacks in CPU-time samples.
- `cpu-time-statistics`: summary of successful, failed, biased, and lost samples.
- `jdk.CPUTimeSamplesLost`: indicates how many samples the sampler lost during capture bursts.
- `jdk.CPUTimeSample`: contains thread, stack trace, sampling period, and sampling status.

If `jfr metadata` does not show `jdk.CPUTimeSample`, check the JDK build and platform. If it appears in metadata yet the recording has no events, check whether the event was enabled and whether the workload actually consumed CPU.

### Fields to inspect

| Event/field | Meaning | Interpretation |
|---|---|---|
| `jdk.CPUTimeSample` | One stack sample based on CPU time | Relative sample count helps locate CPU-consuming methods |
| `eventThread` | Sampled thread | Identifies the thread consuming CPU |
| `stackTrace` | Stack at the time of sampling | Identifies the call path leading to the hot method |
| `samplingPeriod` | Actual CPU-time interval used for the sample | Verifies the effective throttle |
| `failed` | Failed to capture stack trace | Failed samples lack a stack for analysis |
| `biased` | Sample affected by safepoint bias | Factor in when assessing profile quality |
| `jdk.CPUTimeSamplesLost.lostSamples` | Number of lost samples | High loss rate makes the profile incomplete |

Do not interpret sample counts as exact method invocation counts. This is sampled data; a method appearing frequently in the profile shows it accounts for a significant share of CPU in the observation window, not an invocation counter.

## 9. How workload and sampling level affect data quality

The CPU-time sampler produces useful data only when threads actively consume CPU during the recording window. An application that only waits on sockets or sleeps may generate very few CPU-time samples even if request wall-clock time is long.

To validate the configuration:

1. Run a CPU-bound workload of sufficient duration in a test environment.
2. Start a recording with `jdk.CPUTimeSample#enabled=true`.
3. Check `cpu-time-hot-methods` for the expected methods.
4. Check `cpu-time-statistics` and `jdk.CPUTimeSamplesLost`.
5. Lower the rate or shorten the recording if event volume or overhead is too high.
6. Repeat the same workload with a different throttle to compare granularity and impact.

Example of a simple workload to generate CPU activity:

~~~java
public class CpuWorkload {
    static long calculate(long limit) {
        long result = 0;
        for (long i = 1; i < limit; i++) {
            result += (i * 31) ^ (i >>> 3);
        }
        return result;
    }

    public static void main(String[] args) {
        long end = System.nanoTime() + 30_000_000_000L;
        long result = 0;

        while (System.nanoTime() < end) {
            result ^= calculate(2_000_000);
        }

        System.out.println(result);
    }
}
~~~

Compile and run on Linux/JDK 25:

~~~bash
javac CpuWorkload.java
java '-XX:StartFlightRecording:jdk.CPUTimeSample#enabled=true,jdk.CPUTimeSample#throttle=500/s,filename=cpu-workload.jfr' \
  CpuWorkload
~~~

This is only a feature-verification workload; do not use it in place of a real application benchmark.

### Choosing throttle by goal

| Goal | Starting configuration | Notes |
|---|---|---|
| Smoke test to verify event works | `500/s` | Keeps event volume bounded |
| Finding hot methods in a short workload | `10ms` | Finer-grained data; monitor overhead |
| Continuous observation | Capped rate and recording with max age/max size | Controls file size and overhead |
| Many-core/high-thread machine | Global rate such as `500/s` | Prevents sample count from scaling too high linearly with hardware threads |

No single throttle is optimal for every application. Choose the sampling level based on core count, number of CPU-bound threads, recording duration, acceptable overhead, and storage capacity.

## 10. When the Linux CPU-time sampler is unsupported

On Windows and macOS, use the JFR execution-time sampler:

~~~bash
java '-XX:StartFlightRecording:jdk.ExecutionSample#enabled=true,filename=execution-samples.jfr' \
  -jar app.jar
~~~

Then inspect the samples:

~~~bash
jfr print --events jdk.ExecutionSample execution-samples.jfr
~~~

`jdk.ExecutionSample` is the more cross-platform option, with limitations: it only samples threads running Java code, does not directly reflect CPU time consumed, and does not cover native execution in the way `jdk.CPUTimeSample` does.

To observe overall CPU usage, examine `jdk.CPULoad` and `jdk.ThreadCPULoad`. These events help distinguish whether the JVM is using CPU, though they do not replace a CPU-time stack profile.

| Need | Choice |
|---|---|
| CPU-time method profile on Linux/JDK 25 | `jdk.CPUTimeSample` |
| Method execution samples on Linux/Windows/macOS | `jdk.ExecutionSample` |
| JVM CPU and machine CPU load | `jdk.CPULoad` |
| Per-thread CPU load | `jdk.ThreadCPULoad` |
| Investigating native CPU on platforms without JEP 509 | Choose an external profiler supported on that platform, per operations policy |

## 11. Diagnosing missing events

| Symptom | Possible cause | Resolution |
|---|---|---|
| `jdk.CPUTimeSample` missing from metadata | JDK build or platform does not support JEP 509 | Verify Linux, JDK 25 HotSpot build, and event metadata |
| Event exists in metadata but no samples recorded | Event still disabled or workload consumed no CPU | Enable `jdk.CPUTimeSample#enabled=true`, run CPU workload |
| Running on Windows/macOS with no CPU-time samples | JEP 509 supports Linux only | Use `jdk.ExecutionSample` or an OS-compatible profiler |
| Linux container has no events | Container runtime kernel or JDK image does not meet requirements | Run `uname -s`, `uname -r`, `java --version` directly inside the container |
| Recording has many failed samples | Stack could not be walked in some thread states or runtime conditions | Inspect `failed`, `biased`, and statistics; retry with stable workload |
| `jdk.CPUTimeSamplesLost` increases | Internal queue overloaded or rate too high | Lower sampling rate, shorten recording, and recheck |
| JFR file grows rapidly | Throttle too dense or recording too long | Pick a capped rate such as `500/s`, limit duration and size |
| `cpu-time-hot-methods` shows no useful results | No CPU-bound workload during recording | Choose a CPU-active time window and run a representative workload |
| Profile differs between two runs | Workload, throttle, hardware thread count, or environment changed | Keep workload and configuration fixed; compare across multiple runs |
| Application uses a native library with custom signal behavior | Native code may interfere with signal handlers | Check native libraries and JFR logs; avoid overwriting JVM's `SIGPROF` handler |

### Quick isolation workflow

~~~bash
uname -s
uname -r
java --version
jfr metadata --events jdk.CPUTimeSample
~~~

Then run a short recording:

~~~bash
java '-XX:StartFlightRecording:jdk.CPUTimeSample#enabled=true,jdk.CPUTimeSample#throttle=500/s,filename=cpu-check.jfr,duration=30s' \
  -jar app.jar

jfr summary cpu-check.jfr
jfr view cpu-time-statistics cpu-check.jfr
~~~

If the Linux/JDK runtime is suitable yet no events appear, inspect JFR startup logs and event configuration. Do not enable unrelated experimental or diagnostic flags blindly.

## 12. Checklist for verifying activation conditions

- [ ] JVM actually runs on Linux.
- [ ] Kernel supports per-thread CPU-time timers; the baseline Linux milestone for this mechanism is 2.6.12.
- [ ] Runtime is a HotSpot JDK 25 build with JEP 509 or a newer release retaining the feature.
- [ ] Verified `os.name`, `os.arch`, `java.vm.name`, and JDK release from the exact target process.
- [ ] JFR recording is enabled.
- [ ] `jdk.CPUTimeSample` event is explicitly enabled with `enabled=true`.
- [ ] Understood that `@Experimental` does not require `-XX:+UnlockExperimentalVMOptions`; that flag is not needed for JEP 509.
- [ ] Selected a throttle suited to hardware thread count and acceptable overhead.
- [ ] There is a CPU-bound workload during the recording window.
- [ ] Inspected `jdk.CPUTimeSample`, `jdk.CPUTimeSamplesLost`, and `cpu-time-statistics`.
- [ ] If the runtime is not Linux, selected execution-time sampling or another suitable profiler.
- [ ] Explicitly documented the experimental status before using in production.

### Practice exercise

A Java service runs in a Linux container. On Windows development machines, the team does not see a CPU-time profile, while Linux staging can run JDK 25.

1. Verify `uname -s`, `uname -r`, `uname -m` inside the staging container.
2. Check `java --version` and `java.vm.name`.
3. Create a recording with `jdk.CPUTimeSample#enabled=true` and throttle `500/s`.
4. Send a 30-second CPU-bound workload.
5. Run `jfr view cpu-time-hot-methods` and `jfr view cpu-time-statistics`.
6. Increase detail with throttle `10ms`, then compare event counts, lost samples, and overhead.
7. Explain why the same CPU-time sampler cannot be used on Windows, even though JFR execution samples still run.

## 13. Official documentation and technical sources

- [JEP 509 — JFR CPU-Time Profiling (Experimental)](https://openjdk.org/jeps/509): CPU-time sampler design and experimental status.
- [Oracle — Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): confirms JFR CPU-time profiling is an experimental feature on Linux.
- [Oracle — JDK 25 Migration Guide](https://docs.oracle.com/en/java/javase/25/migrate/jdk-migration-guide.pdf): overview of JEP 509 among monitoring changes.
- [Oracle — JDK 26 Migration Guide](https://docs.oracle.com/en/java/javase/26/migrate/jdk-migration-guide.pdf): confirms JFR CPU-time profiling is still described as experimental in JDK 26.
- [Oracle — The java Command (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-XX:StartFlightRecording` syntax and event-setting overrides.
- [OpenJDK — JEP 509 implementation](https://github.com/openjdk/jdk/pull/25302): integration of the CPU-time sampler into OpenJDK.
- [What's New for JFR in JDK 25 — Erik Gahlin](https://inside.java/2025/06/03/new-jfr-jdk25/): examples enabling `jdk.CPUTimeSample` and distinguishing it from `jdk.ExecutionSample`.
- [Java 25's New CPU-Time Profiler — Johannes Bechberger](https://mostlynerdless.de/blog/2025/06/11/java-25s-new-cpu-time-profiler-1/): explains Linux CPU timers, throttle, sample loss, and dedicated views.

> **Remember:** JEP 509 in JDK 25 is an **experimental, Linux-only, disabled-by-default** CPU-time sampler. Verify the Linux kernel and matching HotSpot build, enable `jdk.CPUTimeSample#enabled=true`, choose a throttle, and verify both hot methods and lost samples. On Windows/macOS, use `jdk.ExecutionSample` or a platform-appropriate profiler.
