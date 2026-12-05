# MemoryNotificationInfo and Memory Usage Thresholds

## 1. What Are Memory Threshold Notifications Used For?

The JVM can emit a notification when the usage of a memory pool exceeds a configured threshold. Applications register a listener on MemoryMXBean, receive the notification, and read detailed data via `MemoryNotificationInfo`.

This mechanism helps the application or monitoring system react early when heap/pool usage approaches its limit, such as recording an alert, shedding load, rejecting new work, or collecting diagnostics.

A notification is only an observation signal. It does not automatically limit the heap, does not free objects, and does not replace garbage collection. The application still needs to design a reaction policy and monitor metrics periodically.

The code snippets are focused on the API being explained. When assembling a complete class, add the corresponding imports from `java.lang.management.*`, `javax.management.*`, `javax.management.openmbean.CompositeData`, `java.util.*`, and application packages containing `report...`/`configure...` functions.

## 2. Roles of MemoryPoolMXBean and MemoryMXBean

The two types of MXBeans have different responsibilities:

| MXBean | Responsibility |
| --- | --- |
| `MemoryPoolMXBean` | Provides pool usage and configures thresholds |
| `MemoryMXBean` | Emits memory notifications for the JVM |
| `MemoryNotificationInfo` | Describes pool, usage, and threshold exceedance count at notification |
| `NotificationEmitter` | API for registering and removing NotificationListeners |

Thresholds are set on each `MemoryPoolMXBean`. Notifications are emitted through the JVM's memory management notification emitter, typically obtained from `ManagementFactory.getMemoryMXBean()`.

There is no single threshold applying to the entire heap. Each pool has its own support capabilities and threshold.

## 3. Two Threshold Types Have Different Semantics

JMX defines two types of memory thresholds:

- Usage threshold: checks the current usage of a memory pool.
- Collection usage threshold: checks the usage of a pool after an applicable garbage collection.

| Type | Inspected data | When checked |
| --- | --- | --- |
| Usage threshold | `MemoryPoolMXBean.getUsage()` | When the implementation updates pool usage |
| Collection usage threshold | `MemoryPoolMXBean.getCollectionUsage()` | After a collection updates post-GC usage |

Not every pool supports both types. You must call the `is...ThresholdSupported()` functions before configuring.

## 4. Usage Threshold Is a Threshold on Current Usage

The usage threshold is set with `setUsageThreshold(long)`. The value is an absolute number of bytes, not a percentage.

When pool usage exceeds the threshold, the JVM can emit a notification of type `MEMORY_THRESHOLD_EXCEEDED`. The pool provides:

- `isUsageThresholdSupported()`: whether it is supported.
- `getUsageThreshold()`: current threshold.
- `setUsageThreshold(long)`: sets the threshold.
- `getUsageThresholdCount()`: number of times the usage threshold has been exceeded for the pool.

Threshold checking depends on how the implementation updates usage. Do not treat notifications as events for every object allocation or as a byte-exact meter.

## 5. Collection Usage Threshold Is a Post-GC Threshold

The collection usage threshold is based on the usage remaining after the most recent garbage collection relevant to the pool. It is useful for detecting when memory retained after GC remains high.

The APIs:

- `isCollectionUsageThresholdSupported()`.
- `getCollectionUsageThreshold()`.
- `setCollectionUsageThreshold(long)`.
- `getCollectionUsageThresholdCount()`.
- `getCollectionUsage()`.

When collection usage exceeds the threshold, the JVM can emit a notification of type `MEMORY_COLLECTION_THRESHOLD_EXCEEDED`.

This threshold is not checked on every allocation. It depends on collection cycles and supporting pools. If GC has not occurred, a collection threshold notification may not appear even if current usage is high.

## 6. Check Pool Threshold Support Before Setting

Do not call setters blindly. Some pools do not support a usage threshold or collection usage threshold; the setter may throw `UnsupportedOperationException`.

~~~java
for (MemoryPoolMXBean pool :
        ManagementFactory.getMemoryPoolMXBeans()) {
    if (pool.isUsageThresholdSupported()) {
        System.out.println(
                pool.getName() + " supports usage threshold");
    }

    if (pool.isCollectionUsageThresholdSupported()) {
        System.out.println(
                pool.getName() + " supports collection threshold");
    }
}
~~~

Pool names and support capabilities depend on the JVM/collector. Do not hard-code that a pool with a specific name always exists or always supports thresholds.

## 7. Thresholds Use Byte Units and Must Be Valid

Setters accept a byte count. The threshold value must be positive; invalid values can cause `IllegalArgumentException`. If the pool does not support that threshold type, the setter can cause `UnsupportedOperationException`.

When maximum usage is defined, the threshold must lie within the limit accepted by the pool. `MemoryUsage.getMax()` can equal `-1` when undefined; do not turn that value into zero yourself.

Example of checking before setting:

~~~java
static void setUsageThresholdIfSupported(
        MemoryPoolMXBean pool, long thresholdBytes) {
    if (!pool.isUsageThresholdSupported()) {
        return;
    }
    if (thresholdBytes <= 0L) {
        throw new IllegalArgumentException("threshold must be positive");
    }

    MemoryUsage usage = pool.getUsage();
    long max = usage == null ? -1L : usage.getMax();
    if (max >= 0L && thresholdBytes > max) {
        throw new IllegalArgumentException(
                "threshold exceeds the pool maximum");
    }

    pool.setUsageThreshold(thresholdBytes);
}
~~~

This is a helper checking common conditions; the provider remains responsible for determining exactly which thresholds are accepted.

## 8. Choosing a Threshold from Max When Max Is Known

A policy can place an alert at a percentage of maximum pool usage. For example, 80% of max:

~~~java
static long thresholdAtEightyPercent(MemoryPoolMXBean pool) {
    MemoryUsage usage = pool.getUsage();
    if (usage == null || usage.getMax() <= 0L) {
        return -1L; // Chưa đủ thông tin để tính threshold tự động.
    }

    long max = usage.getMax();
    return max - max / 5L;
}
~~~

The returned value is absolute bytes to pass to the setter. If max is undefined or non-positive, use an explicitly configured threshold or polling only; do not infer max from committed.

An 80% threshold is only an example. Choose a ratio based on headroom, allocation rate, reaction time, and workload characteristics. Do not use one universal ratio for all applications.

## 9. Configuring the Collection Usage Threshold

The collection usage threshold is also an absolute number of bytes. Check support first, then check pool state and maximum if available:

~~~java
static void setCollectionThresholdIfSupported(
        MemoryPoolMXBean pool, long thresholdBytes) {
    if (!pool.isCollectionUsageThresholdSupported()) {
        return;
    }
    if (thresholdBytes <= 0L) {
        throw new IllegalArgumentException("threshold must be positive");
    }

    MemoryUsage usage = pool.getCollectionUsage();
    long max = usage == null ? -1L : usage.getMax();
    if (max >= 0L && thresholdBytes > max) {
        throw new IllegalArgumentException(
                "threshold exceeds the pool maximum");
    }

    pool.setCollectionUsageThreshold(thresholdBytes);
}
~~~

Some pools may not have useful collection usage until GC updates them. If usage is null or max is undefined, apply an explicit configuration and handle provider errors instead of assuming data is present.

## 10. Notification Types Are Identified by Constants

`MemoryNotificationInfo` defines two notification types:

| Constant | Type value | Meaning |
| --- | --- | --- |
| `MEMORY_THRESHOLD_EXCEEDED` | `java.management.memory.threshold.exceeded` | Usage threshold exceeded |
| `MEMORY_COLLECTION_THRESHOLD_EXCEEDED` | `java.management.memory.collection.threshold.exceeded` | Collection usage threshold exceeded |

Compare `Notification.getType()` against API constants instead of manually typing type strings in multiple places. Constants avoid typos and clarify event types.

A notification only tells you that a threshold was exceeded on one pool. It does not mean the entire JVM is out of heap or definitely about to crash.

## 11. What Data Does MemoryNotificationInfo Contain?

`MemoryNotificationInfo` provides three primary fields:

- `getPoolName()`: name of the memory pool that originated the notification.
- `getUsage()`: MemoryUsage recorded at the time the notification was created.
- `getCount()`: number of times the corresponding threshold had been exceeded for the pool at that time.

Usage includes the fields `init`, `used`, `committed`, and `max`. Fields may carry `-1` if undefined under the MemoryUsage contract.

Do not treat `getUsage()` as the current usage at the moment the listener processes the callback. The callback may be processed with delay; if a current snapshot is needed, re-read `MemoryPoolMXBean.getUsage()` or `getCollectionUsage()` after receiving the notification.

## 12. Notification userData Is Packaged as CompositeData

Emitted notifications have `userData` containing the Open MBean representation of MemoryNotificationInfo, typically `CompositeData`.

Convert using the factory method:

~~~java
Object userData = notification.getUserData();
if (userData instanceof CompositeData) {
    MemoryNotificationInfo info =
            MemoryNotificationInfo.from((CompositeData) userData);
}
~~~

Check the type before casting. If a notification comes from another MBean server, provider, or incompatible version, userData may not have the shape the application expects. Handle conversion errors instead of letting the listener die unexpectedly.

## 13. Registering a NotificationListener on MemoryMXBean

MemoryMXBean emits notifications via the platform implementation's NotificationEmitter. A listener can be registered as follows:

~~~java
MemoryMXBean memoryBean = ManagementFactory.getMemoryMXBean();
if (!(memoryBean instanceof NotificationEmitter)) {
    throw new IllegalStateException(
            "MemoryMXBean does not expose notifications");
}

NotificationEmitter emitter =
        (NotificationEmitter) memoryBean;

NotificationListener listener = new NotificationListener() {
    public void handleNotification(
            Notification notification, Object handback) {
        handleMemoryNotification(notification);
    }
};

emitter.addNotificationListener(listener, null, null);
~~~

Register on the current JVM's platform MXBean. Keep a reference to the listener so it can be removed when the application shuts down or the component stops.

If using remote JMX, register the listener on MBeanServerConnection per the remote notification mechanism; configure appropriate authentication, TLS, and JMX access permissions.

## 14. Handling Notifications and Reading MemoryNotificationInfo

A handler should filter types, check userData, and convert to application data:

~~~java
static void handleMemoryNotification(Notification notification) {
    String type = notification.getType();

    if (!MemoryNotificationInfo.MEMORY_THRESHOLD_EXCEEDED.equals(type)
            && !MemoryNotificationInfo
                    .MEMORY_COLLECTION_THRESHOLD_EXCEEDED.equals(type)) {
        return;
    }

    Object userData = notification.getUserData();
    if (!(userData instanceof CompositeData)) {
        reportMalformedMemoryNotification(type);
        return;
    }

    try {
        MemoryNotificationInfo info =
                MemoryNotificationInfo.from((CompositeData) userData);

        MemoryUsage usage = info.getUsage();
        reportThresholdEvent(
                type,
                info.getPoolName(),
                info.getCount(),
                usage.getUsed(),
                usage.getCommitted(),
                usage.getMax());
    } catch (IllegalArgumentException e) {
        reportMalformedMemoryNotification(type);
    }
}
~~~

The `report...` functions are application integration points. In real systems, do not log entire notifications or sensitive data; record pool, threshold type, count, and necessary usage fields.

## 15. Register the Listener Before Setting Thresholds

To reduce the chance of missing events at initialization:

1. Obtain MemoryMXBean and register the listener.
2. Iterate over MemoryPoolMXBeans.
3. Check supported threshold types.
4. Set thresholds.
5. Read current usage to create an initial baseline.

If a pool already exceeded the threshold before the listener was registered, do not assume prior notifications will be replayed. An initial snapshot helps detect an already-exceeded state right when the monitor starts.

Example sequence:

~~~java
NotificationEmitter emitter =
        (NotificationEmitter) ManagementFactory.getMemoryMXBean();
emitter.addNotificationListener(listener, null, null);

for (MemoryPoolMXBean pool :
        ManagementFactory.getMemoryPoolMXBeans()) {
    if (pool.isUsageThresholdSupported()) {
        configurePoolThreshold(pool);
        MemoryUsage current = pool.getUsage();
        inspectInitialUsage(pool.getName(), current);
    }
}
~~~

The configuration and baseline-inspection helpers belong to the application. The listener needs to be ready before changing thresholds to avoid a window with no event receiver.

## 16. Threshold Count and Notification Count

There are two places to read the number of threshold exceedances:

- `MemoryPoolMXBean.getUsageThresholdCount()` or `getCollectionUsageThresholdCount()`.
- `MemoryNotificationInfo.getCount()` in the notification payload.

These counts are tied to the corresponding pool and threshold type. They are useful for cross-checking whether the monitor missed any notifications.

Count is not the number of objects collected and not the general GC count. A pool can have a different usage threshold count from its collection usage threshold count. If the threshold type is unsupported or the implementation does not provide the counter, the getter may return `-1`; check capability and represent unavailable separately.

If the count returns an unavailable value per the implementation, represent it as missing/unknown. Do not convert it to zero.

## 17. Threshold Crossing and Hysteresis

A threshold notification is an event fired when usage crosses the threshold, not a polling callback for every read while usage remains high. While usage stays above the threshold, do not expect a new notification for each allocation or each monitor poll.

When usage drops below the threshold and crosses it again, the pool may record a new crossing. Therefore, alerting systems need to understand crossing semantics and avoid sending duplicate alerts on every snapshot.

You can use hysteresis at the application layer: set a high alert threshold, a lower recovery threshold, and mark healthy only when usage stays low enough over a stable period. Hysteresis prevents alert flapping when usage oscillates near the threshold.

Notifications can be processed after emission time. `MemoryNotificationInfo.getUsage()` is a snapshot tied to the event; if the callback needs to make decisions based on current state, re-read usage from the pool instead of treating the payload as the latest measurement.

## 18. Usage Threshold and Collection Threshold Complement Each Other

The two thresholds answer two different questions:

- Usage threshold: how much memory is the pool currently using?
- Collection usage threshold: after GC, is the amount of memory still retained high?

An exceeded usage threshold can be caused by a temporary allocation burst. If post-GC collection usage is low, pressure may have subsided. If collection usage remains high and continues growing across multiple cycles, investigate object retention, unbounded caches, or memory leaks.

Do not conclude a memory leak from a single notification. Cross-check with heap/pool usage trends, GC logs, allocation profiles, and workload.

## 19. Thresholds Do Not Replace Polling

Notifications help react when crossings occur; polling helps observe current state and continuous trends.

A good monitor typically combines:

- Notifications to trigger alerts or collect diagnostics.
- Periodic polling to build time series.
- Threshold counts to detect discrepancies between crossings and received events.
- GC logs/JFR or equivalent tools for detailed investigation when needed.

A notification listener may not yet be registered, the component may restart, or delivery/receipt may be interrupted. Do not use notifications as a durable event store.

## 20. Listeners Must Be Lightweight and Non-Blocking

Do not perform heavy work inside `handleNotification`:

- Do not call remote alerting systems synchronously.
- Do not write large files or take a heap dump directly inside the callback.
- Do not run long database queries.
- Do not hold application locks for long periods.
- Do not trigger manual GC in response to every threshold event.

Extract the needed data and hand it off to a bounded queue or dedicated executor. If the queue is full, have a clear policy such as coalescing events per pool, incrementing a dropped-event counter, or emitting an internal warning; do not use an unbounded queue that adds heap pressure.

## 21. Listener Cleanup and Component Lifecycle

When the monitor stops, remove the listener to avoid holding references to a shut-down component:

~~~java
try {
    emitter.removeNotificationListener(listener);
} catch (ListenerNotFoundException e) {
    // Listener đã được gỡ hoặc không còn đăng ký.
}
~~~

If the component is started/stopped multiple times, manage registration state so listeners are not registered twice. Shut down the executor/queue to which the listener dispatches work in the proper shutdown order.

Do not call remove with a different listener object instance from the one registered; keep the exact reference used when adding.

## 22. Choosing Thresholds by Workload and Headroom

A threshold is an operational configuration, not a universal constant for every JVM. Consider:

- Which pool is being monitored and whether it supports thresholds.
- Whether maximum usage is defined.
- Allocation rate and application reaction time.
- Time needed to scale out, shed load, or reject requests.
- Headroom capacity for the application to finish in-flight processing.
- Difference between current usage and post-GC usage.
- Impact of alert noise when workload fluctuates.

Do not set thresholds too close to maximum if the application needs time to react. Also do not set them so low that alerts fire constantly without actionable responses.

## 23. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Setting thresholds on MemoryMXBean | Using the wrong API | Set on each MemoryPoolMXBean |
| Not checking support | Setter may throw UnsupportedOperationException | Call is...ThresholdSupported first |
| Confusing usage threshold with collection threshold | Misinterpreting timing and meaning | Separate current usage and post-GC usage |
| Passing percentages directly to setter | Wrong units | Convert policy into absolute bytes |
| Treating max = -1 as zero | Wrong threshold calculation | Handle unknown separately |
| Treating notifications as one event per allocation | False and excessive alerts | Understand threshold crossing semantics |
| Skipping CompositeData check on userData | ClassCastException | Check type and use MemoryNotificationInfo.from |
| Registering listener after setting threshold | May miss initial crossing state | Register first and read initial snapshot |
| Treating notification usage as current usage | Data may already be stale when callback runs | Re-read pool usage if fresh state is needed |
| Blocking inside listener | Delays notification processing | Offload work to bounded queue/executor |
| Using unbounded queues | Creates new heap pressure | Bounded queue and full-queue policy |
| Not removing listener | Reference and component leak | removeNotificationListener on shutdown |
| Concluding a memory leak from one event | Misdiagnosis | Cross-check post-GC trends and allocations |

## 24. Practice Exercises

**Exercise 1 — List threshold support.** Iterate over all MemoryPoolMXBeans and print usage/collection threshold support, current usage, max, and threshold counts.

**Exercise 2 — Set usage threshold.** Pick a supporting pool, set a threshold in bytes, and verify the getter returns the configured value.

**Exercise 3 — Set collection threshold.** Pick a pool supporting collection usage thresholds, create a test workload, and observe post-GC usage.

**Exercise 4 — Receive notifications.** Register a NotificationListener on MemoryMXBean, filter the two notification types, and convert userData from CompositeData into MemoryNotificationInfo.

**Exercise 5 — Inspect payload.** Print poolName, count, used, committed, and max. Compare payload usage with usage re-read after the callback.

**Exercise 6 — Startup race.** Register the listener before setting thresholds. Start the monitor when usage is already high and verify the initial snapshot detects the current state.

**Exercise 7 — Hysteresis.** Create a workload causing usage to oscillate around a threshold. Design alerting and recovery with two application-level threshold tiers.

**Exercise 8 — Listener backpressure.** Dispatch events to a bounded queue. Simulate a full queue and verify the system records dropped/coalesced events without unbounded heap growth.

**Exercise 9 — Cleanup.** Start/stop the monitor multiple times. Verify the listener is not registered multiple times and the exact instance is removed.

**Exercise 10 — Retention diagnostics.** Compare usage thresholds with collection usage thresholds across multiple GC cycles. Conclude abnormal retention only when trends and profiles support the finding.

## 25. Key Takeaways

- Thresholds are configured on MemoryPoolMXBean; MemoryMXBean emits notifications.
- Usage threshold tracks current usage; collection usage threshold tracks usage remaining after GC.
- Not every memory pool supports both types; always check isUsageThresholdSupported and isCollectionUsageThresholdSupported.
- Thresholds are in absolute bytes and must be valid for the pool; max may be undefined.
- MemoryNotificationInfo contains poolName, MemoryUsage, and count; notification userData is typically CompositeData.
- Distinguish MEMORY_THRESHOLD_EXCEEDED and MEMORY_COLLECTION_THRESHOLD_EXCEEDED.
- Register the listener before setting thresholds and read an initial snapshot to detect already-exceeded states.
- Threshold notifications reflect crossings, not events per allocation or per poll.
- Listeners must be lightweight; hand off heavy work to a bounded queue/executor.
- Notifications do not replace polling, GC logs, or JFR; combine sources to investigate memory pressure.
- Remove listeners on component shutdown and properly manage executor/queue lifecycles.
- JMX MemoryMXBean, MemoryPoolMXBean, and MemoryNotificationInfo belong to the Management API since Java 5 and still apply in modern Java.
