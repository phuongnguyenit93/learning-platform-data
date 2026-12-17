# Testing Container Limits, Graceful Shutdown, and Evidence Collection

A JVM running inside a container must share its CPU and memory budget under limits enforced by the container runtime or orchestration platform. The Java heap is only one part of process memory; beyond the heap sit metaspace, code cache, thread stacks, direct buffers, GC native structures, JNI libraries, and other native regions. Setting Xmx equal to the entire container memory limit can therefore cause the OS to terminate the container even before the heap reaches Xmx.

The application must also terminate cleanly when a container stops. During rollouts or scale-downs, platforms typically send SIGTERM and wait through a grace period. The JVM can run shutdown hooks during normal shutdown, yet the application itself must stop accepting new requests, drain in-flight requests, close executors, and flush data. If terminated by SIGKILL or the kernel OOM killer, shutdown hooks never get a chance to run.

This lab combines three runtime operational skills: running a JVM under representative CPU/memory limits, verifying graceful shutdown behavior, and collecting enough evidence to explain the outcome. The goal is producing a reproducible test that distinguishes Java heap OutOfMemoryError from a container OOM kill while preserving GC logs, thread dumps, JFR, and cgroup data before the container disappears.

## Objectives

After this lesson, you can:

- Run a Java application in a container with deliberate CPU quotas and memory limits.
- Verify whether the JVM detects container limits accurately.
- Budget heap while leaving headroom for native memory and process overhead.
- Design shutdown hooks and safe request-draining procedures.
- Distinguish SIGTERM, SIGKILL, Java OutOfMemoryError, and container OOM kills.
- Capture GC logs, JFR, thread dumps, heap dumps, and Native Memory Tracking when appropriate.
- Persist evidence to durable volumes before a container is removed.
- Evaluate outcomes using application, JVM, and container metrics.
- Write test reports with clear configuration, timelines, evidence, and conclusions.

## 1. Context and Test Model

Suppose a Java service handles HTTP requests, calls databases or downstream services, and runs background tasks. The service is deployed in a container with:

- A finite memory limit.
- A CPU quota less than or equal to host CPU count.
- A bounded grace window to exit after receiving a stop signal.
- A directory or volume to persist logs and recordings.

The test should answer four groups of questions:

1. **Resources:** How much CPU and RAM does the JVM see? What maximum heap was chosen? Does RSS stay within the container limit?
2. **Load:** Under representative load, how do throughput, latency, GC pauses, CPU, and memory behave?
3. **Shutdown:** After SIGTERM, does the service stop accepting new requests, finish in-flight requests, and close resources before the deadline?
4. **Evidence:** Are sufficient logs and dumps preserved to explain why the service slowed down, OOM'd, or missed its shutdown deadline?

High-level diagram:

~~~text
Build application and prepare evidence directory
                 |
                 v
Start container with CPU/memory limits
                 |
                 v
Verify JVM flags, heap, and cgroup limits
                 |
                 v
Run representative workload and record metrics
                 |
                 v
Collect GC logs, JFR, and thread dumps
                 |
                 v
Send SIGTERM to test graceful shutdown
                 |
        +--------+--------+
        |                 |
        v                 v
Exits on time       Exceeds grace period
        |                 |
        v                 v
Verify exit         SIGKILL / investigate
        |                 |
        +--------+--------+
                 |
                 v
Reconcile evidence and compile report
~~~

This is a lab exercise for test environments. Never intentionally exhaust memory or send SIGKILL to a production service to test its response.

## 2. Understanding Container CPU and Memory Limits

A container does not have its own separate OS kernel. The Java process still runs on the host kernel, while resources are constrained via cgroups and container runtime mechanisms.

### 2.1. CPU Quota and CPU Set

A CPU limit can be expressed via quota/period or allowed CPU count. For instance, a quota equivalent to 1.5 CPUs allows the process an average of roughly one and a half cores per quota period; it does not create a new physical CPU.

When a process exceeds its quota within a period, the kernel can throttle it until the next period. Consequences:

- Threads may be runnable yet receive no CPU immediately.
- Throughput stalls or drops even if thread count rises.
- GC workers and application threads compete for the same CPU budget.
- Pauses or latency can climb if GC receives insufficient CPU.

CPU set and CPU quota are distinct concepts. A CPU set restricts which specific CPUs a process can run on; quota restricts total CPU time. A container can have a wide CPU set yet a tight quota.

### 2.2. Memory Limit

A container's memory limit applies to memory accounted to the cgroup's processes, not solely the Java heap. Key components include:

| Component | Examples |
|---|---|
| Java heap | Objects, arrays, heap regions |
| Metaspace | Class metadata |
| Code cache | JIT-compiled machine code |
| Thread stacks | Native stacks for platform threads |
| Direct/native buffers | ByteBuffer.allocateDirect and libraries |
| GC/runtime native | Remembered sets, mark bitmaps, collector structures |
| JNI/native libraries | Handles, buffers, and library allocations |
| Memory-mapped data | File mappings and other mapped regions |

Container RSS or cgroup memory.current can therefore exceed heap used significantly. A heap dump describes only heap objects; it does not explain the entire memory footprint.

### 2.3. Heap Must Be Smaller Than Memory Limit

Never set Xmx equal to the entire memory limit. Reserve budget for:

- Metaspace and class metadata.
- Code cache and JIT.
- Thread stacks, especially with many platform threads.
- Direct buffers and native allocations.
- GC structures and runtime overhead.
- Agents, profilers, TLS/native libraries, and system variance.

Illustrative example: a container with a 1 GiB memory limit might start testing with Xmx set to 512 MiB, then measure heap, native memory, and RSS under load. This is not a universal formula; workloads may need smaller or larger heaps depending on live set and native usage.

### 2.4. JVM Container Awareness

Modern HotSpot builds detect container resources on supported platforms. The JVM can use memory limits and CPU quotas to pick heap ergonomics and worker counts. Exact support depends on JDK vendor, version, update level, and configuration flags.

Common flags to verify:

- UseContainerSupport: enables/disables container support on HotSpot builds supporting it.
- MaxRAMPercentage: fraction of recognized RAM used to compute max heap when not overridden by Xmx.
- InitialRAMPercentage: fraction of RAM used to compute initial heap where applicable.
- ActiveProcessorCount: overrides the CPU count used by JVM ergonomics and certain runtime decisions.
- InitialHeapSize and MaxHeapSize: effective heap sizes after ergonomics.

Do not rely solely on environment variables or deployment manifests. Verify effective values directly from the running JVM.

## 3. Preparing the Lab Environment

Prepare:

- A Java application with an endpoint or task generating representative load.
- The exact JDK/JRE and container image version targeted for deployment.
- Docker or Kubernetes access to inspect container limits and status.
- An evidence directory mounted into the container.
- A workload generator capable of sustaining load for a fixed duration.

Example directory layout on host:

~~~text
lab/
  app/
    application.jar
  evidence/
    run-001/
  Dockerfile
~~~

The evidence directory must exist and grant write permissions matching the container user. If a container is removed, files inside its writable layer can be lost; bind-mounting a volume preserves evidence beyond the container lifecycle.

### 3.1. Recording Versions Before Running

On the host or inside the image, record:

~~~bash
java -version
~~~

Once the container is running, capture details from the actual PID using jcmd if the image includes it:

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
~~~

If the production image is a minimal JRE lacking jcmd, use a compatible diagnostic image or enable logging/recordings from startup. Do not alter production binaries solely to embed tools without assessing the impact.

### 3.2. Example Docker Configuration

Illustrative command for a container limited to 1 GiB and 1.5 CPUs:

~~~bash
docker run -d \
  --name jvm-lab \
  --memory=1g \
  --memory-swap=1g \
  --cpus=1.5 \
  -p 8080:8080 \
  -v "$PWD/evidence/run-001:/evidence" \
  my-jvm-app:lab
~~~

Setting memory-swap equal to memory in this Docker example caps total memory+swap at the memory limit, granting no extra swap allowance. Swap configuration behavior depends on Docker, kernel, and host settings; verify actual runtime behavior.

Do not assume identical shell commands work across all OS shells. Volume paths and quoting differ across PowerShell, CMD, and Unix shells.

### 3.3. Example Kubernetes Configuration

A Pod may declare requests and limits:

~~~yaml
resources:
  requests:
    cpu: "500m"
    memory: "768Mi"
  limits:
    cpu: "1500m"
    memory: "1Gi"
terminationGracePeriodSeconds: 45
~~~

Requests affect scheduling and guaranteed resources; limits cap usage per runtime enforcement. CPU limits are typically enforced via throttling; memory limits can trigger an OOM kill when cgroup limits are exceeded.

terminationGracePeriodSeconds sets how long Kubernetes gives a Pod to terminate gracefully before forcible termination. Any preStop hook duration also consumes part of the termination sequence and must fit within the budget.

This YAML snippet illustrates only relevant settings; real manifests also require image, command, ports, probes, volumes, and application properties.

## 4. Configuring the JVM for a Memory Limit

Suppose the lab uses a 1 GiB memory limit. Start with a heap cap comfortably below the limit and measure native usage:

~~~bash
java \
  -Xms256m \
  -Xmx512m \
  -XX:NativeMemoryTracking=summary \
  -XX:+HeapDumpOnOutOfMemoryError \
  -XX:HeapDumpPath=/evidence \
  -Xlog:gc*,safepoint:file=/evidence/gc.log:time,uptime,level,tags \
  -XX:StartFlightRecording=name=runtime-lab,settings=profile,disk=true,maxage=15m,maxsize=256m,filename=/evidence/runtime-lab.jfr \
  -jar /app/application.jar
~~~

These logging and JFR flags fit modern HotSpot releases; verify exact syntax on your JDK. If you prefer not enabling JFR from startup, start a recording later using jcmd.

Native Memory Tracking must be enabled at JVM startup. It incurs overhead and tracks only HotSpot-instrumented native memory groups; it does not replace cgroup or RSS figures.

### 4.1. When to Use Xmx vs. RAM Percentage

Two common configuration approaches exist:

- Set explicit Xmx to bound heap clearly when the memory budget is known.
- Use MaxRAMPercentage so the JVM derives max heap from container-visible RAM.

Avoid mixing them unintentionally. When Xmx is specified, it normally overrides percentage-based calculation for max heap. Always verify final MaxHeapSize in VM.flags.

### 4.2. Measuring Heap and Native Memory

While the JVM is running:

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> VM.native_memory summary
~~~

To track native memory growth, capture a baseline and diff:

~~~bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
~~~

NMT works only if enabled at startup. Exact syntax and reported categories depend on the HotSpot version.

### 4.3. Monitoring Cgroups

Under Linux cgroup v2, common files include:

~~~bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
~~~

Filenames and paths may differ in cgroup v1, container namespaces, or Kubernetes environments. Under cgroup v2:

- memory.max generally shows the memory limit.
- memory.current shows current usage.
- memory.events includes event counters such as oom and oom_kill.
- cpu.max shows quota/period.
- cpu.stat can include throttling statistics.

Save snapshots before and after the workload. A single instantaneous value does not show peak memory or when throttling occurred.

## 5. Designing a Representative Workload

Before testing limits, define what load represents production:

- Request mix and payload sizes.
- Concurrency and burst patterns.
- Allocation rates and object lifetimes.
- Cold vs. warm cache states.
- Database/HTTP connection counts.
- Background tasks and queue depth.
- Duration long enough to observe multiple GC cycles.

Do not write a simple allocation loop if production mainly waits on databases or keeps caches alive. The test workload must exercise heap, native memory, CPU, and I/O realistically.

### 5.1. Phases of a Test Run

1. Start the container and verify JVM flags.
2. Wait for startup and warm-up to complete.
3. Run normal steady load.
4. Run elevated or burst load within planned bounds.
5. Sustain load long enough to observe heap/RSS trends.
6. Stop the load generator or step down load.
7. Capture final dumps/recordings before sending the stop signal.
8. Send SIGTERM and measure shutdown timing.

Record timestamps for each phase to align with GC logs, JFR, and container metrics.

### 5.2. Metrics to Record

| Category | Metrics |
|---|---|
| Application | Throughput, p50/p95/p99 latency, error rate, timeouts, in-flight requests |
| Heap | Used, committed, max, post-GC occupancy |
| GC | Collection count, pause duration, total GC time, allocation/promotion if available |
| Native | NMT categories, direct buffers, thread count |
| Container | memory.current/peak, memory.events, CPU usage, throttling |
| Lifecycle | SIGTERM timestamp, drain duration, exit timestamp, exit code |

Never equate heap used with container memory. Those two metrics answer different questions.

## 6. Designing Graceful Shutdown

Upon receiving a normal stop request, the application needs a well-defined termination sequence:

1. Transition readiness state so no new traffic is routed.
2. Stop accepting requests or close server listeners per server mechanism.
3. Wait for in-flight requests to finish within a drain budget.
4. Instruct executors to stop accepting new tasks.
5. Wait for active tasks to finish within a timeout.
6. On timeout, interrupt remaining tasks and log unfinished work.
7. Flush logs, metrics, and telemetry.
8. Close database pools, HTTP clients, and application resources.
9. Exit the process before the termination grace period expires.

Exact ordering depends on the framework and resource types. For example, a server may close its listener first and then drain active requests; frameworks often expose lifecycle callbacks for this.

### 6.1. JVM Shutdown Hooks

You can register a shutdown hook:

~~~java
public final class ShutdownExample {
    public static void main(String[] args) throws Exception {
        Runtime.getRuntime().addShutdownHook(
                new Thread(() -> {
                    System.out.println("Shutdown requested");
                    stopAcceptingRequests();
                    drainRequests();
                    closeApplicationResources();
                }, "application-shutdown")
        );

        startApplication();
    }

    private static void stopAcceptingRequests() {
        // Flip readiness to false and close listeners.
    }

    private static void drainRequests() {
        // Wait for in-flight requests within a bounded timeout.
    }

    private static void closeApplicationResources() {
        // Close executors, clients, pools, and other resources.
    }

    private static void startApplication() {
        // Start the server.
    }
}
~~~

Shutdown hooks run when the JVM enters normal shutdown—such as receiving SIGTERM on supported platforms or calling System.exit. The JVM can run multiple hooks concurrently; execution order among hooks is not guaranteed. Never split a multi-step dependent sequence across separate hooks assuming ordered execution.

Hooks must complete quickly with internal timeouts. Never call System.exit inside a shutdown hook, as that can cause recursive or unexpected shutdown behavior. Do not rely on hooks to finish work that could block indefinitely.

### 6.2. Shutting Down an ExecutorService with Bounds

A standard executor shutdown pattern:

~~~java
static void stopExecutor(ExecutorService executor) {
    executor.shutdown();
    try {
        if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
            List<Runnable> neverStarted = executor.shutdownNow();
            System.err.println(
                    "Tasks not started: " + neverStarted.size());

            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                System.err.println("Executor did not terminate");
            }
        }
    } catch (InterruptedException e) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

shutdown() stops accepting new tasks while allowing already-submitted tasks to finish. shutdownNow() attempts to interrupt running tasks and returns unstarted tasks; it cannot forcibly kill code that ignores interrupts.

Tasks must enforce I/O timeouts and handle interruption properly. If a task ignores interrupts or blocks in an uninterruptible native call, the executor may fail to stop before the deadline.

### 6.3. Draining Requests Before Closing Dependencies

If you close the database pool while requests are still running, in-flight requests fail mid-flight. If you keep accepting requests while shutting down the executor, new tasks get rejected.

A shutdown coordinator should:

- Stop accepting new requests.
- Track in-flight request count.
- Wait until in-flight count hits zero or the drain deadline expires.
- Only then close executors and dependencies.
- Log the count of canceled or unfinished requests/tasks.

Readiness and liveness serve different purposes. During shutdown, readiness should generally turn false so traffic stops routing to the instance; liveness does not necessarily fail immediately while the process is legitimately draining.

## 7. SIGTERM, SIGKILL, and Termination Grace Period

In containers, stop commands or orchestrators typically send a termination signal first, then forcibly terminate if the process exceeds its allowed timeout.

### 7.1. SIGTERM

SIGTERM is a catchable termination request. HotSpot on Unix-like systems typically translates it into normal JVM shutdown, allowing shutdown hooks to run.

The application should use the remaining window to:

- Stop accepting traffic.
- Drain requests and tasks.
- Close resources.
- Flush critical evidence.

Never assume a shutdown hook has unlimited time; orchestrators enforce hard deadlines.

### 7.2. SIGKILL

SIGKILL cannot be caught or handled by the application. The JVM gets no chance to run shutdown hooks. Unflushed file buffers, incomplete heap dumps, or undumped JFR recordings can be lost.

Therefore, critical evidence should be written continuously or flushed periodically to durable volumes rather than waiting until a shutdown hook runs.

### 7.3. Docker stop

docker stop sends a stop signal (SIGTERM by default) and waits for a timeout. If the container has not exited before the timeout, the runtime sends SIGKILL.

Example:

~~~bash
docker stop --time 45 jvm-lab
~~~

Then inspect state:

~~~bash
docker inspect jvm-lab
docker logs jvm-lab
~~~

If the container was started with --rm and already deleted, metadata and logs from the writable layer may be gone. In labs, keep containers or persist evidence to volumes before removal.

### 7.4. Kubernetes Termination

In Kubernetes, when a Pod is terminated, kubelet starts graceful termination and sends the stop signal per runtime configuration. terminationGracePeriodSeconds sets the total budget for this sequence. Any configured preStop hook consumes part of that grace period.

Ensure:

- preStop does not sleep too long or inadvertently keep receiving traffic.
- readiness flips to false early enough.
- The application has time to drain requests.
- Executor and dependency shutdown fits within the remaining budget.
- The grace period is not shorter than your longest request timeout.

If a request timeout exceeds the remaining Pod budget, requests can be severed mid-flight when the container is forcibly killed.

## 8. Distinguishing Java OutOfMemoryError from Container OOM Kill

These two failures are frequently confused, yet they leave different evidence and require different fixes.

### 8.1. Java Heap OutOfMemoryError

The JVM can throw java.lang.OutOfMemoryError when it cannot allocate an object on the heap under heap limits or runtime conditions. When enabled:

~~~bash
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/evidence
~~~

HotSpot can write a heap dump on qualifying OOMEs. Dump files can be huge; ensure adequate disk space and write permissions. Certain OOMEs may not produce useful dumps or may fail to complete writing.

Evidence to look for:

- Stack trace containing OutOfMemoryError.
- GC logs showing heap occupancy and collections prior to the error.
- Heap dump and histogram if produced.
- JFR allocation/GC events.
- Exit code and application logs.

### 8.2. Container OOM Kill

If the cgroup exceeds its memory limit, the kernel may select the process and send SIGKILL. The JVM cannot run shutdown hooks and may emit no OutOfMemoryError in logs.

Typical indicators:

- Container status reports OOMKilled.
- Exit code is often 137 when terminated by SIGKILL, though 137 alone does not prove OOM.
- memory.events increments oom or oom_kill counters on cgroup v2.
- Kernel/container runtime logs record an OOM kill.
- Missing shutdown hook completion logs.
- Missing heap dump despite process termination.

Exit code 137 corresponds to SIGKILL under shell convention (128 + 9), yet SIGKILL can be sent by an operator or runtime for other reasons. Always cross-check OOMKilled status, cgroup counters, and kernel/runtime events.

### 8.3. High RSS While Heap Is Not Full

If heap used is low while container memory approaches the limit, investigate:

- Direct buffers and native allocations.
- Thread counts and stack memory.
- Metaspace or class loader retention.
- Code cache.
- GC native structures.
- JNI or third-party native libraries.
- Memory mappings.

NMT can help classify part of HotSpot native memory. Cgroup memory and RSS remain essential to observe the total footprint.

## 9. Collecting Evidence Before, During, and After Testing

Collect evidence across a timeline. If you only try to dump after an incident occurs, the container may already be killed with nothing left to attach to.

### 9.1. Before Running Load

Save:

- Image digest or application build/commit.
- JDK vendor/version.
- Container CPU/memory limits.
- JVM command line and effective flags.
- GC initialization logs.
- NMT baseline if NMT is enabled.
- Start timestamp and run ID.

Useful HotSpot commands:

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
jcmd <pid> VM.info
jcmd <pid> GC.heap_info
jcmd <pid> VM.native_memory summary
~~~

### 9.2. Under Load

Collect:

- GC logs and safepoint logs.
- JFR recordings.
- Throughput, latency percentiles, and error rates.
- CPU usage and throttling.
- cgroup memory.current, memory.events, and CPU statistics.
- Thread dumps if stalls or unusual CPU appear.

Thread dump:

~~~bash
jcmd <pid> Thread.print -l > /evidence/threads-before-stop.txt
~~~

JFR can start at launch or be triggered while running:

~~~bash
jcmd <pid> JFR.start name=container-lab settings=profile duration=5m filename=/evidence/container-lab.jfr
~~~

Event names and recording capabilities depend on the JDK. Verify the recording started and writes to the intended volume.

### 9.3. Before Sending SIGTERM

Once the workload stops or stabilizes:

1. Record timestamp and final load rate.
2. Take a thread dump if you need to see active tasks.
3. Save heap info and NMT summary.
4. Save a cgroup memory/CPU snapshot.
5. Dump or stop the JFR recording if not already completed.
6. Ensure logs are flushed to the volume.

Do not trigger a heap dump automatically on every shutdown. Heap dumps consume substantial time, CPU, and disk, and can push the process past its termination grace period. Trigger them only for targeted investigations with budgeted disk space.

### 9.4. During and After Shutdown

Record milestones:

- Time SIGTERM was sent.
- Time readiness flipped to false.
- Time request acceptance stopped.
- In-flight request count when draining started.
- Time drain finished or timed out.
- Time executor terminated.
- Time resources finished closing.
- Process exit time and exit code.

If shutdown fails to complete cleanly, preserve final logs, container state, cgroup events, and the last thread dump captured.

## 10. Verification Commands During an Experiment

### 10.1. Docker

Check container status and configuration:

~~~bash
docker inspect jvm-lab
docker stats --no-stream jvm-lab
docker logs --timestamps jvm-lab
~~~

Check exit code and OOMKilled:

~~~bash
docker inspect --format='{{.State.ExitCode}} {{.State.OOMKilled}} {{.State.Error}}' jvm-lab
~~~

Save inspect output before deleting the container.

### 10.2. Kubernetes

Check Pod status and events:

~~~bash
kubectl describe pod <pod-name>
kubectl get pod <pod-name> -o yaml
kubectl logs <pod-name> -c <container-name> --timestamps
~~~

If the container restarted:

~~~bash
kubectl logs <pod-name> -c <container-name> --previous --timestamps
~~~

Status may report OOMKilled and exit code. Events and previous logs can disappear with retention or Pod deletion; ship logs and evidence to durable storage.

### 10.3. JVM

jcmd commands must run in an environment able to attach to the target PID:

~~~bash
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
jcmd <pid> Thread.print -l
jcmd <pid> JFR.check
~~~

Some commands exist only on HotSpot or certain JDKs. Use jcmd <pid> help to confirm runtime capabilities.

## 11. Lab A: Container Limits and Observing Ergonomics

Goal: verify that the JVM sees CPU/memory limits and that max heap does not consume the entire memory budget.

### Step 1: Run a Constrained Container

Choose a lab image containing your app with `/evidence` mounted. Example with 1 GiB memory and 1.5 CPUs:

~~~bash
docker run -d --name jvm-lab \
  --memory=1g --memory-swap=1g --cpus=1.5 \
  -v "$PWD/evidence/run-001:/evidence" \
  my-jvm-app:lab
~~~

### Step 2: Verify the JVM

Record:

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
~~~

Check MaxHeapSize, InitialHeapSize, ActiveProcessorCount, UseContainerSupport, and RAM percentage flags if applicable.

### Step 3: Reconcile Cgroup

~~~bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
~~~

Compare the CPUs and memory reported by the JVM against cgroup values. If they differ, check JDK support, cgroup version, container namespaces, and override flags.

### Step 4: Run Load and Monitor

Execute a standardized workload. Collect GC logs, heap info, NMT summary, and cgroup metrics periodically. Record peak memory and CPU throttling.

### Step 5: Conclude

Answer:

- How many CPUs did the JVM detect?
- What percentage of the memory limit does MaxHeapSize represent?
- How did heap committed/used grow under load?
- How much higher was RSS/cgroup memory than heap used?
- Did CPU throttling occur?
- Was there sufficient headroom for native memory and shutdown evidence?

## 12. Lab B: Graceful Shutdown

Goal: verify the service catches SIGTERM and exits before the grace period expires.

### Step 1: Add Shutdown Instrumentation

The application should log shutdown milestones: signal/hook start, readiness false, stop accept, in-flight request count, drain complete, executor terminated, and resources closed.

Never write secrets or personal data into evidence. Request IDs should be opaque correlation tokens containing no sensitive data.

### Step 2: Create a Controlled Long Request

Send a lab request with a deterministic processing time, such as a few seconds, then issue stop while the request is in flight. Never use unbounded requests or depend on production services.

### Step 3: Send SIGTERM

With Docker:

~~~bash
docker stop --time 45 jvm-lab
~~~

Inspect logs to confirm the application stopped accepting new requests and handled the active request according to policy.

### Step 4: Verify Timings

Compare:

- Time from SIGTERM until hook start.
- Request drain duration.
- Executor and dependency close duration.
- Process exit time.
- Configured grace period.

Total time must fit within the budget with a safety margin. Do not set each stage's timeout equal to the full grace period.

### Step 5: Verify Correctness

- In-flight requests completed or returned intentional errors.
- No new requests were accepted after readiness false / stop accept.
- No required workers or executors remained running post-shutdown.
- Logs and metrics flushed cleanly.
- Container exited normally with no OOMKilled.

## 13. Lab C: Distinguishing OOME from OOM Kill

Goal: understand both failure paths. Run only in disposable test containers with small limits and zero production data.

### 13.1. Java Heap OOME Scenario

Run a lab workload with a small heap cap and allocate objects until the JVM throws OutOfMemoryError. Enable HeapDumpOnOutOfMemoryError and write the dump to a volume with adequate space.

Observe:

- Is there an OutOfMemoryError stack trace?
- Was a heap dump created?
- What do GC logs show right before the error?
- Was the container marked OOMKilled?
- What was the process exit code?

### 13.2. Container OOM Kill Scenario

In a disposable environment, run a lab workload generating native/direct memory pressure or total memory pressure exceeding the cgroup limit. Never run this on production.

Observe:

- Does cgroup memory.events increment oom_kill?
- Does the container runtime report OOMKilled?
- Are shutdown hook completion logs present?
- Did a heap dump get created?
- Is the exit code 137?

Do not conclude OOM solely from exit code 137. Cross-check OOMKilled state or cgroup/kernel evidence.

### 13.3. Comparison Table

| Signal | Java Heap OOME | Container OOM Kill |
|---|---|---|
| JVM throws OutOfMemoryError | Typically yes | Not required, typically no |
| Shutdown hooks | May run if JVM still shuts down normally; OOME does not guarantee all hooks finish | Never run if killed via SIGKILL |
| Heap dump | May be written if configured and writable | Usually no chance to write when killed |
| Container OOMKilled | Not necessarily | Typically true |
| Cgroup oom_kill counter | Does not necessarily increment | Typically increments on cgroup v2 |
| Exit code | Depends on how app/JVM exits | Typically 137 if terminated by SIGKILL |

The two failure modes can also occur close together: a heap OOME keeps memory elevated or a native allocation pushes total cgroup memory past its limit. Always read the full timeline and all evidence sources.

## 14. Evidence Manifest Template

Each run should have a dedicated directory and a manifest documenting contents, timing, sources, and file status.

Example:

~~~text
run-001/
  manifest.txt
  runtime-version.txt
  command-line.txt
  vm-flags.txt
  vm-info.txt
  heap-before.txt
  nmt-baseline.txt
  nmt-after.txt
  cgroup-before.txt
  cgroup-after.txt
  gc.log
  runtime-lab.jfr
  threads-before-stop.txt
  shutdown.log
  container-inspect.json
  container-stats.txt
  pod-describe.txt
  heapdump.hprof
~~~

Not every run produces every file. For example, heapdump.hprof exists only if generated; pod-describe.txt applies only to Kubernetes. The manifest should state clearly which files were not created and why, rather than assuming they exist.

Suggested manifest fields:

~~~text
Run ID: run-001
Application build: <commit-or-image-digest>
JVM vendor/version: <exact-value>
Container runtime: <exact-value>
CPU limit: <value>
Memory limit: <value>
JVM options: <relevant-options>
Workload: <scenario-and-duration>
Start time: <timestamp-with-timezone>
SIGTERM time: <timestamp-with-timezone>
Process exit time: <timestamp-with-timezone>
Exit code / reason: <value>
Evidence directory: <persistent-volume-path>
Operator notes: <observations>
~~~

Store timestamps with timezone or standardize on UTC so JVM logs, container runtime logs, and metric systems align cleanly.

## 15. Interpreting Results

### 15.1. Heap Stable While Cgroup Memory Climbs

Investigate native memory, direct buffers, thread stacks, metaspace, code cache, and memory mappings. Compare NMT baseline/diff, thread count, direct buffer pools, and RSS.

### 15.2. Lower CPU Than Expected While Latency Is High

Check CPU throttling. A container with a tight quota can be throttled even when host CPUs are idle. Also inspect thread dumps for workers waiting on I/O, locks, or queues.

### 15.3. JVM Sees More CPUs Than the Limit

Verify JDK container support, cgroup version, CPU set/quota, and ActiveProcessorCount. If needed, set ActiveProcessorCount explicitly after assessing its impact on GC/JIT and thread pools.

### 15.4. Shutdown Exceeds Grace Period

Check:

- Is a request timeout longer than the drain budget?
- Are executor tasks blocking indefinitely on I/O?
- Do tasks handle interruption?
- Does a hook wait on a lock or call a closing dependency?
- Does preStop consume most of the grace period?
- Are multiple hooks running concurrently and contending for resources?

Budget deadlines per stage and leave a buffer for JVM exit. If a dependency stalls, enforce clear timeouts and cancellation policies.

### 15.5. No Heap Dump After OOMKilled

This does not mean HeapDumpOnOutOfMemoryError is misconfigured. The kernel likely sent SIGKILL before the JVM had any chance to handle it. Check OOMKilled, cgroup events, runtime events, and memory peaks.

## 16. Common Operational Mistakes

1. **Setting Xmx equal to the memory limit.** Native memory and runtime overhead lose their budget; the container can be OOM-killed before heap hits Xmx.
2. **Monitoring only heap used.** RSS and cgroup memory can grow from direct buffers, stacks, metaspace, or native libraries.
3. **Assuming the JVM always detects container limits.** Support depends on JDK/vendor/version and configuration.
4. **Adding threads to compensate for a CPU limit.** Extra threads do not raise CPU quota and add context switching and stack memory.
5. **Registering a shutdown hook and calling it graceful shutdown.** Hooks must stop accepting traffic, drain, close resources, and enforce deadlines.
6. **Assuming shutdown hooks execute in registration order.** Execution order among hooks is not guaranteed.
7. **Waiting indefinitely on tasks inside a hook.** The orchestrator will send SIGKILL when the grace period expires.
8. **Closing the database pool before draining requests.** In-flight requests fail because their dependency closed beneath them.
9. **Relying on hooks to write all evidence.** SIGKILL and OOM kills skip hooks; persist critical evidence continuously or beforehand.
10. **Treating exit code 137 as sole proof of OOM.** It indicates SIGKILL by shell convention; verify OOMKilled and cgroup/kernel events.
11. **Expecting a heap dump on every container OOM kill.** The process can be killed with zero opportunity to write a dump.
12. **Writing evidence to the writable layer and deleting the container.** Files are lost; use volumes or durable logging/recording pipelines.
13. **Taking heap dumps during every shutdown.** Dumps consume time and disk and can push shutdown past deadlines.
14. **Failing to synchronize timestamps across logs and metrics.** Correlating GC, SIGTERM, OOM, and latency breaks when clocks drift.

## 17. Lab Result Report

A solid report should clearly cover:

### Configuration

- Application build and image digest.
- JDK vendor/version.
- Collector and effective JVM flags.
- CPU quota/CPU set.
- Memory limit and swap policy.
- Xms/Xmx or RAM percentage.
- termination grace period.

### Load Results

- Workload and duration.
- Throughput and latency percentiles.
- GC pauses/counts/time.
- Heap used/committed and live set.
- Peak RSS/cgroup memory.
- CPU usage and throttling.
- Error/timeout rates.

### Shutdown Results

- SIGTERM timestamp.
- Time request acceptance stopped.
- Drain duration and unfinished request count.
- Executor/resource close duration.
- Process exit timestamp and exit code.
- Whether OOMKilled or SIGKILL occurred.

### Evidence

- GC log.
- JFR recording.
- Thread dumps.
- Heap dump if justified and successfully written.
- NMT baseline/diff if enabled.
- Container inspect/stats or Pod status/events.
- Manifest with timestamps and file paths.

### Conclusion

State the initial hypothesis, supporting or refuting evidence, most likely root cause, test limitations, and next steps. Separate direct observations from inferences.

## 18. Capstone Completion Checklist

- Ran the exact target image and JDK.
- Applied and recorded CPU quotas and memory limits.
- Verified JVM detection of CPU/memory and max heap.
- Measured heap, native memory, RSS, and cgroup memory together.
- Ran a representative workload with proper warm-up and duration.
- Saved GC logs and JFR onto a durable volume.
- Captured timestamped thread dumps as needed.
- Tested SIGTERM while requests were actively processing.
- Verified readiness/stop accept, drain, and executor shutdown.
- Exited within grace period or preserved full evidence explaining why not.
- Distinguished Java OOME from container OOM kill across multiple evidence sources.
- Preserved container/Pod status, exit code, and cgroup events.
- Compiled an evidence manifest and result report.

## Conclusion

Testing a JVM inside a container requires examining three layers together: cgroup CPU/memory budgets, how the JVM allocates heap and native memory, and application shutdown lifecycles. Heap does not equal total RSS; CPU quotas can throttle threads even on idle hosts; and a container OOM kill can terminate the JVM before shutdown hooks or heap dumps ever execute.

A reproducible capstone verifies limits from both container and runtime flags, drives representative load, records GC/JFR/thread/native-memory evidence, and persists artifacts to durable volumes. On shutdown, the application stops accepting requests, drains active work, and closes executors and dependencies inside the grace period. Finally, cross-referencing application logs, JVM telemetry, cgroups, and container status distinguishes OOME, OOM kills, CPU throttling, and shutdown timeouts. Timeline-aligned evidence turns ad-hoc debugging into a repeatable operational workflow.
