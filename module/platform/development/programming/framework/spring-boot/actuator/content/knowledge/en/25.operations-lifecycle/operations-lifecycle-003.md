# Reading startup snapshots (GET) vs. draining startup steps (POST)

The Spring Boot Actuator `startup` endpoint offers two ways to retrieve data for the same timeline: **GET to read a snapshot** and **POST to retrieve while removing the retrieved events from the buffer**. Both requests can return JSON with the same structure, yet their impact on diagnostic evidence differs.

In the **Operations Lifecycle** chapter, this distinction matters when multiple people investigate slow startup together, when automated scripts collect data, or when you need to preserve the timeline before the application restarts.

This lesson uses Spring Boot 3.5 as the configuration baseline. Endpoint call examples are intended for an authorized lab environment; match the port, path, and security policy of your actual application.

## 1. Two operations, two purposes

| Characteristic | GET /actuator/startup | POST /actuator/startup |
|---|---|---|
| Purpose | View currently available events | Retrieve events and clear them from the buffer |
| Common term | Snapshot | Drain |
| Removes returned data from buffer? | No | Yes |
| Suited for | Observation, analysis, saving a copy | An active collector managing the buffer |
| Repeated call guaranteed same data? | No if the data source is changing | No; prior data may have been removed |
| Affects other readers? | Does not consume their events | Others may no longer see drained events |

The official HTTP contract of the endpoint is documented in [Spring Boot Startup endpoint API](https://docs.spring.io/spring-boot/3.5/api/rest/actuator/startup.html).

GET does not write a copy to disk for the caller. POST does not automatically persist data to a diagnostic store either. The client must receive and preserve the response if it wants to keep it.

“Retrieve and remove” here means removing events from the **in-process startup buffer**, not deleting beans, rolling back initialization, deleting logs, or shutting down the application.

## 2. Where does this data come from?

Spring Boot can use `BufferingApplicationStartup` to retain recorded StartupSteps in memory. Actuator's StartupEndpoint reads that exact collector.

Main class configuration example:

```java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.metrics.buffering.BufferingApplicationStartup;

@SpringBootApplication
public class OrdersApplication {

    public static void main(String[] args) {
        SpringApplication application =
                new SpringApplication(OrdersApplication.class);
        application.setApplicationStartup(
                new BufferingApplicationStartup(2048));
        application.run(args);
    }
}
```

The collector must be set before calling run to record steps during startup. Merely adding the startup endpoint to exposure after the application is already running does not recreate steps that were never recorded.

A common dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

The example assumes the project is already a web application using Boot's dependency management. The startup endpoint requires the appropriate ApplicationStartup type; another implementation such as JFR recording does not automatically turn into the same HTTP buffer. See [SpringApplication: Application Startup tracking](https://docs.spring.io/spring-boot/3.5/reference/features/spring-application.html#features.spring-application.startup-tracking).

### The buffer has finite capacity

The number 2048 is the configured capacity, not a retention duration of 2,048 seconds. When the limit is reached, new steps are no longer recorded per collector semantics.

This is not a guarantee to retain every startup event or rotate automatically to always keep the newest events. You can use filters, increase capacity thoughtfully, or drain by design. Events previously skipped do not reappear simply because space frees up later.

The contract around capacity, filtering, snapshots, and draining is described in [BufferingApplicationStartup API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/context/metrics/buffering/BufferingApplicationStartup.html).

## 3. Exposure and read/write permissions are separate layers

Configuration enabling web access to the endpoint:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,startup
```

When port and base path are unchanged, the URL is /actuator/startup on the application port. If there is a separate management server or context path, recalculate the URL.

Exposing startup does not mean everyone is allowed to drain. A typical observability setup may allow reading only:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,startup
  endpoint:
    startup:
      access: read-only
```

In Spring Boot 3.5, read-only access only permits read operations of the endpoint, so the write-style drain operation is not exposed under this permission. Do not promise a single fixed HTTP error code across all deployments: routing, access, and security filters may handle requests at different layers.

If a collector is assigned to drain, the endpoint must allow write operations, while the HTTP security layer must restrict the exact identity and method. Global max-permitted or other policies may further constrain it.

Access, exposure, and security layers are explained in [Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html). Actuator read-only does not replace authentication and firewalls; snapshot data can still contain bean names, classes, and internal details.

## 4. What does GET snapshot actually do?

In Boot 3.5's StartupEndpoint, the read operation calls `getBufferedTimeline()`. The result is a representation of events currently in the buffer without removing them.

Simple model with a stabilized buffer:

```text
Initial buffer: [A, B, C]

GET #1 returns: [A, B, C]
Buffer remains: [A, B, C]

GET #2 returns: [A, B, C]
Buffer remains: [A, B, C]
```

This works well when one engineer inspects the timeline while another also needs to read the same evidence.

However, GET does not “freeze” the source:

- An in-progress step may finish and be recorded after the previous read.
- Lazy initialization or custom instrumentation may produce late steps.
- Another client may drain.
- The next request may hit a different replica.
- The process may have restarted.

Therefore, two GETs returning different event counts do not prove GET deleted data. You must verify the same instance and the same process lifecycle.

Snapshots also carry response-building, serialization, and transfer costs. Do not poll aggressively like a periodic metric scrape without a clear need.

## 5. What does POST drain actually do?

The write operation calls `drainBufferedTimeline()`: returning the events removed from the buffer.

Sequential model with no new steps:

```text
Initial buffer: [A, B, C]

POST returns:   [A, B, C]
Buffer remains: []

GET afterward:  []
POST afterward: []
```

If D and E are recorded after the drain:

```text
New buffer:     [D, E]
Next POST ret.: [D, E]
Buffer remains: []
```

Drain frees space for events recorded later. It does not re-run A, B, C, does not restart the application, and does not recreate missed history.

The method pair and read/write annotations can be checked in [StartupEndpoint API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/startup/StartupEndpoint.html). How the endpoint connects to snapshot or drain is shown in [Boot 3.5 StartupEndpoint source](https://raw.githubusercontent.com/spring-projects/spring-boot/3.5.x/spring-boot-project/spring-boot-actuator/src/main/java/org/springframework/boot/actuate/startup/StartupEndpoint.java).

## 6. Same JSON does not mean same effect

Illustrative response, abbreviated:

```json
{
  "springBootVersion": "3.5.x",
  "timeline": {
    "startTime": "2026-12-05T02:00:00Z",
    "events": [
      {
        "startTime": "2026-12-05T02:00:01Z",
        "endTime": "2026-12-05T02:00:01.120Z",
        "duration": "PT0.12S",
        "startupStep": {
          "id": 12,
          "parentId": 4,
          "name": "spring.beans.instantiate",
          "tags": [
            {
              "key": "beanName",
              "value": "pricingService"
            }
          ]
        }
      }
    ]
  }
}
```

Fields commonly used during analysis:

| Field | Used to |
|---|---|
| springBootVersion | Identify response version |
| timeline.startTime | Start timestamp of the recording timeline |
| events | Events currently present in this response |
| startTime/endTime | Place events on the timeline |
| duration | Step duration |
| startupStep.id/parentId | Relate step and parent step |
| name/tags | Understand the measured work |

JSON field ordering is not a contract for distinguishing snapshot from drain. A saved data file should include **HTTP method, capture time, instance, and release version** so analysts understand how it was collected.

Step IDs are not global identifiers across replicas or restarts. Do not join two datasets solely by step ID.

A large duration alone is not proof that the step caused the entire startup time: a parent step may encompass child steps, and events can overlap. Do not sum all durations to infer total startup time.

## 7. Practicing snapshot reads with PowerShell

Local endpoint example authorized for reading:

```powershell
$startupUri = 'http://localhost:8080/actuator/startup'

$snapshot1 = Invoke-RestMethod -Method Get -Uri $startupUri
$snapshot2 = Invoke-RestMethod -Method Get -Uri $startupUri

[pscustomobject]@{
    FirstCount  = @($snapshot1.timeline.events).Count
    SecondCount = @($snapshot2.timeline.events).Count
}
```

In a single-instance environment where startup has stabilized and nobody drains, event counts typically remain the same. Do not write an assertion that counts must always be equal for every running application; only controlled experimental conditions produce that expectation.

If authentication is used, include the mechanism provided by the environment. Do not put real passwords into shared scripts.

### Saving the raw response for analysis

Use a new path in a chosen diagnostics folder:

```powershell
$startupUri = 'http://localhost:8080/actuator/startup'
$artifactPath = 'C:\diagnostics\orders-local-1-startup-get.json'

$response = Invoke-WebRequest -Method Get -Uri $startupUri

if (Test-Path -LiteralPath $artifactPath) {
    throw 'Destination file already exists; choose a new name to preserve the prior capture.'
}

[System.IO.File]::WriteAllText(
    $artifactPath,
    $response.Content,
    [System.Text.UTF8Encoding]::new($false)
)

$saved = [System.IO.File]::ReadAllText(
    $artifactPath,
    [System.Text.Encoding]::UTF8
)

$parsed = $saved | ConvertFrom-Json
@($parsed.timeline.events).Count
```

The example directory must exist and be writable. Keeping the raw body avoids losing fields when converting objects back to JSON with insufficient depth. Record capture metadata in the team's artifact management location according to existing workflow.

Reading with GET first is the right choice for investigative tasks not granted permission to consume the buffer.

## 8. Practicing intentional draining

Only perform this part in a test environment or when the operational role is authorized to drain.

A sequential experiment:

```powershell
$startupUri = 'http://localhost:8080/actuator/startup'

$before = Invoke-RestMethod -Method Get -Uri $startupUri
$drained = Invoke-RestMethod -Method Post -Uri $startupUri
$after = Invoke-RestMethod -Method Get -Uri $startupUri

[pscustomobject]@{
    BeforeCount  = @($before.timeline.events).Count
    DrainedCount = @($drained.timeline.events).Count
    AfterCount   = @($after.timeline.events).Count
}
```

Simple expectation when the buffer is stable and no other client is present:

- BeforeCount is greater than 0.
- DrainedCount equals the amount of data present.
- AfterCount equals 0.

In practice, with concurrency or new steps, the three numbers do not necessarily obey that relationship. GET followed by POST is not an atomic transaction retrieving the exact same event set.

The drained object sitting in PowerShell's memory is not yet a durable artifact. If the window closes or the script fails before saving, the evidence just retrieved may no longer exist in the application.

### CSRF when calling POST

A successful GET followed by a 403 on POST may relate to CSRF or write permissions. Do not change the entire application to disable CSRF just to test an endpoint.

Identify which layer is blocking: Actuator access, HTTP permissions, CSRF, proxy, or network. If the system uses CSRF tokens, the client must follow the application's designed flow. If another protection mechanism is used for management APIs, exceptions must be properly scoped.

## 9. Why can retrying POST lose evidence?

Consider this sequence:

```mermaid
sequenceDiagram
    participant Client as Collection tool
    participant App as Startup endpoint
    participant Buffer as Buffer
    Client->>App: POST startup
    App->>Buffer: Drain events
    Buffer-->>App: A, B, C
    App--xClient: Response lost on network
    Client->>App: Retry POST
    App->>Buffer: Drain again
    Buffer-->>App: Empty or only new events
    App-->>Client: Missing A, B, C
```

From the client side, a timeout does not prove the server never executed the request. The server may have already removed data from the buffer before the client received the body.

The endpoint does not provide a contract to “re-read the previous POST response by request ID.” Retrying does not recreate events that were removed. If new events arrived, the retry can consume additional data.

Ways to reduce risk:

1. Take and save a snapshot first if existing evidence must be preserved.
2. Verify the saved copy is readable.
3. Allow only one designated collector to perform draining.
4. Log timestamp, target, and request result.
5. When a request fails with unknown status, investigate before retrying automatically.
6. Do not describe the GET-then-POST workflow as guaranteeing exactly-once delivery.

A prior snapshot also has limits: events generated between GET and POST may not be in the saved file. High-reliability startup storage requires designing an appropriate collection pipeline rather than treating the HTTP buffer as a durable acknowledged queue.

## 10. Multiple readers on the same buffer

Suppose two tools A and B both point at one instance:

| Step | Tool A | Tool B | Buffer |
|---|---|---|---|
| 1 |  |  | A, B, C |
| 2 | GET sees A, B, C |  | A, B, C |
| 3 |  | POST takes A, B, C | Empty |
| 4 | GET sees empty |  | Empty |

User A might think the earlier GET “consumed” the data, when the real cause was B draining.

A simple collaboration design:

- Dashboards and investigators use GET.
- The buffer collector uses POST when consumption management is genuinely required.
- POST permissions are narrowly granted.
- There is a shared artifact store, instead of each tool draining independently.
- Access logs exist to show which method was called on which instance.

Do not rely on two concurrent POSTs receiving independent and complete event sets under some multi-consumer queue rule. This buffer is not advertised as a multi-consumer message broker.

Snapshot and drain use concurrent structures to operate in-process, but that does not grant distributed transaction or replay contracts. Implementation details can be cross-checked in [Boot 3.5 BufferingApplicationStartup](https://raw.githubusercontent.com/spring-projects/spring-boot/3.5.x/spring-boot-project/spring-boot/src/main/java/org/springframework/boot/context/metrics/buffering/BufferingApplicationStartup.java).

## 11. Selecting the right instance with multiple replicas

Startup data is process-local. A load balancer could route:

- First GET to replica 1.
- POST to replica 2.
- Subsequent GET to replica 3.

The result cannot be used to demonstrate snapshot/drain semantics of the same buffer.

When investigating:

1. Pick a specific management target via mechanisms permitted by the platform.
2. Record instance/pod and startup timestamp.
3. Cross-check release version and configuration.
4. Collect from each instance individually if comparison is needed.
5. Do not merge step IDs from multiple instances into a single tree.

Switching targets after a pod replacement can also make the buffer appear again with different events. That is the startup of a new process, not old data recovering itself after a drain.

## 12. Why does snapshot or drain return little data?

An empty or sparse events array has multiple explanations:

| Situation | Meaning |
|---|---|
| Prior POST drain occurred | Old events were already removed |
| Calling the wrong replica | Viewing a different buffer |
| Process recently restarted | Data lifecycle changed |
| Filter excluded many steps | Only a subset of steps was saved |
| Buffer hit capacity | New steps may not have been recorded |
| Steps have not finished yet | Completed events are not yet in the timeline |
| Data stabilized after drain | No new steps to record |
| ApplicationStartup misconfigured | Endpoint may be unavailable instead of having the expected timeline |

Do not conclude “startup has nothing notable” solely from an empty array.

If `parentId` points to an event not present in the response, it may be due to filters, data truncation, or separate drain batches. Do not manually rewrite `parentId` to make a tree look complete.

The buffer is not a historical log of all startups. When the process is lost, in-memory-only data is also lost if not persisted externally.

## 13. Snapshot and drain do not alter readiness

Reading or draining the timeline does not make the application ready or unready. They serve diagnostics, while readiness/health are different signals.

Do not use POST startup as:

- A command to restart the application.
- A way to re-run bean initialization.
- A way to reset metric counters.
- A way to clear logs to “start measuring again.”
- A command confirming the application is ready to accept traffic.

If you need to reproduce a slow startup, you generally have to create a new run under controlled conditions. Draining current history does not recreate the same cache, connection, or resource conditions.

Startup data helps form hypotheses about the initialization phase. Incident conclusions require combining logs, resources, traces/JFR, or deployment data depending on the issue.

## 14. Recommended operational workflow

### Investigation-only case

1. Identify the instance and release build.
2. Use GET.
3. Save the raw body and capture metadata.
4. Validate JSON and required fields.
5. Analyze on the saved copy.
6. Keep endpoint permissions at an appropriate read level.

You do not need to drain to view a snapshot or obtain a local copy.

### Collector-managed buffer case

1. Designate the owner of the POST operation.
2. Define capture timing and storage destination.
3. Restrict concurrent collection from multiple collectors.
4. Have a strategy for handling ambiguous request outcomes.
5. Verify fresh data after drain according to purpose.
6. Monitor capacity, overhead, and process lifecycle.
7. Do not promise recovery of unrecorded steps or lost responses.

The two workflows differ in data consumption authority, not merely in one parameter of the same script.

## 15. Common mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Using POST as a “view” command | Loss of buffer data for others | Default to GET during investigation |
| Automatically repeating POST on timeout | Cannot recover previous response | Investigate state; do not assume replay |
| Calling through a load balancer | Comparing different buffers | Pin the exact instance |
| Exposing startup without configuring collector | Missing expected endpoint/data | Set BufferingApplicationStartup before run |
| Saving only the event count | Losing content needed for analysis | Save raw body along with metadata |
| ConvertTo-Json with insufficient depth | Deep JSON structure gets truncated | Keep original response or configure suitable depth |
| Summing all durations | Double-counting nested steps | Analyze parent-child relationships and timestamps |
| Treating buffer as a durable log | Losing evidence on restart | Persist externally per procedure |
| Disabling security so POST works | Opening admin permissions too wide | Properly configure access, role, and CSRF |
| Increasing capacity without bound | Higher memory and payload cost | Choose based on data, filters, and need |

## 16. Hands-on exercise

On a single test instance:

1. Configure BufferingApplicationStartup with suitable capacity and expose startup.
2. Wait for the application to stabilize.
3. Call GET twice, note counts, and save one raw response.
4. Verify the saved file is readable and identifies the right instance.
5. If authorized, call POST once.
6. Call GET to observe the buffer after drain.
7. Call POST again with no new steps and compare the response.
8. Restart the application in the lab and observe the timeline belonging to the new lifecycle.
9. Enable read-only configuration and verify GET stays available while write operations are restricted.
10. Explain verbally the scenario where the server drains successfully but the client loses the response.

Outcomes to be able to explain:

- Why do GET and POST return events identically yet differ in effect?
- Why can a subsequent GET differ from an earlier GET?
- Why does a successful POST not mean data has been durably stored?
- Why does retrying not recover a lost drain response?
- Why must the instance be identified before comparing?
- Why does draining not re-run startup or change readiness?
- What data can be lost on hitting capacity or restarting?

Reading snapshots is suited for observation and preserving visibility for others. Draining is a data-management operation on collected steps requiring clear ownership and a persistence workflow. Distinguishing these two purposes lets you leverage the startup endpoint while safeguarding the evidence needed for operational diagnostics.