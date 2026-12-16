# Open vs. Closed Load Generation Models and Their Impact on Observed Results

## Learning Objectives

After completing this lesson, learners will be able to:

- Distinguish between open workload and closed workload generation models based on how requests are created.
- Explain why the same system can yield different throughput and latency results when switching load models.
- Recognize coordinated omission and bias when a load generator only measures the timing of requests that were actually sent.
- Choose the appropriate model for the user behavior or event stream being simulated.
- Design workload profiles, verify load generator capacity, and interpret metrics to build reliable baselines.

## 1. The Workload Model Determines How Load Enters the System

In performance and reliability testing, the workload describes how a system receives work: at what rate requests arrive, how many concurrent users or streams exist, how long each stream waits between actions, how input data is distributed, and how load changes over time.

Two commonly used models are:

- **Open workload:** request generation timing is controlled independently of the system's response time. For example, a service receives an average of 300 events per second from external producers; new events continue arriving on schedule even if the consumer slows down.
- **Closed workload:** the number of concurrent users or worker threads is held fixed. Each stream sends a request, waits for the response, waits for a think time, and only then sends the next request. When the system slows down, those streams automatically generate fewer new requests.

This difference directly affects what gets measured. With an open workload, the incoming request rate can remain constant when the service slows down, causing queues to grow and exposing overload points. With a closed workload, rising latency causes each user to complete fewer request cycles, so the load throttles itself. Both models are useful, but they answer different questions.

## 2. Open Workload Model

### 2.1 How It Works

In an open model, the load generator schedules requests according to a predetermined rate or arrival-time distribution. Scheduling does not wait for the previous request to finish. If one request takes 2 seconds, the generator can still issue the next request at its scheduled time.

For example, a system receives events from a partner at a target rate of 100 requests/second. The generator creates requests on that schedule while the service processes them. When the service can only handle 80 requests/second, the difference creates a backlog if the architecture includes a queue, or causes timeouts/rejections once resource limits are reached.

```text
Request arrival schedule:  |--r1--|--r2--|--r3--|--r4--|--r5--|--r6--|
Processing duration:       |------r1------|
                                |------r2------|
                                      |------r3------|
                                            |------r4------|

New requests continue arriving on schedule even though prior requests have not finished.
```

This model fits when the real load source is independent of the service's processing speed, such as:

- Event producers sending messages at an event-generation rate.
- Webhooks from partners or callbacks from external systems.
- Telemetry streams, logs, or periodic device data transmissions.
- Scheduled jobs, batch ingestion, or systems receiving transactions from many independent sources.
- APIs whose incoming traffic is driven by customers, networks, or upstream systems.

### 2.2 Arrival Schedule Types in an Open Model

An open workload does not imply a single distribution. A load generator may use:

| Schedule Type | Characteristics | When Appropriate |
| --- | --- | --- |
| Constant arrival rate | Attempts to emit a fixed number of requests every second or minute. | Checking capacity at a steady load level and comparing baselines across versions. |
| Poisson arrivals | Arrival counts in an interval follow a Poisson distribution; inter-arrival times are typically modeled with an exponential distribution. | Simulating independent, randomized, non-uniform event streams. |
| Step or ramp arrival rate | Increases or decreases arrival rate in steps or continuously over time. | Finding saturation points, evaluating autoscaling, or assessing recovery as traffic grows. |
| Burst arrival | A large group of requests arrives over a short window, then drops back to baseline. | Simulating flash crowds, campaigns, webhook spikes, or batch flushes. |

Both constant-rate and Poisson schedules are open workloads as long as request generation is independent of responses. Do not label every fixed-rate test as closed simply because the rate is held constant; the deciding factor is whether a new request must wait for the previous one to complete.

### 2.3 Observing When the System Cannot Keep Up with Arrival Rate

With an open model, simultaneously monitor:

- **Scheduled arrival rate:** the rate at which requests are scheduled to arrive.
- **Actual start rate:** the rate at which requests are actually sent by the generator.
- **Completion throughput:** the rate at which requests complete.
- **Queue depth and queue wait:** number of queued tasks and wait time in the queue.
- **In-flight requests:** number of requests currently being processed or awaiting responses.
- **Dropped, rejected, and timed out:** number of requests dropped, rejected, or timing out.

If arrival rate exceeds processing rate for a sustained period, queues tend to grow. When queues hit their limits, the system may reject requests, time out, or exhaust resources. This is essential behavior to measure in reliability testing, especially when verifying backpressure, queue bounds, and post-burst recovery.

## 3. Closed Workload Model

### 3.1 How It Works

In a closed model, the load generator maintains a fixed number of virtual users or workers. Each user executes a loop: send a request, wait for the response, wait for think time, and only then initiate the next request.

For example, 50 virtual users browse a catalog, view product details, pause briefly, and then add an item to a cart. Each user does not issue a new request while its current request is still pending.

```text
User 1: [request] -> [response] -> [think] -> [request] -> [response]
User 2:    [request] -> [response] -> [think] -> [request] -> [response]
User 3: [request] ---- waits longer for response ----> [think] -> [request]

Each user only starts the next cycle after the previous cycle completes.
```

This model typically fits:

- Interactive user journeys where the next action depends on the outcome of the previous action.
- Sessions with a relatively stable number of concurrent users.
- Employee workflows or clients waiting for a response before continuing.
- Testing user experience at a fixed concurrency level.

### 3.2 Think Time and Virtual User Count

Think time is the duration a user waits or thinks between two actions. Omitting think time can still leave the model as a closed workload, though its behavior approaches a client firing requests continuously immediately upon receiving each response.

In a closed model, the request rate depends on user count, response time, and think time. When response time increases, each user completes fewer cycles, causing the load generation rate to fall. This is the self-regulating property of a closed model.

A useful approximation for steady workloads is:

\[
N \approx X (R + Z)
\]

Where:

- `N`: number of concurrent users or workers.
- `X`: throughput, in completed work cycles per second.
- `R`: response time of one work cycle, in seconds.
- `Z`: think time between cycles, in seconds.

For example, with 40 users, an average cycle response time of 1.5 seconds, and a think time of 2.5 seconds, expected throughput is approximately:

\[
X \approx \frac{40}{1.5 + 2.5} = 10\text{ cycles/second}
\]

This is an approximation when the workload is steady and a work cycle is consistently defined. For scenarios with multiple requests per cycle, distinguish business-cycle throughput from requests per second.

### 3.3 When the System Slows Down, Closed Load Drops Automatically

Suppose there are still 40 users, yet response time rises from 1.5 seconds to 6 seconds while think time stays 2.5 seconds. Approximate throughput drops to:

\[
X \approx \frac{40}{6 + 2.5} \approx 4.7\text{ cycles/second}
\]

The user count remains constant, yet the amount of work reaching the system drops. This reflects the behavior of a group of users waiting for responses, but it can mask load capacity issues when real request sources keep sending work regardless.

## 4. Comparing Impacts on Observed Results

| Attribute | Open Workload | Closed Workload |
| --- | --- | --- |
| Request generation | By schedule or arrival distribution independent of response time. | Each worker waits for completion and think time before the next cycle. |
| Primary control parameters | Arrival rate, inter-arrival distribution, burst profile. | Concurrent user/worker count and think time. |
| When system slows down | Arrival schedule continues; in-flight and queues can grow. | Workers wait longer; request rate drops automatically. |
| Easy to observe | Saturation points, queue growth, overload, backpressure, burst absorption. | Latency and throughput at a given concurrency, session behavior, interactive UX. |
| Interpretation risk | Generator falls behind schedule yet reports actual load lower than target. | False-positive healthy results if used to conclude the system handles independent load sources. |
| Typical use cases | Event ingestion, webhooks, fixed-rate upstream systems. | Sequential user actions, response-waiting workers, sessions with think time. |

Neither model is universally better. Choose the model that reflects how work originates in production and the question the test aims to answer. A system may require both: a closed workload to evaluate user journeys, and an open workload to verify event ingestion from upstream services.

## 5. Coordinated Omission: When the Generator Skips Time Spent Slowed Down

### 5.1 The Problem

Coordinated omission occurs when a load generator sends a new request only after the previous one completes, or when it slows down alongside the system under test. Time intervals during which new requests should have arrived on schedule—but were not emitted—disappear from measurement. Reported latency can therefore look better than what an independent load source would experience.

For example, the intended schedule expects one request every 100 ms. The service stalls for 5 seconds. If the generator waits for the current request to finish before sending the next, it may record a single request taking 5 seconds and then resume normally. Yet during those 5 seconds, the intended schedule expected roughly 50 requests. Those skipped or deferred requests are not fully reflected in the latency histogram.

This is one reason a closed-workload test may fail to reveal the latency an open load source would experience under the same saturation conditions.

### 5.2 How to Reduce Bias

- Use a load generator that supports open workloads when arrival rate must remain independent of response time.
- Record when each request was scheduled, actually sent, and completed.
- Also measure scheduler lag: the delay between the scheduled time and the time the request is actually emitted.
- Do not silently reschedule or drop requests when the generator is overloaded; report unscheduled/missed requests separately.
- Use histograms or statistical tools that support coordinated omission correction where appropriate, while documenting the correction method.
- Cross-check client-side latency against server-side queue wait, service time, and throughput.

Histogram correction can estimate the latency portion of skipped requests based on an assumed arrival interval. It does not replace generating the proper workload or tracking scheduler lag. Reports must distinguish measured latency from corrected latency.

## 6. Choosing a Model Based on the Test Question

Before running, answer the following questions:

1. Does new work continue arriving when the system slows down or stops responding?
2. Is the load source bounded by a number of users/workers or by an independent arrival schedule?
3. Does the next operation depend on the response of the previous operation?
4. Is the goal to measure experience at a given concurrency or to verify ability to absorb an arrival rate?
5. When overloaded, should the service queue, reject, throttle upstream sources, or drop data?

Model selection examples:

| Test Case | Model to Consider | Reason |
| --- | --- | --- |
| 200 users log in, search, view products, and act sequentially | Closed | Each user waits for a response before taking the next action. |
| API receiving 500 webhooks per second from partners | Open | Partner arrival schedules are independent of the API's current processing speed. |
| Consumer processing broker messages at a steady producer rate | Open on producer side; measure consumer concurrency separately | Producer can continue sending while consumer lags, growing backlog. |
| Testing a worker pool of 32 workers running continuous work loops | Closed with 32 workers if workers wait for each task to complete | Worker count bounds work generation; throughput depends on processing time. |
| Evaluating autoscaling when traffic rises sharply and then drops | Open with ramp/burst profile | Arrival rate must remain independent to measure scaling reaction and backlog. |

In a multi-layered system, the model can differ at each boundary. For example, external users act as an open source to the API, the API writes messages to a broker, and consumers have a pool of parallel workers. Model each flow separately and clearly specify where arrival rate, queueing, and completion are measured.

## 7. Building Workload Profiles and Baselines

A comparable baseline must describe both requested load and actually generated load. Record the following parameters:

| Group | Parameters to Record |
| --- | --- |
| Model | Open or closed; rationale; workflow boundaries. |
| Input load | Arrival rate or virtual user count; arrival distribution; think time; concurrency; bursts and ramps. |
| Data | Payload size, expected cache hit rate, key distribution, hot/cold data, and read/write operation ratios. |
| Timing | Warm-up, hold duration, ramp-down duration, and measurement window. |
| Generator | Machine/instance count, CPU, memory, network, tool version, connection settings, and socket limits. |
| Target system | Application version, configuration, resources, replicas, autoscaling, and dependency state. |
| Results | Scheduled/actual arrival, throughput, p50/p95/p99, errors, timeouts, queue depth, in-flight, and resources. |

A simple open-workload profile might include:

```yaml
workload:
  model: open
  arrival:
    type: constant-rate
    target_per_second: 300
    ramp_seconds: 120
  hold_seconds: 900
  ramp_down_seconds: 60
  payload_mix:
    create: 20
    read: 70
    update: 10
  stop_conditions:
    error_rate_percent: 10
    generator_cpu_percent: 85
```

Example closed-workload profile:

```yaml
workload:
  model: closed
  virtual_users: 150
  think_time_ms:
    distribution: uniform
    min: 800
    max: 2200
  ramp_seconds: 120
  hold_seconds: 900
  ramp_down_seconds: 60
```

Numbers only illustrate formatting. Load targets and stop conditions must be based on SLOs, environment limits, and approved test scope. Do not use a sample profile as a universal threshold for all services.

### 7.1 Checking the Load Generator

The load generator is also a system with limits. If generator CPU, memory, network, or sockets hit saturation, it may fail to produce the scheduled load. At that point, measurements on the target system no longer reflect the target workload.

Before and during the run, monitor:

- Generator CPU, memory, network throughput, and file descriptor counts.
- Scheduled arrival rate versus actual start rate.
- Scheduler lag and requests dropped or missed from schedule.
- Connection pools, ephemeral ports, DNS, and socket limits.
- Load distribution across generators to prevent one node from becoming a bottleneck.

If the generator fails to achieve the required rate, scale out generators or optimize configuration after identifying the bottleneck. Document any changes so subsequent runs remain comparable.

## 8. Reading Results Without Confusing Load with Processing Capacity

Do not look at a single metric in isolation. Correlate signals:

- **Arrival rate higher than completion throughput:** backlog tends to grow; check queue limits and backpressure.
- **Throughput plateaus while arrival rate keeps climbing:** the system may have reached processing capacity or be constrained by a dependency.
- **p99 latency rises alongside in-flight count and queue depth:** sign of cumulative waiting or saturation.
- **Client-side latency rises while server-side service time stays steady:** check client wait times, network, load balancer, or queues ahead of the service.
- **Actual start rate falls below scheduled arrival rate:** the load generator or network path may be falling behind; do not count this as passing the target load.
- **Closed workload reduces throughput as latency increases:** may be the self-regulating effect of fixed users, not proof that the system handles an independent arrival rate.

Little's Law is a useful consistency check for stable systems:

\[
L = \lambda W
\]

Where `L` is the average number of tasks in the system, `λ` is the average arrival rate, and `W` is the average time a task spends in the system. Measure across the same boundary and use consistent units. This relationship assumes the system is stable during the observation window; when backlog grows unboundedly, do not use a short window to conclude steady state.

For example, if a service is stable at 120 requests/second and each request spends an average of 0.25 seconds in the system, the average number of requests in the system is approximately 30. If 200 in-flight requests are observed while throughput does not rise, investigate wait times or queueing.

## 9. Example Comparing Two Models on the Same Service

Suppose an order-lookup API has a stable capacity of roughly 250 requests/second in the test environment.

**Test A — closed workload:** run 100 virtual users; each user sends a request, waits for a response, and takes a 1-second think time. When the API slows down, users complete fewer cycles. This test shows latency and throughput at this interactive concurrency level.

**Test B — open workload:** emit 300 requests/second for 10 minutes. When the API only completes around 250 requests/second, backlogs or rejected requests rise. This test shows how the system responds when the arrival source does not throttle down with response time.

The two results do not contradict each other. They describe two different work sources. Test A evaluates the experience of a group of users waiting for responses; Test B evaluates the capacity to ingest an independent request stream and overload behavior. To draw reliability conclusions, also observe how queues are bounded, whether rejected requests receive clear responses, whether data is lost or duplicated, and whether the system drains backlog after load drops.

## 10. Pre-Acceptance Baseline Checklist

- [ ] Open/closed model matches the work-generation mechanism of the system being simulated.
- [ ] Arrival rate or concurrent user count, think time, arrival distribution, ramps, and bursts are recorded.
- [ ] Measurement boundaries for requests, business cycles, queue wait, and service time are clearly defined.
- [ ] For open workloads, scheduled arrival and actual start rates are compared; scheduler lag and dropped requests are recorded.
- [ ] For closed workloads, virtual user count and think time are controlled and documented.
- [ ] Coordinated omission risk is assessed and any correction method used is explicitly stated.
- [ ] Generators have sufficient CPU, memory, network, and connection capacity to generate target load.
- [ ] Latency percentiles, throughput, errors, in-flight requests, queue depth, and system resources are monitored.
- [ ] Warm-up, hold period, ramp-down, application version, and environment configuration are recorded.
- [ ] Baseline is run under reproducible conditions with sufficient metadata for future comparisons.

## Conclusion

The open model generates requests on a schedule independent of response time, making it suitable for testing event streams, arrival rates, and overload behavior. The closed model holds a fixed number of concurrent workers or users, each waiting for a response before continuing, making it suitable for interactive journeys. When the system slows down, an open workload can build backlog whereas a closed workload reduces its own request generation rate. Understanding this difference, controlling coordinated omission, and verifying generator capacity are prerequisites for building baselines that accurately reflect system behavior.
