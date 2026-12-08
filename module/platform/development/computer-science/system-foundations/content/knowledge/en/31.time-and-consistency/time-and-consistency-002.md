# Skew, Drift, NTP Synchronization, and Limits of Physical Timestamps

One server logs an event at 10:00:00.120, and another server logs an event at 10:00:00.095. Can we conclude that the event on the second machine happened first? Not necessarily. The two machines may display different times because their clocks are skewed, network packets travel asymmetrically, or one machine just adjusted its clock. Even when both synchronize with a standard time source, accuracy still has limits.

On a single computer, time is used for scheduling, measuring timeouts, logging, certificate expiration, and recording file timestamps. In a distributed system, multiple machines need to coordinate events, yet each machine has its own oscillator and clock. Therefore, it is necessary to distinguish **wall-clock time** from **monotonic time**, understand **offset/skew** and **drift**, know how NTP estimates and adjusts clocks, and recognize that physical timestamps do not guarantee causal order on their own.

## Learning Objectives

After this lesson, you can:

1. Distinguish wall clocks from monotonic clocks, and choose the right type for timestamps or measuring time intervals.
2. Explain offset, clock skew, clock drift, frequency error, and uncertainty.
3. Describe how NTP exchanges four timestamps to estimate offset and round-trip delay.
4. Explain the roles of time servers, strata, sample filtering, and slew/step mechanisms.
5. Identify factors that prevent NTP from achieving absolute accuracy.
6. Explain why physical timestamps can collide, reverse order, or fail to reflect causality.
7. Choose an appropriate strategy among monotonic clocks, UTC timestamps, Lamport clocks, and vector clocks for different problems.

## 1. How Do Computers Measure Time?

### 1.1. Oscillators and Hardware Counters

A computer needs an oscillation source to generate ticks. A quartz crystal oscillator or similar clock source produces a signal with a nearly stable frequency. Hardware counters increment on ticks or via frequency dividers; the kernel reads and combines these counters to provide time to software.

Common time sources include:

- **RTC (Real-Time Clock):** a real-time clock, usually battery-backed to keep time when the machine is powered off. Firmware or the OS may read the RTC at boot.
- **TSC (Time Stamp Counter):** a CPU counter on x86 architectures; its characteristics and reliability depend on the CPU, platform, and operating mode.
- **HPET, ACPI PM timer, and other hardware timers:** counter sources with distinct resolutions and characteristics.
- **Timer interrupt / clock event:** mechanisms allowing the OS to schedule tasks by instant or interval.

The operating system typically does not need to read the RTC on every time query. It can use a monotonic counter source and maintain a time model in the kernel, updating it when synchronization or adjustments occur.

### 1.2. Resolution Does Not Equal Accuracy

Two easily confused concepts:

- **Resolution:** the smallest step an interface or counter can represent.
- **Accuracy:** how close the value is to the actual reference time.

An API may return timestamps in nanoseconds while the physical clock is only accurate within several milliseconds. Having many decimal digits does not mean every digit is accurate.

It is also helpful to distinguish:

- **Precision:** how close repeated measurements are to one another.
- **Accuracy:** how close a measurement is to the reference value.
- **Uncertainty:** the estimated error range for the result.

For example, a machine that is consistently 80 ms ahead of UTC yet very stable can have high precision and low accuracy. A machine oscillating fast and slow around UTC can have decent average accuracy but poor precision.

## 2. Two Important Clock Types in the Operating System

### 2.1. Wall Clock

A wall clock represents an instant on a timescale convertible to date, hours, minutes, and seconds—usually UTC or local time after applying a timezone. In Linux, the common interface is CLOCK_REALTIME; in many languages, functions returning Unix timestamps also rely on the wall clock.

Use a wall clock when you need to:

- Record the time of an event for human correlation with a calendar.
- Store data creation/update timestamps.
- Display date and time to users.
- Compare an instant against an appointment or scheduled deadline.
- Attach instants to logs or audit records.

The wall clock can be adjusted by NTP, an administrator, virtualization systems, or sync services. Therefore, it **can jump forward or backward**. For instance, if a clock is 2 seconds ahead of the reference and is corrected by stepping it back, a sequence of timestamps can decrease.

### 2.2. Monotonic Clock

A monotonic clock provides values that increase over time and are not reset by calendar date/time changes. It is appropriate for measuring time intervals and implementing timeouts.

Examples:

- Measuring how long a database query takes.
- Setting a 5-second deadline for a task.
- Measuring I/O wait time.
- Computing the execution time of a code block.
- Scheduling a retry after a wait interval.

In Linux, CLOCK_MONOTONIC is a common interface. It does not jump backward on wall-clock adjustments, though its rate may be slightly slewed to track a reference frequency. CLOCK_MONOTONIC typically does not count time while the system is suspended; CLOCK_BOOTTIME can be used when suspend duration must be included. On other platforms, API names and semantics may differ.

**Do not use a wall clock to measure elapsed time.** Suppose an application captures a start time of 10:00:00, and then the clock is stepped back 3 seconds. When capturing the end time, subtraction can yield a negative result even though the task ran normally. Using a monotonic clock avoids this error.

### 2.3. Quick Comparison

| Criterion | Wall clock | Monotonic clock |
| --- | --- | --- |
| Represents calendar date/time | Yes | No |
| Can be reset or jump backward | Yes | Does not step backward on normal calendar adjustments |
| Suitable for measuring elapsed time | Do not use | Yes |
| Suitable for log timestamps correlated with UTC | Yes | Not directly |
| Affected by frequency calibration | Possibly | May have frequency adjusted to maintain a steady rate |
| Used for relative timeouts/deadlines | Do not use | Yes |

### 2.4. Python Example: Measuring Runtime Correctly

Python provides `time.time()` for calendar time as a Unix timestamp and `time.monotonic()` for the monotonic clock. To measure intervals, use monotonic:

~~~python
import time

start = time.monotonic()
time.sleep(0.25)
elapsed = time.monotonic() - start

print(f"Elapsed: {elapsed:.3f} seconds")
print("Wall-clock timestamp:", time.time())
~~~

The `elapsed` result is close to 0.25 seconds, varying slightly due to scheduling and system load. The wall-clock timestamp is seconds since the platform's conventional epoch; it is not an interval-measuring clock.

If higher representation resolution is needed, Python provides `time.monotonic_ns()` and `time.time_ns()`. The nanosecond unit in the function name refers to the representation unit, not a guarantee of one-nanosecond physical accuracy.

## 3. Offset, Skew, and Drift

### 3.1. Offset: How Far Off Is the Clock?

Suppose at the same real instant, clock A reads 12:00:00.100 while clock B reads 12:00:00.160. The displayed difference is 60 ms. Subtracting A from B gives a relative offset of B with respect to A of +60 ms.

Relative to a reference source R, we can define:

\[
\text{offset}_A(t) = C_A(t) - C_R(t)
\]

Where \(C_A(t)\) is the time machine A displays at real instant t and \(C_R(t)\) is the reference time. A positive offset means clock A is ahead of the reference; a negative offset means it is behind.

In distributed systems, **clock skew** is commonly used to mean the difference between clocks or the discrepancy between two clocks at a given instant. Different texts occasionally use skew more broadly, so be clear whether you mean instantaneous difference or rate difference.

### 3.2. Drift: Clocks Running Gradually Fast or Slow Over Time

Physical clocks rely on imperfect oscillators. The actual frequency can deviate from the nominal frequency due to component tolerances, temperature, voltage, aging, and operating conditions. When a clock's rate differs from the reference rate, the offset changes over time; this phenomenon is **clock drift**.

If a clock runs 20 parts per million (20 ppm) faster than the reference, it accumulates roughly:

\[
20 \times 10^{-6} \times 3600\ \text{seconds}
= 0.072\ \text{seconds}
= 72\ \text{ms}
\]

in one hour if uncorrected and assuming constant frequency error.

With relative frequency error \(\rho\), the offset grows by approximately:

\[
\Delta t \approx \rho \times \Delta T
\]

For example, 50 ppm corresponds to about 50 microseconds per second, or 180 ms per hour.

### 3.3. Distinguishing the Terms

| Term | Question it answers | Example |
| --- | --- | --- |
| **Offset** | How far is the clock from the reference right now? | 12 ms ahead of UTC |
| **Clock skew** | How much do two clocks currently differ? | Clock A reads 10:00:00.010, B reads 10:00:00.025 |
| **Drift** | How does the clock's rate differ, causing the offset to change? | 15 ppm faster than reference |
| **Jitter** | How rapidly does offset/latency fluctuate across measurements? | Network latency varies between 2 and 12 ms |
| **Uncertainty** | Within what bounds are we unsure of the exact clock offset? | Estimated offset +3 ms, error ±2 ms |

Do not treat these terms as synonyms. A machine with a large offset but tiny drift can maintain a steady discrepancy for some time; a machine just set to the exact time but with large drift will quickly diverge again.

### 3.4. Why Do Clocks Drift?

Common causes include:

- Oscillator frequency deviation from its nominal value.
- Temperature changes altering oscillation characteristics.
- Unstable voltage and power conditions.
- Component aging and manufacturing quality.
- Virtualization platforms or hypervisors emulating/adjusting timers.
- Machine sleep, suspend, resume, or power-state transitions.
- CPU scheduling and system load affecting when an application observes the clock, even though the kernel's time source keeps running.

Drift is a natural property of physical clocks. NTP and other protocols estimate and reduce errors rather than turning all machines into one perfect shared physical clock.

## 4. How Does NTP Solve Clock Synchronization?

### 4.1. What Is NTP?

**Network Time Protocol (NTP)** is a protocol for synchronizing clocks over IP networks. Clients exchange packets with one or more time servers to estimate offset and transmission delay, then adjust the system clock according to the synchronization software's algorithm.

NTP typically uses UDP port 123. Systems can synchronize with internal servers, provider servers, enterprise network servers, or dedicated time sources such as GPS/PPS.

NTP does not simply ask a server "what time is it?" and set the clock to the returned value. Doing so would introduce packet transmission time as error. NTP uses multiple timestamps to estimate path delay effects.

### 4.2. Four Timestamps of One Exchange

In a basic NTP exchange, there are four timestamps:

- \(T_1\): client sends request.
- \(T_2\): server receives request.
- \(T_3\): server sends reply.
- \(T_4\): client receives reply.

~~~text
Client                                      Server
  |                                            |
  | T1: send request ------------------------->|
  |                                            | T2: receive request
  |                                            | process
  |<------------------------- T3: send reply   |
  | T4: receive reply                          |
  |                                            |
~~~

Assuming client and server clocks run on nearly the same timescale, but the server is offset from the client by \(\theta\), NTP estimates the offset:

\[
\theta \approx
\frac{(T_2-T_1)+(T_3-T_4)}{2}
\]

And estimates the round-trip delay:

\[
\delta \approx
(T_4-T_1)-(T_3-T_2)
\]

Where:

- \(T_2-T_1\) includes the client-to-server transit time plus the offset effect.
- \(T_3-T_4\) reflects the server-to-client direction with opposite sign.
- \(T_3-T_2\) is the server's request processing time.
- The remainder of the round trip estimates total two-way propagation delay.

The offset formula here uses the **server minus client** sign convention. With the opposite sign convention, the expression flips sign. When implementing or reading tools, know which direction the library or tool defines as offset.

### 4.3. Numerical Example

Suppose four timestamps are expressed on the same timescale:

- \(T_1 = 100.000\) s
- \(T_2 = 100.030\) s
- \(T_3 = 100.031\) s
- \(T_4 = 100.051\) s

Estimated server offset relative to client:

\[
\theta =
\frac{(100.030-100.000)+(100.031-100.051)}{2}
=\frac{0.030-0.020}{2}
=0.005\ \text{s}
\]

The server is estimated to be about 5 ms ahead of the client.

Round-trip delay:

\[
\delta =
(100.051-100.000)-(100.031-100.030)
=0.051-0.001
=0.050\ \text{s}
\]

Estimated two-way delay is 50 ms. From this single exchange alone, NTP cannot determine the exact outbound and inbound delays if the network is asymmetric.

### 4.4. Symmetry Assumption and Path Error

The offset formula relies on the assumption that client-to-server delay roughly equals server-to-client delay. If one direction takes 5 ms and the other takes 35 ms, the offset error can be roughly half the difference, depending on conventions and measurement conditions.

Contributing factors:

- Asymmetric routing between the two directions.
- Network queuing, congestion, and bufferbloat.
- Wi-Fi or cellular networks with high jitter.
- Slow server response handling or inaccurate software/hardware-layer timestamping.
- Virtualization and OS scheduling delaying send/receive timestamping.
- Packet loss requiring retransmission.

Consequently, NTP collects multiple samples, evaluates delay and consistency, filters out outliers, and combines multiple time sources rather than trusting a single packet.

## 5. Stratum and NTP Hierarchy

NTP organizes time sources into a hierarchy called **stratum**:

| Stratum | General meaning |
| --- | --- |
| **Stratum 0** | Reference time sources such as atomic clocks, GPS, or PPS sources; usually not ordinary NTP servers |
| **Stratum 1** | NTP servers directly connected to a reference source |
| **Stratum 2** | Servers synchronizing with one or more stratum 1 servers |
| **Stratum 3 and above** | Subsequent tiers in the synchronization hierarchy |

Stratum indicates hierarchical distance from a reference source in the NTP model, **not a complete measure of accuracy**. A stratum 2 server over a stable path can yield a better estimate than a stratum 1 server with a faulty reference or poor connectivity. You must also inspect offset, delay, dispersion, jitter, source selection status, and origin reliability.

A machine can synchronize with multiple sources to compare them and detect faulty clocks ("falsetickers"). NTP software selects suitable sources algorithmically rather than mechanically picking the lowest stratum.

### 5.1. NTP Client, Server, and Peer

- **Client:** sends requests and synchronizes with time sources.
- **Server:** provides time to other clients; servers themselves typically synchronize with upstream sources.
- **Peer:** two machines can exchange time information symmetrically in certain configurations.

In enterprise networks, internal time servers can synchronize with external sources, and internal workstations and servers synchronize with them. This reduces external connections and centralizes time policy management.

## 6. How Does NTP Adjust the Clock?

### 6.1. Step and Slew

When an offset is detected, synchronization software decides how to adjust:

- **Step:** jumps the clock immediately to the new time. This fixes large offsets quickly, but can make the wall clock jump forward or backward.
- **Slew:** adjusts the clock rate slightly faster or slower over a period so the offset gradually shrinks. This avoids sudden jumps, though convergence takes longer.

For example, if the clock is 200 ms behind:

- Stepping immediately advances the wall clock by about 200 ms.
- Slewing runs the clock slightly faster than the reference for a period until the discrepancy is eliminated.

Policy depends on the sync software, offset magnitude, and configuration. Daemons such as `chronyd` or `ntpd` have their own step thresholds and operating rules. Do not assume all NTP clients handle offsets identically.

### 6.2. Why Can Slewing Be Better for Applications?

If the wall clock steps backward, applications can experience issues such as:

- Decreasing timestamps appearing in logs.
- Wall-clock-based timers stretching or expiring unexpectedly.
- Incorrect deadline or expiration comparisons.
- Monitoring systems observing non-monotonic time series.

Slewing reduces the likelihood of jumps, but does not eliminate all timing issues. It slightly alters the clock rate during the adjustment window. Elapsed time measurements should still use a monotonic clock.

### 6.3. NTP Does Not Mean Instant Synchronization

A newly booted machine may not yet have enough samples to determine a reliable offset. The network may not be ready, DNS may not be working, or time sources may be unreachable. The system may start with the RTC or an estimated time, then adjust once sources become reachable.

Systems requiring accurate timestamps from the very start can use a calibrated RTC, hardware time sources, GPS/PPS, PTP, or specialized startup procedures. Required accuracy must be defined by the application.

## 7. NTP, SNTP, and PTP

NTP has multiple versions and profiles. **SNTP (Simple Network Time Protocol)** uses a basic packet format and exchange compatible with NTP, but implements a simpler algorithm, typically intended for devices with less demanding synchronization needs.

**PTP (Precision Time Protocol, IEEE 1588)** is designed for high-precision network time synchronization, especially when network devices and NICs support hardware timestamping. PTP is commonly used in industrial automation, telecommunications, finance, or measurement systems requiring high precision.

| Characteristic | NTP | PTP |
| --- | --- | --- |
| Typical goal | General-purpose time synchronization over IP networks | High-precision synchronization within a managed network domain |
| Timestamping mechanism | Can use software or hardware timestamps depending on platform | Typically leverages hardware timestamping in NICs/switches when high precision is needed |
| Practical accuracy | Millisecond-level or better depending on network, source, and config | Can achieve microsecond-level or better in appropriately designed networks |
| Deployment | Widespread on servers, workstations, and the Internet | Requires more specialized infrastructure and configuration |
| Limitations | Asymmetric latency, jitter, and reference source quality | Depends on topology, supported hardware, boundary/transparent clock config, and sync domain |

There is no single fixed accuracy number for every NTP or PTP setup. Accuracy depends on reference sources, network paths, hardware/software timestamping, device load, and evaluation methodology.

## 8. Leap Seconds, UTC, and System Time

### 8.1. UTC and Unix Timestamps

UTC is the standard timescale widely used to represent global instants. Operating systems typically represent wall-clock time as seconds since an epoch, such as the Unix epoch starting at `1970-01-01 00:00:00 UTC` under POSIX time conventions.

Unix timestamps do not perfectly represent every detail of UTC. Leap second rules and time mapping depend on the platform. Some systems represent, repeat, skip, or smear leap-second intervals according to their own policies.

### 8.2. Leap Seconds

Because Earth's rotation is not perfectly uniform relative to atomic time, UTC has historically been adjusted by inserting leap seconds to keep it within specified bounds of astronomical time. Handling a leap second can require special system clock adjustments.

Implementations may include:

- Inserting the leap second via OS-supported mechanisms.
- Repeating or handling a second according to OS semantics.
- **Leap smear:** spreading the adjustment across a window of time to avoid a sudden jump, according to provider policy.

If machines use time sources with different smear policies, their timestamps can diverge during the smear window. Do not mix time sources with unknown leap-second policies in systems requiring high accuracy.

### 8.3. Timezones Are Not Clock Synchronization

UTC is the reference timescale; a timezone is a rule for converting an instant to local time for display. Setting the timezone to `Asia/Ho_Chi_Minh` does not make the physical clock more accurate. It only changes how instants are interpreted/displayed.

A log stored in UTC can be rendered in local time. For multi-region systems, storing UTC timestamps generally avoids confusion from timezones and Daylight Saving Time (DST) transitions in certain countries. When local schedules matter, also store the timezone identifier or appropriate calendar rules.

## 9. Limits of Physical Timestamps in Distributed Systems

### 9.1. Good Synchronization Does Not Create a Perfect Global Clock

Suppose two machines both synchronize via NTP and each has a maximum error of 5 ms relative to the reference source. The difference between the two machines can reach roughly 10 ms if one is 5 ms fast and the other is 5 ms slow, not counting reference errors and measurement conditions.

If event A occurs on machine 1 at timestamp 10:00:00.004 and event B on machine 2 at 10:00:00.008, you cannot be certain B happened after A if the gap is smaller than the combined uncertainty. The two events could be concurrent, or A could actually have happened after B while machine 1's clock was running behind.

Thus, physical timestamps generally support **approximating instants**, not proving event ordering in all cases.

### 9.2. Timestamps Can Collide or Reverse Order

Common scenarios:

- Two distinct events are recorded within the same timestamp resolution unit.
- The wall clock steps backward after synchronization.
- One machine has different drift from another.
- Logs are collected from multiple machines and arrive at storage in network arrival order rather than occurrence order.
- Virtual clocks are adjusted during VM migration across hosts or resume.
- Events are timestamped at different layers: send time, receive time, processing time, or commit time.

Two records having the same timestamp does not mean they are the same event. Increasing timestamps do not mean the later event causally depends on the earlier one.

### 9.3. Chronological Order and Causality Are Different

In distributed systems, **causality** describes which event can influence another. For example:

1. Machine A creates a request.
2. A sends a message to B.
3. B receives the message.
4. B processes it and returns a result.

The send event causally precedes the receive event, regardless of what the two machines' physical clocks display. However, two independent events on two machines may have no causal relationship; they are called **concurrent events** in the causal model.

Close UTC timestamps do not establish causality by themselves. To track logical ordering, you need protocol metadata or logical clock mechanisms.

## 10. Logical Clocks: Lamport and Vector Clocks

### 10.1. Lamport Clock

A **Lamport logical clock** assigns a logical counter to events. It does not represent real time, but guarantees an ordering property:

If event A causally happens before B, then:

\[
L(A) < L(B)
\]

Basic rules:

1. Each process maintains a counter \(L\), initialized to 0.
2. Before each local event, increment \(L := L+1\).
3. When sending a message, attach the value \(L\).
4. When receiving a message with timestamp \(t\), update \(L := \max(L,t)+1\).

Example:

~~~text
Process A                     Process B
L=0                           L=0
event a: L=1
send m, timestamp=1  -------->
                              receive m: L=max(0,1)+1=2
                              event b: L=3
~~~

A Lamport clock preserves causal order in the required direction: if A happens before B, then L(A) is less than L(B). The converse does not always hold: L(A) < L(B) does not prove A is causally related to B. Two independent events can still receive different Lamport values.

If you need a total order to sort logs, you can pair the Lamport timestamp with a process identifier as a tie-breaker, though that order is a sorting convention and does not make independent events causally related.

### 10.2. Vector Clock

A **vector clock** stores a vector of counters, each component representing the logical progress of a process (or group of processes). When a process generates an event, it increments its own component; when receiving a message, it merges vectors by taking the element-wise maximum and then increments its own counter.

For two vectors \(V_a\) and \(V_b\):

- \(V_a < V_b\) if every component of \(V_a\) is less than or equal to the corresponding component of \(V_b\), and at least one component is strictly smaller.
- If \(V_a < V_b\), the event corresponding to \(V_a\) is determined to happen before event \(V_b\) according to the causality tracked by the vector clock.
- If neither vector is less than the other, the two events are concurrent according to the modeled causal information.

Example:

\[
V_a=(2,1), \qquad V_b=(2,3)
\]

We have \(V_a < V_b\), so a precedes b in the relation represented by the vector clock.

Conversely:

\[
V_c=(3,1), \qquad V_d=(2,2)
\]

Neither vector is less than the other; they have no before/after relation derivable from the vectors, so they are considered concurrent in the model.

Vector clocks carry richer causal information than Lamport clocks, at the cost of memory and message overhead growing with the number of tracked processes or identifiers. Large systems may use variants, epochs, compact causal contexts, or specialized mechanisms.

### 10.3. Comparing Physical Clocks and Logical Clocks

| Mechanism | Question it answers | What it cannot solve |
| --- | --- | --- |
| Wall clock / UTC | Approximately what calendar instant did the event occur? | Does not guarantee causal order across machines |
| Monotonic clock | How long did an interval last within the same clock domain? | Cannot be used directly to compare instants across machines |
| Lamport clock | Is there a logical order consistent with causality? | Cannot reliably detect every pair of concurrent events from timestamps alone |
| Vector clock | Do two events have a before/after relationship or are they concurrent given tracked message history? | Does not provide UTC time and carries metadata overhead |

In practice, systems combine multiple types: UTC timestamps for logs and audits, monotonic clocks for timeouts/latency measurement, and Lamport or vector clocks for logical ordering and conflict detection.

## 11. Practical Time Synchronization: Observation and Configuration

### 11.1. Checking Status on Linux

The commands below can inspect synchronization configuration and status, depending on the distribution:

~~~sh
# View system time, RTC, timezone, and sync status
timedatectl status

# If the system uses chrony:
chronyc tracking
chronyc sources -v

# If using systemd-timesyncd:
timedatectl timesync-status

# Inspect time-related messages in kernel logs (varies by system)
dmesg | grep -i -E 'clock|time'
~~~

Some commands will not exist if the corresponding service is not installed or used. `chrony`, `ntpd`, and `systemd-timesyncd` are different software choices; do not run multiple daemons simultaneously managing the same clock unless a supported coordination setup is configured.

### 11.2. Reading `chrony` Output Conceptually

`chronyc tracking` can display information such as:

- **Reference ID:** the currently selected time source.
- **Stratum:** hierarchical tier of the source.
- **System time:** estimated offset between the system clock and the source.
- **Last offset:** estimated offset at the most recent update.
- **RMS offset:** statistical root-mean-square offset tracked by chrony.
- **Frequency:** estimated frequency error chrony is compensating for.
- **Root delay / root dispersion:** accumulated delay and error dispersion back to the root source.

Field names and detailed interpretations may vary across versions. These values are estimates produced by the synchronization software, not zero-error absolute measurements.

### 11.3. Checking Sync Does Not Mean Arbitrarily Changing the Time

In production environments, NTP configuration affects logs, certificates, authentication, databases, and event correlation. Before changing time sources or step/slew policies, know which daemon a machine uses, which sources are permitted, and whether the system has specific accuracy requirements.

For internal servers, use stable time sources and uniform policies across machines. In distributed clusters, tracking offset and uncertainty matters more than checking a single "synchronized" flag.

## 12. Designing Applications Without Depending on Perfect Clocks

### 12.1. Use the Right Clock for the Right Job

| Need | Recommended | Reason |
| --- | --- | --- |
| Measure function execution time | Monotonic clock | Subtraction is not broken by wall-clock jumps |
| 3-second timeout | Monotonic-clock deadline | Avoids timeouts stretching or shortening due to calendar adjustments |
| Record record creation instant | UTC wall clock | Can be correlated across systems and calendars |
| Display local time | UTC timestamp + timezone rules | Separates the instant from display rules |
| Order causally related events | Sequence number, Lamport/vector clock, or appropriate log offset | Captures logical relationships rather than inferring from physical time |
| Correlate events across machines | UTC timestamp plus uncertainty/host ID/request ID | Provides estimated instant and source context |

### 12.2. Timeouts Should Use Monotonic Deadlines

A common bug is computing an expiration time using the wall clock, then checking whether current wall time has passed it. If the clock steps backward, the timeout can stretch; if stepped forward, it can expire prematurely.

A better approach is capturing a monotonic deadline at the start:

~~~python
import time

timeout_seconds = 5.0
deadline = time.monotonic() + timeout_seconds

while True:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        print("Timeout")
        break

    # Wait for an event up to remaining seconds.
    # In real applications, pass remaining to socket/select/event wait.
    time.sleep(min(0.1, remaining))
~~~

In asynchronous systems, use the runtime's timeout/deadline APIs if they are backed by a monotonic clock. Avoid recomputing timeouts from the wall clock on every iteration.

### 12.3. Logs Should Include Additional Context

UTC timestamps are useful, but investigating distributed systems works much better if you also log:

- Host/service/instance ID.
- Request ID or trace ID.
- Sequence number or log offset.
- Relative monotonic time within the same process when measuring duration.
- Time source and sync state if accuracy is a business requirement.
- Receive time, processing start time, and completion time when distinguishing phases.

For instance, a log record might include a UTC timestamp, instance ID, request ID, and elapsed duration. When aggregating across machines, trace IDs and send/receive relationships reconstruct flows far better than sorting timestamps alone.

### 12.4. Do Not Use Timestamps as Unique Counters

If multiple clients create records within the same millisecond, timestamps can collide. If clocks are adjusted, timestamps can go backward. If multiple machines write to a table, timestamps do not establish a reliable global order.

Depending on the problem, you can use:

- Independently generated unique IDs (UUIDs or structured IDs).
- Sequence numbers issued by an authoritative source.
- Monotonically increasing offsets in a log or partition.
- Lamport/vector clocks to express logical relationships.
- Database commit/transaction mechanisms when business ordering is required.

Timestamps remain valuable for time-range queries, trend analysis, and operational support. Just avoid treating them as sole proof of causal order.

## 13. Case Studies

### Case A: Log on Machine B Appears Earlier Than Machine A

**Observation:** A sends a request at 12:00:00.100 according to A's log. B records receiving the request at 12:00:00.085 according to B's log. Did B receive the request before A sent it?

**Analysis:** No. If B's clock is 30 ms behind A's, the receive timestamp on B can be smaller than the send timestamp on A even though causality requires send before receive.

**Resolution:** check the offset/uncertainty of both machines, use request ID/trace ID to correlate events, and rely on send/receive relationships. Never infer order from standalone timestamps.

### Case B: Task Reports Negative Execution Duration

**Observation:** A program reads the wall clock before and after an API call. The subtraction yields -1.8 seconds.

**Analysis:** The wall clock may have stepped backward while the task ran. The API call may still have completed normally.

**Resolution:** measure elapsed time with a monotonic clock; use wall clocks only to record calendar instants.

### Case C: Two Machines Both Report "NTP Synchronized" Yet Still Differ

**Observation:** Both machines report synchronized status, yet their timestamps differ by 8 ms.

**Analysis:** "Synchronized" only indicates that the sync software has a source and status meeting its configured thresholds/policies. Asymmetric delays, source errors, jitter, and uncertainty still exist.

**Resolution:** inspect offset, delay, dispersion, selected sources, and network paths; determine whether the application actually needs sub-8 ms precision. If higher accuracy is required, consider PTP, hardware timestamping, and suitable network infrastructure.

### Case D: Newer Timestamp Update Gets Overwritten

**Observation:** Two services read the same record version, edit concurrently, and write back. The service with the larger timestamp writes first, while older data arrives later due to slow network transit.

**Analysis:** Timestamps generated by two clocks do not define commit order. An older write can arrive at the database after a newer write and overwrite it.

**Resolution:** use optimistic concurrency/version numbers, compare-and-swap, transactions, or sequences managed by an authoritative source. Do not rely solely on client timestamps to resolve conflicts.

## 14. Self-Check Exercises

### Exercise 1: Choosing a Clock Type

You need to measure how long a function runs around 400 ms. Should you use a wall clock or a monotonic clock? Why?

**Hint:** Use a monotonic clock because the goal is measuring elapsed time, not calendar instants. A wall clock can step or change due to synchronization.

### Exercise 2: Computing Drift

A clock runs 30 ppm faster than the reference. If uncorrected for 2 hours, approximately how much does the offset grow?

**Hint:**

\[
30 \times 10^{-6} \times 7200\ \text{s}
= 0.216\ \text{s}
= 216\ \text{ms}
\]

This is an estimate assuming the frequency error remains constant.

### Exercise 3: Computing NTP Offset

An exchange has T1=10.000 s, T2=10.018 s, T3=10.019 s, T4=10.041 s. What is the server offset relative to the client?

**Hint:**

\[
\theta = \frac{(10.018-10.000)+(10.019-10.041)}{2}
=\frac{0.018-0.022}{2}
=-0.002\ \text{s}
\]

The server is estimated to be about 2 ms behind the client under the sign convention used.

### Exercise 4: Does NTP Prove Causality?

Machine A logs event X at 09:00:00.010; machine B logs event Y at 09:00:00.015. Can you conclude X happened before Y?

**Hint:** Only if uncertainty bounds are known to be small enough and matching business/causal relationships exist. Standalone physical timestamps do not prove causality; message traces, sequences, or logical clocks are needed.

### Exercise 5: Lamport Clock

Process A has L=4 and sends a message carrying timestamp 5. Process B currently has L=2 when it receives the message. What does B update L to under Lamport's rules?

**Hint:**

\[
L_B := \max(2,5)+1=6
\]

The receive event gets timestamp 6, greater than the send event's timestamp.

### Exercise 6: Vector Clock

Two vectors are A=(3,1,2) and B=(3,2,2). What is their relationship?

**Hint:** A is component-wise less than or equal to B and strictly smaller in the second component, so A precedes B according to the causal relationship represented by the vector clock. If each vector had increments at different positions, they could be incomparable, indicating concurrency.

### Exercise 7: Choosing Timing Fields for Logs

A service has 20 instances across multiple machines and needs to find slow requests and reconstruct execution flows. What fields should be logged besides UTC timestamps?

**Hint:** Request/trace ID, instance ID, receive/start/end times, monotonic elapsed duration, sequence or span relationships, and sync status/uncertainty when needed. Timestamps help calendar-based searching; traces express relationships among steps.

## 15. Core Glossary

| Term | Meaning |
| --- | --- |
| **Wall clock** | Clock representing calendar instants; can be adjusted |
| **Monotonic clock** | Monotonically increasing clock suitable for intervals and timeouts |
| **RTC** | Real-Time Clock capable of keeping time while powered off |
| **Resolution** | Smallest representable step of a clock/API |
| **Accuracy / precision** | Closeness to reference value / closeness among repeated measurements |
| **Offset** | Time discrepancy between a clock and a reference source |
| **Clock skew** | Difference between clocks at a given instant |
| **Clock drift** | Rate discrepancy causing offset to change over time |
| **Jitter** | Fluctuation in delay or offset across measurements |
| **Uncertainty** | Estimated error bound of a time reading |
| **NTP / SNTP** | Network Time Protocol / simpler protocol variant |
| **Stratum** | Hierarchical tier of a time source in the NTP model |
| **Slew / step** | Gradual rate adjustment / jumping the clock |
| **UTC / Unix timestamp** | Standard timescale / seconds since epoch per POSIX convention |
| **Leap second / smear** | Intercalary second / spreading adjustment over an interval |
| **PTP** | Precision Time Protocol for high-accuracy sync on suitable networks |
| **Lamport clock** | Logical clock preserving causal order in one direction |
| **Vector clock** | Logical clock using vectors to distinguish before/after and concurrent events |
| **Causality** | Relationship where one event can influence another |

When designing a system, choose a clock according to the question you need to answer: **at what calendar instant did it occur, how long did an operation last, or which event causally precedes another?** Wall clocks and NTP keep machines close to a shared timescale; monotonic clocks measure intervals stably within one clock domain; Lamport/vector clocks describe logical order. Combining these mechanisms properly makes logs more trustworthy, timeouts more accurate, and prevents false inferences about event ordering in distributed systems.
