# Assumptions About File Systems, Networking, Devices, and Background Services

## 1. Why Must a Runtime Care About the Underlying Environment?

A program does not run in a vacuum. When started, it needs an environment that allows executing code, using memory, and exchanging information with the outside world. In many cases, the program also needs to open files, send requests over a network, read data from devices, or rely on a service running in the background.

In the **RUNTIME_FUNDAMENTALS** module, runtime is understood as the mechanisms and services supporting **the execution lifecycle of programs and software in general**. This lesson examines the relationship between the runtime and environment layers. The principles discussed **do not belong exclusively to any single programming language**.

Consider a program receiving the command "upload report to server":

1. The program needs to read a configuration file to know the server address.
2. It needs a name resolution system or a valid target address.
3. It needs network connectivity and corresponding access permissions.
4. It may write temporary files while preparing data.
5. It may need trusted certificates, a system clock, or a credential-management service.

The program may compute flawlessly yet still fail because one of these conditions is unmet. Therefore, when describing a runtime, one must distinguish **what capabilities the runtime provides** from **what the runtime assumes the environment provides**.

### Learning Objectives

After this lesson, learners can:

- Identify assumptions about file systems, networking, devices, and background services that a program depends on.
- Point out which layer is responsible for providing a capability, from application and runtime to operating system or external services.
- Distinguish a resource **existing**, being **accessible**, behaving with the **right semantics**, and remaining **available throughout the lifecycle**.
- Design checks, error handling, and fallback strategies so the program operates across multiple deployment environments.

## 2. What Is an Environment Assumption?

An **execution environment assumption** is a condition a program relies upon that the program itself may not be able to create or sustain. For example: "There is a directory to write reports", "The hostname resolves", "The sensor remains connected", or "The log service is accepting data".

Assumptions may be documented explicitly in deployment requirements or hidden inside source code. Hidden assumptions easily cause failures when moving a program from a developer machine to servers, containers, browsers, embedded systems, or restricted-privilege environments.

An assumption needs to be examined across multiple aspects:

| Aspect | Questions to Ask | Examples |
| --- | --- | --- |
| **Does it exist?** | Does the resource or capability appear in this environment? | Does the data directory, network adapter, or communication port exist? |
| **Is there permission to use it?** | Is the process allowed to perform the required operation? | File can be read but not written; device is visible but cannot be opened. |
| **What are the semantics?** | Does the capability behave as the program expects? | Case sensitivity in filenames; message ordering guarantees. |
| **What are the limits?** | Are there limits on capacity, count, time, bandwidth, or resources? | Disk out of space; connection limit exceeded; slow I/O operations. |
| **How long does it last?** | Does the condition stay true after startup? | Network drops mid-run; USB unplugged; background service restarted. |
| **How does it fail?** | Is an error reported, does the operation hang, or is the result partial? | Partial file write; network request times out after receiver already processed it. |

**Detecting a capability at startup does not guarantee that capability stays available later.** Operations with external resources must include error handling at execution time.

## 3. Layers Participating Together to Provide Capabilities

A helpful conceptual model:

~~~text
  APPLICATION
  - business needs: store data, call API, read sensor...
       |
       v
  RUNTIME / LIBRARIES / FRAMEWORK
  - operation interfaces, state management, allocation, error handling...
       |
       v
  EXECUTION ENVIRONMENT INTERFACES
  - system calls, platform APIs, sandbox, drivers...
       |
       v
  OPERATING SYSTEM / FIRMWARE / VIRTUALIZATION LAYER
       |
       v
  ACTUAL RESOURCES
  - memory, storage drives, network links, devices...

  BACKGROUND SERVICES / EXTERNAL SERVICES
  - DNS, time synchronization, databases,
    process supervisors, logging systems...
  - may be called from one or more layers above
~~~

The diagram is a **responsibility model**, not a mandatory function call order:

- A program can call OS APIs directly, through a library, or through a runtime.
- Some environments lack a full OS; firmware may provide minimal operations.
- A runtime can manage many resources without necessarily providing a file system, networking, or device access.
- Containers, VMs, and sandboxes can alter **visible resource scope** and **granted permissions**. They do not automatically create every capability a program desires.
- A service outside the process remains an application dependency even if installed on the same machine.

Two distinct questions must be answered separately:

**"Does an API exist?"** is a question about programming interfaces and capabilities. **"Does that API succeed in this environment?"** is a question about resources, policies, state, and runtime errors.

## 4. Assumptions About the File System

File systems are commonly used to read configs, load assets, write data, store temporary files, and emit logs. Yet **having a file read/write interface does not mean having a local, writable, and persistent disk**.

### 4.1. Assumptions Easily Overlooked

| Assumption | What Can Happen |
| --- | --- |
| Paths use the same syntax everywhere | Separators, drive letters, naming conventions, and root paths can differ. |
| Working directory is always the program directory | The process may be launched from any directory or by a service manager. |
| Filenames match identically | Some systems are case-sensitive, others are not; Unicode normalization rules can also differ. |
| If a file is visible, it can be read or written | Access permissions, file locks, sandboxes, or system policies may block it. |
| Storage space is always sufficient | Disk space, quotas, inodes, or open file count limits can run out. |
| Writing a file means data is durable | Data may still sit in buffers; durability guarantees depend on system and sync operations. |
| File replacement happens atomically | Atomicity depends on the operation, file system, platform, and storage area. |
| Directory contents do not change between two checks | Another process can change files, permissions, or symlinks at any time. |
| Files survive restarts | Storage area may be ephemeral, read-only, remote, or replaced upon redeployment. |

### 4.2. Classifying Data by Storage Requirements

Before choosing paths, classify the data type:

| Data | Common Needs | Design Decision |
| --- | --- | --- |
| **Code and packaged assets** | Readable, rarely modified at runtime | Do not assume the installation directory is writable. |
| **Configuration** | Read the right version, control permissions | May come from files, environment variables, or a config service. |
| **Data needing persistence** | Not lost when process exits or redeploys | Specify storage backend, backup policy, and write guarantees. |
| **Caches and temporary files** | Bounded size, cleanable | Place in appropriate area; handle unexpected deletion. |
| **Logs** | Usable for fault diagnosis | May write to standard streams for operations systems to collect; do not assume local log files exist. |

A simple design approach is letting the environment provide distinct locations for **configuration**, **persistent data**, and **temporary files**. The program validates and uses those locations per defined policy instead of hardcoding a single path.

### 4.3. Example: Writing a Report Without Leaving a Fake Complete File

Language-independent pseudocode:

~~~text
function publishReport(dataDirectory, report):
    requireDirectoryWritable(dataDirectory)
    temp = createUniqueTemporaryFile(inDirectory = dataDirectory)

    try:
        writeAll(temp, serialize(report))
        flushAndClose(temp)

        # Use only if the platform and file system
        # support replacement semantics matching requirements.
        replaceDestination(temp, joinPath(dataDirectory, "report.dat"))
    catch error:
        removeTemporaryFileIfPresent(temp)
        reportFailure(error)
~~~

In this example, the temporary file is placed in the same directory as the destination file to **increase the likelihood** of using an atomic replace mechanism on supported systems. However, **atomic replacement and durable writes are two different guarantees**. If the application needs safety against power loss or machine crashes, one must study the guarantees of the operation, file system, and data/metadata sync mechanisms on the specific platform.

Even checking whether a directory is writable only reflects state at one instant; the directory could change permissions or fill up right before the write operation. Errors must be handled directly during the write itself.

## 5. Assumptions About Networking

Networking enables a program to exchange data with other processes or external systems. An available network connection API **does not guarantee** the device has Internet connectivity, domain names resolve, the target host is ready, or requests are processed exactly once.

### 5.1. Separating the Layers of a Network Call

~~~text
Application wants to call a service
       |
       v
Identify target (domain / address / port)
       |
       v
Resolve name if needed
       |
       v
Establish connection or send packets
       |
       v
Authenticate and secure connection if protocol requires
       |
       v
Exchange data per application protocol
       |
       v
Interpret response / error / timeout
~~~

Each step has its own conditions. For instance, successful domain name resolution only confirms a resolution result at that moment; it does not prove the target machine is accepting connections. Establishing a connection successfully also does not guarantee business processing of the request will finish.

### 5.2. Common Assumptions

| Category | Assumption | Better Perspective |
| --- | --- | --- |
| **Reachability** | If the machine has a network interface, the service is reachable. | Networks can be isolated, unrouted to the destination, or blocked by policy. |
| **Names and addresses** | A domain name always returns one fixed address. | DNS results can change, return multiple addresses, and have cache TTLs. |
| **Connections** | An opened connection always stays open. | Connections can be dropped, rerouted, expire, or hit resource limits. |
| **Security** | Having a connection is secure enough. | Protocols may require TLS, server identity verification, and certificate checks. |
| **Timing** | Send/receive calls return promptly. | Timeouts and cancellation are needed; operations can be unusually slow. |
| **Outcome** | Timing out means the receiver never processed it. | The receiver may have completed processing while the response was lost in transit. |
| **Retries** | Resending a request is always safe. | Requests with side effects can execute repeatedly without deduplication mechanisms. |
| **Capacity** | Latency and bandwidth are stable. | Network congestion, packet loss, latency jitter, and rate limits can occur. |

In some environments, a program can only communicate through a **proxy**, platform APIs, or permitted interfaces; opening raw sockets directly may be restricted. The same application may use networking on a server yet lack corresponding permissions inside a sandbox.

### 5.3. Example: Calling a Service with Timeout and Retry Policy

~~~text
function fetchStatus(endpoint, deadline):
    attempts = 0

    while attempts < MAX_ATTEMPTS and timeRemaining(deadline) > 0:
        attempts = attempts + 1

        try:
            return sendReadOnlyRequest(
                endpoint,
                timeout = min(PER_ATTEMPT_TIMEOUT, timeRemaining(deadline))
            )
        catch transientNetworkError:
            if attempts == MAX_ATTEMPTS:
                break
            waitWithBackoffAndJitter(deadline)

    return UNAVAILABLE
~~~

This is pseudocode illustrating the idea of **bounding total duration, attempt count, and intervals between attempts**. The example uses a read-only request, assuming retries are allowed. For operations like creating an order or charging payment, idempotency keys, request IDs, or equivalent mechanisms must be designed per the service contract; do not retry blindly.

When the program receives an error, distinguish **unable to connect**, **authentication failure**, **service rejection**, **invalid response**, and **timeout**. These errors have different root causes and remedies.

## 6. Assumptions About Devices

Devices can be screens, keyboards, cameras, printers, sensors, storage drives, controllers, serial-port devices, or virtual devices. Programs usually access them through platform APIs, the OS, drivers, or an intermediary service.

**A device being physically present does not mean the process can use it.** Beyond connectivity, the program depends on drivers, permissions, protocols, readiness state, and the possibility of the device disconnecting mid-run.

| Assumption | Situation Breaking the Assumption | Appropriate Behavior |
| --- | --- | --- |
| Required device exists | Target machine has no camera or serial port | Detect capability; report missing feature or use simulation if appropriate. |
| Sufficient permissions | Browser prompts user for permission; process is restricted from access | Request/manage permissions via platform mechanisms; handle denial gracefully. |
| Device compatibility | Driver version or protocol mismatches | Verify capabilities and supported versions. |
| Device stays attached | USB or network device unplugged; endpoint reboots | Detect disconnection and determine when reconnection occurs. |
| I/O is always instant | Printer busy; sensor responds slowly | Use queues or timeouts where appropriate. |
| Results are always valid | Sensor sends corrupt data or out-of-range readings | Validate format, bounds, and data quality status. |

### Example: Temperature Monitoring Application

A temperature monitoring system may run in several contexts:

- **Embedded device:** reads sensor directly via driver or hardware bus.
- **Control computer:** fetches data from device over USB, serial port, or local network.
- **Test environment:** uses simulated data source without needing a physical sensor.

From a design standpoint, business logic can define an operation **readTemperature()** with a clear contract: measurement unit, read timestamp, valid range, error types, and timeout. The device-interaction layer handles how data is obtained in each environment.

~~~text
                 Temperature Alert Application
                              |
                      readTemperature()
                              |
                  +-----------+-----------+
                  |                       |
            Device Adapter         Simulation Adapter
                  |                       |
        Driver / Platform API          Test Data
                  |
            Physical Sensor
~~~

This design separates **business rules** from **how the environment supplies data**. It does not make device errors vanish; instead, it clarifies which errors the application must handle and enables testing without hardware.

In systems with real-time requirements, latency bounds and how devices report status must also be defined; checking average results alone is insufficient.

## 7. Assumptions About Background Services

A **background service** here is a component supporting the program's operation that does not necessarily belong to the same process. It may run on the same machine, in the OS environment, in another container, or on a remote server.

Common examples:

| Service / Capability | What the Application May Depend On | What Should Not Be Assumed |
| --- | --- | --- |
| **Name resolution** | Configured DNS resolver or naming service | That a separate DNS process must run on the machine; delivery mechanisms can vary. |
| **Clocks and time sync** | System clock with suitable accuracy | That system time is always exact or never jumps. |
| **Logging / monitoring** | Log/metric/trace collectors; reporting interfaces | That writing to a local file means it has already been collected and persisted durably. |
| **Process management** | Supervisor restarting the process when needed | That the runtime inside a process can restart itself after the process has died. |
| **Credential management** | Secret stores, token issuers, certificates, identity mechanisms | That secrets and certificates are always baked into application files. |
| **Data storage / messaging** | Shared databases, queues, caches | That a configured service is definitely ready to process requests. |
| **Scheduled jobs** | Application, OS, or platform schedulers | That scheduling a job and guaranteeing exactly-once execution are the same thing. |

### 7.1. Distinguishing Runtime Services from External Services

A runtime may include **internal job queues**, **task schedulers**, **memory managers**, or **error-handling mechanisms**. However, an **external database**, **DNS system**, **deployment orchestrator**, or **process supervisor service** is not automatically part of the runtime.

To describe accurately, clarify:

- Does the service run **inside or outside the process**?
- Is the service provided by the **runtime**, **library/framework**, **OS**, or **operations platform**?
- Who is responsible for **starting, configuring, authorizing, monitoring, and recovering** it?

This boundary matters during incident response. If an external service is not running, fixing the runtime's memory allocation logic will not resolve the root cause.

### 7.2. "Started" Differs from "Ready"

Suppose a request-handling service needs a database. The following sequence may occur:

~~~text
Application process created
       |
       v
Runtime finished initializing
       |
       v
Application reads configuration
       |
       v
Database not yet accepting connections
       |
       +--> Application not yet ready to serve
       |
       v
Connected, verified minimum requirements
       |
       v
Application reports ready
~~~

Depending on architecture, the application can actively wait for critical dependencies or temporarily serve features that do not need that dependency. One must define **what "ready" means** per business needs, avoiding equating it with the process simply being alive.

When a background service loses connectivity after readiness, the application still needs to handle failures right at the operation. For distributed systems, some requests may complete partially, duplicate, or require retrying per business rules.

### 7.3. The System Clock Case

The clock is also an easily overlooked environment dependency:

- **Wall clock time** serves timestamps, reports, certificates, and calendar events. It can be adjusted by the system.
- **Monotonic clock**, if provided by the platform with suitable semantics, is usually better suited for measuring durations and deadlines because it does not jump when wall time is adjusted.

One should not use differences in wall-clock time to infer how long an operation certainly took in every environment. Nor should one assume clocks on two machines are always strictly synchronized.

## 8. Same Program, Different Assumptions Across Environments

The environments below are merely **common patterns**, not absolute laws. Exact permissions and capabilities depend on deployment setup.

| Environment | File System | Network | Devices | Background Services |
| --- | --- | --- | --- | --- |
| **Desktop/personal app** | May have user folders and data areas; permissions vary by running user | May lose connection, pass through proxies or firewalls | Can access devices permitted by the system | Uses OS services or separately installed apps; do not assume always running |
| **Server service** | May have persistent disks and temp areas; must consider permissions and quotas | Depends on internal network, DNS, and other services | Usually does not rely on local interactive devices | May be monitored by a service manager |
| **Container** | Sees a filesystem per config; data may vanish when instance is replaced without suitable storage | Networking, DNS, and ports depend on config | Sees only explicitly granted devices | Other services have separate lifecycles and readiness states |
| **Browser / sandbox** | Typically via platform-controlled storage APIs and permission prompts | Has access policies and API limits | Usually requires explicit APIs and permissions | Restricted ability to manage system processes/services |
| **Embedded device** | May lack a full file system | May lack networking or use specialized protocols only | Peripherals are core components | Some mechanisms handled by firmware or real-time environment |

For instance, an application writing logs to an absolute path on a developer machine may fail when running in a container that only has write access to a specific area. Moving a program into a container **does not mean** automatically getting persistent storage or a DNS service working with the required configuration.

## 9. Turning Assumptions into a Deployment Contract

An **environment contract** clearly describes the conditions for a program to operate properly. It should document mandatory requirements, limits, and behavior when conditions cease to hold.

Example for a report-generating service:

| Dependency | Specific Requirement | Check Timing | On Failure |
| --- | --- | --- | --- |
| **Data directory** | Writable, enough space for configured max report size | At startup and on every write | Refuse report generation, preserve error info, avoid publishing partial files |
| **Data service** | Configured host/port, valid authentication | At readiness report and on each query | Return proper error or enter degraded state, do not return fake data |
| **Network** | Target service reachable under active network policy | Every time sending is needed | Enforce deadlines, appropriate retry count, and record cause |
| **Credential store** | Supplies credentials with least required privilege | When fetching/refreshing credentials | Do not log secrets; report error or pause dependent feature |
| **Log collector** | Accepts events per system policy | During execution | Have clear rules on log drops, buffering, and capacity limits |

A systematic checklist:

1. **List every interaction point with the environment:** opening files, writing files, network connections, device access, fetching credentials, using time, and calling background services.
2. **Classify dependencies as mandatory or optional:** lacking a mandatory dependency may mean the app should refuse work; lacking an optional capability may allow degraded operation.
3. **Identify the owner:** which party supplies, configures, authorizes, and operates that dependency.
4. **Define the usage contract:** names/paths, formats, permissions, limits, timeouts, ordering, consistency, and security requirements.
5. **Check at appropriate times:** catch config errors early, while also handling errors at each operation since state can change.
6. **Design error responses:** report errors clearly, close resources, stop, retry with bounds, fail over, or use fallbacks when business logic permits.
7. **Observe and test:** contextual logs, latency/error metrics, simulating lost permissions, network cuts, disk full, and device disconnection.

### 9.1. Capability Check Model at the Environment Boundary

~~~text
                     FUNCTIONAL REQUEST
                             |
                             v
                  Required capability exists?
                        /          \
                      No            Yes
                      |              |
             Mandatory or optional?  |
                /          \         |
          Mandatory     Optional     |
             |              |        |
      Report unavail-   Appropriate  |
       able / error     degraded mode|
                                     v
                           Execute operation
                                     |
                          +----------+---------+
                          |                    |
                       Success              Failure
                          |                    |
                    Process result     Classify error and
                                         apply policy
~~~

These checks **cannot eliminate** the case where a resource changes between check time and use time. For example, probing a device succeeds yet the device may be unplugged right afterward. Proper design always handles errors during the actual operation as well.

## 10. Synthesis Scenario: Moving a Program from Personal Machine to Server

A program originally runs via command on a personal machine:

~~~text
loadConfig("./settings.conf")
readRecords("./input.csv")
sendResults("report.example", port)
writeLog("./run.log")
~~~

*This is pseudocode illustrating environment dependencies, not syntax of any specific language.*

On the personal machine, the program works because the working directory contains the files, outbound networking is allowed, and the current directory is writable. When run in another deployment environment, four assumptions can break independently:

- Paths **./settings.conf** and **./input.csv** depend on working directory, file contents, and packaging mechanism.
- The name **report.example** depends on name resolution, network policy, target host, and connection protocol.
- Path **./run.log** depends on write permissions, disk space, and log collection strategy.
- If the program runs on a schedule, there are also assumptions about the scheduler, executing account permissions, and handling a failed run.

A more adaptable design lets the environment supply **input paths**, **service address**, **log destination**, and **execution policy**, then the program validates them and handles errors per dependency. When using external background services, clarify responsibility boundaries and their readiness states.

This change **does not necessarily require changing the record-processing algorithm**. What primarily changes is how environment dependencies are described and consumed.

## 11. Misconceptions to Avoid

**"Having a file system API means any path can be written."**  
The API only allows *requesting* the operation. Outcome is affected by permissions, quotas, storage type, and current state.

**"The machine has a network interface, meaning the Internet works."**  
Connectivity depends on name resolution, routing, policies, target host, and protocol. A network may exist only within a restricted zone.

**"Saw the device at startup, so it can always be read."**  
Devices can be unplugged, lose power, change state, or lose permissions. Errors must be handled on every operation.

**"Background service running on the same machine belongs to the runtime."**  
Process boundaries and ownership matter more than physical location. Services operated by the OS or platform still have independent lifecycles.

**"Alive process means the service is ready."**  
The application may be running yet missing database access, networking, config data, or mandatory resources.

**"Probing capabilities upfront is enough."**  
Upfront probing helps report errors early, yet cannot replace handling failures at the moment of use.

**"Whenever the network returns an error, just retry."**  
Retries can duplicate operations, amplify load, and cause processing timeouts. Retry only according to the operation's contract, with bounded duration and attempt counts.

## 12. Core Takeaways

A program's runtime operates **on top of environment layers that each have their own boundaries and limits**. File systems, networking, devices, and background services are not always-available capabilities merely because the program has started running.

To design software that can be deployed and operated reliably:

1. **State assumptions explicitly** about existence, permissions, semantics, limits, and lifecycle of each resource.
2. **Identify the responsible layer correctly**: application, runtime/libraries, OS/firmware, device, or out-of-process service.
3. **Validate and handle errors throughout runtime**, even when initial checks passed.
4. **Set fallback and observability policies** per business needs, rather than assuming all conditions will always remain true.

These principles apply across one-off CLI tools, server services, sandbox environments, and embedded programs, **independent of any specific programming language**.
