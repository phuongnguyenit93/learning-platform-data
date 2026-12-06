# Distinguishing Web Flow from WebFlux, Spring Batch, and Business Process Engines

Spring has several technologies using words like "flow," "reactive," "job," or "workflow," yet they solve different problems. **Spring Web Flow** controls multi-step user interaction journeys on a web UI. **Spring WebFlux** provides a reactive, non-blocking web programming model. **Spring Batch** processes high-volume data and background work in jobs/steps. **A business process/workflow engine** orchestrates long-running processes across people, systems, timers, and events.

This lesson belongs to the **Web Flow Map** chapter of the **SPRING_WEB_FLOW** module. The goal is to help you pick the right technology, understand each component's boundaries, and know how to combine them in one system. We will use a service registration process as a running example: the user enters details, the system validates them, a staff member approves, data is imported into another system, and notifications are sent.

Technical examples are based on modern Spring Web Flow 3.x, Spring Framework 6.x, Spring WebFlux, and Spring Batch. Exact configuration syntax may vary by version and integration style; check your project's BOM/dependencies before copying snippets verbatim.

## 1. Learning Objectives

After this lesson, you can:

1. Describe the core problem that Spring Web Flow solves.
2. Distinguish Web Flow from WebFlux despite their similar names.
3. Distinguish an interactive journey from a background batch job.
4. Recognize when a BPMN/workflow engine is needed to orchestrate long-running business processes.
5. Compare the four technologies by execution model, state, data durability, and interaction style.
6. Assign clear ownership for UI navigation, reactive I/O, batch processing, and business orchestration.
7. Design architectures that coordinate these technologies via services/APIs and events.
8. Avoid anti-patterns such as using `flowScope` as a long-term database or using WebFlux in place of a workflow engine.
9. Identify testing and operational strategies suited to each workload type.

## 2. High-Level Picture

Start with the question: **what is being controlled?**

| Technology | What it controls | Primary problem |
| --- | --- | --- |
| **Spring Web Flow** | A user's interactive journey inside a web application | Multi-screen navigation, events, transitions, form binding, validation, browser history |
| **Spring WebFlux** | HTTP request/response handling and reactive data streams | Non-blocking I/O, streaming, backpressure, concurrency |
| **Spring Batch** | Data-processing jobs and steps | Import/export, ETL, reconciliation, batch processing, restart/retry |
| **BPM/workflow engine** | Instances of a business process | Approvals, human tasks, timers, messages, SLAs, auditing, long-running orchestration |

~~~mermaid
flowchart TB
    U["User in browser"]
    WF["Spring Web Flow<br/>UI journey control"]
    RX["Spring WebFlux<br/>Reactive HTTP and streaming"]
    BE["Business services"]
    BPM["BPM / Workflow engine<br/>Business process orchestration"]
    BA["Spring Batch<br/>Data processing jobs"]
    DB[("Database / message broker")]

    U --> WF
    U --> RX
    WF --> BE
    RX --> BE
    BE <--> BPM
    BPM --> BE
    BE --> DB
    BPM --> DB
    BPM --> BA
    BA --> DB
~~~

The diagram shows they can coexist in one architecture. Web Flow does not replace WebFlux; Batch does not replace a BPM engine. Each component takes a well-defined responsibility and communicates through services, APIs, messages, or durable data.

## 3. Spring Web Flow: Controlling Multi-Step Web Journeys

Spring Web Flow is a framework for defining and executing a **flow** made of states and transitions. It fits multi-step journeys where the application must remember where the user is, which events are accepted, how form data binds, and how to advance according to declared rules.

Registration journey example:

~~~mermaid
stateDiagram-v2
    [*] --> enterProfile
    enterProfile --> choosePlan: next
    choosePlan --> review: next
    review --> enterProfile: back
    review --> submit: confirm
    submit --> completed: accepted
    submit --> review: rejected
    completed --> [*]
~~~

Core concepts:

- **Flow definition:** blueprint of states, events, transitions, actions, and outcomes.
- **Flow execution:** a specific running instance of a flow definition.
- **State:** current step, such as a view-state or action-state.
- **Event:** a signal such as `next`, `back`, `confirm`, or `cancel`.
- **Transition:** rule handling an event and selecting the next state.
- **Flow scope:** data bound to one flow execution.
- **Execution repository:** stores and manages executions and snapshots for resuming/going back.

### 3.1. Flow XML Example

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="registration"
         class="com.example.registration.RegistrationDraft"/>

    <view-state id="profile"
                view="registration/profile"
                model="registration">
        <transition on="next" to="plan"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <view-state id="plan" view="registration/plan">
        <transition on="back" to="profile" validate="false"/>
        <transition on="next" to="review"/>
    </view-state>

    <view-state id="review" view="registration/review">
        <transition on="back" to="plan" validate="false"/>
        <transition on="confirm" to="submit"/>
    </view-state>

    <action-state id="submit">
        <evaluate expression="registrationService.submit(registration)"/>
        <transition on="success" to="completed"/>
        <transition on="rejected" to="review"/>
    </action-state>

    <end-state id="completed"/>
    <end-state id="cancelled"/>
</flow>
~~~

The flow defines UI paths. The action-state invokes the business service; the service owns transactions, authorization, and data correctness. Never make a flow execution the sole storage location for a confirmed registration.

### 3.2. When Does Web Flow Fit?

- Web processes with multiple screens and navigation branches.
- Long forms split into steps with step-level validation and editing via Back.
- An execution needs to hold a temporary draft while the user interacts.
- Browser Back/refresh should follow flow execution/history policies.
- Steps have relatively explicit events and transition conditions.

### 3.3. When Is Web Flow Not the Primary Tool?

- Batch processing of millions of records.
- Continuous data streaming with backpressure.
- Multi-day business processes with timers, message correlation, SLAs, and human tasks independent of browser sessions.
- Orchestrating multiple distributed services with enterprise-grade retries, compensation, and process auditing.

Web Flow can invoke those systems, but it does not become a batch engine, reactive runtime, or BPM engine.

## 4. Spring WebFlux: Reactive Web Programming Model

Spring WebFlux is Spring's reactive web framework. It supports building HTTP applications in a non-blocking model using Reactive Streams and types like `Mono` and `Flux`. Its aim is handling asynchronous I/O and data streams efficiently, especially for I/O-heavy or streaming workloads.

### 4.1. WebFlux Controller Example

~~~java
@RestController
@RequestMapping("/api/registrations")
public class RegistrationController {

    private final RegistrationQueryService queryService;

    public RegistrationController(RegistrationQueryService queryService) {
        this.queryService = queryService;
    }

    @GetMapping("/{id}")
    public Mono<RegistrationView> getOne(@PathVariable String id) {
        return queryService.findById(id);
    }

    @GetMapping("/events")
    public Flux<RegistrationEvent> events() {
        return queryService.streamRecentEvents();
    }
}
~~~

`Mono<T>` represents at most one asynchronous result; `Flux<T>` represents a sequence of `0..N` elements. WebFlux also offers functional endpoints using `RouterFunction`/`HandlerFunction`.

### 4.2. WebFlux Is Not a "Reactive Version of Web Flow"

Both names include "Web" and "Flow," yet their goals differ:

| Criterion | Spring Web Flow | Spring WebFlux |
| --- | --- | --- |
| Goal | Controlling multi-step journeys | Reactive HTTP processing |
| Primary unit | Flow execution/state/event | Request, publisher, signal |
| State | Has state machine and flow scope | Does not provide a workflow state machine |
| Navigation | Transitions in flow definition | Router/controller decides response |
| Multi-step UI | Dedicated built-in mechanism | Built manually via APIs, client state, or services |
| Streaming/backpressure | Not a primary goal | Core capability |
| Web stack | Servlet/Spring MVC integration | Reactive stack, usually on a reactive runtime |

WebFlux does not automatically store "the user is on step 3 of the wizard" and does not offer XML transitions, a flow execution repository, or browser history policies like Web Flow. To build a wizard with WebFlux, the team must design process state and persistence itself or use an appropriate workflow/state-machine service.

**Integration note:** Spring Web Flow integrates with the Servlet API/Spring MVC, such as via `FlowHandlerMapping` and `FlowHandlerAdapter`. It is not a reactive-native component you can plug directly into a WebFlux runtime like a WebFlux controller. If a system uses WebFlux for APIs and still needs Web Flow for a wizard, place them at appropriate application/service boundaries or run a dedicated Spring MVC/Web Flow app for the UI.

### 4.3. WebFlux Does Not Make All Code Automatically Non-Blocking

If a reactive controller calls blocking JDBC, blocking file I/O, or synchronous libraries on the event loop, the application can still block. Choose reactive drivers/clients or isolate blocking operations on an appropriate scheduler. Do not switch to WebFlux merely assuming it is always faster than MVC.

### 4.4. When Does WebFlux Fit?

- APIs with heavy asynchronous I/O.
- Real-time event or data streaming.
- Gateways or backends aggregating multiple reactive services.
- Applications requiring backpressure when producers and consumers operate at different speeds.
- End-to-end reactive data stacks.

If an application mainly uses JDBC, handles ordinary request/response interactions, and has no special streaming/concurrency needs, Spring MVC can be simpler and more appropriate.

## 5. Spring Batch: Processing Jobs and Batch Data

Spring Batch is a framework for batch workloads. A job consists of one or more steps; a step can use chunk-oriented processing or a tasklet. The framework provides job execution and step execution management, checkpoint/restart, retry/skip, and metadata via `JobRepository`.

### 5.1. Import Job Example

~~~java
@Configuration
public class ImportJobConfiguration {

    @Bean
    Job importCustomers(JobRepository jobRepository, Step importStep) {
        return new JobBuilder("importCustomers", jobRepository)
            .start(importStep)
            .build();
    }

    @Bean
    Step importStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<CustomerRow> reader,
            ItemProcessor<CustomerRow, Customer> processor,
            ItemWriter<Customer> writer) {
        return new StepBuilder("importCustomersStep", jobRepository)
            .<CustomerRow, Customer>chunk(500, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .build();
    }
}
~~~

This is a chunk-processing example: reading, processing, and writing in groups of 500 items within a chunk transaction boundary. Chunk size is an operational tuning choice, not a fixed constant for every workload.

### 5.2. Spring Batch Is Not Web Flow

| Criterion | Spring Web Flow | Spring Batch |
| --- | --- | --- |
| Goal | Interactive user journeys | Batch job processing |
| Trigger | HTTP events from users | Scheduler, operator, API/job launcher |
| Primary unit | Flow execution | `JobExecution`/`StepExecution` |
| State | UI flow states and snapshots | Job metadata, checkpoints, and execution status |
| Duration | Usually tied to an interactive session; configurable per repository | Can run long jobs in the background |
| Errors | Render errors, alternate transitions, restart flow per policy | Retry, skip, restart job/step per configuration |
| Output | UI state/outcome | Files, database rows, reports, events, or batch outputs |

Spring Batch also has a **job flow** concept for chaining steps conditionally. Here the word "flow" refers to control structure inside a batch job; it is not Spring Web Flow and does not manage browsers or multi-step forms.

### 5.3. When Does Spring Batch Fit?

- Large data imports/exports.
- Scheduled data synchronization.
- ETL, normalization, and data validation.
- Daily transaction reconciliation.
- Report computation or data aggregation.
- Reprocessing failed data with checkpoint/restart.

A web flow can let a user upload a file and launch a batch job. Web Flow manages the upload/confirm screens; Spring Batch processes the file in the background; the UI queries job status through a service/API.

## 6. Business Process Engines (BPM/Workflow Engine)

A BPM/workflow engine orchestrates a **business process** that can span multiple people, multiple systems, and multiple points in time. Many engines support BPMN 2.0, human tasks, timers, message events, gateways, process variables, audit trails, retries, and process instance management.

Service registration approval example:

~~~mermaid
flowchart TD
    A["Customer submits registration"] --> B["Create process instance"]
    B --> C["Automated checks"]
    C --> D{"Eligible?"}
    D -->|"No"| R["Reject and notify"]
    D -->|"Yes"| H["Create human task for staff"]
    H --> W["Wait for staff review"]
    W --> T{"Decision"}
    T -->|"Approve"| P["Activate service"]
    T -->|"Reject"| R
    P --> N["Send notification"]
    N --> E["End process"]
    R --> E
~~~

A process can wait for hours or days. A user can log out, switch devices, or close the browser; the process instance continues living inside the engine waiting for the next message/task.

### 6.1. Common Concepts

- **Process definition:** the process model, often expressed in BPMN.
- **Process instance:** a single running instance of the process.
- **User task:** work requiring a person or group to complete.
- **Service task/worker:** work executed by a system.
- **Gateway:** branching or synchronization condition.
- **Timer event:** triggered by time or deadline.
- **Message/signal event:** resumes the process upon receiving an event.
- **Process variable:** data used for decisions and routing.
- **Audit/history:** history of steps, decisions, and actors.

### 6.2. How Does a BPM Engine Differ from Web Flow?

| Criterion | Spring Web Flow | BPM/workflow engine |
| --- | --- | --- |
| Focus | Web interaction within one flow execution | Business process lifecycle |
| Participants | Usually the user interacting with the app | Can involve multiple people, teams, systems |
| Model | States, events, transitions | BPMN/process definition or custom DSL |
| Long waits | Depends on repository/session/execution policy | Usually a core capability; process lives independently |
| Human tasks | Can show forms inside a flow | Typically has task assignment, candidate groups, due dates |
| Timers/messages | Not a primary enterprise orchestration feature | Usually supported natively |
| Business audit | Must be designed separately | Usually includes process history/audit |
| Browser coupling | Has continuation URLs and view lifecycle | Independent of a single tab or browser session |

Web Flow can serve as the UI for one step of a BPM process, yet the BPM engine should retain ownership of the process instance, task assignment, and long-term lifecycle. Never use `flowScope` as a substitute copy for process variables or audit logs.

## 7. Comparison Table of the Four Technologies

The table below summarizes differences that directly impact architectural decisions:

| Criterion | Web Flow | WebFlux | Spring Batch | BPM/workflow engine |
| --- | --- | --- | --- | --- |
| Main problem | Multi-step UI | Reactive web I/O | Batch workloads | Business process orchestration |
| Control unit | Flow execution | HTTP request/publisher | Job/step execution | Process instance/task |
| Trigger | User event | HTTP request, stream subscription | Job launch/schedule | Message, timer, user task, service event |
| Control model | State/event/transition | Reactive pipeline/router | Step/chunk/tasklet/job flow | BPMN/DSL, gateways, tasks/events |
| State | Execution repository and scopes | No default workflow persistence | `JobRepository`/checkpoints | Process database/history |
| User interaction | View-states, forms, browser history | APIs, streaming, reactive responses | Usually via launcher/monitor UI | User tasks/inbox/task forms |
| Background execution | Not primary goal | Can serve reactive requests/streams | Yes | Yes |
| Multi-day waits | Not a natural fit | Never hold HTTP requests open waiting | Jobs can run long, not a human workflow replacement | Built-in core capability |
| Retry/restart | Per flow/repository and app logic | Per request/client/service policy | Job/step retry, restart per config | Process retry, timers, incident policy |
| Process audit | Must be added | Must be added | Job metadata | Typically a core feature |
| Backpressure | No | Yes | Chunk/partition throttling per batch model | Not a core concept |
| Best suited for | Wizards, checkout, onboarding | APIs, gateways, SSE/WebSocket, streaming | Imports, ETL, reconciliation | Approvals, case management, orchestration |

### 7.1. Where Can They Overlap?

There is some surface overlap, though they are not interchangeable:

- Web Flow and BPM engines both have states/transitions, but their lifecycle scale and controlled targets differ.
- WebFlux and Web Flow both handle web requests, yet WebFlux lacks a dedicated UI state machine.
- Spring Batch and BPM engines both orchestrate work, yet Batch focuses on data processing/job execution; BPM focuses on business processes, human tasks, and events.
- WebFlux can expose APIs to launch/observe Batch jobs or BPM processes; it does not replace the execution engine.

## 8. Choosing a Technology Using Decision Questions

Instead of starting from a framework name, start from the requirements:

~~~mermaid
flowchart TD
    A["New requirement"] --> B{"Need to control multi-step UI<br/>within a web interaction?"}
    B -->|"Yes"| C["Spring Web Flow"]
    B -->|"No"| D{"Need reactive HTTP,<br/>streaming, or backpressure?"}
    D -->|"Yes"| E["Spring WebFlux"]
    D -->|"No"| F{"Need batch data/job<br/>processing?"}
    F -->|"Yes"| G["Spring Batch"]
    F -->|"No"| H{"Need long-running process orchestration<br/>across people, timers, messages, systems?"}
    H -->|"Yes"| I["BPM / Workflow engine"]
    H -->|"No"| J["Standard Spring MVC/service<br/>or other suitable tool"]
~~~

This is a starting-point guide, not a mutual exclusion rule. One system may need all four:

- Web Flow for the request-creation wizard.
- BPM engine for approvals and SLAs.
- Batch for bulk data ingestion.
- WebFlux for event-stream APIs or a reactive gateway.

### 8.1. Questions to Answer Before Choosing

1. **Who is waiting?** A user on a web page, a job runner, or a business process waiting on multiple roles?
2. **How long does state live?** A few minutes of interaction, a job lasting hours, or a multi-day process?
3. **What must be stored durably?** UI drafts, data checkpoints, or process/audit history?
4. **What triggers the next step?** User click, HTTP signal, scheduler, message, or timer?
5. **If the process restarts, where does it resume?** Execution repository, `JobRepository`, or BPM process database?
6. **Are there human tasks and SLAs?** If yes, a BPM/workflow engine is usually more appropriate.
7. **Is streaming/backpressure required?** If yes, WebFlux may suit the HTTP layer.

## 9. End-to-End Example: Service Registration and Approval

Suppose a business has this workflow:

1. Customer enters info and chooses a plan.
2. Customer reviews and submits the registration.
3. System validates data and saves the registration.
4. Staff receives a task, reviews the application, and approves/rejects.
5. Upon approval, the system activates the service.
6. Registration data is imported into another system in batches.
7. Customer views status and receives notifications.

No single framework has to own the entire journey. It can be partitioned as follows:

| Step | Suitable technology | Reason |
| --- | --- | --- |
| Multi-screen application entry | Web Flow | View-states, binding, validation, back/next |
| Status query API | MVC or WebFlux | Choose based on I/O and streaming needs |
| Save application and start process | Business service + BPM engine | Database commit and process start |
| Wait for staff approval | BPM engine | Human tasks, assignment, due dates |
| Import approved applications | Spring Batch | Data-processing job and restarts |
| Stream status updates | WebFlux (if reactive stream needed) | SSE/WebSocket or `Flux` |

~~~mermaid
sequenceDiagram
    actor Customer as Customer
    participant WF as Spring Web Flow
    participant S as Registration Service
    participant BPM as BPM Engine
    actor Clerk as Staff
    participant Batch as Spring Batch
    participant API as WebFlux API

    Customer->>WF: Enter details and confirm
    WF->>S: submitRegistration(draft)
    S->>S: Transaction saves application
    S->>BPM: Start approval process
    BPM-->>S: processInstanceId
    S-->>WF: registrationId + processInstanceId
    WF-->>Customer: Submission received page
    BPM->>Clerk: Create human task
    Clerk->>BPM: Approve application
    BPM->>S: Approval outcome
    S->>Batch: Launch data sync job
    Customer->>API: Track status
    API-->>Customer: Event stream if enabled
~~~

Here, Web Flow finishes once the registration is accepted. The BPM engine continues the process even if the customer closes the tab. Batch runs data processing independently; WebFlux participates only if reactive APIs/streaming bring value.

## 10. Appropriate Integration Patterns

### 10.1. Web Flow Calls Service, Then Starts BPM Process

A Web Flow action invokes an application service:

~~~java
public String submit(RegistrationDraft draft) {
    Registration registration = registrationService.create(draft);
    approvalProcessService.start(registration.getId());
    return "success";
}
~~~

This is an outline explaining boundaries. In real implementations, saving the registration and issuing the start-process command must be designed consistently. If the two systems use two separate transactions, consider a transactional outbox: the transaction saving the record also writes an outbox event; a worker publishes the event to start the BPM process with retry/idempotency mechanisms.

### 10.2. WebFlux Exposes Status and Event Streams

A reactive API can stream status updates:

~~~java
@RestController
@RequestMapping("/api/registrations")
class RegistrationStatusController {

    private final RegistrationEventService events;

    @GetMapping(value = "/{id}/events",
                produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    Flux<ServerSentEvent<RegistrationStatus>> events(
            @PathVariable String id) {
        return events.streamForAuthorizedRegistration(id)
            .map(status -> ServerSentEvent.builder(status).build());
    }
}
~~~

`Mono<T>` represents at most one asynchronous result; `Flux<T>` represents a sequence of `0..N` elements. `streamForAuthorizedRegistration` must verify read permission for that registration before emitting events and must manage subscriptions, timeouts, reconnects, backpressure, and authorization throughout the stream. If an event stream is unnecessary, a standard MVC endpoint can be simpler.

### 10.3. BPM Engine Launches Spring Batch

Once the process is approved, a service or worker can launch a batch job with business-identifying parameters:

~~~java
JobParameters parameters = new JobParametersBuilder()
    .addString("registrationId", registrationId)
    .addString("requestId", synchronizationRequestId)
    .toJobParameters();

jobLauncher.run(syncRegistrationJob, parameters);
~~~

Ensure job parameters accurately identify the uniqueness of the run per request. When a process sends commands multiple times, the service needs idempotency to avoid triggering unintended duplicate sync runs.

### 10.4. BPM User Tasks Can Use Dedicated UIs

BPM engines usually provide APIs to query tasks, claim/assign tasks, and complete tasks. The task-handling UI can be Spring MVC, WebFlux, or an independent frontend. Web Flow can drive multi-step forms inside that UI, while the engine retains ownership of task state and assignment rules.

## 11. Data Boundaries and State Ownership

Architectural mistakes often begin when two components both think they are the source of truth for the same state.

| State type | Where ownership belongs | Example |
| --- | --- | --- |
| Current position in wizard | Web Flow execution | Currently at `review` step |
| Unsubmitted form values | Flow scope or draft store | Name, plan selection |
| Submitted application | Business database | Registration ID, status `SUBMITTED` |
| Task awaiting whose approval | BPM engine | Task assignee, candidate group, due date |
| Import/export progress | Spring Batch `JobRepository` | `JobExecution`, `StepExecution` |
| Event stream results | Event store/broker or read model | Latest status emitted to clients |

### 11.1. FlowScope Is Not a Database

`flowScope` fits data that needs to live within one flow execution. It is not a long-term data store:

- It can be lost when a session/execution expires or the repository evicts executions.
- It is not an independently queryable audit source.
- It should not hold credentials, tokens, or payment secrets.
- It should not hold huge entity graphs or serialization-incompatible objects.

When data must outlive the flow, store it in the database/service.

### 11.2. Process Variables Are Not a Full Copy of the Domain Model

BPM engines typically need process variables for orchestration and gateway evaluation. Store only data needed by the workflow; there is no need to serialize entire entity graphs. Core business data should remain in the domain service's database, while the process holds IDs and necessary routing metadata.

### 11.3. Job Metadata Is Not a Business Record

Spring Batch `JobRepository` stores run metadata and checkpoints. It enables job restarts, yet does not replace the business database storing import outcomes or transaction history.

## 12. Errors and Recovery Differ by Technology

| Issue | Web Flow | WebFlux | Spring Batch | BPM engine |
| --- | --- | --- | --- | --- |
| User resends request | Check execution key, event, and service idempotency | Design retry/idempotency in API/service | Not a default job trigger | Correlate message/task command to process |
| Session/browser lost | Execution may expire; route user to recovery | HTTP connection closes; client reconnects if needed | Does not affect running job | Process instance continues independently |
| Process/job restart | Restore execution/snapshot per repository | Reconnect/retry per client and stream contract | Restart job/step from repository/checkpoint | Engine restores process instance |
| A business step fails | Transition to error branch or stay on view | Return error signal/HTTP response | Retry/skip/rollback per step | Incident/retry/compensation per engine |
| External task commits but response lost | Query by idempotency key | Query by request ID | Job restart requires idempotent writer | Worker command requires deduplication |

There is no single retry strategy across all four technologies. Place retries at boundaries that have enough context to know whether an operation is safe to repeat.

## 13. Security and Authorization

Each technology has its own security boundary:

- **Web Flow:** protect flows/states/transitions and verify resource permissions in services.
- **WebFlux:** protect endpoints, subscriptions, and individual resources; never emit events to unauthorized users.
- **Spring Batch:** restrict who may launch/restart/stop jobs; protect job parameters and input data.
- **BPM engine:** control permissions to start processes, claim tasks, complete tasks, delegate, and view process history.

Hiding buttons in the UI is not authorization. A direct HTTP request, API call, or job launcher can bypass the UI. Always enforce permissions in server-side services or engine APIs.

## 14. Common Confusions

| Misconception | Reality |
| --- | --- |
| WebFlux is the reactive version of Web Flow | WebFlux is a reactive web framework; it has no equivalent UI flow state machine |
| Spring Batch has "flow," so it resembles Web Flow | Batch flows chain steps inside a job; they do not control browsers or forms |
| Web Flow has state, so it is a BPM engine | UI flow state does not provide full human tasks, SLAs, timers, and process auditing |
| Keeping `Mono`/`Flux` in WebFlux suffices for long workflows | Publishers do not replace durable process state |
| As long as the session lives, every execution lives | Executions can be evicted due to separate limits |
| Job completion means the business process is done | The job only finishes the batch part; a BPM process may still await tasks or events |
| BPM engines must render the UI | Engines orchestrate processes; the application can build the UI |
| Using one framework for everything is simpler | Can cause tight coupling and force tools outside their strengths |

### 14.1. A Practical Rule of Thumb

If the requirement describes **which button the user clicks and what the next screen is**, look at Web Flow.

If the requirement describes **how requests are processed asynchronously and data is streamed**, look at WebFlux.

If the requirement describes **how thousands or millions of records are read, transformed, and written**, look at Spring Batch.

If the requirement describes **who must complete which step, by what deadline, waiting on which event, and what happens if overdue**, look at a BPM/workflow engine.

## 15. Testing and Operations by Workload

### 15.1. Web Flow

- Test flow definitions, states, events, and transitions.
- Test step-by-step binding/validation.
- Test browser Back, refresh, duplicate tabs, and execution timeouts.
- Test repository/snapshot policies.
- Test authorization at both flow and service levels.

### 15.2. WebFlux

- Test HTTP statuses, bodies, and reactive signals.
- Use `WebTestClient` for reactive endpoints.
- Test cancellation, timeouts, retries, and error mapping.
- Test backpressure/stream lifecycles when required by the workload.
- Verify no blocking I/O runs on the event loop.

### 15.3. Spring Batch

- Test readers, processors, and writers.
- Test job/step execution and restarts.
- Test retry/skip, rollback, and checkpoints.
- Test job parameters and writer idempotency.
- Monitor read/write/skip counts, duration, and failures.

### 15.4. BPM/Workflow Engine

- Test process paths, gateways, and message correlation.
- Test claiming/completing tasks, assignments, and permissions.
- Test timers, deadlines, retries, and compensation.
- Test process resumption after engine restarts.
- Monitor waiting process instances, overdue tasks, and incidents.

## 16. Roadmap for Designing a System Combining These Technologies

For the service registration example, you can implement in this order:

1. Build the domain service and database to persist registrations; define authoritative business statuses.
2. Use Web Flow for the entry and review wizard, holding temporary drafts per execution.
3. Upon confirmation, call a transactional, idempotent application service; return the registration ID.
4. Emit an event via a transactional outbox to launch the BPM process.
5. The BPM engine creates human tasks for staff and manages deadlines/decisions.
6. Once approved, the process invokes the activation service and requests synchronization.
7. Spring Batch processes bulk data sync, recording `JobExecution` and checkpoints.
8. If near-real-time updates are needed, WebFlux exposes API/SSE endpoints for clients to track status.
9. Every lookup/approval checks authorization on the server.
10. Observe flow executions, process instances, batch jobs, and reactive streams separately.

### 16.1. Choosing Synchronous vs. Asynchronous Boundaries

Not every call between components needs a message broker. If the user needs immediate confirmation that the application was saved, the service can commit synchronously and return the ID. If starting a process/batch must happen after commit, an outbox/event decouples timing and retries. Choose synchronous or asynchronous based on latency, reliability, and recovery needs.

## 17. Practice Exercises

### Exercise A — Classify Requirements

Classify the following requirements into Web Flow, WebFlux, Spring Batch, or BPM engine:

- A five-screen account-opening wizard.
- An API streaming processing status over Server-Sent Events.
- Importing 2 million CSV rows every night.
- An application awaiting department-manager approval for three days.
- A form allowing users to edit info before submitting.
- Daily transaction reconciliation with checkpoint restarts.

**Pass when:** you explain the controlled subject and why the technology fits.

### Exercise B — Separate UI Flow and Business Process

Create flow XML containing `profile`, `review`, and `completed`. On submit, call a service to save `Registration` and receive a registration ID. After the flow finishes, open a new flow to look up the application's status.

**Pass when:** submitted status does not depend on the initial wizard's execution.

### Exercise C — Launch Batch from a Service

Create an import job for approved data. Launch the job with a registration ID and request ID; resending the same request ID must not create duplicate business processing.

**Pass when:** the job can restart and the writer handles operations idempotently.

### Exercise D — Human Tasks with BPM

Model the staff approval step as a user task. The UI fetches the task list from the engine, claims a task, shows a form, and completes the task with a decision. Web Flow may be used for a multi-step form.

**Pass when:** task assignment and process lifecycle stay in the engine, while the flow only controls the UI.

### Exercise E — Status Streaming

Expose a WebFlux API streaming registration status. Only users authorized to read the registration may subscribe. Test client reconnection and stream cancellation.

**Pass when:** WebFlux provides only reactive communication; the source of truth remains the authoritative service/process read model.

## 18. Architecture Selection Checklist

- [ ] Identified what is being controlled: UI flow, HTTP stream, batch job, or business process.
- [ ] Identified state lifecycles and durable storage locations.
- [ ] Did not confuse WebFlux with Web Flow.
- [ ] Did not confuse Spring Batch job flows with browser flows.
- [ ] Evaluated a BPM engine if human tasks, timers, message correlation, or SLAs exist.
- [ ] `flowScope` only stores temporary per-execution data.
- [ ] Business records are stored in the business database.
- [ ] Batch metadata/checkpoints are managed by `JobRepository`.
- [ ] BPM process instances and task assignments are owned by the engine.
- [ ] Reactive APIs are chosen only when real non-blocking/streaming needs exist.
- [ ] Side effects have transactions/idempotency.
- [ ] An outbox or reliable mechanism exists when publishing events after commit.
- [ ] Authorization is verified at every server-side boundary.
- [ ] Restart/retry tests exist for each execution type.
- [ ] Logging/metrics distinguish flows, streams, jobs, and process instances.

## 19. Self-Check Questions

**1. What problem does Spring Web Flow solve?** Controlling multi-step UI journeys using states, events, and transitions.

**2. Is WebFlux reactive Web Flow?** No. WebFlux is a reactive web framework and does not provide an equivalent UI state machine.

**3. What are `Mono` and `Flux`?** Reactive publishers representing at most one result and a sequence of `0..N` results.

**4. What does Spring Batch use `Job` and `Step` for?** Organizing batch background workloads with chunk/tasklet support, checkpoints, retries, and restarts.

**5. Does a Spring Batch job flow manage browser history?** No. It coordinates steps inside a batch job.

**6. When is a BPM/workflow engine needed?** When a process spans multiple people/systems with human tasks, timers, messages, SLAs, or auditing.

**7. Can Web Flow serve as the UI for a BPM user task?** Yes, though the BPM engine should still own task state and process lifecycle.

**8. Should a confirmed booking be stored only in `flowScope`?** No. Committed data must reside in the business database.

**9. Can WebFlux be used to launch Spring Batch?** You can expose a reactive endpoint calling a job launcher/service, while Spring Batch still executes the batch job.

**10. Can one system use all four technologies?** Yes, provided each technology has clear boundaries and state ownership.

## 20. References

1. [Spring Web Flow Reference Guide 3.0.2](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/) — flow execution, states, transitions, scopes, and Spring MVC integration.
2. [Spring Framework — Web Reactive](https://docs.spring.io/spring-framework/reference/web/webflux.html) — reactive web model, annotated controllers, functional endpoints, and runtime.
3. [Spring Framework — Reactive Libraries](https://docs.spring.io/spring-framework/reference/web/webflux/reactive-spring.html) — Reactor, `Mono`/`Flux`, and Reactive Streams integration.
4. [Spring Batch Reference](https://docs.spring.io/spring-batch/reference/) — jobs, steps, chunk processing, `JobRepository`, restarts, and retries.
5. [OMG BPMN 2.0](https://www.omg.org/spec/BPMN/2.0/) — business process notation and modeling.
6. [Camunda Documentation](https://docs.camunda.io/) — example of a workflow/process orchestration platform supporting BPMN.
7. [Flowable Documentation](https://www.flowable.com/open-source/docs/) — example of a workflow/BPM engine with processes, tasks, and events.

**Key takeaway:** Web Flow controls UI journeys; WebFlux controls reactive HTTP processing; Spring Batch controls data jobs; BPM/workflow engines control long-running business processes. Choose based on lifecycle and what is being controlled, then connect them via services/APIs/events. Each type of state needs a clear owner so session expirations, job restarts, or human-approval waits never compromise business consistency.
