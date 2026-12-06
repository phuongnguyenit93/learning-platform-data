# Graceful Shutdown and Forceful Shutdown

When deploying a new version, the system often has to stop running processes to replace them with new ones. If a process is simply terminated immediately, in-flight requests may be cut off, messages may be processed repeatedly, uncommitted transactions may fail, and temporary data may be lost. Therefore, the shutdown procedure needs to define how the application stops accepting work, completes or hands off in-flight work, and closes resources before the process exits.

**Graceful shutdown** gives the application a suitable time window and signal to close down in an orderly manner. **Forceful shutdown** terminates the process when it does not stop within the deadline or when a dangerous state must be eliminated immediately. Both approaches have a role in operations, but their consequences and conditions of use differ.

## 1. Why is a controlled shutdown procedure needed?

A serving process is not just a PID. It may be holding connections, processing requests, running transactions, consuming messages, holding leases, or writing data to storage. Terminating a process abruptly can leave work in an ambiguous state.

Common risks:

- In-flight requests are interrupted before returning a response.
- The client does not know whether the operation has committed and resends the request, causing duplicate processing.
- A worker has received a message but has not acknowledged completion; the message is redelivered or lost if the ack mechanism is incorrect.
- Transactions are rolled back, or a multi-step operation sequence stops in an intermediate state.
- Files, buffers, locks, sockets, and connection pools are not closed properly.
- An instance holds a leader lease or distributed lock longer than necessary, slowing down replacement.
- Final logs and telemetry are not flushed, leaving incident investigation without evidence.

A controlled shutdown helps reduce these scenarios and enables instance replacement with minimal disruption perceived by users. However, graceful shutdown does not guarantee that all work will complete: the application can still time out, the server can lose power, or the process can crash. Therefore, workloads and data still need to be designed to tolerate re-execution.

## 2. How do graceful shutdown and forceful shutdown differ?

| Aspect | Graceful shutdown | Forceful shutdown |
|---|---|---|
| Termination method | Sends a stop signal/command for the application to handle itself | Forces the operating system to terminate the process |
| New work | Stops accepting new work | May be interrupted as soon as the process terminates |
| In-flight work | Has time to drain, complete, or hand off | May be cut off mid-flight |
| Resources | The application has the opportunity to close connections and flush data | In-application cleanup may not run |
| Timing | Has a configured wait limit | Usually terminates quickly |
| Risks | May hang if the handler does not exit | Risk of losing temporary state and leaving incomplete work |
| Use cases | Releases, scale-in, maintenance, and normal stops | Hung process, exceeded timeout, or emergency isolation needed |

Graceful shutdown is the default choice for normal deployment operations. Forceful shutdown is a last resort when a process cannot exit on its own within the allowed time or its continued existence poses a risk to the system.

It is important to understand that "graceful" is behavior implemented by the application upon receiving a stop command. Simply sending SIGTERM or clicking Stop is not enough if the application ignores the signal, fails to stop accepting new requests, or does not manage in-flight work.

## 3. What does an application need to do when receiving a shutdown request?

A shutdown handler should execute steps in a clear order:

1. **Transition state to stopping:** record the shutdown request and prevent internal components from initiating new work.
2. **Stop accepting new work:** reject new requests, stop polling queues, stop schedulers, or stop accepting additional tasks.
3. **Withdraw from traffic distribution:** mark readiness as false and coordinate with the load balancer/service discovery so new traffic is no longer sent to the instance.
4. **Drain in-flight work:** allow requests, jobs, or messages currently being processed to complete within the time limit.
5. **Save required state:** commit transactions, write checkpoints, or hand off work according to system semantics.
6. **Close resources:** release connection pools, sockets, file handles, thread pools, consumers, and telemetry exporters.
7. **Record result and exit:** log the shutdown status and exit the process with an appropriate exit code.

The order may vary depending on the workload type. For example, a worker needs to stop polling the queue before draining current messages; an API needs to mark readiness false and coordinate removal from the backend pool before waiting for in-flight requests. A batch job may need to save a checkpoint before exiting.

The shutdown handler must be idempotent: if it receives the stop command multiple times, it must not close resources twice or corrupt state. Cleanup operations should have their own timeouts so that a hung connection does not cause the entire shutdown to block indefinitely.

## 4. Shutdown signals on Linux and service manager behavior

On Linux/Unix, processes typically receive signals to initiate shutdown:

- **SIGTERM:** requests a controlled termination. The application can catch this signal, stop accepting work, and run cleanup.
- **SIGINT:** typically generated when a user interrupts a program from the terminal; the application can handle it as a shutdown request.
- **SIGQUIT:** has a default behavior of terminating the process and on some systems generating a core dump; handling depends on the application.
- **SIGKILL:** forces the kernel to terminate the process. The application cannot catch, block, or run cleanup upon receiving this signal.

Example of sending a graceful stop request to a process:

~~~bash
kill -TERM 2458
~~~

Example of stopping a systemd service:

~~~bash
sudo systemctl stop orders-api.service
sudo systemctl status orders-api.service
~~~

systemd sends the stop signal according to the unit's configuration, usually SIGTERM, then waits for `TimeoutStopSec`. If the process does not exit before the limit, systemd may send SIGKILL according to the unit's termination policy. Settings such as `KillSignal`, `TimeoutStopSec`, `SendSIGKILL`, and `KillMode` affect how the process and its child processes are stopped.

SIGKILL should not be used as a normal stop operation because the application has no opportunity to flush data or close resources. If it must be used, identify the exact process and process group scope; avoid killing the wrong process or killing only the parent process while child processes remain running.

## 5. Stopping services on Windows

On Windows, the Service Control Manager (SCM) sends a stop control command to the service. The service needs to handle this request, report a stopping state (`STOP_PENDING`), and finish closing resources before reporting `STOPPED`.

For services with long shutdown times, the implementation needs to update status and checkpoints appropriately so that SCM and administrative tools understand the service is still shutting down. If the service becomes unresponsive or exceeds the timeout, operators should check status, logs, and recovery procedures before using external process termination measures.

Example of sending a stop request:

~~~powershell
Stop-Service -Name "OrdersApi"
Get-Service -Name "OrdersApi"
~~~

The stop command asks the service to execute its shutdown procedure under the Windows Service contract. It does not replace a shutdown handler inside the application. A console program running as a regular process also does not automatically handle SCM stop commands unless it is built or hosted properly as a Windows service.

Distinguish service state from process state. SCM may report `STOP_PENDING` while the application is draining; operators should also check logs and wait times. If process termination is forced, follow authorized operational procedures and record potential impacts on in-flight requests, jobs, and data.

## 6. Draining traffic and connections before instance replacement

For applications receiving HTTP or TCP traffic, stopping the process immediately when rollout starts can drop active connections. The replacement procedure must coordinate readiness, load balancer behavior, and drain time.

A common sequence:

1. Mark the instance as no longer ready to accept new requests.
2. Update service discovery or backend pool to stop sending new traffic.
3. Wait for the change to propagate to traffic distribution layers.
4. Allow in-flight requests and necessary connections to complete within limits.
5. Close listeners and remaining connections.
6. Exit the process.

Keep-alive, WebSocket, streaming, or long-polling connections may need to be kept open for a period of time. For long-lived connections, establish a drain time limit policy and notify clients to reconnect. Do not assume all clients will disconnect immediately when readiness turns false.

Load balancer deregistration delay, application request timeout, and termination grace period must be coordinated. If the load balancer continues sending traffic after the application has closed its listener, requests will fail. If the drain time is longer than what the orchestrator allows, the process may be killed mid-flight.

## 7. Stopping workers and handling messages safely

Message-consuming workers carry distinct risks because the broker may redeliver messages when a consumer disconnects or fails to acknowledge within the deadline.

Upon receiving shutdown:

- Stop polling or receiving new messages.
- Wait for in-flight messages to finish processing within the time limit.
- Acknowledge only after results have been durably persisted according to business semantics.
- If unable to complete, let the message be requeued or let visibility/lease expire per broker policy.
- Close the consumer and connection after message states have been handled.

Do not ack a message immediately upon starting processing. If the process is killed after ack but before committing results, the message may disappear from the queue while the work is incomplete. Conversely, if the commit finishes before ack, the message may be redelivered. Therefore, handlers need to be idempotent or use deduplication mechanisms so that reprocessing does not create duplicate side effects.

For long-running jobs, checkpoints can be saved to resume from the latest position. Checkpoints must be durably persisted and consistent with committed data. If a checkpoint is written before results are saved, work may be skipped; if written after, part of the work may repeat. Design appropriate transactions or compensating mechanisms.

## 8. Coordinating timeouts and termination grace period

Each layer can have its own timeout:

- Request or job timeout.
- Load balancer drain time.
- Application connection close and telemetry flush timeout.
- systemd `TimeoutStopSec` or equivalent service stop timeout.
- Kubernetes `terminationGracePeriodSeconds`.
- Pipeline or deployment controller timeout.

Timeouts must be designed in relation to one another, not configured independently. The application must have enough time to drain and clean up before the service manager or orchestrator forces process termination. A general principle can be used:

```text
Application drain + cleanup time
    < platform grace period
    - time reserved for hooks and orchestration steps
```

This is a general design relationship; actual durations must be measured and a safety margin reserved. A grace period that is too short turns graceful shutdown into forceful shutdown. A grace period that is too long can slow down rollouts or scale-in and hold onto unnecessary resources.

For example, if an application needs up to 25 seconds to drain requests and 5 seconds to close the connection pool, the platform must grant more time than that sum while also accounting for deregistration delay or hooks. Do not pick shutdown timeouts based solely on startup time; shutdown has its own characteristics and constraints.

## 9. Replacing instances in a rolling deployment

In a rolling deployment, the orchestrator replaces old instances with new instances in batches. The goal is to maintain sufficient capacity while the new version starts up and is verified.

A general workflow:

~~~mermaid
flowchart TD
    A["Start rollout"] --> B["Create new instance"]
    B --> C["Startup and readiness pass"]
    C --> D["Add new instance to traffic"]
    D --> E["Mark old instance not ready"]
    E --> F["Drain in-flight requests and jobs"]
    F --> G["Graceful shutdown old instance"]
    G --> H{"Stopped within grace period?"}
    H -- "Yes" --> I["Release old instance"]
    H -- "No" --> J["Record timeout and force stop per policy"]
    J --> I
    I --> K{"More instances to replace?"}
    K -- "Yes" --> B
    K -- "No" --> L["Verify rollout complete"]
~~~

Bringing new instances to a Ready state before removing old instances helps maintain capacity, but is only safe if the system has enough resources and both versions can run concurrently. It is necessary to control:

- **Max surge:** number of additional instances allowed to be created during the rollout.
- **Max unavailable:** maximum number of instances that can be unavailable.
- **Readiness gate:** route traffic to new instances only when they are ready.
- **Drain policy:** how old instances are removed from traffic and waited on for in-flight work.
- **Shutdown timeout:** time allowed for the application to exit gracefully.
- **Rollback condition:** conditions to halt the rollout if new instances fail health or business guardrails.

Values must be based on capacity, startup time, request processing time, and availability requirements. If maxUnavailable is too large, the rollout may cause a capacity shortage. If maxSurge is too low, the rollout may be slow or unable to progress when new instances need warm-up time.

## 10. Shutdown hooks in Kubernetes and containers

In Kubernetes, when a Pod is deleted or replaced, kubelet coordinates container termination within the configured grace period. Lifecycle hooks like `preStop` can run before the container receives the termination signal; afterward, the runtime sends the configured termination signal, typically SIGTERM. If the container does not stop before the grace period expires, the runtime may force termination with SIGKILL.

Configuration example:

~~~yaml
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: orders-api
      image: registry.example.com/orders-api@sha256:...
      lifecycle:
        preStop:
          exec:
            command: ["/app/orders-api", "drain"]
~~~

The example only illustrates how to declare it. The `drain` command must actually be supported by the application, have a timeout, and be idempotent. Do not use a fixed sleep command in place of controlled draining. Hook execution time counts toward the overall grace period; therefore, a long-running hook reduces the remaining time for the application to handle SIGTERM and cleanup.

When a Pod terminates, EndpointSlice and routing layers are updated to remove the endpoint from serving traffic; updates do not necessarily happen simultaneously across all proxies or load balancers. The application should still handle incoming requests during the transition period and support client retry/reconnect. Do not rely solely on hooks to guarantee no new traffic arrives.

Containers should run the application in the foreground as the main process so the runtime delivers termination signals to the right process. If an entrypoint spawns a shell or wrapper process, ensure signals are forwarded properly and child processes are reaped. Use the exec form of ENTRYPOINT/CMD or an appropriate init process when a container has multiple child processes.

## 11. Forceful shutdown: when to use it and what to do afterward?

Forceful shutdown may be necessary when:

- The process is deadlocked and cannot handle the stop signal.
- The shutdown handler hangs or exceeds the configured timeout.
- The process poses a security risk or continues corrupting data.
- The instance must be removed urgently to protect the system.
- The host or runtime needs to reclaim resources after attempting a graceful stop.

Before forcing termination, if the situation permits, record the PID/container, version, readiness status, in-flight requests/jobs, and recent logs. After stopping, check:

- Were any requests retried or timed out by clients?
- Are there unacknowledged messages or messages that may be redelivered?
- Are transactions and data in a consistent state?
- Have locks, leases, or leader ownership been released or expired?
- Are there any lingering child processes or external resources?
- Is the replacement instance Ready with sufficient capacity?
- Is reconciliation, replay, deduplication, or a compensating action needed?

Do not treat the disappearance of a process as proof that work completed. A force stop should trigger an operational event to inspect consequences and verify system state.

## 12. Common errors during shutdown and replacement

| Symptom | Possible cause | Investigation path |
|---|---|---|
| Requests fail during rollout | Old instance stops before traffic is drained | Check readiness, deregistration delay, and shutdown sequence |
| Process always gets SIGKILL | Grace period too short or handler never finishes | Measure drain/cleanup time and inspect shutdown logs |
| Worker processes duplicate messages | Commit and ack are uncoordinated or message redelivered | Check ack timing, idempotency, and deduplication |
| Messages lost | Acked before results are durably persisted | Check commit/ack ordering and broker semantics |
| Rollout hangs | Shutdown waits indefinitely for requests/jobs | Set timeouts on work and cap drain duration |
| Parent process stops but child processes keep running | Signal not forwarded or inappropriate KillMode | Inspect process tree, entrypoint, and service manager |
| WebSocket connections drop abruptly | No reconnect or drain policy for long-lived connections | Check client retry, connection lifetime, and close notices |
| New and old instances write incompatible data causing errors | Incompatible versions or unsafe migration | Check schema compatibility and rollout order |
| Lease/lock held after process stops | Lease lacks TTL or cleanup did not finish | Check expiration, fencing tokens, and takeover mechanism |

When analyzing failures, inspect the timeline from rollout start to process exit. Record when readiness became false, when traffic stopped arriving, the stop signal, remaining in-flight requests/jobs, timeouts, and force kill. A timeline helps identify which part of the shutdown process did not behave as designed.

## 13. Graceful shutdown and replacement checklist

Before releasing or scaling in, confirm:

- [ ] The application receives and handles stop signals/commands properly.
- [ ] The shutdown handler is idempotent and has a timeout.
- [ ] Readiness transitions to false before the instance stops accepting new work.
- [ ] Load balancer/service discovery has enough time to remove the instance from traffic flow.
- [ ] Long requests, streaming, and keep-alive connections have a drain or reconnect policy.
- [ ] Workers stop receiving new messages and handle ack/requeue with proper semantics.
- [ ] Transactions, checkpoints, and temporary data are handled consistently.
- [ ] Connection pools, sockets, threads, consumers, and telemetry are closed in order.
- [ ] Timeouts for application, hooks, service manager, and orchestrator are coordinated.
- [ ] Rolling replacement maintains sufficient capacity and routes traffic to new instances only when Ready.
- [ ] Force stop has defined trigger conditions, authorization, and post-termination verification procedures.
- [ ] Health, data, queues, and business outcomes are verified after replacement.

Graceful shutdown gives an application the opportunity to stop accepting work, drain in-flight work, and release resources before the process exits. Forceful shutdown is necessary when a process cannot stop within limits or must be removed urgently, though it can leave requests and work unfinished. Coordinating stop signals, readiness, draining, timeouts, and safe retry mechanisms enables controlled instance replacement and reduces disruption during deployments.
